"""DC resistance of the copper of one net of a two-layer board, between two groups of pads.

The copper of the net on each layer is sampled on a square grid. Adjacent copper cells of one layer are joined by the
conductance of one square of copper, and the front and back cell at each via or plated through-hole are joined by the
conductance of its plated barrel. The cells under the pads of the source group are held at 1 V and those under the sink
group at 0 V; the resistance is 1 V divided by the current that leaves the sources. A cut pour or a long detour of a
supply path shows up as a higher resistance, which a design rule check does not report.

Accuracy: a cell is copper when its centre lies inside the shape, so the grid only approximates narrow copper. A pour or a
wide track is within a few percent, but a 0.25 mm track (the VINT and VCP supply tracks of the driver board) reads 20
percent low to 80 percent high, depending on how the track lies on the grid: a straight track 17 percent low to 25 percent
high, one at 45 degrees 17 percent to 76 percent high. ``NARROW_TRACK_ERROR_LOW`` and ``NARROW_TRACK_ERROR_HIGH`` state
that band and the tests keep the error inside it. Limits on measured values must leave room for it.

``NetCopper`` is the geometry of one net and does not depend on the board dump. ``net_copper`` builds it from a
``models.BoardDump``. ``NetGrid`` rasterises a ``NetCopper`` once and answers any number of path queries.
"""

import math
import typing

import numpy
import numpy.typing
import scipy.sparse  # pyright: ignore[reportMissingTypeStubs]
import scipy.sparse.csgraph  # pyright: ignore[reportMissingTypeStubs]
import scipy.sparse.linalg  # pyright: ignore[reportMissingTypeStubs]
import shapely
import shapely.geometry
import shapely.geometry.base

from lit_card_tray import constants
from lit_card_tray.pcb import copper, models

COPPER_RESISTIVITY_OHM_MM: float = 1.72e-5
"""Resistivity of annealed copper at 20 C, 1.72e-8 ohm m, written in ohm mm (the board frame is in mm)."""

SHEET_RESISTANCE_OHM: float = COPPER_RESISTIVITY_OHM_MM / constants.PCB_COPPER_THICKNESS
"""Resistance of one square of board copper of any size, about 0.491 milliohm."""

BARREL_PLATING_THICKNESS_MM: float = 0.020
"""Thickness of the copper plating on the wall of a drilled hole. An assumption: the fabricator's value is not known,
and 20 um is a common minimum for plated through-holes."""

DEFAULT_GRID_MM: float = 0.1
"""Side of one grid cell."""

NARROW_TRACK_ERROR_LOW: float = -0.20
"""Lowest relative error of the resistance of a 0.25 mm track on the default grid, as a fraction of the analytic value
(sheet resistance times length over width): measured -17 percent for a straight track."""

NARROW_TRACK_ERROR_HIGH: float = 0.80
"""Highest relative error of the resistance of a 0.25 mm track on the default grid: measured +76 percent for a track at 45
degrees, +25 percent for a straight one."""

_BARREL_SEARCH_CELLS: int = 5
"""How far from the centre of a via or hole the nearest copper cell is looked for, in cells, when the cell at the centre
holds no copper of the layer."""

type BoolGrid = numpy.typing.NDArray[numpy.bool_]
type IntGrid = numpy.typing.NDArray[numpy.int64]
type FloatArray = numpy.typing.NDArray[numpy.float64]
type SparseMatrix = typing.Any
"""A scipy sparse matrix; scipy ships no type stubs."""

_COPPER_LAYERS: tuple[models.Layer, models.Layer] = (models.Layer.FRONT_COPPER, models.Layer.BACK_COPPER)

###### PUBLIC API ######


