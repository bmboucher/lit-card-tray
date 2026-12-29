"""Design checks of the battery bay, the retaining tongue, the lead and the PowerBoost of the controller tray."""

import math

import shapely

from lit_card_tray import constants, models
from lit_card_tray.layout import battery_bay, check_support, controller_joint, controller_tray, floor, powerboost, wiring

_PETG_MODULUS_MPA: float = 2000.0
"""Assumed modulus of elasticity of printed PETG."""

_MAX_TONGUE_STRAIN: float = 0.008
_MAX_ROOF_BRIDGE: float = 12.0
_MIN_BAY_CLEARANCE: float = 0.3
_MIN_WALL_OVER_BAY: float = 8.0
_MIN_WALL_BEHIND_BAY: float = 8.0
_MIN_SKIN: float = 0.6
_MIN_BEARING: float = 2.0
_MIN_TONGUE_BELOW_BAY: float = 0.3
_SPARE_WIDTH_MARGIN: float = 1.0
_MIN_NOTCH_ABOVE_LIP: float = 5.0
_MIN_NOTCH_BESIDE_WIRES: float = 2.0
_MIN_NOTCH_UNDER_WIRE: float = 0.5
_MAX_NOTCH_ROOF_DEGREES: float = 45.0
_MIN_PACK_TO_PARTS: float = 2.0
_MIN_PACK_TO_BUTTON: float = 1.2
_MIN_PLUG_TURN: float = 4.0
_MIN_USB_PLUG_TO_BOSS: float = 0.4
_MIN_LEAD_TO_BOARD: float = 1.0
_MIN_LEAD_SLACK: float = 30.0
_MIN_ABOVE_TONGUE: float = 0.5
_MIN_RESTING_ABOVE_TONGUE: float = 0.3
_MIN_LIP_OVER_PACK: float = 2.9
_LIP_GAP_RANGE: tuple[float, float] = (0.4, 0.6)
_MIN_LAND: float = 0.8
_MIN_SLIT: float = 0.4
_MIN_PART_CLEARANCE: float = 0.5
_MIN_TOP_CLEARANCE: float = 0.3
_MIN_IRON_ROOM: float = 5.0
_MIN_ABOVE_WIRE_WINDOW: float = 3.0
_MIN_BOSS_WALL: float = 1.5
_MIN_ENGAGEMENT: float = 2.0
_MIN_LUG_WALL_BESIDE: float = 1.5
_MIN_LUG_WALL_ABOVE: float = 1.2
_MIN_LUG_WALL_SHOULDER: float = 1.0
"""The shoulders of the PowerBoost lugs are cut back for the solder joints, so their wall is thinner than that of a boss."""
_MIN_LUG_TO_JOINT: float = 0.4
_MIN_LUG_ABOVE_WIRE_WINDOW: float = 2.0
_MIN_LUG_TO_JOINT_LUG: float = 1.0
_MIN_DECK_LIGAMENT: float = 1.2
_MIN_PLUG_MARGIN: float = 0.3


def problems() -> list[str]:
    """Every violated invariant of the battery bay, its tongue and lead notch, and the PowerBoost."""
    return _check_bay() + _check_tongue() + _check_lead() + _check_chamber() + _check_powerboost() + _check_lower_lugs() + _check_deck_openings()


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


def lug_shoulder_wall() -> float:
    """Least distance from the axis of a PowerBoost lug to a shoulder, less the radius of the insert hole."""
    hole = powerboost.insert_holes()[-1]
    lug = powerboost.lower_lugs()[-1]
    axis = shapely.Point(hole.y_span.start, hole.z_span.start)
    return shapely.Polygon([(point.row_y, point.row_z) for point in lug.profile]).exterior.distance(axis) - hole.radius


