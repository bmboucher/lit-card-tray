# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false, reportAttributeAccessIssue=false, reportArgumentType=false
# (shapely ships incomplete type information; this module only calls it)
"""Fan-out of plane nets: every pad that cannot be left to the pour reaches a via of its net inside the plane rectangle.

The home layer of a plane net is the layer of its pour. A pad on the home layer (also a through-hole pad) is left to
the pour, except a slim fine-pitch pad, whose thermal spokes are unreliable: it gets a bridge to copper that reaches the
pour, or a via. A pad that lies only on the other layer needs a track to a via or such a bridge.
"""

import math

import numpy
import shapely.geometry
import shapely.ops

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.pcb import models as pcb_models
from lit_card_tray.pcb.router import access, fields, geometry, grid, items, legal, search, session

_LAND_VIAS = 2
_BRIDGE_DEPTH = 0.3
"""How far a bridge track reaches into the copper land it connects to."""
_CONTAIN_TOLERANCE = 1.0e-9
_SIDES = (1.0, -1.0)
_ESCAPE_CORRIDOR = 1.5


def fan_out(work: session.Session, net: str) -> list[str]:
    """Give every pad of a plane net that needs one a path to the pour; returns the reasons of any failures."""
    pour_layer = work.request.net_rules(net).effective_pour_layer
    assert pour_layer is not None
    home = grid.layer_index(pour_layer)
    failures: list[str] = []
    _place_land_vias(work, net, home)
    _bridge_to_lands(work, net, home)
    for cluster in _pending_clusters(work, net, home):
        reason = _connect_cluster(work, net, home, cluster)
        if reason is not None:
            failures.append(reason)
    return failures


###### PRIVATE ######


def _plane_pads(work: session.Session, net: str) -> list[items.CopperItem]:
    return [item for item in work.store.of_net(net) if item.terminal is not None and not item.routed]


def _clusters(work: session.Session, net: str) -> list[list[items.CopperItem]]:
    """Groups of copper of the net that touch each other on a layer (vias and through-holes join the layers)."""
    members = list(work.store.of_net(net))
    parent = list(range(len(members)))

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    for i, first in enumerate(members):
        for j in range(i + 1, len(members)):
            if set(first.layers) & set(members[j].layers) and first.shape.intersects(members[j].shape):
                parent[find(i)] = find(j)
    groups: dict[int, list[items.CopperItem]] = {}
    for index, item in enumerate(members):
        groups.setdefault(find(index), []).append(item)
    return sorted(groups.values(), key=lambda group: min(item.key for item in group))


def _reaches_plane(work: session.Session, home: int, cluster: list[items.CopperItem]) -> bool:
    """Whether the cluster holds a via of the net, or a pad on the pour's layer that the pour can be left to."""
    return any(
        (item.routed and item.drill_center is not None and not item.reserved)
        or (item.terminal is not None and home in item.layers and not access.is_fine_pitch(item, work.store))
        for item in cluster
    )


def _pending_clusters(work: session.Session, net: str, home: int) -> list[list[items.CopperItem]]:
    """Clusters with a pad that needs its own path to the pour."""
    pending = [
        cluster
        for cluster in _clusters(work, net)
        if any(item.terminal is not None for item in cluster) and not _reaches_plane(work, home, cluster)
    ]
    return sorted(pending, key=lambda cluster: _sort_key(cluster))


def _sort_key(cluster: list[items.CopperItem]) -> tuple[float, float]:
    point = min((item.shape.centroid for item in cluster), key=lambda centroid: (centroid.y, centroid.x))
    return (round(point.y, 3), round(point.x, 3))


def _place_land_vias(work: session.Session, net: str, home: int) -> None:
    """Put two vias into every pad off the pour's layer whose copper extends beyond its solderable area."""
    radius = work.request.via_diameter / 2
    for pad in _plane_pads(work, net):
        if home in pad.layers or pad.solderable is None or pad.solderable.is_empty:
            continue
        free = pad.shape.difference(pad.solderable).buffer(-radius)
        if free.is_empty:
            continue
        net_fields = work.builder.build(net, plane_via=True)
        cells = _centre_band(work.grid, pad, work.grid.fill(free))
        cells = cells[net_fields.via_ok[cells]]
        for cell in _spread_pair(work.grid, cells):
            work.add_via(
                pcb_models.ViaSpec(
                    net=net,
                    position=work.grid.point(cell),
                    drill=work.request.via_drill,
                    diameter=work.request.via_diameter,
                )
            )


