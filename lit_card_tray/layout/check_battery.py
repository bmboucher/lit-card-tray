"""Design checks of the battery bay, its ledges and tongue, the plug window and the PowerBoost of the controller tray."""

import math

from lit_card_tray import constants
from lit_card_tray.layout import battery_bay, check_support, controller_tray, floor, powerboost, wiring

_PETG_MODULUS_MPA: float = 2000.0
"""Assumed modulus of elasticity of printed PETG."""

_MAX_TONGUE_STRAIN: float = 0.008
_MAX_ROOF_BRIDGE: float = 12.0
_MAX_WINDOW_BRIDGE: float = 10.0
_MIN_BAY_CLEARANCE: float = 0.3
_ROOF_GAP_RANGE: tuple[float, float] = (0.3, 0.8)
_SLOPE_GAP_RANGE: tuple[float, float] = (0.4, 0.6)
_MAX_REST_GAP: float = 0.05
_MIN_ABOVE_TONGUE: float = 0.5
_MIN_LIP_OVER_PACK: float = 2.9
_LIP_GAP_RANGE: tuple[float, float] = (0.4, 0.6)
_MIN_LAND: float = 0.8
_MIN_SLIT: float = 0.4
_MIN_LEDGE_BELOW_CONTACT: float = 1.5
_MIN_WALL_THICKNESS: float = 1.6
_MIN_WINDOW_WALL: float = 1.8
_MIN_LEAD_WAY: float = 4.0
_MIN_PLUG_ROOM: float = 1.0
_MIN_PART_CLEARANCE: float = 0.5
_MIN_TOP_CLEARANCE: float = 0.3
_MIN_ABOVE_WIRE_WINDOW: float = 3.0
_MIN_SCREW_CLEARANCE: float = 0.4
_MIN_BOSS_WALL: float = 1.2
_MIN_ENGAGEMENT: float = 2.0
_MIN_PILOT_SPARE: float = 0.3
_MIN_DECK_LIGAMENT: float = 1.2


def problems() -> list[str]:
    """Every violated invariant of the battery bay, its ledges, tongue and window, and the PowerBoost."""
    return _check_bay() + _check_cradle() + _check_tongue() + _check_window() + _check_powerboost() + _check_deck_openings()


def tongue_strain() -> float:
    """Largest strain of the tongue, at its root, when it is bent down far enough to free the battery."""
    return 1.5 * constants.CONTROLLER_TONGUE_THICKNESS * battery_bay.release_deflection() / battery_bay.tongue_length() ** 2


def tongue_stiffness() -> float:
    """Force at the lip per millimetre of its deflection, in N/mm, for a cantilever fixed at its root."""
    second_moment = constants.CONTROLLER_TONGUE_WIDTH * constants.CONTROLLER_TONGUE_THICKNESS**3 / 12
    return 3 * _PETG_MODULUS_MPA * second_moment / battery_bay.tongue_length() ** 3


def release_force() -> float:
    """Force at the lip that bends it far enough to free the battery, in N."""
    return tongue_stiffness() * battery_bay.release_deflection()


def roof_gaps() -> tuple[float, float]:
    """Distance from the upper cell to the flat top of the bay, and to its 45 degree slopes."""
    radius = constants.CONTROLLER_BATTERY_THICKNESS / 2
    upper = battery_bay.cell_centers()[1]
    roof_z = battery_bay.bay_roof_z()
    rise = roof_z - upper.z + constants.CONTROLLER_BAY_ROOF_WIDTH / 2
    return roof_z - upper.z - radius, rise / math.sqrt(2.0) - radius


###### PRIVATE ######


def _check_bay() -> list[str]:
    found = check_support.at_least(
        "clearance of the battery to each wall of the bay (CONTROLLER_BAY_CLEARANCE)",
        constants.CONTROLLER_BAY_CLEARANCE,
        _MIN_BAY_CLEARANCE,
    )
    for name, gap, (low, high) in zip(
        ("flat top", "slopes"), roof_gaps(), (_ROOF_GAP_RANGE, _SLOPE_GAP_RANGE), strict=True
    ):
        label = f"distance of the upper cell from the {name} of the bay (CONTROLLER_BAY_SIDE_Z, CONTROLLER_BATTERY_HEIGHT)"
        found += check_support.at_least(label, gap, low) + check_support.at_most(label, gap, high)
    found += check_support.at_most(
        "length of the bridge of the flat top of the bay (CONTROLLER_BAY_ROOF_WIDTH)",
        constants.CONTROLLER_BAY_ROOF_WIDTH,
        _MAX_ROOF_BRIDGE,
    )
    found += check_support.at_least(
        "wall above the flat top of the bay (CONTROLLER_BAY_ROOF_WIDTH, CONTROLLER_BAY_SIDE_Z)",
        constants.WALL_TOP_Z - battery_bay.bay_roof_z(),
        _MIN_WALL_THICKNESS,
    )
    for name, value in (
        ("partition (CONTROLLER_PARTITION_THICKNESS)", constants.CONTROLLER_PARTITION_THICKNESS),
        ("front wall of the bay (CONTROLLER_BAY_FRONT_WALL_THICKNESS)", constants.CONTROLLER_BAY_FRONT_WALL_THICKNESS),
    ):
        found += check_support.at_least(f"thickness of the {name}", value, _MIN_WALL_THICKNESS)
    return found


