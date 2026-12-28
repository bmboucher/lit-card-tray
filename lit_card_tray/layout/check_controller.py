"""
Design checks of the controller tray: the lean of its cards, the slanted wall and the deck that laps onto it, the button,
the sensor and the leaning card, the locating tenons, the inlet slots, the screw joint and the split into printed
pieces, with the checks of ``check_battery``, ``check_grille`` and ``check_program_header``.
"""

import math

from lit_card_tray import constants, models
from lit_card_tray.layout import (
    battery_bay,
    cards,
    check_battery,
    check_grille,
    check_program_header,
    check_support,
    compartment,
    controller_joint,
    controller_tray,
    floor,
    joints,
    powerboost,
    wiring,
)

_LEAN_RANGE_MINIMUM_DEGREES: float = 5.0
_MIN_WALL_THICKNESS: float = 1.6
_MIN_FLOOR_THICKNESS: float = 1.2
_MIN_LAP_LAND: float = 0.6
_MIN_LEDGE: float = 1.2
_MIN_LIP: float = 2.0
_MAX_GUSSET_DEGREES: float = 45.0
_MIN_CARD_EDGE: float = 2.0
_MIN_DECK_PAST_PARTS: float = 2.0
_MIN_DECK_UNDER_SENSOR: float = 0.6
_MIN_SEAT_STEP: float = 0.4
_MIN_LEAD_HOLE_LENGTH: float = 0.2
_MIN_BUTTON_TO_PANEL: float = 0.5
_MIN_BUTTON_SIDE_CLEARANCE: float = 0.5
_MIN_FEATURE_SPACING: float = 1.0
_MIN_TENON_MARGIN: float = 1.0
_TENON_GAP_RANGE: tuple[float, float] = (0.1, 0.25)
_MIN_INLET_RIB: float = 1.2
_MIN_INLET_TO_BAY: float = 2.0
_MIN_INLET_TO_NOTCH: float = 1.5
_MIN_INLET_TO_BACK: float = 1.5
_MIN_INLET_AREA: float = 80.0
_MIN_ENGAGEMENT: float = 2.0
_MIN_UNDER_HEAD: float = 1.2
_MIN_BORE_ABOVE_BOARD: float = 1.0
_MIN_BORE_TO_SIDE: float = 0.5
_MIN_BOSS_WALL: float = 1.2
_MIN_BEYOND_INSERT_HOLE: float = 0.6
_MIN_BOSS_BEHIND_PLUG: float = 0.5
_MIN_BOSS_TO_BUTTON: float = 0.8
_MIN_BOSS_OVER_PLUG: float = 0.3
_MIN_BIN_CUT_MARGIN: float = 1.0
_MIN_LOWER_LUG_WALL: float = 1.2
_MIN_LOWER_HEAD_ABOVE_FLOOR: float = 0.1
_MIN_LOWER_PAD_ROUND_RECESS: float = 0.6
_MIN_LOWER_LUG_TO_POWERBOOST: float = 0.5
_MIN_LOWER_LUG_TO_BOARD_HOLE: float = 0.6


def problems() -> list[str]:
    """Every violated invariant of the controller tray."""
    return [
        *_check_lean(),
        *_check_wall_and_deck(),
        *_check_deck_fittings(),
        *_check_tenons_and_inlets(),
        *_check_joint(),
        *_check_lower_joint(),
        *_check_pieces(),
        *check_battery.problems(),
        *check_grille.problems(),
        *check_program_header.problems(),
    ]


def inlet_area() -> float:
    """Open area of the inlet slots."""
    width = constants.CONTROLLER_INLET_WIDTH
    low, high = constants.CONTROLLER_INLET_Z_SPAN
    return len(constants.CONTROLLER_INLET_X) * (width * (high - low) + width**2 / 4)


###### PRIVATE ######


def _check_lean() -> list[str]:
    found = check_support.equal(
        "lid gap of the card leaning in the controller tray against ten cards of a regular tray (CONTROLLER_FLOOR_THICKNESS)",
        controller_tray.card_lid_gap(),
        cards.stack_lid_clearance(constants.PILE_CARD_COUNT),
    )
    label = "lean angle of the controller tray in degrees (CONTROLLER_FLOOR_THICKNESS, CARD_HEIGHT)"
    degrees = math.degrees(controller_tray.lean_angle())
    found += check_support.at_least(label, degrees, _LEAN_RANGE_MINIMUM_DEGREES)
    found += check_support.at_most(label, degrees, constants.LEAN_ANGLE)
    return found


