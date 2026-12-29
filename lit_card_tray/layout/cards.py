"""Card placement on the seat ramps of the leaning slots and the clearances to the lid."""

import math
import typing

# scipy ships no type stubs
from scipy import optimize  # pyright: ignore[reportMissingTypeStubs]

from lit_card_tray import constants, models
from lit_card_tray.layout import profile

_DEGREES_PER_RADIAN: float = 180.0 / math.pi


def card_placement(slot_index: int, card_index: int) -> models.CardPlacement:
    """A card at its nominal place: the first card (index 0) lies against the face behind the slot with its back-bottom
    corner at the back of the seat ramp; each further card is one card thickness further up the ramp."""
    distance = card_index * constants.CARD_THICKNESS
    return models.CardPlacement(
        slot_index=slot_index,
        card_index=card_index,
        back_bottom=models.ProfilePoint(
            x=profile.slot_floor_start_x(slot_index) + distance * profile.lean_cos(),
            z=constants.CARD_SEAT_Z + distance * profile.lean_sin(),
        ),
        lean=constants.LEAN_ANGLE,
        height=constants.CARD_HEIGHT,
        thickness=constants.CARD_THICKNESS,
    )


def card_stack(slot_index: int, count: int) -> list[models.CardPlacement]:
    """The first ``count`` cards of a slot, back to front."""
    return [card_placement(slot_index, card_index) for card_index in range(count)]


def stack_top_z(count: int) -> float:
    """Z of the highest point of a stack of ``count`` cards at the nominal lean (88.8292 for 10)."""
    return (
        constants.CARD_SEAT_Z
        + constants.CARD_HEIGHT * profile.lean_cos()
        + count * constants.CARD_THICKNESS * profile.lean_sin()
    )


def stack_lid_clearance(count: int) -> float:
    """Gap between the top of a stack of ``count`` cards and the closed lid (4.7708 for 10)."""
    return constants.BOX_INNER_HEIGHT - stack_top_z(count)


def back_card_top_x(slot_index: int) -> float:
    """X of the top of the back card of a slot at the nominal lean (1.4243 for slot 0)."""
    return card_placement(slot_index, 0).top_x


def visible_length(stack_count: int, view_angle: float) -> float:
    """Length of the front card of a stack that shows above the stack in front of it, measured down its face.

    ``stack_count`` is the number of cards in the stack in front. ``view_angle`` is in degrees from vertical, positive
    for a viewer in front of the row. The result is pitch times the sine of the lean, plus the horizontal room above
    the front stack (pitch times the cosine of the lean, less the stack thickness) times the cotangent of the
    viewing angle measured from the card face.
    """
    lean = math.radians(constants.LEAN_ANGLE)
    room = constants.SLOT_PITCH * math.cos(lean) - stack_count * constants.CARD_THICKNESS
    cotangent = 1.0 / math.tan(math.radians(view_angle + constants.LEAN_ANGLE))
    return constants.SLOT_PITCH * math.sin(lean) + room * cotangent


def back_card_wall_clearance() -> float:
    """Distance from the top of the back card of slot 0 (the card that lies on the back block) to the box wall (1.4243)."""
    return back_card_top_x(0)


def most_upright_lean() -> float:
    """Smallest lean from vertical of a single card in slot 0.

    The card is ``CARD_THICKNESS`` thick. Its back foot edge rests on the face behind the slot, its front
    foot edge on the seat ramp, and its front face touches the tip of the sheet in front of the slot.

    When an upright card would not reach that edge at all (a small ``LEAN_ANGLE``), nothing stops the card from standing
    upright and the result is 0.0; the lid clearance is then reported as a finding.
    """
    if _front_face_offset(0.0) >= 0.0:
        return 0.0
    lean = typing.cast(
        float,
        optimize.brentq(_front_face_offset, 0.0, math.radians(constants.LEAN_ANGLE)),  # pyright: ignore[reportUnknownMemberType]
    )
    return lean * _DEGREES_PER_RADIAN


def most_upright_card_top_z() -> float:
    """Z of the highest corner of a card at the most upright lean: the top of its front face."""
    lean = math.radians(most_upright_lean())
    return constants.CARD_SEAT_Z + _front_foot_edge(lean)[1] + constants.CARD_HEIGHT * math.cos(lean)


def most_upright_lid_clearance() -> float:
    """Gap between the lid and the top of a card at the most upright lean (only piles of ten cards have a clearance limit)."""
    return constants.BOX_INNER_HEIGHT - most_upright_card_top_z()


def flattest_bottom() -> models.ProfilePoint:
    """Back-bottom corner of the flattest card of slot 0: at the top of the seat ramp, where it meets sheet 0."""
    return models.ProfilePoint(
        x=profile.slot_floor_start_x(0) + profile.ramp_run(),
        z=profile.ramp_front_z(),
    )


def flattest_lean() -> float:
    """Largest lean of a card in slot 0: its bottom at ``flattest_bottom``, its back face resting on the top front
    edge of the back block."""
    bottom = flattest_bottom()
    edge_x = profile.back_face_x(0, constants.WALL_TOP_Z)
    return math.atan((bottom.x - edge_x) / (constants.WALL_TOP_Z - bottom.z)) * _DEGREES_PER_RADIAN


def flattest_card_top_x() -> float:
    """X of the top of the back face of the flattest card in slot 0. It is negative: the card would reach
    through the box wall, so it comes to rest against the wall first. This is accepted (see ``back_card_wall_clearance``)."""
    return flattest_bottom().x - constants.CARD_HEIGHT * math.sin(math.radians(flattest_lean()))


###### PRIVATE ######


def _front_foot_edge(lean: float) -> tuple[float, float]:
    """(X, Z) relative to the back corner of the seat of the front foot edge of a card of lean ``lean`` (radians).

    The back foot edge is ``back_run`` up the face behind the slot. The seat ramp is perpendicular to that face,
    so the front foot edge lies on the ramp exactly when its offset from the seat corner along the face is zero,
    which fixes ``back_run``.
    """
    slope = math.radians(constants.LEAN_ANGLE)
    thickness = constants.CARD_THICKNESS
    back_run = thickness * math.sin(slope - lean)
    return (
        -back_run * math.sin(slope) + thickness * math.cos(lean),
        back_run * math.cos(slope) + thickness * math.sin(lean),
    )


def _front_face_offset(lean: float) -> float:
    """Signed distance, along the normal of the front face, from the front foot edge to the tip of the sheet in front of
    slot 0; zero when the card's front face touches that tip."""
    foot_x, foot_z = _front_foot_edge(lean)
    tip = profile.sheet_tip(0)
    edge_x = tip.x - profile.slot_floor_start_x(0)
    edge_z = tip.z - constants.CARD_SEAT_Z
    return (edge_x - foot_x) * math.cos(lean) + (edge_z - foot_z) * math.sin(lean)
