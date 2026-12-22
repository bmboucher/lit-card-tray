# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false, reportAttributeAccessIssue=false, reportArgumentType=false
# (shapely ships incomplete type information; this module only calls it)
"""The uniform search grid: cell coordinates and rasterisation of shapes into cell sets."""

import math

import numpy
import numpy.typing as npt
import shapely

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.pcb import models as pcb_models
from lit_card_tray.pcb.router import geometry

FRONT: int = 0
"""Index of the front copper layer."""

BACK: int = 1
"""Index of the back copper layer."""

LAYER_COUNT: int = 2
"""Number of copper layers."""

type CellArray = npt.NDArray[numpy.int64]
"""Flat cell indices (``iy * nx + ix``) of one layer."""

LAYER_BY_INDEX: tuple[pcb_models.Layer, pcb_models.Layer] = (
    pcb_models.Layer.FRONT_COPPER,
    pcb_models.Layer.BACK_COPPER,
)
"""The copper layer of each layer index."""


def layer_index(layer: pcb_models.Layer) -> int:
    """Index of a copper layer."""
    return BACK if layer == pcb_models.Layer.BACK_COPPER else FRONT


def layer_indices(layers: list[pcb_models.Layer]) -> list[int]:
    """Indices of the copper layers named in a list (``*.Cu`` means both)."""
    found: set[int] = set()
    for layer in layers:
        if layer == pcb_models.Layer.ALL_COPPER:
            found.update({FRONT, BACK})
        elif layer in LAYER_BY_INDEX:
            found.add(layer_index(layer))
    return sorted(found)


class Grid:
    """Cell centres at multiples of the pitch counted from the board's lower-left corner."""

    def __init__(self, board: pcb_models.BoundingBox, pitch: float = constants.ROUTER_GRID_PITCH) -> None:
        self.pitch = pitch
        self.min_x = board.min_x
        self.min_y = board.min_y
        self.nx = int(round(board.width / pitch)) + 1
        self.ny = int(round(board.height / pitch)) + 1
        self.cells = self.nx * self.ny

    def flat(self, ix: int, iy: int) -> int:
        """Flat index of a cell."""
        return iy * self.nx + ix

    def nearest(self, point: base_models.BoardPoint) -> tuple[int, int]:
        """Column and row of the cell centre nearest to a point, clamped to the grid."""
        ix = min(self.nx - 1, max(0, int(round((point.x - self.min_x) / self.pitch))))
        iy = min(self.ny - 1, max(0, int(round((point.y - self.min_y) / self.pitch))))
        return ix, iy

    def point(self, cell: int) -> base_models.BoardPoint:
        """Board position of a flat cell index."""
        iy, ix = divmod(cell, self.nx)
        return base_models.BoardPoint(x=self.min_x + ix * self.pitch, y=self.min_y + iy * self.pitch)

    def fill(self, area: geometry.Geometry) -> CellArray:
        """Flat indices of the cells whose centre lies in or on the area."""
        if area.is_empty:
            return numpy.zeros(0, dtype=numpy.int64)
        min_x, min_y, max_x, max_y = area.bounds
        first_x = max(0, int(math.floor((min_x - self.min_x) / self.pitch)))
        last_x = min(self.nx - 1, int(math.ceil((max_x - self.min_x) / self.pitch)))
        first_y = max(0, int(math.floor((min_y - self.min_y) / self.pitch)))
        last_y = min(self.ny - 1, int(math.ceil((max_y - self.min_y) / self.pitch)))
        if first_x > last_x or first_y > last_y:
            return numpy.zeros(0, dtype=numpy.int64)
        columns = numpy.arange(first_x, last_x + 1)
        rows = numpy.arange(first_y, last_y + 1)
        grid_x, grid_y = numpy.meshgrid(columns, rows)
        inside = shapely.intersects_xy(
            area, self.min_x + grid_x * self.pitch, self.min_y + grid_y * self.pitch
        )
        return (grid_y[inside] * self.nx + grid_x[inside]).astype(numpy.int64)

    def window_mask(self, low: base_models.BoardPoint, high: base_models.BoardPoint) -> npt.NDArray[numpy.bool_]:
        """Boolean array over the cells of one layer that is true outside the given rectangle."""
        first_x, first_y = self.nearest(low)
        last_x, last_y = self.nearest(high)
        outside = numpy.ones((self.ny, self.nx), dtype=numpy.bool_)
        outside[first_y : last_y + 1, first_x : last_x + 1] = False
        return outside.reshape(-1)
