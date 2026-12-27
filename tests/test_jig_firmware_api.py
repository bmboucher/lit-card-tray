"""The handlers and the app of the jig firmware: status, selection, images, runs, reports, log and upkeep."""

import binascii
import collections.abc
import hashlib
import hmac
import importlib
import json
import os
import pathlib
import sys
import typing

import pytest

from jig_firmware import auth, event_log, limits, report as report_module, storage
from tests import jig_app_harness, jig_fakes

_STATUS_KEYS = {"program", "micropython", "boot", "uptime_s", "restart", "wifi", "board", "images", "run", "history",
                "memory", "flash_writes", "last_error"}


@pytest.fixture
def jig(monkeypatch: pytest.MonkeyPatch,
        tmp_path: pathlib.Path) -> collections.abc.Iterator[jig_app_harness.Harness]:
    with jig_app_harness.harness(monkeypatch, tmp_path) as instance:
        yield instance


def _start(jig: jig_app_harness.Harness, body: bytes = b'{"action": "both"}') -> tuple[int, typing.Any]:
    return jig.handle("POST", "/run", body)


def _prepare(jig: jig_app_harness.Harness) -> None:
    assert jig.handle("PUT", "/board", b"driver")[0] == 200
    assert jig.handle("PUT", "/image/driver", jig_app_harness.DRIVER_IMAGE)[0] == 200


#### Status and selection ####

def test_status_of_a_fresh_pico(jig: jig_app_harness.Harness) -> None:
    status, document = jig.handle("GET", "/status")
    assert status == 200 and set(document) == _STATUS_KEYS
    assert document["board"] is None and document["images"] == {"driver": None, "controller": None}
    assert document["run"] == {"number": 0, "state": "none"} and document["restart"] == "power-on"
    assert document["program"] == {"id": "source", "project": "", "slot": "a", "pending": False, "boot_stage": 0}
    assert document["wifi"] == {"address": None, "rssi": None, "reconnects": 0}
    assert len(document["boot"]) == 8


def test_selection(jig: jig_app_harness.Harness, monkeypatch: pytest.MonkeyPatch) -> None:
    assert jig.handle("PUT", "/board", b"driver") == (200, {"board": "driver", "changed": True})
    assert jig.handle("PUT", "/board", b"driver") == (200, {"board": "driver", "changed": False})
    assert jig.handle("PUT", "/board", b"other")[0] == 400
    assert (jig.folder / "board.txt").read_bytes() == b"driver"
    app_module = importlib.import_module("jig_firmware.app")
    assert app_module.App(jig_app_harness.StubJig()).selection == "driver"
    (jig.folder / "board.txt").write_bytes(b"driver\n")
    assert app_module.App(jig_app_harness.StubJig()).selection is None


@pytest.mark.parametrize(("board", "green", "blinks"), [("driver", True, 1), ("controller", True, 2),
                                                        (None, False, 3)])
def test_selection_blink(jig: jig_app_harness.Harness, board: str | None, green: bool, blinks: int) -> None:
    jig.app.selection = board
    jig.jig.leds.clear()
    jig.app.show_selection()
    assert jig.jig.leds == [(green, not green), (False, False)] * blinks


#### Images ####

def test_image_stored_and_unchanged(jig: jig_app_harness.Harness) -> None:
    data = jig_app_harness.CONTROLLER_IMAGE
    status, document = jig.handle("PUT", "/image/controller", data)
    assert status == 200 and document == {
        "result": "stored", "size": len(data), "crc32": binascii.crc32(data), "sha256": hashlib.sha256(data).hexdigest()}
    assert jig.handle("PUT", "/image/controller", data)[1]["result"] == "unchanged"
    assert (jig.folder / "images" / "controller.bin").read_bytes() == data
    images = jig.handle("GET", "/status")[1]["images"]
    assert images["controller"]["size"] == len(data) and images["driver"] is None
    app_module = importlib.import_module("jig_firmware.app")
    assert app_module.App(jig_app_harness.StubJig()).status()["images"] == images


