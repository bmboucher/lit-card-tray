"""
Program update over the network: the boot stage, the three routes, confirmation and rollback, ``jig.py update`` as a
process against a virtual Pico, and a loss of power at every file operation of an update.
"""

import builtins
import collections.abc
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import textwrap
import typing

import pytest

from jig_firmware import api, limits, storage, update
from jig_tools import constants, staging
from jig_tools import update as tool_update
from tests import jig_app_harness, jig_fakes, jig_pico, jig_sim

_PRIVATE = ("jig_key.txt", "wifi_config.py", "images/driver.bin", "images/controller.bin", "board.txt")
_WATCHDOG_STOP = {0x400DB000: 0x40000000}


def _write(root: pathlib.Path, name: str, content: str | bytes) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content.encode() if isinstance(content, str) else content)


def _tree(folder: pathlib.Path) -> dict[str, bytes]:
    return {path.relative_to(folder).as_posix(): path.read_bytes() for path in folder.rglob("*") if path.is_file()}


def _program(program_id: str, extra: dict[str, str] | None = None) -> dict[str, bytes]:
    files = {"jig_firmware/__init__.py": "", "jig_firmware/app.py": f"# program {program_id}\n",
             "jig_firmware/version.py": f'ID = "{program_id}"\n'} | (extra or {})
    return {name: content.encode() for name, content in files.items()}


def _hashes(files: dict[str, bytes]) -> dict[str, str]:
    return {name: hashlib.sha256(content).hexdigest() for name, content in files.items()}


def _activation(files: dict[str, bytes], program_id: str) -> bytes:
    return json.dumps({"id": program_id, "files": _hashes(files)}).encode()


def _pico_root(root: pathlib.Path, files: dict[str, bytes]) -> None:
    for name, content in files.items():
        _write(root, "app_a/" + name, content)
    _write(root, "jig_key.txt", jig_pico.KEY.hex())
    _write(root, "wifi_config.py", jig_pico.PRIVATE_TEXT)
    _write(root, "images/driver.bin", jig_sim.IMAGE)
    _write(root, "images/controller.bin", jig_sim.CONTROLLER_IMAGE)
    _write(root, "board.txt", "driver")


def _private(root: pathlib.Path) -> dict[str, bytes]:
    return {name: (root / name).read_bytes() for name in _PRIVATE}


