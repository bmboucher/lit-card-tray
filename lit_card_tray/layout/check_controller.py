"""Design checks of the controller tray: its deck, its control chamber, the fit of the button and the sensor, the card bin
and the split into printed pieces."""

from lit_card_tray import constants, models
from lit_card_tray.layout import check_support, controller_tray, floor, joints, wiring

_MAX_ROOF_BRIDGE: float = 12.0
_MIN_DECK_UNDER_SENSOR: float = 0.6
_MIN_BUTTON_SIDE_CLEARANCE: float = 0.5
_MIN_FEATURE_SPACING: float = 1.0
_MIN_DECK_AROUND_HOLE: float = 1.5
_MIN_WALL_THICKNESS: float = 1.6
_MIN_FLOOR_THICKNESS: float = 1.2
_MIN_BIN_CUT_MARGIN: float = 1.0
_MIN_DECK_UNDER_WINDOW: float = 10.0
_MIN_SEAT_STEP: float = 0.4


def problems() -> list[str]:
    """Every violated invariant of the controller tray."""
    return _check_deck() + _check_button() + _check_walls() + _check_pieces()


###### PRIVATE ######


def _check_deck() -> list[str]:
    found: list[str] = []
    found += check_support.at_most(
        "length of the bridge of the deck over the control chamber (CONTROLLER_CHAMBER_LENGTH)",
        controller_tray.chamber_x_span().length,
        _MAX_ROOF_BRIDGE,
    )
    found += check_support.at_least(
        "deck left under the counterbore of the sensor (CONTROLLER_DECK_THICKNESS, CONTROLLER_SENSOR_SEAT_DEPTH)",
        controller_tray.sensor_lead_hole().z_span.length,
        _MIN_DECK_UNDER_SENSOR,
    )
    found += check_support.at_least(
        "ledge of the sensor seat round the lead hole (CONTROLLER_SENSOR_SEAT_DIAMETER, CONTROLLER_SENSOR_LEAD_HOLE_DIAMETER)",
        (constants.CONTROLLER_SENSOR_SEAT_DIAMETER - constants.CONTROLLER_SENSOR_LEAD_HOLE_DIAMETER) / 2,
        _MIN_SEAT_STEP,
    )
    for hole in [*controller_tray.button_holes(), controller_tray.sensor_seat()]:
        half_length = controller_tray.chamber_x_span().length / 2
        found += check_support.at_least(
            f"deck over the chamber beside the hole at Y={hole.y_span.start:.1f} (CONTROLLER_CHAMBER_LENGTH)",
            half_length - hole.radius,
            _MIN_DECK_AROUND_HOLE,
        )
    return found


def _check_button() -> list[str]:
    found: list[str] = []
    if not 0 < constants.CONTROLLER_BUTTON_COUNT <= len(constants.CONTROLLER_BUTTON_ROW_Y):
        found.append("CONTROLLER_BUTTON_COUNT is not between 1 and the number of positions of CONTROLLER_BUTTON_ROW_Y")
    seat = controller_tray.sensor_seat()
    for body in controller_tray.button_bodies():
        label = f"button body at Y={body.y_span.start:.1f}"
        found += check_support.at_least(
            f"clearance of the {label} to the walls of the chamber (CONTROLLER_BUTTON_BODY_DIAMETER, CONTROLLER_CHAMBER_LENGTH)",
            controller_tray.chamber_x_span().length / 2 - body.radius,
            _MIN_BUTTON_SIDE_CLEARANCE,
        )
        found += check_support.at_least(
            f"clearance of the {label} to the side wall (CONTROLLER_BUTTON_ROW_Y)",
            floor.inner_half_width() - abs(body.y_span.start) - body.radius,
            _MIN_BUTTON_SIDE_CLEARANCE,
        )
        found += check_support.at_least(
            f"distance of the {label} from the light sensor (CONTROLLER_BUTTON_ROW_Y, CONTROLLER_SENSOR_ROW_Y)",
            abs(body.y_span.start - seat.y_span.start) - body.radius - seat.radius,
            _MIN_FEATURE_SPACING,
        )
        found += check_support.at_least(
            f"room under the {label} above the box floor (CONTROLLER_BUTTON_BODY_DEPTH)",
            body.z_span.start - constants.BOX_FLOOR_Z,
            0.0,
        )
    return found


def _check_walls() -> list[str]:
    found: list[str] = []
    for label, thickness, minimum in (
        ("front wall of the control chamber (CONTROLLER_CHAMBER_WALL_THICKNESS)", constants.CONTROLLER_CHAMBER_WALL_THICKNESS, _MIN_WALL_THICKNESS),
        ("front wall of the card bin (CONTROLLER_FRONT_WALL_THICKNESS)", constants.CONTROLLER_FRONT_WALL_THICKNESS, _MIN_WALL_THICKNESS),
        ("floor of the card bin (CONTROLLER_FLOOR_THICKNESS)", constants.CONTROLLER_FLOOR_THICKNESS, _MIN_FLOOR_THICKNESS),
    ):
        found += check_support.at_least(f"thickness of the {label}", thickness, minimum)
    found += check_support.at_least(
        "wall left above the supply window (CONTROLLER_SUPPLY_WINDOW_SIDE_Z, WIRE_WINDOW_HALF_WIDTH)",
        controller_tray.deck_z_span().start - controller_tray.supply_window_apex_z(),
        _MIN_DECK_UNDER_WINDOW,
    )
    found += check_support.at_least(
        "height of the vertical sides of the supply window (CONTROLLER_SUPPLY_WINDOW_SIDE_Z, CONTROLLER_FLOOR_THICKNESS)",
        constants.CONTROLLER_SUPPLY_WINDOW_SIDE_Z - controller_tray.bin_floor_box().z_span.end,
        constants.DRIVER_WIRE_DIAMETER,
    )
    found += check_support.at_least(
        "height of the chamber under the roof of the wire window (WIRE_WINDOW_TOP_Z)",
        controller_tray.deck_z_span().start - constants.WIRE_WINDOW_TOP_Z,
        wiring.driver_wires()[0].diameter,
    )
    return found


def _check_pieces() -> list[str]:
    found: list[str] = []
    cut = joints.split_key_x_span()
    for name, span in (
        ("chamber front wall", controller_tray.chamber_wall_box().x_span),
        ("front wall of the card bin", controller_tray.front_wall_box().x_span),
    ):
        found += check_support.at_least(
            f"distance of the body cut (SPLIT_DIVIDER_INDEX) to the {name}", check_support.span_gap(cut, span), _MIN_BIN_CUT_MARGIN
        )
    volume = constants.PRINTER_BUILD_VOLUME
    for piece in controller_tray.printed_pieces():
        sizes: tuple[tuple[str, float, float], ...] = (
            ("length", piece.x_span.length, volume[0]),
            ("width", constants.TRAY_WIDTH, volume[1]),
            ("height", piece.z_span.length, volume[2]),
        )
        for axis_name, size, limit in sizes:
            found += check_support.at_most(f"{axis_name} of {piece.name} (PRINTER_BUILD_VOLUME)", size, limit)
    if {piece.piece for piece in controller_tray.printed_pieces()} != set(models.PieceId):
        found.append("the controller tray does not have a back and a front piece")
    return found
