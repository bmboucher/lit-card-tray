"""
The controller tray, the seventh tray, in its own row frame (Y = 0 on its centreline). It is printed in three pieces.

The back piece is the back end of the regular tray up to the front face of the compartment wall, the panel: the
compartment for the controller board under a flat ceiling of its own, the compartment wall, the lugs with their 45 degree
faces on top, the one connector notch (-Y side), the wire window, the solder reliefs and the rails. It is printed deck
down. Straight above the programming header (J3) of the board an opening goes from
the compartment to the top, and a pocket in the panel takes its solder joints. From the panel the deck reaches forward
over the chamber, with the grille (``grille``), the button, the light sensor and the USB opening, and the panel carries
the bosses and lugs of the PowerBoost (``powerboost``), two locating tenons and the two lugs of the lower joint screws.

The middle piece is screwed to the back piece (``controller_joint``). It has the side walls and the floor from the
panel, the slanted wall on which the cards lean with its head under the front edge of the deck, the battery bay behind
that wall (``battery_bay``), the inlet slots and the start of the card bin. The front piece is the far end of the card
bin, joined to the middle piece by a cut with keys like those of the regular tray (``joints.controller_cut``).

The layout names the features it shares with the regular tray by the functions of ``compartment``, ``rim`` and ``joints``.
"""

import math

from lit_card_tray import constants, models
from lit_card_tray.layout import compartment, floor, frames, joints, rim

_SENSOR_BODY_DIAMETER: float = 5.0
"""Diameter of the modelled light sensor."""

_CLIP_REACH: float = 5.0
"""How far the clip boxes of the pieces reach past the tray."""


#### The slant ####


def lean_angle() -> float:
    """Lean from vertical (radians) of the cards in the controller tray and of the wall they lean on: the angle at which
    the gap from a card standing on the bin floor to the lid equals ``CONTROLLER_LID_GAP``. Where no
    lean reaches that gap, the result is the lean at which the card stands highest; ``check_controller`` reports it."""
    rise = constants.BOX_INNER_HEIGHT - constants.CONTROLLER_LID_GAP - floor_top_z()
    height, thickness = constants.CARD_HEIGHT, constants.CARD_THICKNESS
    return math.acos(min(rise / math.hypot(height, thickness), 1.0)) + math.atan2(thickness, height)


def slant_unit() -> tuple[float, float]:
    """Unit vector (X, Z) up the slant."""
    angle = lean_angle()
    return -math.sin(angle), math.cos(angle)


def back_unit() -> tuple[float, float]:
    """Unit vector (X, Z) from the slanted wall toward the back end, perpendicular to the wall."""
    angle = lean_angle()
    return -math.cos(angle), -math.sin(angle)


def slant_front_x(height: float) -> float:
    """X of the front face of the slanted wall (the face the cards lean on) at Z = ``height``."""
    return constants.CONTROLLER_SLANT_FOOT_X - (height - floor_top_z()) * math.tan(lean_angle())


def slant_back_x(height: float) -> float:
    """X of the back face of the slanted wall at Z = ``height``."""
    return slant_front_x(height) - constants.CONTROLLER_SLANT_WALL_THICKNESS / math.cos(lean_angle())


#### Levels and spans ####


def floor_top_z() -> float:
    """Z of the top of the floor of the middle piece and the card bin (2)."""
    return constants.BOX_FLOOR_Z + constants.CONTROLLER_FLOOR_THICKNESS


def panel_x() -> float:
    """X of the front face of the compartment wall, the panel (11.55)."""
    return compartment.compartment_wall_span().end


def card_part_start_x() -> float:
    """X of the back faces of the side walls and floor of the middle piece (11.65)."""
    return panel_x() + constants.CONTROLLER_SEAM_GAP


def front_wall_x_span() -> models.Span:
    """X extent of the front wall of the card bin, at the front end of the tray (285.3 to 288.7)."""
    return models.Span(start=constants.TRAY_END_X - constants.CONTROLLER_FRONT_WALL_THICKNESS, end=constants.TRAY_END_X)


def bin_x_span() -> models.Span:
    """X extent of the flat floor of the card bin, from the foot of the slanted wall to the front wall."""
    return models.Span(start=constants.CONTROLLER_SLANT_FOOT_X, end=front_wall_x_span().start)


#### Back end ####