@pytest.fixture(params=jig_pico.WATCHDOG_LIMITS_MS)
def watchdog_time(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> int:
    """Run with the watchdog limit of each MicroPython version; the value is the time that must then be used."""
    monkeypatch.setattr(jig_pico, "watchdog_limit_ms", request.param)
    return limits.WATCHDOG_MS if request.param >= limits.WATCHDOG_MS else limits.WATCHDOG_FALLBACK_MS


#### Boot stage ####

def test_no_state_file_starts_slot_a_and_writes_nothing(tmp_path: pathlib.Path) -> None:
    _pico_root(tmp_path, _program("old"))
    before = _tree(tmp_path)
    booted = jig_pico.boot_stage(tmp_path)
    assert (booted.slot, booted.pending, booted.boot_stage, booted.path) == ("a", False, 1, ["/app_a"])
    assert not booted.watchdogs and not booted.reset and _tree(tmp_path) == before


@pytest.mark.parametrize("state", [b"", b"\x00\xff\xfe", b"active=c\n", b"pending=b\ntries=2\n",
                                   b"active=b\npending=a\ntries=x\n", b"nonsense"])
def test_an_unreadable_state_means_slot_a(tmp_path: pathlib.Path, state: bytes) -> None:
    _pico_root(tmp_path, _program("old"))
    _write(tmp_path, "boot_state.txt", state)
    booted = jig_pico.boot_stage(tmp_path)
    assert (booted.slot, booted.pending) == ("a", False)
    assert (tmp_path / "boot_state.txt").read_bytes() == state


def test_a_pending_slot_is_counted_down_and_given_up(tmp_path: pathlib.Path, watchdog_time: int) -> None:
    _pico_root(tmp_path, _program("old"))
    _write(tmp_path, "app_b/jig_firmware/app.py", "")
    _write(tmp_path, "boot_state.txt", "active=a\npending=b\ntries=2\n")
    for tries in (1, 0):
        booted = jig_pico.boot_stage(tmp_path)
        assert (booted.slot, booted.pending, booted.watchdogs) == ("b", True, [watchdog_time])
        assert (tmp_path / "boot_state.txt").read_text() == f"active=a\npending=b\ntries={tries}\n"
    booted = jig_pico.boot_stage(tmp_path)
    assert (booted.slot, booted.pending, booted.watchdogs) == ("a", False, [])
    assert (tmp_path / "boot_state.txt").read_text() == "active=a\n"


@pytest.mark.usefixtures("watchdog_time")
@pytest.mark.parametrize("error", [ImportError("no"), SyntaxError("no"), MemoryError(), SystemExit(0)])
def test_a_failing_pending_program_is_rolled_back_at_once(tmp_path: pathlib.Path, error: BaseException) -> None:
    _pico_root(tmp_path, _program("old"))
    _write(tmp_path, "boot_state.txt", "active=a\npending=b\ntries=2\n")
    booted = jig_pico.boot_stage(tmp_path, raises=error)
    assert booted.reset and not booted.pauses_s and booted.printed
    assert (tmp_path / "boot_state.txt").read_text() == "active=a\n"


def test_a_program_that_fails_after_its_confirmation_is_kept(tmp_path: pathlib.Path) -> None:
    _pico_root(tmp_path, _program("old"))
    _write(tmp_path, "boot_state.txt", "active=a\npending=b\ntries=2\n")
    booted = jig_pico.boot_stage(tmp_path, raises=MemoryError(), confirms=True)
    assert booted.reset and booted.pauses_s == [10]
    assert (tmp_path / "boot_state.txt").read_text() == "active=b\n"


def test_a_failing_active_program_is_started_again_after_a_pause(tmp_path: pathlib.Path) -> None:
    _pico_root(tmp_path, _program("old"))
    before = _tree(tmp_path)
    booted = jig_pico.boot_stage(tmp_path, raises=ValueError("broken"))
    assert booted.reset and booted.pauses_s == [10] and _tree(tmp_path) == before


def test_start_held_at_power_up_runs_no_program(tmp_path: pathlib.Path) -> None:
    _pico_root(tmp_path, _program("old"))
    _write(tmp_path, "boot_state.txt", "active=a\npending=b\ntries=2\n")
    before = _tree(tmp_path)
    booted = jig_pico.boot_stage(tmp_path, start_held=True)
    assert booted.slot is None and not booted.path and not booted.watchdogs and not booted.reset
    assert booted.pins == {21: 1, 22: 1} and "maintenance" in booted.printed[0]
    assert _tree(tmp_path) == before


def test_an_interrupt_stops_the_watchdog(tmp_path: pathlib.Path) -> None:
    _pico_root(tmp_path, _program("old"))
    booted = jig_pico.boot_stage(tmp_path, raises=KeyboardInterrupt())
    assert booted.interrupted and not booted.reset and booted.memory_writes == _WATCHDOG_STOP
    other = jig_pico.boot_stage(tmp_path, raises=KeyboardInterrupt(), machine_name="Raspberry Pi Pico W with RP2040")
    assert other.interrupted and not other.memory_writes


def test_a_pending_slot_that_cannot_be_counted_is_not_started(tmp_path: pathlib.Path,
                                                              monkeypatch: pytest.MonkeyPatch) -> None:
    _pico_root(tmp_path, _program("old"))
    _write(tmp_path, "boot_state.txt", "active=a\npending=b\ntries=2\n")

    def full(*names: str) -> None:
        raise OSError(28, "no space")

    monkeypatch.setattr(os, "replace", full)
    booted = jig_pico.boot_stage(tmp_path)
    assert (booted.slot, booted.pending) == ("a", False)


def test_only_the_chosen_slot_is_imported(tmp_path: pathlib.Path) -> None:
    """With the real import system: a module that the pending slot lacks is not taken from the other slot."""
    _write(tmp_path, "app_a/jig_firmware/__init__.py", "")
    _write(tmp_path, "app_a/jig_firmware/helper.py", "NAME = 'a'\n")
    _write(tmp_path, "app_a/jig_firmware/app.py", textwrap.dedent("""\
        from jig_firmware import helper
        def run(slot, pending, stage):
            print("ran", slot, helper.NAME, helper.__file__.replace(chr(92), "/").split("/")[-3])
    """))
    shutil.copytree(tmp_path / "app_a", tmp_path / "app_b")
    (tmp_path / "app_b" / "jig_firmware" / "helper.py").unlink()
    script = textwrap.dedent("""\
        import builtins, sys, types
        root, main_path = sys.argv[1], sys.argv[2]
        class Path:
            def insert(self, index, entry):
                sys.path.insert(index, root + entry)
        class Pin:
            IN = OUT = PULL_UP = 0
            def __init__(self, *args, **kwargs): pass
            def value(self): return 1
        def reset():
            print("reset")
            raise SystemExit
        machine = types.SimpleNamespace(Pin=Pin, WDT=lambda timeout: None, reset=reset, mem32={})
        fake_sys = types.SimpleNamespace(path=Path(), implementation=sys.implementation,
                                         print_exception=lambda error: print(type(error).__name__))
        fake_time = types.SimpleNamespace(sleep_ms=lambda duration: None, sleep=lambda duration: None)
        fakes = {"machine": machine, "sys": fake_sys, "time": fake_time}
        real = builtins.__import__
        def load(name, namespace=None, *rest):
            if namespace and namespace.get("__name__") == "__boot__" and name in fakes:
                return fakes[name]
            return real(name, namespace, *rest)
        names = {"__name__": "__boot__", "__builtins__": dict(vars(builtins), __import__=load)}
        exec(compile(open(main_path).read(), "main.py", "exec"), names)
    """)

    def start() -> str:
        command = [sys.executable, "-I", "-B", "-c", script, str(tmp_path), str(jig_pico.JIG_DIR / "main.py")]
        return subprocess.run(command, cwd=tmp_path, capture_output=True, text=True, check=True).stdout

    assert start() == "ran a a app_a\n"
    _write(tmp_path, "boot_state.txt", "active=a\npending=b\ntries=2\n")
    assert start() == "ImportError\nreset\n"
    assert start() == "ran a a app_a\n"


#### Routes and confirmation ####

@pytest.fixture
def jig(monkeypatch: pytest.MonkeyPatch,
        tmp_path: pathlib.Path) -> collections.abc.Iterator[jig_app_harness.Harness]:
    for name, content in _program("source").items():
        _write(tmp_path, "app_a/" + name, content)
    with jig_app_harness.harness(monkeypatch, tmp_path, selection="driver") as instance:
        yield instance


def _put(jig: jig_app_harness.Harness, name: str, content: bytes) -> tuple[int, typing.Any]:
    return jig.handle("PUT", "/update/file/" + name, content)


@pytest.mark.parametrize("path", [
    "wifi_config.py", "jig_firmware/wifi_config.py", "jig_key.txt", "jig_firmware/jig_key.txt", "jig_host.txt",
    "board.txt", "jig_firmware/board.txt", "main.py", "boot_state.txt", "local/x.py", "jig_firmware/local/x.py",
    "jig_firmware/../main.py", "jig_firmware/checks/../x.py", "/jig_firmware/x.py", "jig_firmware//x.py",
    "jig_firmware/a/b/x.py", "jig_firmware/.py", "jig_firmware/x.pyc", "jig_firmware/x.mpy", "jig_firmware/X.py",
    "jig_firmware/%2e%2e/x.py", "jig_firmware/x.py?a=1", "jig_firmware", "app_a/jig_firmware/x.py", ""])
def test_forbidden_paths_are_refused(jig: jig_app_harness.Harness, monkeypatch: pytest.MonkeyPatch,
                                     path: str) -> None:
    before, writes = _tree(jig.folder), storage.write_count
    status, document = _put(jig, path, b"x = 1\n")
    assert status == 400 and document["error"]
    assert _tree(jig.folder) == before and storage.write_count == writes

    # The activation must refuse the path itself: everything else about the listed files is made to be right.
    files = _program("new") | {path: b"x = 1\n"}
    for name, content in _program("new").items():
        assert _put(jig, name, content)[0] == 200
    hashes = {"app_b/" + name: digest for name, digest in _hashes(files).items()}
    monkeypatch.setattr(storage, "sha256_of_file", hashes.get)
    status, document = jig.handle("POST", "/update/activate", _activation(files, "new"))
    assert status == 422 and update.path_problem(path) in document["error"]
    assert not (jig.folder / "boot_state.txt").exists()


def test_only_changed_files_are_written_and_stale_ones_removed(jig: jig_app_harness.Harness) -> None:
    active = _tree(jig.folder / "app_a")
    for stale in ("app_b/jig_firmware/old.py", "app_b/jig_firmware/gone/x.py", "app_b/jig_firmware/x.py.new",
                  "app_b/jig_firmware/checks/x.mpy", "app_b/stray.py"):
        _write(jig.folder, stale, "stale")
    (jig.folder / "app_b" / "jig_firmware" / "empty").mkdir()
    files = _program("new", {"jig_firmware/checks/x.py": "X = 1\n"})
    for name, content in files.items():
        assert _put(jig, name, content) == (200, {"path": name, "written": True})
    writes = storage.write_count
    for name, content in files.items():
        assert _put(jig, name, content) == (200, {"path": name, "written": False})
    assert storage.write_count == writes
    listing = jig.handle("GET", "/update")[1]
    assert (listing["active"], listing["inactive"], listing["pending"], listing["id"]) == ("a", "b", False, "source")
    assert listing["files"]["jig_firmware/old.py"] and storage.write_count == writes

    assert jig.handle("POST", "/update/activate", _activation(files, "new")) == (200, {"result": "activated"})
    assert _tree(jig.folder / "app_b") == files
    assert not (jig.folder / "app_b" / "jig_firmware" / "gone").exists()
    assert not (jig.folder / "app_b" / "jig_firmware" / "empty").exists()
    assert _tree(jig.folder / "app_a") == active
    assert (jig.folder / "boot_state.txt").read_text() == "active=a\npending=b\ntries=2\n"


@pytest.mark.parametrize("fault", ["missing", "different", "no app", "wrong id", "not json"])
def test_activation_is_refused_and_changes_nothing(jig: jig_app_harness.Harness, fault: str) -> None:
    files = _program("new", {"jig_firmware/extra.py": "X = 1\n"})
    for name, content in files.items():
        assert _put(jig, name, content)[0] == 200
    _write(jig.folder, "app_b/jig_firmware/stale.py", "stale")
    program_id = "other" if fault == "wrong id" else "new"
    if fault == "missing":
        files["jig_firmware/absent.py"] = b"x"
    elif fault == "different":
        files["jig_firmware/extra.py"] = b"X = 2\n"
    elif fault == "no app":
        del files["jig_firmware/app.py"]
    body = b"[1]" if fault == "not json" else _activation(files, program_id)
    before, writes = _tree(jig.folder), storage.write_count
    status, _ = jig.handle("POST", "/update/activate", body)
    assert status == (400 if fault == "not json" else 422)
    assert _tree(jig.folder) == before and storage.write_count == writes
    jig.app.step()
    assert jig.jig.restarts == 0


def test_the_running_program_is_not_activated_again(jig: jig_app_harness.Harness) -> None:
    before, writes = _tree(jig.folder), storage.write_count
    assert jig.handle("POST", "/update/activate", _activation(_program("source"), "source")) \
        == (200, {"result": "unchanged"})
    jig.jig.offset_ms += 10 * limits.RESTART_DELAY_MS
    jig.app.step()
    assert _tree(jig.folder) == before and storage.write_count == writes and jig.jig.restarts == 0


def test_nothing_starts_or_changes_between_activation_and_restart(jig: jig_app_harness.Harness) -> None:
    files = _program("new")
    for name, content in files.items():
        _put(jig, name, content)
    assert jig.handle("POST", "/update/activate", _activation(files, "new"))[0] == 200
    assert _put(jig, "jig_firmware/app.py", b"later")[0] == 409
    assert jig.handle("POST", "/update/activate", _activation(files, "new"))[0] == 409
    assert jig.handle("POST", "/run", b'{"action": "test"}') == (409, {"error": "the jig is about to restart"})
    jig.jig.pressed = True
    for _ in range(3):
        jig.app.step()
        jig.jig.offset_ms += limits.DEBOUNCE_MS
    assert not jig.runs and jig.app.report.result() == "ABORTED"
    jig.jig.offset_ms += limits.RESTART_DELAY_MS
    jig.app.step()
    assert jig.jig.restarts == 1


def test_a_run_in_progress_refuses_the_update_routes(jig: jig_app_harness.Harness) -> None:
    for method, path in (("PUT", "/update/file/jig_firmware/x.py"), ("POST", "/update/activate")):
        assert jig.signed(method, path, b"x", busy=True).status == 409
    assert jig.signed("GET", "/update", busy=True).status == 200
    assert jig.handle("POST", "/run", b'{"action": "test"}')[0] == 202
    assert _put(jig, "jig_firmware/x.py", b"x")[0] == 409
    assert not (jig.folder / "app_b").exists()


@pytest.fixture
def pending(monkeypatch: pytest.MonkeyPatch,
            tmp_path: pathlib.Path) -> collections.abc.Iterator[jig_app_harness.Harness]:
    _write(tmp_path, "boot_state.txt", "active=a\npending=b\ntries=1\n")
    _write(tmp_path, "app_a/jig_firmware/app.py", "the old program")
    _write(tmp_path, "images/driver.bin", jig_app_harness.DRIVER_IMAGE)
    with jig_app_harness.harness(monkeypatch, tmp_path, selection="driver") as instance:
        instance.app.slot, instance.app.pending = "b", True
        yield instance


def test_the_first_signed_request_confirms_the_program(pending: jig_app_harness.Harness) -> None:
    active = _tree(pending.folder / "app_a")
    for method, path, *_ in api.ROUTES:
        assert pending.unsigned(method, path).status == 401
    assert pending.signed("GET", "/status", key=bytes(32)).status == 401
    pending.app.step()
    assert pending.app.pending
    first = pending.signed("PUT", "/update/file/jig_firmware/app.py", b"x")
    assert first.status == 409 and "not confirmed" in first.document()["error"]
    assert _tree(pending.folder / "app_a") == active

    writes = storage.write_count
    pending.app.step()
    assert not pending.app.pending and storage.write_count == writes + 1
    assert (pending.folder / "boot_state.txt").read_text() == "active=b\n"
    pending.jig.offset_ms += limits.UPDATE_CONFIRM_TIMEOUT_S * 1000
    pending.app.step()
    assert pending.jig.restarts == 0
    assert pending.signed("GET", "/status").document()["program"]["pending"] is False
    assert storage.write_count == writes + 1


def test_an_unreached_program_restarts_only_between_runs(pending: jig_app_harness.Harness) -> None:
    pending.jig.offset_ms += (limits.UPDATE_CONFIRM_TIMEOUT_S - 1) * 1000
    pending.app.step()
    assert pending.jig.restarts == 0

    def long_run(report: object) -> None:
        pending.jig.offset_ms += 2000
        assert pending.jig.restarts == 0

    pending.during_run = long_run
    pending.jig.pressed = True
    for _ in range(3):
        pending.app.step()
        pending.jig.offset_ms += limits.DEBOUNCE_MS
    assert pending.runs and pending.app.report.finished_ms is not None
    pending.app.step()
    assert pending.jig.restarts >= 1
    assert (pending.folder / "boot_state.txt").read_text() == "active=a\npending=b\ntries=1\n"


def test_a_confirmation_that_cannot_be_written_is_tried_once_per_request(
        pending: jig_app_harness.Harness, monkeypatch: pytest.MonkeyPatch) -> None:
    def full(*names: str) -> None:
        raise OSError(28, "no space")

    monkeypatch.setattr(os, "replace", full)
    pending.handle("GET", "/status")
    writes = storage.write_count
    for _ in range(20):
        pending.app.step()
    assert pending.app.pending and storage.write_count == writes + 1


#### jig.py update against the virtual Pico ####

@pytest.fixture
def computer(tmp_path: pathlib.Path,
             monkeypatch: pytest.MonkeyPatch) -> collections.abc.Generator[jig_pico.Computer]:
    with jig_fakes.installed(monkeypatch):
        pico = jig_pico.Pico(tmp_path / "pico", monkeypatch, jig_sim.SimulatedJig())
        bench = jig_pico.Computer(tmp_path / "test_jig", pico)
        jig_pico.install(bench.layout, pico.root)
        (pico.root / "board.txt").write_bytes(b"driver")
        (pico.root / "images" / "controller.bin").write_bytes(jig_sim.CONTROLLER_IMAGE)
        pico.power_up()
        try:
            yield bench
        finally:
            pico.stop()


def _change(computer: jig_pico.Computer, name: str, addition: str) -> str:
    path = computer.layout.package_dir / name
    path.write_text(path.read_text(encoding="utf-8") + addition, encoding="utf-8")
    return staging.program_id(staging.program_files(computer.layout))


@pytest.mark.usefixtures("watchdog_time")
def test_an_update_is_sent_started_and_confirmed(computer: jig_pico.Computer) -> None:
    pico = computer.pico
    private = _private(pico.root)
    # Private files in the PC's folder must never be sent.
    for name in ("jig_firmware/wifi_config.py", "jig_firmware/checks/wifi_config.py", "jig_firmware/jig_key.txt",
                 "local/secret.py"):
        _write(computer.folder, name, "SECRET = 'never-to-be-sent'\n")
    files = pico.files()
    unchanged = computer.run("update")
    assert unchanged.code == 0 and "already running" in unchanged.out and pico.files() == files

    old = _tree(pico.root / "app_a")
    new_id = _change(computer, "limits.py", "\nEXTRA = 1\n")
    listed = computer.run("update", "--dry-run")
    assert listed.code == 0 and "jig_firmware/limits.py" in listed.out.split() and pico.files() == files

    done = computer.run("update")
    assert done.code == 0 and done.out == f"program {new_id} is running\n", done.err
    assert pico.boots == [("a", False), ("b", True)]
    assert pico.app.slot == "b" and not pico.app.pending
    assert (pico.root / "boot_state.txt").read_text() == "active=b\n"
    assert _tree(pico.root / "app_a") == old
    assert _tree(pico.root / "app_b") == staging.program_files(computer.layout)
    assert _private(pico.root) == private
    assert not any(b"never-to-be-sent" in content for name, (content, _) in pico.files().items()
                   if name != "wifi_config.py")
    pico.power_up()
    assert pico.boots[-1] == ("b", False)

    # The next update goes to slot a and sends only what differs from it.
    newer = _change(computer, "limits.py", "\nMORE = 2\n")
    again = computer.run("update")
    assert again.code == 0 and pico.app.slot == "a", again.err
    assert sorted(line.split(": ")[1] for line in again.err.splitlines() if line.startswith("sending ")) \
        == ["jig_firmware/limits.py", "jig_firmware/version.py"]
    assert newer in again.out and _private(pico.root) == private


@pytest.mark.parametrize("behaviour", [jig_pico.RAISES, jig_pico.HANGS])
@pytest.mark.usefixtures("watchdog_time")
def test_a_failing_program_is_rolled_back(computer: jig_pico.Computer, behaviour: str) -> None:
    pico = computer.pico
    private, old = _private(pico.root), _tree(pico.root / "app_a")
    old_id = staging.program_id(staging.program_files(computer.layout))
    _change(computer, "app.py", f"\n{behaviour}\n")
    failed = computer.run("update")
    assert failed.code == 10 and old_id in failed.err and failed.out == "", failed.err
    starts = [("b", True)] * (1 if behaviour == jig_pico.RAISES else 2)
    assert pico.boots == [("a", False), *starts, ("a", False)]
    assert (pico.root / "boot_state.txt").read_text() == "active=a\n"
    assert _tree(pico.root / "app_a") == old and _private(pico.root) == private


@pytest.mark.usefixtures("watchdog_time")
def test_a_program_that_gets_no_request_is_rolled_back_after_two_starts(computer: jig_pico.Computer) -> None:
    pico = computer.pico
    private = _private(pico.root)
    files = staging.program_files(computer.layout)
    files["jig_firmware/version.py"] = b'ID = "lonely"\n'
    for name, content in files.items():
        _write(pico.root, "app_b/" + name, content)
    update_body = _activation(files, "lonely")
    pico.app.handle_request(api.Request("POST", "/update/activate", {}, update_body))
    for _ in range(3):
        pico.jig.sleep_ms(limits.UPDATE_CONFIRM_TIMEOUT_S * 1000)
        pico.step()
    assert pico.boots == [("a", False), ("b", True), ("b", True), ("a", False)]
    assert _private(pico.root) == private


def test_the_tool_refuses_to_send_private_names(tmp_path: pathlib.Path) -> None:
    send = tool_update._sendable  # pyright: ignore[reportPrivateUsage]
    for name in ("jig_firmware/wifi_config.py", "jig_firmware/WIFI_CONFIG.py", "jig_firmware/jig_key.txt",
                 "jig_firmware/local/x.py", "local/jig_key.txt", "main.py"):
        with pytest.raises(ValueError):
            send(name, {name: b""})


def test_the_boot_stage_agrees_with_the_program() -> None:
    text = (jig_pico.JIG_DIR / "main.py").read_text(encoding="utf-8")
    assert f"_PENDING_WATCHDOG_MS = {limits.WATCHDOG_MS}\n" in text and limits.WATCHDOG_MS <= 16777
    assert f"_FALLBACK_WATCHDOG_MS = {limits.WATCHDOG_FALLBACK_MS}\n" in text and limits.WATCHDOG_FALLBACK_MS <= 8388
    assert f'_STATE_FILE = "{update.STATE_FILE}"' in text
    assert constants.MAIN_NAME == "main.py" and "jig_firmware" not in text.split('"""')[2].split("try:")[0]


#### Loss of power ####

class _PowerLoss(BaseException):
    """Stops everything, as a loss of power does."""


class _Faults:
    """Counts the points before, within and after every change of the file system, and stops at one of them."""

    def __init__(self, stop_at: int | None = None) -> None:
        self.points = 0
        self.stop_at = stop_at
        self.seen: list[str] = []

    def point(self, name: str) -> None:
        self.seen.append(name)
        if self.points == self.stop_at:
            self.stop_at = None
            self.dead = True
            raise _PowerLoss(name)
        self.points += 1

    dead = False

    def install(self, patch: pytest.MonkeyPatch) -> None:
        def wrapped(name: str, real: collections.abc.Callable[..., object]) -> collections.abc.Callable[..., object]:
            def call(*arguments: object) -> object:
                # After the power is gone nothing changes any more, not even in an exception handler.
                if self.dead:
                    raise _PowerLoss(name)
                self.point("before " + name)
                result = real(*arguments)
                self.point("after " + name)
                return result
            return call

        for name in ("rename", "replace", "remove", "mkdir", "rmdir"):
            patch.setattr(os, name, wrapped(name, getattr(os, name)))
        real_open = builtins.open
        faults = self

        class Writer:
            def __init__(self, target: typing.Any) -> None:
                self.target = target

            def write(self, data: typing.Any) -> None:
                # Half of the data is on the flash when the power goes.
                if faults.dead:
                    raise _PowerLoss("write")
                self.target.write(data[:len(data) // 2])
                faults.point("within write")
                self.target.write(data[len(data) // 2:])
                faults.point("after write")

            def __enter__(self) -> "Writer":
                return self

            def __exit__(self, *error: object) -> None:
                self.target.close()

        def opened(file: typing.Any, mode: str = "r", *rest: typing.Any, **named: typing.Any) -> typing.Any:
            if "w" not in mode:
                return real_open(file, mode, *rest, **named)
            if faults.dead:
                raise _PowerLoss("open")
            faults.point("before open")
            target = real_open(file, mode, *rest, **named)
            try:
                faults.point("after open")
            except _PowerLoss:
                target.close()
                raise
            return Writer(target)

        patch.setattr(builtins, "open", opened)


_OLD = _program("old", {"jig_firmware/shared.py": "S = 1\n", "jig_firmware/checks/a.py": "A = 1\n"})
_NEW = _program("new", {"jig_firmware/shared.py": "S = 1\n", "jig_firmware/checks/b.py": "B = 2\n"})


def _prepare(root: pathlib.Path) -> None:
    """A Pico that runs the old program from slot a, with an older one in slot b."""
    _pico_root(root, _OLD)
    for name in ("jig_firmware/shared.py", "jig_firmware/stale.py", "jig_firmware/gone/x.py", "jig_firmware/app.py"):
        _write(root, "app_b/" + name, "S = 1\n" if name.endswith("shared.py") else "older")


def _update_until_done(root: pathlib.Path, monkeypatch: pytest.MonkeyPatch, faults: _Faults, outcome: str) -> None:
    """A whole update: uploads, activation, the start of the new program and its confirmation or rollback."""
    with monkeypatch.context() as patch:
        patch.chdir(root)
        faults.install(patch)
        for name, content in _NEW.items():
            update.put_file("b", name, content)
        update.activate("a", _hashes(_NEW), "new")
        raised = ImportError("no") if outcome == "rolled back" else None
        booted = jig_pico.boot_stage(root, raises=raised)
        if faults.dead:
            raise _PowerLoss("in the boot stage")
        if outcome == "confirmed":
            assert (booted.slot, booted.pending) == ("b", True)
            update.confirm("b")


def _settle(root: pathlib.Path) -> str:
    """Power up until a program stays; returns the identifier of the program in the chosen slot, checked whole."""
    for _ in range(4):
        booted = jig_pico.boot_stage(root)
        assert booted.slot is not None
        files = _tree(root / f"app_{booted.slot}")
        program_id = "new" if files == _NEW else "old"
        assert files == (_NEW if program_id == "new" else _OLD), f"slot {booted.slot} holds a mixed program"
        if not booted.pending:
            return program_id
        if program_id == "new":
            return program_id
    pytest.fail("no program settled")


@pytest.mark.parametrize(("outcome", "final"), [("confirmed", "new"), ("rolled back", "old")])
def test_power_loss_at_every_file_operation(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch,
                                            outcome: str, final: str) -> None:
    _prepare(tmp_path / "start")
    private = _private(tmp_path / "start")
    counting = _Faults()
    shutil.copytree(tmp_path / "start", tmp_path / "whole")
    _update_until_done(tmp_path / "whole", monkeypatch, counting, outcome)
    assert _settle(tmp_path / "whole") == final
    operations = {name.split(" ", 1)[1] for name in counting.seen}
    assert {"open", "write", "replace", "remove", "mkdir", "rmdir"} <= operations

    results: list[str] = []
    for point in range(counting.points):
        root = tmp_path / str(point)
        shutil.copytree(tmp_path / "start", root)
        faults = _Faults(point)
        with pytest.raises(_PowerLoss):
            _update_until_done(root, monkeypatch, faults, outcome)
        results.append(_settle(root))
        assert _private(root) == private, faults.seen[-1]
        # The update can be repeated from whatever was left.
        state = (root / "boot_state.txt").read_text() if (root / "boot_state.txt").exists() else ""
        if "pending" not in state and "active=b" not in state:
            _update_until_done(root, monkeypatch, _Faults(), "confirmed")
            assert _settle(root) == "new"
    assert "old" in results and (final == "old" or "new" in results)