@pytest.mark.parametrize(("data", "words"), [
    (b"", "empty"),
    (b"no marker here", "0 firmware markers"),
    (b"LCTFW:driver;LCTFW:driver;", "2 firmware markers"),
    (jig_app_harness.CONTROLLER_IMAGE, "for the controller board"),
    (b"LCTFW:drivers;", "for an unknown board"),
    (bytes(49153 - 13) + b"LCTFW:driver;", "larger"),
])
def test_refused_images(jig: jig_app_harness.Harness, data: bytes, words: str) -> None:
    assert jig.handle("PUT", "/image/driver", jig_app_harness.DRIVER_IMAGE)[0] == 200
    status, document = jig.handle("PUT", "/image/driver", data)
    assert status == 422 and words in document["error"]
    assert (jig.folder / "images" / "driver.bin").read_bytes() == jig_app_harness.DRIVER_IMAGE


def test_marker_across_a_chunk_boundary(jig: jig_app_harness.Harness) -> None:
    data = bytes(1020) + b"LCTFW:driver;" + bytes(20)
    assert jig.handle("PUT", "/image/driver", data)[0] == 200


def test_failure_before_the_rename_keeps_the_old_image(jig: jig_app_harness.Harness,
                                                       monkeypatch: pytest.MonkeyPatch) -> None:
    _prepare(jig)

    def fail(source: str, target: str) -> None:
        raise OSError(28, "full")

    monkeypatch.setattr(os, "replace", fail)
    status, document = jig.handle("PUT", "/image/driver", b"LCTFW:driver; new")
    assert status == 507 and "could not write" in document["error"]
    assert (jig.folder / "images" / "driver.bin").read_bytes() == jig_app_harness.DRIVER_IMAGE
    assert jig.handle("GET", "/status")[1]["images"]["driver"]["size"] == len(jig_app_harness.DRIVER_IMAGE)


#### Runs and reports ####

def test_run_is_queued_then_run(jig: jig_app_harness.Harness) -> None:
    _prepare(jig)
    status, started = _start(jig)
    boot = jig.app.boot
    assert status == 202 and started == {"run": 1, "boot": boot, "board": "driver", "action": "both"}
    queued = jig.handle("GET", "/status")[1]["run"]
    assert (queued["number"], queued["state"], queued["result"]) == (1, "queued", None)
    assert jig.handle("GET", "/report")[0] == 404

    jig.app.step()
    assert jig.runs == [("driver", "both", jig_app_harness.DRIVER_IMAGE)]
    run = jig.handle("GET", "/status")[1]["run"]
    assert (run["number"], run["state"], run["result"], run["passed"], run["failed"]) == (1, "done", "PASS", 2, 0)
    assert run["step"] == "Stand-in" and run["age_s"] >= 0

    text = jig.handle("GET", "/report")[1]
    lines = text.splitlines()
    assert lines[:2] == ["Card tray driver board test jig", "RESULT: PASS (2 passed, 0 failed)"]
    assert lines[2].startswith(f"Run 1 since power-up (boot {boot}), driver, both, started by http, ")
    status, document = jig.handle("GET", "/report.json")
    assert (document["run"], document["boot"], document["state"], document["result"]) == (1, boot, "done", "PASS")
    assert document["image"]["sha256"] == hashlib.sha256(jig_app_harness.DRIVER_IMAGE).hexdigest()
    assert document["checks"][0] == {"group": "Stand-in", "name": "Volts", "passed": True, "value": 3.3, "unit": "V",
                                     "low": 3.0, "high": 3.6, "detail": document["checks"][0]["detail"]}


def test_old_and_new_reports_are_told_apart(jig: jig_app_harness.Harness) -> None:
    _prepare(jig)
    for number in (1, 2):
        assert _start(jig, b'{"action": "test", "board": "driver"}')[1]["run"] == number
        jig.app.step()
        assert jig.handle("GET", "/report.json")[1]["run"] == number
    assert jig.runs[-1] == ("driver", "test", None)
    history = jig.handle("GET", "/status")[1]["history"]
    assert [record["run"] for record in history] == [1, 2]
    assert history[0]["result"] == "PASS" and history[0]["trigger"] == "http"


