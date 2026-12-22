"""
Placement of the test jig footprints.

Board frame: origin at the lower-left corner, x across the board (0 to 100), y up (0 to 100), viewed from the component
side. Every part is on the front; the pogo pins and mounting holes are at the positions of the spacer geometry.
Rotation is counter-clockwise in degrees.

Layout: the Pico along the top edge (USB end to the left, antenna end at the right edge). Left of it, the power block:
D1 along the top edge, C1 below it, and R20 vertical to the right of R16 to R19, in the free area under the USB plug path
(it is low enough to pass under the plug). Below, a band of parts in two columns of horizontal resistors, mux A and its parts at the right, mux B with its sixteen
vertical divider resistors at the left. The output line monitor and its bias resistors lie in the right band under the
mux A zone. Nothing but the pogo pins lies in the spacer area at the bottom left.
"""

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.pcb import transforms
from lit_card_tray.pcb.driver_board import models
from lit_card_tray.pcb.test_jig import design

PICO_ORIGIN: tuple[float, float] = (constants.TEST_JIG_PICO_PIN_ONE_X, constants.TEST_JIG_PICO_LOWER_ROW_Y)
"""Centre of pin 1 of the Pico."""

ROW_PITCH: float = 3.3
"""Distance between horizontal resistor rows (their courtyards are 3.04 mm high)."""

COLUMN_PITCH: float = 3.6
"""Distance between vertical resistor columns."""

_QUARTER: float = 90.0
_HALF: float = 180.0
_C1_POSITION: tuple[float, float] = (21.0, 89.6)
"""C1 (12.7 mm tall) stands left of the USB plug zone of the Pico, outside it, under the body of D1 and midway between
D1 and the tops of R16 to R19, so a soldering iron reaches every pad around it."""
_D1_POSITION: tuple[float, float] = (27.46, 97.0)
"""Cathode of D1, which lies along the top edge with its anode in line with R16, to the right of the J1 labels."""
_R20_POSITION: tuple[float, float] = (33.3, 76.5)
"""Pad 1 (V_SW) of R20, which is vertical, about 2 mm to the right of R16 to R19; its upper pad stays clear of the disc
of foot 3 on the back."""
_RELAY_FIRST_X: float = 17.3
"""x of R16, the first of the four vertical resistors R16 to R19."""
_RELAY_ROW_Y: float = 72.6
"""y of the lower pads of R16 to R19 (the dividers of the power switch)."""
_BAND_FIRST_ROW_Y: float = 46.1
_BAND_ROWS: int = 9
_BAND_LEFT_X: float = 47.5
_BAND_MIDDLE_X: float = 60.0
_RESISTOR_LENGTH: float = 10.16
_DIVIDER_BOTTOM_Y: float = 47.5
_DIVIDER_NODE_GAP: float = 2.54
_MUX_B_COLUMNS: tuple[float, ...] = (3.0, 6.6, 10.2, 13.8, 30.6, 34.2, 37.8, 41.4)
_MUX_A_ROW_ORDER: tuple[str, ...] = ("R30", "R32", "R27", "R28", "R25", "R26", "R33", "R31", "R29")
_BAND_LEFT_ROW_ORDER: tuple[str, ...] = ("R21", "R22", "R23", "R6", "R5", "R4", "R3", "R2", "R1")
_FLIPPED_BAND_RESISTORS: tuple[str, ...] = ("R26", "R28")
"""Divider bottoms of mux A: their pad 1 is the node, so they are turned to put it toward the mux."""


def placements() -> list[models.Placement]:
    """The placement of every footprint of the board, in reference order."""
    table: list[models.Placement] = [
        _place("U1", *PICO_ORIGIN, constants.TEST_JIG_PICO_ROTATION),
        _place("U2", 97.6, 52.0, _HALF),
        _place("U3", 26.0, 52.0, _HALF),
        _place("U4", 77.0, 41.0),
        *_power_block(),
        *_mux_a_block(),
        *_mux_b_block(),
        *_monitor_bias(),
        *_pogo_pins(),
    ]
    return sorted(table, key=lambda item: design.reference_sort_key(item.reference))


###### PRIVATE ######


def _place(
    reference: str, x: float, y: float, rotation: float = 0.0, side: base_models.BoardSide = base_models.BoardSide.FRONT
) -> models.Placement:
    return models.Placement(
        reference=reference, x=transforms.round_coordinate(x), y=transforms.round_coordinate(y), rotation=rotation, side=side
    )


def _power_block() -> list[models.Placement]:
    items = [
        _place("J1", 6.0, 95.6, 270.0),
        _place("R20", *_R20_POSITION, _QUARTER),
        _place("D1", *_D1_POSITION, _HALF),
        _place("C1", *_C1_POSITION),
        _place("Q1", 3.5, 80.0),
        _place("Q2", 9.2, 80.0),
    ]
    items += [_place(f"R{number}", _RELAY_FIRST_X + ROW_PITCH * index, _RELAY_ROW_Y, _QUARTER) for index, number in enumerate((16, 17, 18, 19))]
    return items


def _mux_a_block() -> list[models.Placement]:
    items = [
        _place("C2", 89.0, 47.4),
        _place("C5", 94.3, 47.4),
        _place("R7", 97.2, 73.2, _HALF),
        _place("SW1", 73.5, 72.0),
        _place("D2", 73.5, 61.0),
        _place("D3", 81.5, 61.0),
        _place("R50", 73.0, 55.5),
        _place("R51", 73.0, 52.2),
        _place("R24", 73.0, 48.9),
        _place("C7", 84.5, 68.0),
    ]
    for row, reference in enumerate(_MUX_A_ROW_ORDER):
        y_position = _BAND_FIRST_ROW_Y + ROW_PITCH * row
        if reference in _FLIPPED_BAND_RESISTORS:
            items.append(_place(reference, _BAND_MIDDLE_X + _RESISTOR_LENGTH, y_position, _HALF))
        else:
            items.append(_place(reference, _BAND_MIDDLE_X, y_position))
    for row, reference in enumerate(_BAND_LEFT_ROW_ORDER):
        items.append(_place(reference, _BAND_LEFT_X, _BAND_FIRST_ROW_Y + ROW_PITCH * row))
    return items


def _mux_b_block() -> list[models.Placement]:
    items = [_place("C3", 19.0, 48.2), _place("C6", 24.3, 47.4)]
    for index, x_position in enumerate(_MUX_B_COLUMNS):
        top, bottom = f"R{34 + index}", f"R{42 + index}"
        items.append(_place(top, x_position, _DIVIDER_BOTTOM_Y, _QUARTER))
        node_y = _DIVIDER_BOTTOM_Y + _RESISTOR_LENGTH + _DIVIDER_NODE_GAP
        items.append(_place(bottom, x_position, node_y, _QUARTER))
    return items


def _monitor_bias() -> list[models.Placement]:
    items = [_place("C4", 85.0, 45.0, _HALF)]
    for index in range(8):
        items.append(_place(f"R{8 + index}", 88.0, 37.5 - ROW_PITCH * index))
    return items


def _pogo_pins() -> list[models.Placement]:
    return [_place(contact.reference, contact.x, contact.y) for contact in design.pogo_contacts()]
