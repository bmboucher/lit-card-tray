# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false, reportAttributeAccessIssue=false, reportArgumentType=false
# (shapely ships incomplete type information; this module only calls it)
"""The routing session: the copper placed so far and the connection of one net at a time."""

import math

import numpy
import pydantic
import shapely.geometry

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.pcb import models as pcb_models
from lit_card_tray.pcb.router import access, components, fields, geometry, grid, items, legal, paths, search
from lit_card_tray.pcb.router import models as router_models


_MAX_EXTRA = 255
_MIN_PADS_TO_ROUTE = 2
_LEAD_PREFIX = 2
_OPPOSITE = 4
_CONTAIN_TOLERANCE = 1.0e-9
"""Allowance for a point on the boundary of a pad to count as inside it."""
_RESERVE_SLACK = 4 * constants.ROUTER_SAFETY_MARGIN
"""Extra diameter of the space kept for a via, so that neighbours keep the raster margin of the via test as well."""
_PROBE_LENGTHS = (0.5, 1.0, 1.5, 2.0, 3.0)
"""Distances along a pad's axis probed to decide which end of a slim pad is the more open one."""


class Connection(pydantic.BaseModel):
    """One search request: where tracks may start, where they may end, and the cost of a layer change."""

    seeds: list[search.Seed]
    start_prefixes: dict[int, list[base_models.BoardPoint]]
    goals: list[int]
    """Goal nodes (``layer * cells + cell``)."""
    goal_prefixes: dict[int, list[base_models.BoardPoint]]
    goal_directions: dict[int, int] = {}
    """Goal nodes that end a pad lead, with the direction the lead continues in towards the pad."""
    via_cost: int
    back_penalty: bool = True
    """Whether travel inside the plane rectangle costs extra."""
    back_weight: int = 1
    """Multiplier of that extra cost on the back layer."""
    goal_layer: int | None = None
    """Plane fan-out of surface mount pads: every cell of this layer (the one the pads are not on) is a goal."""
    extra: bytes | None = None
    """Optional additional per-node costs (0..255), flat over both layers."""


class Snapshot(pydantic.BaseModel):
    """The routed copper of a session."""

    tracks: dict[str, list[pcb_models.TrackSpec]]
    vias: dict[str, list[pcb_models.ViaSpec]]