def ceiling_z() -> float:
    """Z of the flat ceiling of the compartment of the controller board, the underside of the deck (53)."""
    return deck_z_span().start


def compartment_profile() -> list[models.ProfilePoint]:
    """Section (X, Z) of the compartment of the controller board: that of the regular tray under a flat ceiling."""
    front = compartment.compartment_wall_span().start
    return [
        *compartment.driver_compartment_profile(constants.CONTROLLER_BODY_BOTTOM_Z)[:2],
        _point(front, ceiling_z()),
        _point(constants.TRAY_START_X, ceiling_z()),
    ]


def board_ceiling_clearance() -> float:
    """Gap between the top edge of the controller board and the ceiling of its compartment (7.9)."""
    return ceiling_z() - constants.DRIVER_BOARD_BOTTOM_Z - constants.DRIVER_BOARD_HEIGHT


def lugs() -> list[models.Lug]:
    """The four lugs that seat the controller board: the blocks of the regular tray, each with a 45 degree face on top,
    since the back piece is printed deck down."""
    result: list[models.Lug] = []
    for lug in compartment.lugs():
        x_span, top = lug.block.x_span, lug.block.z_span.end
        gusset = [_point(x_span.start, top), _point(x_span.end, top), _point(x_span.end, top + x_span.length)]
        result.append(models.Lug(block=lug.block, gusset=gusset))
    return result


def connector_notch_profile() -> list[models.ProfilePoint]:
    """Section (X, Z) of the one connector notch: flat roof, open at the back end, and a bottom that falls at 45 degrees
    toward it, so that the deck down print needs no support in it."""
    start, end = constants.TRAY_START_X, constants.CHAIN_NOTCH_END_X
    bottom, top = constants.CHAIN_NOTCH_BOTTOM_Z, constants.CHAIN_NOTCH_TOP_Z
    return [_point(start, bottom - (end - start)), _point(end, bottom), _point(end, top), _point(start, top)]


#### Deck and head of the slanted wall ####


def deck_z_span() -> models.Span:
    """Z extent of the deck (53 to 56)."""
    return models.Span(start=constants.WALL_TOP_Z - constants.CONTROLLER_DECK_THICKNESS, end=constants.WALL_TOP_Z)


def deck_y_span() -> models.Span:
    """Y extent of the deck: the full width of the tray."""
    return floor.symmetric_span(floor.half_width())


def deck_front_x() -> float:
    """X of the front edge of the deck at its underside (36.918)."""
    land_top = deck_z_span().start + constants.CONTROLLER_LAP_LAND
    return slant_back_x(land_top) - constants.CONTROLLER_LAP_GAP


def deck_top_front_x() -> float:
    """X of the front edge of the deck at its top (34.718): the edge is a 45 degree bevel above a vertical land."""
    return deck_front_x() - (constants.CONTROLLER_DECK_THICKNESS - constants.CONTROLLER_LAP_LAND)


def deck_profile() -> list[models.ProfilePoint]:
    """Section (X, Z) of the deck of the back piece."""
    under, top = deck_z_span().start, deck_z_span().end
    return [
        _point(panel_x(), under),
        _point(deck_front_x(), under),
        _point(deck_front_x(), under + constants.CONTROLLER_LAP_LAND),
        _point(deck_top_front_x(), top),
        _point(panel_x(), top),
    ]


def deck_seat_z() -> float:
    """Z of the tops of the side walls and of the ledge of the middle piece under the deck (52.9)."""
    return deck_z_span().start - constants.CONTROLLER_SEAM_GAP


def deck_seat_profile() -> list[models.ProfilePoint]:
    """Section (X, Z) of what is cut from the middle piece to seat the deck: everything above the seat, behind the lip."""
    lap = constants.CONTROLLER_LAP_GAP
    land_top = deck_z_span().start + constants.CONTROLLER_LAP_LAND
    return [
        _point(panel_x(), deck_seat_z()),
        _point(deck_front_x() + lap, deck_seat_z()),
        _point(deck_front_x() + lap, land_top),
        _point(deck_top_front_x() + lap, deck_z_span().end),
        _point(panel_x(), deck_z_span().end),
    ]


