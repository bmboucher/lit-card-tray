"""The clear divider sheets in their grooves: nothing overlaps them, they slide out along the lean, their tips lie at the top of the
side walls and their bottom edges rest on the seat plane."""

from lit_card_tray import constants
from lit_card_tray.layout import floor, profile
from lit_card_tray.mechanical import fit_assembly, fit_results, parts, solids
from lit_card_tray.mechanical import models as mech_models

_TIP_TOLERANCE: float = 0.1
"""Largest difference in mm between the tip of a sheet and the top of the side walls."""

_REST_PROBE: float = 0.02
"""Distance a sheet is moved down along the lean to find what it rests on."""

_MIN_REST_FRACTION: float = 0.9
"""Smallest share of the volume expected from the layout that the sheet moved down must meet on each support. The
rounding of the meshes alone gives up to 0.004 mm^3, so a mere overlap greater than zero shows no support."""

_SLIDE_MARGIN: float = 1.0
"""Height above the top of the side walls to which the bottom edge of a sheet is moved when it is slid out."""


def measure(assembly: fit_assembly.Assembly) -> mech_models.Findings:
    """Every check on the divider sheets."""
    names = assembly.sheet_names()
    return mech_models.Findings(
        checks=[
            fit_results.check(
                "divider sheets: one for each slot",
                len(names) == constants.SLOTS_PER_ROW,
                f"{len(names)} sheets (expected {constants.SLOTS_PER_ROW})",
            ),
            *_overlap_checks(assembly, names),
            _tip_check(assembly, names),
            *_rest_checks(assembly, names),
            _slide_check(assembly, names),
        ]
    )


###### PRIVATE ######


def _along_lean(sheet: solids.Solid, distance: float) -> solids.Solid:
    """A sheet moved ``distance`` up along the lean."""
    return solids.translated(sheet, (-distance * profile.lean_sin(), 0.0, distance * profile.lean_cos()))


def _overlap_checks(assembly: fit_assembly.Assembly, names: list[str]) -> list[mech_models.CheckResult]:
    led_boards = assembly.names_of_kind(
        mech_models.PartKind.LED_BOARD, mech_models.PartKind.LED, mech_models.PartKind.RESISTOR, mech_models.PartKind.PAD
    )
    obstacles = {
        "the tray": assembly.whole_body(),
        "the card stacks": assembly.union(assembly.card_names()),
        "the LED boards with their parts": assembly.union(led_boards),
        "the lid": assembly.solid(parts.PART_BOX_LID),
    }
    checks: list[mech_models.CheckResult] = []
    for label, obstacle in obstacles.items():
        worst = max(solids.overlap_volume(assembly.solid(name), obstacle) for name in names)
        checks.append(
            fit_results.zero_volume(
                f"divider sheets in place against {label}: largest overlap of a sheet", worst, constants.TOUCHING_OVERLAP_TOLERANCE_MM3
            )
        )
    return checks


def _tip_check(assembly: fit_assembly.Assembly, names: list[str]) -> mech_models.CheckResult:
    heights = [assembly.part_bounds(name).high[2] for name in names]
    worst = max(abs(height - constants.WALL_TOP_Z) for height in heights)
    return fit_results.at_most("divider sheets: distance of a tip from the height of the wall top", worst, _TIP_TOLERANCE)


def _rest_checks(assembly: fit_assembly.Assembly, names: list[str]) -> list[mech_models.CheckResult]:
    """Moved a little down along the lean, every sheet runs into the ledge across the row and into the groove ends in both
    side walls, with at least the volume that the layout gives; in place it overlaps neither (see the overlap with the
    tray)."""
    body = assembly.whole_body()
    cavity = floor.cavities()[0].y_span
    inner = floor.inner_half_width()
    groove_end = _expected_groove_end_volume()
    regions: dict[str, tuple[solids.Range, float]] = {
        "the ledge": ((cavity.start, cavity.end), _expected_ledge_volume()),
        "the end of the +Y groove": ((inner, solids.UNBOUNDED), groove_end),
        "the end of the -Y groove": ((-solids.UNBOUNDED, -inner), groove_end),
    }
    smallest = {label: float("inf") for label in regions}
    for name in names:
        moved = _along_lean(assembly.solid(name), -_REST_PROBE)
        met = solids.intersection(moved, body)
        for label, (y_range, _) in regions.items():
            smallest[label] = min(smallest[label], solids.volume(solids.clip(met, y_range=y_range)))
    return [
        fit_results.check(
            f"divider sheets: the bottom edge rests on {label}",
            smallest[label] >= _MIN_REST_FRACTION * expected,
            f"moved {_REST_PROBE} mm down along the lean the sheet with the least support meets smallest "
            f"{smallest[label]:.4f} mm^3 of plastic (expected {expected:.4f}, at least {_MIN_REST_FRACTION:.0%} of it)",
        )
        for label, (_, expected) in regions.items()
    ]


def _expected_ledge_volume() -> float:
    """What a sheet moved down meets on the ledge: its share of the thickness on the ledge, over the cavity width."""
    return profile.sheet_on_ledge() * constants.LED_CAVITY_WIDTH * _REST_PROBE


def _expected_groove_end_volume() -> float:
    """What a sheet moved down meets at one groove end: its thickness over the length of its bottom edge inside the side
    wall."""
    in_wall = constants.DIVIDER_SHEET_WIDTH / 2 - floor.inner_half_width()
    return constants.DIVIDER_SHEET_THICKNESS * in_wall * _REST_PROBE


def _slide_check(assembly: fit_assembly.Assembly, names: list[str]) -> mech_models.CheckResult:
    """The space each sheet sweeps from its place up along the lean until it is above the tray is free of the tray and of
    the other sheets."""
    failed: list[str] = []
    for name in names:
        sheet = assembly.solid(name)
        travel = (constants.WALL_TOP_Z + _SLIDE_MARGIN - assembly.part_bounds(name).low[2]) / profile.lean_cos()
        swept = solids.hull(solids.union([sheet, _along_lean(sheet, travel)]))
        others = assembly.union([each for each in names if each != name])
        met = max(solids.overlap_volume(swept, other) for other in (assembly.whole_body(), others))
        if met > constants.TOUCHING_OVERLAP_TOLERANCE_MM3:
            failed.append(f"{name} would hit {met:.3f} mm^3")
    return fit_results.check(
        "divider sheets: each slides out along the lean from its place to clear of the tray",
        not failed,
        "; ".join(failed) if failed else f"{len(names)} sweeps, none overlaps the tray or another sheet (limit {constants.TOUCHING_OVERLAP_TOLERANCE_MM3} mm^3)",
    )
