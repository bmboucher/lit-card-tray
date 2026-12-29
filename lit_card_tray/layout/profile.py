"""Lean trigonometry, slot positions, the stations of the divider sheets and the floor and ends of the tray (row frame,
X and Z).

Station j is that of divider sheet j, which stands over LED group j. A plane parallel to the sheets is given by its
station and by ``v``, its distance in front of the rear wall plane of the station's groove, perpendicular to the lean.
Station -1 lies one pitch behind station 0; no sheet stands there, its front face is the leaning face of the back block.
"""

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


def perpendicular_pitch() -> float:
    """Distance between neighbouring stations perpendicular to the lean (8.910065)."""
    return constants.SLOT_PITCH * lean_cos()


def slot_thickness() -> float:
    """Clear width of a slot between two sheets of nominal thickness, perpendicular to them (5.910065)."""
    return perpendicular_pitch() - constants.DIVIDER_SHEET_THICKNESS


def ledge_edge_v() -> float:
    """``v`` of the edge of the ledge: behind it the seat plane is open down to the LED cavity (2.1)."""
    return constants.DIVIDER_GROOVE_WIDTH - constants.DIVIDER_LEDGE_WIDTH


def sheet_on_ledge() -> float:
    """How much of the thickness of a nominal sheet's bottom edge stands on the ledge (0.9)."""
    return constants.DIVIDER_SHEET_THICKNESS - ledge_edge_v()


def slot_center_x(slot_index: int) -> float:
    """Row-frame X of the LED group of a slot, over which the sheet of the same index stands."""
    return constants.FIRST_SLOT_CENTER_X + slot_index * constants.SLOT_PITCH


def seat_point(station: int, v: float) -> models.ProfilePoint:
    """The point ``v`` in front of the rear wall plane of a station, on its seat plane.

    The seat plane is perpendicular to the lean and passes, at the middle of the opening under the sheet,
    ``LED_TO_DIVIDER_GAP`` above the LED.
    """
    offset = v - ledge_edge_v() / 2
    height = constants.BODY_BOTTOM_Z + constants.LED_BODY_HEIGHT + constants.LED_TO_DIVIDER_GAP
    return models.ProfilePoint(x=slot_center_x(station) + offset * lean_cos(), z=height + offset * lean_sin())


def plane_x(station: int, v: float, row_z: float) -> float:
    """X at height ``row_z`` of the plane parallel to the sheets at ``v`` of a station."""
    point = seat_point(station, v)
    return point.x - (row_z - point.z) * lean_tan()


def seat_ramp_end(station: int) -> models.ProfilePoint:
    """Where the seat plane of a station meets the rear wall plane of the next station (the top of a seat ramp)."""
    return seat_point(station, perpendicular_pitch())


def slot_floor_start_x(slot_index: int) -> float:
    """X of the back-bottom corner of the rearmost card of a slot, at Z = ``CARD_SEAT_Z``: on the back block face for
    slot 0, on the front face of sheet ``slot_index - 1`` for the others."""
    return seat_point(slot_index - 1, constants.DIVIDER_SHEET_THICKNESS).x


def slot_floor_length() -> float:
    """Length along X of a slot at the seat height, between the faces behind and in front of its cards (6.633)."""
    return slot_thickness() / lean_cos()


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


def back_face_x(slot_index: int, row_z: float) -> float:
    """X at height ``row_z`` of the face the cards of a slot lean on (vertical below the seat)."""
    return slot_floor_start_x(slot_index) - lean_shift(max(row_z, constants.CARD_SEAT_Z))


def cavity_top_z() -> float:
    """Z of the roof of the LED cavities (5.0)."""
    return constants.BODY_BOTTOM_Z + constants.LED_CAVITY_HEIGHT


def led_top_z() -> float:
    """Z of the tops of the LEDs (4.2)."""
    return constants.BODY_BOTTOM_Z + constants.LED_BODY_HEIGHT


def groove_profile(station: int, top_z: float) -> list[models.ProfilePoint]:
    """Section of the groove of a sheet from its seat plane up to ``top_z``: rear bottom, front bottom, front top,
    rear top."""
    width = constants.DIVIDER_GROOVE_WIDTH
    return [
        seat_point(station, 0.0),
        seat_point(station, width),
        models.ProfilePoint(x=plane_x(station, width, top_z), z=top_z),
        models.ProfilePoint(x=plane_x(station, 0.0, top_z), z=top_z),
    ]


def throat_profile(station: int) -> list[models.ProfilePoint]:
    """Section of the opening under a sheet, from the cavity roof up to the seat plane, between the rear wall plane and
    the plane through the edge of the ledge."""
    bottom = cavity_top_z()
    return [
        models.ProfilePoint(x=plane_x(station, 0.0, bottom), z=bottom),
        models.ProfilePoint(x=plane_x(station, ledge_edge_v(), bottom), z=bottom),
        seat_point(station, ledge_edge_v()),
        seat_point(station, 0.0),
    ]


def sheet_bevel_drop() -> float:
    """How much lower, up the lean, the front face of a finished sheet ends than its rear face (5.196)."""
    return constants.DIVIDER_SHEET_THICKNESS / math.tan(math.radians(constants.DIVIDER_BEVEL_ANGLE))


