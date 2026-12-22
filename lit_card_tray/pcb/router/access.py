# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false, reportAttributeAccessIssue=false, reportArgumentType=false
# (shapely ships incomplete type information; this module only calls it)
"""Where a net's tracks may start and end on a pad: free cells inside it, or the end of a straight lead."""

import math

import numpy
import pydantic

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.pcb.router import fields, grid, items, legal, search

_LEAD_EXTENSIONS = (0.0, 0.1, 0.2, 0.3, 0.45, 0.6)
_OCTANT = math.pi / 4
_SIDES = (1.0, -1.0)
_RESERVED_SEARCH = 0.15
_FINE_PITCH_NEIGHBOUR_DISTANCE = 1.05
"""Pads with another pad closer than this (centre to centre) are fine-pitch pads when they are also slim."""


class Terminal(pydantic.BaseModel, arbitrary_types_allowed=True):
    """The pads of one net that carry the same pad name of one footprint; reaching any of them connects the terminal."""

    net: str
    reference: str
    name: str
    pads: list[items.CopperItem]

    @property
    def key(self) -> tuple[str, str]:
        """Reference and pad name."""
        return (self.reference, self.name)

    @property
    def centre(self) -> base_models.BoardPoint:
        """Mean of the pads' centroids."""
        centroids = [pad.shape.centroid for pad in self.pads]
        return base_models.BoardPoint(
            x=sum(point.x for point in centroids) / len(centroids),
            y=sum(point.y for point in centroids) / len(centroids),
        )


class AccessSet(pydantic.BaseModel):
    """Start (or end) cells of a terminal."""

    seeds: list[search.Seed]
    exits: dict[int, int] = {}
    """Per lead-end node the direction in which the lead leaves the pad."""
    prefixes: dict[int, list[base_models.BoardPoint]]
    """Per node (``layer * cells + cell``) the points from the pad's connection point to the cell centre."""


def terminals_of(store: items.ItemStore, net: str) -> list[Terminal]:
    """The terminals of a net in a stable order."""
    groups: dict[tuple[str, str], list[items.CopperItem]] = {}
    for item in store.of_net(net):
        if item.terminal is not None and not item.routed:
            groups.setdefault(item.terminal, []).append(item)
    return [
        Terminal(net=net, reference=key[0], name=key[1], pads=pads) for key, pads in sorted(groups.items())
    ]


def accesses(
    terminal: Terminal,
    net_fields: fields.NetFields,
    checker: legal.SegmentChecker,
    store: items.ItemStore,
    *,
    center_only: bool = False,
    leads: dict[int, base_models.BoardPoint] | None = None,
) -> AccessSet:
    """Cells where a track of the net may touch the terminal.

    ``leads`` maps pad keys to the end of an already reserved lead; such a pad is reached at that end only.
    """
    result = AccessSet(seeds=[], prefixes={})
    for pad in terminal.pads:
        slim = _lead_axis(pad, store)
        for layer in pad.layers:
            if slim is None:
                _body_cells(result, pad, layer, net_fields, store.grid, center_only)
            elif leads is not None and pad.key in leads:
                _reserved_cell(result, pad, leads[pad.key], layer, net_fields, store.grid)
            else:
                _lead_cells(result, pad, layer, slim, net_fields, checker, store.grid)
    return result


def is_fine_pitch(pad: items.CopperItem, store: items.ItemStore) -> bool:
    """Whether tracks must leave the pad along its long axis."""
    return _lead_axis(pad, store) is not None


###### PRIVATE ######


def _lead_axis(pad: items.CopperItem, store: items.ItemStore) -> tuple[base_models.BoardPoint, float] | None:
    """Unit long axis and length of a slim pad that has close neighbours, otherwise None."""
    corners = list(pad.shape.minimum_rotated_rectangle.exterior.coords)
    first = (corners[1][0] - corners[0][0], corners[1][1] - corners[0][1])
    second = (corners[2][0] - corners[1][0], corners[2][1] - corners[1][1])
    long_side, short_side = (first, second) if math.hypot(*first) >= math.hypot(*second) else (second, first)
    length = math.hypot(*long_side)
    width = math.hypot(*short_side)
    if width > constants.ROUTER_FINE_PITCH_MAX_WIDTH or length < constants.ROUTER_FINE_PITCH_MIN_ASPECT * width:
        return None
    centre = pad.shape.centroid
    near = any(
        other.key != pad.key
        and other.terminal is not None
        and set(other.layers) & set(pad.layers)
        and other.shape.centroid.distance(centre) <= _FINE_PITCH_NEIGHBOUR_DISTANCE
        for other in store.all_items()
    )
    if not near:
        return None
    return base_models.BoardPoint(x=long_side[0] / length, y=long_side[1] / length), length


def _body_cells(
    result: AccessSet,
    pad: items.CopperItem,
    layer: int,
    net_fields: fields.NetFields,
    cell_grid: grid.Grid,
    center_only: bool,
) -> None:
    cells = cell_grid.fill(pad.shape)
    cells = cells[~net_fields.blocked[layer][cells]]
    if cells.size == 0:
        return
    centre = pad.connection or base_models.BoardPoint(x=pad.shape.centroid.x, y=pad.shape.centroid.y)
    rows, columns = numpy.divmod(cells, cell_grid.nx)
    distance = numpy.hypot(
        cell_grid.min_x + columns * cell_grid.pitch - centre.x, cell_grid.min_y + rows * cell_grid.pitch - centre.y
    )
    costs = numpy.rint(distance / cell_grid.pitch * constants.ROUTER_PAD_PULL_COST).astype(numpy.int64)
    if center_only:
        keep = numpy.argsort(costs, kind="stable")[:1]
        cells, costs = cells[keep], costs[keep]
    for cell, cost in zip(cells.tolist(), costs.tolist(), strict=True):
        result.seeds.append(search.Seed(layer=layer, cell=cell, cost=cost))
        result.prefixes[layer * cell_grid.cells + cell] = []


