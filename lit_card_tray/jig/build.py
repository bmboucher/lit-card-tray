"""
Entry point: ``python -m lit_card_tray.jig.build`` regenerates the spacer's outputs in ``mechanical/jig/``.

In order: the plan from the driver board's contact table, the plan checks, the OpenSCAD source
(``mechanical/jig/test_jig_spacer.scad``), the export by OpenSCAD (a 3MF in ``build/jig/``, which keeps six decimals,
converted to ``mechanical/jig/test_jig_spacer.stl``), the mesh check, and two pictures in ``mechanical/jig/renders/``.
The build raises after writing everything if a check reports a problem.
"""

import pathlib

import trimesh

from lit_card_tray import constants
from lit_card_tray.jig import checks, models, render, scad, spacer
from lit_card_tray.mechanical import mesh_io, openscad, paths
from lit_card_tray.mechanical import models as mech_models

OUTPUT_DIR: pathlib.Path = paths.MECHANICAL_DIR / constants.TEST_JIG_OUTPUT_DIR
"""Folder of the generated spacer files."""

CACHE_DIR: pathlib.Path = paths.CACHE_DIR.parent / constants.TEST_JIG_OUTPUT_DIR
"""Folder of the 3MF that OpenSCAD exports (ignored by version control)."""

BUILD_COMMAND: str = r".venv\Scripts\python -m lit_card_tray.jig.build"
"""The command named in the header of the generated source."""

SCAD_NAME: str = f"{constants.TEST_JIG_SPACER_NAME}.scad"
"""File name of the generated OpenSCAD source."""

STL_NAME: str = f"{constants.TEST_JIG_SPACER_NAME}.stl"
"""File name of the exported binary STL."""

MESH_NAME: str = f"{constants.TEST_JIG_SPACER_NAME}.3mf"
"""File name of the 3MF that OpenSCAD exports into the cache folder."""


class BuildProblemError(RuntimeError):
    """Raised when a check of the spacer reports a problem."""


def build_all(output_dir: pathlib.Path = OUTPUT_DIR, cache_dir: pathlib.Path = CACHE_DIR) -> models.SpacerPlan:
    """Write the source, export the STL, check everything and draw the pictures; raise if any check reports a problem."""
    plan = spacer.build_plan()
    problems = checks.check_all(plan)
    print(f"plan checks: {'PASS' if not problems else 'FAIL'}")

    scad_path = write_scad(plan, output_dir)
    mesh = export_stl(scad_path, output_dir / STL_NAME, cache_dir)
    mesh_problems = checks.check_mesh(mesh, plan)
    problems += mesh_problems
    print_summary(plan, mesh, mesh_problems)

    render.render_all(mesh, output_dir / render.RENDER_DIR_NAME)
    if problems:
        raise BuildProblemError("\n".join(problems))
    return plan


def write_scad(plan: models.SpacerPlan, output_dir: pathlib.Path) -> pathlib.Path:
    """Write the OpenSCAD source (LF line ends) and return its path."""
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / SCAD_NAME
    path.write_bytes(scad.render_source(plan, BUILD_COMMAND).encode("utf-8"))
    return path


def export_stl(scad_path: pathlib.Path, stl_path: pathlib.Path, cache_dir: pathlib.Path) -> trimesh.Trimesh:
    """Export the source with OpenSCAD to a 3MF, write the mesh as a binary STL and return it."""
    job = mech_models.ExportJob(scad_file=scad_path, output=cache_dir / MESH_NAME)
    openscad.run_jobs([job], scad_path.parent)
    mesh = mesh_io.read_3mf(job.output)
    mesh.merge_vertices()
    mesh_io.write_binary_stl(mesh, stl_path)
    return mesh


def print_summary(plan: models.SpacerPlan, mesh: trimesh.Trimesh, mesh_problems: list[str]) -> None:
    """Print the feature counts, the thinnest wall and the mesh figures."""
    wall = checks.smallest_wall(plan)
    slots = [slot for slot in plan.counterbores if slot.joins]
    print(f"guide holes: {len(plan.pins)}")
    print(f"counterbores: {len(plan.counterbores) - len(slots)} round, {len(slots)} joined slots")
    faces = [hole.face for hole in plan.inserts]
    print(
        f"insert holes: {faces.count(models.InsertFace.POCKET_FLOOR)} from the pocket floor, "
        f"{faces.count(models.InsertFace.UNDERSIDE)} from the underside"
    )
    print(f"reliefs: {len(plan.reliefs)}")
    print(f"smallest wall: {wall.thickness:.3f} mm between {wall.first} and {wall.second}")
    print(f"mesh checks: {'PASS' if not mesh_problems else 'FAIL'}")
    print(f"mesh: watertight={mesh.is_watertight}, bounds={mesh.bounds.round(3).tolist()}, volume={mesh.volume:.1f} mm3")


if __name__ == "__main__":
    build_all()