def _check_wall_and_deck() -> list[str]:
    found: list[str] = []
    for label, value, minimum in (
        ("thickness of the slanted wall (CONTROLLER_SLANT_WALL_THICKNESS)", constants.CONTROLLER_SLANT_WALL_THICKNESS, _MIN_WALL_THICKNESS),
        ("thickness of the front wall of the card bin (CONTROLLER_FRONT_WALL_THICKNESS)", constants.CONTROLLER_FRONT_WALL_THICKNESS, _MIN_WALL_THICKNESS),
        ("thickness of the floor of the card bin (CONTROLLER_FLOOR_THICKNESS)", constants.CONTROLLER_FLOOR_THICKNESS, _MIN_FLOOR_THICKNESS),
        ("land at the front edge of the deck (CONTROLLER_LAP_LAND)", constants.CONTROLLER_LAP_LAND, _MIN_LAP_LAND),
        ("ledge under the front edge of the deck (CONTROLLER_LEDGE_WIDTH)", constants.CONTROLLER_LEDGE_WIDTH, _MIN_LEDGE),
        ("lip of the slanted wall over the deck (CONTROLLER_LAP_LAND, CONTROLLER_SLANT_WALL_THICKNESS)", controller_tray.lip_width(), _MIN_LIP),
    ):
        found += check_support.at_least(label, value, minimum)
    found += check_support.at_most(
        "angle from vertical of the gusset under the ledge in degrees (CONTROLLER_LEDGE_GUSSET_Z)",
        math.degrees(controller_tray.ledge_gusset_angle()),
        _MAX_GUSSET_DEGREES,
    )
    covered = (
        ("PowerBoost", max(box.x_span.end for box in powerboost.component_boxes())),
        ("button body", check_support.cylinder_box(controller_tray.button_body()).x_span.end),
        ("back of the pack", battery_bay.battery_box().x_span.start),
    )
    for name, end in covered:
        found += check_support.at_least(
            f"deck beyond the {name} (CONTROLLER_SLANT_FOOT_X)", controller_tray.deck_front_x() - end, _MIN_DECK_PAST_PARTS
        )
    found += check_support.at_least(
        "height under the deck over the roof of the wire window (WIRE_WINDOW_TOP_Z)",
        controller_tray.deck_z_span().start - constants.WIRE_WINDOW_TOP_Z,
        wiring.driver_wires()[0].diameter,
    )
    return found


def _check_deck_fittings() -> list[str]:
    hole_x = controller_tray.deck_hole_x()
    seat = controller_tray.sensor_seat()
    body = controller_tray.button_body()
    plug = powerboost.usb_plug_box()
    found = check_support.at_least(
        "deck left under the rim of the sensor (CONTROLLER_SENSOR_SEAT_DEPTH)",
        controller_tray.sensor_body().z_span.start - controller_tray.deck_z_span().start,
        _MIN_DECK_UNDER_SENSOR,
    )
    found += check_support.at_least(
        "straight part of the lead hole of the sensor (CONTROLLER_SENSOR_SEAT_DEPTH)",
        controller_tray.sensor_lead_hole().z_span.length,
        _MIN_LEAD_HOLE_LENGTH,
    )
    found += check_support.at_least(
        "cone of the sensor seat round the lead hole (CONTROLLER_SENSOR_SEAT_DIAMETER)",
        (constants.CONTROLLER_SENSOR_SEAT_DIAMETER - constants.CONTROLLER_SENSOR_LEAD_HOLE_DIAMETER) / 2,
        _MIN_SEAT_STEP,
    )
    for name, end in (
        ("button zone (CONTROLLER_BUTTON_ZONE_RADIUS)", hole_x + constants.CONTROLLER_BUTTON_ZONE_RADIUS),
        ("sensor zone (CONTROLLER_SENSOR_ZONE_RADIUS)", hole_x + constants.CONTROLLER_SENSOR_ZONE_RADIUS),
        ("sheath of a USB plug (CONTROLLER_USB_PLUG_SHEATH_SIZE)", plug.x_span.end),
    ):
        found += check_support.at_least(
            f"distance of the leaning card from the {name}, CONTROLLER_SLANT_FOOT_X",
            controller_tray.card_edge_clearance(end),
            _MIN_CARD_EDGE,
        )
    found += check_support.at_least(
        "button body to the panel (CONTROLLER_DECK_HOLE_OFFSET, CONTROLLER_BUTTON_BODY_DIAMETER)",
        hole_x - body.radius - controller_tray.panel_x(),
        _MIN_BUTTON_TO_PANEL,
    )
    found += check_support.at_least(
        "button body to the side wall (CONTROLLER_BUTTON_ROW_Y)",
        floor.inner_half_width() - abs(body.y_span.start) - body.radius,
        _MIN_BUTTON_SIDE_CLEARANCE,
    )
    found += check_support.at_least(
        "button body to the sensor seat (CONTROLLER_BUTTON_ROW_Y, CONTROLLER_SENSOR_ROW_Y)",
        abs(body.y_span.start - seat.y_span.start) - body.radius - seat.radius,
        _MIN_FEATURE_SPACING,
    )
    return found


