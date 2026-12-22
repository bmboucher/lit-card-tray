"""Conversion of footprint-local geometry to board frame positions (y up, counter-clockwise rotation)."""

import math

from lit_card_tray import models as base_models
from lit_card_tray.pcb import models

_COORDINATE_DECIMALS: int = 6
"""KiCad stores coordinates in nanometres; a footprint coordinate with more decimals is truncated and lands one
nanometre off."""


def round_coordinate(value: float) -> float:
    """A computed footprint coordinate rounded to the nanometre, so that the footprint file, the catalog and the layout
    agree (-3.8099999999999987 would be written as -3.809999)."""
    return round(value, _COORDINATE_DECIMALS)


def rounded_point(x_position: float, y_position: float) -> base_models.BoardPoint:
    """A footprint point with both coordinates rounded to the nanometre."""
    return base_models.BoardPoint(x=round_coordinate(x_position), y=round_coordinate(y_position))


def to_board(
    local: base_models.BoardPoint,
    position: base_models.BoardPoint,
    rotation: float,
    side: base_models.BoardSide = base_models.BoardSide.FRONT,
) -> base_models.BoardPoint:
    """Board frame point of a footprint-local point for a footprint placed at ``position``.

    The build flips a back-side footprint to the back and then sets its orientation, which resets the half turn
    that KiCad adds when it flips; the net effect is a mirror of local y before the rotation (measured with KiCad 10).
    """
    local_y = -local.y if side == base_models.BoardSide.BACK else local.y
    cosine = math.cos(math.radians(rotation))
    sine = math.sin(math.radians(rotation))
    return base_models.BoardPoint(
        x=position.x + local.x * cosine - local_y * sine,
        y=position.y + local.x * sine + local_y * cosine,
    )


def pad_center(
    pad: models.PadDescription,
    position: base_models.BoardPoint,
    rotation: float,
    side: base_models.BoardSide = base_models.BoardSide.FRONT,
) -> base_models.BoardPoint:
    """Board frame centre of a pad of a footprint placed at ``position``."""
    return to_board(pad.position, position, rotation, side)
