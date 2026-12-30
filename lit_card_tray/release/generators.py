"""Runs the programs that create the files of a release, each as a subprocess."""

import concurrent.futures
import pathlib
import subprocess
import sys

_BOARD_MODULE = "lit_card_tray.pcb.build"
_SEQUENTIAL_STEPS: tuple[tuple[str, ...], ...] = (
    (_BOARD_MODULE, "led_board"),
    (_BOARD_MODULE, "driver_board"),
    (_BOARD_MODULE, "controller_board"),
)
_CONCURRENT_STEPS: tuple[tuple[str, ...], ...] = (
    ("lit_card_tray.mechanical.build",),
    (_BOARD_MODULE, "test_jig"),
    ("lit_card_tray.jig.build",),
    ("lit_card_tray.dividers.build",),
    ("lit_card_tray.bevel_jig.build",),
    ("lit_card_tray.solder_jig.build",),
)
_DEPLOY_SCRIPT = pathlib.PurePosixPath("firmware/test_jig/tools/deploy.py")
_CONTROLLER_BUILD_SCRIPT = pathlib.PurePosixPath("firmware/controller/tools/build.py")


class GeneratorError(RuntimeError):
    """A generator program failed."""


def rebuild_all(project_root: pathlib.Path) -> None:
    """
    Run every generator. The three assembled boards come first, one after the other, because the mechanical build reads
    their outputs; the remaining six are independent and run at the same time.
    """
    for step in _SEQUENTIAL_STEPS:
        _run_module(step, project_root)

    with concurrent.futures.ThreadPoolExecutor(max_workers=len(_CONCURRENT_STEPS)) as pool:
        futures = [pool.submit(_run_module, step, project_root) for step in _CONCURRENT_STEPS]
        errors = [str(error) for future in futures if (error := future.exception()) is not None]
    if errors:
        raise GeneratorError("\n".join(errors))


def build_controller_firmware(project_root: pathlib.Path) -> None:
    """Compile the controller firmware."""
    _run([sys.executable, str(project_root / _CONTROLLER_BUILD_SCRIPT)], project_root)


def stage_jig_firmware(project_root: pathlib.Path, stage_dir: pathlib.Path) -> None:
    """Fill ``stage_dir`` with the jig program, its tools and freshly built images; no key or WiFi settings."""
    command = [sys.executable, str(project_root / _DEPLOY_SCRIPT), "--release-dir", str(stage_dir)]
    _run(command, project_root)


###### PRIVATE #######

def _run_module(step: tuple[str, ...], project_root: pathlib.Path) -> None:
    _run([sys.executable, "-m", *step], project_root)


def _run(command: list[str], project_root: pathlib.Path) -> None:
    completed = subprocess.run(command, cwd=project_root)
    if completed.returncode != 0:
        raise GeneratorError(f"command failed ({completed.returncode}): {' '.join(command)}")