def _check_tenons_and_inlets() -> list[str]:
    tenon = controller_tray.tenons()[0]
    low_gap, high_gap = _TENON_GAP_RANGE
    label = "gap of a tenon to its side wall (CONTROLLER_LAP_GAP)"
    gap = floor.inner_half_width() - tenon.y_span.end
    found = check_support.at_least(label, gap, low_gap) + check_support.at_most(label, gap, high_gap)
    found += check_support.at_least(
        "tenon below the joint bosses (CONTROLLER_TENON_Z_SPAN)",
        controller_joint.boss_bottom_z()
        - (floor.inner_half_width() - controller_joint.boss_inner_y())
        - max(point.z for point in tenon.profile),
        _MIN_TENON_MARGIN,
    )
    found += check_support.at_least(
        "tenon to the inlet slots in the side view (CONTROLLER_TENON_Z_SPAN, CONTROLLER_INLET_Z_SPAN)",
        _tenon_to_inlets(),
        _MIN_TENON_MARGIN,
    )
    return found + _check_inlets()


def _tenon_to_inlets() -> float:
    """Distance in the (X, Z) plane from a tenon to the nearest inlet slot."""
    outline = check_battery.outline_shape(controller_tray.tenons()[0].profile)
    return min(outline.distance(check_battery.outline_shape(slot.profile)) for slot in controller_tray.inlet_slots())


def _check_inlets() -> list[str]:
    starts, width = constants.CONTROLLER_INLET_X, constants.CONTROLLER_INLET_WIDTH
    slots = controller_tray.inlet_slots()
    ribs = [second - first - width for first, second in zip(starts, starts[1:])]
    found = check_support.at_least("rib between two inlet slots (CONTROLLER_INLET_X)", min(ribs), _MIN_INLET_RIB)
    found += check_support.at_least(
        "inlet slots to the back face of the middle piece (CONTROLLER_INLET_X)",
        starts[0] - controller_tray.card_part_start_x(),
        _MIN_INLET_TO_BACK,
    )
    for name, other, minimum in (
        ("bay", battery_bay.bay_profile(), _MIN_INLET_TO_BAY),
        ("lead notch", battery_bay.lead_notch().profile, _MIN_INLET_TO_NOTCH),
    ):
        nearest = min(check_battery.outline_shape(slot.profile).distance(check_battery.outline_shape(other)) for slot in slots)
        found += check_support.at_least(f"inlet slots to the {name} (CONTROLLER_INLET_X)", nearest, minimum)
    found += check_support.at_least("open area of the inlet slots (CONTROLLER_INLET_WIDTH)", inlet_area(), _MIN_INLET_AREA)
    return found