def lug_joint_clearance() -> float:
    """Least distance in the (Y, Z) plane from a PowerBoost lug or its gusset to the room of a solder joint on the back of the
    board."""
    shapes = [shapely.Polygon([(point.row_y, point.row_z) for point in lug.profile]) for lug in powerboost.lower_lugs()]
    shapes += [
        shapely.box(gusset.y_span.start, min(point.z for point in gusset.profile), gusset.y_span.end, max(point.z for point in gusset.profile))
        for gusset in powerboost.lower_lug_gussets()
    ]
    return min(
        shape.distance(shapely.Point(joint.y_span.start, joint.z_span.start)) - joint.radius
        for shape in shapes
        for joint in powerboost.back_joints()
    )


def lug_wire_room() -> float:
    """Height of the undersides of the PowerBoost lugs above a wire that lies on the top of the wire window."""
    underside = min(point.row_z for lug in powerboost.lower_lugs() for point in lug.profile)
    return underside - constants.WIRE_WINDOW_TOP_Z - wiring.driver_wires()[0].diameter


def outline_shape(profile: list[models.ProfilePoint]) -> shapely.Polygon:
    """The area of an (X, Z) outline."""
    return shapely.Polygon([(point.x, point.z) for point in profile])


def pack_distance(box: models.Box) -> float:
    """Distance in the (X, Z) plane from the pack's section to a box."""
    shape = shapely.box(box.x_span.start, box.z_span.start, box.x_span.end, box.z_span.end)
    return outline_shape(battery_bay.battery_section()).distance(shape)


###### PRIVATE ######


def _check_bay() -> list[str]:
    bay = outline_shape(battery_bay.bay_profile())
    pack = outline_shape(battery_bay.battery_section())
    found = check_support.at_least("clearance of the pack in the bay (CONTROLLER_BAY_CLEARANCE)", constants.CONTROLLER_BAY_CLEARANCE, _MIN_BAY_CLEARANCE)
    found += check_support.equal(
        "distance of the front flat of the pack from the slanted wall (CONTROLLER_BAY_CLEARANCE, CONTROLLER_SLANT_FOOT_X)",
        pack.distance(outline_shape(controller_tray.wall_profile())),
        constants.CONTROLLER_BAY_CLEARANCE,
    )
    found += check_support.at_most("bridge of the roof of the bay (CONTROLLER_BAY_ROOF_WIDTH)", constants.CONTROLLER_BAY_ROOF_WIDTH, _MAX_ROOF_BRIDGE)
    found += check_support.at_least(
        "roof of the bay above the pack (CONTROLLER_BAY_ROOF_WIDTH)",
        battery_bay.bay_roof_z() - battery_bay.battery_box().z_span.end,
        constants.CONTROLLER_BAY_CLEARANCE,
    )
    skin = constants.CONTROLLER_BAY_SKIN_THICKNESS
    bearing_low, bearing_high = battery_bay.wall_bearing()
    for label, value, minimum in (
        ("side wall above the roof of the bay (CONTROLLER_BATTERY_HEIGHT)", controller_tray.deck_seat_z() - battery_bay.bay_roof_z(), _MIN_WALL_OVER_BAY),
        ("side wall behind the bay (CONTROLLER_SLANT_FOOT_X)", bay.bounds[0] - controller_tray.card_part_start_x(), _MIN_WALL_BEHIND_BAY),
        ("skin over the bay on the -Y face (CONTROLLER_BAY_SKIN_THICKNESS)", skin, _MIN_SKIN),
        ("length of the pack in the -Y wall (CONTROLLER_BAY_SKIN_THICKNESS)", bearing_low, _MIN_BEARING),
        ("length of the pack in the +Y wall (CONTROLLER_BATTERY_LENGTH)", bearing_high, _MIN_BEARING),
    ):
        found += check_support.at_least(label, value, minimum)
    return found