def ledge_x_span() -> models.Span:
    """X extent of the ledge of the slanted wall under the front edge of the deck."""
    return models.Span(
        start=deck_front_x() - constants.CONTROLLER_LEDGE_WIDTH, end=deck_front_x() + constants.CONTROLLER_LAP_GAP
    )


def lip_width() -> float:
    """Width along X of the lip of the slanted wall at the top, over the bevel of the deck."""
    return slant_front_x(constants.WALL_TOP_Z) - deck_top_front_x() - constants.CONTROLLER_LAP_GAP


def ledge_gusset_angle() -> float:
    """Angle from vertical (radians) of the gusset under the ledge."""
    run = slant_back_x(constants.CONTROLLER_LEDGE_GUSSET_Z) - ledge_x_span().start
    return math.atan2(run, deck_seat_z() - constants.CONTROLLER_LEDGE_GUSSET_Z)


def wall_profile() -> list[models.ProfilePoint]:
    """Section (X, Z) of the slanted wall with its head: the lip over the bevel of the deck and the ledge under it."""
    lap = constants.CONTROLLER_LAP_GAP
    bottom, top = floor_top_z(), constants.WALL_TOP_Z
    land_top = deck_z_span().start + constants.CONTROLLER_LAP_LAND
    gusset_z = constants.CONTROLLER_LEDGE_GUSSET_Z
    return [
        _point(slant_front_x(bottom), bottom),
        _point(slant_front_x(top), top),
        _point(deck_top_front_x() + lap, top),
        _point(deck_front_x() + lap, land_top),
        _point(deck_front_x() + lap, deck_seat_z()),
        _point(ledge_x_span().start, deck_seat_z()),
        _point(slant_back_x(gusset_z), gusset_z),
        _point(slant_back_x(bottom), bottom),
    ]


def wall_prism() -> models.Prism:
    """The slanted wall over the full width of the tray."""
    return models.Prism(profile=wall_profile(), y_span=floor.symmetric_span(floor.half_width()))


#### Tenons and inlets ####


def tenons() -> list[models.Prism]:
    """The two locating tenons on the panel, inside the side walls of the middle piece, +Y first, their upper ends cut back
    at 45 degrees so that the deck down print needs no support under them."""
    outer = floor.inner_half_width() - constants.CONTROLLER_LAP_GAP
    low, high = constants.CONTROLLER_TENON_Z_SPAN
    length = constants.CONTROLLER_TENON_LENGTH
    panel = panel_x()
    profile = [_point(panel, low), _point(panel + length, low), _point(panel + length, high - length), _point(panel, high)]
    y_span = models.Span(start=outer - constants.CONTROLLER_TENON_WIDTH, end=outer)
    mirrored = models.Span(start=-y_span.end, end=-y_span.start)
    return [models.Prism(profile=profile, y_span=y_span), models.Prism(profile=profile, y_span=mirrored)]


def inlet_slots() -> list[models.Prism]:
    """The air inlet slots through the +Y side wall, each closed by a 45 degree point."""
    width = constants.CONTROLLER_INLET_WIDTH
    low, high = constants.CONTROLLER_INLET_Z_SPAN
    y_span = models.Span(start=floor.inner_half_width(), end=floor.half_width())
    return [
        models.Prism(
            profile=[
                _point(start, low),
                _point(start + width, low),
                _point(start + width, high),
                _point(start + width / 2, high + width / 2),
                _point(start, high),
            ],
            y_span=y_span,
        )
        for start in constants.CONTROLLER_INLET_X
    ]


#### Cards ####


def card_top_point() -> models.ProfilePoint:
    """(X, Z) of the top back edge of the rearmost card, which stands on the floor and leans on the slanted wall."""
    angle = lean_angle()
    return _point(
        constants.CONTROLLER_SLANT_FOOT_X - constants.CARD_HEIGHT * math.sin(angle),
        floor_top_z() + constants.CARD_HEIGHT * math.cos(angle),
    )


def card_lid_gap() -> float:
    """Gap between the lid and the highest corner of a card leaning in the controller tray."""
    top = card_top_point().z + constants.CARD_THICKNESS * math.sin(lean_angle())
    return constants.BOX_INNER_HEIGHT - top


def card_edge_clearance(position_x: float) -> float:
    """Distance in plan from a point of the deck at ``position_x`` to the top back edge of the leaning rearmost card."""
    return card_top_point().x - position_x


#### Card bin, rails and walls ####


