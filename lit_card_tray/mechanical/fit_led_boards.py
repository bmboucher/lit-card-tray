"""The two LED boards in the compartment between the rails: gaps, contact with the underside of the tray floor, components in their cavities,
screws, seam links and the straight-from-below insertion path."""

from lit_card_tray import constants, models
from lit_card_tray.layout import board, fasteners, floor, frames
from lit_card_tray.mechanical import fit_assembly, fit_plan, fit_results, fit_screws, fit_sweeps, parts, solids
from lit_card_tray.mechanical import models as mech_models

MIN_SEAM_LINK_FLOOR_CLEARANCE: float = 0.5
"""Smallest distance from a seam solder link to the box floor."""

MIN_RIB_CONTACT_AREA: float = 1000.0
"""Smallest area of the top of an LED board that lies against the underside of the tray floor and the walls of the tray body."""

MIN_HOLE_END_SKIN: float = 0.4
"""Smallest thickness of plastic over the blind end of an LED board insert hole, under the seat ramp, in any
direction."""

_HOLE_END_DISC: float = 0.001
"""Height of the thin disc at the blind end of an insert hole from which the plastic over it is measured."""

_HOLE_END_REACH: float = 4.0
"""How far around and above the blind end of an insert hole the air outside the plastic is looked for."""

_CAVITY_SEARCH: float = 3.0
"""How far around a component the cavity wall is looked for."""

_LINK_TOUCH: float = 1.0e-3
"""Largest distance between a seam link and a pad that count as touching."""


def measure(assembly: fit_assembly.Assembly) -> mech_models.Findings:
    """Every LED board check."""
    result = _compartment(assembly) + _floors(assembly) + _components(assembly) + _seam_links(assembly)
    result += _hole_ends(assembly)
    for led_board in parts.boards():
        result += _screws(assembly, led_board)
        result += insertion_path(assembly, led_board)
    return result


def swept_volume(assembly: fit_assembly.Assembly, led_board: models.LedBoardId) -> solids.Solid:
    """The volume the outline of a board sweeps going straight down from its underside to the box floor plane."""
    extent = assembly.part_bounds(assembly.board_name(mech_models.PartKind.LED_BOARD, led_board))
    return solids.block(
        (extent.low[0], extent.high[0]), (extent.low[1], extent.high[1]), (assembly.box_floor_top(), extent.low[2])
    )


def insertion_path(assembly: fit_assembly.Assembly, led_board: models.LedBoardId) -> mech_models.Findings:
    """The board can be put in and taken out straight from below: nothing of the tray is in its path."""
    return fit_sweeps.sweep_check(
        f"LED board {led_board.value} can be put in and taken out straight from below",
        swept_volume(assembly, led_board),
        {"the tray": assembly.whole_body()},
    )


def screw_parts(assembly: fit_assembly.Assembly, led_board: models.LedBoardId) -> mech_models.FastenerParts:
    """The parts that hold the screws of one LED board."""
    return mech_models.FastenerParts(
        board=assembly.board_name(mech_models.PartKind.LED_BOARD, led_board),
        screws=assembly.board_name(mech_models.PartKind.SCREW, led_board),
        inserts=assembly.board_name(mech_models.PartKind.INSERT, led_board),
        head_target=[parts.PART_BOX_FLOOR],
        head_target_label="the box floor",
        head_clearance=constants.LED_BOARD_BOTTOM_Z - constants.LED_SCREW_HEAD_MEASURED_HEIGHT,
    )


###### PRIVATE ######


def _names(led_board: models.LedBoardId) -> str:
    return f"LED board {led_board.value}"