@pytest.mark.parametrize(("selection", "body", "words"), [
    (None, b'{"action": "test"}', "no board is selected"),
    ("driver", b'{"action": "test", "board": "controller"}', "the driver board is selected"),
    ("driver", b'{"action": "program"}', "no image"),
])
def test_refused_runs(jig: jig_app_harness.Harness, selection: str | None, body: bytes, words: str) -> None:
    if selection:
        jig.handle("PUT", "/board", selection.encode())
    status, document = _start(jig, body)
    assert status == 409 and words in document["error"]
    jig.app.step()
    assert jig.runs == [] and jig.app.report is None and jig.app.run_count == 0


@pytest.mark.parametrize("body", [b"", b"[]", b"{}", b'{"action": "erase"}', b"\xff"])
def test_bad_run_request(jig: jig_app_harness.Harness, body: bytes) -> None:
    assert _start(jig, body)[0] == 400


def test_one_run_at_a_time(jig: jig_app_harness.Harness) -> None:
    _prepare(jig)
    assert _start(jig)[0] == 202
    status, document = _start(jig)
    assert status == 409 and document["error"] == "a run is in progress"


def test_requests_are_served_during_a_run(jig: jig_app_harness.Harness) -> None:
    _prepare(jig)
    seen: list[tuple[int, str]] = []

    def during(report: report_module.Report) -> None:
        for method, path in (("GET", "/status"), ("PUT", "/board")):
            answer = jig.signed(method, path, b"controller" if method == "PUT" else b"", busy=True)
            seen.append((answer.status, answer.body.decode()))
        status, document = _start(jig)
        seen.append((status, str(document["error"])))
        assert jig.handle("GET", "/status")[1]["run"]["state"] == "running"

    jig.during_run = during
    _start(jig)
    jig.app.step()
    assert [status for status, _ in seen] == [200, 409, 409]
    assert jig.app.selection == "driver" and jig.app.report.result() == "PASS"


def test_report_lines_poll_the_server_at_most_once_per_period(jig: jig_app_harness.Harness,
                                                              monkeypatch: pytest.MonkeyPatch) -> None:
    _prepare(jig)
    polls: list[bool] = []

    def poll(busy: bool = False) -> None:
        polls.append(busy)
        raise RuntimeError("server broke")

    def during(report: report_module.Report) -> None:
        monkeypatch.setattr(jig.app.server, "poll", poll)
        for _ in range(3):
            report.note("line")
        jig.jig.offset_ms += limits.HTTP_BUSY_PERIOD_MS
        report.note("line")

    jig.during_run = during
    _start(jig)
    jig.app.step()
    assert polls == [True] and jig.app.report.result() == "PASS"
    assert jig.app.last_error == "RuntimeError: server broke"
    assert jig.jig.feeds > 3


def test_suite_that_raises(jig: jig_app_harness.Harness) -> None:
    _prepare(jig)

    def during(report: report_module.Report) -> None:
        raise RuntimeError("broken")

    jig.during_run = during
    _start(jig)
    jig.app.step()
    assert jig.app.report.result() == "ABORTED" and jig.jig.power_offs >= 1
    assert jig.handle("GET", "/status")[1]["run"]["state"] == "done"
    assert jig.app.last_error == "RuntimeError: broken"


def _press(jig: jig_app_harness.Harness) -> None:
    jig.jig.pressed = True
    jig.app.step()
    jig.jig.offset_ms += limits.DEBOUNCE_MS
    jig.app.step()
    jig.jig.pressed = False
    jig.app.step()
    jig.jig.offset_ms += limits.DEBOUNCE_MS
    jig.app.step()


