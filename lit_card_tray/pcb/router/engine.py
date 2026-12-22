"""The router: plane-net fan-out first, then the routed nets in a deterministic order with retries and rip-up."""

import time

from lit_card_tray import constants
from lit_card_tray.pcb import models as pcb_models
from lit_card_tray.pcb.router import access, geometry, models, planes, pour, session

_POUR_ROUNDS = 8
"""Most rounds of island joining over all plane nets (a join of one net can cut the pour of another)."""


def route(
    request: models.RouterRequest, *, max_expansions: int | None = None, repair_expansions: int | None = None
) -> models.RouterResult:
    """Route every net of the request. Nets that cannot be completed are reported and carry no copper.

    The plane nets are fanned out first. The routed nets follow in order of priority and decreasing extent.
    A net that fails is routed again later in the run; nets that still fail make the whole run repeat with
    them earlier in the order (nets that failed more often go earlier still). The pass with the fewest
    failures is repaired by retrying the failed nets and, if that does not help, by removing the routed
    nets in their way and routing them again afterwards. The same request always gives the same result.

    ``max_expansions`` and ``repair_expansions`` replace the search effort limits of a connection in the routing passes
    and in the repair (``constants.ROUTER_MAX_EXPANSIONS`` and ``constants.ROUTER_REPAIR_EXPANSIONS`` when None). A board
    whose nets reach across the whole board needs a higher limit: with a large target area the search has no useful
    estimate of the distance to go.
    """
    started = time.monotonic()
    priority = {net.name: net.priority for net in request.nets}
    order = _initial_order(request)
    trouble: dict[str, int] = {}
    best: tuple[session.Session, dict[str, str]] | None = None
    for _ in range(constants.ROUTER_PASSES):
        work = session.Session(request)
        if max_expansions is not None:
            work.max_expansions = max_expansions
        failures = _fan_out_planes(work)
        failures.update(_first_pass(work, order))
        if best is None or len(failures) < len(best[1]):
            best = (work, failures)
        if not failures:
            break
        for net in failures:
            trouble[net] = trouble.get(net, 0) + 1
        order = sorted(order, key=lambda net: (-priority[net], -trouble.get(net, 0), order.index(net)))
    assert best is not None
    work, failures = best
    failures = _repair(work, failures, order, repair_expansions or constants.ROUTER_REPAIR_EXPANSIONS)
    failures.update(_join_pours(work, order))
    return _result(request, work, failures, time.monotonic() - started)


###### PRIVATE ######


def _initial_order(request: models.RouterRequest) -> list[str]:
    work = session.Session(request)
    routed = [net for net in request.nets if net.kind == models.NetKind.ROUTED]
    ordered = sorted(routed, key=lambda net: (-net.priority, -_span(work, net.name), net.name))
    return [net.name for net in ordered]


def _span(work: session.Session, net: str) -> float:
    terminals = access.terminals_of(work.store, net)
    if len(terminals) < 2:
        return 0.0
    xs = [terminal.centre.x for terminal in terminals]
    ys = [terminal.centre.y for terminal in terminals]
    return (max(xs) - min(xs)) + (max(ys) - min(ys))


def _fan_out_planes(work: session.Session) -> dict[str, str]:
    failures: dict[str, str] = {}
    for net in work.request.nets:
        if net.kind == models.NetKind.PLANE:
            problems = planes.fan_out(work, net.name)
            if problems:
                failures[net.name] = "; ".join(problems)
    return failures


def _join_pours(work: session.Session, order: list[str]) -> dict[str, str]:
    """Connect copper of the plane nets that the cut up pour leaves isolated.

    An island that no track can reach is joined through the copper of other nets: the nets in the way are
    removed, the island is joined, and the removed nets are routed again. The state with the fewest failures is kept.
    """
    plane = _pour_failures(work)
    routed: dict[str, str] = {}
    best = (work.snapshot(), dict(plane), dict(routed))
    best_score = _pour_score(work, plane, routed)
    displaced: dict[str, int] = {}
    for _ in range(2 * constants.ROUTER_REPAIR_STEPS):
        if not plane or not _displace_for_pour(work, plane, routed, displaced):
            break
        _retry(work, routed, order)
        plane = _pour_failures(work)
        score = _pour_score(work, plane, routed)
        if score < best_score:
            best, best_score = (work.snapshot(), dict(plane), dict(routed)), score
    work.restore(best[0])
    return {**best[1], **best[2]}


def _pour_score(work: session.Session, plane: dict[str, str], routed: dict[str, str]) -> int:
    """Failed routed nets (each weighs as much as ten islands) plus the islands left in the plane nets."""
    islands = sum(pour.island_count(work, net) for net in plane)
    return 10 * len(routed) + islands


