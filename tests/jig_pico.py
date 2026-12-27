"""
A virtual Pico for the joining and update tests. The real boot stage (``main.py``) runs with fake ``machine``, ``sys``
and ``time`` modules; the program it starts is the real ``app.App`` and server on a loopback port around a simulated
jig, with the program identifier of the chosen slot. ``jig.py`` runs as a real process from a copy of the jig folder.

A slot whose ``app.py`` holds ``RAISES`` fails while loading; one that holds ``HANGS`` is reset by the watchdog.
"""

import builtins
import collections.abc
import importlib
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time
import types
import typing

import pydantic
import pytest

from jig_firmware import limits, version, web_server
from jig_tools import constants, models, staging
from tests import jig_fakes, jig_sim

JIG_DIR = pathlib.Path(__file__).resolve().parents[1] / "firmware" / "test_jig"
KEY = bytes(range(32))
RAISES = "# simulated: raises while loading"
HANGS = "# simulated: hangs while loading"
PRIVATE_TEXT = b"SSID = 'not a real network'\nPASSWORD = 'never-to-be-sent'\n"
_BOOT_LIMIT = 8
WATCHDOG_LIMITS_MS = (16777, 8388)
"""Longest watchdog time of MicroPython 1.29, and of 1.26 to 1.28."""
watchdog_limit_ms = WATCHDOG_LIMITS_MS[0]
"""The limit that the fake watchdog of the boot stage enforces."""
_COMMAND_LIMIT_S = 120.0


class Booted(pydantic.BaseModel):
    """What one run of the boot stage did."""

    slot: str | None = None
    """Slot whose program it started; None for maintenance mode."""
    pending: bool = False
    boot_stage: int = 0
    reset: bool = False
    path: list[str] = pydantic.Field(default_factory=list[str])
    watchdogs: list[int] = pydantic.Field(default_factory=list[int])
    pins: dict[int, int] = pydantic.Field(default_factory=dict[int, int])
    """Levels of the pins that were made outputs."""
    pauses_s: list[float] = pydantic.Field(default_factory=list[float])
    printed: list[str] = pydantic.Field(default_factory=list[str])
    memory_writes: dict[int, int] = pydantic.Field(default_factory=dict[int, int])
    interrupted: bool = False


def boot_stage(root: pathlib.Path, start_held: bool = False, raises: BaseException | None = None,
               confirms: bool = False,
               machine_name: str = "Raspberry Pi Pico 2 W with RP2350") -> Booted:
    """
    Run ``main.py`` once with ``root`` as the Pico's file system. ``raises`` is what the program raises; without it
    the slot's ``app.py`` decides. With ``confirms`` the program confirms itself first, as ``update.confirm`` does.
    """
    result = Booted()

    class Pin:
        IN, OUT, PULL_UP = "in", "out", "up"

        def __init__(self, number: int, mode: str, pull: str | None = None, value: int | None = None) -> None:
            if mode == Pin.OUT and value is not None:
                result.pins[number] = value

        def value(self) -> int:
            return 0 if start_held else 1

    class Memory(dict[int, int]):
        def __setitem__(self, address: int, value: int) -> None:
            result.memory_writes[address] = value

    def watchdog(timeout: int) -> None:
        if timeout > watchdog_limit_ms:
            raise ValueError("timeout exceeds maximum")
        result.watchdogs.append(timeout)

    def print_exception(error: BaseException) -> None:
        result.printed.append(f"{type(error).__name__}: {error}")

    def sleep_ms(duration: int) -> None:
        del duration

    def show(*values: object) -> None:
        result.printed.append(" ".join(map(str, values)))

    def reset() -> None:
        raise jig_fakes.Reset

    def run(slot: str, pending: bool, stage: int) -> None:
        result.slot, result.pending, result.boot_stage = slot, pending, stage
        if confirms:
            (root / "boot_state.txt").write_bytes(f"active={slot}\n".encode())
        if raises is not None:
            raise raises
        content = (root / f"app_{slot}" / "jig_firmware" / "app.py").read_text(encoding="utf-8")
        if RAISES in content:
            raise ImportError("simulated: the new program cannot be loaded")

    fakes = {
        "machine": types.SimpleNamespace(Pin=Pin, WDT=watchdog,
                                         reset=reset, mem32=Memory()),
        "sys": types.SimpleNamespace(
            path=result.path, implementation=types.SimpleNamespace(_machine=machine_name),
            print_exception=print_exception),
        "time": types.SimpleNamespace(sleep_ms=sleep_ms, sleep=result.pauses_s.append),
        "os": os,
        "jig_firmware": types.SimpleNamespace(app=types.SimpleNamespace(run=run)),
    }

    def load(name: str, *_: object) -> object:
        return fakes[name]

    replaced: dict[str, object] = {"__import__": load, "print": show}
    namespace: dict[str, object] = {"__name__": "__main__", "__builtins__": dict[str, object](vars(builtins)) | replaced}
    code = compile((JIG_DIR / "main.py").read_text(encoding="utf-8"), "main.py", "exec")
    previous = os.getcwd()
    os.chdir(root)
    try:
        exec(code, namespace)
    except jig_fakes.Reset:
        result.reset = True
    except KeyboardInterrupt:
        result.interrupted = True
    finally:
        os.chdir(previous)
    return result