def _check_cradle() -> list[str]:
    gap = constants.CONTROLLER_BATTERY_BOTTOM_Z - battery_bay.rest_z()
    label = "gap of the battery to the ledges as modelled (CONTROLLER_BAY_LEDGE_WIDTH, CONTROLLER_BATTERY_BOTTOM_Z)"
    found = check_support.at_least(label, gap, 0.0) + check_support.at_most(label, gap, _MAX_REST_GAP)
    found += check_support.at_least(
        "face of a ledge below the line on which it touches the lower cell (CONTROLLER_BAY_CHANNEL_WIDTH, "
        "CONTROLLER_SCOOP_WIDTH)",
        battery_bay.ledge_face_below_contact(),
        _MIN_LEDGE_BELOW_CONTACT,
    )
    found += check_support.at_least(
        "lowest line of the battery above the tongue (CONTROLLER_BATTERY_BOTTOM_Z, CONTROLLER_TONGUE_THICKNESS)",
        constants.CONTROLLER_BATTERY_BOTTOM_Z - battery_bay.tongue_z_span().end,
        _MIN_ABOVE_TONGUE,
    )
    return found


def _check_tongue() -> list[str]:
    found = check_support.at_most(
        "strain of the tongue bent to free the battery (CONTROLLER_TONGUE_ROOT_Y, CONTROLLER_LIP_TOP_Z)",
        tongue_strain(),
        _MAX_TONGUE_STRAIN,
    )
    found += check_support.at_least(
        "slit beside the tongue (CONTROLLER_BAY_CHANNEL_WIDTH, CONTROLLER_TONGUE_WIDTH)",
        (constants.CONTROLLER_BAY_CHANNEL_WIDTH - constants.CONTROLLER_TONGUE_WIDTH) / 2,
        _MIN_SLIT,
    )
    found += check_support.at_least(
        "lip above the lowest line of the battery (CONTROLLER_LIP_TOP_Z)",
        constants.CONTROLLER_LIP_TOP_Z - constants.CONTROLLER_BATTERY_BOTTOM_Z,
        _MIN_LIP_OVER_PACK,
    )
    low, high = _LIP_GAP_RANGE
    label = "distance of the lip from the end of the battery (CONTROLLER_LIP_GAP)"
    found += check_support.at_least(label, constants.CONTROLLER_LIP_GAP, low)
    found += check_support.at_most(label, constants.CONTROLLER_LIP_GAP, high)
    found += check_support.at_least("flat top of the lip (CONTROLLER_LIP_LENGTH)", constants.CONTROLLER_LIP_LENGTH, _MIN_LAND)
    spare = constants.BOX_INNER_WIDTH - constants.ROW_COUNT * constants.TRAY_WIDTH
    found += check_support.at_most(
        "tip of the tongue or lead end beyond the +Y face, against the spare width of the seven trays in the box "
        "(CONTROLLER_LIP_GAP, CONTROLLER_LIP_LENGTH, CONTROLLER_BATTERY_LENGTH_WITH_LEAD)",
        battery_bay.face_protrusion(),
        spare,
    )
    return found


def _check_window() -> list[str]:
    window = battery_bay.plug_window()
    socket = powerboost.jst_box()
    plug_y, plug_z, plug_x = constants.CONTROLLER_PLUG_SIZE
    found: list[str] = []
    for label, value in (
        ("width of the window over the plug on each side", (window.x_span.length - plug_x) / 2),
        ("height of the window above the plug", window.z_span.end - socket.z_span.start - plug_z),
    ):
        found += check_support.at_least(f"{label} (CONTROLLER_PLUG_MARGIN)", value, _MIN_PLUG_ROOM)
    found += check_support.at_least(
        "mated plug inside the +Y face (CONTROLLER_PLUG_SIZE)", floor.half_width() - socket.y_span.end - plug_y, 0.0
    )
    found += check_support.at_most(
        "length of the bridge over the window (CONTROLLER_PLUG_MARGIN)", window.x_span.length, _MAX_WINDOW_BRIDGE
    )
    for label, value in (
        ("between the window and the compartment wall", window.x_span.start - controller_tray.chamber_x_span().start),
        ("between the window and the battery bay", controller_tray.bay_x_span().start - window.x_span.end),
        ("above the window", constants.WALL_TOP_Z - window.z_span.end),
    ):
        found += check_support.at_least(f"wall {label}", value, _MIN_WINDOW_WALL)
    found += check_support.at_least(
        "way for the lead from the bay to the window (CONTROLLER_LEAD_WAY_WIDTH)",
        constants.CONTROLLER_LEAD_WAY_WIDTH,
        _MIN_LEAD_WAY,
    )
    found += check_support.at_most(
        "bottom of the window above the lead (CONTROLLER_WINDOW_BOTTOM_Z)",
        constants.CONTROLLER_WINDOW_BOTTOM_Z,
        battery_bay.lead_box().z_span.start,
    )
    return found