def _reserved_cell(
    result: AccessSet,
    pad: items.CopperItem,
    end: base_models.BoardPoint,
    layer: int,
    net_fields: fields.NetFields,
    cell_grid: grid.Grid,
) -> None:
    """The free cell nearest to the end of a reserved lead (searched within a few cells)."""
    connection = pad.connection or base_models.BoardPoint(x=pad.shape.centroid.x, y=pad.shape.centroid.y)
    span = math.hypot(end.x - connection.x, end.y - connection.y)
    axis = base_models.BoardPoint(x=(end.x - connection.x) / span, y=(end.y - connection.y) / span)
    centre_x, centre_y = cell_grid.nearest(end)
    best: tuple[float, int] | None = None
    reach = int(math.ceil(_RESERVED_SEARCH / cell_grid.pitch))
    for iy in range(max(centre_y - reach, 0), min(centre_y + reach, cell_grid.ny - 1) + 1):
        for ix in range(max(centre_x - reach, 0), min(centre_x + reach, cell_grid.nx - 1) + 1):
            cell = cell_grid.flat(ix, iy)
            if net_fields.blocked[layer][cell]:
                continue
            point = cell_grid.point(cell)
            ahead = (point.x - end.x) * axis.x + (point.y - end.y) * axis.y
            distance = math.hypot(point.x - end.x, point.y - end.y) + (0.0 if abs(ahead) < _RESERVED_SEARCH else 1.0)
            if best is None or distance < best[0]:
                best = (distance, cell)
    if best is not None:
        direction = int(round(math.atan2(axis.y, axis.x) / _OCTANT)) % search.DIRECTION_COUNT
        result.seeds.append(search.Seed(layer=layer, cell=best[1], cost=0, direction=direction))
        result.prefixes[layer * cell_grid.cells + best[1]] = [connection, end]
        result.exits[layer * cell_grid.cells + best[1]] = direction


def _lead_cells(
    result: AccessSet,
    pad: items.CopperItem,
    layer: int,
    axis_info: tuple[base_models.BoardPoint, float],
    net_fields: fields.NetFields,
    checker: legal.SegmentChecker,
    cell_grid: grid.Grid,
) -> None:
    connection = pad.connection or base_models.BoardPoint(x=pad.shape.centroid.x, y=pad.shape.centroid.y)
    for lead in lead_options(pad, layer, axis_info, checker, cell_grid):
        ix, iy = cell_grid.nearest(lead.end)
        cell = cell_grid.flat(ix, iy)
        if net_fields.blocked[layer][cell]:
            continue
        reach = math.hypot(lead.end.x - connection.x, lead.end.y - connection.y)
        cost = int(round(reach / cell_grid.pitch * constants.ROUTER_STEP_ORTHOGONAL_COST))
        result.seeds.append(search.Seed(layer=layer, cell=cell, cost=cost, direction=lead.direction))
        result.prefixes[layer * cell_grid.cells + cell] = [connection, lead.end]
        result.exits[layer * cell_grid.cells + cell] = lead.direction


class Lead(pydantic.BaseModel):
    """A straight lead from a slim pad's connection point beyond one of its ends."""

    end: base_models.BoardPoint
    direction: int
    """Grid direction code of the lead (0 east, counter-clockwise)."""


def lead_options(
    pad: items.CopperItem,
    layer: int,
    axis_info: tuple[base_models.BoardPoint, float],
    checker: legal.SegmentChecker,
    cell_grid: grid.Grid,
    *,
    every_length: bool = False,
) -> list[Lead]:
    """For each end of the pad the shortest lead that breaks no rule (an end without a legal lead is omitted).

    With ``every_length`` all legal lead lengths of each end are returned, shortest first.
    """
    axis, length = axis_info
    connection = pad.connection or base_models.BoardPoint(x=pad.shape.centroid.x, y=pad.shape.centroid.y)
    options: list[Lead] = []
    for side in _SIDES:
        for extension in _LEAD_EXTENSIONS:
            reach = length / 2 + constants.ROUTER_LEAD_LENGTH + extension
            end = base_models.BoardPoint(x=connection.x + side * axis.x * reach, y=connection.y + side * axis.y * reach)
            if checker.segment_ok(layer, connection, end) and checker.segment_ok(
                layer, connection, cell_grid.point(cell_grid.flat(*cell_grid.nearest(end)))
            ):
                direction = int(round(math.atan2(side * axis.y, side * axis.x) / _OCTANT)) % search.DIRECTION_COUNT
                options.append(Lead(end=end, direction=direction))
                if not every_length:
                    break
    return options


def slim_axis(pad: items.CopperItem, store: items.ItemStore) -> tuple[base_models.BoardPoint, float] | None:
    """Unit long axis and length of a slim fine-pitch pad, otherwise None."""
    return _lead_axis(pad, store)