def test_button_runs_the_selected_board(jig: jig_app_harness.Harness) -> None:
    _prepare(jig)
    _press(jig)
    assert jig.runs == [("driver", "both", jig_app_harness.DRIVER_IMAGE)] and jig.app.report.trigger == "button"


def test_button_without_a_selection(jig: jig_app_harness.Harness) -> None:
    _press(jig)
    assert jig.runs == [] and jig.jig.leds[-1] == (False, True)
    document = jig.handle("GET", "/report.json")[1]
    assert (document["result"], document["board"], document["run"]) == ("ABORTED", "unknown", 1)
    assert "no board is selected" in jig.handle("GET", "/report")[1]


#### Log, key and upkeep ####

def test_no_answer_and_no_log_line_holds_the_key(jig: jig_app_harness.Harness,
                                                 capsys: pytest.CaptureFixture[str]) -> None:
    _prepare(jig)
    _start(jig)
    jig.app.step()
    answers = [jig.signed(method, path) for method, path in
               (("GET", "/status"), ("GET", "/report"), ("GET", "/report.json"), ("GET", "/log"))]
    answers.append(jig.unsigned("GET", "/status"))
    everything = b"".join(answer.body + str(answer.headers).encode() for answer in answers)
    everything += "".join(jig.app.log.pieces()).encode() + capsys.readouterr().out.encode()
    for form in (jig_app_harness.KEY, jig_app_harness.KEY.hex().encode(), jig_app_harness.KEY.hex().upper().encode()):
        assert form not in everything
    log = answers[3].body.decode()
    assert "run 1 finished: PASS" in log and "selected the driver board" in log


def test_log_and_history_are_capped() -> None:
    log = event_log.EventLog(lines=3)
    history = event_log.History(runs=2)
    for number in range(5):
        log.add(number * 1000, f"line {number}")
        history.add({"run": number})
    assert log.pieces() == ["2.0 line 2\n", "3.0 line 3\n", "4.0 line 4\n"]
    assert history.records() == [{"run": 3}, {"run": 4}]


def test_hmac_matches_the_standard_library() -> None:
    authenticator = auth.Authenticator(jig_app_harness.KEY, salt=b"saltsalt")
    signature = authenticator.sign_response("a", 200, "b", "c")
    expected = hmac.new(jig_app_harness.KEY, b"LCTJIG1-RESPONSE\na\n200\nb\nc\n", hashlib.sha256).hexdigest()
    assert signature == expected
    assert authenticator.issue(7).startswith(b"saltsalt".hex() + "00000007")


@pytest.mark.parametrize(("content", "good"), [
    (b"0f" * 32, True), (b"AB" * 32, True), (b"0f" * 32 + b"\r\n", True), (b"0f" * 31, False), (b"0f" * 33, False),
    (b"0g" * 32, False), (b"\xff" * 64, False), (b"", False),
])
def test_load_key(tmp_path: pathlib.Path, content: bytes, good: bool) -> None:
    path = tmp_path / "jig_key.txt"
    path.write_bytes(content)
    assert (auth.load_key(str(path)) is not None) == good
    assert auth.load_key(str(tmp_path / "missing")) is None


def test_restart_after_the_answer(jig: jig_app_harness.Harness) -> None:
    assert jig.handle("POST", "/restart") == (200, {"restart": True})
    jig.app.step()
    assert jig.jig.restarts == 0
    jig.jig.offset_ms += limits.RESTART_DELAY_MS
    jig.app.step()
    assert jig.jig.restarts == 1