def _check_powerboost() -> list[str]:
    plate = powerboost.plate_box()
    parts = powerboost.component_boxes()
    farthest = max(part.x_span.end for part in parts)
    found = check_support.at_least(
        "PowerBoost parts to the partition", controller_tray.partition_x_span().start - farthest, _MIN_PART_CLEARANCE
    )
    found += check_support.at_least(
        "PowerBoost edge under the deck (CONTROLLER_POWERBOOST_TOP_Z)",
        controller_tray.deck_z_span().start - plate.z_span.end,
        _MIN_TOP_CLEARANCE,
    )
    found += check_support.at_least(
        "PowerBoost to the side wall (CONTROLLER_POWERBOOST_ROW_Y)",
        floor.inner_half_width() - plate.y_span.end,
        _MIN_PART_CLEARANCE,
    )
    window_top = constants.WIRE_WINDOW_TOP_Z + wiring.driver_wires()[0].diameter
    found += check_support.at_least(
        "room for the wires under the PowerBoost (CONTROLLER_POWERBOOST_TOP_Z)",
        plate.z_span.start - window_top,
        _MIN_ABOVE_WIRE_WINDOW,
    )
    for name, other in (("push button", controller_tray.button_body()), ("light sensor", controller_tray.sensor_seat())):
        found += check_support.at_least(
            f"PowerBoost to the {name}",
            plate.y_span.start - (other.y_span.start + other.radius),
            _MIN_PART_CLEARANCE,
        )
    found += check_support.at_least(
        "screwdriver hole over the screw head (CONTROLLER_ACCESS_HOLE_DIAMETER)",
        constants.CONTROLLER_ACCESS_HOLE_DIAMETER - constants.SCREW_HEAD_DIAMETER,
        _MIN_SCREW_CLEARANCE,
    )
    found += check_support.at_least(
        "wall between a screwdriver hole and the top of the bay (CONTROLLER_BAY_ROOF_WIDTH)",
        min(hole.z_span.start - hole.radius for hole in powerboost.access_holes()) - battery_bay.bay_roof_z(),
        _MIN_WALL_THICKNESS,
    )
    found += check_support.at_least(
        "wall of a boss round its pilot hole (CONTROLLER_BOSS_HALF_SIZE)",
        constants.CONTROLLER_BOSS_HALF_SIZE - constants.CONTROLLER_BOSS_PILOT_DIAMETER / 2,
        _MIN_BOSS_WALL,
    )
    found += check_support.at_least(
        "thread of a screw in its boss (SCREW_LENGTH)", powerboost.thread_engagement(), _MIN_ENGAGEMENT
    )
    found += check_support.at_least(
        "pilot hole beyond the end of its screw (CONTROLLER_POWERBOOST_STANDOFF)",
        constants.CONTROLLER_POWERBOOST_STANDOFF - powerboost.thread_engagement(),
        _MIN_PILOT_SPARE,
    )
    found += check_support.at_most(
        "pilot hole against the screw (CONTROLLER_BOSS_PILOT_DIAMETER)",
        constants.CONTROLLER_BOSS_PILOT_DIAMETER,
        constants.SCREW_DIAMETER - 0.3,
    )
    return found


def _check_deck_openings() -> list[str]:
    opening = powerboost.usb_opening()
    connector = powerboost.usb_box()
    plug_x, plug_y = constants.CONTROLLER_USB_PLUG_SIZE
    found: list[str] = []
    found += check_support.at_least(
        "USB opening over the plug along X (CONTROLLER_USB_OPENING_SIZE)", opening.x_span.length - plug_x, 0.4
    )
    found += check_support.at_least(
        "USB opening over the plug along Y (CONTROLLER_USB_OPENING_SIZE)", opening.y_span.length - plug_y, 0.4
    )
    found += check_support.at_least(
        "USB opening inside the deck over the chamber",
        min(
            opening.x_span.start - controller_tray.chamber_x_span().start,
            controller_tray.partition_x_span().start - opening.x_span.end,
        ),
        0.0,
    )
    previous_end = max(opening.y_span.end, connector.y_span.end)
    for slot in powerboost.vent_slots():
        found += check_support.at_least(
            "deck left beside a vent slot (CONTROLLER_VENT_ROW_Y, CONTROLLER_VENT_WIDTH)",
            slot.y_span.start - previous_end,
            _MIN_DECK_LIGAMENT,
        )
        previous_end = slot.y_span.end
    found += check_support.at_least(
        "deck left between the last vent slot and the side wall", floor.inner_half_width() - previous_end, _MIN_DECK_LIGAMENT
    )
    seat = controller_tray.sensor_seat()
    found += check_support.at_least(
        "distance of the openings from the light sensor (CONTROLLER_SENSOR_ROW_Y)",
        opening.y_span.start - seat.y_span.start - seat.radius,
        _MIN_DECK_LIGAMENT,
    )
    return found