def _check_tongue() -> list[str]:
    found = check_support.at_most(
        "strain of the tongue bent to free the battery (CONTROLLER_TONGUE_THICKNESS, CONTROLLER_TONGUE_ROOT_Y)",
        tongue_strain(),
        _MAX_TONGUE_STRAIN,
    )
    tongue_top = battery_bay.tongue_z_span().end
    lowest_bay = battery_bay.lower_cell_axis().z - battery_bay.bay_radius()
    for label, value, minimum in (
        ("tongue top below the bay (CONTROLLER_TONGUE_THICKNESS)", lowest_bay - tongue_top, _MIN_TONGUE_BELOW_BAY),
        ("lowest line of the battery above the tongue (CONTROLLER_BATTERY_BOTTOM_Z)", constants.CONTROLLER_BATTERY_BOTTOM_Z - tongue_top, _MIN_ABOVE_TONGUE),
        (
            "battery resting on the edges of its holes above the tongue (CONTROLLER_BAY_CLEARANCE)",
            constants.CONTROLLER_BATTERY_BOTTOM_Z - constants.CONTROLLER_BAY_CLEARANCE - tongue_top,
            _MIN_RESTING_ABOVE_TONGUE,
        ),
        ("slit beside the tongue (CONTROLLER_BAY_CHANNEL_WIDTH)", (constants.CONTROLLER_BAY_CHANNEL_WIDTH - constants.CONTROLLER_TONGUE_WIDTH) / 2, _MIN_SLIT),
        ("lip above the lowest line of the battery (CONTROLLER_LIP_TOP_Z)", constants.CONTROLLER_LIP_TOP_Z - constants.CONTROLLER_BATTERY_BOTTOM_Z, _MIN_LIP_OVER_PACK),
        ("flat top of the lip (CONTROLLER_LIP_LENGTH)", constants.CONTROLLER_LIP_LENGTH, _MIN_LAND),
    ):
        found += check_support.at_least(label, value, minimum)
    low, high = _LIP_GAP_RANGE
    label = "distance of the lip from the end of the battery (CONTROLLER_LIP_GAP)"
    found += check_support.at_least(label, constants.CONTROLLER_LIP_GAP, low)
    found += check_support.at_most(label, constants.CONTROLLER_LIP_GAP, high)
    spare = constants.BOX_INNER_WIDTH - constants.ROW_COUNT * constants.TRAY_WIDTH
    found += check_support.at_most(
        "tip of the tongue or wires beyond the +Y face, against the spare width of the seven trays in the box "
        "(CONTROLLER_LIP_LENGTH, CONTROLLER_BAY_SKIN_THICKNESS)",
        battery_bay.face_protrusion(),
        spare - _SPARE_WIDTH_MARGIN,
    )
    return found


def _check_lead() -> list[str]:
    notch = battery_bay.lead_notch().profile
    pair, wire = constants.CONTROLLER_BATTERY_WIRE_PAIR_WIDTH, battery_bay.wire_diameter()
    found = check_support.at_least("lead notch beside the wires (CONTROLLER_LEAD_NOTCH_WIDTH)", constants.CONTROLLER_LEAD_NOTCH_WIDTH - pair, _MIN_NOTCH_BESIDE_WIRES)
    found += check_support.at_least("lead notch under the wires (CONTROLLER_LEAD_NOTCH_DEPTH)", constants.CONTROLLER_LEAD_NOTCH_DEPTH - wire, _MIN_NOTCH_UNDER_WIRE)
    roof_run, roof_rise = notch[3].x - notch[2].x, notch[3].z - notch[2].z
    found += check_support.at_most(
        "roof of the lead notch from vertical in degrees (CONTROLLER_LEAD_NOTCH_DEPTH)",
        math.degrees(math.atan2(abs(roof_run), roof_rise)),
        _MAX_NOTCH_ROOF_DEGREES,
    )
    found += check_support.at_least(
        "lead notch above the lip of the tongue (CONTROLLER_LIP_TOP_Z)",
        min(point.z for point in notch) - constants.CONTROLLER_LIP_TOP_Z,
        _MIN_NOTCH_ABOVE_LIP,
    )
    found += check_support.at_most(
        "modelled length of the battery lead (CONTROLLER_BATTERY_LEAD_FREE_LENGTH)",
        battery_bay.lead_model_length(),
        constants.CONTROLLER_BATTERY_LEAD_FREE_LENGTH - _MIN_LEAD_SLACK,
    )
    return found


