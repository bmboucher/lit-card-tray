"""
Collects the files of the Pico program and fills the folders for a USB deploy and for a release. No key, WiFi
setting or anything under ``local/`` is ever copied.
"""

import hashlib
import pathlib
import shutil
import tomllib

from jig_tools import constants, models

_ID_LENGTH = 16
_VERSION_NAME = f"{constants.PACKAGE_NAME}/version.py"
_STAGE_MARK = b"Identification of the program, written by staging."
_VERSION_TEMPLATE = '''"""Identification of the program, written by staging."""

ID = "{program_id}"
"""Identifier of the program files."""
PROJECT = "{project}"
"""Version of the project the program was staged from."""
'''


def program_files(layout: models.Layout) -> dict[str, bytes]:
    """The program by relative path: every module of the package, with a generated ``version.py``."""
    files = _sources(layout.jig_dir, layout.package_dir)
    files.pop(_VERSION_NAME, None)
    version = _VERSION_TEMPLATE.format(program_id=program_id(files), project=_project_version(layout))
    files[_VERSION_NAME] = version.encode("utf-8")
    return dict(sorted(files.items()))


def program_id(files: dict[str, bytes]) -> str:
    """Identifier of a program: a hash over the names and contents, leaving ``version.py`` out."""
    digest = hashlib.sha256()
    for name, content in sorted(files.items()):
        if name != _VERSION_NAME:
            digest.update(f"{name}\n{hashlib.sha256(content).hexdigest()}\n".encode("utf-8"))
    return digest.hexdigest()[:_ID_LENGTH]


def stage_pico(layout: models.Layout, stage_dir: pathlib.Path, images: dict[str, bytes],
               board: str | None = None) -> None:
    """Fill the folder with what a USB deploy copies (apart from the private files), removing what was there."""
    _empty(layout, stage_dir)
    for name, content in program_files(layout).items():
        _write(stage_dir / constants.SLOT_DIR / name, content)
    _write(stage_dir / constants.MAIN_NAME, (layout.jig_dir / constants.MAIN_NAME).read_bytes())
    _write_images(stage_dir, images)
    if board is not None:
        _write(stage_dir / constants.BOARD_FILE, board.encode("ascii"))


def stage_release(layout: models.Layout, release_dir: pathlib.Path, images: dict[str, bytes]) -> None:
    """
    Fill the folder with the source layout of a release: program, boot stage, tools, example and images. The folder
    must be new, empty or an earlier stage, and within the jig folder only its ``build``.
    """
    _check_release_dir(layout, release_dir)
    _empty(layout, release_dir)
    files = program_files(layout) | _sources(layout.jig_dir, layout.tools_dir)
    for name in (constants.MAIN_NAME, f"{constants.PACKAGE_NAME}/{constants.WIFI_EXAMPLE_NAME}"):
        files[name] = (layout.jig_dir / name).read_bytes()
    for name, content in files.items():
        _write(release_dir / name, content)
    _write_images(release_dir, images)


###### PRIVATE #######

def _sources(jig_dir: pathlib.Path, folder: pathlib.Path) -> dict[str, bytes]:
    return {
        path.relative_to(jig_dir).as_posix(): path.read_bytes()
        for path in sorted(folder.rglob("*.py"))
        if path.name.lower() not in constants.NEVER_STAGED and constants.LOCAL_DIR not in path.relative_to(jig_dir).parts
    }


def _project_version(layout: models.Layout) -> str:
    """From pyproject.toml; in a release, from the version.py that staging wrote."""
    project_file = layout.jig_dir.parent.parent / "pyproject.toml"
    if project_file.is_file():
        return str(tomllib.loads(project_file.read_text(encoding="utf-8"))["project"]["version"])
    version_file = layout.jig_dir / _VERSION_NAME
    lines = version_file.read_text(encoding="utf-8").splitlines() if version_file.is_file() else []
    return next((line.split('"')[1] for line in lines if line.startswith('PROJECT = "')), "")


def _check_release_dir(layout: models.Layout, folder: pathlib.Path) -> None:
    """The folder is emptied, so it must not hold anything that staging did not put there."""
    target, jig_dir = folder.resolve(), layout.jig_dir.resolve()
    if jig_dir.is_relative_to(target):
        return  # refused by _empty
    if target.is_relative_to(jig_dir) and not target.is_relative_to(layout.build_dir.resolve()):
        raise ValueError(f"{folder} is inside the jig folder and cannot be used for staging")
    if folder.exists() and (not folder.is_dir() or (any(folder.iterdir()) and not _is_earlier_stage(folder))):
        raise ValueError(f"{folder} is not empty and does not look like an earlier stage; choose another folder")


def _is_earlier_stage(folder: pathlib.Path) -> bool:
    """Staging's version.py is there, and every file is one that a stage holds."""
    version_file = folder / _VERSION_NAME
    if not version_file.is_file() or _STAGE_MARK not in version_file.read_bytes():
        return False
    others = {constants.MAIN_NAME, f"{constants.PACKAGE_NAME}/{constants.WIFI_EXAMPLE_NAME}",
              *(f"{constants.IMAGES_DIR}/{board}.bin" for board in constants.BOARDS)}
    for path in folder.rglob("*"):
        if path.is_dir() or "__pycache__" in path.parts:
            continue
        name = path.relative_to(folder).as_posix()
        source = name.startswith((f"{constants.PACKAGE_NAME}/", "tools/")) and name.endswith(".py")
        private = path.name.lower() in constants.NEVER_STAGED
        if private or not (source or name in others):
            return False
    return True


def _empty(layout: models.Layout, folder: pathlib.Path) -> None:
    if layout.jig_dir.resolve().is_relative_to(folder.resolve()):
        raise ValueError(f"{folder} holds the jig folder itself and cannot be used for staging")
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)


def _write_images(folder: pathlib.Path, images: dict[str, bytes]) -> None:
    for board, data in images.items():
        _write(folder / constants.IMAGES_DIR / f"{board}.bin", data)


def _write(path: pathlib.Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