def _compartment(assembly: fit_assembly.Assembly) -> mech_models.Findings:
    rails = assembly.rails()
    inner = floor.inner_half_width()
    labelled: list[mech_models.Labelled] = []
    checks: list[mech_models.CheckResult] = []
    compartment = floor.board_compartment_span()
    for led_board in parts.boards():
        extent = assembly.part_bounds(assembly.board_name(mech_models.PartKind.LED_BOARD, led_board))
        back = solids.clip(rails, x_range=(-solids.UNBOUNDED, extent.low[0]), y_range=(-inner, inner))
        front = solids.clip(rails, x_range=(extent.high[0], solids.UNBOUNDED), y_range=(-inner, inner))
        side = solids.clip(rails, x_range=(extent.low[0], extent.high[0]), y_range=(inner, solids.UNBOUNDED))
        other_side = solids.clip(rails, x_range=(extent.low[0], extent.high[0]), y_range=(-solids.UNBOUNDED, -inner))
        board_solid = assembly.board_solid(mech_models.PartKind.LED_BOARD, led_board)
        gaps = {
            "back end": (solids.min_gap(board_solid, back) if led_board == models.LedBoardId.A else None),
            "front end": (solids.min_gap(board_solid, front) if led_board == models.LedBoardId.B else None),
            "side +Y": solids.min_gap(board_solid, side),
            "side -Y": solids.min_gap(board_solid, other_side),
        }
        expected = {
            "back end": frames.led_board_x_span(led_board).start - compartment.start,
            "front end": compartment.end - frames.led_board_x_span(led_board).end,
            "side +Y": inner - frames.led_board_y_span().end,
            "side -Y": inner + frames.led_board_y_span().start,
        }
        for edge, gap in gaps.items():
            if gap is not None:
                labelled.append(mech_models.Labelled(label=f"{_names(led_board)} {edge} (layout {expected[edge]:.3f})", value=gap))
                checks.append(
                    fit_results.equals(f"{_names(led_board)}: gap to the rails, {edge}", gap, expected[edge], fit_results.ROUND_TOLERANCE_MM)
                )
    first = assembly.board_solid(mech_models.PartKind.LED_BOARD, models.LedBoardId.A)
    second = assembly.board_solid(mech_models.PartKind.LED_BOARD, models.LedBoardId.B)
    seam = frames.led_board_x_span(models.LedBoardId.B).start - frames.led_board_x_span(models.LedBoardId.A).end
    checks.append(fit_results.equals("LED boards: gap between board A and board B", solids.min_gap(first, second), seam, fit_results.ROUND_TOLERANCE_MM))
    checks.append(fit_results.zero_volume("LED boards: overlap between the boards", solids.overlap_volume(first, second)))
    return mech_models.Findings(checks=checks)


def _floors(assembly: fit_assembly.Assembly) -> mech_models.Findings:
    body = assembly.whole_body()
    rails = assembly.rails()
    checks: list[mech_models.CheckResult] = []
    for led_board in parts.boards():
        board_solid = assembly.board_solid(mech_models.PartKind.LED_BOARD, led_board)
        extent = solids.bounds(board_solid)
        top = extent.high[2]
        ribs = solids.clip(body, z_range=(top, top + solids.CONTACT_PROBE))
        flat = solids.clip(board_solid, z_range=(top - solids.CONTACT_PROBE, top))
        touching = solids.contact_area(flat, ribs, solids.CONTACT_PROBE)
        checks += [
            fit_results.zero_volume(f"{_names(led_board)} top against the tray floor: overlap", solids.overlap_volume(board_solid, body)),
            fit_results.at_most(f"{_names(led_board)} top against the tray floor: distance", solids.min_gap(board_solid, body), fit_results.ROUND_TOLERANCE_MM),
            fit_results.at_least(
                f"{_names(led_board)} top against the tray floor: contact area (mm^2)", touching, MIN_RIB_CONTACT_AREA
            ),
            fit_results.equals(
                f"{_names(led_board)} underside above the box floor",
                extent.low[2] - assembly.box_floor_top(),
                constants.LED_BOARD_BOTTOM_Z,
            ),
        ]
    layer = solids.clip(rails, z_range=(0.0, solids.CONTACT_PROBE))
    box_floor = assembly.solid(parts.PART_BOX_FLOOR)
    resting = solids.contact_area(layer, box_floor, solids.CONTACT_PROBE)
    underside = solids.plan_area(layer)
    joints_gap = fit_results.measurement(
        "LED boards: solder joints under the boards (measured height) to the box floor",
        constants.LED_BOARD_BOTTOM_Z - constants.LED_SOLDER_JOINT_HEIGHT,
    )
    checks += [
        fit_results.zero_volume("tray on the box floor: overlap", solids.overlap_volume(rails, box_floor)),
        fit_results.at_most("tray on the box floor: distance", solids.min_gap(layer, box_floor), fit_results.ROUND_TOLERANCE_MM),
        fit_results.check(
            "tray on the box floor: the whole underside of the rails, foot blocks and lug feet rests on it",
            resting >= solids.MIN_CONTACT_FRACTION * underside,
            f"contact area {resting:.1f} mm^2 of {underside:.1f} mm^2",
        ),
        fit_results.equals(
            "tray on the box floor: contact area against the layout (rails and foot blocks less the wire gaps and the joint gap, plus the lug feet; mm^2)",
            resting,
            sum(fit_plan.standing_area(piece) for piece in parts.pieces()),
            fit_plan.AREA_TOLERANCE,
        ),
    ]
    return mech_models.Findings(checks=checks, measurements=[joints_gap])