def _check_chamber() -> list[str]:
    button = check_support.cylinder_box(controller_tray.button_body())
    found: list[str] = []
    for label, box, minimum in (
        ("pack to the inductor (CONTROLLER_SLANT_FOOT_X)", powerboost.inductor_box(), _MIN_PACK_TO_PARTS),
        ("pack to the PowerBoost parts (CONTROLLER_SLANT_FOOT_X)", powerboost.parts_box(), _MIN_PACK_TO_PARTS),
        ("pack to the mated battery plug (CONTROLLER_SLANT_FOOT_X)", battery_bay.plug_box(), _MIN_PACK_TO_PARTS),
        ("pack to the button body (CONTROLLER_SLANT_FOOT_X)", button, _MIN_PACK_TO_BUTTON),
    ):
        found += check_support.at_least(label, pack_distance(box), minimum)
    found += check_support.at_least(
        "room between the mated battery plug and the +Y wall for the wires (CONTROLLER_POWERBOOST_ROW_Y)",
        floor.inner_half_width() - battery_bay.plug_box().y_span.end,
        _MIN_PLUG_TURN,
    )
    return found


def _check_powerboost() -> list[str]:
    plate = powerboost.plate_box()
    found = check_support.at_least("PowerBoost edge under the deck (CONTROLLER_POWERBOOST_TOP_Z)", controller_tray.deck_z_span().start - plate.z_span.end, _MIN_TOP_CLEARANCE)
    found += check_support.at_least("room for an iron over the PowerBoost inserts (CONTROLLER_POWERBOOST_TOP_Z)", powerboost.iron_room(), _MIN_IRON_ROOM)
    found += check_support.at_least("PowerBoost to the side wall (CONTROLLER_POWERBOOST_ROW_Y)", floor.inner_half_width() - plate.y_span.end, _MIN_PART_CLEARANCE)
    window_top = constants.WIRE_WINDOW_TOP_Z + wiring.driver_wires()[0].diameter
    found += check_support.at_least("room for the wires under the PowerBoost (CONTROLLER_POWERBOOST_TOP_Z)", plate.z_span.start - window_top, _MIN_ABOVE_WIRE_WINDOW)
    button = controller_tray.button_body()
    found += check_support.at_least("PowerBoost to the push button (CONTROLLER_POWERBOOST_ROW_Y)", plate.y_span.start - (button.y_span.start + button.radius), _MIN_PART_CLEARANCE)
    lead_hole = controller_tray.sensor_lead_hole()
    found += check_support.at_least(
        "sensor lead hole to the PowerBoost board (CONTROLLER_SENSOR_ROW_Y)",
        plate.y_span.start - lead_hole.y_span.start - lead_hole.radius,
        _MIN_LEAD_TO_BOARD,
    )
    found += check_support.at_least(
        "wall of a boss round its insert hole (CONTROLLER_BOSS_HALF_SIZE)",
        constants.CONTROLLER_BOSS_HALF_SIZE - powerboost.insert_holes()[0].radius,
        _MIN_BOSS_WALL,
    )
    found += check_support.at_least("thread of a screw in its insert (SCREW_LENGTH)", powerboost.insert_engagement(), _MIN_ENGAGEMENT)
    return found


