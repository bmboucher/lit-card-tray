# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false
# (shapely ships incomplete type information; this file only calls it)
"""Side view outlines of the jig as shapely geometry, shared by the checks and the section picture."""

import itertools
import math

import shapely
import shapely.geometry.base
import shapely.geometry.polygon

from lit_card_tray.bevel_jig import models

_CIRCLE_QUARTER_SEGMENTS: int = 64
"""Segments per quarter circle of the discs of the outlines."""


def disc(center: models.PlanePoint, radius: float) -> shapely.Polygon:
    """A circle as a polygon."""
    return shapely.Point(center).buffer(radius, quad_segs=_CIRCLE_QUARTER_SEGMENTS)


def cheek_outline(plan: models.JigPlan) -> shapely.Polygon:
    """Outline of a cheek with its two feet in (x, z), counter-clockwise."""
    base = plan.base
    shapes = [shapely.Polygon(points) for points in (base.cheek_corners, base.front_foot.corners, base.rear_foot.corners)]
    outline = shapely.union_all(shapes)
    assert isinstance(outline, shapely.Polygon)
    return shapely.geometry.polygon.orient(outline)


def recess(centers: list[models.PlanePoint], radius: float) -> shapely.geometry.base.BaseGeometry:
    """The arc-shaped slot through hole centres: the union of the hulls of neighbouring discs."""
    discs = [disc(center, radius) for center in centers]
    return shapely.union_all([shapely.union(first, second).convex_hull for first, second in itertools.pairwise(discs)])


def index_recess(plan: models.JigPlan, radius: float) -> shapely.geometry.base.BaseGeometry:
    """The recess of the index screws in a cheek."""
    return recess([(hole.x, hole.z) for hole in plan.index_holes], radius)


def first_meeting(
    start: models.PlanePoint, toward: models.PlanePoint, area: shapely.geometry.base.BaseGeometry
) -> models.PlanePoint:
    """Where the straight line from a point outside an area toward a point inside it first meets the area."""
    shared = shapely.LineString([start, toward]).intersection(area)
    points = shapely.get_coordinates(shared)
    nearest = min(((float(x), float(z)) for x, z in points), key=lambda point: math.dist(point, start))
    return nearest


def posed(plan: models.JigPlan, angle: float, points: list[models.PlanePoint]) -> list[models.PlanePoint]:
    """Carrier frame points (u, v) in the base frame (x, z) at a setting."""
    return [plan.to_base(angle, u, v) for u, v in points]


def assembly_outlines(plan: models.JigPlan) -> dict[str, list[models.PlanePoint]]:
    """Side views (u, v) of everything that turns with the carrier, by name."""
    return {
        "carrier": plan.carrier_profile,
        "ledge": plan.ledge.corners,
        "coarse stop bar": plan.stop_bar_coarse.outline.corners,
        "fine stop bar": plan.stop_bar_fine.outline.corners,
        "coarse label": plan.stop_bar_coarse.text_outline.corners,
        "fine label": plan.stop_bar_fine.text_outline.corners,
        "spring bar": plan.spring.outline.corners,
        "spring bump": plan.spring.bump_outline,
    }
