"""A* search over both copper layers with orthogonal and 45 degree moves, bend costs and via transitions."""

import collections.abc
import heapq

import pydantic

from lit_card_tray import constants

DIRECTION_COUNT = 8
"""Number of grid directions."""
_TURN_MASK = 7
_FREE_DIRECTION = 8
"""Direction code of a state that has no incoming direction (a seed or the cell after a via)."""
_NODE_BITS = 25
_HEURISTIC_BITS = 17
_NODE_MASK = (1 << _NODE_BITS) - 1
_INFINITY = 1 << 60
_PERCENT = 100
_STEP_DX = (1, 1, 0, -1, -1, -1, 0, 1)
_STEP_DY = (0, 1, 1, 1, 0, -1, -1, -1)
_ORTHOGONAL_DIRECTIONS = (0, 2, 4, 6)
_RIGHT_ANGLE = 2
"""A quarter turn in direction codes."""


class Seed(pydantic.BaseModel):
    """A start cell of a search."""

    layer: int
    cell: int
    cost: int
    direction: int = _FREE_DIRECTION
    """0 east, 1 north-east, ... 7 south-east, counter-clockwise; 8 for none."""


class SearchProblem(pydantic.BaseModel):
    """One connection to find. All maps are flat over ``layer * cells + cell``."""

    columns: int
    cells: int
    blocked: bytes
    extra: bytes
    via_ok: bytes
    """Flat over one layer."""
    goal: bytes
    goal_bounds: tuple[int, int, int, int]
    """First column, first row, last column, last row enclosing every goal cell."""
    needs_via: bytes
    """Per node: 1 when the node's region holds no goal of its layer, so a path needs a via."""
    seeds: list[Seed]
    via_cost: int
    goal_directions: dict[int, int] = {}
    """Goal nodes that are the end of a pad lead, with the direction the lead continues in; a path may reach
    such a node only heading within 90 degrees of it (a sharper turn would be an acute angle)."""
    via_gap: int = 0
    """Minimum number of steps between two vias of one path (their drills need a minimum spacing)."""
    weight_percent: int = constants.ROUTER_HEURISTIC_PERCENT
    max_expansions: int = constants.ROUTER_MAX_EXPANSIONS


class SearchOutcome(pydantic.BaseModel):
    """Result of a search."""

    nodes: list[int] | None
    """Path from a seed to a goal as ``layer * cells + cell`` values, or None."""
    cost: int
    expansions: int
    limit_reached: bool


def find_path(problem: SearchProblem) -> SearchOutcome:
    """Cheapest path from any seed to any goal cell, or None when there is none within the effort limit."""
    columns = problem.columns
    cells = problem.cells
    blocked = problem.blocked
    extra = problem.extra
    via_ok = problem.via_ok
    goal = problem.goal
    deltas = [_STEP_DY[direction_index] * columns + _STEP_DX[direction_index] for direction_index in range(DIRECTION_COUNT)]
    steps = _step_costs()
    via_cost = problem.via_cost
    restricted = problem.goal_directions
    via_gap = problem.via_gap
    bend = constants.ROUTER_BEND_COST
    estimate = _estimator(problem)
    best: dict[int, int] = {}
    heading: dict[int, int] = {}
    parent: dict[int, int] = {}
    since_via: dict[int, int] = {}
    heap = _seed_heap(problem, estimate, best, heading, parent)
    closed = bytearray(2 * cells)
    expansions = 0
    while heap:
        node = heapq.heappop(heap) & _NODE_MASK
        if closed[node]:
            continue
        closed[node] = 1
        if goal[node]:
            return SearchOutcome(nodes=_trace(parent, node), cost=best[node], expansions=expansions, limit_reached=False)
        expansions += 1
        if expansions > problem.max_expansions:
            return SearchOutcome(nodes=None, cost=0, expansions=expansions, limit_reached=True)
        cost = best[node]
        direction = heading[node]
        if direction == _FREE_DIRECTION:
            moves = range(DIRECTION_COUNT)
        else:
            moves = (direction, (direction + 1) & _TURN_MASK, (direction - 1) & _TURN_MASK)
            if parent[node] == -1:
                moves += ((direction + 2) & _TURN_MASK, (direction - 2) & _TURN_MASK)
        for move in moves:
            target = node + deltas[move]
            if blocked[target] or closed[target]:
                continue
            if target in restricted and _turn_gap(move, restricted[target]) > _RIGHT_ANGLE:
                continue
            new_cost = cost + steps[move] + extra[target]
            if direction != _FREE_DIRECTION and move != direction:
                new_cost += bend
            if new_cost >= best.get(target, _INFINITY):
                continue
            best[target] = new_cost
            heading[target] = move
            parent[target] = node
            since_via[target] = since_via.get(node, via_gap) + 1
            heapq.heappush(heap, _key(new_cost, estimate(target), target))
        cell = node % cells
        if via_ok[cell] and since_via.get(node, via_gap) >= via_gap:
            target = node + cells if node < cells else cell
            new_cost = cost + via_cost
            if not closed[target] and new_cost < best.get(target, _INFINITY):
                best[target] = new_cost
                heading[target] = _FREE_DIRECTION
                parent[target] = node
                since_via[target] = 0
                heapq.heappush(heap, _key(new_cost, estimate(target), target))
    return SearchOutcome(nodes=None, cost=0, expansions=expansions, limit_reached=False)