def _check_lower_lugs() -> list[str]:
    """Walls of the PowerBoost lugs, their room to the solder joints on its back, to the wires under them and
    to the lugs of the lower joint screws."""
    half = constants.CONTROLLER_POWERBOOST_LUG_HALF_SIZE
    radius = powerboost.insert_holes()[-1].radius
    found: list[str] = []
    for label, value, minimum in (
        ("wall of a PowerBoost lug beside and below its insert hole (CONTROLLER_POWERBOOST_LUG_HALF_SIZE)",
         half - radius, _MIN_LUG_WALL_BESIDE),
        ("wall of a PowerBoost lug above its insert hole (CONTROLLER_POWERBOOST_LUG_TOP_HEIGHT)",
         constants.CONTROLLER_POWERBOOST_LUG_TOP_HEIGHT - radius, _MIN_LUG_WALL_ABOVE),
        ("wall of a PowerBoost lug at its shoulders (CONTROLLER_POWERBOOST_LUG_RIDGE_HALF_WIDTH)",
         lug_shoulder_wall(), _MIN_LUG_WALL_SHOULDER),
        ("PowerBoost lug to a solder joint on the back of the board (CONTROLLER_POWERBOOST_LUG_TOP_HEIGHT, "
         "CONTROLLER_POWERBOOST_LUG_RIDGE_HALF_WIDTH, POWERBOOST_BACK_JOINT_RADIUS)",
         lug_joint_clearance(), _MIN_LUG_TO_JOINT),
        ("PowerBoost lug above the wires of the wire window (CONTROLLER_POWERBOOST_TOP_Z)",
         lug_wire_room(), _MIN_LUG_ABOVE_WIRE_WINDOW),
        ("PowerBoost lug to a lower joint lug (CONTROLLER_LOWER_JOINT_SCREW_Y)",
         _lug_to_joint_lug(), _MIN_LUG_TO_JOINT_LUG),
    ):
        found += check_support.at_least(label, value, minimum)
    return found


def _lug_to_joint_lug() -> float:
    """Least distance between the blocks that bound a PowerBoost lug and a lower joint lug."""
    return min(
        check_support.box_gap(check_support.cross_prism_box(mine), check_support.prism_box(other))
        for mine in powerboost.lower_lugs()
        for other in controller_joint.lower_lugs()
    )


def _check_deck_openings() -> list[str]:
    opening = powerboost.usb_opening()
    seat = controller_tray.sensor_seat()
    size_x, size_y = constants.CONTROLLER_USB_PLUG_SHEATH_SIZE
    found = check_support.at_least(
        "margin round the sheath of the USB plug (CONTROLLER_USB_PLUG_MARGIN)", constants.CONTROLLER_USB_PLUG_MARGIN, _MIN_PLUG_MARGIN
    )
    found += check_support.at_least("sheath of the USB plug is longer than wide (CONTROLLER_USB_PLUG_SHEATH_SIZE)", size_y - size_x, 0.0)
    found += check_support.at_least(
        "USB opening inside the deck (CONTROLLER_USB_PLUG_SHEATH_SIZE)",
        min(opening.x_span.start - controller_tray.panel_x(), controller_tray.deck_top_front_x() - opening.x_span.end),
        0.0,
    )
    found += check_support.at_least(
        "distance of the USB opening from the light sensor (CONTROLLER_SENSOR_ROW_Y)",
        opening.y_span.start - seat.y_span.start - seat.radius,
        _MIN_DECK_LIGAMENT,
    )
    for boss in powerboost.bosses():
        found += check_support.at_least(
            "sheath of a USB plug to a boss of the PowerBoost (CONTROLLER_USB_PLUG_SHEATH_SIZE)",
            _sheath_to_boss(boss.block),
            _MIN_USB_PLUG_TO_BOSS,
        )
    return found


def _sheath_to_boss(boss: models.Box) -> float:
    """Distance in plan from the sheath of a mated USB plug to a boss: from the segment between the centres of its round
    ends to the boss block, less their radius."""
    low, high = powerboost.usb_plug_caps()
    gap_x = max(boss.x_span.start - low.x_span.start, low.x_span.start - boss.x_span.end, 0.0)
    gap_y = max(boss.y_span.start - high.y_span.start, low.y_span.start - boss.y_span.end, 0.0)
    return math.hypot(gap_x, gap_y) - low.radius