def back_block_box() -> models.Box:
    """The block at the back end from which the compartment is cut: the compartment and its wall, over the inner width."""
    return _inner_box(
        models.Span(start=constants.TRAY_START_X, end=panel_x()),
        models.Span(start=constants.CONTROLLER_BODY_BOTTOM_Z, end=constants.WALL_TOP_Z),
    )


def bin_floor_box() -> models.Box:
    """The floor of the middle piece and the card bin, which lies on the box floor."""
    x_span = models.Span(start=card_part_start_x(), end=front_wall_x_span().start)
    return _inner_box(x_span, models.Span(start=constants.BOX_FLOOR_Z, end=floor_top_z()))


def front_wall_box() -> models.Box:
    """The front wall of the card bin, from the box floor to the wall top."""
    return _inner_box(front_wall_x_span(), models.Span(start=constants.BOX_FLOOR_Z, end=constants.WALL_TOP_Z))


def bin_space() -> models.Prism:
    """The room in the card bin: from its floor to the wall top, between the slanted wall, the front wall and the side
    walls."""
    end = front_wall_x_span().start
    profile = [
        _point(slant_front_x(floor_top_z()), floor_top_z()),
        _point(end, floor_top_z()),
        _point(end, constants.WALL_TOP_Z),
        _point(slant_front_x(constants.WALL_TOP_Z), constants.WALL_TOP_Z),
    ]
    return models.Prism(profile=profile, y_span=floor.symmetric_span(floor.inner_half_width()))


def foot_blocks() -> list[models.Box]:
    """The foot blocks of the regular tray, ended at the panel."""
    return [
        models.Box(x_span=models.Span(start=block.x_span.start, end=panel_x()), y_span=block.y_span, z_span=block.z_span)
        for block in rim.foot_blocks()
    ]


def ungapped_solids() -> list[models.Box]:
    """The rails and foot blocks that the wire gap does not cut: the side rails, the rails beside the compartment and the
    foot blocks."""
    underside = constants.CONTROLLER_BODY_BOTTOM_Z
    return [*rim.side_rails(underside), *rim.compartment_side_rails(underside), *foot_blocks()]


def rim_solids() -> list[models.Box]:
    """The rails and foot blocks before the wire gap is cut: ``ungapped_solids`` and the rail under the compartment wall."""
    return [*ungapped_solids(), rim.wall_rail(constants.CONTROLLER_BODY_BOTTOM_Z)]


def rail_gap() -> models.Box:
    """The wire gap of the rail under the compartment wall."""
    underside = constants.CONTROLLER_BODY_BOTTOM_Z
    return next(gap for gap in rim.rail_gaps(underside) if gap.x_span == rim.wall_rail(underside).x_span)


def connector_notch() -> models.Box:
    """The bounding block of the one connector notch, through the -Y side wall, for the pins of the header of the
    controller board (its shape is ``connector_notch_profile``)."""
    notch = next(notch for notch in compartment.connector_notches() if notch.y_span.end < 0)
    profile = connector_notch_profile()
    return models.Box(
        x_span=models.Span(start=min(point.x for point in profile), end=max(point.x for point in profile)),
        y_span=notch.y_span,
        z_span=models.Span(start=min(point.z for point in profile), end=max(point.z for point in profile)),
    )


#### Programming header ####


def program_header_points() -> list[models.CrossPoint]:
    """Row (Y, Z) of the holes of J3 of the controller board, pin 1 first."""
    pin_x, pin_y = constants.UPDI_HEADER_PIN_1
    return [
        frames.driver_board_to_row(models.BoardPoint(x=pin_x + index * constants.UPDI_HEADER_PIN_PITCH, y=pin_y))
        for index in range(constants.UPDI_HEADER_PIN_COUNT)
    ]


def program_header_axis_x() -> float:
    """X of the axes of the pins of J3."""
    return frames.driver_face_x(models.BoardSide.FRONT) - constants.CHAIN_PIN_AXIS_HEIGHT


