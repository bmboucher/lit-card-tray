"""Lean trigonometry, slot positions, dividers, light pipes and the solid ends of the tray (row frame, X and Z)."""

import math

from lit_card_tray import constants, models


def lean_tan() -> float:
    """Tangent of the lean angle: the horizontal shift of a leaning face per unit of height."""
    return math.tan(math.radians(constants.LEAN_ANGLE))


def lean_cos() -> float:
    """Cosine of the lean angle."""
    return math.cos(math.radians(constants.LEAN_ANGLE))


def lean_sin() -> float:
    """Sine of the lean angle."""
    return math.sin(math.radians(constants.LEAN_ANGLE))


def lean_shift(row_z: float) -> float:
    """Horizontal shift toward -X of a leaning face at height ``row_z`` relative to its position at the card seat."""
    return (row_z - constants.CARD_SEAT_Z) * lean_tan()


def slot_floor_length() -> float:
    """Length along X of a slot floor: the slot thickness measured along X (6.928203)."""
    return constants.SLOT_THICKNESS / lean_cos()


def divider_foot_length() -> float:
    """Thickness of a divider measured along X, the "foot" (3.071797)."""
    return constants.SLOT_PITCH - slot_floor_length()


def divider_thickness() -> float:
    """Thickness of a divider perpendicular to its faces (2.660254)."""
    return divider_foot_length() * lean_cos()


def divider_top_shift() -> float:
    """How far the top of a divider face is shifted toward -X relative to its foot (26.558112)."""
    return lean_shift(constants.WALL_TOP_Z)


def slot_center_x(slot_index: int) -> float:
    """Row-frame X of the centre of a slot floor; also valid for the index of the divider after the last slot."""
    return constants.FIRST_SLOT_CENTER_X + slot_index * constants.SLOT_PITCH


def slot_floor_start_x(slot_index: int) -> float:
    """Row-frame X where the floor of a slot begins (its back end, F_k); the front face of divider k stands there."""
    return slot_center_x(slot_index) - slot_floor_length() / 2


def slots() -> list[models.Slot]:
    """The 24 card slots, ordered from the driver end."""
    return [
        models.Slot(
            index=index,
            center_x=slot_center_x(index),
            floor=models.Span(start=slot_floor_start_x(index), end=slot_floor_start_x(index) + slot_floor_length()),
        )
        for index in range(constants.SLOTS_PER_ROW)
    ]


def dividers() -> list[models.Divider]:
    """The 25 dividers D_0 to D_24; D_0 is the leaning face of the back block, D_24 the rear face of the front block."""
    return [
        models.Divider(
            index=index,
            foot=models.Span(start=slot_floor_start_x(index) - divider_foot_length(), end=slot_floor_start_x(index)),
        )
        for index in range(constants.SLOTS_PER_ROW + 1)
    ]


def divider_front_x(index: int, row_z: float) -> float:
    """X of the face of divider ``index`` that the cards of slot ``index`` lean on, at height ``row_z`` (vertical below the seat)."""
    return slot_floor_start_x(index) - lean_shift(max(row_z, constants.CARD_SEAT_Z))


def divider_back_x(index: int, row_z: float) -> float:
    """X of the rear face of divider ``index`` (the face away from its slot), at height ``row_z``."""
    return divider_front_x(index, row_z) - divider_foot_length()


def divider_profile(index: int) -> list[models.ProfilePoint]:
    """Section of divider ``index`` from the card seat to the wall top: the parallelogram between its two leaning faces.

    Points run from the bottom of the rear face, then the bottom of the front face, the top of the front face and the
    top of the rear face.
    """
    seat = constants.CARD_SEAT_Z
    top = constants.WALL_TOP_Z
    return [
        models.ProfilePoint(x=divider_back_x(index, seat), z=seat),
        models.ProfilePoint(x=divider_front_x(index, seat), z=seat),
        models.ProfilePoint(x=divider_front_x(index, top), z=top),
        models.ProfilePoint(x=divider_back_x(index, top), z=top),
    ]


