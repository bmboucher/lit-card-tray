"""
Pin geometry of library symbols and its transformation onto the schematic sheet.

Library symbols are y up; sheets are y down. A symbol placed at (X, Y) with a
counter-clockwise rotation has its pin at sheet position (X + rx, Y - ry),
where (rx, ry) is the library pin position rotated counter-clockwise.
"""

from lit_card_tray import models as base_models
from lit_card_tray.pcb import sexpr
from lit_card_tray.pcb.schematic import models

_COMMON_UNIT_SUFFIXES: tuple[str, ...] = ("_0_1", "_1_1", "_0_0", "_1_0")
"""Sub-symbol suffixes (unit 0 or 1, body style 0 or 1) whose pins belong to the placed symbol."""

_ROTATION_VECTORS: dict[int, tuple[int, int]] = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}
"""cos and sin of the four allowed rotations, exact."""


def pins(symbol_text: str) -> list[models.PinGeometry]:
    """The pins of unit 1 of a library symbol."""
    tree = sexpr.parse(symbol_text)
    result: list[models.PinGeometry] = []
    for unit in sexpr.children(tree, "symbol"):
        if not sexpr.atom(unit, 1).endswith(_COMMON_UNIT_SUFFIXES):
            continue
        for pin in sexpr.children(unit, "pin"):
            result.append(_read_pin(pin))
    return result


def sheet_position(
    pin: models.PinGeometry, origin: base_models.BoardPoint, rotation: int
) -> base_models.BoardPoint:
    """Sheet position of a pin's connection point for a symbol at ``origin`` with the given rotation."""
    cosine, sine = _ROTATION_VECTORS[rotation]
    rotated_x = pin.x * cosine - pin.y * sine
    rotated_y = pin.x * sine + pin.y * cosine
    return base_models.BoardPoint(x=round(origin.x + rotated_x, 6), y=round(origin.y - rotated_y, 6))


###### PRIVATE ######


def _read_pin(pin: list[sexpr.SExpr]) -> models.PinGeometry:
    location = sexpr.child(pin, "at")
    length = sexpr.child(pin, "length")
    name = sexpr.child(pin, "name")
    number = sexpr.child(pin, "number")
    if location is None or length is None or name is None or number is None:
        raise ValueError("pin definition is incomplete")
    return models.PinGeometry(
        number=sexpr.atom(number, 1),
        name=sexpr.atom(name, 1),
        x=float(sexpr.atom(location, 1)),
        y=float(sexpr.atom(location, 2)),
        angle=float(sexpr.atom(location, 3)),
        length=float(sexpr.atom(length, 1)),
    )
