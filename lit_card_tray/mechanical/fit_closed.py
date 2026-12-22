"""Nothing is visible from above: the decks are closed over the driver board and the front block, and the plan view
between them shows only walls, divider tops and slot openings.

Vertical rays are cast from just above the wall top, down through the meshes of the assembly.
"""

import manifold3d
import numpy
import numpy.typing as npt

from lit_card_tray import constants, models
from lit_card_tray.layout import floor, joints, profile
from lit_card_tray.mechanical import fit_assembly, fit_results, parts, solids
from lit_card_tray.mechanical import models as mech_models

GRID_STEP: float = 1.0
"""Spacing of the vertical rays over the plan view."""

DECK_STEP: float = 0.25
"""Spacing of the vertical rays over the decks (the largest hole they can miss is smaller than this in both directions)."""

SLICE_DEPTHS: tuple[float, ...] = (0.01, 0.5, 1.0)
"""Depths below the wall top at which the opaque body is sliced and compared with the layout's plan."""

MAX_MISSING_AREA: float = 0.05
"""Largest area (mm^2) of the layout's solid plan that the section of the body may leave uncovered. Measured on the
present design: 0.010 (the meshes carry 32-bit coordinates). The smallest defect to find is a slit 0.6 wide (36 mm^2)."""

MAX_EXTRA_AREA: float = 0.05
"""Largest area (mm^2) of the section that may lie outside the layout's solid plan. Measured: 0.005."""

FINE_STEP: float = 0.02
"""Spacing of the rays along a row used to measure the slot openings."""

_RAY_START_HEIGHT: float = 1.0
"""How far above the wall top the rays start."""

_RAY_END_Z: float = -1.0
"""Z at which the rays end (below the box floor top)."""

_DECK_TOLERANCE: float = 1.0e-3
"""Largest difference between the height a ray hits and the deck height."""

_EDGE_MARGIN: float = 0.05
"""Grid points this close to the edge of an expected opening are not classified."""

_OPENING_ROWS: tuple[float, ...] = (-25.0, 0.0, 25.0)
"""Rows (Y) along which the slot openings are measured."""

_OPENING_MARGIN_SHARE: float = 0.25
"""Share of a divider's top width, on each side of a slot opening, over which the openings are measured."""

_OPENING_TOLERANCE: float = 0.03
"""Largest difference between a measured slot opening and the layout's (the ray spacing is 0.02)."""

_MISS: float = -numpy.inf
"""Height recorded for a ray that hits nothing."""


def measure(assembly: fit_assembly.Assembly) -> mech_models.Findings:
    """Decks closed over the driver board, the compartment, the hollow and the front block; plan view between them."""
    bodies = [assembly.body(piece) for piece in parts.pieces()]
    others = [
        assembly.solid(item.name)
        for item in assembly.items
        if item.kind
        not in (mech_models.PartKind.BOX, mech_models.PartKind.LID, mech_models.PartKind.CARD, mech_models.PartKind.BODY)
    ]
    checks = _section_checks(bodies)
    checks += [_deck_check(name, region, bodies, others) for name, region in _deck_regions()]
    checks += _plan_view_checks(bodies)
    return mech_models.Findings(checks=checks)


def highest_surface(solid_list: list[solids.Solid], points: npt.NDArray[numpy.float64]) -> npt.NDArray[numpy.float64]:
    """For each (X, Y) point, the Z of the highest surface of any of the solids that a vertical ray meets (-inf: none)."""
    start = constants.WALL_TOP_Z + _RAY_START_HEIGHT
    heights = numpy.full(len(points), _MISS, dtype=numpy.float64)
    for solid in solid_list:
        extent = solids.bounds(solid)
        inside = (
            (points[:, 0] >= extent.low[0])
            & (points[:, 0] <= extent.high[0])
            & (points[:, 1] >= extent.low[1])
            & (points[:, 1] <= extent.high[1])
        )
        for index in numpy.where(inside)[0]:
            hit = solids.top_hit(solid, float(points[index, 0]), float(points[index, 1]), start, _RAY_END_Z)
            if hit is not None and hit > heights[index]:
                heights[index] = hit
    return heights