def test_after_a_reset(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    with jig_app_harness.harness(monkeypatch, tmp_path) as jig:
        jig.jig.reset = True
        app_module = importlib.import_module("jig_firmware.app")
        app = app_module.App(jig.jig)
        assert app.status()["restart"] == "reset" and "partial image" in app.no_run_message()


def test_step_switches_off_after_an_error(jig: jig_app_harness.Harness, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail() -> bool:
        raise RuntimeError("button broke")

    monkeypatch.setattr(jig.app.button, "was_pressed", fail)
    jig.app.step()
    jig.app.step()
    assert jig.jig.power_offs == 2 and jig.app.last_error == "RuntimeError: button broke"
    assert sum("button broke" in line for line in jig.app.log.pieces()) == 1


def test_an_early_error_does_not_cut_off_the_network(jig: jig_app_harness.Harness,
                                                     monkeypatch: pytest.MonkeyPatch) -> None:
    polled: list[bool] = []

    def fail() -> bool:
        raise RuntimeError("button broke")

    monkeypatch.setattr(jig.app.button, "was_pressed", fail)
    monkeypatch.setattr(jig.app.link, "is_active", lambda: True)
    monkeypatch.setattr(jig.app.link, "poll", lambda: False)
    monkeypatch.setattr(jig.app.server, "poll", lambda busy=False: polled.append(busy))
    jig.app.step()
    assert polled == [False]


def test_a_run_that_cannot_start_is_not_retried(jig: jig_app_harness.Harness,
                                                monkeypatch: pytest.MonkeyPatch) -> None:
    attempts: list[int] = []

    def fail(self: object, *arguments: object) -> None:
        attempts.append(1)
        raise MemoryError("no memory")

    jig.handle("PUT", "/board", b"driver")
    assert jig.handle("POST", "/run", b'{"action": "test"}')[0] == 202
    monkeypatch.setattr(report_module.Report, "begin", fail)
    jig.app.step()
    jig.app.step()
    assert len(attempts) == 1 and not jig.runs
    assert jig.handle("POST", "/run", b'{"action": "test"}')[0] == 202


def test_persistent_errors_restart_the_pico(jig: jig_app_harness.Harness, monkeypatch: pytest.MonkeyPatch) -> None:
    broken = [True]

    def button() -> bool:
        if broken[0]:
            raise RuntimeError("button broke")
        return False

    monkeypatch.setattr(jig.app.button, "was_pressed", button)
    writes = storage.write_count
    # Not before the minimum uptime, however often it fails: a restart must not loop quickly.
    for _ in range(3 * limits.STEP_FAILURES_BEFORE_RESTART):
        jig.app.step()
    assert jig.jig.restarts == 0
    jig.jig.offset_ms += limits.STEP_FAILURE_RESTART_MIN_UPTIME_S * 1000
    # A good pass starts the count again.
    broken[0] = False
    jig.app.step()
    broken[0] = True
    for _ in range(limits.STEP_FAILURES_BEFORE_RESTART - 1):
        jig.app.step()
    assert jig.jig.restarts == 0
    power_offs = jig.jig.power_offs
    jig.app.step()
    assert jig.jig.restarts == 1 and jig.jig.power_offs > power_offs and storage.write_count == writes


def test_an_unfinished_report_says_running() -> None:
    report = report_module.Report(echo=lambda line: None)
    report.begin(1, 0, "driver", "both", "button", "abcd")
    report.check("One", True)
    assert report.text().splitlines()[1] == "RESULT: RUNNING (1 passed so far, 0 failed)"
    assert json.loads("".join(report.json_pieces(10)))["result"] is None
    report.finish(10)
    assert report.text().splitlines()[1] == "RESULT: PASS (1 passed, 0 failed)"


#### Tick counters that wrap ####

_STARTS = (jig_fakes.TICKS_PERIOD - 300, jig_fakes.TICKS_PERIOD // 2 - 300, 3 * jig_fakes.TICKS_PERIOD - 300)


@pytest.mark.parametrize("start_ms", _STARTS)
def test_times_across_the_wrap(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path, start_ms: int) -> None:
    monkeypatch.setattr(jig_app_harness.StubJig, "start_ms", start_ms)
    with jig_app_harness.harness(monkeypatch, tmp_path, selection="driver") as jig:
        nonce = jig.nonce()
        jig.jig.pressed = True
        for _ in range(3):
            jig.app.step()
            jig.jig.offset_ms += limits.DEBOUNCE_MS
        jig.jig.pressed = False
        jig.jig.offset_ms += 1000
        assert jig.signed("GET", "/status", nonce=nonce).status == 200
        run = jig.signed("GET", "/status").document()["run"]
        assert run["number"] == 1 and 0 <= run["age_s"] < 10 and 0 <= run["started_s"] < 10
        jig.app.schedule_restart()
        jig.app.step()
        assert jig.jig.restarts == 0
        jig.jig.offset_ms += limits.RESTART_DELAY_MS
        jig.app.step()
        assert jig.jig.restarts == 1
        jig.app.pending = True
        jig.jig.offset_ms += (limits.UPDATE_CONFIRM_TIMEOUT_S - 10) * 1000
        jig.app.step()
        assert jig.jig.restarts == 1
        jig.jig.offset_ms += 10_000
        jig.app.step()
        assert jig.jig.restarts == 2


def test_wifi_reconnects_at_once_after_days(monkeypatch: pytest.MonkeyPatch) -> None:
    with jig_fakes.installed(monkeypatch) as board:
        network_link = importlib.import_module("jig_firmware.network_link")
        monkeypatch.setattr(network_link.wifi, "SSID", "test network")
        clock = jig_app_harness.StubJig()
        clock.ticks_ms = lambda: jig_fakes.wrapped(board.now)
        link = network_link.NetworkLink(clock)
        link.poll()
        board.wifi_connected = True
        link.poll()
        # Lost after more than half a period of the counter: ticks_diff to the first attempt is negative.
        board.now = jig_fakes.TICKS_PERIOD // 2 + 60_000
        board.wifi_connected = False
        connects = sum(entry[0] == "connect" for entry in board.log)
        link.poll()
        assert sum(entry[0] == "connect" for entry in board.log) == connects + 1


#### WiFi ####

def test_wifi_is_restarted_after_a_long_time_offline(monkeypatch: pytest.MonkeyPatch) -> None:
    with jig_fakes.installed(monkeypatch) as board:
        network_link = importlib.import_module("jig_firmware.network_link")
        monkeypatch.setattr(network_link.wifi, "SSID", "test network")
        clock = jig_app_harness.StubJig()
        clock.ticks_ms = lambda: jig_fakes.wrapped(board.now)
        link = network_link.NetworkLink(clock)
        restarted: list[int] = []
        start_ms = jig_fakes.TICKS_PERIOD - limits.WIFI_REINIT_AFTER_MS // 2
        for second in range(limits.WIFI_REINIT_AFTER_MS // 1000 + 1):
            board.now = start_ms + second * 1000
            if link.poll():
                restarted.append(second)
        assert restarted == [limits.WIFI_REINIT_AFTER_MS // 1000]
        assert [entry[2] for entry in board.log if entry[0] == "wlan_active"] == [True, False, True]
        assert any(entry[0] == "wlan_config" for entry in board.log)

        for connected in (True, False, True):
            board.wifi_connected = connected
            link.poll()
        assert link.reconnects == 1 and link.address() == board.address and link.rssi() == board.rssi


def test_wifi_settings_come_from_the_root(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    (tmp_path / "wifi_config.py").write_text("SSID = 'net'\nPASSWORD = 'secret'\n", encoding="ascii")
    monkeypatch.setattr(sys, "path", [str(tmp_path), *sys.path])
    monkeypatch.delitem(sys.modules, "wifi_config", raising=False)
    monkeypatch.delitem(sys.modules, "jig_firmware.wifi", raising=False)
    import jig_firmware

    original = vars(jig_firmware).get("wifi")
    try:
        wifi = importlib.import_module("jig_firmware.wifi")
        assert (wifi.SSID, wifi.PASSWORD) == ("net", "secret")
    finally:
        sys.modules.pop("wifi_config", None)
        sys.modules.pop("jig_firmware.wifi", None)
        if original is not None:
            sys.modules["jig_firmware.wifi"] = original
            monkeypatch.setattr(jig_firmware, "wifi", original)