class Online:
    """A WiFi link that is up."""

    reconnects = 0

    def poll(self) -> bool:
        return False

    def is_active(self) -> bool:
        return True

    def address(self) -> str:
        return "127.0.0.1"

    def rssi(self) -> int:
        return -50


class JigBench:
    """The jig hardware with whichever simulated board is on it; time goes on when the board is changed."""

    def __init__(self, board: jig_sim.SimulatedJig) -> None:
        self.board = board
        self.pressed = False
        self.real_s_per_ms = 0.0
        """Real time taken by each simulated millisecond, to make a run last."""

    def insert(self, board: jig_sim.SimulatedJig) -> None:
        board.now = self.board.now
        self.board = board

    def start_pressed(self) -> bool:
        return self.pressed

    def ticks_ms(self) -> int:
        return self.board.ticks_ms()

    def ticks_diff(self, later: int, earlier: int) -> int:
        return self.board.ticks_diff(later, earlier)

    def feed_watchdog(self) -> None:
        self.board.feed_watchdog()

    def sleep_ms(self, duration_ms: int) -> None:
        self.board.sleep_ms(duration_ms)
        if self.real_s_per_ms:
            time.sleep(duration_ms * self.real_s_per_ms)

    def restart(self) -> None:
        self.board.restart()
        raise jig_fakes.Reset

    def __getattr__(self, name: str) -> typing.Any:
        return getattr(self.board, name)


class Pico:
    """The virtual Pico: its files, the boot stage and the running program."""

    def __init__(self, root: pathlib.Path, monkeypatch: pytest.MonkeyPatch, board: jig_sim.SimulatedJig) -> None:
        self.root = root
        self.jig = JigBench(board)
        self.app: typing.Any = None
        self.boots: list[tuple[str, bool]] = []
        """(slot, pending) of every start of a program."""
        self.port = 0
        self._monkeypatch = monkeypatch

    def power_up(self) -> None:
        """Run the boot stage until a program runs."""
        self.stop()
        for _ in range(_BOOT_LIMIT):
            booted = boot_stage(self.root)
            if booted.slot is None:
                continue
            self.boots.append((booted.slot, booted.pending))
            if booted.reset:
                continue
            folder = self.root / f"app_{booted.slot}" / "jig_firmware"
            if HANGS in (folder / "app.py").read_text(encoding="utf-8"):
                continue
            self._start_program(booted, folder)
            return
        pytest.fail(f"no program started: {self.boots}")

    def step(self) -> None:
        """One pass of the idle loop and its pause; a restart goes through the boot stage."""
        try:
            self.app.step()
            self.jig.sleep_ms(limits.IDLE_PERIOD_MS)
        except jig_fakes.Reset:
            self.power_up()

    def stop(self) -> None:
        if self.app is not None:
            self.app.server.close()

    def files(self) -> dict[str, tuple[bytes, int]]:
        """Every file of the Pico with its content and modification time."""
        return {path.relative_to(self.root).as_posix(): (path.read_bytes(), path.stat().st_mtime_ns)
                for path in self.root.rglob("*") if path.is_file()}

    def _start_program(self, booted: Booted, folder: pathlib.Path) -> None:
        program_id = re.search(r'^ID = "(\w+)"', (folder / "version.py").read_text(encoding="utf-8"), re.MULTILINE)
        assert program_id is not None
        self._monkeypatch.setattr(version, "ID", program_id.group(1))
        self._monkeypatch.chdir(self.root)
        app_module = importlib.import_module("jig_firmware.app")
        assert booted.slot is not None
        app = app_module.App(self.jig, booted.slot, booted.pending, booted.boot_stage)
        app.link = Online()
        app.server = web_server.WebServer(
            self.jig, app.authenticator, app.handle_request, app.buffer, host="127.0.0.1", port=self.port)
        app.server.start()
        self.port = app.server.port()
        self.app = app


