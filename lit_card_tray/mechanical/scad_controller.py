"""
The values of ``mechanical/cad/dimensions.scad`` for the controller tray and its board, derived from the layout and the
controller board's placement and board files.
"""

import math
import pathlib

from lit_card_tray import constants, models
from lit_card_tray.layout import battery_bay, controller_joint, controller_tray, floor, frames, grille, powerboost
from lit_card_tray.mechanical import models as mech_models
from lit_card_tray.mechanical import pcb_data


def derived_values(pcb_dir: pathlib.Path) -> list[mech_models.DerivedValue]:
    """Every derived list of the controller tray, in file order; the board's parts and holes are read from ``pcb_dir``."""
    return [
        *_back_values(),
        *_card_part_values(),
        *_deck_model_values(),
        *_battery_values(),
        *_powerboost_values(),
        *_board_values(pcb_dir),
    ]


###### PRIVATE ######


def _derived(comment: str, name: str, value: mech_models.ScadValue) -> mech_models.DerivedValue:
    return mech_models.DerivedValue(comment=comment, name=name, value=value)


def _span(span: models.Span) -> list[float]:
    return [span.start, span.end]


def _box(box: models.Box) -> list[list[float]]:
    return [_span(box.x_span), _span(box.y_span), _span(box.z_span)]


def _rod(cylinder: models.Cylinder) -> list[mech_models.ScadValue]:
    start = [cylinder.x_span.start, cylinder.y_span.start, cylinder.z_span.start]
    end = [cylinder.x_span.end, cylinder.y_span.end, cylinder.z_span.end]
    return [start, end, cylinder.diameter]


def _widened(span: models.Span) -> models.Span:
    return models.Span(start=span.start - constants.CUTTER_EPSILON, end=span.end + constants.CUTTER_EPSILON)


#### Back piece ####


def _above(span: models.Span) -> models.Span:
    """A cutter that ends on a face at its start and reaches past the other end."""
    return models.Span(start=span.start, end=span.end + constants.CUTTER_EPSILON)


def _outline(profile: list[models.ProfilePoint]) -> list[mech_models.ScadValue]:
    return [[point.x, point.z] for point in profile]


def _prism(prism: models.Prism) -> list[mech_models.ScadValue]:
    """[outline (X, Z), Y span] of a prism."""
    return [_outline(prism.profile), _span(prism.y_span)]


def _cutter_prism(prism: models.Prism) -> list[mech_models.ScadValue]:
    """[outline (X, Z), Y span] of a cutter through a side wall, reaching past both of its faces."""
    return [_outline(prism.profile), _span(_widened(prism.y_span))]


