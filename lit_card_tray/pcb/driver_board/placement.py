"""
Placement of the driver board footprints.

Board frame: origin at the lower-left corner, x across the board (0 to 62.4),
y up from the bottom edge (0 to 40), viewed from the component side. Positions
of back-side parts are given as seen from the front. Rotation is
counter-clockwise in degrees.
"""

from lit_card_tray import models as base_models
from lit_card_tray import constants
from lit_card_tray.pcb import transforms
from lit_card_tray.pcb.driver_board import design, models, parts, testpoints

MCU_CENTER: tuple[float, float] = (31.2, 25.5)
"""Centre of U1 (pin 1 at the upper left)."""

POGO_ORIGIN: tuple[float, float] = (47.2, 37.2)
"""Centre of pad 1 (UPDI) of J5, the pogo-pin programming pads on the back: a row of three at increasing x as seen from the
front (the order of J3), at the top edge between U1's side and the right-hand mounting hole."""

POGO_ROTATION: float = 0.0
"""Rotation of J5 on the back (KiCad flips the footprint first, as for J4): pad 2 and pad 3 lie to the right of pad 1 as
seen from the front."""

DRIVER_ROW_Y: float = 10.5
"""y of the centres of the four drivers."""

_DRIVER_ROTATION: float = 90.0
_CAPACITOR_ROW_Y: float = 17.0
_CAPACITOR_X_OFFSETS: tuple[float, float, float] = (0.0, -2.1, 2.1)
"""Offsets from the driver centre of the VM bypass, VINT and charge pump capacitors."""

_CAPACITOR_ROTATIONS: tuple[float, float, float] = (90.0, 90.0, 270.0)
"""Rotations that put the pin on the driver's net at the bottom, toward the driver."""


def chain_pin_y(number: int) -> float:
    """Board y of pin ``number`` (1 is the top pin) of J1 and J2."""
    top = constants.CHAIN_CENTER_Y + (constants.CHAIN_PIN_COUNT - 1) / 2 * constants.CHAIN_PIN_PITCH
    return transforms.round_coordinate(top - (number - 1) * constants.CHAIN_PIN_PITCH)


def placements() -> list[models.Placement]:
    """The placement of every footprint of the board, in reference order."""
    center_x = constants.DRIVER_BOARD_WIDTH / 2
    table: list[models.Placement] = [
        _place("U1", *MCU_CENTER),
        _place("U6", 21.5, 36.0),
        _place("J1", constants.CHAIN_SOCKET_ROW_X, chain_pin_y(1)),
        _place("J2", constants.CHAIN_HEADER_ROW_X, chain_pin_y(1)),
        _place(design.UPDI_HEADER_REFERENCE, *constants.UPDI_HEADER_PIN_1, 90.0),
        _place(design.LINK_REFERENCE, center_x, parts.link_pad_center_y(), 0.0, base_models.BoardSide.BACK),
        _place(design.POGO_REFERENCE, *POGO_ORIGIN, POGO_ROTATION, base_models.BoardSide.BACK),
        _place("D1", 31.6, 38.4, 180.0),
        _place("D2", 39.4, 38.6, 180.0),
        _place("C1", 27.5, 38.4),
        _place("C2", 31.2, 17.0, 90.0),
        _place("C3", 45.4, 17.0, 90.0),
        _place("C4", 25.0, 36.0),
        _place("C5", 18.0, 34.2, 180.0),
        _place("C6", 31.2, 32.3, 180.0),
        # Right beside U1 pins 18 (AVDD) and 19 (its ground), so that its loop is short (rev B; rev A had it at 50.5, 27.0).
        _place("C7", 37.5, 23.9, 90.0),
        _place("R1", 36.2, 38.6),
        _place("R2", 43.0, 38.6),
        _place("R3", 45.4, 35.6),
        _place("R4", 45.4, 33.9),
        _place("SJ1", 45.0, 22.0, 0.0, base_models.BoardSide.BACK),
        _place("SJ2", 45.0, 25.0, 0.0, base_models.BoardSide.BACK),
        _place("SJ3", 45.0, 28.0, 0.0, base_models.BoardSide.BACK),
        _place("SJ4", 31.6, 35.2, 0.0, base_models.BoardSide.BACK),
    ]
    table += [_place(point.reference, point.x, point.y, 0.0, base_models.BoardSide.BACK) for point in testpoints.test_points()]
    for driver, x_position in zip(constants.DRIVER_BOARD_DRIVER_REFERENCES, constants.DRIVER_BOARD_DRIVER_X, strict=True):
        table.append(_place(driver, x_position, DRIVER_ROW_Y, _DRIVER_ROTATION))
        for capacitor, offset, rotation in zip(
            design.DECOUPLING[driver], _CAPACITOR_X_OFFSETS, _CAPACITOR_ROTATIONS, strict=True
        ):
            table.append(_place(capacitor, x_position + offset, _CAPACITOR_ROW_Y, rotation))
    return sorted(table, key=lambda item: design.reference_sort_key(item.reference))


###### PRIVATE ######


def _place(
    reference: str, x_position: float, y_position: float, rotation: float = 0.0, side: base_models.BoardSide = base_models.BoardSide.FRONT
) -> models.Placement:
    return models.Placement(reference=reference, x=x_position, y=y_position, rotation=rotation, side=side)