def path_resistance(
    net_copper: models.NetCopper, sources: typing.Sequence[str], sinks: typing.Sequence[str], grid: float = DEFAULT_GRID_MM
) -> float:
    """Resistance in ohm between the terminals named in ``sources`` and those in ``sinks``; ``math.inf`` if no copper
    joins them. Builds a grid for the one call: use ``NetGrid`` to run several paths on one net."""
    return NetGrid(net_copper, grid).resistance(sources, sinks)


class NetGrid:
    """The copper of one net rasterised once, for any number of path resistance queries."""

    def __init__(self, net_copper: models.NetCopper, grid: float = DEFAULT_GRID_MM) -> None:
        self._grid = grid
        self._net_copper = net_copper
        self._origin_x, self._origin_y, self._columns, self._rows = _grid_extent(net_copper, grid)
        self._centers_x = (self._origin_x + numpy.arange(self._columns) + 0.5) * grid
        self._centers_y = (self._origin_y + numpy.arange(self._rows) + 0.5) * grid
        self._cell_ids = self._number_cells()
        self._cell_count = int(sum(int((ids >= 0).sum()) for ids in self._cell_ids.values()))
        edges = self._edges()
        self._laplacian = _laplacian(edges, self._cell_count)
        self._component: IntGrid = scipy.sparse.csgraph.connected_components(  # pyright: ignore[reportUnknownMemberType]
            self._laplacian, directed=False
        )[1]
        self._terminal_cells: dict[str, IntGrid] = {}

    def resistance(self, sources: typing.Sequence[str], sinks: typing.Sequence[str]) -> float:
        """Resistance in ohm between the named terminals; ``math.inf`` if no copper joins a source to a sink, and 0 if a
        source and a sink share a cell. Raises ``KeyError`` for an unknown terminal and ``ValueError`` for a terminal
        with no copper cell under it."""
        source_cells = self._cells_of(sources)
        sink_cells = self._cells_of(sinks)
        if numpy.intersect1d(source_cells, sink_cells).size:
            return 0.0

        # Only components that hold both a source and a sink carry current; the others float.
        live = numpy.intersect1d(self._component[source_cells], self._component[sink_cells])
        if live.size == 0:
            return math.inf
        in_live = numpy.isin(self._component, live)
        source_cells = source_cells[in_live[source_cells]]
        sink_cells = sink_cells[in_live[sink_cells]]

        potential = self._solve(in_live, source_cells, sink_cells)
        current = float((self._laplacian[source_cells] @ potential).sum())
        return 1.0 / current

    ###### PRIVATE ######

    def _cells_of(self, names: typing.Sequence[str]) -> IntGrid:
        cells = [self._terminal(name) for name in names]
        if not cells:
            raise ValueError("a path needs at least one terminal at each end")
        return numpy.unique(numpy.concatenate(cells))

    def _terminal(self, name: str) -> IntGrid:
        if name not in self._terminal_cells:
            terminal = self._net_copper.terminals[name]
            parts = [self._cells_under(terminal.shape, layer) for layer in _COPPER_LAYERS if layer in terminal.layers]
            cells = numpy.concatenate(parts) if parts else numpy.empty(0, dtype=numpy.int64)
            if cells.size == 0:
                raise ValueError(f"terminal {name} has no copper cell under it")
            self._terminal_cells[name] = cells
        return self._terminal_cells[name]

    def _cells_under(self, shape: shapely.geometry.base.BaseGeometry, layer: models.Layer) -> IntGrid:
        row_low, column_low, inside = self._mask_under(shape)
        ids = self._cell_ids[layer][row_low : row_low + inside.shape[0], column_low : column_low + inside.shape[1]]
        return ids[inside & (ids >= 0)].astype(numpy.int64)

    def _mask_under(self, shape: shapely.geometry.base.BaseGeometry) -> tuple[int, int, BoolGrid]:
        """First row, first column and the mask of the grid cells whose centres lie in the shape, over the window that
        holds the shape's bounding box."""
        min_x, min_y, max_x, max_y = shape.bounds
        column_low = max(0, math.floor(min_x / self._grid) - self._origin_x - 1)
        column_high = min(self._columns, math.ceil(max_x / self._grid) - self._origin_x + 1)
        row_low = max(0, math.floor(min_y / self._grid) - self._origin_y - 1)
        row_high = min(self._rows, math.ceil(max_y / self._grid) - self._origin_y + 1)
        if column_low >= column_high or row_low >= row_high:
            return 0, 0, numpy.zeros((0, 0), dtype=numpy.bool_)
        centers_x, centers_y = numpy.meshgrid(self._centers_x[column_low:column_high], self._centers_y[row_low:row_high])
        return row_low, column_low, shapely.contains_xy(shape, centers_x, centers_y)

    def _barrel_pairs(self, barrel: models.Barrel) -> tuple[IntGrid, IntGrid]:
        """The front and back cells a barrel joins: every position inside the barrel's shape that holds copper on both
        layers, or the pair nearest to its centre if there is none."""
        if barrel.shape is not None:
            row_low, column_low, inside = self._mask_under(barrel.shape)
            window = (slice(row_low, row_low + inside.shape[0]), slice(column_low, column_low + inside.shape[1]))
            front = self._cell_ids[models.Layer.FRONT_COPPER][window]
            back = self._cell_ids[models.Layer.BACK_COPPER][window]
            both = inside & (front >= 0) & (back >= 0)
            if both.any():
                return front[both], back[both]
        front_cell = self._nearest_cell(models.Layer.FRONT_COPPER, barrel.x, barrel.y)
        back_cell = self._nearest_cell(models.Layer.BACK_COPPER, barrel.x, barrel.y)
        if front_cell < 0 or back_cell < 0:
            empty = numpy.empty(0, dtype=numpy.int64)
            return empty, empty
        return numpy.array([front_cell], dtype=numpy.int64), numpy.array([back_cell], dtype=numpy.int64)

    def _number_cells(self) -> dict[models.Layer, IntGrid]:
        """Number the copper cells of both layers 0, 1, ... and give cells without copper the number -1."""
        cell_ids: dict[models.Layer, IntGrid] = {}
        count = 0
        centers_x, centers_y = numpy.meshgrid(self._centers_x, self._centers_y)
        for layer in _COPPER_LAYERS:
            shape = self._net_copper.layers.get(layer)
            if shape is None or shape.is_empty:
                has_copper = numpy.zeros((self._rows, self._columns), dtype=numpy.bool_)
            else:
                shapely.prepare(shape)
                has_copper = shapely.contains_xy(shape, centers_x, centers_y)
            ids = numpy.full((self._rows, self._columns), -1, dtype=numpy.int64)
            cells = numpy.flatnonzero(has_copper)
            ids.flat[cells] = numpy.arange(count, count + cells.size)
            cell_ids[layer] = ids
            count += cells.size
        return cell_ids

    def _edges(self) -> "_Edges":
        """Cell pairs with their conductance: neighbours on one layer, and the two cells of each barrel."""
        edges = _Edges()
        sheet_conductance = 1.0 / SHEET_RESISTANCE_OHM
        for layer in _COPPER_LAYERS:
            ids = self._cell_ids[layer]
            edges.add_pairs(ids[:, :-1].ravel(), ids[:, 1:].ravel(), sheet_conductance)
            edges.add_pairs(ids[:-1, :].ravel(), ids[1:, :].ravel(), sheet_conductance)
        for barrel in self._net_copper.barrels:
            front, back = self._barrel_pairs(barrel)
            edges.add_pairs(front, back, 1.0 / (barrel.resistance * max(front.size, 1)))
        return edges

    def _nearest_cell(self, layer: models.Layer, point_x: float, point_y: float) -> int:
        """The copper cell of a layer nearest to a point, searched within a few cells; -1 if there is none."""
        column = math.floor(point_x / self._grid) - self._origin_x
        row = math.floor(point_y / self._grid) - self._origin_y
        row_low, column_low = max(0, row - _BARREL_SEARCH_CELLS), max(0, column - _BARREL_SEARCH_CELLS)
        window = self._cell_ids[layer][row_low : row + _BARREL_SEARCH_CELLS + 1, column_low : column + _BARREL_SEARCH_CELLS + 1]
        rows, columns = numpy.nonzero(window >= 0)
        if rows.size == 0:
            return -1
        distance = (
            (self._centers_x[column_low + columns] - point_x) ** 2 + (self._centers_y[row_low + rows] - point_y) ** 2
        )
        nearest = int(numpy.argmin(distance))
        return int(window[rows[nearest], columns[nearest]])

    def _solve(self, in_live: BoolGrid, source_cells: IntGrid, sink_cells: IntGrid) -> FloatArray:
        """Potential of every cell, with the sources at 1 V and the sinks at 0 V, in the components that carry current."""
        potential = numpy.zeros(self._cell_count)
        potential[source_cells] = 1.0
        fixed = numpy.zeros(self._cell_count, dtype=numpy.bool_)
        fixed[source_cells] = True
        fixed[sink_cells] = True

        free = numpy.flatnonzero(in_live & ~fixed)
        if free.size:
            known = numpy.flatnonzero(fixed & in_live)
            rows = self._laplacian[free].tocsc()
            reduced = rows[:, free].tocsc()
            right_side = -(rows[:, known] @ potential[known])
            potential[free] = scipy.sparse.linalg.spsolve(  # pyright: ignore[reportCallIssue, reportArgumentType, reportUnknownMemberType]
                reduced, right_side
            )
        return potential