def _back_values() -> list[mech_models.DerivedValue]:
    gap = controller_tray.rail_gap()
    enlarged_gap = models.Box(x_span=_widened(gap.x_span), y_span=gap.y_span, z_span=_widened(gap.z_span))
    notch = controller_tray.connector_notch()
    holes = (controller_tray.button_hole(), controller_tray.sensor_seat(), controller_tray.sensor_lead_hole())
    openings = [
        models.Box(x_span=box.x_span, y_span=box.y_span, z_span=_above(box.z_span)) for box in powerboost.deck_openings()
    ]
    tenons = [
        [_box(tenon.block), _outline(tenon.gusset), _span(tenon.block.y_span)] for tenon in controller_tray.tenons()
    ]
    return [
        _derived("Controller tray: the block at the back end, before the compartment is cut.", "CONTROLLER_BACK_BLOCK_BOX", _box(controller_tray.back_block_box())),
        _derived("Controller tray: what the back end is clipped to for the back piece.", "CONTROLLER_BACK_CLIP_BOX", _box(controller_tray.back_clip_box())),
        _derived("Controller tray: rails and foot blocks before the wire gap is cut.", "CONTROLLER_RAIL_SOLIDS", [_box(item) for item in controller_tray.rim_solids()]),
        _derived("Controller tray: the wire gap of the rail under the compartment wall, past the rail along X and Z.", "CONTROLLER_RAIL_GAP_CUTTER", _box(enlarged_gap)),
        _derived("Controller tray: Y span of its one connector notch (-Y side).", "CONTROLLER_NOTCH_Y_SPAN", _span(_widened(notch.y_span))),
        _derived("Controller tray: outline (X, Z) of the deck of the back piece, before its holes.", "CONTROLLER_DECK_PROFILE", _outline(controller_tray.deck_profile())),
        _derived("Controller tray: Y span of the deck.", "CONTROLLER_DECK_Y_SPAN", _span(controller_tray.deck_y_span())),
        _derived(
            "Controller tray: the holes through the deck, as vertical rods: the button hole, then the sensor's counterbore and lead hole.",
            "CONTROLLER_DECK_HOLES",
            [_rod(hole) for hole in holes],
        ),
        _derived("Controller tray: the USB opening, cut from the deck top down to the mouth of the connector.", "CONTROLLER_DECK_OPENINGS", [_box(box) for box in openings]),
        _derived("Controller tray: the slits of the grille, each [outline (X, Z), Y span], past both faces of the deck.", "CONTROLLER_GRILLE_SLITS", _slit_cutters()),
        _derived("Controller tray: the two locating tenons, each [box, gusset outline (X, Z), Y span].", "CONTROLLER_TENONS", tenons),
        _derived("Controller tray: the bores for the joint screws, as rods along X from the back end.", "CONTROLLER_JOINT_BORES", [_rod(rod) for rod in controller_joint.counterbores()]),
        _derived("Controller tray: the holes through the panel for the joint screws.", "CONTROLLER_JOINT_HOLES", [_rod(rod) for rod in controller_joint.clearance_holes()]),
        *_program_header_values(),
    ]


def _program_header_values() -> list[mech_models.DerivedValue]:
    opening = controller_tray.program_opening_box()
    relief = controller_tray.program_header_relief()
    socket = controller_tray.program_socket_box()
    cut_opening = models.Box(x_span=opening.x_span, y_span=opening.y_span, z_span=_widened(opening.z_span))
    cut_relief = models.Box(
        x_span=models.Span(start=relief.x_span.start - constants.CUTTER_EPSILON, end=relief.x_span.end),
        y_span=relief.y_span,
        z_span=relief.z_span,
    )
    header = [controller_tray.program_header_body(), *controller_tray.program_header_pins()]
    bores = [_box(_open_below(pin)) for pin in controller_tray.program_header_pins()]
    return [
        _derived("Controller tray: the opening above the programming header, from the compartment ceiling through the top.", "CONTROLLER_PROGRAM_OPENING_CUTTER", _box(cut_opening)),
        _derived("Controller tray: the blind pocket in the panel behind the solder joints of the programming header.", "CONTROLLER_PROGRAM_RELIEF_CUTTER", _box(cut_relief)),
        _derived("Controller board: the body and the pins of the programming header J3.", "CONTROLLER_PROGRAM_HEADER_BOXES", [_box(box) for box in header]),
        _derived("The programming connector plugged onto J3, as [housing, bores for the pins] (display model).", "CONTROLLER_PROGRAM_SOCKET", [_box(socket), bores]),
    ]


def _slit_cutters() -> list[mech_models.ScadValue]:
    """Each slit extended along its own slope by CUTTER_EPSILON past the top and the underside of the deck."""
    slope = constants.CONTROLLER_GRILLE_SHIFT / constants.CONTROLLER_DECK_THICKNESS
    top = controller_tray.deck_z_span().end
    result: list[mech_models.ScadValue] = []
    for slit in grille.slits():
        outline: list[mech_models.ScadValue] = []
        for point in slit.profile:
            reach = constants.CUTTER_EPSILON if point.z == top else -constants.CUTTER_EPSILON
            outline.append([point.x - slope * reach, point.z + reach])
        result.append([outline, _span(slit.y_span)])
    return result


#### Middle and front piece ####


