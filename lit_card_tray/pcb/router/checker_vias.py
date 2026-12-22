# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false, reportAttributeAccessIssue=false, reportArgumentType=false
# (shapely ships incomplete type information; this module only calls it)
"""Checker rules about vias (solderable areas, drill spacing, plane rectangle) and about angles between tracks."""

import math

import shapely.geometry

from lit_card_tray import constants
from lit_card_tray.pcb.router import elements, geometry
from lit_card_tray.pcb.router import models as router_models

_TOLERANCE = constants.ROUTER_CHECK_TOLERANCE
_KEY_DIGITS = 5
_MINIMUM_JOINT_SEGMENTS = 2


def via_problems(request: router_models.RouterRequest, parts: list[elements.Element]) -> list[router_models.Problem]:
    """Violations of the via rules by the vias of the result."""
    problems: list[router_models.Problem] = []
    plane_nets = {net.name for net in request.nets if net.kind == router_models.NetKind.PLANE}
    plane = geometry.rectangle(request.plane_area) if request.plane_area is not None else None
    drills = [part for part in parts if part.drill is not None and part.centre is not None]
    for via in parts:
        if via.kind != elements.ElementKind.VIA or not via.new:
            continue
        nets = [via.net or ""]
        for other in parts:
            if other.solderable is not None and not other.solderable.is_empty:
                if via.shape.intersection(other.solderable).area > _TOLERANCE**2:
                    problems.append(_problem(router_models.ProblemKind.VIA_ON_SOLDERABLE_AREA, nets, f"{via.label} overlaps the solderable area of {other.label}"))
        for other in drills:
            if other.number != via.number and _drill_gap(via, other) < constants.ROUTER_MIN_DRILL_GAP - _TOLERANCE:
                problems.append(_problem(router_models.ProblemKind.DRILL_SPACING, nets, f"{via.label} drills too close to {other.label}"))
        if plane is not None and via.net in plane_nets and not plane.buffer(_TOLERANCE).contains(via.shape):
            problems.append(_problem(router_models.ProblemKind.PLANE_VIA, nets, f"{via.label} of a plane net is outside the plane rectangle"))
    return problems


def angle_problems(parts: list[elements.Element]) -> list[router_models.Problem]:
    """Acute angles where exactly two tracks of a net meet away from pads and vias."""
    problems: list[router_models.Problem] = []
    joints: dict[tuple[str, str, float, float], list[elements.Element]] = {}
    for part in parts:
        if part.track is None:
            continue
        for end in (part.track.start, part.track.end):
            key = (part.track.net, part.track.layer.value, round(end.x, _KEY_DIGITS), round(end.y, _KEY_DIGITS))
            joints.setdefault(key, []).append(part)
    for (net, layer_name, joint_x, joint_y), meeting in joints.items():
        if len(meeting) != _MINIMUM_JOINT_SEGMENTS or _covered(parts, net, layer_name, joint_x, joint_y):
            continue
        first, second = (_away_vector(part, joint_x, joint_y) for part in meeting)
        scale = math.hypot(*first) * math.hypot(*second)
        if scale > _TOLERANCE and (first[0] * second[0] + first[1] * second[1]) / scale > _TOLERANCE:
            message = f"acute angle between tracks of {net} at ({joint_x}, {joint_y}) on {layer_name}"
            problems.append(_problem(router_models.ProblemKind.ANGLE, [net], message))
    return problems


###### PRIVATE ######


def _drill_gap(via: elements.Element, other: elements.Element) -> float:
    assert via.centre is not None and other.centre is not None and via.drill is not None and other.drill is not None
    distance = math.hypot(via.centre.x - other.centre.x, via.centre.y - other.centre.y)
    return distance - (via.drill + other.drill) / 2


def _covered(parts: list[elements.Element], net: str, layer_name: str, joint_x: float, joint_y: float) -> bool:
    point = shapely.geometry.Point(joint_x, joint_y)
    return any(
        part.net == net
        and part.track is None
        and any(layer.value == layer_name for layer in part.layers)
        and part.shape.buffer(_TOLERANCE).contains(point)
        for part in parts
    )


def _away_vector(part: elements.Element, joint_x: float, joint_y: float) -> tuple[float, float]:
    assert part.track is not None
    start, end = part.track.start, part.track.end
    if round(start.x, _KEY_DIGITS) == joint_x and round(start.y, _KEY_DIGITS) == joint_y:
        return end.x - start.x, end.y - start.y
    return start.x - end.x, start.y - end.y


def _problem(kind: router_models.ProblemKind, nets: list[str], message: str) -> router_models.Problem:
    return router_models.Problem(kind=kind, nets=nets, message=message)
