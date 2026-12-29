# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false
# (shapely ships incomplete type information; this file only calls it)
"""Side view outlines of the jig as shapely geometry, shared by the checks and the section picture."""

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


def index_recess(plan: models.JigPlan, radius: float) -> shapely.geometry.base.BaseGeometry:
    """The arc-shaped recess: the hulls of the counterbores of neighbouring index holes."""
    discs = [disc((hole.x, hole.z), radius) for hole in plan.index_holes]
    return shapely.union_all(
        [shapely.GeometryCollection([first, second]).convex_hull for first, second in zip(discs, discs[1:])]
    )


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
        "spring bar": plan.spring.outline.corners,
        "spring bump": plan.spring.bump_outline,
    }
