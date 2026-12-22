# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false, reportAttributeAccessIssue=false, reportArgumentType=false
# (shapely ships incomplete type information; this module only calls it)
"""Independent check of a routing result with exact shapely geometry (it does not use the router's grid)."""

import numpy
import shapely
import shapely.strtree

from lit_card_tray import constants
from lit_card_tray.pcb import models as pcb_models
from lit_card_tray.pcb.router import checker_vias, elements, geometry
from lit_card_tray.pcb.router import models as router_models

_TOLERANCE = constants.ROUTER_CHECK_TOLERANCE
_COPPER_LAYERS = (pcb_models.Layer.FRONT_COPPER, pcb_models.Layer.BACK_COPPER)


def check(request: router_models.RouterRequest, result: router_models.RouterResult) -> list[router_models.Problem]:
    """All rule violations of the request's pads, kept copper and the result's copper (empty when clean)."""
    problems = _declared_nets(request, result)
    if problems:
        return problems
    parts = elements.build_elements(request, result)
    problems += _track_rules(request, result)
    problems += _clearances(request, parts)
    problems += _connectivity(request, parts)
    problems += _edges(request, parts)
    problems += _keepouts(request, parts)
    problems += checker_vias.via_problems(request, parts)
    problems += checker_vias.angle_problems(parts)
    return problems


###### PRIVATE ######


def _declared_nets(request: router_models.RouterRequest, result: router_models.RouterResult) -> list[router_models.Problem]:
    declared = {net.name for net in request.nets}
    used = {track.net for track in result.tracks} | {via.net for via in result.vias}
    return [
        router_models.Problem(kind=router_models.ProblemKind.UNKNOWN_NET, nets=[name], message=f"net {name!r} is not declared")
        for name in sorted(used - declared)
    ]


def _track_rules(request: router_models.RouterRequest, result: router_models.RouterResult) -> list[router_models.Problem]:
    problems: list[router_models.Problem] = []
    seen: set[tuple[str, str, float, float, float, float]] = set()
    for track in result.tracks:
        label = f"track ({track.start.x:.3f}, {track.start.y:.3f})-({track.end.x:.3f}, {track.end.y:.3f}) on {track.layer.value}"
        if geometry.track_length(track) < _TOLERANCE:
            problems.append(_problem(router_models.ProblemKind.DEGENERATE_TRACK, [track.net], f"{label} has no length"))
        key = (track.net, track.layer.value, *sorted([(track.start.x, track.start.y), (track.end.x, track.end.y)])[0], *sorted([(track.start.x, track.start.y), (track.end.x, track.end.y)])[1])
        if key in seen:
            problems.append(_problem(router_models.ProblemKind.DEGENERATE_TRACK, [track.net], f"{label} is duplicated"))
        seen.add(key)
        if track.width < request.net_rules(track.net).track_width - _TOLERANCE:
            problems.append(_problem(router_models.ProblemKind.TRACK_WIDTH, [track.net], f"{label} is too narrow"))
    return problems


def _clearances(request: router_models.RouterRequest, parts: list[elements.Element]) -> list[router_models.Problem]:
    problems: list[router_models.Problem] = []
    rules = {net.name: net.clearance for net in request.nets}
    reach = max(rules.values(), default=0.0)
    reported: set[tuple[int, int]] = set()
    for layer in _COPPER_LAYERS:
        on_layer = [part for part in parts if layer in part.layers]
        if not on_layer:
            continue
        tree = shapely.strtree.STRtree([part.shape for part in on_layer])
        first, second = tree.query(numpy.array([part.shape for part in on_layer], dtype=object), predicate="dwithin", distance=reach)
        for i, j in zip(first.tolist(), second.tolist(), strict=True):
            left, right = on_layer[i], on_layer[j]
            pair = (left.number, right.number)
            if i >= j or pair in reported or left.net == right.net or (left.net is None and right.net is None):
                continue
            reported.add(pair)
            needed = max(rules.get(left.net or "", 0.0), rules.get(right.net or "", 0.0))
            distance = left.shape.distance(right.shape)
            if distance < needed - _TOLERANCE:
                kind = router_models.ProblemKind.SHORT if distance < _TOLERANCE else router_models.ProblemKind.CLEARANCE
                problems.append(
                    _problem(
                        kind,
                        [name for name in (left.net, right.net) if name],
                        f"{left.label} ({left.net}) and {right.label} ({right.net}) on {layer.value}: {distance:.4f} < {needed}",
                    )
                )
    return problems


