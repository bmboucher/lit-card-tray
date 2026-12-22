# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false, reportAttributeAccessIssue=false, reportArgumentType=false
# (shapely ships incomplete type information; this module only calls it)
"""Shapely geometry of pads, tracks, vias and rectangles, shared by the router and the checker."""

import math

import shapely
import shapely.affinity
import shapely.geometry

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.pcb import models as pcb_models

type Polygon = shapely.geometry.Polygon
"""A shapely polygon."""

type Geometry = shapely.geometry.base.BaseGeometry
"""Any shapely geometry."""


def polygon_from_points(points: list[base_models.BoardPoint]) -> Polygon:
    """The polygon through the given outline points (empty polygon for fewer than three points)."""
    if len(points) < 3:
        return shapely.geometry.Polygon()
    return shapely.geometry.Polygon([(point.x, point.y) for point in points])


def points_from_polygon(polygon: Polygon) -> list[base_models.BoardPoint]:
    """Outline points of a polygon's exterior ring, without the closing repeat."""
    if polygon.is_empty:
        return []
    return [base_models.BoardPoint(x=corner_x, y=corner_y) for corner_x, corner_y in list(polygon.exterior.coords)[:-1]]


def rectangle(box: pcb_models.BoundingBox) -> Polygon:
    """The rectangle of a bounding box."""
    return shapely.geometry.box(box.min_x, box.min_y, box.max_x, box.max_y)


def pad_polygon(
    shape: pcb_models.PadShape, size: base_models.BoardPoint, rotation: float
) -> Polygon:
    """Outline of a pad centred on the origin, turned counter-clockwise by ``rotation`` degrees."""
    half_x = size.x / 2
    half_y = size.y / 2
    if shape == pcb_models.PadShape.RECT:
        outline = shapely.geometry.box(-half_x, -half_y, half_x, half_y)
    elif shape == pcb_models.PadShape.ROUNDRECT:
        radius = min(size.x, size.y) * constants.ROUTER_ROUNDRECT_RATIO
        inner = shapely.geometry.box(-half_x + radius, -half_y + radius, half_x - radius, half_y - radius)
        outline = inner.buffer(radius, quad_segs=constants.ROUTER_ARC_SEGMENTS)
    elif shape == pcb_models.PadShape.CIRCLE:
        outline = shapely.geometry.Point(0.0, 0.0).buffer(half_x, quad_segs=constants.ROUTER_ARC_SEGMENTS)
    else:
        radius = min(half_x, half_y)
        spine = shapely.geometry.LineString([(-(half_x - radius), -(half_y - radius)), (half_x - radius, half_y - radius)])
        outline = spine.buffer(radius, quad_segs=constants.ROUTER_ARC_SEGMENTS)
    return shapely.affinity.rotate(outline, rotation, origin=(0.0, 0.0))


def track_polygon(track: pcb_models.TrackSpec) -> Polygon:
    """Copper of a track, with round end caps."""
    return segment_polygon(track.start, track.end, track.width)


def segment_polygon(start: base_models.BoardPoint, end: base_models.BoardPoint, width: float) -> Polygon:
    """Copper of a straight track between two points."""
    line = shapely.geometry.LineString([(start.x, start.y), (end.x, end.y)])
    return line.buffer(width / 2, quad_segs=constants.ROUTER_ARC_SEGMENTS)


def disc(center: base_models.BoardPoint, diameter: float) -> Polygon:
    """A round copper area such as a via."""
    return shapely.geometry.Point(center.x, center.y).buffer(diameter / 2, quad_segs=constants.ROUTER_ARC_SEGMENTS)


def track_length(track: pcb_models.TrackSpec) -> float:
    """Length of a track's centre line."""
    return math.hypot(track.end.x - track.start.x, track.end.y - track.start.y)