def _centre_band(cell_grid: grid.Grid, pad: items.CopperItem, cells: grid.CellArray) -> grid.CellArray:
    """The cells within a narrow band along the pad's long axis through its centre (all cells if the band is empty)."""
    axis = _axis(pad)
    centre = pad.shape.centroid
    rows, columns = numpy.divmod(cells, cell_grid.nx)
    offset = numpy.abs(
        (cell_grid.min_x + columns * cell_grid.pitch - centre.x) * axis[1]
        - (cell_grid.min_y + rows * cell_grid.pitch - centre.y) * axis[0]
    )
    band = cells[offset <= constants.ROUTER_GRID_PITCH]
    return band if band.size else cells


def _spread_pair(cell_grid: grid.Grid, cells: grid.CellArray) -> list[int]:
    """Two cells that are as far apart as possible (deterministic)."""
    if cells.size == 0:
        return []
    rows, columns = numpy.divmod(cells, cell_grid.nx)
    first = int(numpy.lexsort((columns, rows))[0])
    second = first
    for _ in range(2):
        distance = (rows - rows[first]) ** 2 + (columns - columns[first]) ** 2
        second = int(numpy.argmax(distance))
        first, second = second, first
    return [int(cells[first]), int(cells[second])][:_LAND_VIAS]


def _bridge_to_lands(work: session.Session, net: str, home: int) -> None:
    """Connect slim pads straight along their axis to copper of the net that already reaches the plane."""
    checker = legal.SegmentChecker(work.store, net)
    rules = work.request.net_rules(net)
    for cluster in _pending_clusters(work, net, home):
        for pad in cluster:
            if pad.terminal is None or pad.connection is None or not access.is_fine_pitch(pad, work.store):
                continue
            track = _bridge_track(work, net, home, pad, checker, rules.track_width)
            if track is not None:
                work.add_track(track)
                break


def _bridge_track(
    work: session.Session,
    net: str,
    home: int,
    pad: items.CopperItem,
    checker: legal.SegmentChecker,
    width: float,
) -> pcb_models.TrackSpec | None:
    start = pad.connection
    assert start is not None
    layer = pad.layers[0]
    targets = [
        other
        for cluster in _clusters(work, net)
        if _reaches_plane(work, home, cluster)
        for other in cluster
        if other.terminal is not None and layer in other.layers
    ]
    axis = _axis(pad)
    for side in _SIDES:
        corridor = shapely.geometry.LineString(
            [
                (start.x, start.y),
                (start.x + side * axis[0] * _ESCAPE_CORRIDOR, start.y + side * axis[1] * _ESCAPE_CORRIDOR),
            ]
        )
        for target in targets:
            end = _bridge_end(corridor, target, (side * axis[0], side * axis[1]), start)
            if end is not None and checker.segment_ok(layer, start, end):
                return pcb_models.TrackSpec(net=net, layer=grid.LAYER_BY_INDEX[layer], start=start, end=end, width=width)
    return None


def _bridge_end(
    corridor: geometry.Geometry,
    target: items.CopperItem,
    direction: tuple[float, float],
    start: base_models.BoardPoint,
) -> base_models.BoardPoint | None:
    """Where a bridge along the corridor ends inside the target copper (None when it does not reach it)."""
    hit = corridor.intersection(target.shape)
    if hit.is_empty:
        return None
    points = list(hit.coords) if hit.geom_type == "LineString" else [hit.coords[0]]
    entry = min(points, key=lambda point: math.hypot(point[0] - start.x, point[1] - start.y))
    end = base_models.BoardPoint(
        x=entry[0] + direction[0] * _BRIDGE_DEPTH, y=entry[1] + direction[1] * _BRIDGE_DEPTH
    )
    if target.shape.buffer(_CONTAIN_TOLERANCE).contains(shapely.geometry.Point(end.x, end.y)):
        return end
    return base_models.BoardPoint(x=entry[0], y=entry[1])


