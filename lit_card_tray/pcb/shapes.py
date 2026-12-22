"""Graphic shape helpers shared by the board generators."""

import math

from lit_card_tray import models as base_models
from lit_card_tray.pcb import models

_ARC_MIDPOINT_FACTOR: float = math.sqrt(0.5)


def rounded_rectangle(
    min_x: float, min_y: float, max_x: float, max_y: float, radius: float, width: float, layer: models.Layer
) -> list[models.Shape]:
    """Outline of a rectangle with rounded corners: four corner arcs followed by four straight sides."""
    shapes: list[models.Shape] = []
    corners = ((min_x, min_y, 1, 1), (max_x, min_y, -1, 1), (max_x, max_y, -1, -1), (min_x, max_y, 1, -1))
    for corner_x, corner_y, x_sign, y_sign in corners:
        start = base_models.BoardPoint(x=corner_x + x_sign * radius, y=corner_y)
        end = base_models.BoardPoint(x=corner_x, y=corner_y + y_sign * radius)
        center = base_models.BoardPoint(x=corner_x + x_sign * radius, y=corner_y + y_sign * radius)
        mid = base_models.BoardPoint(
            x=center.x - x_sign * radius * _ARC_MIDPOINT_FACTOR, y=center.y - y_sign * radius * _ARC_MIDPOINT_FACTOR
        )
        shapes.append(models.ArcShape(layer=layer, width=width, start=start, mid=mid, end=end))
    sides = (
        ((min_x + radius, min_y), (max_x - radius, min_y)),
        ((max_x, min_y + radius), (max_x, max_y - radius)),
        ((max_x - radius, max_y), (min_x + radius, max_y)),
        ((min_x, max_y - radius), (min_x, min_y + radius)),
    )
    for first, second in sides:
        shapes.append(
            models.LineShape(
                layer=layer,
                width=width,
                start=base_models.BoardPoint(x=first[0], y=first[1]),
                end=base_models.BoardPoint(x=second[0], y=second[1]),
            )
        )
    return shapes