###### PRIVATE ######


def _estimator(problem: SearchProblem) -> collections.abc.Callable[[int], int]:
    """The search's estimate of the remaining cost from a node: distance to the goal box plus the via cost still due."""
    columns = problem.columns
    cells = problem.cells
    first_column, first_row, last_column, last_row = problem.goal_bounds
    weight = problem.weight_percent
    needs_via = problem.needs_via
    via_cost = problem.via_cost
    ortho = constants.ROUTER_STEP_ORTHOGONAL_COST
    saving = 2 * ortho - constants.ROUTER_STEP_DIAGONAL_COST

    def estimate(node: int) -> int:
        cell = node % cells
        row, column = divmod(cell, columns)
        dx = max(first_column - column, column - last_column, 0)
        dy = max(first_row - row, row - last_row, 0)
        return ((ortho * (dx + dy) - saving * min(dx, dy)) * weight) // _PERCENT + via_cost * needs_via[node]

    return estimate


def _seed_heap(
    problem: SearchProblem,
    estimate: collections.abc.Callable[[int], int],
    best: dict[int, int],
    heading: dict[int, int],
    parent: dict[int, int],
) -> list[int]:
    """Record the usable seeds in ``best``, ``heading`` and ``parent`` and return the heap that holds them."""
    heap: list[int] = []
    for seed in problem.seeds:
        node = seed.layer * problem.cells + seed.cell
        if problem.blocked[node] or seed.cost >= best.get(node, _INFINITY):
            continue
        best[node] = seed.cost
        heading[node] = seed.direction
        parent[node] = -1
        heapq.heappush(heap, _key(seed.cost, estimate(node), node))
    return heap


def _step_costs() -> list[int]:
    ortho = constants.ROUTER_STEP_ORTHOGONAL_COST
    diagonal = constants.ROUTER_STEP_DIAGONAL_COST
    return [ortho if move in _ORTHOGONAL_DIRECTIONS else diagonal for move in range(DIRECTION_COUNT)]


def _turn_gap(first: int, second: int) -> int:
    gap = abs(first - second) & _TURN_MASK
    return min(gap, DIRECTION_COUNT - gap)


def _key(cost: int, estimate: int, node: int) -> int:
    return (((cost + estimate) << _HEURISTIC_BITS) | min(estimate, (1 << _HEURISTIC_BITS) - 1)) << _NODE_BITS | node


def _trace(parent: dict[int, int], node: int) -> list[int]:
    nodes: list[int] = []
    while node != -1:
        nodes.append(node)
        node = parent[node]
    nodes.reverse()
    return nodes