def grid(x_range: solids.Range, y_range: solids.Range, step: float = GRID_STEP) -> npt.NDArray[numpy.float64]:
    """Points of a regular grid over the region, offset by half a step from its edges."""
    xs = numpy.arange(x_range[0] + step / 2, x_range[1], step)
    ys = numpy.arange(y_range[0] + step / 2, y_range[1], step)
    return numpy.array([(x_value, y_value) for x_value in xs for y_value in ys], dtype=numpy.float64)


def slot_openings() -> list[solids.Range]:
    """The X interval of each slot opening in the plane of the wall tops, from the layout."""
    top = constants.WALL_TOP_Z
    return [
        (profile.divider_front_x(slot.index, top), profile.divider_front_x(slot.index, top) + profile.slot_floor_length())
        for slot in profile.slots()
    ]


###### PRIVATE ######


def _deck_regions() -> list[tuple[str, mech_models.Region]]:
    """Plan regions of the two decks at the wall top: from the back plane to the first slot opening, and from the last
    slot opening to the front plane, over the whole width of the tray."""
    top = constants.WALL_TOP_Z
    back = models.Span(start=constants.TRAY_START_X, end=profile.divider_front_x(0, top))
    return [
        ("back deck", _region(back, floor.half_width())),
        ("front deck", _region(profile.front_block_deck_span(), floor.half_width())),
    ]


def _section_checks(bodies: list[solids.Solid]) -> list[mech_models.CheckResult]:
    """Slice the opaque body just below the wall top and compare the section with what the layout says is solid there:
    the whole plan of the tray, less the 24 slot openings and less the gap of the glued joint. Plastic missing from the
    expected shape (a hole or slit) and plastic beyond it (an extra block) are reported separately."""
    body = solids.union(bodies)
    results: list[mech_models.CheckResult] = []
    for depth in SLICE_DEPTHS:
        row_z = constants.WALL_TOP_Z - depth
        section = body.slice(row_z)
        expected = _expected_section(row_z)
        missing = float((expected - section).area())
        extra = float((section - expected).area())
        label = f"section {depth:g} mm below the wall top against the layout's plan (whole tray less slot openings and joint gap)"
        results.append(fit_results.at_most(f"{label}: missing area", missing, MAX_MISSING_AREA))
        results.append(fit_results.at_most(f"{label}: extra area", extra, MAX_EXTRA_AREA))
    return results


def _expected_section(row_z: float) -> manifold3d.CrossSection:
    """The plan of the solid body at ``row_z`` according to the layout."""
    half = floor.half_width()
    plan = _rectangle(constants.TRAY_START_X, constants.TRAY_END_X, -half, half)
    inner = floor.inner_half_width()
    openings = [
        _rectangle(profile.divider_front_x(index, row_z), profile.divider_back_x(index + 1, row_z), -inner, inner)
        for index in range(constants.SLOTS_PER_ROW)
    ]
    front, back = (
        [(point.x, point.y) for point in joints.split_boundary(piece, row_z)] for piece in (models.PieceId.FRONT, models.PieceId.BACK)
    )
    gap = manifold3d.CrossSection([[*front, *reversed(back)]])
    cut = manifold3d.CrossSection.batch_boolean([*openings, gap], manifold3d.OpType.Add)
    return plan - cut


def _rectangle(x_start: float, x_end: float, y_start: float, y_end: float) -> manifold3d.CrossSection:
    return manifold3d.CrossSection([[(x_start, y_start), (x_end, y_start), (x_end, y_end), (x_start, y_end)]])


def _region(x_span: models.Span, half_width: float) -> mech_models.Region:
    return mech_models.Region(low=(x_span.start, -half_width, 0.0), high=(x_span.end, half_width, 0.0))


def _deck_check(name: str, region: mech_models.Region, bodies: list[solids.Solid], others: list[solids.Solid]) -> mech_models.CheckResult:
    points = grid((region.low[0], region.high[0]), (region.low[1], region.high[1]), DECK_STEP)
    body_top = highest_surface(bodies, points)
    other_top = highest_surface(others, points)
    closed = numpy.abs(body_top - constants.WALL_TOP_Z) <= _DECK_TOLERANCE
    hidden = other_top < body_top
    bad = int((~(closed & hidden)).sum())
    return fit_results.check(
        f"closed from above over the {name}",
        bad == 0,
        f"{len(points)} vertical rays at {DECK_STEP} mm, {bad} do not hit the opaque body at Z {constants.WALL_TOP_Z:.1f} "
        f"before anything else (highest part under the deck: Z {float(other_top[other_top > _MISS].max()) if (other_top > _MISS).any() else float('nan'):.2f})",
    )


