"""The M2 screws, heat-set inserts and insert holes of the LED boards and of the driver board, measured on the meshes.

Each fastener comes from the layout (where it should be); every distance is measured between the exported solids.
"""

import collections

from lit_card_tray import constants, models
from lit_card_tray.mechanical import fit_assembly, fit_results, solids
from lit_card_tray.mechanical import models as mech_models

MIN_ENGAGEMENT: float = constants.SCREW_DIAMETER
"""Smallest length of the screw thread inside the heat-set insert: one screw diameter."""

MIN_HOLE_WALL: float = 1.2
"""Smallest plastic wall between an LED board insert hole and a cavity beside it."""

MIN_HEAD_RAIL_CLEARANCE: float = 0.4
"""Smallest distance from a screw head to the rails."""

_RADIAL: str = "radial gap"
_IN_HOLE: str = "insert in hole"
_OVERLAP: str = "insert overlap"
_ENGAGEMENT: str = "engagement"
_TIP: str = "tip to hole end"
_RAIL: str = "head to rails"
_HEAD: str = "head to target"
_WALL: str = "wall"
"""Keys of the series of distances measured on each fastener."""

_WINDOW_MARGIN: float = 1.0
"""How far beyond the hole radius the solids around a fastener are cut out."""

_POSITION_TOLERANCE: float = 0.01
"""Largest distance between the axis of a screw in the mesh and its position in the layout."""

_END_PROBE: float = 0.5
"""How far beyond the nominal end of a hole the material around it is looked for."""

_SIDE_PROBE: float = 0.2
"""How far beyond the wall of a hole the ray that finds its exit face is placed (inside the plastic around it)."""

_AXIS_DIRECTIONS: dict[int, solids.Vector] = {0: solids.PLUS_X, 2: solids.PLUS_Z}
"""Unit direction along the axis of a fastener, by axis index."""

_WALL_FRACTIONS: tuple[float, ...] = (0.1, 0.3, 0.5, 0.7, 0.9)
"""Positions along the length of an insert hole, as fractions of it, at which the plastic around it is measured (a
hole through a lug and the compartment wall is surrounded by different plastic along its length)."""

_RAY_OFFSET: float = 0.0137
"""Sideways offset of the rays that measure a wall, so that they do not lie in the plane of a wall of the model."""



def measure(
    assembly: fit_assembly.Assembly,
    label: str,
    fasteners: list[models.Fastener],
    parts_of: mech_models.FastenerParts,
) -> mech_models.Findings:
    """Screw checks for one group of fasteners that share a board and the part names of screws and inserts."""
    series: dict[str, list[mech_models.Labelled]] = collections.defaultdict(list)
    misplaced: list[str] = []
    for index, fastener in enumerate(fasteners):
        name = f"screw {index + 1}"
        values = _measure_one(assembly, fastener, parts_of)
        if values is None:
            misplaced.append(name)
            continue
        for key, value in values.items():
            series[key].append(mech_models.Labelled(label=name, value=value))
    clearance = (constants.MOUNT_HOLE_DIAMETER - constants.SCREW_DIAMETER) / 2
    checks = [
        fit_results.check(
            f"{label}: every screw and insert is at its layout position",
            not misplaced,
            f"{len(fasteners)} fasteners, not found within {_POSITION_TOLERANCE} of the layout: {', '.join(misplaced) or 'none'}",
        ),
        fit_results.all_equal(f"{label}: radial gap between the screw shaft and the board hole", series[_RADIAL], clearance),
        fit_results.all_equal(f"{label}: insert against the wall of its hole (distance)", series[_IN_HOLE], 0.0),
        fit_results.all_equal(
            f"{label}: insert and body overlap volume", series[_OVERLAP], 0.0, constants.INTERFERENCE_TOLERANCE_MM3
        ),
        fit_results.smallest_at_least(f"{label}: screw thread engaged in the insert", series[_ENGAGEMENT], MIN_ENGAGEMENT),
        fit_results.all_equal(f"{label}: screw tip to the end of the hole", series[_TIP], _expected_tip(fasteners)),
        fit_results.smallest_at_least(f"{label}: screw head to the rails", series[_RAIL], MIN_HEAD_RAIL_CLEARANCE),
    ]
    if series[_HEAD]:
        checks.append(
            fit_results.all_equal(f"{label}: screw head to {parts_of.head_target_label}", series[_HEAD], parts_of.head_clearance)
        )
    if series[_WALL]:
        checks.append(fit_results.smallest_at_least(f"{label}: plastic wall around the insert hole", series[_WALL], MIN_HOLE_WALL))
    return mech_models.Findings(checks=checks)