def program_header_body() -> models.Box:
    """The body of J3, on the component face above its holes."""
    face = frames.driver_face_x(models.BoardSide.FRONT)
    bottom = program_header_points()[0].row_z + constants.CHAIN_HEADER_BODY_OFFSET
    half_length = constants.UPDI_HEADER_PIN_COUNT * constants.UPDI_HEADER_PIN_PITCH / 2
    return models.Box(
        x_span=models.Span(start=face - constants.CHAIN_BODY_HEIGHT, end=face),
        y_span=_around(_program_header_middle_y(), half_length),
        z_span=models.Span(start=bottom, end=bottom + constants.CHAIN_HEADER_BODY_DEPTH),
    )


def program_header_pins() -> list[models.Box]:
    """The pins of J3 above its body, pin 1 first, as square blocks."""
    bottom = program_header_body().z_span.end
    half = constants.CHAIN_HEADER_PIN_WIDTH / 2
    return [
        models.Box(
            x_span=_around(program_header_axis_x(), half),
            y_span=_around(point.row_y, half),
            z_span=models.Span(start=bottom, end=bottom + constants.CHAIN_HEADER_PIN_LENGTH),
        )
        for point in program_header_points()
    ]


def program_socket_box() -> models.Box:
    """The housing of the programming connector pushed onto the pins of J3 until it meets the header body."""
    across, along, length = constants.CONTROLLER_PROGRAM_SOCKET_SIZE
    bottom = program_header_body().z_span.end
    return models.Box(
        x_span=_around(program_header_axis_x(), across / 2),
        y_span=_around(_program_header_middle_y(), along / 2),
        z_span=models.Span(start=bottom, end=bottom + length),
    )


def program_opening_box() -> models.Box:
    """The opening with vertical walls from the compartment ceiling to the top of the back piece, straight above J3, for
    the programming connector."""
    socket = program_socket_box()
    clearance = constants.CONTROLLER_PROGRAM_SOCKET_CLEARANCE
    x_span = models.Span(start=socket.x_span.start - clearance, end=socket.x_span.end + clearance)
    return models.Box(
        x_span=x_span,
        y_span=models.Span(start=socket.y_span.start - clearance, end=socket.y_span.end + clearance),
        z_span=models.Span(start=ceiling_z(), end=constants.WALL_TOP_Z),
    )


def program_header_relief() -> models.Box:
    """The blind pocket in the compartment face of the panel behind the holes of J3 of the controller board, which takes
    the pin tails and solder joints. It reaches ``CHAIN_RELIEF_END_MARGIN`` past the axes of the outer holes and
    ``CHAIN_RELIEF_HALF_WIDTH`` above and below the row. It is not a window: that would cut into a PowerBoost boss on the
    other face of the panel."""
    pins = program_header_points()
    face = compartment.compartment_wall_span().start
    return models.Box(
        x_span=models.Span(start=face, end=face + constants.CONTROLLER_PROGRAM_RELIEF_DEPTH),
        y_span=models.Span(
            start=min(pin.row_y for pin in pins) - constants.CHAIN_RELIEF_END_MARGIN,
            end=max(pin.row_y for pin in pins) + constants.CHAIN_RELIEF_END_MARGIN,
        ),
        z_span=models.Span(
            start=pins[0].row_z - constants.CHAIN_RELIEF_HALF_WIDTH,
            end=pins[0].row_z + constants.CHAIN_RELIEF_HALF_WIDTH,
        ),
    )


#### Deck fittings ####


def deck_hole_x() -> float:
    """X of the axes of the button and the sensor in the deck (17.35)."""
    return panel_x() + constants.CONTROLLER_DECK_HOLE_OFFSET


def button_hole() -> models.Cylinder:
    """The hole through the deck for the bush of the push button."""
    return _deck_rod(constants.CONTROLLER_BUTTON_HOLE_DIAMETER, constants.CONTROLLER_BUTTON_ROW_Y, deck_z_span())


def button_body() -> models.Cylinder:
    """The room for the body and the wires of the push button, under the deck."""
    top = deck_z_span().start
    span = models.Span(start=top - constants.CONTROLLER_BUTTON_BODY_DEPTH, end=top)
    return _deck_rod(constants.CONTROLLER_BUTTON_BODY_DIAMETER, constants.CONTROLLER_BUTTON_ROW_Y, span)