def _plan_view_checks(bodies: list[solids.Solid]) -> list[mech_models.CheckResult]:
    openings = slot_openings()
    joint = _joint_span()
    back_end = profile.divider_front_x(0, constants.WALL_TOP_Z)
    front_start = profile.front_block_deck_span().start
    x_range = (back_end, front_start)
    points = grid(x_range, (-floor.half_width(), floor.half_width()))
    heights = highest_surface(bodies, points)
    open_now = numpy.abs(heights - constants.WALL_TOP_Z) > _DECK_TOLERANCE
    inner = floor.inner_half_width()
    wrong = 0
    unclear = 0
    for point, is_open in zip(points, open_now, strict=True):
        expected = _expected_state(float(point[0]), float(point[1]), openings, inner, joint)
        if expected is None:
            unclear += 1
        elif expected != bool(is_open):
            wrong += 1
    lengths = _measured_openings(bodies, openings)
    return [
        fit_results.check(
            "plan view between the decks (1 mm sample of vertical rays) shows only side walls, divider tops and slot openings",
            wrong == 0,
            f"{len(points)} rays at {GRID_STEP:.0f} mm over X {x_range[0]:.1f} to {x_range[1]:.1f}: {wrong} differ from the layout "
            f"(open where a wall or divider top is expected, or closed where a slot opening is), {unclear} on an edge not classified",
        ),
        fit_results.all_equal(
            f"slot openings in the plane of the wall tops: {len(lengths)} slots, length along X",
            lengths,
            profile.slot_floor_length(),
            _OPENING_TOLERANCE,
        ),
    ]


def _joint_span(row_z: float = constants.WALL_TOP_Z) -> solids.Range:
    """X interval at the height ``row_z`` in which the glued joint between the body pieces (a gap of ``JOINT_GAP`` around the
    key) shows in the side walls."""
    xs = [
        point.x
        for piece in parts.pieces()
        for point in joints.split_boundary(piece, row_z)
    ]
    return (min(xs) - constants.JOINT_GAP, max(xs) + constants.JOINT_GAP)


def _expected_state(
    position_x: float, position_y: float, openings: list[solids.Range], inner: float, joint: solids.Range
) -> bool | None:
    """Whether the layout expects the ray to see an opening (True), a closed top (False), or too near an edge or to
    the joint line in a side wall (None)."""
    if abs(abs(position_y) - inner) < _EDGE_MARGIN:
        return None
    if abs(position_y) > inner and joint[0] <= position_x <= joint[1]:
        return None
    for start, end in openings:
        if min(abs(position_x - start), abs(position_x - end)) < _EDGE_MARGIN:
            return None
        if start < position_x < end:
            return abs(position_y) < inner
    return False


def _measured_openings(bodies: list[solids.Solid], openings: list[solids.Range]) -> list[mech_models.Labelled]:
    """Length along X of each opening, from rays every ``FINE_STEP`` along the rows ``_OPENING_ROWS``; the worst row counts."""
    lengths: list[mech_models.Labelled] = []
    margin = profile.divider_thickness()
    for index, (start, end) in enumerate(openings):
        worst: float | None = None
        for row in _OPENING_ROWS:
            xs = numpy.arange(start - margin * _OPENING_MARGIN_SHARE, end + margin * _OPENING_MARGIN_SHARE, FINE_STEP)
            points = numpy.column_stack([xs, numpy.full(len(xs), row)])
            heights = highest_surface(bodies, points)
            opened = numpy.abs(heights - constants.WALL_TOP_Z) > _DECK_TOLERANCE
            length = float(opened.sum()) * FINE_STEP
            if worst is None or abs(length - profile.slot_floor_length()) >= abs(worst - profile.slot_floor_length()):
                worst = length
        lengths.append(mech_models.Labelled(label=f"slot {index}", value=worst if worst is not None else 0.0))
    return lengths
