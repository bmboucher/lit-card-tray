# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false, reportAttributeAccessIssue=false, reportArgumentType=false
# (shapely ships incomplete type information; this module only calls it)
"""Turning grid paths into clean polylines: collinear merging, shortcuts, stubs and angle rules."""

import math

import pydantic
import shapely.geometry

from lit_card_tray import models as base_models
from lit_card_tray.pcb.router import grid, items, legal

_EPSILON = 1.0e-6
_ANGLE_TOLERANCE = 1.0e-9
_MINIMUM_PATH_POINTS = 2
_MAX_SHORTCUT_SPAN = 60
_MAX_JOG = 0.12
_PARALLEL_FACTOR = 1.0e3


class Polyline(pydantic.BaseModel):
    """A chain of straight tracks on one layer."""

    layer: int
    points: list[base_models.BoardPoint]
    protect_start: bool = False
    """The first segment is a lead along a pad's axis and must stay."""
    protect_end: bool = False


def split_nodes(
    nodes: list[int],
    cell_grid: grid.Grid,
    start_prefix: list[base_models.BoardPoint],
    end_suffix: list[base_models.BoardPoint],
) -> tuple[list[Polyline], list[base_models.BoardPoint]]:
    """Polylines per layer of a node path, and the positions of the vias between them."""
    polylines: list[Polyline] = []
    vias: list[base_models.BoardPoint] = []
    previous_layer = -1
    for node in nodes:
        layer, cell = divmod(node, cell_grid.cells)
        point = cell_grid.point(cell)
        if layer != previous_layer:
            if polylines:
                vias.append(point)
            polylines.append(Polyline(layer=layer, points=[]))
            previous_layer = layer
        polylines[-1].points.append(point)
    if start_prefix:
        polylines[0].points = [*start_prefix, *polylines[0].points]
        polylines[0].protect_start = True
    if end_suffix:
        polylines[-1].points = [*polylines[-1].points, *reversed(end_suffix)]
        polylines[-1].protect_end = True
    return polylines, vias


def merge_collinear(points: list[base_models.BoardPoint]) -> list[base_models.BoardPoint]:
    """Drop repeated points and middle points of straight runs."""
    cleaned: list[base_models.BoardPoint] = []
    for point in points:
        if cleaned and _distance(cleaned[-1], point) < _EPSILON:
            continue
        while len(cleaned) >= _MINIMUM_PATH_POINTS and _straight(cleaned[-2], cleaned[-1], point):
            cleaned.pop()
        cleaned.append(point)
    return cleaned


def simplify(polyline: Polyline, checker: legal.SegmentChecker) -> list[base_models.BoardPoint]:
    """Replace stretches of the polyline by a straight track or a single bend where that is legal."""
    points = merge_collinear(polyline.points)
    last = len(points) - 1
    result = [points[0]]
    index = 0
    while index < last:
        forced = (polyline.protect_start and index == 0) or (polyline.protect_end and index == last - 1)
        shortcut = None if forced else _best_shortcut(points, index, result, polyline, checker)
        if shortcut is None:
            result.append(points[index + 1])
            index += 1
        else:
            result.extend(shortcut[0])
            index = shortcut[1]
    return merge_collinear(result)


def turn_ok(
    first: base_models.BoardPoint, joint: base_models.BoardPoint, last: base_models.BoardPoint
) -> bool:
    """Whether the two segments meeting at ``joint`` do not form an acute angle."""
    ax, ay = joint.x - first.x, joint.y - first.y
    bx, by = last.x - joint.x, last.y - joint.y
    scale = math.hypot(ax, ay) * math.hypot(bx, by)
    return scale < _EPSILON or (ax * bx + ay * by) / scale >= -_ANGLE_TOLERANCE


def straighten_lead(
    points: list[base_models.BoardPoint],
    lead_start: base_models.BoardPoint,
    layer: int,
    checker: legal.SegmentChecker,
) -> list[base_models.BoardPoint]:
    """Remove the small sideways jog between the end of a lead and the first grid vertex.

    ``points[0]`` is the end of a straight lead that starts at ``lead_start``. The first grid vertex lies a
    fraction of a cell beside the lead's line; the vertex is dropped and the next corner is moved onto the line.
    The polyline is returned unchanged when that is not possible or not legal.
    """
    if len(points) < _MINIMUM_PATH_POINTS + 1:
        return points
    end = points[0]
    axis = (end.x - lead_start.x, end.y - lead_start.y)
    corner = None
    resume = 0
    for index in range(1, len(points) - 1):
        direction = (points[index + 1].x - points[index].x, points[index + 1].y - points[index].y)
        corner = _line_intersection(end, axis, points[index], direction)
        if corner is not None:
            resume = index + 1
            break
    if corner is None:
        return points
    along = (corner.x - end.x) * axis[0] + (corner.y - end.y) * axis[1]
    if along < -_EPSILON or _distance(corner, points[resume - 1]) > _MAX_JOG:
        return points
    candidate = [end, corner, *points[resume:]]
    candidate = merge_collinear(candidate)
    if len(candidate) < _MINIMUM_PATH_POINTS:
        return points
    if not turn_ok(lead_start, candidate[0], candidate[1]):
        return points
    if not all(checker.segment_ok(layer, candidate[index], candidate[index + 1]) for index in range(len(candidate) - 1)):
        return points
    return candidate