def screw_heads(
    assembly: fit_assembly.Assembly, fasteners: list[models.Fastener], parts_of: mech_models.FastenerParts
) -> list[solids.Solid]:
    """The head of each fastener's screw as found in the mesh (fasteners whose screw is missing are left out)."""
    heads: list[solids.Solid] = []
    for fastener in fasteners:
        screw = _nearest(assembly.pieces_of(parts_of.screws), fastener.shaft)
        if screw is not None:
            heads.append(_along(screw, fastener.head))
    return heads


###### PRIVATE ######


def _measure_one(
    assembly: fit_assembly.Assembly, fastener: models.Fastener, parts_of: mech_models.FastenerParts
) -> dict[str, float] | None:
    """The distances of one fastener, or None when its screw or insert is not at the layout position."""
    screw = _nearest(assembly.pieces_of(parts_of.screws), fastener.shaft)
    insert = _nearest(assembly.pieces_of(parts_of.inserts), fastener.insert)
    if screw is None or insert is None:
        return None
    body = assembly.whole_body()
    shaft = _along(screw, fastener.shaft)
    head = _along(screw, fastener.head)
    values = {
        _RADIAL: solids.min_gap(shaft, _around(assembly.solid(parts_of.board), fastener.hole, limited=False)),
        _IN_HOLE: solids.min_gap(insert, _around(body, fastener.hole)),
        _OVERLAP: solids.overlap_volume(insert, body),
        _ENGAGEMENT: _engaged_length(shaft, insert, fastener),
        _TIP: _tip_clearance(shaft, body, fastener),
        _RAIL: solids.min_gap(head, assembly.rails()),
    }
    if parts_of.head_target:
        values[_HEAD] = solids.min_gap(head, assembly.union(parts_of.head_target))
    values[_WALL] = _hole_wall(body, fastener)
    return values


def _axis_index(cylinder: models.Cylinder) -> int:
    return 0 if cylinder.axis == models.Axis.ALONG_ROW else 2


def _across(cylinder: models.Cylinder) -> tuple[tuple[int, float], tuple[int, float]]:
    """The two axes across the cylinder with the coordinate of its axis line on each."""
    spans = (cylinder.x_span, cylinder.y_span, cylinder.z_span)
    axis = _axis_index(cylinder)
    return tuple((index, spans[index].start) for index in range(3) if index != axis)  # pyright: ignore[reportReturnType]


def _ranges(cylinder: models.Cylinder, half: float) -> list[solids.Range | None]:
    """Ranges of a window around the cylinder's axis, ``half`` wide across and unbounded along the axis."""
    ranges: list[solids.Range | None] = [None, None, None]
    for index, centre in _across(cylinder):
        ranges[index] = (centre - half, centre + half)
    return ranges


def _around(solid: solids.Solid, hole: models.Cylinder, limited: bool = True) -> solids.Solid:
    """The part of ``solid`` within the hole's neighbourhood, over the hole's length along its axis if ``limited``."""
    ranges = _ranges(hole, hole.radius + _WINDOW_MARGIN)
    if limited:
        ranges[_axis_index(hole)] = (hole.axis_span.start, hole.axis_span.end)
    return solids.clip(solid, x_range=ranges[0], y_range=ranges[1], z_range=ranges[2])


