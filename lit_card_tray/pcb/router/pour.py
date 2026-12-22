# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false, reportAttributeAccessIssue=false, reportArgumentType=false
# (shapely ships incomplete type information; this module only calls it)
"""Connection of plane-net copper through the pour.

The pour of a plane net does not fill the whole plane rectangle: it keeps ``request.plane_clearance`` away from the
copper of other nets, so tracks can cut it into pieces. Copper of the plane net (pads, vias) that lies in a piece that
no other copper joins to the main piece is not connected. ``join_islands`` finds such copper and connects it to the main
piece with a track of the plane net.
"""

import pydantic
import shapely.geometry
import shapely.ops

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.pcb.router import access, fields, geometry, grid, items, legal, search, session

def join_islands(work: session.Session, net: str, *, relaxed: bool = False) -> str | None:
    """Join every group of plane-net copper that the pour leaves apart from the main group.

    With ``relaxed`` the joining tracks may cross the copper of other nets (which then breaks rules; the caller
    reads the nets in the way from ``work.blockers`` and restores the session).

    Returns None when the net is connected afterwards, otherwise why each group that could not be joined failed.
    """
    if work.request.plane_area is None:
        return None
    failed: dict[int, str] = {}
    for _ in range(len(_groups(work, net)) + constants.ROUTER_POUR_ATTEMPTS):
        groups = _groups(work, net)
        pending = [group for group in groups[1:] if group[0].key not in failed]
        if not pending:
            break
        reason = _join(work, net, groups[0], pending[0], relaxed)
        if reason is not None:
            failed[pending[0][0].key] = f"pour island of {_label(pending[0])}: {reason}"
    if failed:
        return "; ".join(failed.values())
    return None if len(_groups(work, net)) < 2 else "pour islands remain"


def island_count(work: session.Session, net: str) -> int:
    """Number of groups of plane-net copper that the pour leaves apart from the main group."""
    return max(len(_groups(work, net)) - 1, 0) if work.request.plane_area is not None else 0


def join_one_island(work: session.Session, net: str, *, relaxed: bool = False) -> str | None:
    """Join the first group of plane-net copper that the pour leaves apart from the main group (see ``join_islands``).

    Returns None when there is no such group or it was joined, otherwise the reason why it could not be joined.
    """
    if work.request.plane_area is None:
        return None
    groups = _groups(work, net)
    if len(groups) < 2:
        return None
    reason = _join(work, net, groups[0], groups[1], relaxed)
    return None if reason is None else f"pour island of {_label(groups[1])}: {reason}"


###### PRIVATE ######


def _label(group: list[items.CopperItem]) -> str:
    names = [f"{item.terminal[0]}.{item.terminal[1]}" for item in group if item.terminal is not None]
    if names:
        return ", ".join(names)
    centre = group[0].shape.centroid
    return f"via at ({centre.x:.2f}, {centre.y:.2f})"


def _pieces(work: session.Session, net: str, layer: int) -> list[shapely.geometry.Polygon]:
    """The pieces of the pour on one layer: its outline without the no-pour regions and the space of other nets."""
    request = work.request
    outline = request.pour_area(grid.LAYER_BY_INDEX[layer])
    assert outline is not None
    foreign = [item.shape for item in work.store.on_layer(layer) if item.net != net and not item.reserved]
    area = geometry.rectangle(outline)
    forbidden = [
        geometry.polygon_from_points(keepout.outline)
        for keepout in request.keepouts
        if keepout.forbids_pour(net) and layer in grid.layer_indices(keepout.layers)
    ]
    if forbidden:
        area = area.difference(shapely.ops.unary_union(forbidden))
    if foreign:
        area = area.difference(shapely.ops.unary_union(foreign).buffer(request.plane_clearance))
    half_width = request.plane_min_width / 2
    area = area.buffer(-half_width).buffer(half_width)
    return [part for part in getattr(area, "geoms", [area]) if not part.is_empty]


def _anchor_shape(work: session.Session, item: items.CopperItem) -> shapely.geometry.base.BaseGeometry:
    """The area in which an item of the plane net touches the pour (a pad reaches it across its thermal gap)."""
    if item.terminal is None:
        return item.shape
    return item.shape.buffer(work.request.plane_thermal_gap + constants.ROUTER_SAFETY_MARGIN)


