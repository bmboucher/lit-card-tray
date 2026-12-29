"""
Runs every fit check on the exported meshes and collects the report.

The groups are: printed pieces, joints, box envelope and cards, closed from above, LED boards, driver board and its
wiring, and the PCB cross-checks; then the pairwise interference of the assembly parts.
"""

import collections.abc
import pathlib

import trimesh

from lit_card_tray.mechanical import (
    fit_access,
    fit_assembly,
    fit_chain,
    fit_closed,
    fit_battery,
    fit_controller,
    fit_controller_board,
    fit_deck,
    fit_driver,
    fit_envelope,
    fit_interference,
    fit_joint,
    fit_led_boards,
    fit_lower_joint,
    fit_measurements,
    fit_notches,
    fit_openings,
    fit_pcb,
    fit_print,
    fit_program_header,
    fit_report,
    fit_results,
    fit_sheets,
    fit_wiring,
    mesh_models,
    paths,
    solids,
)
from lit_card_tray.mechanical import models as mech_models

HEADING_PRINTED: str = "Printed pieces (the two STL files as written)"
HEADING_JOINTS: str = "Joints"
HEADING_ENVELOPE: str = "Box envelope and cards"
HEADING_CLOSED: str = "Nothing visible from the top beside the card slots"
HEADING_SHEETS: str = "Divider sheets"
HEADING_LED: str = "LED boards in their compartment"
HEADING_DRIVER: str = "Driver board in its compartment"
HEADING_CHAIN: str = "Chain connectors on the driver board and the openings they use"
HEADING_ROWS: str = "Chain of rows: two rows side by side"
HEADING_ACCESS: str = "Tool access"
HEADING_PCB: str = "PCB cross-checks"
HEADING_CONTROLLER_PRINTED: str = "Controller tray: printed pieces (the three STL files as written)"
HEADING_CONTROLLER_TRAY: str = "Controller tray: glued joint, deck, card bin and faces"
HEADING_CONTROLLER_BOARD: str = "Controller tray: the controller board, the button and the sensor"
HEADING_CONTROLLER_PROGRAM: str = "Controller tray: the programming header and its connector"
HEADING_CONTROLLER_JOINT: str = "Controller tray: the screw joint, the seam and the grille"
HEADING_CONTROLLER_BATTERY: str = "Controller tray: the battery bay and the PowerBoost"
HEADING_CONTROLLER_CHAIN: str = "Controller tray beside the first row"


class FitCheckError(RuntimeError):
    """Raised when a fit check is violated."""


def run(
    items: list[mesh_models.PartMesh],
    printed: dict[str, trimesh.Trimesh],
    boards: mesh_models.DetailedBoards,
    pcb_dir: pathlib.Path,
) -> mech_models.FitReport:
    """Run every check on the printed pieces (as reloaded from the STL files) and the assembly parts."""
    assembly = fit_assembly.Assembly(items)
    controller = fit_controller.load(paths.CAD_DIR, paths.CACHE_DIR, paths.STL_DIR)
    model = fit_assembly.Assembly(controller.assembly)
    groups = [
        (HEADING_PRINTED, lambda: fit_print.measure(printed)),
        (HEADING_JOINTS, lambda: fit_joint.measure(assembly)),
        (HEADING_ENVELOPE, lambda: fit_envelope.measure(assembly)),
        (HEADING_CLOSED, lambda: fit_closed.measure(assembly)),
        (HEADING_SHEETS, lambda: fit_sheets.measure(assembly)),
        (HEADING_LED, lambda: fit_led_boards.measure(assembly)),
        (HEADING_DRIVER, lambda: fit_driver.measure(assembly, pcb_dir) + fit_wiring.measure(assembly, pcb_dir)),
        (HEADING_CHAIN, lambda: fit_chain.measure_board(assembly) + fit_notches.measure(assembly)),
        (HEADING_ROWS, lambda: fit_chain.measure_rows(assembly)),
        (HEADING_ACCESS, lambda: fit_access.measure(assembly)),
        (HEADING_PCB, lambda: fit_pcb.measure(assembly, boards, pcb_dir)),
        (HEADING_CONTROLLER_PRINTED, lambda: fit_controller.measure_printed(controller)),
        (HEADING_CONTROLLER_TRAY, lambda: fit_controller.measure_tray(model, assembly)),
        (HEADING_CONTROLLER_BOARD, lambda: fit_controller_board.measure(model, assembly, pcb_dir)),
        (HEADING_CONTROLLER_PROGRAM, lambda: fit_program_header.measure(model, pcb_dir)),
        (HEADING_CONTROLLER_BATTERY, lambda: fit_battery.measure(model)),
        (HEADING_CONTROLLER_JOINT, lambda: fit_deck.measure(model) + fit_lower_joint.measure(model)),
        (HEADING_CONTROLLER_CHAIN, lambda: fit_controller.measure_chain(model, assembly)),
    ]
    found = mech_models.Findings()
    for heading, group in groups:
        found += _guarded(heading, group).under(heading)
    found += mech_models.Findings(interferences=fit_interference.measure(assembly))
    found += fit_measurements.measure(assembly)
    found = found + mech_models.Findings(notes=_window_notes(found))
    return mech_models.FitReport(
        checks=found.checks,
        interferences=found.interferences,
        measurements=found.measurements,
        meshes=fit_print.mesh_stats(printed),
        notes=found.notes,
    )


def write_report(report: mech_models.FitReport, path: pathlib.Path) -> None:
    """Write the report text file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(fit_report.format_report(report), encoding="utf-8")


def raise_on_failure(report: mech_models.FitReport) -> None:
    """Raise FitCheckError listing every violated check."""
    failures = report.failures
    if failures:
        raise FitCheckError("Fit checks failed:\n" + "\n".join(f"  - {failure}" for failure in failures))


###### PRIVATE ######


def _window_notes(found: mech_models.Findings) -> list[str]:
    """What happens to the wires if a printer leaves the top of the wire window without support and it sags."""
    margin = next((item.value_mm for item in found.measurements if item.name == fit_openings.WIRE_ROOF_MEASUREMENT), None)
    if margin is None:
        return []
    return [
        "If the top of the wire window is printed without support and sags, the wires pass "
        f"{margin:.2f} mm below it (the smallest distance from the top of a wire to the window roof)."
    ]


def _guarded(heading: str, group: collections.abc.Callable[[], mech_models.Findings]) -> mech_models.Findings:
    """Run one group; a distance search that reached its limit becomes a failed check instead of an exception."""
    try:
        return group()
    except solids.SearchLimitError as error:
        return mech_models.Findings(
            checks=[fit_results.check(f"{heading}: a distance search reached its limit", False, str(error))]
        )