def _check_joint() -> list[str]:
    board_top = constants.DRIVER_BOARD_BOTTOM_Z + constants.DRIVER_BOARD_HEIGHT
    lug_top = max(point.z for lug in controller_tray.lugs() for point in lug.gusset)
    bore_radius = constants.CONTROLLER_JOINT_COUNTERBORE_DIAMETER / 2
    hole_radius = constants.INSERT_HOLE_DIAMETER / 2
    found = check_support.at_least("thread of a joint screw in its insert (SCREW_LENGTH)", controller_joint.insert_engagement(), _MIN_ENGAGEMENT)
    found += check_support.at_least("panel under the head of a joint screw", controller_joint.head_cover(), _MIN_UNDER_HEAD)
    found += check_support.at_least(
        "head and screwdriver of a joint screw above the controller board and its upper lugs (CONTROLLER_JOINT_SCREW_Z)",
        constants.CONTROLLER_JOINT_SCREW_Z - bore_radius - max(board_top, lug_top),
        _MIN_BORE_ABOVE_BOARD,
    )
    found += check_support.at_least(
        "head and screwdriver of a joint screw under the ceiling (CONTROLLER_JOINT_SCREW_Z)",
        controller_tray.ceiling_z() - constants.CONTROLLER_JOINT_SCREW_Z - bore_radius,
        _MIN_BORE_TO_SIDE,
    )
    found += check_support.at_least(
        "head and screwdriver of a joint screw inside the side face of the compartment (CONTROLLER_JOINT_SCREW_Y)",
        constants.DRIVER_COMPARTMENT_HALF_WIDTH - constants.CONTROLLER_JOINT_SCREW_Y - bore_radius,
        _MIN_BORE_TO_SIDE,
    )
    for label, value in (
        ("beside its insert hole (CONTROLLER_JOINT_BOSS_WALL)", constants.CONTROLLER_JOINT_BOSS_WALL),
        ("below its insert hole (CONTROLLER_JOINT_BOSS_FLOOR)", constants.CONTROLLER_JOINT_BOSS_FLOOR),
        ("above its insert hole (CONTROLLER_JOINT_SCREW_Z)", controller_tray.deck_seat_z() - constants.CONTROLLER_JOINT_SCREW_Z - hole_radius),
    ):
        found += check_support.at_least(f"wall of a joint boss {label}", value, _MIN_BOSS_WALL)
    found += check_support.at_least(
        "joint boss beyond the end of its insert hole (CONTROLLER_JOINT_BOSS_LENGTH)",
        constants.CONTROLLER_JOINT_BOSS_LENGTH - constants.LED_INSERT_HOLE_DEPTH,
        _MIN_BEYOND_INSERT_HOLE,
    )
    return found + _check_boss_neighbours()


def _check_lower_joint() -> list[str]:
    insert_radius = constants.INSERT_HOLE_DIAMETER / 2
    recess_radius = constants.CONTROLLER_JOINT_COUNTERBORE_DIAMETER / 2
    half, length = constants.CONTROLLER_LOWER_JOINT_LUG_HALF_WIDTH, constants.CONTROLLER_LOWER_JOINT_LUG_LENGTH
    offset = constants.CONTROLLER_LOWER_JOINT_SCREW_OFFSET
    hole = controller_joint.lower_insert_holes()[0]
    tip_top = controller_joint.lower_lug_underside_z() + constants.CONTROLLER_LOWER_JOINT_LUG_TIP_HEIGHT
    over_edge = tip_top + length - offset - insert_radius
    found: list[str] = []
    for label, value, minimum in (
        ("thread of a lower joint screw in its insert (SCREW_LENGTH)", controller_joint.lower_insert_engagement(), _MIN_ENGAGEMENT),
        ("pad under the head of a lower joint screw (CONTROLLER_LOWER_JOINT_PAD_TOP_Z)", controller_joint.lower_head_cover(), _MIN_UNDER_HEAD),
        ("head of a lower joint screw above the box floor (CONTROLLER_LOWER_JOINT_HEAD_RECESS_DEPTH)",
         controller_joint.lower_head_above_floor(), _MIN_LOWER_HEAD_ABOVE_FLOOR),
        ("shaft of a lower joint screw short of the end of its insert hole (SCREW_LENGTH)",
         hole.z_span.end - controller_joint.lower_screw_shafts()[0].z_span.end, 0.0),
        ("wall of a lower lug beside its insert hole (CONTROLLER_LOWER_JOINT_LUG_HALF_WIDTH)", half - insert_radius, _MIN_LOWER_LUG_WALL),
        ("wall of a lower lug beyond its insert hole (CONTROLLER_LOWER_JOINT_LUG_LENGTH)",
         length - offset - insert_radius, _MIN_LOWER_LUG_WALL),
        ("lower lug over the end of its insert hole (CONTROLLER_LOWER_JOINT_LUG_TIP_HEIGHT)", over_edge - hole.z_span.end, _MIN_BEYOND_INSERT_HOLE),
        ("pad beside the head recess of a lower joint screw (CONTROLLER_LOWER_JOINT_LUG_HALF_WIDTH)",
         half - recess_radius, _MIN_LOWER_PAD_ROUND_RECESS),
        ("pad beyond the head recess of a lower joint screw (CONTROLLER_LOWER_JOINT_LUG_LENGTH)",
         length - offset - recess_radius, _MIN_LOWER_PAD_ROUND_RECESS),
    ):
        found += check_support.at_least(label, value, minimum)
    return found + _check_lower_lug_neighbours()


