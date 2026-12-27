"""
Entry point: ``python -m lit_card_tray.mechanical.build`` regenerates every mechanical output.

In order: the OpenSCAD export (``mechanical/cad/dimensions.scad``, the STL files in ``mechanical/stl/`` and the assembly
part meshes in ``build/mechanical/``; the controller tray with its board included), the fit checks on the files as
written, the fit report ``mechanical/cad/fit_report.txt`` and the pictures in ``mechanical/renders/``. The build raises
after writing everything if a fit check is violated.
"""

import pathlib

from lit_card_tray.mechanical import controller_parts, detailed, export, fit_checks, fit_print, paths, renders, renders_battery, renders_controller, sections
from lit_card_tray.mechanical import models as mech_models

REPORT_NAME: str = "fit_report.txt"
"""File name of the fit report in the CAD directory."""


def build_all(
    cad_dir: pathlib.Path = paths.CAD_DIR,
    stl_dir: pathlib.Path = paths.STL_DIR,
    pcb_dir: pathlib.Path = paths.PCB_DIR,
    render_dir: pathlib.Path = paths.RENDER_DIR,
) -> mech_models.FitReport:
    """Export the meshes, run the fit checks, write the report and the pictures; raise if a fit check fails."""
    meshes = export.export_all()
    printed = fit_print.load_stls(stl_dir)
    boards = detailed.load(pcb_dir)
    report = fit_checks.run(meshes.assembly, printed, boards, pcb_dir)
    fit_checks.write_report(report, cad_dir / REPORT_NAME)

    renders.render_all(meshes.assembly, boards, render_dir)
    controller = controller_parts.export_all(cad_dir, paths.CACHE_DIR)
    renders_controller.render_all(controller.assembly, meshes.assembly, render_dir)
    renders_battery.render_all(controller.assembly, render_dir)
    sections.draw_all(meshes.assembly, render_dir)

    fit_checks.raise_on_failure(report)
    return report


if __name__ == "__main__":
    build_all()
