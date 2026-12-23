"""
The controller tray, the seventh tray, in its own row frame (Y = 0 on its centreline).

Its back end is the back end of the regular tray without the connector notch on the +Y side: the compartment for the
controller board, the compartment wall, the lugs, the wire window, the solder reliefs and the rails beside the
compartment. Behind the compartment wall lie the control chamber, open downward and closed by a deck, the front wall of
the chamber, and one open card bin with a floor on the box floor. The tray is cut into two printed pieces with the cut and
keys of the regular tray.

The layout names the features it shares with the regular tray by the functions of ``compartment``, ``rim`` and ``joints``.
"""

from lit_card_tray import constants, models
from lit_card_tray.layout import compartment, floor, joints, rim

_SUPPLY_GABLE_RUN_PER_RISE: float = 1.0
"""Horizontal run of a side of the gable of the supply window per unit of its rise (45 degrees)."""

_SENSOR_BODY_DIAMETER: float = 5.0
"""Diameter of the modelled light sensor."""


def chamber_x_span() -> models.Span:
    """X extent of the control chamber, from the compartment wall to the chamber front wall (11.55 to 23.15)."""
    start = compartment.compartment_wall_span().end
    return models.Span(start=start, end=start + constants.CONTROLLER_CHAMBER_LENGTH)


def chamber_wall_x_span() -> models.Span:
    """X extent of the front wall of the control chamber (23.15 to 25.15)."""
    start = chamber_x_span().end
    return models.Span(start=start, end=start + constants.CONTROLLER_CHAMBER_WALL_THICKNESS)


def front_wall_x_span() -> models.Span:
    """X extent of the front wall of the card bin, at the front end of the tray (285.3 to 288.7)."""
    return models.Span(start=constants.TRAY_END_X - constants.CONTROLLER_FRONT_WALL_THICKNESS, end=constants.TRAY_END_X)


def bin_x_span() -> models.Span:
    """X extent of the inside of the card bin, between the chamber front wall and the front wall."""
    return models.Span(start=chamber_wall_x_span().end, end=front_wall_x_span().start)


def deck_z_span() -> models.Span:
    """Z extent of the deck over the control chamber (53 to 56)."""
    return models.Span(start=constants.WALL_TOP_Z - constants.CONTROLLER_DECK_THICKNESS, end=constants.WALL_TOP_Z)


def back_block_box() -> models.Box:
    """The block at the back end from which the compartment is cut: the compartment and its wall, over the inner width."""
    return _inner_box(
        models.Span(start=constants.TRAY_START_X, end=compartment.compartment_wall_span().end),
        models.Span(start=constants.BODY_BOTTOM_Z, end=constants.WALL_TOP_Z),
    )


def chamber_box() -> models.Box:
    """The empty space of the control chamber, from the box floor to the underside of the deck."""
    return _inner_box(chamber_x_span(), models.Span(start=constants.BOX_FLOOR_Z, end=deck_z_span().start))


def deck_box() -> models.Box:
    """The deck over the control chamber, before its holes."""
    return _inner_box(chamber_x_span(), deck_z_span())


def chamber_wall_box() -> models.Box:
    """The front wall of the control chamber, before the supply window, from the box floor to the wall top."""
    return _inner_box(chamber_wall_x_span(), _full_height())


def bin_floor_box() -> models.Box:
    """The floor of the card bin, which lies on the box floor."""
    top = constants.BOX_FLOOR_Z + constants.CONTROLLER_FLOOR_THICKNESS
    return _inner_box(bin_x_span(), models.Span(start=constants.BOX_FLOOR_Z, end=top))


def front_wall_box() -> models.Box:
    """The front wall of the card bin, from the box floor to the wall top."""
    return _inner_box(front_wall_x_span(), _full_height())


def bin_space() -> models.Box:
    """The room in the card bin: from its floor to the wall top, between its end walls and the side walls."""
    return _inner_box(bin_x_span(), models.Span(start=bin_floor_box().z_span.end, end=constants.WALL_TOP_Z))


def supply_window_apex_z() -> float:
    """Z of the tip of the gable of the supply window (16.5)."""
    return constants.CONTROLLER_SUPPLY_WINDOW_SIDE_Z + constants.WIRE_WINDOW_HALF_WIDTH / _SUPPLY_GABLE_RUN_PER_RISE


def supply_window_profile() -> list[models.CrossPoint]:
    """Outline (Y, Z) of the supply window through the chamber front wall: from the floor of the bin, as wide as the wire
    window, with vertical sides and a 45 degree gable, so that it prints without support."""
    half = constants.WIRE_WINDOW_HALF_WIDTH
    bottom = bin_floor_box().z_span.end
    side = constants.CONTROLLER_SUPPLY_WINDOW_SIDE_Z
    return [
        models.CrossPoint(row_y=-half, row_z=bottom),
        models.CrossPoint(row_y=half, row_z=bottom),
        models.CrossPoint(row_y=half, row_z=side),
        models.CrossPoint(row_y=0.0, row_z=supply_window_apex_z()),
        models.CrossPoint(row_y=-half, row_z=side),
    ]