def _check_lower_lug_neighbours() -> list[str]:
    screw_y, half = constants.CONTROLLER_LOWER_JOINT_SCREW_Y, constants.CONTROLLER_LOWER_JOINT_LUG_HALF_WIDTH
    parts_end = max(box.y_span.end for box in powerboost.component_boxes())
    parts_end = max(parts_end, powerboost.plate_box().y_span.end)
    board_holes = max(hole.y_span.start for hole in compartment.driver_screw_holes() if hole.z_span.start < controller_tray.ceiling_z() / 2)
    found = check_support.at_least(
        "lower lug beside the PowerBoost parts (CONTROLLER_LOWER_JOINT_SCREW_Y)",
        screw_y - half - parts_end,
        _MIN_LOWER_LUG_TO_POWERBOOST,
    )
    found += check_support.at_least(
        "lower lug short of the insert hole of a lower lug of the board (CONTROLLER_LOWER_JOINT_SCREW_Y)",
        board_holes - constants.INSERT_HOLE_DIAMETER / 2 - (screw_y + half),
        _MIN_LOWER_LUG_TO_BOARD_HOLE,
    )
    return found


def _check_boss_neighbours() -> list[str]:
    plug = battery_bay.plug_box()
    button = controller_tray.button_body()
    inner = controller_joint.boss_inner_y()
    found = check_support.at_least(
        "joint boss behind the mated battery plug (CONTROLLER_JOINT_BOSS_LENGTH)",
        plug.x_span.start - controller_joint.boss_x_span().end,
        _MIN_BOSS_BEHIND_PLUG,
    )
    found += check_support.at_least(
        "joint boss to the button body (CONTROLLER_BUTTON_ROW_Y, CONTROLLER_JOINT_SCREW_Y)",
        inner - abs(button.y_span.start) - button.radius,
        _MIN_BOSS_TO_BUTTON,
    )
    if plug.y_span.end > inner:
        underside = controller_joint.boss_bottom_z() - (plug.y_span.end - inner)
        found += check_support.at_least(
            "joint boss above the mated battery plug as the pieces slide apart (CONTROLLER_JOINT_SCREW_Z)",
            underside - plug.z_span.end,
            _MIN_BOSS_OVER_PLUG,
        )
    return found


def _check_pieces() -> list[str]:
    found: list[str] = []
    cut = joints.split_key_x_span()
    for name, span in (
        ("foot of the slanted wall", models.Span(start=controller_tray.card_part_start_x(), end=constants.CONTROLLER_SLANT_FOOT_X)),
        ("front wall of the card bin", controller_tray.front_wall_box().x_span),
    ):
        found += check_support.at_least(
            f"distance of the body cut (SPLIT_DIVIDER_INDEX) to the {name}", check_support.span_gap(cut, span), _MIN_BIN_CUT_MARGIN
        )
    volume = constants.PRINTER_BUILD_VOLUME
    pieces = controller_tray.printed_pieces()
    for piece in pieces:
        for axis_name, size, limit in (
            ("length", piece.x_span.length, volume[0]),
            ("width", constants.TRAY_WIDTH, volume[1]),
            ("height", piece.z_span.length, volume[2]),
        ):
            found += check_support.at_most(f"{axis_name} of {piece.name} (PRINTER_BUILD_VOLUME)", size, limit)
    if {piece.piece for piece in pieces} != set(models.ControllerPieceId):
        found.append("the controller tray does not have a back, a middle and a front piece")
    return found
