"""
The printed spacer as a plan of features: the body, the pocket, the pins' counterbores (joined where they would leave a
wall thinner than ``TEST_JIG_MIN_WALL``), the insert holes and the reliefs, all taken from ``geometry``.

The plan is turned into OpenSCAD source by ``scad`` and measured by ``checks`` (through ``features``).
"""

import itertools
import math

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.jig import geometry, models

GUIDE_HOLE_RADIUS: float = constants.TEST_JIG_GUIDE_HOLE_DIAMETER / 2
"""Radius of a guide hole."""

COUNTERBORE_RADIUS: float = constants.TEST_JIG_COUNTERBORE_DIAMETER / 2
"""Radius of a counterbore."""

INSERT_HOLE_RADIUS: float = constants.INSERT_HOLE_DIAMETER_VERTICAL / 2
"""Radius of an insert hole."""

JOIN_DISTANCE: float = constants.TEST_JIG_COUNTERBORE_DIAMETER + constants.TEST_JIG_MIN_WALL
"""Centre distance below which the wall between two counterbores is thinner than the thinnest printable wall."""


def build_plan() -> models.SpacerPlan:
    """The spacer for the current driver board contacts."""
    pins = geometry.pogo_pins()
    return models.SpacerPlan(
        body=geometry.spacer_outline(),
        pocket=geometry.pocket_outline(),
        height=geometry.spacer_height(),
        floor_height=constants.TEST_JIG_FLOOR_HEIGHT,
        pins=pins,
        counterbores=join_counterbores(pins),
        inserts=geometry.insert_holes(),
        reliefs=join_reliefs(geometry.reliefs()),
    )


def join_counterbores(pins: list[models.PogoPin]) -> list[models.CounterboreSlot]:
    """One recess per group of pins. Two pins closer than ``JOIN_DISTANCE`` are joined, and so is everything joined to
    either of them; a pin with no close neighbour gets a round counterbore."""
    pairs = [
        (first_index, second_index)
        for first_index, second_index in itertools.combinations(range(len(pins)), 2)
        if _distance(pins[first_index].position, pins[second_index].position) < JOIN_DISTANCE
    ]
    slots: list[models.CounterboreSlot] = []
    for group in _connected_groups(len(pins), pairs):
        local = {pin_index: position for position, pin_index in enumerate(group)}
        slots.append(
            models.CounterboreSlot(
                pins=[pins[pin_index].name for pin_index in group],
                centers=[pins[pin_index].position for pin_index in group],
                joins=[(local[first], local[second]) for first, second in pairs if first in local],
            )
        )
    return slots


def join_reliefs(reliefs: list[models.Relief]) -> list[models.Relief]:
    """The reliefs, plus a bridge across every gap thinner than ``TEST_JIG_MIN_WALL`` between two of them lying side by
    side (a wall that thin cannot be printed). The bridge is as deep as the shallower of the two reliefs."""
    bridges: list[models.Relief] = []
    for first, second in itertools.combinations(reliefs, 2):
        bridge = _bridge(first, second)
        if bridge is not None:
            bridges.append(bridge)
    return [*reliefs, *bridges]


def relief_z_range(plan: models.SpacerPlan, relief: models.Relief) -> tuple[float, float]:
    """Lowest and highest z of a relief: a wire slot runs through the whole spacer, the others reach down ``depth`` below
    the pocket floor and open into the pocket."""
    if relief.kind == models.ReliefKind.WIRES:
        return 0.0, plan.height
    return plan.floor_height - relief.depth, plan.height


def insert_z_range(plan: models.SpacerPlan, hole: models.InsertHole) -> tuple[float, float]:
    """Lowest and highest z of an insert hole: down from the pocket floor, or up from the underside."""
    if hole.face == models.InsertFace.POCKET_FLOOR:
        return plan.floor_height - constants.TEST_JIG_INSERT_HOLE_DEPTH, plan.floor_height
    return 0.0, constants.TEST_JIG_INSERT_HOLE_DEPTH


###### PRIVATE ######


def _distance(first: base_models.BoardPoint, second: base_models.BoardPoint) -> float:
    return math.hypot(first.x - second.x, first.y - second.y)


def _connected_groups(count: int, pairs: list[tuple[int, int]]) -> list[list[int]]:
    """Groups of indices joined by the pairs, each group in ascending order and the groups ordered by first member."""
    group_of = list(range(count))
    for first, second in pairs:
        old, new = group_of[second], group_of[first]
        group_of = [new if group == old else group for group in group_of]
    groups = [[index for index in range(count) if group_of[index] == group] for group in set(group_of)]
    return sorted(groups, key=lambda group: group[0])


def _bridge(first: models.Relief, second: models.Relief) -> models.Relief | None:
    """A relief that fills the gap between two reliefs lying side by side with a gap thinner than the minimum wall."""
    x_gap = _span_gap(first.area.x_span, second.area.x_span)
    y_gap = _span_gap(first.area.y_span, second.area.y_span)
    thin = 0.0 < max(x_gap, y_gap) < constants.TEST_JIG_MIN_WALL and min(x_gap, y_gap) == 0.0
    if not thin:
        return None
    if x_gap > 0.0:
        x_span = _between(first.area.x_span, second.area.x_span)
        y_span = _overlap(first.area.y_span, second.area.y_span)
    else:
        x_span = _overlap(first.area.x_span, second.area.x_span)
        y_span = _between(first.area.y_span, second.area.y_span)
    if x_span.length <= 0.0 or y_span.length <= 0.0:
        return None
    return models.Relief(
        name=f"{first.name}+{second.name}",
        kind=first.kind if first.depth <= second.depth else second.kind,
        area=base_models.Rect(x_span=x_span, y_span=y_span),
        depth=min(first.depth, second.depth),
    )


def _span_gap(first: base_models.Span, second: base_models.Span) -> float:
    return max(first.start - second.end, second.start - first.end, 0.0)


def _between(first: base_models.Span, second: base_models.Span) -> base_models.Span:
    return base_models.Span(start=min(first.end, second.end), end=max(first.start, second.start))


def _overlap(first: base_models.Span, second: base_models.Span) -> base_models.Span:
    return base_models.Span(start=max(first.start, second.start), end=min(first.end, second.end))