def barrel_resistance(drill: float, board_thickness: float) -> float:
    """Resistance in ohm of the plated wall of a hole of the given drill diameter through a board of the given thickness
    (both in mm): resistivity times length over the cross section of the plating."""
    return COPPER_RESISTIVITY_OHM_MM * board_thickness / (math.pi * drill * BARREL_PLATING_THICKNESS_MM)


def net_copper(dump: models.BoardDump, net: str) -> models.NetCopper:
    """The copper of one net of a board dump: pour fills, tracks, via discs and pads on both layers, the barrels of its
    vias and plated through-hole pads (through the board thickness of the dump), and every pad of the net as a terminal
    named ``REF.PAD``. Pads have their true outline (``copper.pad_outline``), so the corners of a round pad do not touch
    a pour that stops short of the circle."""
    board_thickness = dump.thickness
    shapes: dict[models.Layer, list[shapely.geometry.base.BaseGeometry]] = {layer: [] for layer in _COPPER_LAYERS}
    barrels: list[models.Barrel] = []
    terminals: dict[str, models.Terminal] = {}

    for zone in dump.zones:
        if zone.net == net and not zone.is_keepout:
            for fill in zone.fill:
                shapes[fill.layer].append(copper.fill_polygon(fill))
    for track in dump.tracks:
        if track.net == net:
            line = shapely.geometry.LineString([(track.start.x, track.start.y), (track.end.x, track.end.y)])
            shapes[track.layer].append(line.buffer(track.width / 2))
    for via in dump.vias:
        if via.net == net:
            disc = shapely.geometry.Point(via.position.x, via.position.y).buffer(via.diameter / 2)
            for layer in _COPPER_LAYERS:
                shapes[layer].append(disc)
            barrels.append(
                models.Barrel(x=via.position.x, y=via.position.y, resistance=barrel_resistance(via.drill, board_thickness), shape=disc)
            )
    for footprint in dump.footprints:
        for pad in footprint.pads:
            if pad.net == net and pad.kind != models.PadKind.NON_PLATED_HOLE:
                layers = _pad_layers(pad)
                shape = copper.pad_outline(pad)
                for layer in layers:
                    shapes[layer].append(shape)
                terminals[pad_name(footprint.reference, pad.name)] = models.Terminal(
                    name=pad_name(footprint.reference, pad.name), layers=frozenset(layers), shape=shape
                )
                if len(layers) == len(_COPPER_LAYERS) and pad.drill:
                    barrels.append(
                        models.Barrel(
                            x=pad.position.x, y=pad.position.y, resistance=barrel_resistance(pad.drill, board_thickness), shape=shape
                        )
                    )

    return models.NetCopper(
        layers={layer: shapely.union_all(parts) if parts else shapely.geometry.Polygon() for layer, parts in shapes.items()},
        barrels=barrels,
        terminals=terminals,
    )


