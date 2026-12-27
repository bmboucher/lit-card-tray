"""
CPython side of the MicroPython tests of the jig firmware: a folder laid out like the Pico, a MicroPython process in it
(see ``jig_mp_device/agent.py``) and the answers to its calls, which go to a simulator of this process.
"""

import array
import collections.abc
import json
import os
import pathlib
import shutil
import struct
import subprocess
import threading
import typing

from jig_firmware import checks, limits
from tests import jig_fakes, jig_sim

ENVIRONMENT_VARIABLE = "MICROPYTHON"
"""Names the interpreter (port ``unix`` or ``windows``); without it ``micropython`` is looked for on PATH."""
KEY = bytes(range(32))
"""Test key of the virtual Pico."""
TEST_DIR = pathlib.Path(__file__).resolve().parent
SOURCE_DIR = TEST_DIR.parent / "firmware" / "test_jig"
"""The device code under test."""
_HEAP = "heapsize=8M"
_OVERCURRENT_A = limits.OVERCURRENT_A
_COMMAND_TIMEOUT_S = 60.0


class DeviceError(Exception):
    """The device code raised; the message is MicroPython's traceback."""


def interpreter() -> str | None:
    """The MicroPython executable; None when there is none."""
    named = os.environ.get(ENVIRONMENT_VARIABLE)
    if named:
        return named if pathlib.Path(named).is_file() else None
    return shutil.which("micropython")


def lay_out(root: pathlib.Path, selection: str | None = "driver") -> pathlib.Path:
    """What a USB deploy leaves on the Pico, with test values for every private file. Returns ``root``."""
    shutil.copytree(SOURCE_DIR / "jig_firmware", root / "app_a" / "jig_firmware",
                    ignore=shutil.ignore_patterns("__pycache__", "wifi_config.py", "*.pyi", "*.example"))
    shutil.copyfile(SOURCE_DIR / "main.py", root / "main.py")
    for helper in (TEST_DIR / "jig_mp_device").glob("*.py"):
        shutil.copyfile(helper, root / helper.name)
    (root / "jig_key.txt").write_bytes(KEY.hex().encode())
    (root / "wifi_config.py").write_text('SSID = "test network"\nPASSWORD = "test password"\n', encoding="ascii")
    (root / "images").mkdir()
    (root / "images" / "driver.bin").write_bytes(jig_sim.IMAGE)
    (root / "images" / "controller.bin").write_bytes(jig_sim.CONTROLLER_IMAGE)
    if selection is not None:
        (root / "board.txt").write_bytes(selection.encode())
    return root


