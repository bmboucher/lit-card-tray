"""
Entry point: ``python -m lit_card_tray.coupon.build`` regenerates the insert fit coupon's outputs in
``mechanical/coupon/``.

In order: the plan, the plan checks, the OpenSCAD source (``insert_fit_coupon.scad``), the export by OpenSCAD (a 3MF in
``build/coupon/``, converted to ``insert_fit_coupon.stl``), the mesh check, and two pictures in ``renders/``. The build
raises after writing everything if a check reports a problem.
"""

import pathlib

from lit_card_tray import constants
from lit_card_tray.coupon import checks, models, plan, render, scad
from lit_card_tray.mechanical import openscad, paths

OUTPUT_DIR: pathlib.Path = paths.MECHANICAL_DIR / constants.INSERT_COUPON_OUTPUT_DIR
"""Folder of the generated coupon files."""

CACHE_DIR: pathlib.Path = paths.CACHE_DIR.parent / constants.INSERT_COUPON_OUTPUT_DIR
"""Folder of the 3MF that OpenSCAD exports (ignored by version control)."""

BUILD_COMMAND: str = r".venv\Scripts\python -m lit_card_tray.coupon.build"
"""The command named in the header of the generated source."""

SCAD_NAME: str = f"{constants.INSERT_COUPON_NAME}.scad"
"""File name of the generated OpenSCAD source."""

STL_NAME: str = f"{constants.INSERT_COUPON_NAME}.stl"
"""File name of the exported binary STL."""


class BuildProblemError(RuntimeError):
    """Raised when a check of the coupon reports a problem."""


def build_all(output_dir: pathlib.Path = OUTPUT_DIR, cache_dir: pathlib.Path = CACHE_DIR) -> models.CouponPlan:
    """Write the source, export the STL, check everything and draw the pictures; raise if any check reports a problem."""
    coupon = plan.build_plan()
    problems = checks.check_all(coupon)
    print(f"plan checks: {'PASS' if not problems else 'FAIL'}")

    scad_path = write_scad(coupon, output_dir)
    mesh = openscad.export_part(scad_path, output_dir / STL_NAME, cache_dir)
    mesh_problems = checks.check_mesh(mesh, coupon)
    problems += mesh_problems
    diameters = ", ".join(column.label for column in coupon.columns)
    print(f"holes: {len(coupon.holes)}, diameters {diameters}")
    print(f"mesh checks: {'PASS' if not mesh_problems else 'FAIL'}")
    print(f"mesh: watertight={mesh.is_watertight}, bounds={mesh.bounds.round(3).tolist()}, volume={mesh.volume:.1f} mm3")

    render.render_all(mesh, output_dir / render.RENDER_DIR_NAME)
    if problems:
        raise BuildProblemError("\n".join(problems))
    return coupon


def write_scad(coupon: models.CouponPlan, output_dir: pathlib.Path) -> pathlib.Path:
    """Write the OpenSCAD source (LF line ends) and return its path."""
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / SCAD_NAME
    path.write_bytes(scad.render_source(coupon, BUILD_COMMAND).encode("utf-8"))
    return path


if __name__ == "__main__":
    build_all()
