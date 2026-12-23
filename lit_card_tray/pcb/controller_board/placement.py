"""
Placement of the controller board footprints.

Board frame: as on the driver board, origin at the lower-left corner, x across the board (0 to 62.4), y up from the
bottom edge (0 to 40), viewed from the component side. Every part is on the front. Rotation is counter-clockwise in
degrees.

Layout: the header J4 to the deck wires at the left edge and the pin header J2 to the drivers at the right edge; the
count jumpers in a row at the top; the programming header J3 and the input pads J5 at the bottom, over the wire window;
the 5 V switch and the regulator at the bottom right; the parts of the buttons and the light sensor left of U1.
"""

from lit_card_tray import constants
from lit_card_tray.pcb.controller_board import design
from lit_card_tray.pcb.driver_board import design as driver_design
from lit_card_tray.pcb.driver_board import models
from lit_card_tray.pcb.driver_board import placement as driver_placement

MCU_CENTER: tuple[float, float] = (40.0, 24.0)
"""Centre of U1 (pin 1 at the upper left)."""

JUMPER_ROW_Y: float = 35.4
"""y of the centres of the count jumpers."""

JUMPER_PITCH: float = 3.0
JUMPER_FIRST_X: float = 31.0
"""x of JP1 (value 1), the right-hand jumper; the others follow to its left."""

UPDI_ORIGIN: tuple[float, float] = (25.6, 2.5)
"""Centre of pin 1 of J3; its pins point toward +y."""

INPUT_PADS_ORIGIN: tuple[float, float] = (39.6, 3.0)
"""Centre of pad 1 (+5V) of J5; pad 2 (GND) is left of it."""

_JUMPER_ROTATION: float = 90.0
"""Pad 1 (the count bit) below pad 2 (ground)."""

_TEST_POINT_POSITIONS: tuple[tuple[float, float], ...] = (
    (36.0, 36.0),
    (39.0, 36.0),
    (42.0, 36.0),
    (45.0, 36.0),
    (54.6, 36.0),
)

_PARTS: tuple[tuple[str, float, float, float], ...] = (
    # Logic supply.
    ("U2", 35.0, 9.5, 0.0),
    ("C3", 35.0, 6.2, 0.0),
    ("R1", 39.0, 6.4, 0.0),
    ("C4", 35.0, 12.6, 0.0),
    ("C6", 40.0, 30.8, 180.0),
    ("C7", 46.3, 22.4, 90.0),
    # Input capacitors, load switch and switched rail.
    ("C1", 46.8, 5.4, 0.0),
    ("C2", 39.8, 9.9, 0.0),
    ("Q1", 44.6, 11.8, 0.0),
    ("C9", 52.0, 14.0, 0.0),
    ("Q2", 39.5, 16.0, 0.0),
    ("R4", 40.4, 12.6, 0.0),
    ("R5", 36.0, 15.6, 90.0),
    ("C5", 44.2, 14.6, 0.0),
    ("C10", 44.2, 16.9, 0.0),
    ("R3", 48.8, 18.7, 0.0),
    ("C8", 52.3, 19.4, 0.0),
    ("R6", 52.4, 25.6, 0.0),
    ("R11", 50.0, 21.6, 0.0),
    ("R12", 50.0, 23.6, 0.0),
    # Bus and status LED.
    ("R7", 52.2, 30.2, 0.0),
    ("R8", 52.2, 28.0, 0.0),
    ("R9", 50.0, 33.9, 0.0),
    ("D1", 50.0, 36.0, 0.0),
    # Buttons and light sensor.
    ("R13", 27.0, 29.2, 0.0),
    ("C11", 30.8, 29.2, 0.0),
    ("R15", 27.0, 26.8, 0.0),
    ("C13", 30.8, 26.8, 0.0),
    ("R10", 27.0, 24.4, 0.0),
    ("R14", 27.0, 22.0, 0.0),
    ("C12", 30.8, 22.0, 0.0),
)


def placements() -> list[models.Placement]:
    """The placement of every footprint of the board, in reference order."""
    header_y = driver_placement.chain_pin_y(1)
    table = [
        _place("U1", *MCU_CENTER),
        _place(design.HEADER_REFERENCE, constants.CHAIN_HEADER_ROW_X, header_y),
        _place(design.DECK_HEADER_REFERENCE, constants.CHAIN_SOCKET_ROW_X, header_y),
        _place(design.UPDI_HEADER_REFERENCE, *UPDI_ORIGIN, 90.0),
        _place(design.INPUT_PADS_REFERENCE, *INPUT_PADS_ORIGIN, 180.0),
    ]
    table += [_place(reference, x, y, rotation) for reference, x, y, rotation in _PARTS]
    table += [
        _place(reference, JUMPER_FIRST_X - JUMPER_PITCH * index, JUMPER_ROW_Y, _JUMPER_ROTATION)
        for index, (reference, _, _) in enumerate(design.COUNT_JUMPERS)
    ]
    table += [
        _place(reference, *position)
        for (reference, _), position in zip(design.TEST_POINTS, _TEST_POINT_POSITIONS, strict=True)
    ]
    return sorted(table, key=lambda item: driver_design.reference_sort_key(item.reference))


###### PRIVATE ######


def _place(reference: str, x_position: float, y_position: float, rotation: float = 0.0) -> models.Placement:
    return models.Placement(reference=reference, x=x_position, y=y_position, rotation=rotation)
