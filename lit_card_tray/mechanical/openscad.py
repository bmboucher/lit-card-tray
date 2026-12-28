"""
Runs OpenSCAD and caches the meshes it exports.

OpenSCAD 2021.01 renders with CGAL, which is slow, so an export is skipped when
the SCAD sources and the export's defines hash to the same value as last time.
"""

import concurrent.futures
import hashlib
import os
import pathlib
import shutil
import subprocess

import trimesh

from lit_card_tray import constants
from lit_card_tray.mechanical import mesh_io
from lit_card_tray.mechanical import models as mech_models

_OPENSCAD_WARNING_MARKER: str = "WARNING"
_HASH_SUFFIX: str = ".hash"
_SCAD_PATTERN: str = "*.scad"


class OpenScadMissingError(RuntimeError):
    """Raised when no OpenSCAD executable can be found."""


class OpenScadFailedError(RuntimeError):
    """Raised when OpenSCAD fails or prints a warning."""


def find_executable() -> pathlib.Path:
    """The OpenSCAD console executable: the environment override, the default path, or PATH."""
    override = os.environ.get(constants.OPENSCAD_ENV_VAR)
    if override:
        if not pathlib.Path(override).is_file():
            raise OpenScadMissingError(
                f"{constants.OPENSCAD_ENV_VAR}={override} does not point to an OpenSCAD executable."
            )
        return pathlib.Path(override)
    default = pathlib.Path(constants.OPENSCAD_DEFAULT_PATH)
    if default.is_file():
        return default
    on_path = shutil.which("openscad.com") or shutil.which("openscad")
    if on_path:
        return pathlib.Path(on_path)
    raise OpenScadMissingError(
        "OpenSCAD was not found. Install OpenSCAD or set the "
        f"{constants.OPENSCAD_ENV_VAR} environment variable to the console executable "
        f"(default location: {constants.OPENSCAD_DEFAULT_PATH})."
    )


def is_available() -> bool:
    """Whether an OpenSCAD executable can be found."""
    try:
        find_executable()
    except OpenScadMissingError:
        return False
    return True


def sources_hash(cad_dir: pathlib.Path) -> str:
    """Hash of every .scad file under the CAD directory (line endings normalised)."""
    digest = hashlib.sha256()
    for path in sorted(cad_dir.rglob(_SCAD_PATTERN)):
        digest.update(path.relative_to(cad_dir).as_posix().encode("utf-8"))
        digest.update(path.read_bytes().replace(b"\r\n", b"\n"))
    return digest.hexdigest()


def export_part(scad_path: pathlib.Path, stl_path: pathlib.Path, cache_dir: pathlib.Path) -> trimesh.Trimesh:
    """Export a self-contained source of one part to a 3MF in the cache folder, write the mesh as a binary STL and
    return it."""
    job = mech_models.ExportJob(scad_file=scad_path, output=cache_dir / f"{scad_path.stem}.3mf")
    run_jobs([job], scad_path.parent)
    mesh = mesh_io.read_3mf(job.output)
    mesh.merge_vertices()
    mesh_io.write_binary_stl(mesh, stl_path)
    return mesh


def run_jobs(jobs: list[mech_models.ExportJob], cad_dir: pathlib.Path) -> list[pathlib.Path]:
    """Run every job whose cached output is stale, in parallel; return the output paths."""
    executable = find_executable()
    source_digest = sources_hash(cad_dir)
    stale = [job for job in jobs if not _is_fresh(job, source_digest)]
    with concurrent.futures.ThreadPoolExecutor(max_workers=os.cpu_count() or 1) as pool:
        futures = [pool.submit(_run_job, executable, job, source_digest) for job in stale]
        for future in futures:
            future.result()
    return [job.output for job in jobs]


###### PRIVATE ######


def _job_digest(job: mech_models.ExportJob, source_digest: str) -> str:
    inputs = "".join(hashlib.sha256(path.read_bytes()).hexdigest() for path in job.input_files if path.is_file())
    text = source_digest + job.scad_file.name + repr(sorted(job.defines.items())) + inputs
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _hash_path(job: mech_models.ExportJob) -> pathlib.Path:
    return job.output.with_name(job.output.name + _HASH_SUFFIX)


def _is_fresh(job: mech_models.ExportJob, source_digest: str) -> bool:
    hash_path = _hash_path(job)
    if not job.output.is_file() or not hash_path.is_file():
        return False
    return hash_path.read_text(encoding="utf-8") == _job_digest(job, source_digest)


def _run_job(executable: pathlib.Path, job: mech_models.ExportJob, source_digest: str) -> None:
    job.output.parent.mkdir(parents=True, exist_ok=True)
    _hash_path(job).unlink(missing_ok=True)
    command = [str(executable), "-o", str(job.output)]
    for name, value in job.defines.items():
        command += ["-D", f"{name}={value}"]
    command.append(str(job.scad_file))
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    log = result.stdout + result.stderr
    if result.returncode != 0 or _OPENSCAD_WARNING_MARKER in log or not job.output.is_file():
        raise OpenScadFailedError(f"OpenSCAD failed for {job.output.name}:\n{log}")
    _hash_path(job).write_text(_job_digest(job, source_digest), encoding="utf-8")
