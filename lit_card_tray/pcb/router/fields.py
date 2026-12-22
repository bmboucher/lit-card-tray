# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false, reportAttributeAccessIssue=false, reportArgumentType=false
# (shapely ships incomplete type information; this module only calls it)
"""Per-net cell maps: where a track centre or a via may be, and where tracks are discouraged."""

import math

import numpy
import numpy.typing as npt

from lit_card_tray import constants
from lit_card_tray.pcb import models as pcb_models
from lit_card_tray.pcb.router import geometry, grid, items
from lit_card_tray.pcb.router import models as router_models

type CellFlags = npt.NDArray[numpy.bool_]
"""One flag per cell of a layer (flat order)."""

_CELL_EPSILON = 1.0e-9
"""Rounding allowance when a distance is turned into a number of cells."""
_RADIUS_RESOLUTION = 1.0e4
"""Radii are rounded to 0.1 micrometre to key the cache of keep-out fills."""


class NetFields:
    """The maps one net is routed with."""

    def __init__(self, cell_count: int) -> None:
        self.blocked: list[CellFlags] = [numpy.zeros(cell_count, dtype=numpy.bool_) for _ in range(grid.LAYER_COUNT)]
        """Per layer: cells where a track centre of the net is not allowed."""
        self.ring: list[CellFlags] = [numpy.zeros(cell_count, dtype=numpy.bool_) for _ in range(grid.LAYER_COUNT)]
        """Per layer: cells close to foreign copper, where tracks cost extra."""
        self.soft: list[CellFlags] = [numpy.zeros(cell_count, dtype=numpy.bool_) for _ in range(grid.LAYER_COUNT)]
        """Per layer (relaxed builds only): cells blocked only by routed copper of other nets."""
        self.via_ok: CellFlags = numpy.ones(cell_count, dtype=numpy.bool_)
        """Cells where a via of the net is allowed."""