def _components(assembly: fit_assembly.Assembly) -> mech_models.Findings:
    body = assembly.whole_body()
    margins: dict[mech_models.PartKind, list[mech_models.Labelled]] = {}
    ceilings: dict[mech_models.PartKind, list[mech_models.Labelled]] = {}
    for kind in (mech_models.PartKind.LED, mech_models.PartKind.RESISTOR):
        margins[kind] = []
        ceilings[kind] = []
        for led_board in parts.boards():
            for index, piece in enumerate(assembly.pieces_of(assembly.board_name(kind, led_board))):
                label = f"{_names(led_board)} {kind.value} {index}"
                margins[kind].append(mech_models.Labelled(label=label, value=_side_margin(piece, body)))
                ceilings[kind].append(mech_models.Labelled(label=label, value=_gap_above(piece, body)))
    checks: list[mech_models.CheckResult] = []
    for kind in margins:
        checks.append(fit_results.smallest_at_least(f"{kind.value}s: smallest margin to the cavity wall", margins[kind], constants.MIN_COMPONENT_MARGIN))
        checks.append(fit_results.smallest_at_least(f"{kind.value}s: smallest distance to the tray above", ceilings[kind], constants.MIN_COMPONENT_MARGIN))
    return mech_models.Findings(checks=checks)


def _side_margin(piece: solids.Solid, body: solids.Solid) -> float:
    extent = solids.bounds(piece)
    around = solids.clip(
        body,
        x_range=(extent.low[0] - _CAVITY_SEARCH, extent.high[0] + _CAVITY_SEARCH),
        y_range=(extent.low[1] - _CAVITY_SEARCH, extent.high[1] + _CAVITY_SEARCH),
        z_range=(extent.low[2], extent.high[2]),
    )
    return solids.min_gap(piece, around)


def _gap_above(piece: solids.Solid, body: solids.Solid) -> float:
    """Smallest distance from a component to the tray at and above the height of its top (the roof of its cavity)."""
    top = solids.bounds(piece).high[2]
    return solids.min_gap(piece, solids.clip(body, z_range=(top, solids.UNBOUNDED)))


def _hole_ends(assembly: fit_assembly.Assembly) -> mech_models.Findings:
    """The plastic left between the blind end of each insert hole and the air over the tray floor."""
    body = assembly.whole_body()
    skins = [
        mech_models.Labelled(
            label=f"hole at X {fastener.hole.x_span.start:.2f}, Y {fastener.hole.y_span.start:+.2f}",
            value=_hole_end_skin(body, fastener.hole),
        )
        for fastener in fasteners.led_board_fasteners()
    ]
    check = fit_results.smallest_at_least(
        "LED board screws: plastic over the blind end of the insert hole, in any direction", skins, MIN_HOLE_END_SKIN
    )
    return mech_models.Findings(checks=[check])


def _hole_end_skin(body: solids.Solid, hole: models.Cylinder) -> float:
    """Smallest distance from the blind end of a vertical hole to the air above and beside it."""
    end = hole.z_span.end
    x, y = hole.x_span.start, hole.y_span.start
    disc = solids.cylinder(2, (end - _HOLE_END_DISC, end), (x, y), hole.diameter)
    around = solids.block(
        (x - _HOLE_END_REACH, x + _HOLE_END_REACH),
        (y - _HOLE_END_REACH, y + _HOLE_END_REACH),
        (end, end + _HOLE_END_REACH),
    )
    return solids.min_gap(disc, solids.difference(around, body))


def _seam_links(assembly: fit_assembly.Assembly) -> mech_models.Findings:
    links = assembly.pieces_of(parts.PART_SEAM_LINKS)
    pads_a = assembly.board_solid(mech_models.PartKind.PAD, models.LedBoardId.A)
    pads_b = assembly.board_solid(mech_models.PartKind.PAD, models.LedBoardId.B)
    floor_top = assembly.box_floor_top()
    touching: list[mech_models.Labelled] = []
    clearance: list[mech_models.Labelled] = []
    for index, link in enumerate(links):
        label = f"link {index + 1} at Y {solids.center(link)[1]:+.2f}"
        both = max(solids.min_gap(link, pads_a), solids.min_gap(link, pads_b))
        touching.append(mech_models.Labelled(label=label, value=both))
        clearance.append(mech_models.Labelled(label=label, value=solids.bounds(link).low[2] - floor_top))
    return mech_models.Findings(
        checks=[
            fit_results.check("seam links: four links", len(links) == len(board.seam_links()), f"{len(links)} found (expected {len(board.seam_links())})"),
            fit_results.all_at_most("seam links: each touches a pad of board A and a pad of board B (larger of the two distances)", touching, _LINK_TOUCH),
            fit_results.smallest_at_least("seam links: clearance to the box floor", clearance, MIN_SEAM_LINK_FLOOR_CLEARANCE),
        ]
    )


def _screws(assembly: fit_assembly.Assembly, led_board: models.LedBoardId) -> mech_models.Findings:
    chosen = [item for item in fasteners.led_board_fasteners() if item.board == led_board]
    return fit_screws.measure(assembly, f"{_names(led_board)} screws", chosen, screw_parts(assembly, led_board))