def _connectivity(request: router_models.RouterRequest, parts: list[elements.Element]) -> list[router_models.Problem]:
    problems: list[router_models.Problem] = []
    for rules in request.nets:
        members = [part for part in parts if part.net == rules.name]
        component = _components(members)
        pads = [part for part in members if part.kind == elements.ElementKind.PAD]
        if rules.kind == router_models.NetKind.ROUTED:
            roots: dict[int, str] = {}
            for pad in pads:
                roots.setdefault(component[pad.number], pad.label)
            if len(roots) > 1:
                problems.append(_problem(router_models.ProblemKind.OPEN, [rules.name], f"net {rules.name} is split into {len(roots)} parts: {sorted(roots.values())}"))
        else:
            assert rules.effective_pour_layer is not None
            problems += _plane_problems(rules.name, rules.effective_pour_layer, members, component)
    return problems


def _plane_problems(
    net: str,
    pour_layer: pcb_models.Layer,
    members: list[elements.Element],
    component: dict[int, int],
) -> list[router_models.Problem]:
    reaching = {
        component[part.number]
        for part in members
        if part.kind == elements.ElementKind.VIA or pour_layer in part.layers
    }
    return [
        _problem(router_models.ProblemKind.PLANE_VIA, [net], f"{part.label} of plane net {net} does not reach a via or the {pour_layer.value} pour")
        for part in members
        if part.kind == elements.ElementKind.PAD and component[part.number] not in reaching
    ]


def _components(members: list[elements.Element]) -> dict[int, int]:
    parent = {part.number: part.number for part in members}

    def find(number: int) -> int:
        while parent[number] != number:
            parent[number] = parent[parent[number]]
            number = parent[number]
        return number

    for layer in _COPPER_LAYERS:
        on_layer = [part for part in members if layer in part.layers]
        if not on_layer:
            continue
        tree = shapely.strtree.STRtree([part.shape for part in on_layer])
        first, second = tree.query([part.shape for part in on_layer], predicate="intersects")
        for i, j in zip(first.tolist(), second.tolist(), strict=True):
            parent[find(on_layer[i].number)] = find(on_layer[j].number)
    by_terminal: dict[tuple[str, str], int] = {}
    for part in members:
        if part.terminal is not None:
            root = by_terminal.setdefault(part.terminal, part.number)
            parent[find(part.number)] = find(root)
    return {number: find(number) for number in parent}


def _edges(request: router_models.RouterRequest, parts: list[elements.Element]) -> list[router_models.Problem]:
    board = geometry.rectangle(request.board)
    problems: list[router_models.Problem] = []
    for part in parts:
        if part.kind == elements.ElementKind.PAD:
            continue
        if not board.contains(part.shape) or board.exterior.distance(part.shape) < request.edge_clearance - _TOLERANCE:
            problems.append(_problem(router_models.ProblemKind.EDGE, [part.net or ""], f"{part.label} is too close to the board edge"))
    return problems


def _keepouts(request: router_models.RouterRequest, parts: list[elements.Element]) -> list[router_models.Problem]:
    problems: list[router_models.Problem] = []
    for keepout in request.keepouts:
        area = geometry.polygon_from_points(keepout.outline)
        for part in parts:
            if not part.new or part.net in keepout.exempt_nets:
                continue
            restricted = keepout.no_vias if part.kind == elements.ElementKind.VIA else keepout.no_tracks
            if part.kind == elements.ElementKind.PAD or not restricted:
                continue
            if not set(part.layers) & set(keepout.layers):
                continue
            if part.shape.intersection(area).area > _TOLERANCE**2:
                problems.append(_problem(router_models.ProblemKind.KEEPOUT, [part.net or ""], f"{part.label} is inside a keep-out"))
    return problems


def _problem(kind: router_models.ProblemKind, nets: list[str], message: str) -> router_models.Problem:
    return router_models.Problem(kind=kind, nets=nets, message=message)
