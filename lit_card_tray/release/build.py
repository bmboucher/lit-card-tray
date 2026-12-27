"""
Entry point: ``python -m lit_card_tray.release.build --version 1.0.0`` writes
``dist/lit-card-tray-<version>.zip`` and its ``.sha256`` file.

The existing outputs are packaged; ``--rebuild`` runs every generator first. Both firmwares are always rebuilt, because
the jig firmware holds copies of their images, so that no image can be older than its source. The archive is deterministic: the same input files give the same bytes.
"""

import argparse
import collections.abc
import hashlib
import io
import pathlib
import sys
import tempfile
import zipfile

import pydantic

from lit_card_tray import constants
from lit_card_tray.release import generators, instructions, manifest, models

PROJECT_ROOT: pathlib.Path = pathlib.Path(__file__).resolve().parents[2]
"""The project folder."""

type JigStager = collections.abc.Callable[[pathlib.Path, pathlib.Path], None]
"""Fills the folder given second with the jig firmware of the project given first."""

type FirmwareBuilder = collections.abc.Callable[[pathlib.Path], None]
"""Compiles a firmware of the project given."""

_README_NAME = "README.txt"
_FORBIDDEN_NAMES = ("wifi_config.py", "jig_key.txt", "jig_host.txt", "board.txt")
_FORBIDDEN_FOLDER = "local"
_FORBIDDEN_SUFFIXES = (".uf2", ".3mf", ".elf")
_BINARY_SUFFIXES = (".bin", ".hex")
_OWN_BINARIES = (manifest.FIRMWARE_HEX_NAME, manifest.CONTROLLER_HEX_NAME, *manifest.JIG_IMAGE_NAMES)
_ZIP_TIMESTAMP = (1980, 1, 1, 0, 0, 0)
_ZIP_UNIX_SYSTEM = 3
_ZIP_PERMISSIONS = 0o100644 << 16
_ZIP_COMPRESSION_LEVEL = 9


class ReleaseError(RuntimeError):
    """The release cannot be built; the message lists every problem found."""


def build_release(
    options: models.ReleaseOptions,
    project_root: pathlib.Path = PROJECT_ROOT,
    stage_jig: JigStager = generators.stage_jig_firmware,
    build_controller: FirmwareBuilder = generators.build_controller_firmware,
) -> models.ReleaseResult:
    """Collect and verify the files, then write the archive and its checksum; nothing is written on failure."""
    if options.rebuild:
        generators.rebuild_all(project_root)

    files, problems = _collect_files(project_root, stage_jig, build_controller)
    problems += _forbidden_problems(files)
    if problems:
        raise ReleaseError("the release was not built:\n" + "\n".join(f"- {problem}" for problem in problems))

    readme = instructions.render(options.version, manifest.FIRMWARE_HEX_NAME, manifest.CONTROLLER_HEX_NAME)
    files.append(models.PackagedFile(destination=_README_NAME, content=readme.encode("utf-8")))

    top_folder = f"{constants.PROJECT_SLUG}-{options.version}"
    archive_path = project_root / constants.RELEASE_OUTPUT_DIR / f"{top_folder}.zip"
    return _write_release(archive_path, _archive_bytes(top_folder, files))


def main(arguments: list[str] | None = None) -> int:
    """Build the release named on the command line; returns the process exit code."""
    parser = argparse.ArgumentParser(description="Package the files needed to replicate the hardware.")
    parser.add_argument("--version", required=True, help="release version, X.Y.Z with an optional -suffix")
    parser.add_argument("--rebuild", action="store_true", help="run every generator before packaging")
    try:
        options = models.ReleaseOptions.model_validate(vars(parser.parse_args(arguments)))
    except pydantic.ValidationError:
        parser.error("--version must be X.Y.Z with an optional -suffix, for example 1.0.0 or 1.0.0-rc1")

    try:
        result = build_release(options)
    except (ReleaseError, generators.GeneratorError) as error:
        print(error, file=sys.stderr)
        return 1
    print(f"wrote {result.archive}\nwrote {result.checksum}\nSHA-256 {result.digest}")
    return 0


###### PRIVATE #######

#### Collecting ####