class _Graph(pydantic.BaseModel, arbitrary_types_allowed=True):
    """Pour pieces and plane-net copper as nodes of a graph, with the groups of nodes that touch each other."""

    pieces: list[tuple[int, shapely.geometry.base.BaseGeometry]]
    """Layer and shape of each piece of the pour."""
    members: list[items.CopperItem]
    groups: list[tuple[list[int], list[int]]]
    """Per group the indices of its pieces and of its items."""


def _graph(work: session.Session, net: str) -> _Graph:
    """Union-find over pour pieces and plane-net copper."""
    members = [item for item in work.store.of_net(net) if not item.reserved]
    pour_layer = work.request.net_rules(net).effective_pour_layer
    assert pour_layer is not None
    home = grid.layer_index(pour_layer)
    pieces = [(home, piece) for piece in _pieces(work, net, home)]
    shapes = [piece for _, piece in pieces] + [item.shape for item in members]
    anchors = [_anchor_shape(work, item) for item in members]
    layers_of = [[layer] for layer, _ in pieces] + [list(item.layers) for item in members]
    parent = list(range(len(shapes)))

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    for left in range(len(pieces), len(shapes)):
        for right in range(len(shapes)):
            if right == left or not set(layers_of[left]) & set(layers_of[right]):
                continue
            # Only the pour reaches a pad across a gap; two items must really overlap.
            own = anchors[left - len(pieces)] if right < len(pieces) else shapes[left]
            if own.intersects(shapes[right]):
                parent[find(left)] = find(right)
    grouped: dict[int, tuple[list[int], list[int]]] = {}
    for index in range(len(shapes)):
        piece_list, item_list = grouped.setdefault(find(index), ([], []))
        if index < len(pieces):
            piece_list.append(index)
        else:
            item_list.append(index - len(pieces))
    return _Graph(pieces=pieces, members=members, groups=list(grouped.values()))


def _groups(work: session.Session, net: str) -> list[list[items.CopperItem]]:
    """Groups of plane-net pads and vias that are joined to each other, the main group first."""
    graph = _graph(work, net)
    groups = [sorted((graph.members[index] for index in item_list), key=lambda item: item.key) for _, item_list in graph.groups]
    groups = [group for group in groups if any(item.terminal is not None or item.drill_center is not None for item in group)]
    return sorted(groups, key=lambda group: (-sum(item.terminal is not None for item in group), group[0].key))


def _main_cells(work: session.Session, net: str, main: list[items.CopperItem], net_fields: fields.NetFields) -> set[int]:
    """Nodes where a track of the net ends inside the pieces of the main group."""
    graph = _graph(work, net)
    main_keys = {item.key for item in main}
    half_track = work.request.net_rules(net).track_width / 2
    margin = work.request.pour_goal_margin
    if margin is None:
        margin = constants.ROUTER_POUR_GOAL_MARGIN
    goals: set[int] = set()
    for piece_list, item_list in graph.groups:
        if not any(graph.members[index].key in main_keys for index in item_list):
            continue
        for index in piece_list:
            layer, shape = graph.pieces[index]
            area = shape.buffer(-half_track - margin)
            if area.is_empty:
                area = shape.buffer(-half_track)
            if area.is_empty:
                continue
            cells = work.grid.fill(area)
            cells = cells[~net_fields.blocked[layer][cells]]
            goals.update((layer * work.grid.cells + cells).tolist())
    return goals


def _join(
    work: session.Session, net: str, main: list[items.CopperItem], island: list[items.CopperItem], relaxed: bool
) -> str | None:
    net_fields = work.builder.build(net, plane_via=True, relaxed=relaxed)
    checker = legal.SegmentChecker(work.store, net, relaxed=relaxed)
    seeds: list[search.Seed] = []
    prefixes: dict[int, list[base_models.BoardPoint]] = {}
    for item in island:
        label = item.terminal if item.terminal is not None else ("via", str(item.key))
        terminal = access.Terminal(net=net, reference=label[0], name=label[1], pads=[item])
        reach = access.accesses(terminal, net_fields, checker, work.store)
        seeds.extend(reach.seeds)
        prefixes.update(reach.prefixes)
    if not seeds:
        return "no free access"
    goals = _main_cells(work, net, main, net_fields)
    if not goals:
        return "the main pour has no free cell"
    connection = session.Connection(
        seeds=seeds,
        start_prefixes=prefixes,
        goals=sorted(goals),
        goal_prefixes={},
        via_cost=constants.ROUTER_PLANE_VIA_COST,
        back_penalty=False,
    )
    return work.connect(net, connection, net_fields, checker)