def deck_hole_x() -> float:
    """X of the axes of the holes in the deck: the middle of the control chamber (17.35)."""
    return chamber_x_span().center


def button_row_ys() -> list[float]:
    """Y of each push button that is fitted."""
    return list(constants.CONTROLLER_BUTTON_ROW_Y[: constants.CONTROLLER_BUTTON_COUNT])


def button_holes() -> list[models.Cylinder]:
    """The hole through the deck for the bush of each fitted push button."""
    return [_deck_rod(constants.CONTROLLER_BUTTON_HOLE_DIAMETER, row_y, deck_z_span()) for row_y in button_row_ys()]


def button_bodies() -> list[models.Cylinder]:
    """The room for the body and the wires of each fitted push button, under the deck."""
    top = deck_z_span().start
    span = models.Span(start=top - constants.CONTROLLER_BUTTON_BODY_DEPTH, end=top)
    return [_deck_rod(constants.CONTROLLER_BUTTON_BODY_DIAMETER, row_y, span) for row_y in button_row_ys()]


def sensor_seat() -> models.Cylinder:
    """The counterbore in the top of the deck that holds the light sensor."""
    span = models.Span(start=constants.WALL_TOP_Z - constants.CONTROLLER_SENSOR_SEAT_DEPTH, end=constants.WALL_TOP_Z)
    return _deck_rod(constants.CONTROLLER_SENSOR_SEAT_DIAMETER, constants.CONTROLLER_SENSOR_ROW_Y, span)


def sensor_lead_hole() -> models.Cylinder:
    """The hole for the sensor leads from the bottom of the counterbore through the deck."""
    span = models.Span(start=deck_z_span().start, end=sensor_seat().z_span.start)
    return _deck_rod(constants.CONTROLLER_SENSOR_LEAD_HOLE_DIAMETER, constants.CONTROLLER_SENSOR_ROW_Y, span)


def button_bushes() -> list[models.Cylinder]:
    """The bush of each fitted push button as it sits in its hole (a display model: the deck thickness only)."""
    return button_holes()


def sensor_body() -> models.Cylinder:
    """The 5 mm light sensor in its counterbore, its top flush with the deck (a display model)."""
    return _deck_rod(_SENSOR_BODY_DIAMETER, constants.CONTROLLER_SENSOR_ROW_Y, sensor_seat().z_span)


def foot_blocks() -> list[models.Box]:
    """The foot blocks of the regular tray, ended at the front face of the compartment wall, so that the control chamber
    is open from below."""
    end = compartment.compartment_wall_span().end
    return [
        models.Box(x_span=models.Span(start=block.x_span.start, end=end), y_span=block.y_span, z_span=block.z_span)
        for block in rim.foot_blocks()
    ]


def ungapped_solids() -> list[models.Box]:
    """The rails and foot blocks that the wire gap does not cut: the side rails, the rails beside the compartment and the
    foot blocks."""
    return [*rim.side_rails(), *rim.compartment_side_rails(), *foot_blocks()]


def rim_solids() -> list[models.Box]:
    """The rails and foot blocks before the wire gap is cut: ``ungapped_solids`` and the rail under the compartment wall."""
    return [*ungapped_solids(), rim.wall_rail()]


def rail_gap() -> models.Box:
    """The wire gap of the rail under the compartment wall."""
    return next(gap for gap in rim.rail_gaps() if gap.x_span == rim.wall_rail().x_span)


def connector_notch() -> models.Box:
    """The one connector notch, through the -Y side wall, for the pins of the header of the controller board."""
    return next(notch for notch in compartment.connector_notches() if notch.y_span.end < 0)


def printed_pieces() -> list[models.PrintedPiece]:
    """The back and the front piece of the controller tray, cut at the cut of the regular tray. It has no light pipes."""
    regular = [piece for piece in joints.printed_pieces() if piece.kind == models.PieceKind.BODY]
    z_span = models.Span(start=constants.BOX_FLOOR_Z, end=constants.WALL_TOP_Z)
    return [
        models.PrintedPiece(
            name=f"controller_tray_{piece.piece.value}_body",
            kind=models.PieceKind.BODY,
            piece=piece.piece,
            x_span=piece.x_span,
            z_span=z_span,
            print_z_offset=constants.BOX_FLOOR_Z,
            slot_indices=[],
        )
        for piece in regular
    ]


###### PRIVATE ######


def _inner_box(x_span: models.Span, z_span: models.Span) -> models.Box:
    return models.Box(x_span=x_span, y_span=floor.symmetric_span(floor.inner_half_width()), z_span=z_span)


def _full_height() -> models.Span:
    return models.Span(start=constants.BOX_FLOOR_Z, end=constants.WALL_TOP_Z)


def _deck_rod(diameter: float, row_y: float, z_span: models.Span) -> models.Cylinder:
    return floor.vertical_cylinder(diameter, deck_hole_x(), row_y, z_span)