def _card_part_values() -> list[mech_models.DerivedValue]:
    half = floor.half_width()
    across = _widened(models.Span(start=-half, end=half))
    cradle_across = _widened(floor.symmetric_span(floor.inner_half_width()))
    bosses = [_joint_boss(boss) for boss in controller_joint.bosses()]
    bay = battery_bay.bay_y_span()
    bay_cut = models.Span(start=bay.start, end=bay.end + constants.CUTTER_EPSILON)
    return [
        _derived("Controller tray: what the side walls and rails are clipped to for the middle and front piece.", "CONTROLLER_CARD_PART_CLIP_BOX", _box(controller_tray.card_part_clip_box())),
        _derived("Controller tray: outline (X, Z) of the slanted wall with its head, over the full width.", "CONTROLLER_WALL_PROFILE", _outline(controller_tray.wall_profile())),
        _derived("Controller tray: Y span of the slanted wall.", "CONTROLLER_WALL_Y_SPAN", _span(controller_tray.wall_prism().y_span)),
        _derived("Controller tray: outline (X, Z) of the seat of the deck, cut over the whole width.", "CONTROLLER_DECK_SEAT_PROFILE", _deck_seat_cutter()),
        _derived("Controller tray: Y span of the cutter of the deck seat.", "CONTROLLER_DECK_SEAT_Y_SPAN", _span(across)),
        _derived("Controller tray: the floor of the middle piece and the card bin.", "CONTROLLER_BIN_FLOOR_BOX", _box(controller_tray.bin_floor_box())),
        _derived("Controller tray: the front wall of the card bin.", "CONTROLLER_FRONT_WALL_BOX", _box(controller_tray.front_wall_box())),
        _derived("Controller tray: outline (X, Z) of the battery bay.", "CONTROLLER_BAY_PROFILE", _outline(battery_bay.bay_profile())),
        _derived("Controller tray: Y span of the cutter of the battery bay, from the skin past the +Y face.", "CONTROLLER_BAY_Y_SPAN", _span(bay_cut)),
        _derived("Controller tray: outline (X, Z) of the cradle of the pack.", "CONTROLLER_CRADLE_PROFILE", _outline(battery_bay.cradle_profile())),
        _derived("Controller tray: Y span of the cradle, into both side walls.", "CONTROLLER_CRADLE_Y_SPAN", _span(cradle_across)),
        _derived("Controller tray: the channel of the retaining tongue.", "CONTROLLER_TONGUE_CHANNEL", _box(_open_below(_past_face(battery_bay.channel_box())))),
        _derived("Controller tray: the room for a finger nail beside the tip of the tongue.", "CONTROLLER_SCOOP_CUTTER", _box(_open_below(_past_face(battery_bay.finger_scoop())))),
        _derived("Controller tray: the retaining tongue, its root reaching into the floor.", "CONTROLLER_TONGUE_BOXES", [_box(_rooted(battery_bay.tongue_box()))]),
        _derived("Controller tray: the lip of the tongue, [outline (Y, Z), X span].", "CONTROLLER_TONGUE_LIP", _cross_prism(battery_bay.tongue_lip())),
        _derived("Controller tray: the lead notch through the +Y side wall, [outline (X, Z), Y span].", "CONTROLLER_LEAD_NOTCH", _cutter_prism(_into_bay(battery_bay.lead_notch()))),
        _derived("Controller tray: the air inlet slots through the +Y side wall, each [outline (X, Z), Y span].", "CONTROLLER_INLET_SLOTS", [_cutter_prism(slot) for slot in controller_tray.inlet_slots()]),
        _derived("Controller tray: the insert bosses of the joint, each [outline (Y, Z), X span].", "CONTROLLER_JOINT_BOSSES", bosses),
        _derived("Controller tray: the insert holes of the joint, as rods along X from the back faces of the bosses.", "CONTROLLER_JOINT_INSERT_HOLES", [_rod(rod) for rod in controller_joint.insert_holes()]),
    ]


def _deck_seat_cutter() -> list[mech_models.ScadValue]:
    """The seat of the deck with its top edge raised by CUTTER_EPSILON along the 45 degree face of the lip."""
    top = constants.WALL_TOP_Z
    bevel_top = controller_tray.deck_top_front_x() + constants.CONTROLLER_LAP_GAP
    reach = constants.CUTTER_EPSILON
    outline: list[mech_models.ScadValue] = []
    for point in controller_tray.deck_seat_profile():
        if point.z == top:
            shift = reach if point.x == bevel_top else 0.0
            outline.append([point.x - shift, point.z + reach])
        else:
            outline.append([point.x, point.z])
    return outline


