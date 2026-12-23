"""
Every cavity of the spacer plan as a plan shape and a range of z, for measuring the walls between cavities.

The shapes are shapely geometries, which is why this module is not part of ``models``.
"""

import enum

import pydantic
import shapely.geometry
import shapely.geometry.base
import shapely.ops

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.jig import models, spacer


class FeatureKind(enum.StrEnum):
    """Kind of cavity in the spacer, for the wall checks."""

    GUIDE = "guide"
    COUNTERBORE = "counterbore"
    INSERT = "insert"
    RELIEF = "relief"


class Feature(pydantic.BaseModel, arbitrary_types_allowed=True):
    """One cavity of the spacer as a plan shape and a range of z, for measuring the walls between cavities."""

    name: str
    """Unique name, the kind followed by the names of what it serves."""
    kind: FeatureKind
    """Kind of the cavity."""
    members: list[str]
    """Pins that the cavity serves (guide holes and counterbores only); a guide hole may overlap the counterbore of its pin."""
    z_start: float
    """Lowest z of the cavity."""
    z_end: float
    """Highest z of the cavity."""
    opens_bottom: bool
    """Whether the cavity is open through the underside of the spacer (z = 0)."""
    opens_top: bool
    """Whether the cavity is open into the pocket (through the pocket floor)."""
    opens_front: bool
    """Whether the cavity is open through the front face of the spacer (lowest y)."""
    shape: shapely.geometry.base.BaseGeometry
    """Plan of the cavity."""


def of_plan(plan: models.SpacerPlan) -> list[Feature]:
    """Every cavity of the plan as a plan shape and a z range."""
    return [*_guide_features(plan), *_counterbore_features(plan), *_insert_features(plan), *_relief_features(plan)]


def rect_polygon(rect: base_models.Rect) -> shapely.geometry.Polygon:
    """A rectangle as a polygon."""
    return shapely.geometry.box(rect.x_span.start, rect.y_span.start, rect.x_span.end, rect.y_span.end)


###### PRIVATE ######


def _circle(center: base_models.BoardPoint, radius: float) -> shapely.geometry.Polygon:
    return shapely.geometry.Point(center.x, center.y).buffer(radius, quad_segs=constants.TEST_JIG_CIRCLE_SEGMENTS // 4)


def _guide_features(plan: models.SpacerPlan) -> list[Feature]:
    return [
        Feature(
            name=f"guide {pin.name}",
            kind=FeatureKind.GUIDE,
            members=[pin.name],
            z_start=0.0,
            z_end=plan.floor_height,
            opens_bottom=True,
            opens_top=True,
            opens_front=False,
            shape=_circle(pin.position, spacer.GUIDE_HOLE_RADIUS),
        )
        for pin in plan.pins
    ]


def _counterbore_features(plan: models.SpacerPlan) -> list[Feature]:
    return [
        Feature(
            name=f"counterbore {'+'.join(slot.pins)}",
            kind=FeatureKind.COUNTERBORE,
            members=slot.pins,
            z_start=0.0,
            z_end=constants.TEST_JIG_COUNTERBORE_DEPTH,
            opens_bottom=True,
            opens_top=False,
            opens_front=False,
            shape=_slot_shape(slot),
        )
        for slot in plan.counterbores
    ]


def _insert_features(plan: models.SpacerPlan) -> list[Feature]:
    features_found: list[Feature] = []
    for hole in plan.inserts:
        z_start, z_end = spacer.insert_z_range(plan, hole)
        features_found.append(
            Feature(
                name=f"insert {hole.name}",
                kind=FeatureKind.INSERT,
                members=[],
                z_start=z_start,
                z_end=z_end,
                opens_bottom=hole.face == models.InsertFace.UNDERSIDE,
                opens_top=hole.face == models.InsertFace.POCKET_FLOOR,
                opens_front=False,
                shape=_circle(hole.center, spacer.INSERT_HOLE_RADIUS),
            )
        )
    return features_found


def _relief_features(plan: models.SpacerPlan) -> list[Feature]:
    features_found: list[Feature] = []
    for relief in plan.reliefs:
        z_start, z_end = spacer.relief_z_range(plan, relief)
        is_slot = relief.kind == models.ReliefKind.WIRES
        features_found.append(
            Feature(
                name=f"relief {relief.name}",
                kind=FeatureKind.RELIEF,
                members=[],
                z_start=z_start,
                z_end=z_end,
                opens_bottom=is_slot,
                opens_top=True,
                opens_front=is_slot,
                shape=rect_polygon(relief.area),
            )
        )
    return features_found


def _slot_shape(slot: models.CounterboreSlot) -> shapely.geometry.base.BaseGeometry:
    circles = [_circle(center, spacer.COUNTERBORE_RADIUS) for center in slot.centers]
    if not slot.joins:
        return circles[0]
    return shapely.ops.unary_union([shapely.ops.unary_union([circles[first], circles[second]]).convex_hull for first, second in slot.joins])
