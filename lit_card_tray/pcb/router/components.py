# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false, reportAttributeAccessIssue=false, reportArgumentType=false, reportMissingTypeStubs=false, reportGeneralTypeIssues=false
# (scipy ships incomplete type information; this module only calls it)
"""Connected regions of free cells, used to tell the search which cells cannot reach a goal on their own layer."""

import numpy
import numpy.typing as npt
import scipy.ndimage

from lit_card_tray.pcb.router import grid

_EIGHT_CONNECTED = numpy.ones((3, 3), dtype=numpy.int8)


def needs_via_flags(
    cell_grid: grid.Grid,
    blocked: list[npt.NDArray[numpy.bool_]],
    goal_nodes: npt.NDArray[numpy.int64],
) -> bytes:
    """One byte per node (both layers): 1 where the cell lies in a free region that holds no goal of its layer.

    From such a cell a path needs at least one via, which the search adds to its estimate.
    """
    flags = numpy.zeros((grid.LAYER_COUNT, cell_grid.cells), dtype=numpy.uint8)
    layers = goal_nodes // cell_grid.cells
    cells = goal_nodes % cell_grid.cells
    for layer in range(grid.LAYER_COUNT):
        free = ~blocked[layer].reshape(cell_grid.ny, cell_grid.nx)
        labels, _ = scipy.ndimage.label(free, structure=_EIGHT_CONNECTED)
        flat = labels.reshape(-1)
        goal_labels = numpy.unique(flat[cells[layers == layer]])
        reachable = numpy.isin(flat, goal_labels[goal_labels > 0])
        flags[layer] = (~reachable).astype(numpy.uint8)
    return flags.reshape(-1).tobytes()