class FieldBuilder:
    """Builds the maps of a net from the current contents of the item store."""

    def __init__(self, store: items.ItemStore) -> None:
        self._store = store
        self._request = store.request
        self._grid = store.grid
        self._keepout_shapes = [geometry.polygon_from_points(keepout.outline) for keepout in self._request.keepouts]
        self._keepout_cells: dict[tuple[int, int], grid.CellArray] = {}

    def build(self, net: str, *, plane_via: bool = False, relaxed: bool = False) -> NetFields:
        """Maps for routing ``net``; ``plane_via`` confines vias to the plane rectangle.

        With ``relaxed`` the routed copper of other nets does not block but is marked in ``soft``.
        """
        rules = self._request.net_rules(net)
        fields = NetFields(self._grid.cells)
        self._block_foreign_copper(fields, net, rules, relaxed)
        self._block_edges(fields, rules.track_width)
        self._block_keepouts(fields, net, rules.track_width)
        self._restrict_vias(fields, net, rules, plane_via, relaxed)
        return fields

    ###### PRIVATE ######

    def _block_foreign_copper(
        self, fields: NetFields, net: str, rules: router_models.RouterNet, relaxed: bool
    ) -> None:
        for item in self._store.all_items():
            if item.net == net:
                continue
            clearance = max(rules.clearance, self._store.clearance_of(item))
            radius = rules.track_width / 2 + clearance + constants.ROUTER_SAFETY_MARGIN
            near = self._store.fill(item, radius)
            ring = self._store.fill(item, radius + constants.ROUTER_HUG_DISTANCE)
            for layer in item.layers:
                if relaxed and self._store.is_removable(item):
                    fields.soft[layer][near] = True
                else:
                    fields.blocked[layer][near] = True
                    fields.ring[layer][ring] = True

    def _block_edges(self, fields: NetFields, width: float) -> None:
        inset = self._request.edge_clearance + width / 2 + constants.ROUTER_SAFETY_MARGIN
        for layer in range(grid.LAYER_COUNT):
            _set_rim(fields.blocked[layer], self._grid, inset, True)

    def _block_keepouts(self, fields: NetFields, net: str, width: float) -> None:
        radius = width / 2 + constants.ROUTER_SAFETY_MARGIN
        for number, keepout in enumerate(self._request.keepouts):
            if not keepout.no_tracks or net in keepout.exempt_nets:
                continue
            cells = self._keepout_fill(number, radius)
            for layer in grid.layer_indices(keepout.layers):
                fields.blocked[layer][cells] = True

    def _restrict_vias(
        self, fields: NetFields, net: str, rules: router_models.RouterNet, plane_via: bool, relaxed: bool
    ) -> None:
        radius = self._request.via_diameter / 2
        via_ok = fields.via_ok
        for item in self._store.all_items():
            if relaxed and item.net != net and self._store.is_removable(item):
                continue
            if item.net != net:
                clearance = max(rules.clearance, self._store.clearance_of(item))
                via_ok[self._store.fill(item, radius + clearance + constants.ROUTER_SAFETY_MARGIN)] = False
            if item.solderable is not None and not item.solderable.is_empty:
                via_ok[self._store.fill_part(item, items.Part.SOLDERABLE, radius + constants.ROUTER_SAFETY_MARGIN)] = False
            if item.drill_center is not None and not (item.reserved and item.net == net):
                spacing = (item.drill + self._request.via_drill) / 2 + constants.ROUTER_MIN_DRILL_GAP
                via_ok[self._store.fill_part(item, items.Part.DRILL, spacing + constants.ROUTER_SAFETY_MARGIN)] = False
        inset = self._request.edge_clearance + radius + constants.ROUTER_SAFETY_MARGIN
        _set_rim(via_ok, self._grid, inset, False)
        for number, keepout in enumerate(self._request.keepouts):
            if keepout.no_vias and net not in keepout.exempt_nets:
                via_ok[self._keepout_fill(number, radius + constants.ROUTER_SAFETY_MARGIN)] = False
        if plane_via and self._request.plane_area is not None:
            _clear_outside(via_ok, self._grid, self._request.plane_area, radius + constants.ROUTER_SAFETY_MARGIN)
        for layer in range(grid.LAYER_COUNT):
            via_ok &= ~fields.blocked[layer]

    def _keepout_fill(self, number: int, radius: float) -> grid.CellArray:
        cache_key = (number, int(round(radius * _RADIUS_RESOLUTION)))
        cells = self._keepout_cells.get(cache_key)
        if cells is None:
            cells = self._grid.fill(self._keepout_shapes[number].buffer(radius))
            self._keepout_cells[cache_key] = cells
        return cells


###### PRIVATE ######


def _set_rim(flags: CellFlags, cell_grid: grid.Grid, inset: float, value: bool) -> None:
    """Set the cells closer than ``inset`` to the board edge to ``value``."""
    margin = int(math.ceil(inset / cell_grid.pitch - _CELL_EPSILON))
    rows = flags.reshape(cell_grid.ny, cell_grid.nx)
    rows[:margin, :] = value
    rows[cell_grid.ny - margin :, :] = value
    rows[:, :margin] = value
    rows[:, cell_grid.nx - margin :] = value


def _clear_outside(flags: CellFlags, cell_grid: grid.Grid, area: pcb_models.BoundingBox, inset: float) -> None:
    """Clear the cells that are not at least ``inset`` inside the rectangle."""
    rows = flags.reshape(cell_grid.ny, cell_grid.nx)
    low_x = int(math.ceil((area.min_x + inset - cell_grid.min_x) / cell_grid.pitch - _CELL_EPSILON))
    high_x = int(math.floor((area.max_x - inset - cell_grid.min_x) / cell_grid.pitch + _CELL_EPSILON))
    low_y = int(math.ceil((area.min_y + inset - cell_grid.min_y) / cell_grid.pitch - _CELL_EPSILON))
    high_y = int(math.floor((area.max_y - inset - cell_grid.min_y) / cell_grid.pitch + _CELL_EPSILON))
    rows[: max(low_y, 0), :] = False
    rows[max(high_y + 1, 0) :, :] = False
    rows[:, : max(low_x, 0)] = False
    rows[:, max(high_x + 1, 0) :] = False
