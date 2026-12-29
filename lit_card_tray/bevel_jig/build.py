"""
Entry point: ``python -m lit_card_tray.bevel_jig.build`` regenerates the bevel sanding jig's outputs in ``mechanical/``.

In order: the plan, the plan checks, the OpenSCAD source (``mechanical/cad/bevel_jig_parts.scad``), the export of the
five parts and the two stop bar words by OpenSCAD (3MF files in ``build/bevel_jig/``, converted to
``mechanical/stl/bevel_jig_*.stl``), a second export of plain references of the texts to a temporary folder, the mesh
checks and three pictures in ``mechanical/renders/``. The build raises after writing everything if a check fails.
"""

import pathlib

import pydantic
import trimesh

from lit_card_tray import constants
from lit_card_tray.bevel_jig import checks, mesh_checks, models, plan, reference, render, scad, section
from lit_card_tray.mechanical import mesh_io, openscad, paths
from lit_card_tray.mechanical import models as mech_models

BUILD_COMMAND: str = r".venv\Scripts\python -m lit_card_tray.bevel_jig.build"
"""The command named in the header of the generated source."""

SCAD_NAME: str = f"{constants.BEVEL_JIG_NAME}_parts.scad"
"""File name of the generated OpenSCAD source."""


class OutputDirs(pydantic.BaseModel):
    """Where the build writes. The jig's files lie beside those of the other printed parts."""

    cad: pathlib.Path = paths.CAD_DIR
    """Folder of the generated OpenSCAD source."""
    stl: pathlib.Path = paths.STL_DIR
    """Folder of the exported STL files."""
    renders: pathlib.Path = paths.RENDER_DIR
    """Folder of the three pictures."""
    cache: pathlib.Path = paths.CACHE_DIR.parent / constants.BEVEL_JIG_CACHE_DIR
    """Folder of the 3MF files that OpenSCAD exports (ignored by version control)."""


class BuildProblemError(RuntimeError):
    """Raised when a check of the jig fails."""


def stl_name(part: models.Part) -> str:
    """File name of a part's STL."""
    return f"{constants.BEVEL_JIG_NAME}_{part.value}.stl"


def build_all(dirs: OutputDirs | None = None) -> models.JigPlan:
    """Write the source, export the STL files, check everything and draw the pictures; raise if any check fails."""
    dirs = dirs or OutputDirs()
    jig = plan.build_plan()
    results = checks.check_all(jig)
    _report(results)

    meshes = export_parts(write_scad(jig, dirs.cad), dirs)
    mesh_results = mesh_checks.check_all(jig, meshes, reference.export_shapes())
    _report(mesh_results)
    for part, mesh in meshes.items():
        print(f"{stl_name(part)}: bounds {mesh.bounds.round(3).tolist()}, volume {mesh.volume:.0f} mm3")

    render.render_all(jig, meshes, dirs.renders)
    section.render(jig, dirs.renders)
    failed = [result.line for result in [*results, *mesh_results] if not result.passed]
    if failed:
        raise BuildProblemError("\n".join(failed))
    return jig


def write_scad(jig: models.JigPlan, cad_dir: pathlib.Path) -> pathlib.Path:
    """Write the OpenSCAD source (LF line ends) and return its path."""
    cad_dir.mkdir(parents=True, exist_ok=True)
    path = cad_dir / SCAD_NAME
    path.write_bytes(scad.render_source(jig, BUILD_COMMAND).encode("utf-8"))
    return path


def export_parts(
    scad_path: pathlib.Path, dirs: OutputDirs, parts: tuple[models.Part, ...] = tuple(models.Part)
) -> dict[models.Part, trimesh.Trimesh]:
    """Export the parts (all, unless given) with OpenSCAD, write the STL files and return the meshes."""
    jobs = {
        part: mech_models.ExportJob(
            scad_file=scad_path,
            output=dirs.cache / f"{constants.BEVEL_JIG_NAME}_{part.value}.3mf",
            defines={"part": f'"{part.value}"'},
        )
        for part in parts
    }
    openscad.run_jobs(list(jobs.values()), scad_path.parent)
    meshes: dict[models.Part, trimesh.Trimesh] = {}
    for part, job in jobs.items():
        mesh = mesh_io.read_3mf(job.output)
        mesh.merge_vertices()  # pyright: ignore[reportUnknownMemberType]
        mesh_io.write_binary_stl(mesh, dirs.stl / stl_name(part))
        meshes[part] = mesh
    return meshes


###### PRIVATE ######


def _report(results: list[models.CheckResult]) -> None:
    for result in results:
        print(result.line)


if __name__ == "__main__":
    build_all()