def back_block_profile() -> list[models.ProfilePoint]:
    """Section of the back block (before the hollow and the compartment are cut out of it).

    Its leaning face is the front face of D_0 and its top is the back deck. Points run counter-clockwise from the
    underside at the tray's back end.
    """
    seat = constants.CARD_SEAT_Z
    top = constants.WALL_TOP_Z
    return [
        models.ProfilePoint(x=constants.TRAY_START_X, z=constants.BODY_BOTTOM_Z),
        models.ProfilePoint(x=slot_floor_start_x(0), z=constants.BODY_BOTTOM_Z),
        models.ProfilePoint(x=slot_floor_start_x(0), z=seat),
        models.ProfilePoint(x=divider_front_x(0, top), z=top),
        models.ProfilePoint(x=constants.TRAY_START_X, z=top),
    ]


def front_block_profile() -> list[models.ProfilePoint]:
    """Section of the solid front block above the seat: from the rear face of a divider D_24 to the tray's front end.

    Points run counter-clockwise from the rear face at the seat height; the top is a flat deck.
    """
    seat = constants.CARD_SEAT_Z
    top = constants.WALL_TOP_Z
    last = constants.SLOTS_PER_ROW
    return [
        models.ProfilePoint(x=divider_back_x(last, seat), z=seat),
        models.ProfilePoint(x=constants.TRAY_END_X, z=seat),
        models.ProfilePoint(x=constants.TRAY_END_X, z=top),
        models.ProfilePoint(x=divider_back_x(last, top), z=top),
    ]


def front_block_deck_span() -> models.Span:
    """X extent of the flat deck on top of the front block (257.905989 to the tray end)."""
    return models.Span(start=divider_back_x(constants.SLOTS_PER_ROW, constants.WALL_TOP_Z), end=constants.TRAY_END_X)


def ramp_run() -> float:
    """Horizontal extent of a seat ramp: the slot thickness times the cosine of the lean (5.196152)."""
    return constants.SLOT_THICKNESS * lean_cos()


def ramp_rise() -> float:
    """Vertical extent of a seat ramp: the slot thickness times the sine of the lean (3.0)."""
    return constants.SLOT_THICKNESS * lean_sin()


def ramp_front_z() -> float:
    """Z of the front end of a seat ramp, where it meets the rear face of the next divider (13.0)."""
    return constants.CARD_SEAT_Z + ramp_rise()


def rib_top_z() -> float:
    """Z of the top of the LED cavities, the ribs between them and the underside of the light tiles (9.0)."""
    return constants.BODY_BOTTOM_Z + constants.LED_CAVITY_HEIGHT


def light_pipe_profile(slot_index: int) -> list[models.ProfilePoint]:
    """Section of the translucent light pipe of a slot: the tile and the seat ramp prism on top of it.

    The ramp is perpendicular to the dividers. It rises from the divider behind the slot to the rear face of the divider
    in front of it. Points run counter-clockwise from the bottom-left of the tile.
    """
    start = slot_floor_start_x(slot_index)
    end = start + slot_floor_length()
    return [
        models.ProfilePoint(x=start, z=rib_top_z()),
        models.ProfilePoint(x=end, z=rib_top_z()),
        models.ProfilePoint(x=end, z=constants.CARD_SEAT_Z),
        models.ProfilePoint(x=start + ramp_run(), z=ramp_front_z()),
        models.ProfilePoint(x=start, z=constants.CARD_SEAT_Z),
    ]


def light_pipe_section_area() -> float:
    """Area of the light pipe section (17.320508 square millimetres)."""
    points = light_pipe_profile(0)
    doubled_area = 0.0
    for index, point in enumerate(points):
        following = points[(index + 1) % len(points)]
        doubled_area += point.x * following.z - following.x * point.z
    return doubled_area / 2