def _axis(pad: items.CopperItem) -> tuple[float, float]:
    corners = list(pad.shape.minimum_rotated_rectangle.exterior.coords)
    first = (corners[1][0] - corners[0][0], corners[1][1] - corners[0][1])
    second = (corners[2][0] - corners[1][0], corners[2][1] - corners[1][1])
    along = first if math.hypot(*first) >= math.hypot(*second) else second
    length = math.hypot(*along)
    return along[0] / length, along[1] / length


def _connect_cluster(work: session.Session, net: str, home: int, cluster: list[items.CopperItem]) -> str | None:
    net_fields = work.builder.build(net, plane_via=True)
    checker = legal.SegmentChecker(work.store, net)
    seeds: list[search.Seed] = []
    prefixes: dict[int, list[base_models.BoardPoint]] = {}
    for pad in cluster:
        if pad.terminal is None:
            continue
        terminal = access.Terminal(net=net, reference=pad.terminal[0], name=pad.terminal[1], pads=[pad])
        reach = access.accesses(terminal, net_fields, checker, work.store)
        seeds.extend(reach.seeds)
        prefixes.update(reach.prefixes)
    label = ", ".join(f"{pad.terminal[0]}.{pad.terminal[1]}" for pad in cluster if pad.terminal is not None)
    if not seeds:
        return f"plane pad {label} has no free access"
    goals = _plane_goal_nodes(work, net, home, net_fields, cluster)
    pad_layers = {tuple(pad.layers) for pad in cluster if pad.terminal is not None}
    single_layer = pad_layers.pop() if len(pad_layers) == 1 else ()
    connection = session.Connection(
        seeds=seeds,
        start_prefixes=prefixes,
        goals=sorted(goals),
        goal_prefixes={},
        via_cost=constants.ROUTER_PLANE_VIA_COST,
        extra=_escape_costs(work, net).tobytes(),
        back_penalty=False,
        goal_layer=grid.LAYER_COUNT - 1 - single_layer[0] if len(single_layer) == 1 else None,
    )
    problem = work.connect(net, connection, net_fields, checker)
    return None if problem is None else f"plane pad {label}: {problem}"


def _plane_goal_nodes(
    work: session.Session, net: str, home: int, net_fields: fields.NetFields, cluster: list[items.CopperItem]
) -> set[int]:
    own = {item.key for item in cluster}
    goals: set[int] = set()
    for other_cluster in _clusters(work, net):
        if not _reaches_plane(work, home, other_cluster) or any(item.key in own for item in other_cluster):
            continue
        for item in other_cluster:
            filled = work.grid.fill(item.shape)
            for layer in item.layers:
                cells = filled[~net_fields.blocked[layer][filled]]
                goals.update((layer * work.grid.cells + cells).tolist())
    return goals


def _escape_costs(work: session.Session, net: str) -> numpy.ndarray:
    """Per node costs that keep the escape zones of other nets' pads free (both layers)."""
    cost = numpy.zeros((grid.LAYER_COUNT, work.grid.cells), dtype=numpy.uint8)
    for item in work.store.all_items():
        if item.net == net or item.terminal is None or item.connection is None:
            continue
        zone = shapely.geometry.Point(item.connection.x, item.connection.y).buffer(constants.ROUTER_ESCAPE_RADIUS)
        if access.is_fine_pitch(item, work.store):
            axis = _axis(item)
            reach = _ESCAPE_CORRIDOR
            line = shapely.geometry.LineString(
                [
                    (item.connection.x - axis[0] * reach, item.connection.y - axis[1] * reach),
                    (item.connection.x + axis[0] * reach, item.connection.y + axis[1] * reach),
                ]
            )
            zone = shapely.ops.unary_union([zone, line.buffer(work.request.net_rules(net).track_width)])
        cells = work.grid.fill(zone)
        for layer in item.layers:
            cost[layer][cells] = constants.ROUTER_ESCAPE_COST
    return cost.reshape(-1)