def _collect_files(
    project_root: pathlib.Path, stage_jig: JigStager, build_controller: FirmwareBuilder
) -> tuple[list[models.PackagedFile], list[str]]:
    """The files found and the problems with those that were not."""
    files: list[models.PackagedFile] = []
    problems: list[str] = []

    try:
        build_controller(project_root)
    except generators.GeneratorError as error:
        problems.append(f"the controller firmware could not be built: {error}")

    # Staging rebuilds both firmwares, so it runs before the hex files of the allowlist are read.
    with tempfile.TemporaryDirectory() as temporary:
        stage_dir = pathlib.Path(temporary) / "test_jig"
        try:
            stage_jig(project_root, stage_dir)
        except generators.GeneratorError as error:
            problems.append(f"the jig firmware could not be staged: {error}")
        else:
            staged, stage_problems = _collect_staged(stage_dir)
            files += staged
            problems += stage_problems

    for item in [*manifest.release_items(), *_extra_license_items(project_root)]:
        source = project_root / item.source
        hint = f" (generate it with: {item.generator})" if item.generator else ""
        if not source.is_file():
            problems.append(f"missing: {item.source}{hint}")
        elif not (content := source.read_bytes()):
            problems.append(f"empty: {item.source}{hint}")
        else:
            files.append(models.PackagedFile(destination=item.destination, content=content))
    return files, problems


def _extra_license_items(project_root: pathlib.Path) -> list[models.ReleaseItem]:
    """Licence texts that the allowlist does not name."""
    listed = {item.source for item in manifest.release_items()}
    names = (f"{manifest.LICENSE_DIR}/{path.name}" for path in (project_root / manifest.LICENSE_DIR).glob("*.txt"))
    return [models.ReleaseItem(source=name, destination=name) for name in sorted(names) if name not in listed]


def _collect_staged(stage_dir: pathlib.Path) -> tuple[list[models.PackagedFile], list[str]]:
    paths = {path.relative_to(stage_dir).as_posix(): path for path in stage_dir.rglob("*") if path.is_file()}
    problems = [
        f"the staged jig firmware lacks {name}" for name in manifest.JIG_REQUIRED_FILES if name not in paths
    ]

    files: list[models.PackagedFile] = []
    for name, path in sorted(paths.items()):
        content = path.read_bytes()
        if name in manifest.JIG_REQUIRED_FILES and not content:
            problems.append(f"empty: {name} of the staged jig firmware")
        elif name not in manifest.JIG_REQUIRED_FILES and not _is_package_source(name):
            problems.append(f"unexpected file in the staged jig firmware: {name}")
        files.append(models.PackagedFile(destination=f"{manifest.JIG_STAGE_DESTINATION}/{name}", content=content))
    return files, problems


def _is_package_source(name: str) -> bool:
    """A module of the jig program or of its PC tools."""
    folders = (f"{manifest.JIG_PACKAGE_NAME}/", f"{manifest.JIG_TOOLS_NAME}/")
    return name.startswith(folders) and name.endswith(".py")


def _forbidden_problems(files: list[models.PackagedFile]) -> list[str]:
    """Credentials and third-party firmware must never be published."""
    problems: list[str] = []
    for packaged in files:
        path = pathlib.PurePosixPath(packaged.destination)
        suffix = path.suffix.lower()
        foreign_binary = suffix in _BINARY_SUFFIXES and path.name not in _OWN_BINARIES
        private = path.name.lower() in _FORBIDDEN_NAMES or _FORBIDDEN_FOLDER in (part.lower() for part in path.parts)
        if private or suffix in _FORBIDDEN_SUFFIXES or foreign_binary:
            problems.append(f"must not be published: {packaged.destination}")
    return problems


#### Writing ####

def _archive_bytes(top_folder: str, files: list[models.PackagedFile]) -> bytes:
    """A zip with sorted entries and fixed metadata."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for packaged in sorted(files, key=lambda entry: entry.destination):
            info = zipfile.ZipInfo(f"{top_folder}/{packaged.destination}", date_time=_ZIP_TIMESTAMP)
            info.create_system = _ZIP_UNIX_SYSTEM
            info.external_attr = _ZIP_PERMISSIONS
            archive.writestr(info, packaged.content, zipfile.ZIP_DEFLATED, _ZIP_COMPRESSION_LEVEL)
    return buffer.getvalue()


def _write_release(archive_path: pathlib.Path, content: bytes) -> models.ReleaseResult:
    digest = hashlib.sha256(content).hexdigest()
    checksum_path = archive_path.with_name(f"{archive_path.name}.sha256")
    archive_path.parent.mkdir(parents=True, exist_ok=True)
    _write_atomically(archive_path, content)
    _write_atomically(checksum_path, f"{digest}  {archive_path.name}\n".encode("ascii"))
    return models.ReleaseResult(archive=archive_path, checksum=checksum_path, digest=digest)


def _write_atomically(path: pathlib.Path, content: bytes) -> None:
    """Write under a temporary name and rename, so that no partial file is left behind."""
    temporary = path.with_name(f"{path.name}.tmp")
    try:
        temporary.write_bytes(content)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    sys.exit(main())
