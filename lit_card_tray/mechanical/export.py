"""
Entry point: ``python -m lit_card_tray.mechanical.export`` writes every file that comes straight from the OpenSCAD model.

In order: validates the layout, writes ``mechanical/cad/dimensions.scad``, exports the two printed pieces of the
regular tray and the three of the controller tray to ``mechanical/stl/`` (each in its print frame) and every part of the
two assemblies to ``build/mechanical/`` (cached; an export is skipped when the sources and the dimensions did not
change). Files in ``mechanical/stl/`` and in the cache that no longer correspond to a part are removed; the STL files of
the insert fit coupon, of the solder jig and of the bevel sanding jig, which their own builds write there, are kept.
"""

import pathlib

import trimesh

from lit_card_tray import constants
from lit_card_tray.bevel_jig import models as bevel_jig_models
from lit_card_tray.layout import checks
from lit_card_tray.mechanical import controller_parts, mesh_io, mesh_models, parts, paths, scad_dimensions

STL_SUFFIX: str = ".stl"
"""File extension of the printable pieces."""

KEPT_STL_NAMES: frozenset[str] = frozenset(
    f"{name}{STL_SUFFIX}"
    for name in (
        constants.INSERT_COUPON_NAME,
        constants.SOLDER_JIG_NAME,
        *(f"{constants.BEVEL_JIG_NAME}_{part.value}" for part in bevel_jig_models.Part),
    )
)
"""STL files in ``mechanical/stl/`` that another build writes (the insert fit coupon, the solder jig and the parts of the
bevel sanding jig) and that are left alone."""

KEPT_CACHE_PREFIXES: tuple[str, ...] = ("detailed_",)
"""Cached meshes with these name prefixes belong to other steps of the build and are left alone."""

_HASH_SUFFIX: str = ".hash"


def export_all() -> mesh_models.ExportedMeshes:
    """Validate the layout, write the dimensions, export every mesh and the STL files; return the loaded meshes of the regular tray."""
    checks.validate()
    scad_dimensions.write_dimensions(paths.CAD_DIR / scad_dimensions.DIMENSIONS_FILE_NAME, paths.PCB_DIR)
    meshes = parts.export_all(paths.CAD_DIR, paths.CACHE_DIR)
    write_stls(meshes, paths.STL_DIR)
    controller = controller_parts.export_all(paths.CAD_DIR, paths.CACHE_DIR)
    write_named_stls(controller.printed, paths.STL_DIR)
    remove_stale_files(paths.STL_DIR, paths.CACHE_DIR)
    return meshes


def write_stls(meshes: mesh_models.ExportedMeshes, stl_dir: pathlib.Path) -> list[pathlib.Path]:
    """Write the two printed pieces of the regular tray as binary STL files; return their paths."""
    return write_named_stls(meshes.printed, stl_dir)


def write_named_stls(printed: dict[str, trimesh.Trimesh], stl_dir: pathlib.Path) -> list[pathlib.Path]:
    """Write printed pieces, by name, as binary STL files; return their paths."""
    written: list[pathlib.Path] = []
    for name, mesh in printed.items():
        path = stl_dir / f"{name}{STL_SUFFIX}"
        mesh_io.write_binary_stl(mesh, path)
        written.append(path)
    return written


def remove_stale_files(stl_dir: pathlib.Path, cache_dir: pathlib.Path) -> list[pathlib.Path]:
    """Delete the STL files and cached meshes that no longer belong to a printed piece or an assembly part."""
    keep_stl = {f"{name}{STL_SUFFIX}" for name in (*parts.printed_piece_names(), *controller_parts.printed_piece_names())}
    keep_stl |= KEPT_STL_NAMES
    jobs = [*parts.export_jobs(paths.CAD_DIR, cache_dir), *controller_parts.export_jobs(paths.CAD_DIR, cache_dir)]
    keep_cache = {job.output.name for job in jobs}
    keep_cache |= {name + _HASH_SUFFIX for name in keep_cache}
    removed: list[pathlib.Path] = []
    for path in sorted(stl_dir.glob(f"*{STL_SUFFIX}")):
        if path.name not in keep_stl:
            path.unlink()
            removed.append(path)
    for path in sorted(cache_dir.iterdir()):
        stale = path.name not in keep_cache and not path.name.startswith(KEPT_CACHE_PREFIXES)
        if path.is_file() and stale:
            path.unlink()
            removed.append(path)
    return removed


def main() -> None:
    """Run the export and print one line per printed piece."""
    meshes = export_all()
    controller = controller_parts.export_all(paths.CAD_DIR, paths.CACHE_DIR)
    for name, mesh in (*meshes.printed.items(), *controller.printed.items()):
        low, high = mesh.bounds
        print(
            f"{name}: watertight={mesh.is_watertight} volume={mesh.volume:.1f} mm^3 "
            f"X {low[0]:.3f}..{high[0]:.3f} Y {low[1]:.3f}..{high[1]:.3f} Z {low[2]:.3f}..{high[2]:.3f}"
        )
    piece_count = len(meshes.printed) + len(controller.printed)
    print(f"exported {piece_count} printed pieces and {len(meshes.assembly) + len(controller.assembly)} assembly parts")


if __name__ == "__main__":
    main()