def _past_face(box: models.Box) -> models.Box:
    """A cutter that ends at the +Y face, reaching past it."""
    y_span = models.Span(start=box.y_span.start, end=box.y_span.end + constants.CUTTER_EPSILON)
    return models.Box(x_span=box.x_span, y_span=y_span, z_span=box.z_span)


def _open_below(box: models.Box) -> models.Box:
    """A cutter that opens the box floor, reaching below it."""
    z_span = models.Span(start=box.z_span.start - constants.CUTTER_EPSILON, end=box.z_span.end)
    return models.Box(x_span=box.x_span, y_span=box.y_span, z_span=z_span)


def _rooted(box: models.Box) -> models.Box:
    """The tongue with its root moved into the floor, so that the two join."""
    y_span = models.Span(start=box.y_span.start - constants.CUTTER_EPSILON, end=box.y_span.end)
    return models.Box(x_span=box.x_span, y_span=y_span, z_span=box.z_span)


def _into_bay(notch: models.Prism) -> models.Prism:
    """The lead notch with its inner edge moved into the bay, so that the two cuts overlap."""
    out_x, out_z = controller_tray.back_unit()
    reach = constants.CUTTER_EPSILON
    profile = [
        models.ProfilePoint(x=point.x - reach * out_x, z=point.z - reach * out_z) if index in (0, 3) else point
        for index, point in enumerate(notch.profile)
    ]
    return models.Prism(profile=profile, y_span=notch.y_span)


def _cross_prism(prism: models.CrossPrism) -> list[mech_models.ScadValue]:
    """[outline (Y, Z), X span] of a prism."""
    return [[[point.row_y, point.row_z] for point in prism.profile], _span(prism.x_span)]


def _joint_boss(boss: models.CrossPrism) -> list[mech_models.ScadValue]:
    """[outline (Y, Z), X span] of a joint boss, its face on the side wall moved into the wall so that the two join."""
    wall = floor.inner_half_width()
    outline = [
        [
            point.row_y + math.copysign(constants.CUTTER_EPSILON, point.row_y) if abs(point.row_y) == wall else point.row_y,
            point.row_z,
        ]
        for point in boss.profile
    ]
    return [outline, _span(boss.x_span)]


#### Deck fittings and display models ####


def _deck_model_values() -> list[mech_models.DerivedValue]:
    return [
        _derived("Controller tray: the push button as [body rod, bush rod] (display model).", "CONTROLLER_BUTTON",
                 [_rod(controller_tray.button_body()), _rod(controller_tray.button_bush())]),
        _derived("Controller tray: the light sensor in its counterbore (display model).", "CONTROLLER_SENSOR", _rod(controller_tray.sensor_body())),
    ]


def _battery_values() -> list[mech_models.DerivedValue]:
    path = [list(point) for point in battery_bay.lead_path()]
    return [
        _derived("Controller tray: outline (X, Z) of the battery pack (display model).", "CONTROLLER_BATTERY_SECTION", _outline(battery_bay.battery_section())),
        _derived("Controller tray: Y span of the battery pack (display model).", "CONTROLLER_BATTERY_Y_SPAN", _span(battery_bay.battery_y_span())),
        _derived("Controller tray: outline (X, Z) of an insulating insert in an end of the pack (display model).", "CONTROLLER_BATTERY_INSERT_SECTION", _outline(battery_bay.insert_section())),
        _derived("Controller tray: Y spans of the hollows in the two ends of the pack (display model).", "CONTROLLER_BATTERY_RECESS_SPANS", [_span(span) for span in battery_bay.insert_recess_spans()]),
        _derived("Controller tray: the runs of the lead on the pack, each [outline (X, Z), Y span] (display model).", "CONTROLLER_BATTERY_LEAD_BOXES", [_prism(run) for run in battery_bay.lead_boxes()]),
        _derived("Controller tray: points (X, Y, Z) of the free run of the lead (display model).", "CONTROLLER_BATTERY_LEAD_PATH", path),
        _derived("Controller tray: size of the blocks of the free run of the lead (display model).", "CONTROLLER_BATTERY_LEAD_NODE", list(battery_bay.lead_node_size())),
        _derived("Controller tray: the plug of the battery lead in the PowerBoost's socket (display model).", "CONTROLLER_PLUG_BOX", _box(battery_bay.plug_box())),
    ]