class Outcome(pydantic.BaseModel):
    """One run of ``jig.py``."""

    code: int
    out: str
    err: str


class Computer:
    """A copy of the jig folder on the PC, without the user's private files, and ``jig.py`` run from it."""

    def __init__(self, folder: pathlib.Path, pico: Pico) -> None:
        self.folder = folder
        self.pico = pico
        self.layout = models.Layout(jig_dir=folder)
        ignore = shutil.ignore_patterns("__pycache__", "wifi_config.py")
        for name in ("tools", "jig_firmware"):
            shutil.copytree(JIG_DIR / name, folder / name, ignore=ignore)
        shutil.copyfile(JIG_DIR / "main.py", folder / "main.py")
        (folder / "local").mkdir()
        self.set_key(KEY)
        (folder / "images").mkdir()
        (folder / "images" / "driver.bin").write_bytes(jig_sim.IMAGE)
        (folder / "images" / "controller.bin").write_bytes(jig_sim.CONTROLLER_IMAGE)

    def set_key(self, key: bytes) -> None:
        self.layout.key_file.write_text(key.hex(), encoding="ascii")

    def run(self, *arguments: str, host: str | None = None, hold: bool = False,
            while_running: collections.abc.Callable[[], None] | None = None) -> Outcome:
        """
        Run ``jig.py`` while the Pico serves it. With ``hold`` only the server runs, so that a queued run stays queued.
        """
        command = [sys.executable, str(self.folder / "tools" / "jig.py"), *arguments,
                   "--host", host or f"127.0.0.1:{self.pico.port}"]
        environment = {name: value for name, value in os.environ.items() if name != constants.HOST_ENVIRONMENT_VARIABLE}
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        # Files and not pipes: a long report would fill a pipe that is only read at the end.
        with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
            process = subprocess.Popen(command, stdout=out, stderr=err, env=environment)
            deadline = time.monotonic() + _COMMAND_LIMIT_S
            while process.poll() is None:
                if time.monotonic() > deadline:
                    process.kill()
                    pytest.fail(f"jig.py {arguments} did not end")
                if hold:
                    self.pico.app.server.poll()
                else:
                    self.pico.step()
                if while_running is not None:
                    while_running()
                time.sleep(0.002)
            texts: list[str] = []
            for stream in (out, err):
                stream.seek(0)
                texts.append(stream.read().decode("utf-8").replace("\r\n", "\n"))
        for text in texts:
            assert KEY.hex() not in text
        return Outcome(code=process.returncode, out=texts[0], err=texts[1])


def install(layout: models.Layout, root: pathlib.Path) -> None:
    """What a USB deploy leaves on the Pico: slot a, the images, the key and the WiFi settings."""
    root.mkdir(exist_ok=True)
    for name, content in staging.program_files(layout).items():
        target = root / "app_a" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    (root / "jig_key.txt").write_bytes(KEY.hex().encode())
    (root / "wifi_config.py").write_bytes(PRIVATE_TEXT)
    (root / "images").mkdir(exist_ok=True)
    (root / "images" / "driver.bin").write_bytes(jig_sim.IMAGE)
