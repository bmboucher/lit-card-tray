"""The openings that the wires and the soldering iron go through: the wire window in the compartment wall and the
two rail gaps in the tray, measured on the meshes.

Each edge is found with rays along Y from the pad or wire it concerns, so a window or gap that has moved in the
mesh moves the margins; no margin is computed from a layout constant.
"""

from lit_card_tray import constants, models
from lit_card_tray.layout import compartment, frames, rim
from lit_card_tray.mechanical import fit_assembly, fit_results, parts, solids
from lit_card_tray.mechanical import models as mech_models

MIN_WIRE_SIDE_MARGIN: float = 0.5
"""Smallest distance from the outermost wire to either edge of the wire window or of a rail gap (about the radius of a
wire, 0.4, plus a tenth: wires are bent by hand and leave the pad at a small angle). The drawn wires have 1.21."""

MIN_WIRE_ROOF_MARGIN: float = 0.5
"""Smallest distance from the top of a wire to the roof of the wire window (the drawn wires have 2.75)."""

IRON_MARGIN: float = 1.0
"""Assumption: distance by which the outline of a pad is grown at each side to give a fine soldering iron tip, held
upright, room from below."""

MIN_PAD_EDGE_MARGIN: float = 0.0
"""Smallest distance from a pad to the edge of the opening it lies in. Zero: those lines only show that the pad lies
inside the opening; the margin that matters is that of the wires, in the wire-fit lines (the J4 holes have 0.76, the LED board pads 0.66)."""

WIRE_ROOF_MEASUREMENT: str = "wire window: smallest distance from the top of a wire to the roof of the window"
"""Name of the measurement of that distance, which the support notes quote."""

_EDGE_INSET: float = 0.05
"""Inset from the faces of a pad or an opening at which its edges are probed."""

_GAP_SAMPLE_STEP: float = 0.25
"""Spacing of the vertical rays that check that a rail gap is open down to the box floor."""

_X_STEP: float = 0.1
"""Spacing along X of the positions at which the edges of an opening are measured (a post 0.3 wide is met by three)."""

_PAD_HEIGHT_SAMPLES: int = 3
"""Number of heights over a pad at which the edges of the opening are measured (bottom, middle, top)."""

_BACK_END_PAD_REACH: float = 1.0
"""Distance beyond the far end of the back-end pads of LED board A up to which pads belong to the back end."""


def measure(assembly: fit_assembly.Assembly) -> mech_models.Findings:
    """Window, rail gaps, pad margins, wire fit and access from below."""
    obstacles = assembly.whole_body()
    link_pads = solids.bounds(assembly.solid(parts.PART_DRIVER_LINK_PADS))
    window = _window_probe(link_pads.low[2], link_pads.high[2])
    wall_gap = _gap_probe("wall rail gap", rim.rail_gaps()[1])
    board_gap = _gap_probe("board rail gap", rim.rail_gaps()[0])
    checks = _opening_shape(window, wall_gap, board_gap, obstacles)
    checks += _pad_margins(assembly, obstacles, window, board_gap)
    fit, roof_margin = _wire_fit(assembly, window, [window, wall_gap, board_gap])
    checks += fit
    checks.append(_iron_access(assembly, obstacles))
    measurement = fit_results.measurement(WIRE_ROOF_MEASUREMENT, roof_margin)
    return mech_models.Findings(checks=checks, measurements=[measurement])


def back_end_pads(assembly: fit_assembly.Assembly) -> list[solids.Solid]:
    """The back-end pads of LED board A, found in the pad mesh by their X (the first eight pieces from the board's back end)."""
    start = frames.led_board_x_span(models.LedBoardId.A).start
    limit = start + constants.EDGE_PAD_PULLBACK + constants.EDGE_PAD_LENGTH + _BACK_END_PAD_REACH
    pads = assembly.pieces_of(assembly.board_name(mech_models.PartKind.PAD, models.LedBoardId.A))
    return [piece for piece in pads if solids.bounds(piece).high[0] <= limit]


###### PRIVATE ######


def _window_probe(low_z: float, high_z: float) -> mech_models.OpeningProbe:
    """The wire window in the compartment wall, probed between the heights of the lowest and highest J4 pad point."""
    span = compartment.compartment_wall_span()
    return mech_models.OpeningProbe(label="wire window", x_values=_along(span.start, span.end), z_values=_heights(low_z, high_z))


def _gap_probe(label: str, gap: models.Box) -> mech_models.OpeningProbe:
    """A rail gap, probed over the height of the rail."""
    return mech_models.OpeningProbe(
        label=label, x_values=_along(gap.x_span.start, gap.x_span.end), z_values=_heights(gap.z_span.start, gap.z_span.end)
    )


