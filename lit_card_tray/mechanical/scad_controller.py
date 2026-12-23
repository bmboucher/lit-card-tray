"""
The values of ``cad/dimensions.scad`` for the controller tray and its board, derived from the layout and the controller
board's placement and board files.
"""

import pathlib

from lit_card_tray import constants, models
from lit_card_tray.layout import controller_tray, floor, frames
from lit_card_tray.mechanical import models as mech_models
from lit_card_tray.mechanical import pcb_data


def derived_values(pcb_dir: pathlib.Path) -> list[mech_models.DerivedValue]:
    """Every derived list of the controller tray, in file order; the board's parts and holes are read from ``pcb_dir``."""
    return [*_structure_values(), *_cutter_values(), *_deck_model_values(), *_board_values(pcb_dir)]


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
        _derived("Controller tray: the front wall of the control chamber, before the supply window.", "CONTROLLER_CHAMBER_WALL_BOX", _box(controller_tray.chamber_wall_box())),
        _derived("Controller tray: the floor of the card bin.", "CONTROLLER_BIN_FLOOR_BOX", _box(controller_tray.bin_floor_box())),
        _derived("Controller tray: the front wall of the card bin.", "CONTROLLER_FRONT_WALL_BOX", _box(controller_tray.front_wall_box())),
        _derived("Controller tray: rails and foot blocks before the wire gap is cut.", "CONTROLLER_RAIL_SOLIDS", [_box(item) for item in controller_tray.rim_solids()]),
        _derived("Controller tray: the wire gap of the rail under the compartment wall, past the rail along X and Z.", "CONTROLLER_RAIL_GAP_CUTTER", _box(enlarged_gap)),
    ]


def _cutter_values() -> list[mech_models.DerivedValue]:
    window_x = _widened(controller_tray.chamber_wall_x_span())
    notch = controller_tray.connector_notch()
    return [
        _derived("Controller tray: Y span of its one connector notch (-Y side).", "CONTROLLER_NOTCH_Y_SPAN", _span(_widened(notch.y_span))),
        _derived("Controller tray: outline (Y, Z) of the supply window through the chamber front wall.", "CONTROLLER_WINDOW_PROFILE", [[point.row_y, point.row_z] for point in controller_tray.supply_window_profile()]),
        _derived("Controller tray: X span of the cutter of the supply window.", "CONTROLLER_WINDOW_CUTTER_X_SPAN", _span(window_x)),
        _derived(
            "Controller tray: the holes through the deck, as vertical rods: button holes, then the sensor's counterbore and lead hole.",
            "CONTROLLER_DECK_HOLES",
            [_rod(hole) for hole in (*controller_tray.button_holes(), controller_tray.sensor_seat(), controller_tray.sensor_lead_hole())],
        ),
    ]


def _deck_model_values() -> list[mech_models.DerivedValue]:
    return [
        _derived("Controller tray: each push button as [body rod, bush rod] (display models).", "CONTROLLER_BUTTONS",
                 [[_rod(body), _rod(bush)] for body, bush in zip(controller_tray.button_bodies(), controller_tray.button_bushes(), strict=True)]),
        _derived("Controller tray: the light sensor in its counterbore (display model).", "CONTROLLER_SENSOR", _rod(controller_tray.sensor_body())),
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