def _pour_failures(work: session.Session) -> dict[str, str]:
    """Join the islands of every plane net; returns why each net that stays apart could not be joined.

    The tracks that join one net can cut the pour of another, so all plane nets are visited again until a whole
    round adds no copper.
    """
    plane_nets = [net.name for net in work.request.nets if net.kind == models.NetKind.PLANE]
    for _ in range(_POUR_ROUNDS):
        before = _copper_count(work, plane_nets)
        failures: dict[str, str] = {}
        for net in plane_nets:
            reason = pour.join_islands(work, net)
            if reason is not None:
                failures[net] = reason
        if _copper_count(work, plane_nets) == before:
            return failures
    return {net: f"pour islands keep appearing after {_POUR_ROUNDS} rounds of joining" for net in plane_nets}


def _copper_count(work: session.Session, nets: list[str]) -> int:
    return sum(len(work.tracks(net)) + len(work.vias(net)) for net in nets)


def _displace_for_pour(
    work: session.Session, plane: dict[str, str], routed: dict[str, str], displaced: dict[str, int]
) -> bool:
    """Remove the routed nets in the way of the first island of a plane net with a way through them, and join it.

    The removed nets are added to ``routed`` (to be routed again by the caller). Returns whether any net was displaced.
    """
    for net in plane:
        before = work.snapshot()
        if pour.join_one_island(work, net, relaxed=True) is not None:
            work.restore(before)
            continue
        blockers = work.blockers(net)
        work.restore(before)
        if not blockers or len(blockers) > constants.ROUTER_MAX_RIPUP:
            continue
        if any(displaced.get(blocker, 0) >= constants.ROUTER_MAX_DISPLACEMENTS for blocker in blockers):
            continue
        for blocker in blockers:
            work.remove_net(blocker)
            displaced[blocker] = displaced.get(blocker, 0) + 1
            routed[blocker] = "displaced"
        pour.join_one_island(work, net)
        return True
    return False


def _first_pass(work: session.Session, order: list[str]) -> dict[str, str]:
    failures: dict[str, str] = {}
    for net in order:
        reason = work.route_net(net)
        if reason is not None:
            failures[net] = reason
    return failures


def _repair(
    work: session.Session, failures: dict[str, str], order: list[str], expansions: int
) -> dict[str, str]:
    """Complete failed nets by retrying them and by displacing the nets in their way.

    A net that still fails is routed through the copper of the other nets at a high cost; the nets it
    crosses are removed, the net is routed again, and the removed nets join the failed ones and are
    retried in turn. A net is displaced at most ``constants.ROUTER_MAX_DISPLACEMENTS`` times. The state
    with the fewest failed nets is kept.
    """
    failures = dict(failures)
    work.max_expansions = expansions
    displaced: dict[str, int] = {}
    best = (work.snapshot(), dict(failures))
    for _ in range(constants.ROUTER_REPAIR_STEPS):
        _retry(work, failures, order)
        if len(failures) < len(best[1]):
            best = (work.snapshot(), dict(failures))
        if not failures or not _displace(work, failures, displaced, order):
            break
    if len(failures) < len(best[1]):
        best = (work.snapshot(), dict(failures))
    work.restore(best[0])
    return best[1]


def _retry(work: session.Session, failures: dict[str, str], order: list[str]) -> None:
    """Route the failed nets again, in routing order (other nets have changed meanwhile)."""
    for net in sorted(failures, key=order.index):
        reason = work.route_net(net)
        if reason is None:
            del failures[net]
        else:
            failures[net] = reason


def _displace(
    work: session.Session, failures: dict[str, str], displaced: dict[str, int], order: list[str]
) -> bool:
    """Make room for the first failed net that has a way through the routed copper of other nets.

    Returns whether any net was displaced.
    """
    for net in sorted(failures, key=order.index):
        if work.route_net(net, relaxed=True) is not None:
            continue
        blockers = work.blockers(net)
        work.remove_net(net)
        if not blockers or len(blockers) > constants.ROUTER_MAX_RIPUP:
            continue
        if any(displaced.get(blocker, 0) >= constants.ROUTER_MAX_DISPLACEMENTS for blocker in blockers):
            continue
        for blocker in blockers:
            work.remove_net(blocker)
            displaced[blocker] = displaced.get(blocker, 0) + 1
            failures[blocker] = "displaced"
        reason = work.route_net(net)
        if reason is None:
            del failures[net]
        else:
            failures[net] = reason
        return True
    return False


def _result(
    request: models.RouterRequest, work: session.Session, failures: dict[str, str], runtime: float
) -> models.RouterResult:
    tracks: list[pcb_models.TrackSpec] = []
    vias: list[pcb_models.ViaSpec] = []
    lengths: list[models.NetLength] = []
    for net in request.nets:
        net_tracks = work.tracks(net.name)
        tracks.extend(net_tracks)
        vias.extend(work.vias(net.name))
        lengths.append(models.NetLength(net=net.name, length=sum(geometry.track_length(track) for track in net_tracks)))
    return models.RouterResult(
        tracks=tracks,
        vias=vias,
        failures=[models.FailedNet(net=name, reason=reason) for name, reason in sorted(failures.items())],
        statistics=models.RouterStatistics(lengths=lengths, via_count=len(vias), runtime_seconds=runtime),
    )