def _edges(obstacles: solids.Solid, probe: mech_models.OpeningProbe, row_y: float = 0.0) -> tuple[float, float]:
    """Y of the left and the right edge of an opening: the tightest over the probed X and Z, measured outward from ``row_y``."""
    lows: list[float] = []
    highs: list[float] = []
    for position_x in probe.x_values:
        for position_z in probe.z_values:
            start = (position_x, row_y, position_z)
            left = solids.first_distance(obstacles, start, solids.MINUS_Y)
            right = solids.first_distance(obstacles, start, solids.PLUS_Y)
            if left is None or right is None:
                raise ValueError(f"{probe.label} is not enclosed at X={position_x:.2f}, Z={position_z:.2f}")
            lows.append(row_y - left)
            highs.append(row_y + right)
    return max(lows), min(highs)


def _along(start: float, end: float) -> list[float]:
    """Positions along an interval every ``_X_STEP``, from ``_EDGE_INSET`` inside its start to ``_EDGE_INSET`` inside its end."""
    count = int(round((end - start - 2 * _EDGE_INSET) / _X_STEP))
    return [start + _EDGE_INSET + index * (end - start - 2 * _EDGE_INSET) / count for index in range(count + 1)]


def _heights(low: float, high: float) -> list[float]:
    """``_PAD_HEIGHT_SAMPLES`` heights from ``low`` to ``high``, both ends included."""
    last = _PAD_HEIGHT_SAMPLES - 1
    return [low + index / last * (high - low) for index in range(_PAD_HEIGHT_SAMPLES)]


def _opening_shape(
    window: mech_models.OpeningProbe, wall_gap: mech_models.OpeningProbe, board_gap: mech_models.OpeningProbe, obstacles: solids.Solid
) -> list[mech_models.CheckResult]:
    checks: list[mech_models.CheckResult] = []
    for opening in (window, wall_gap, board_gap):
        low, high = _edges(obstacles, opening)
        checks.append(
            fit_results.equals(
                f"{opening.label}: narrowest width over the probed X and heights ({_X_STEP} mm step)",
                high - low,
                2 * constants.WIRE_WINDOW_HALF_WIDTH,
                fit_results.ROUND_TOLERANCE_MM,
            )
        )
    for opening in (wall_gap, board_gap):
        closed = _closed_columns(opening, obstacles)
        checks.append(
            fit_results.check(
                f"{opening.label}: open down to the box floor over its whole width",
                closed == 0,
                f"{closed} of the vertical rays every {_GAP_SAMPLE_STEP} mm from the middle of the gap down meet the tray",
            )
        )
    return checks


def _closed_columns(opening: mech_models.OpeningProbe, obstacles: solids.Solid) -> int:
    """Number of vertical rays, from the middle height of the gap straight down, that meet something."""
    low, high = _edges(obstacles, opening)
    count = 0
    middle = sum(opening.z_values) / len(opening.z_values)
    for position_x in opening.x_values:
        position_y = low + _EDGE_INSET
        while position_y <= high - _EDGE_INSET:
            if solids.first_distance(obstacles, (position_x, position_y, middle), solids.MINUS_Z) is not None:
                count += 1
            position_y += _GAP_SAMPLE_STEP
    return count


def _pad_margins(
    assembly: fit_assembly.Assembly,
    obstacles: solids.Solid,
    window: mech_models.OpeningProbe,
    board_gap: mech_models.OpeningProbe,
) -> list[mech_models.CheckResult]:
    link_pads = assembly.pieces_of(parts.PART_DRIVER_LINK_PADS)
    side: list[mech_models.Labelled] = []
    above: list[mech_models.Labelled] = []
    for index, pad in enumerate(link_pads):
        extent = solids.bounds(pad)
        row_y = solids.center(pad)[1]
        label = f"J4 pad {index + 1} at Y {row_y:+.2f}"
        probe = window.model_copy(update={"z_values": _heights(extent.low[2], extent.high[2])})
        low, high = _edges(obstacles, probe, row_y)
        side.append(mech_models.Labelled(label=label, value=min(extent.low[1] - low, high - extent.high[1])))
        roofs = [
            solids.first_distance(obstacles, (position_x, row_y, extent.high[2]), solids.PLUS_Z) for position_x in window.x_values
        ]
        above.append(mech_models.Labelled(label=label, value=min(roof for roof in roofs if roof is not None)))
    pads = back_end_pads(assembly)
    gap_side: list[mech_models.Labelled] = []
    for piece in pads:
        extent = solids.bounds(piece)
        low, high = _edges(obstacles, board_gap, solids.center(piece)[1])
        gap_side.append(
            mech_models.Labelled(
                label=f"pad at Y {solids.center(piece)[1]:+.2f}", value=min(extent.low[1] - low, high - extent.high[1])
            )
        )
    return [
        fit_results.check(
            "J4 pads: eight pads", len(link_pads) == len(constants.BACK_END_PAD_NAMES), f"{len(link_pads)} found"
        ),
        fit_results.smallest_at_least(
            "J4 pads: each lies inside the wire window (distance to the nearer side edge; the wire-fit lines carry the margin)",
            side,
            MIN_PAD_EDGE_MARGIN,
        ),
        fit_results.smallest_at_least(
            "J4 pads: each lies below the roof of the wire window (distance from its top; the wire-fit lines carry the margin)",
            above,
            MIN_PAD_EDGE_MARGIN,
        ),
        fit_results.check(
            "LED board A: eight back-end pads found", len(pads) == len(constants.BACK_END_PAD_NAMES), f"{len(pads)} found"
        ),
        fit_results.smallest_at_least(
            "LED board A back-end pads: each lies inside the board rail gap (distance to the nearer side edge; the wire-fit lines carry the margin)",
            gap_side,
            MIN_PAD_EDGE_MARGIN,
        ),
    ]