#### PowerBoost and fasteners ####


def _powerboost_values() -> list[mech_models.DerivedValue]:
    bosses = [
        [_box(boss.block), _outline(boss.gusset), _span(boss.block.y_span)]
        for boss in powerboost.bosses()
    ]
    screws = [_rod(item) for item in (*powerboost.screw_shafts(), *powerboost.screw_heads())]
    joint_screws = [_rod(item) for item in (*controller_joint.screw_shafts(), *controller_joint.screw_heads())]
    return [
        _derived("Controller tray: the bosses of the PowerBoost, each [box, gusset outline (X, Z), Y span].", "CONTROLLER_BOSSES", bosses),
        _derived("Controller tray: the insert holes in the bosses, as rods along X.", "CONTROLLER_BOSS_INSERT_HOLES", [_rod(hole) for hole in powerboost.insert_holes()]),
        _derived("PowerBoost: the inserts in its bosses, as rods along X (display model).", "CONTROLLER_BOSS_INSERTS", [_rod(item) for item in powerboost.inserts()]),
        _derived("Controller tray: the inserts of the joint, as rods along X (display model).", "CONTROLLER_JOINT_INSERTS", [_rod(item) for item in controller_joint.inserts()]),
        _derived("Controller tray: the shafts and heads of the two joint screws, as rods along X.", "CONTROLLER_JOINT_SCREWS", joint_screws),
        _derived("PowerBoost: its board (display model).", "POWERBOOST_PLATE_BOX", _box(powerboost.plate_box())),
        _derived("PowerBoost: the holes of its board, as rods along X.", "POWERBOOST_PLATE_HOLES", [_rod(hole) for hole in powerboost.plate_holes()]),
        _derived("PowerBoost: its parts (display model).", "POWERBOOST_COMPONENT_BOXES", [_box(box) for box in powerboost.component_boxes()]),
        _derived("PowerBoost: the shafts and heads of its two screws, as rods along X.", "POWERBOOST_SCREW_RODS", screws),
    ]


#### Controller board ####


def _board_values(pcb_dir: pathlib.Path) -> list[mech_models.DerivedValue]:
    return [
        _derived(
            "Controller board parts from pcb/controller_board/placement.json: [reference, centre x, centre y, size x, size y, height] (driver board frame).",
            "CONTROLLER_BOARD_COMPONENTS",
            [[part.name, part.center_x, part.center_y, part.size_x, part.size_y, part.height] for part in pcb_data.controller_components(pcb_dir)],
        ),
        _derived(
            "Room for the solder joint of every plated hole of the controller board behind it, as rods along X.",
            "CONTROLLER_JOINT_RODS",
            [_rod(rod) for rod in controller_joints(pcb_dir)],
        ),
    ]


def controller_joints(pcb_dir: pathlib.Path) -> list[models.Cylinder]:
    """The room for the solder joints behind the controller board: one rod along X for each plated hole of its board file."""
    back_x = frames.driver_face_x(models.BoardSide.BACK)
    x_span = models.Span(start=back_x, end=back_x + constants.CHAIN_JOINT_LENGTH)
    positions = [
        frames.driver_board_to_row(models.BoardPoint(x=pad.center_x, y=pad.center_y))
        for pad in pcb_data.read_plated_holes(pcb_data.CONTROLLER_BOARD, pcb_dir)
    ]
    return [
        floor.row_cylinder(2 * constants.CHAIN_JOINT_RADIUS, x_span, position.row_y, position.row_z)
        for position in sorted(positions, key=lambda item: (item.row_y, item.row_z))
    ]
