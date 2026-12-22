"""Tool access: a screwdriver reaches every screw head, and a heat-set insert can be pressed into every hole.

Each access path is a cylinder cut from the meshes' own positions (screw heads from the screw mesh) and must be free of
the parts that would stop the tool.
"""

from lit_card_tray import constants, models
from lit_card_tray.layout import fasteners
from lit_card_tray.mechanical import fit_assembly, fit_driver, fit_led_boards, fit_results, fit_screws, parts, solids
from lit_card_tray.mechanical import models as mech_models

SCREWDRIVER_DIAMETER: float = 4.0
"""Assumption: diameter of the clear path a screwdriver needs at the head of an M2 screw (a 2 mm bit in a 4 mm shaft;
the head itself is 4.0 across)."""

INSERT_TOOL_DIAMETER: float = 5.0
"""Assumption: diameter of the clear path for the tip of a soldering iron with a heat-set insert on it (wider than the
3.2 mm hole: the insert is 3.0 long and about 3.5 across with its knurling, and the tip holder is wider again)."""

INSERT_TOOL_REACH: float = 10.0
"""Assumption: length of the hole axis that must be free outside a hole for the tip of the soldering iron that presses
the insert in (a tip and its shaft are about 10 mm long before the handle)."""

_BEHIND_BACK_PLANE: float = 1.0
"""How far behind the tray's back plane the path of a driver screw is carried (the box wall is not counted: the row is
out of the box when the driver board is fitted)."""


def measure(assembly: fit_assembly.Assembly) -> mech_models.Findings:
    """Screwdriver access to the driver and LED screws, and press access to every insert hole."""
    checks = [_driver_screws(assembly), _led_screws(assembly), *_insert_paths(assembly)]
    return mech_models.Findings(checks=checks)


###### PRIVATE ######


def _volume_hit(paths: dict[str, solids.Solid], obstacles: solids.Solid) -> tuple[float, str]:
    """Total volume of the paths inside the obstacles and the label of the most blocked path."""
    volumes = {label: solids.overlap_volume(path, obstacles) for label, path in paths.items()}
    worst = max(volumes, key=lambda label: volumes[label], default="none")
    return sum(volumes.values()), worst


def _driver_screws(assembly: fit_assembly.Assembly) -> mech_models.CheckResult:
    chosen = fasteners.driver_board_fasteners()
    heads = fit_screws.screw_heads(assembly, chosen, fit_driver.screw_parts())
    paths: dict[str, solids.Solid] = {}
    for index, head in enumerate(heads):
        extent = solids.bounds(head)
        centre = solids.center(head)
        span = (constants.TRAY_START_X - _BEHIND_BACK_PLANE, extent.low[0])
        paths[f"screw {index + 1}"] = solids.cylinder(0, span, (centre[1], centre[2]), SCREWDRIVER_DIAMETER)
    obstacles = solids.union(
        [assembly.whole_body(), fit_driver.driver_assembly(assembly), fit_driver.chain_assembly(assembly)]
    )
    total, worst = _volume_hit(paths, obstacles)
    return fit_results.check(
        f"screwdriver access to the driver screws: {len(heads)} heads, a {SCREWDRIVER_DIAMETER} mm path from each straight back "
        "past the tray's back plane meets neither the tray nor the driver board with its parts and chain connectors",
        len(heads) == len(chosen) and total <= constants.INTERFERENCE_TOLERANCE_MM3,
        f"{len(heads)} of {len(chosen)} heads found; overlap {total:.6f} mm^3 (expected 0; most blocked: {worst})",
    )


def _led_screws(assembly: fit_assembly.Assembly) -> mech_models.CheckResult:
    floor_z = assembly.box_floor_top()
    paths: dict[str, solids.Solid] = {}
    expected = 0
    for led_board in parts.boards():
        chosen = [item for item in fasteners.led_board_fasteners() if item.board == led_board]
        expected += len(chosen)
        for index, head in enumerate(fit_screws.screw_heads(assembly, chosen, fit_led_boards.screw_parts(assembly, led_board))):
            centre = solids.center(head)
            span = (floor_z, solids.bounds(head).low[2])
            paths[f"board {led_board.value} screw {index + 1}"] = solids.cylinder(2, span, (centre[0], centre[1]), SCREWDRIVER_DIAMETER)
    total, worst = _volume_hit(paths, assembly.rails())
    return fit_results.check(
        f"screwdriver access to the LED screws: {len(paths)} heads, a {SCREWDRIVER_DIAMETER} mm path from each straight down "
        "to the box floor plane meets no part of the rails",
        len(paths) == expected and total <= constants.INTERFERENCE_TOLERANCE_MM3,
        f"{len(paths)} of {expected} heads found; overlap {total:.6f} mm^3 (expected 0; most blocked: {worst})",
    )


def _insert_paths(assembly: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    """The axis of each insert hole outward from its mouth, without the boards: ribs downward, lugs toward the back."""
    obstacles = assembly.whole_body()
    results: list[mech_models.CheckResult] = []
    groups = {
        "LED board": [item for item in fasteners.led_board_fasteners()],
        "driver board": fasteners.driver_board_fasteners(),
    }
    for name, chosen in groups.items():
        paths: dict[str, solids.Solid] = {}
        for index, item in enumerate(chosen):
            hole = item.hole
            mouth = hole.axis_span.start
            span = (mouth - INSERT_TOOL_REACH, mouth)
            if hole.axis == models.Axis.ALONG_ROW:
                paths[f"hole {index + 1}"] = solids.cylinder(0, span, (hole.y_span.start, hole.z_span.start), INSERT_TOOL_DIAMETER)
            else:
                paths[f"hole {index + 1}"] = solids.cylinder(2, span, (hole.x_span.start, hole.y_span.start), INSERT_TOOL_DIAMETER)
        total, worst = _volume_hit(paths, obstacles)
        results.append(
            fit_results.check(
                f"inserts can be pressed in: the {len(paths)} {name} holes, a {INSERT_TOOL_DIAMETER} mm wide path (assumed tool) along the hole axis for {INSERT_TOOL_REACH} mm outside each mouth is free of the tray (boards not fitted)",
                total <= constants.INTERFERENCE_TOLERANCE_MM3,
                f"overlap {total:.6f} mm^3 (expected 0; most blocked: {worst})",
            )
        )
    return results