def sheet_point(station: int, v: float, up: float) -> models.ProfilePoint:
    """The point of a sheet in place at ``v`` in front of its rear face, ``up`` along the lean from its bottom edge."""
    foot = seat_point(station, v)
    return models.ProfilePoint(x=foot.x - up * lean_sin(), z=foot.z + up * lean_cos())


def sheet_tip(station: int) -> models.ProfilePoint:
    """The highest point of a finished sheet in place: the rear-face corner of its bevelled top edge."""
    return sheet_point(station, 0.0, constants.DIVIDER_SHEET_LENGTH)


def square_sheet_top_z() -> float:
    """Height of the highest point of a finished sheet with a square top edge (the matt band trial sheets): the front top
    corner, which stands above the wall tops (57.35)."""
    return sheet_point(0, constants.DIVIDER_SHEET_THICKNESS, constants.DIVIDER_SHEET_LENGTH).z


def sheet_profile(station: int) -> list[models.ProfilePoint]:
    """Section of a finished sheet in place: rear bottom, front bottom, front top, rear top (the bevel tip)."""
    thickness = constants.DIVIDER_SHEET_THICKNESS
    return [
        sheet_point(station, 0.0, 0.0),
        sheet_point(station, thickness, 0.0),
        sheet_point(station, thickness, constants.DIVIDER_SHEET_LENGTH - sheet_bevel_drop()),
        sheet_tip(station),
    ]


def floor_profile() -> list[models.ProfilePoint]:
    """Section of the floor of the tray from the back block to the front end, before the cavities, throats and insert
    holes are cut out of it.

    Its top is a sawtooth: the seat plane of each station rises to the rear wall plane of the next, and that plane runs
    down to the next seat plane. The last seat plane ends at the front wall plane of the last groove, and the floor is
    level from there to the tray's front end.
    """
    bottom = constants.BODY_BOTTOM_Z
    start = slot_floor_start_x(0)
    points = [models.ProfilePoint(x=start, z=bottom), models.ProfilePoint(x=start, z=constants.CARD_SEAT_Z)]
    for station in range(constants.SLOTS_PER_ROW):
        points += [seat_ramp_end(station - 1), seat_point(station, 0.0)]
    end = seat_point(constants.SLOTS_PER_ROW - 1, constants.DIVIDER_GROOVE_WIDTH)
    return [*points, end, models.ProfilePoint(x=constants.TRAY_END_X, z=end.z), models.ProfilePoint(x=constants.TRAY_END_X, z=bottom)]


def seat_z_at(row_x: float) -> float:
    """Height of the top of the floor at ``row_x``, between the back block and the front end of the tray."""
    points = floor_profile()[1:-1]
    heights = [
        first.z + (second.z - first.z) * (row_x - first.x) / (second.x - first.x)
        for first, second in zip(points, points[1:])
        if first.x != second.x and min(first.x, second.x) <= row_x <= max(first.x, second.x)
    ]
    if not heights:
        raise ValueError(f"X={row_x} lies outside the floor of the tray")
    return min(heights)


def back_block_profile() -> list[models.ProfilePoint]:
    """Section of the back block (before the hollow and the compartment are cut out of it).

    Its leaning face is the one the cards of slot 0 lean on and its top is the back deck. Points run counter-clockwise
    from the underside at the tray's back end.
    """
    top = constants.WALL_TOP_Z
    return [
        models.ProfilePoint(x=constants.TRAY_START_X, z=constants.BODY_BOTTOM_Z),
        models.ProfilePoint(x=slot_floor_start_x(0), z=constants.BODY_BOTTOM_Z),
        models.ProfilePoint(x=slot_floor_start_x(0), z=constants.CARD_SEAT_Z),
        models.ProfilePoint(x=back_face_x(0, top), z=top),
        models.ProfilePoint(x=constants.TRAY_START_X, z=top),
    ]


def front_block_profile() -> list[models.ProfilePoint]:
    """Section of the solid front block above the floor: from the front wall plane of the last groove to the tray's
    front end.

    Points run counter-clockwise from the foot of the leaning face; the top is a flat deck.
    """
    last = constants.SLOTS_PER_ROW - 1
    foot = seat_point(last, constants.DIVIDER_GROOVE_WIDTH)
    top = constants.WALL_TOP_Z
    return [
        foot,
        models.ProfilePoint(x=constants.TRAY_END_X, z=foot.z),
        models.ProfilePoint(x=constants.TRAY_END_X, z=top),
        models.ProfilePoint(x=plane_x(last, constants.DIVIDER_GROOVE_WIDTH, top), z=top),
    ]


def front_block_deck_span() -> models.Span:
    """X extent of the flat deck on top of the front block (258.018664 to the tray end)."""
    return models.Span(start=front_block_profile()[-1].x, end=constants.TRAY_END_X)


def ramp_run() -> float:
    """Horizontal extent of the seat ramp of a slot between two faces: its thickness times the cosine of the lean."""
    return slot_thickness() * lean_cos()


def ramp_rise() -> float:
    """Vertical extent of the seat ramp of a slot: its thickness times the sine of the lean."""
    return slot_thickness() * lean_sin()


def ramp_front_z() -> float:
    """Z of the front end of a seat ramp, where it meets the rear face of the next sheet (9.068395)."""
    return constants.CARD_SEAT_Z + ramp_rise()