def pad_name(reference: str, pad: str) -> str:
    """Terminal name of a pad: the footprint reference and the pad name joined by a dot, for example ``J1.2``."""
    return f"{reference}.{pad}"


def pads_of(dump: models.BoardDump, reference: str, net: str) -> list[str]:
    """Terminal names of the pads of one footprint that are on a net, for example the ground pad of a capacitor."""
    return [
        pad_name(footprint.reference, pad.name)
        for footprint in dump.footprints
        if footprint.reference == reference
        for pad in footprint.pads
        if pad.net == net
    ]


###### PRIVATE ######


class _Edges:
    """Accumulates the cell pairs and conductances of the grid graph."""

    def __init__(self) -> None:
        self.first: list[IntGrid] = []
        self.second: list[IntGrid] = []
        self.conductance: list[FloatArray] = []

    def add_pairs(self, first: IntGrid, second: IntGrid, conductance: float) -> None:
        """Add the pairs of cells where both cells hold copper, each with the given conductance."""
        both = (first >= 0) & (second >= 0)
        self.first.append(first[both])
        self.second.append(second[both])
        self.conductance.append(numpy.full(int(both.sum()), conductance))


def _pad_layers(pad: models.PadDump) -> list[models.Layer]:
    """The copper layers a pad is on; an all-copper layer entry means both."""
    if models.Layer.ALL_COPPER in pad.layers:
        return list(_COPPER_LAYERS)
    return [layer for layer in _COPPER_LAYERS if layer in pad.layers]


