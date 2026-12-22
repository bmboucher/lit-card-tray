"""
Locating KiCad and running its tools (``kicad-cli`` and the bundled Python worker).

The installation directory comes from ``constants.KICAD_DEFAULT_INSTALL_DIR``
unless the environment variable named by ``constants.KICAD_INSTALL_DIR_ENV``
is set. Nothing in this module starts the KiCad GUI.
"""

import collections.abc
import contextlib
import json
import os
import pathlib
import subprocess
import sys
import tempfile

import pydantic

from lit_card_tray import constants
from lit_card_tray.pcb import models

_CLI_RELATIVE_PATH: str = "bin/kicad-cli.exe"
_PYTHON_RELATIVE_PATH: str = "bin/python.exe"
_SHARE_RELATIVE_PATH: str = "share/kicad"
_WORKER_PATH: pathlib.Path = pathlib.Path(__file__).with_name("worker.py")
_LOCK_PATTERN: str = "~*.lck"


class KicadError(RuntimeError):
    """KiCad is missing, or one of its tools failed."""


def install_dir() -> pathlib.Path:
    """The KiCad installation directory; raises ``KicadError`` with instructions if it does not exist."""
    directory = pathlib.Path(os.environ.get(constants.KICAD_INSTALL_DIR_ENV, constants.KICAD_DEFAULT_INSTALL_DIR))
    if not (directory / _CLI_RELATIVE_PATH).is_file():
        raise KicadError(
            f"KiCad 10 was not found at {directory}. Install it, or set the "
            f"{constants.KICAD_INSTALL_DIR_ENV} environment variable to its installation directory."
        )
    return directory


def is_available() -> bool:
    """Whether KiCad can be found (used by tests to skip cleanly)."""
    try:
        install_dir()
    except KicadError:
        return False
    return True


def share_dir() -> pathlib.Path:
    """KiCad's shared data directory (standard symbols, footprints, 3D models)."""
    return install_dir() / _SHARE_RELATIVE_PATH


def run_cli(arguments: list[str], *, allowed_return_codes: tuple[int, ...] = (0,)) -> subprocess.CompletedProcess[str]:
    """Run ``kicad-cli`` and return the finished process; raise ``KicadError`` on an unexpected exit code."""
    command = [str(install_dir() / _CLI_RELATIVE_PATH), *arguments]
    return _run(command, allowed_return_codes)


def run_worker[AnswerT: pydantic.BaseModel](
    request: models.WorkerRequest, answer_type: type[AnswerT]
) -> AnswerT:
    """Run the worker script under KiCad's Python and parse its JSON answer."""
    with tempfile.TemporaryDirectory() as scratch:
        scratch_dir = pathlib.Path(scratch)
        answer_path = scratch_dir / "answer.json"
        request_path = scratch_dir / "request.json"
        request.output_path = str(answer_path)
        request_path.write_text(request.model_dump_json(), encoding="utf-8")
        command = [str(install_dir() / _PYTHON_RELATIVE_PATH), "-P", str(_WORKER_PATH), str(request_path)]
        _run(command, (0,))
        if not answer_path.is_file():
            raise KicadError(f"the KiCad worker produced no answer for {request.command}")
        return answer_type.model_validate(json.loads(answer_path.read_text(encoding="utf-8")))


@contextlib.contextmanager
def project_lock_guard(project_dir: pathlib.Path) -> collections.abc.Generator[None]:
    """Remove the project lock files that KiCad runs inside the block leave behind.

    A lock file that existed before the block is not ours: it is kept and a warning is printed.
    """
    project_dir.mkdir(parents=True, exist_ok=True)
    existing = set(project_dir.glob(_LOCK_PATTERN))
    for lock in sorted(existing):
        print(f"warning: {lock} existed before the build (is KiCad open on this project?); leaving it", file=sys.stderr)
    try:
        yield
    finally:
        for lock in set(project_dir.glob(_LOCK_PATTERN)) - existing:
            lock.unlink(missing_ok=True)


###### PRIVATE ######


def _run(command: list[str], allowed_return_codes: tuple[int, ...]) -> subprocess.CompletedProcess[str]:
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=constants.KICAD_TOOL_TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        raise KicadError(f"timed out: {' '.join(command)}") from error
    if completed.returncode not in allowed_return_codes:
        raise KicadError(
            f"{' '.join(command)} exited with {completed.returncode}\n{completed.stdout}\n{completed.stderr}"
        )
    return completed