def sensor_seat() -> models.Cylinder:
    """The seat in the top of the deck that holds the light sensor, down to the top of the 45 degree cone on whose face the
    body rests."""
    cone_top = constants.CONTROLLER_SENSOR_SEAT_DEPTH - (constants.CONTROLLER_SENSOR_SEAT_DIAMETER - _SENSOR_BODY_DIAMETER) / 2
    span = models.Span(start=constants.WALL_TOP_Z - cone_top, end=constants.WALL_TOP_Z)
    return _deck_rod(constants.CONTROLLER_SENSOR_SEAT_DIAMETER, constants.CONTROLLER_SENSOR_ROW_Y, span)


def sensor_lead_hole() -> models.Cylinder:
    """The straight hole for the sensor leads, from the underside of the deck to the bottom of the cone of the seat."""
    cone_height = (constants.CONTROLLER_SENSOR_SEAT_DIAMETER - constants.CONTROLLER_SENSOR_LEAD_HOLE_DIAMETER) / 2
    span = models.Span(start=deck_z_span().start, end=sensor_seat().z_span.start - cone_height)
    return _deck_rod(constants.CONTROLLER_SENSOR_LEAD_HOLE_DIAMETER, constants.CONTROLLER_SENSOR_ROW_Y, span)


def button_bush() -> models.Cylinder:
    """The bush of the push button as it sits in its hole (a display model: the deck thickness only)."""
    return button_hole()


def sensor_body() -> models.Cylinder:
    """The 5 mm light sensor in its seat, its top flush with the deck (a display model)."""
    span = models.Span(start=constants.WALL_TOP_Z - constants.CONTROLLER_SENSOR_SEAT_DEPTH, end=constants.WALL_TOP_Z)
    return _deck_rod(_SENSOR_BODY_DIAMETER, constants.CONTROLLER_SENSOR_ROW_Y, span)


#### Printed pieces ####


def back_clip_box() -> models.Box:
    """What the back end of the tray is clipped to for the back piece: everything behind the panel."""
    return _clip_box(constants.TRAY_START_X - _CLIP_REACH, panel_x())


def card_part_clip_box() -> models.Box:
    """What the side walls and rails are clipped to for the middle and front piece: everything from the middle piece's
    back faces on."""
    return _clip_box(card_part_start_x(), constants.TRAY_END_X + _CLIP_REACH)


def printed_pieces() -> list[models.PrintedPiece]:
    """The back, middle and front piece of the controller tray."""
    split = joints.body_spans(joints.controller_cut())
    spans = {
        models.ControllerPieceId.BACK: models.Span(start=constants.TRAY_START_X, end=deck_front_x()),
        models.ControllerPieceId.MIDDLE: models.Span(start=card_part_start_x(), end=split[models.PieceId.BACK].end),
        models.ControllerPieceId.FRONT: split[models.PieceId.FRONT],
    }
    z_span = models.Span(start=constants.BOX_FLOOR_Z, end=constants.WALL_TOP_Z)
    return [
        models.PrintedPiece(
            name=f"controller_tray_{piece.value}_body",
            piece=piece,
            x_span=x_span,
            z_span=z_span,
            print_z_offset=constants.WALL_TOP_Z if piece == models.ControllerPieceId.BACK else constants.BOX_FLOOR_Z,
            slot_indices=[],
            deck_down=piece == models.ControllerPieceId.BACK,
        )
        for piece, x_span in spans.items()
    ]


###### PRIVATE ######


def _around(middle: float, half: float) -> models.Span:
    return models.Span(start=middle - half, end=middle + half)


def _program_header_middle_y() -> float:
    points = program_header_points()
    return (points[0].row_y + points[-1].row_y) / 2


def _point(x: float, z: float) -> models.ProfilePoint:
    return models.ProfilePoint(x=x, z=z)


def _inner_box(x_span: models.Span, z_span: models.Span) -> models.Box:
    return models.Box(x_span=x_span, y_span=floor.symmetric_span(floor.inner_half_width()), z_span=z_span)


def _clip_box(x_start: float, x_end: float) -> models.Box:
    return models.Box(
        x_span=models.Span(start=x_start, end=x_end),
        y_span=floor.symmetric_span(floor.half_width() + _CLIP_REACH),
        z_span=models.Span(start=constants.BOX_FLOOR_Z - _CLIP_REACH, end=constants.WALL_TOP_Z + _CLIP_REACH),
    )


def _deck_rod(diameter: float, row_y: float, z_span: models.Span) -> models.Cylinder:
    return floor.vertical_cylinder(diameter, deck_hole_x(), row_y, z_span)