def _grid_extent(net_copper: models.NetCopper, grid: float) -> tuple[int, int, int, int]:
    """Cell index of the first column and row, and the number of columns and rows, that cover all copper and terminals."""
    parts = [shape for shape in net_copper.layers.values() if not shape.is_empty]
    parts += [terminal.shape for terminal in net_copper.terminals.values()]
    if not parts:
        return 0, 0, 1, 1
    min_x, min_y, max_x, max_y = shapely.union_all(parts).bounds
    origin_x, origin_y = math.floor(min_x / grid), math.floor(min_y / grid)
    columns = math.ceil(max_x / grid) - origin_x + 1
    rows = math.ceil(max_y / grid) - origin_y + 1
    return origin_x, origin_y, columns, rows


def _laplacian(edges: _Edges, cell_count: int) -> SparseMatrix:
    """Weighted graph Laplacian: conductance sum on the diagonal, minus the conductance between neighbours."""
    if edges.first:
        first = numpy.concatenate(edges.first)
        second = numpy.concatenate(edges.second)
        conductance = numpy.concatenate(edges.conductance)
    else:
        first = second = numpy.empty(0, dtype=numpy.int64)
        conductance = numpy.empty(0)
    adjacency = scipy.sparse.coo_matrix(
        (numpy.concatenate([conductance, conductance]), (numpy.concatenate([first, second]), numpy.concatenate([second, first]))),
        shape=(cell_count, cell_count),
    ).tocsr()  # pyright: ignore[reportUnknownMemberType]
    degree = numpy.asarray(adjacency.sum(axis=1)).ravel()  # pyright: ignore[reportUnknownMemberType, reportUnknownArgumentType]
    return (scipy.sparse.diags(degree) - adjacency).tocsr()  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]