def stub_ok(
    layer: int,
    pad: items.CopperItem,
    connection: base_models.BoardPoint,
    first: base_models.BoardPoint,
    second: base_models.BoardPoint | None,
    checker: legal.SegmentChecker,
) -> bool:
    """Whether a track from the pad's connection point to ``first`` stays inside the pad and breaks no rule."""
    if _distance(connection, first) < _EPSILON:
        return False
    line = shapely.geometry.LineString([(connection.x, connection.y), (first.x, first.y)])
    if not pad.shape.buffer(_EPSILON).contains(line):
        return False
    if second is not None and not turn_ok(connection, first, second):
        return False
    return checker.segment_ok(layer, connection, first)


###### PRIVATE ######


def _distance(first: base_models.BoardPoint, second: base_models.BoardPoint) -> float:
    return math.hypot(second.x - first.x, second.y - first.y)


def _straight(first: base_models.BoardPoint, middle: base_models.BoardPoint, last: base_models.BoardPoint) -> bool:
    ax, ay = middle.x - first.x, middle.y - first.y
    bx, by = last.x - middle.x, last.y - middle.y
    cross = ax * by - ay * bx
    scale = math.hypot(ax, ay) * math.hypot(bx, by)
    return scale > 0 and abs(cross) / scale < _ANGLE_TOLERANCE and ax * bx + ay * by > 0


def _line_intersection(
    first_point: base_models.BoardPoint,
    first_direction: tuple[float, float],
    second_point: base_models.BoardPoint,
    second_direction: tuple[float, float],
) -> base_models.BoardPoint | None:
    determinant = first_direction[0] * second_direction[1] - first_direction[1] * second_direction[0]
    if abs(determinant) < _ANGLE_TOLERANCE * math.hypot(*first_direction) * math.hypot(*second_direction) * _PARALLEL_FACTOR:
        return None
    dx, dy = second_point.x - first_point.x, second_point.y - first_point.y
    scale = (dx * second_direction[1] - dy * second_direction[0]) / determinant
    return base_models.BoardPoint(x=first_point.x + scale * first_direction[0], y=first_point.y + scale * first_direction[1])


def _best_shortcut(
    points: list[base_models.BoardPoint],
    index: int,
    result: list[base_models.BoardPoint],
    polyline: Polyline,
    checker: legal.SegmentChecker,
) -> tuple[list[base_models.BoardPoint], int] | None:
    last = len(points) - 1
    limit = last - 1 if polyline.protect_end else last
    previous = result[-2] if len(result) > 1 else None
    for target in range(min(limit, index + _MAX_SHORTCUT_SPAN), index + 1, -1):
        following = points[target + 1] if target < last else None
        for route in _candidate_routes(points[index], points[target], previous):
            if len(route) >= target - index:
                continue
            if _route_ok(points[index], route, previous, following, polyline.layer, checker):
                return route, target
    return None


def _candidate_routes(
    start: base_models.BoardPoint, end: base_models.BoardPoint, previous: base_models.BoardPoint | None
) -> list[list[base_models.BoardPoint]]:
    dx, dy = end.x - start.x, end.y - start.y
    long_x, long_y = abs(dx), abs(dy)
    if long_x < _EPSILON or long_y < _EPSILON or abs(long_x - long_y) < _EPSILON:
        return [[end]]
    step_x = math.copysign(1.0, dx)
    step_y = math.copysign(1.0, dy)
    short = min(long_x, long_y)
    if long_x > long_y:
        straight_first = base_models.BoardPoint(x=start.x + step_x * (long_x - short), y=start.y)
        diagonal_first = base_models.BoardPoint(x=start.x + step_x * short, y=start.y + dy)
    else:
        straight_first = base_models.BoardPoint(x=start.x, y=start.y + step_y * (long_y - short))
        diagonal_first = base_models.BoardPoint(x=start.x + dx, y=start.y + step_y * short)
    routes = [[straight_first, end], [diagonal_first, end]]
    if previous is not None:
        routes.sort(key=lambda route: 0 if _straight(previous, start, route[0]) else 1)
    return routes


def _route_ok(
    start: base_models.BoardPoint,
    route: list[base_models.BoardPoint],
    previous: base_models.BoardPoint | None,
    following: base_models.BoardPoint | None,
    layer: int,
    checker: legal.SegmentChecker,
) -> bool:
    chain = [start, *route]
    if previous is not None and not turn_ok(previous, start, chain[1]):
        return False
    if following is not None and not turn_ok(chain[-2], chain[-1], following):
        return False
    if len(chain) == _MINIMUM_PATH_POINTS + 1 and not turn_ok(chain[0], chain[1], chain[2]):
        return False
    return all(checker.segment_ok(layer, chain[index], chain[index + 1]) for index in range(len(chain) - 1))