class Device:
    """One power-up of a MicroPython process whose file system is ``root``."""

    def __init__(self, executable: str, root: pathlib.Path, jig: object = None, heap: str = _HEAP) -> None:
        self.jig = jig
        """Answers the calls of the device's proxy jig."""
        self.printed: list[str] = []
        """What the device printed."""
        self.calls: list[str] = []
        """Names of the jig methods the device called."""
        self._objects: dict[str, object] = {}
        self._targets: dict[str, tuple[bytearray, bytes]] = {}
        self._process = subprocess.Popen(
            [executable, "-X", heap, "agent.py"], cwd=root, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT)

    def __enter__(self) -> "Device":
        return self

    def __exit__(self, *_: object) -> None:
        self._process.kill()
        self._process.communicate()

    def run(self, code: str, **args: object) -> typing.Any:
        """Execute code on the device with ``args``; returns what it put into ``result``."""
        timer = threading.Timer(_COMMAND_TIMEOUT_S, self._process.kill)
        timer.start()
        try:
            self._send({"code": code, "args": _encode(args)})
            while True:
                message = self._receive()
                if "rpc" in message:
                    self._send(self._answer(message))
                elif "error" in message:
                    raise DeviceError(message["error"] + "".join(self.printed[-20:]))
                else:
                    return _decode(message["done"])
        finally:
            timer.cancel()

    ###### PRIVATE #######

    def _send(self, message: dict[str, object]) -> None:
        assert self._process.stdin is not None
        text = json.dumps(message)
        self._process.stdin.write(f"{len(text)}\n{text}".encode("ascii"))
        self._process.stdin.flush()

    def _receive(self) -> dict[str, typing.Any]:
        assert self._process.stdout is not None
        while True:
            line = self._process.stdout.readline().decode("utf-8", errors="replace").replace("\r", "")
            if not line:
                raise DeviceError("the interpreter ended:\n" + "".join(self.printed[-40:]))
            before, marker, message = line.partition("\x01")
            if marker:
                if before:
                    self.printed.append(before)
                return json.loads(message)
            self.printed.append(line)

    #### Calls of the device ####

    def _answer(self, message: dict[str, typing.Any]) -> dict[str, object]:
        key, method = message["rpc"], message["method"]
        args = [_decode(value) for value in message["args"]]
        reply: dict[str, object] = {}
        try:
            reply["value"] = self._call(key, method, args)
        except checks.OverCurrentError as error:
            reply["raise"] = ["OverCurrentError", [error.current_a]]
        except (OSError, RuntimeError, ValueError, AssertionError) as error:
            reply["raise"] = [type(error).__name__, _encode(list(error.args))]
        except jig_fakes.Reset:
            reply["raise"] = ["Reset", []]
        changed: list[list[object]] = []
        for name, (memory, sent) in self._targets.items():
            if bytes(memory) != sent:
                changed.append([name, _encode(bytes(memory))])
                self._targets[name] = memory, bytes(memory)
        reply["memory"] = changed
        if isinstance(self.jig, jig_sim.SimulatedJig):
            reply["clock"] = [self.jig.ticks_ms(), self.jig.powered and self.jig.current() > _OVERCURRENT_A]
        return reply

    def _call(self, key: str, method: str, args: list[typing.Any]) -> object:
        target = self.jig if key == "jig" else self._objects[key]
        if key == "jig":
            self.calls.append(method)
        if method == "open_i2c_target":
            self._targets[f"target{args[0]}"] = args[1], bytes(args[1])
        if method == "close_i2c_target":
            self._targets.clear()
        if method == "init":
            return getattr(target, method)(**args[0])
        result = getattr(target, method)(*args)
        if method in ("open_updi_serial", "open_i2c"):
            kind = "uart" if method == "open_updi_serial" else "i2c"
            self._objects[kind] = result
            return {f"${kind}": kind}
        if method == "capture_outputs":
            return {"$samples": array.array("H", typing.cast("collections.abc.Sequence[int]", result)).tobytes().hex()}
        return _encode(result)


def _encode(value: object) -> object:
    if isinstance(value, float):
        # MicroPython's parser of decimal numbers is not exact to the last bit; the bits are sent instead.
        return {"$f": struct.pack("<d", value).hex()}
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, bytearray):
        return {"$ba": value.hex()}
    if isinstance(value, (bytes, memoryview)):
        return {"$b": value.hex()}
    if isinstance(value, tuple):
        return {"$t": [_encode(item) for item in typing.cast("tuple[object, ...]", value)]}
    if isinstance(value, list):
        return [_encode(item) for item in typing.cast("list[object]", value)]
    if isinstance(value, dict):
        items = typing.cast("dict[object, object]", value).items()
        return {"$d": [[_encode(key), _encode(item)] for key, item in items]}
    raise TypeError(f"cannot send a {type(value).__name__}")


def _decode(value: typing.Any) -> typing.Any:
    if isinstance(value, list):
        return [_decode(item) for item in typing.cast("list[object]", value)]
    if not isinstance(value, dict):
        return value
    tagged = typing.cast("dict[str, typing.Any]", value)
    if "$f" in tagged:
        return struct.unpack("<d", bytes.fromhex(tagged["$f"]))[0]
    if "$b" in tagged:
        return bytes.fromhex(tagged["$b"])
    if "$ba" in tagged:
        return bytearray.fromhex(tagged["$ba"])
    if "$t" in tagged:
        return tuple(_decode(item) for item in tagged["$t"])
    return {_decode(key): _decode(item) for key, item in tagged["$d"]}