class Session:
    """Holds every copper item and routes nets one at a time."""

    def __init__(self, request: router_models.RouterRequest) -> None:
        self.request = request
        self.grid = grid.Grid(request.board)
        self.store = items.ItemStore(request, self.grid)
        self.builder = fields.FieldBuilder(self.store)
        self._tracks: dict[str, list[pcb_models.TrackSpec]] = {}
        self._vias: dict[str, list[pcb_models.ViaSpec]] = {}
        self._routed: dict[str, list[items.CopperItem]] = {}
        self._travel_cost = self._travel_cost_maps()
        self.max_expansions = constants.ROUTER_MAX_EXPANSIONS
        """Search effort limit of one connection."""
        self._leads: dict[int, base_models.BoardPoint] = {}
        self._via_gap = int(math.ceil((request.via_drill + constants.ROUTER_MIN_DRILL_GAP) / self.grid.pitch))
        self._reserve_leads()

    def tracks(self, net: str) -> list[pcb_models.TrackSpec]:
        """The tracks the session created for a net."""
        return self._tracks.get(net, [])

    def vias(self, net: str) -> list[pcb_models.ViaSpec]:
        """The vias the session created for a net."""
        return self._vias.get(net, [])

    def remove_net(self, net: str) -> None:
        """Remove the copper the session created for a net."""
        self.store.remove(self._routed.pop(net, []))
        self._tracks.pop(net, None)
        self._vias.pop(net, None)

    def route_net(self, net: str, *, relaxed: bool = False) -> str | None:
        """Connect all pads of a net; returns None on success or the reason. A failed net keeps no copper.

        With ``relaxed`` the routed copper of other nets may be crossed at a high cost (used to find
        the nets that stand in the way; the resulting copper then breaks rules and must be removed).
        """
        terminals = access.terminals_of(self.store, net)
        if len(terminals) < 2:
            return None
        net_fields = self.builder.build(net, relaxed=relaxed)
        checker = legal.SegmentChecker(self.store, net, relaxed=relaxed)
        self._close_led_pads(net, net_fields)
        reach = {terminal.key: access.accesses(terminal, net_fields, checker, self.store, leads=self._leads) for terminal in terminals}
        for terminal in terminals:
            if not reach[terminal.key].seeds:
                self.remove_net(net)
                return f"pad {terminal.reference}.{terminal.name} has no free access"
        connected, remaining = _first_pair(terminals)
        while remaining:
            target = _nearest(connected, remaining)
            remaining.remove(target)
            connection = self._connection(net, target, connected, reach)
            problem = self.connect(net, connection, net_fields, checker)
            if problem is not None:
                self.remove_net(net)
                return f"{target.reference}.{target.name}: {problem}"
            connected.append(target)
        return None

    def blockers(self, net: str) -> list[str]:
        """Nets whose routed copper is within clearance of the (relaxed) copper currently held for ``net``."""
        rules = self.request.net_rules(net)
        found: set[str] = set()
        mine = self.store.of_net(net)
        for item in self.store.all_items():
            if not self.store.is_removable(item) or item.net == net:
                continue
            needed = max(rules.clearance, self.store.clearance_of(item))
            if any(own.routed and set(own.layers) & set(item.layers) and own.shape.distance(item.shape) < needed for own in mine):
                found.add(item.net)
        return sorted(found)

    def snapshot(self) -> "Snapshot":
        """The copper the session holds, for a later ``restore``."""
        return Snapshot(
            tracks={net: list(tracks) for net, tracks in self._tracks.items()},
            vias={net: list(vias) for net, vias in self._vias.items()},
        )

    def restore(self, snapshot: "Snapshot") -> None:
        """Return to the copper of a snapshot."""
        for net in sorted(set(self._tracks) | set(self._vias) | set(snapshot.tracks) | set(snapshot.vias)):
            if self.tracks(net) == snapshot.tracks.get(net, []) and self.vias(net) == snapshot.vias.get(net, []):
                continue
            self.remove_net(net)
            for track in snapshot.tracks.get(net, []):
                self.add_track(track)
            for via in snapshot.vias.get(net, []):
                self.add_via(via)

    def connect(
        self, net: str, connection: Connection, net_fields: fields.NetFields, checker: legal.SegmentChecker
    ) -> str | None:
        """Search and commit one connection; returns None on success or the reason."""
        cells = self.grid.cells
        goal_cells = sorted({node % cells for node in connection.goals})
        window = _window(self.grid, [seed.cell for seed in connection.seeds], goal_cells)
        outcome = None
        for restricted in (True, False):
            problem = self._problem(connection, net_fields, window if restricted else None)
            outcome = search.find_path(problem)
            if outcome.nodes is not None:
                break
        assert outcome is not None
        if outcome.nodes is None:
            return "search effort limit reached" if outcome.limit_reached else "no path"
        self._commit(net, outcome.nodes, connection, checker)
        return None

    ###### PRIVATE ######

    def _travel_cost_maps(self) -> numpy.ndarray:
        """Per layer the extra cost per cell of travelling there inside the plane rectangle."""
        costs = numpy.zeros((grid.LAYER_COUNT, self.grid.cells), dtype=numpy.int64)
        area = self.request.plane_area
        for layer, cost in self.request.travel_costs.items():
            index = grid.layer_index(layer)
            if area is None:
                costs[index] = cost
            else:
                costs[index][self.grid.fill(geometry.rectangle(area))] = cost
        return costs

    def _close_led_pads(self, net: str, net_fields: fields.NetFields) -> None:
        """Block the body of the net's own lead pads so that a track reaches them only through the lead."""
        for pad in self.store.of_net(net):
            if pad.key in self._leads:
                for layer in pad.layers:
                    net_fields.blocked[layer][self.store.fill(pad, 0.0)] = True

    def _reserve_leads(self) -> None:
        """Give every slim fine-pitch pad of a routed net its straight lead, which no other net may block."""
        for net in self.request.nets:
            if net.kind != router_models.NetKind.ROUTED:
                continue
            pads = [pad for pad in self.store.of_net(net.name) if pad.terminal is not None]
            if len(pads) < _MIN_PADS_TO_ROUTE:
                continue
            checker = legal.SegmentChecker(self.store, net.name)
            for pad in pads:
                axis_info = access.slim_axis(pad, self.store)
                if axis_info is None or pad.connection is None:
                    continue
                layer = pad.layers[0]
                options = access.lead_options(pad, layer, axis_info, checker, self.grid, every_length=True)
                roomy = [option for option in options if self._via_fits(checker, option.end)]
                options = roomy or options
                if not options:
                    continue
                lead = max(options, key=lambda option: _lead_rank(checker, layer, pad.connection, option, self._centre_of(pad)))
                self._leads[pad.key] = lead.end
                self.store.add_track(
                    pcb_models.TrackSpec(
                        net=net.name,
                        layer=grid.LAYER_BY_INDEX[layer],
                        start=pad.connection,
                        end=lead.end,
                        width=net.track_width,
                    ),
                    routed=False,
                )
                if lead in roomy:
                    self.store.add_via(
                        pcb_models.ViaSpec(
                            net=net.name,
                            position=lead.end,
                            drill=self.request.via_drill,
                            diameter=self.request.via_diameter + _RESERVE_SLACK,
                        ),
                        routed=False,
                        reserved=True,
                    )

    def _centre_of(self, pad: items.CopperItem) -> base_models.BoardPoint:
        """Centre of all pads of the footprint the pad belongs to."""
        assert pad.terminal is not None
        siblings = [
            other.shape.centroid
            for other in self.store.all_items()
            if other.terminal is not None and other.terminal[0] == pad.terminal[0]
        ]
        return base_models.BoardPoint(
            x=sum(point.x for point in siblings) / len(siblings), y=sum(point.y for point in siblings) / len(siblings)
        )

    def _via_fits(self, checker: legal.SegmentChecker, position: base_models.BoardPoint) -> bool:
        """Whether a via of the board's size can sit at a point on both layers without breaking a rule."""
        disc = geometry.disc(position, self.request.via_diameter)
        return all(checker.copper_ok(layer, disc) for layer in range(grid.LAYER_COUNT))

    def _connection(
        self,
        net: str,
        target: access.Terminal,
        connected: list[access.Terminal],
        reach: dict[tuple[str, str], access.AccessSet],
    ) -> Connection:
        rules = self.request.net_rules(net)
        source = reach[target.key]
        goals: set[int] = set()
        goal_prefixes: dict[int, list[base_models.BoardPoint]] = {}
        goal_directions: dict[int, int] = {}
        for terminal in connected:
            terminal_access = reach[terminal.key]
            goals.update(terminal_access.prefixes)
            goal_prefixes.update(terminal_access.prefixes)
            goal_directions.update(
                {node: (direction + _OPPOSITE) % search.DIRECTION_COUNT for node, direction in terminal_access.exits.items()}
            )
        goals.update(self._copper_nodes(net))
        return Connection(
            seeds=source.seeds,
            start_prefixes=source.prefixes,
            goals=sorted(goals),
            goal_prefixes=goal_prefixes,
            goal_directions=goal_directions,
            via_cost=constants.ROUTER_VIA_COST if rules.back_penalty else constants.ROUTER_FREE_VIA_COST,
            back_penalty=rules.back_penalty,
            back_weight=rules.back_weight,
        )

    def _copper_nodes(self, net: str) -> set[int]:
        cells = self.grid.cells
        nodes: set[int] = set()
        for track in self.tracks(net):
            layer = grid.layer_index(track.layer)
            length = geometry.track_length(track)
            count = max(1, int(math.ceil(length / self.grid.pitch)))
            for step in range(count + 1):
                fraction = step / count
                point = base_models.BoardPoint(
                    x=track.start.x + (track.end.x - track.start.x) * fraction,
                    y=track.start.y + (track.end.y - track.start.y) * fraction,
                )
                nodes.add(layer * cells + self.grid.flat(*self.grid.nearest(point)))
        for via in self.vias(net):
            cell = self.grid.flat(*self.grid.nearest(via.position))
            nodes.update({cell, cells + cell})
        return nodes

    def _problem(
        self,
        connection: Connection,
        net_fields: fields.NetFields,
        window: numpy.ndarray | None,
    ) -> search.SearchProblem:
        cells = self.grid.cells
        blocked = [flags.copy() for flags in net_fields.blocked]
        if window is not None:
            for flags in blocked:
                flags |= window
        extra = numpy.concatenate([ring.astype(numpy.uint8) * constants.ROUTER_HUG_COST for ring in net_fields.ring])
        extra = extra.astype(numpy.int64)
        extra += numpy.concatenate(net_fields.soft).astype(numpy.int64) * constants.ROUTER_SOFT_COST
        if connection.back_penalty:
            weights = numpy.ones((grid.LAYER_COUNT, 1), dtype=numpy.int64)
            weights[grid.BACK] = connection.back_weight
            extra += (self._travel_cost * weights).reshape(-1)
        if connection.extra is not None:
            extra += numpy.frombuffer(connection.extra, dtype=numpy.uint8)
        extra = numpy.minimum(extra, _MAX_EXTRA).astype(numpy.uint8)
        goal = numpy.zeros(2 * cells, dtype=numpy.uint8)
        goal_nodes = numpy.asarray(connection.goals, dtype=numpy.int64)
        goal[goal_nodes] = 1
        if connection.goal_layer is not None:
            goal[connection.goal_layer * cells : (connection.goal_layer + 1) * cells] = 1
            goal_nodes = numpy.flatnonzero(goal)
        rows, columns = numpy.divmod(goal_nodes % cells, self.grid.nx)
        return search.SearchProblem(
            columns=self.grid.nx,
            cells=cells,
            blocked=numpy.concatenate(blocked).astype(numpy.uint8).tobytes(),
            extra=extra.tobytes(),
            via_ok=net_fields.via_ok.astype(numpy.uint8).tobytes(),
            goal=goal.tobytes(),
            goal_bounds=(int(columns.min()), int(rows.min()), int(columns.max()), int(rows.max())),
            needs_via=components.needs_via_flags(self.grid, blocked, goal_nodes),
            seeds=connection.seeds,
            via_cost=connection.via_cost,
            goal_directions=connection.goal_directions,
            via_gap=self._via_gap,
            max_expansions=self.max_expansions,
        )

    def _commit(
        self, net: str, nodes: list[int], connection: Connection, checker: legal.SegmentChecker
    ) -> None:
        start_prefix = connection.start_prefixes.get(nodes[0], [])
        end_prefix = connection.goal_prefixes.get(nodes[-1], [])
        polylines, via_points = paths.split_nodes(nodes, self.grid, start_prefix, end_prefix)
        rules = self.request.net_rules(net)
        for number, polyline in enumerate(polylines):
            if number == 0 and not start_prefix and nodes[0] in connection.start_prefixes:
                polyline.points = self._with_stub(net, polyline.layer, polyline.points, checker, at_start=True)
            if number == len(polylines) - 1 and not end_prefix and nodes[-1] in connection.goal_prefixes:
                polyline.points = self._with_stub(net, polyline.layer, polyline.points, checker, at_start=False)
            if number == 0 and len(start_prefix) >= _LEAD_PREFIX:
                polyline.points = self._straightened(polyline, checker, at_start=True)
            if number == len(polylines) - 1 and len(end_prefix) >= _LEAD_PREFIX:
                polyline.points = self._straightened(polyline, checker, at_start=False)
            points = paths.simplify(polyline, checker)
            for first, second in zip(points, points[1:], strict=False):
                self.add_track(
                    pcb_models.TrackSpec(
                        net=net,
                        layer=grid.LAYER_BY_INDEX[polyline.layer],
                        start=first,
                        end=second,
                        width=rules.track_width,
                    )
                )
        for position in via_points:
            self.add_via(
                pcb_models.ViaSpec(
                    net=net,
                    position=position,
                    drill=self.request.via_drill,
                    diameter=self.request.via_diameter,
                )
            )

    @staticmethod
    def _straightened(
        polyline: paths.Polyline, checker: legal.SegmentChecker, *, at_start: bool
    ) -> list[base_models.BoardPoint]:
        """The polyline with the jog after its pad lead removed (the lead is the first two points)."""
        points = polyline.points if at_start else polyline.points[::-1]
        tail = paths.straighten_lead(points[1:], points[0], polyline.layer, checker)
        result = [points[0], *tail]
        return result if at_start else result[::-1]

    def _with_stub(
        self,
        net: str,
        layer: int,
        points: list[base_models.BoardPoint],
        checker: legal.SegmentChecker,
        *,
        at_start: bool,
    ) -> list[base_models.BoardPoint]:
        end = points[0] if at_start else points[-1]
        neighbour = (points[1] if len(points) > 1 else None) if at_start else (points[-2] if len(points) > 1 else None)
        point = shapely.geometry.Point(end.x, end.y)
        for pad in self.store.of_net(net):
            if pad.terminal is None or layer not in pad.layers or pad.connection is None:
                continue
            if pad.shape.buffer(_CONTAIN_TOLERANCE).contains(point) and paths.stub_ok(
                layer, pad, pad.connection, end, neighbour, checker
            ):
                return [pad.connection, *points] if at_start else [*points, pad.connection]
        return points

    def add_track(self, track: pcb_models.TrackSpec) -> None:
        """Record a routed track under its net and add it to the item store as routed copper.

        A track the net already has (the same stretch on the same layer) is not added again.
        """
        ends = (track.start, track.end)
        for other in self.tracks(track.net):
            if other.layer == track.layer and (other.start, other.end) in (ends, ends[::-1]):
                return
        self._tracks.setdefault(track.net, []).append(track)
        self._routed.setdefault(track.net, []).append(self.store.add_track(track, routed=True))

    def add_via(self, via: pcb_models.ViaSpec) -> None:
        """Record a routed via under its net and add it to the item store as routed copper."""
        self._vias.setdefault(via.net, []).append(via)
        self._routed.setdefault(via.net, []).append(self.store.add_via(via, routed=True))