def _wire_fit(
    assembly: fit_assembly.Assembly, window: mech_models.OpeningProbe, openings: list[mech_models.OpeningProbe]
) -> tuple[list[mech_models.CheckResult], float]:
    obstacles = assembly.whole_body()
    extent = solids.bounds(assembly.solid(parts.PART_DRIVER_WIRES))
    checks: list[mech_models.CheckResult] = []
    for opening in openings:
        low, high = _edges(obstacles, opening)
        checks.append(
            fit_results.at_least(
                f"wires: outermost wire of the eight to the nearer edge of the {opening.label} (narrowest over the probed X)",
                min(extent.low[1] - low, high - extent.high[1]),
                MIN_WIRE_SIDE_MARGIN,
            )
        )
    roofs = [
        solids.first_distance(obstacles, (position_x, solids.center(piece)[1], solids.bounds(piece).high[2]), solids.PLUS_Z)
        for piece in assembly.pieces_of(parts.PART_DRIVER_WIRES)
        for position_x in window.x_values
        if solids.bounds(piece).low[0] <= position_x <= solids.bounds(piece).high[0]
    ]
    found = [roof for roof in roofs if roof is not None]
    margin = min(found) if found else 0.0
    checks.append(
        fit_results.at_least(
            "wires: roof of the wire window above the top of each wire (smallest over the probed X)", margin, MIN_WIRE_ROOF_MARGIN
        )
    )
    return checks, margin


def _iron_access(assembly: fit_assembly.Assembly, obstacles: solids.Solid) -> mech_models.CheckResult:
    """A fine soldering iron tip held upright reaches each pad from below: the pad's outline, grown by ``IRON_MARGIN`` at each
    side, extruded straight down to the box floor plane meets no part of the tray. An iron held at a slant is not tested."""
    pads = back_end_pads(assembly) + _seam_pads(assembly)
    floor_z = assembly.box_floor_top()
    worst: list[mech_models.Labelled] = []
    for piece in pads:
        extent = solids.bounds(piece)
        column = solids.block(
            (extent.low[0] - IRON_MARGIN, extent.high[0] + IRON_MARGIN),
            (extent.low[1] - IRON_MARGIN, extent.high[1] + IRON_MARGIN),
            (floor_z, extent.low[2]),
        )
        worst.append(
            mech_models.Labelled(
                label=f"pad at X {solids.center(piece)[0]:.1f}, Y {solids.center(piece)[1]:+.2f}",
                value=solids.overlap_volume(column, obstacles),
            )
        )
    total = sum(item.value for item in worst)
    blocked = fit_results.largest(worst)
    return fit_results.zero_volume(
        f"soldering access from below to the {len(pads)} back-end and seam pads of LED boards A and B: column under each pad grown {IRON_MARGIN} at each side, straight down to the box floor plane, free of the tray",
        total,
        note=f" (most blocked: {blocked.label}, {blocked.value:.3f} mm^3)",
    )


def _seam_pads(assembly: fit_assembly.Assembly) -> list[solids.Solid]:
    """The pads of both boards on either side of the seam."""
    reach = constants.EDGE_PAD_PULLBACK + constants.EDGE_PAD_LENGTH + IRON_MARGIN
    seam = frames.seam_x()
    found: list[solids.Solid] = []
    for board in (models.LedBoardId.A, models.LedBoardId.B):
        for piece in assembly.pieces_of(assembly.board_name(mech_models.PartKind.PAD, board)):
            if abs(solids.center(piece)[0] - seam) <= reach:
                found.append(piece)
    return found
