"""
Entry point: ``python -m lit_card_tray.solder_jig.build`` regenerates the solder jig's outputs in ``mechanical/``.

In order: the plan, the plan checks, the OpenSCAD source (``mechanical/cad/solder_jig.scad``), the export by OpenSCAD (a
3MF in ``build/solder_jig/``, converted to ``mechanical/stl/solder_jig.stl``), the mesh check, and three pictures in
``mechanical/renders/``. The build raises after writing everything if a check reports a problem. The checks of the parts
under the boards read ``placement.json`` of the driver board and of the controller board.
"""

import pathlib

import pydantic

from lit_card_tray import constants
from lit_card_tray.mechanical import openscad, paths
from lit_card_tray.solder_jig import checks, mesh_checks, models, plan, render, scad

BUILD_COMMAND: str = r".venv\Scripts\python -m lit_card_tray.solder_jig.build"
"""The command named in the header of the generated source."""

SCAD_NAME: str = f"{constants.SOLDER_JIG_NAME}.scad"
"""File name of the generated OpenSCAD source."""

STL_NAME: str = f"{constants.SOLDER_JIG_NAME}.stl"
"""File name of the exported binary STL."""


class OutputDirs(pydantic.BaseModel):
    """Where the build writes. The jig's files lie beside those of the other printed parts."""

    cad: pathlib.Path = paths.CAD_DIR
    """Folder of the generated OpenSCAD source."""
    stl: pathlib.Path = paths.STL_DIR
    """Folder of the exported STL."""
    renders: pathlib.Path = paths.RENDER_DIR
    """Folder of the pictures."""
    cache: pathlib.Path = paths.CACHE_DIR.parent / constants.SOLDER_JIG_CACHE_DIR
    """Folder of the 3MF that OpenSCAD exports (ignored by version control)."""


class BuildProblemError(RuntimeError):
    """Raised when a check of the solder jig reports a problem."""


def build_all(dirs: OutputDirs | None = None) -> models.SolderJigPlan:
    """Write the source, export the STL, check everything and draw the pictures; raise if any check reports a problem."""
    dirs = dirs or OutputDirs()
    jig = plan.build_plan()
    problems = checks.check_all(jig)
    print(f"plan checks: {'PASS' if not problems else 'FAIL'}")

    scad_path = write_scad(jig, dirs.cad)
    mesh = openscad.export_part(scad_path, dirs.stl / STL_NAME, dirs.cache)
    mesh_problems = mesh_checks.check_mesh(mesh, jig)
    problems += mesh_problems
    print(f"posts: {len(jig.posts)}, pedestals: {len(jig.pedestals)}, board face at z {jig.board_face_z:.2f}")
    print(f"mesh checks: {'PASS' if not mesh_problems else 'FAIL'}")
    print(f"mesh: watertight={mesh.is_watertight}, bounds={mesh.bounds.round(3).tolist()}, volume={mesh.volume:.1f} mm3")

    render.render_all(mesh, jig, dirs.renders)
    if problems:
        raise BuildProblemError("\n".join(problems))
    return jig


def write_scad(jig: models.SolderJigPlan, cad_dir: pathlib.Path) -> pathlib.Path:
    """Write the OpenSCAD source (LF line ends) and return its path."""
    cad_dir.mkdir(parents=True, exist_ok=True)
    path = cad_dir / SCAD_NAME
    path.write_bytes(scad.render_source(jig, BUILD_COMMAND).encode("utf-8"))
    return path


if __name__ == "__main__":
    build_all()