###### HELPERS ######


def _lead_rank(
    checker: legal.SegmentChecker,
    layer: int,
    start: base_models.BoardPoint,
    lead: access.Lead,
    centre: base_models.BoardPoint,
) -> tuple[bool, int, float]:
    """Sort key of a lead: leaving the footprint first, then the more open end, then the shorter lead."""
    outward = math.hypot(lead.end.x - centre.x, lead.end.y - centre.y) > math.hypot(start.x - centre.x, start.y - centre.y)
    return (outward, _open_length(checker, layer, start, lead), -math.hypot(lead.end.x - start.x, lead.end.y - start.y))


def _open_length(
    checker: legal.SegmentChecker, layer: int, start: base_models.BoardPoint, lead: access.Lead
) -> int:
    """How many of the probe lengths a straight track continuing the lead can reach without a violation."""
    span = math.hypot(lead.end.x - start.x, lead.end.y - start.y)
    ux, uy = (lead.end.x - start.x) / span, (lead.end.y - start.y) / span
    count = 0
    for length in _PROBE_LENGTHS:
        probe = base_models.BoardPoint(x=lead.end.x + ux * length, y=lead.end.y + uy * length)
        if not checker.segment_ok(layer, lead.end, probe):
            break
        count += 1
    return count


def _first_pair(terminals: list[access.Terminal]) -> tuple[list[access.Terminal], list[access.Terminal]]:
    best = min(
        ((first, second) for first in range(len(terminals)) for second in range(first + 1, len(terminals))),
        key=lambda pair: _separation(terminals[pair[0]], terminals[pair[1]]),
    )
    connected = [terminals[best[0]]]
    remaining = [terminal for number, terminal in enumerate(terminals) if number != best[0]]
    return connected, remaining


def _nearest(connected: list[access.Terminal], remaining: list[access.Terminal]) -> access.Terminal:
    return min(
        remaining,
        key=lambda candidate: min(_separation(candidate, other) for other in connected),
    )


def _separation(first: access.Terminal, second: access.Terminal) -> float:
    return math.hypot(first.centre.x - second.centre.x, first.centre.y - second.centre.y)


def _window(cell_grid: grid.Grid, seed_cells: list[int], goal_cells: list[int]) -> numpy.ndarray:
    cells = numpy.asarray([*seed_cells, *goal_cells], dtype=numpy.int64)
    rows, columns = numpy.divmod(cells, cell_grid.nx)
    margin = int(math.ceil(constants.ROUTER_WINDOW_MARGIN / cell_grid.pitch))
    low = cell_grid.point(cell_grid.flat(max(int(columns.min()) - margin, 0), max(int(rows.min()) - margin, 0)))
    high = cell_grid.point(
        cell_grid.flat(min(int(columns.max()) + margin, cell_grid.nx - 1), min(int(rows.max()) + margin, cell_grid.ny - 1))
    )
    return cell_grid.window_mask(low, high)
