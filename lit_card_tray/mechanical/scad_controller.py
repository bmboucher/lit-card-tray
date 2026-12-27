"""
The values of ``mechanical/cad/dimensions.scad`` for the controller tray and its board, derived from the layout and the
controller board's placement and board files.
"""

import pathlib

from lit_card_tray import constants, models
from lit_card_tray.layout import battery_bay, controller_tray, floor, frames, powerboost
from lit_card_tray.mechanical import models as mech_models
from lit_card_tray.mechanical import pcb_data


def derived_values(pcb_dir: pathlib.Path) -> list[mech_models.DerivedValue]:
    """Every derived list of the controller tray, in file order; the board's parts and holes are read from ``pcb_dir``."""
    return [
        *_structure_values(),
        *_cutter_values(),
        *_bay_values(),
        *_deck_model_values(),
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


#### Tray ####


def _structure_values() -> list[mech_models.DerivedValue]:
    gap = controller_tray.rail_gap()
    enlarged_gap = models.Box(x_span=_widened(gap.x_span), y_span=gap.y_span, z_span=_widened(gap.z_span))
    return [
        _derived("Controller tray: the block at the back end, before the compartment is cut.", "CONTROLLER_BACK_BLOCK_BOX", _box(controller_tray.back_block_box())),
        _derived("Controller tray: the deck over the control chamber, before its holes.", "CONTROLLER_DECK_BOX", _box(controller_tray.deck_box())),
        _derived("Controller tray: the block from the partition to the front wall of the battery bay, before its cuts.", "CONTROLLER_BAY_BLOCK_BOX", _box(controller_tray.bay_block_box())),
        _derived("Controller tray: the floor of the card bin.", "CONTROLLER_BIN_FLOOR_BOX", _box(controller_tray.bin_floor_box())),
        _derived("Controller tray: the front wall of the card bin.", "CONTROLLER_FRONT_WALL_BOX", _box(controller_tray.front_wall_box())),
        _derived("Controller tray: rails and foot blocks before the wire gap is cut.", "CONTROLLER_RAIL_SOLIDS", [_box(item) for item in controller_tray.rim_solids()]),
        _derived("Controller tray: the wire gap of the rail under the compartment wall, past the rail along X and Z.", "CONTROLLER_RAIL_GAP_CUTTER", _box(enlarged_gap)),
    ]


def _below_floor(profile: list[models.ProfilePoint]) -> list[mech_models.ScadValue]:
    """The outline (X, Z) of a cutter, with its points on the box floor moved below it."""
    return [[point.x, _cutter_z(point.z)] for point in profile]


def _cutter_z(row_z: float) -> float:
    return row_z - constants.CUTTER_EPSILON if row_z == constants.BOX_FLOOR_Z else row_z


def _cutter_values() -> list[mech_models.DerivedValue]:
    notch = controller_tray.connector_notch()
    holes = (controller_tray.button_hole(), controller_tray.sensor_seat(), controller_tray.sensor_lead_hole())
    openings = [
        models.Box(x_span=box.x_span, y_span=box.y_span, z_span=_widened(box.z_span)) for box in powerboost.deck_openings()
    ]
    return [
        _derived("Controller tray: Y span of its one connector notch (-Y side).", "CONTROLLER_NOTCH_Y_SPAN", _span(_widened(notch.y_span))),
        _derived(
            "Controller tray: the holes through the deck, as vertical rods: the button hole, then the sensor's counterbore and lead hole.",
            "CONTROLLER_DECK_HOLES",
            [_rod(hole) for hole in holes],
        ),
        _derived("Controller tray: the USB opening and the vent slots through the deck.", "CONTROLLER_DECK_OPENINGS", [_box(box) for box in openings]),
    ]


def _into_walls(x: float) -> float:
    """An X on a wall of the battery bay, moved into the wall so that what is added there joins it."""
    bay = controller_tray.bay_x_span()
    if x == bay.start:
        return x - constants.CUTTER_EPSILON
    return x + constants.CUTTER_EPSILON if x == bay.end else x


def _past_face(box: models.Box) -> models.Box:
    """A cutter that ends at the +Y face, reaching past it."""
    y_span = models.Span(start=box.y_span.start, end=box.y_span.end + constants.CUTTER_EPSILON)
    return models.Box(x_span=box.x_span, y_span=y_span, z_span=box.z_span)


def _cross_prism(prism: models.CrossPrism, face_eps: float) -> list[mech_models.ScadValue]:
    """[outline (Y, Z), X span] of a prism; points on the +Y face are moved ``face_eps`` past it."""
    half = floor.half_width()
    outline = [[point.row_y + face_eps if point.row_y == half else point.row_y, point.row_z] for point in prism.profile]
    return [outline, _span(prism.x_span)]


def _bay_values() -> list[mech_models.DerivedValue]:
    half = floor.half_width()
    across = _widened(models.Span(start=-half, end=half))
    ledges = [
        [[[_into_walls(point.x), point.z] for point in ledge.profile], _span(ledge.y_span)] for ledge in battery_bay.ledges()
    ]
    scoop = battery_bay.finger_scoop()
    scoop_cutter = _past_face(models.Box(x_span=scoop.x_span, y_span=scoop.y_span, z_span=_widened(scoop.z_span)))
    pack = battery_bay.battery_box()
    cells = [
        [[center.x, pack.y_span.start, center.z], constants.CONTROLLER_BATTERY_THICKNESS, pack.y_span.length]
        for center in battery_bay.cell_centers()
    ]
    return [
        _derived("Controller tray: outline (X, Z) of the battery bay, cut over the whole width.", "CONTROLLER_BAY_PROFILE", _below_floor(battery_bay.bay_profile())),
        _derived("Controller tray: Y span of the cutter of the battery bay.", "CONTROLLER_BAY_Y_SPAN", _span(across)),
        _derived("Controller tray: the two ledges of the battery, each [outline (X, Z), Y span].", "CONTROLLER_LEDGES", ledges),
        _derived("Controller tray: the room cut from the ledges for a finger nail.", "CONTROLLER_SCOOP_CUTTER", _box(scoop_cutter)),
        _derived("Controller tray: the retaining tongue and the block at its root.", "CONTROLLER_TONGUE_BOXES", [_box(battery_bay.tongue_box()), _box(battery_bay.tongue_root_box())]),
        _derived("Controller tray: the lip of the tongue, [outline (Y, Z), X span].", "CONTROLLER_TONGUE_LIP", _cross_prism(battery_bay.tongue_lip(), 0.0)),
        _derived("Controller tray: the window of the battery plug through the +Y side wall.", "CONTROLLER_PLUG_WINDOW", _box(_past_face(battery_bay.plug_window()))),
        _derived("Controller tray: the way of the lead from the bay to the window, [outline (Y, Z), X span].", "CONTROLLER_LEAD_WAY", _cross_prism(battery_bay.lead_way(), constants.CUTTER_EPSILON)),
        _derived("Controller tray: the two cells of the battery, each [start of its axis, diameter, length along Y] (display model).", "CONTROLLER_BATTERY_CELLS", cells),
        _derived("Controller tray: the web of the battery and its lead (display model).", "CONTROLLER_BATTERY_BOXES", [_box(battery_bay.web_box()), _box(battery_bay.lead_box())]),
        _derived("Controller tray: the plug of the battery lead in the PowerBoost's socket (display model).", "CONTROLLER_PLUG_BOX", _box(battery_bay.plug_box())),
    ]


def _deck_model_values() -> list[mech_models.DerivedValue]:
    return [
        _derived("Controller tray: the push button as [body rod, bush rod] (display model).", "CONTROLLER_BUTTON",
                 [_rod(controller_tray.button_body()), _rod(controller_tray.button_bush())]),
        _derived("Controller tray: the light sensor in its counterbore (display model).", "CONTROLLER_SENSOR", _rod(controller_tray.sensor_body())),
    ]


#### PowerBoost ####


def _powerboost_values() -> list[mech_models.DerivedValue]:
    bosses = [
        [_box(boss.block), [[point.x, point.z] for point in boss.gusset], _span(boss.block.y_span)]
        for boss in powerboost.bosses()
    ]
    screws = [_rod(item) for item in (*powerboost.screw_shafts(), *powerboost.screw_heads())]
    return [
        _derived("Controller tray: the bosses of the PowerBoost, each [box, gusset outline (X, Z), Y span].", "CONTROLLER_BOSSES", bosses),
        _derived("Controller tray: the pilot holes through the bosses, as rods along X.", "CONTROLLER_BOSS_HOLES", [_rod(hole) for hole in powerboost.pilot_holes()]),
        _derived("Controller tray: the screwdriver holes, as rods along X.", "CONTROLLER_ACCESS_HOLES", [_rod(hole) for hole in powerboost.access_holes()]),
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
