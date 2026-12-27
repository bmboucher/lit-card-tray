"""
Placement of the controller board footprints.

Board frame: as on the driver board, origin at the lower-left corner, x across the board (0 to 62.4), y up from the
bottom edge (0 to 40), viewed from the front. Rotation is counter-clockwise in degrees.

Layout of the front: the count jumpers in a row at the top; U1 in the middle with the parts of the button, the light sensor
and the charger and battery sense below it; the 5 V input, the load switch and the regulator at the left; the switched rail, the bus and the pin
header J2 at the right. The jumper row, U1 and the wire holes are centred on the board, and C1 and C9 mirror each other.

On the back: the wire holes J4 along the bottom edge, and the test points and the pogo pads J5 at the places of the
driver board's, so that the driver board's test jig fits.
"""

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.pcb.controller_board import design, testpoints
from lit_card_tray.pcb.driver_board import design as driver_design
from lit_card_tray.pcb.driver_board import models
from lit_card_tray.pcb.driver_board import parts as driver_parts
from lit_card_tray.pcb.driver_board import placement as driver_placement

MCU_CENTER: tuple[float, float] = (31.2, 21.0)
"""Centre of U1 (pin 1 at the upper left)."""

JUMPER_ROW_Y: float = 35.4
"""y of the centres of the count jumpers."""

JUMPER_PITCH: float = 3.0
JUMPER_FIRST_X: float = 41.7
"""x of JP1 (value 1), the right-hand jumper; the others follow to its left."""

_JUMPER_ROTATION: float = 90.0
"""Pad 1 (the count bit) below pad 2 (ground)."""

_PARTS: tuple[tuple[str, float, float, float], ...] = (
    # Input capacitors and load switch (left).
    ("C1", 11.8, 11.2, 180.0),
    ("C2", 17.4, 6.2, 180.0),
    ("Q1", 21.8, 7.4, 0.0),
    ("R3", 18.2, 8.6, 0.0),
    ("C10", 18.4, 10.7, 0.0),
    ("C5", 22.7, 10.3, 0.0),
    ("R4", 22.7, 12.1, 0.0),
    ("Q2", 23.3, 15.0, 270.0),
    ("R5", 22.6, 18.6, 0.0),
    # Logic supply (left, and beside the supply pins of U1).
    ("R1", 18.4, 13.4, 90.0),
    ("U2", 18.4, 17.4, 270.0),
    ("C3", 14.8, 16.4, 180.0),
    ("C4", 17.4, 21.0, 90.0),
    ("C6", 31.2, 27.8, 180.0),
    ("C7", 37.5, 19.4, 90.0),
    # Rail measurement.
    ("R11", 26.8, 13.9, 0.0),
    ("R12", 26.8, 12.1, 180.0),
    # Button, light sensor, charger sense and battery sense (below U1).
    ("C12", 29.2, 13.0, 270.0),
    ("R14", 30.8, 13.0, 90.0),
    ("R17", 32.4, 13.0, 90.0),
    ("R15", 34.0, 13.0, 90.0),
    ("R13", 35.6, 13.0, 90.0),
    ("C11", 37.2, 13.0, 270.0),
    ("R18", 38.8, 13.0, 270.0),
    ("C14", 40.4, 13.0, 270.0),
    ("R16", 42.0, 13.0, 270.0),
    ("C13", 32.2, 10.4, 180.0),
    ("R10", 35.3, 10.4, 180.0),
    # Switched rail, bus and status LED (right).
    ("C9", 50.6, 11.2, 0.0),
    ("C8", 53.0, 17.9, 270.0),
    ("R6", 49.6, 17.2, 0.0),
    ("R7", 51.3, 24.27, 0.0),
    ("R8", 51.3, 21.73, 0.0),
    ("R9", 46.0, 35.4, 0.0),
    ("D1", 49.6, 35.4, 180.0),
)


def placements() -> list[models.Placement]:
    """The placement of every footprint of the board, in reference order."""
    header_y = driver_placement.chain_pin_y(1)
    back = base_models.BoardSide.BACK
    center_x = constants.DRIVER_BOARD_WIDTH / 2
    table = [
        _place("U1", *MCU_CENTER),
        _place(design.HEADER_REFERENCE, constants.CHAIN_HEADER_ROW_X, header_y),
        _place(design.WIRE_HOLES_REFERENCE, center_x, driver_parts.link_pad_center_y(), 0.0, back),
        _place(design.POGO_REFERENCE, *driver_placement.POGO_ORIGIN, driver_placement.POGO_ROTATION, back),
    ]
    table += [_place(reference, x, y, rotation) for reference, x, y, rotation in _PARTS]
    table += [
        _place(reference, JUMPER_FIRST_X - JUMPER_PITCH * index, JUMPER_ROW_Y, _JUMPER_ROTATION)
        for index, (reference, _, _) in enumerate(design.COUNT_JUMPERS)
    ]
    table += [_place(point.reference, point.x, point.y, 0.0, back) for point in testpoints.test_points()]
    return sorted(table, key=lambda item: driver_design.reference_sort_key(item.reference))


###### PRIVATE ######


def _place(
    reference: str,
    x_position: float,
    y_position: float,
    rotation: float = 0.0,
    side: base_models.BoardSide = base_models.BoardSide.FRONT,
) -> models.Placement:
    return models.Placement(reference=reference, x=x_position, y=y_position, rotation=rotation, side=side)