def _along(solid: solids.Solid, part: models.Cylinder) -> solids.Solid:
    """The part of ``solid`` within the axial extent of a layout part (shaft or head)."""
    ranges = _ranges(part, part.radius + _WINDOW_MARGIN)
    axis_span = part.axis_span
    ranges[_axis_index(part)] = (axis_span.start, axis_span.end)
    return solids.clip(solid, x_range=ranges[0], y_range=ranges[1], z_range=ranges[2])


def _nearest(pieces: list[solids.Solid], part: models.Cylinder) -> solids.Solid | None:
    """The piece whose axis lies within the position tolerance of the layout axis, or None."""
    for piece in pieces:
        centre = solids.center(piece)
        if all(abs(centre[index] - coordinate) <= _POSITION_TOLERANCE for index, coordinate in _across(part)):
            return piece
    return None


def _engaged_length(shaft: solids.Solid, insert: solids.Solid, fastener: models.Fastener) -> float:
    shared = solids.intersection(shaft, solids.hull(insert))
    if solids.is_empty(shared):
        return 0.0
    extent = solids.bounds(shared)
    axis = _axis_index(fastener.shaft)
    return extent.high[axis] - extent.low[axis]


def _tip_clearance(shaft: solids.Solid, body: solids.Solid, fastener: models.Fastener) -> float:
    """Distance along the axis from the tip of the screw to the end of the hole.

    A blind hole is found by a ray along the axis. When that ray passes the nominal end of the hole, the hole goes
    through, and a ray in the material beside the hole, starting at the tip, gives the face the hole exits from.
    """
    axis = _axis_index(fastener.shaft)
    extent = solids.bounds(shaft)
    tip = extent.high[axis]
    centre = solids.center(shaft)
    along = (centre[0], centre[1], centre[2])
    start = [along[0], along[1], along[2]]
    start[axis] = tip
    blind = solids.first_distance(body, (start[0], start[1], start[2]), _AXIS_DIRECTIONS[axis])
    if blind is not None and blind <= fastener.hole.axis_span.end - tip + _END_PROBE:
        return blind
    side = _across(fastener.hole)[0][0]
    start[side] += fastener.hole.radius + _SIDE_PROBE
    exit_distance = solids.first_distance(body, (start[0], start[1], start[2]), _AXIS_DIRECTIONS[axis])
    if exit_distance is None:
        raise ValueError("no plastic beside the hole at the screw tip")
    return exit_distance


def _expected_tip(fasteners: list[models.Fastener]) -> float:
    first = fasteners[0]
    return first.hole.axis_span.end - first.shaft.axis_span.end


def _hole_wall(body: solids.Solid, fastener: models.Fastener) -> float:
    """Smallest thickness of the plastic around the hole along the four directions across its axis, at several positions
    along its length: the distance between the entry into the material at the hole wall and the exit into the next opening."""
    hole = fastener.hole
    axis = _axis_index(hole)
    (first, _), (second, _) = _across(hole)
    thicknesses: list[float] = []
    for fraction in _WALL_FRACTIONS:
        centre = [hole.x_span.start, hole.y_span.start, hole.z_span.start]
        centre[axis] = hole.axis_span.start + fraction * hole.axis_span.length
        for index, other, sign in ((first, second, 1.0), (first, second, -1.0), (second, first, 1.0), (second, first, -1.0)):
            start = [centre[0], centre[1], centre[2]]
            start[other] += _RAY_OFFSET
            direction = [0.0, 0.0, 0.0]
            direction[index] = sign
            distances = solids.ray_distances(body, (start[0], start[1], start[2]), (direction[0], direction[1], direction[2]))
            if len(distances) >= 2:
                thicknesses.append(distances[1] - distances[0])
    if not thicknesses:
        raise ValueError("no plastic wall found around the hole")
    return min(thicknesses)
