"""
The unmodified program of the test jig under a real MicroPython, against the simulators that the CPython tests use.
Skipped without an interpreter; name one in the environment variable MICROPYTHON.
"""

import collections.abc
import hashlib
import json
import pathlib
import re
import typing

import pydantic
import pytest

from jig_firmware import image as image_module
from jig_firmware import report as report_module
from jig_firmware import suite
from tests import jig_app_harness, jig_mp_host, jig_sim, jig_sim_controller

_INTERPRETER = jig_mp_host.interpreter()
_NUMBER = re.compile(r"(?<![0-9A-Fa-f])\d+(?:\.\d+)?(?![0-9A-Fa-f])")
pytestmark = pytest.mark.skipif(
    _INTERPRETER is None,
    reason=f"no MicroPython interpreter: set {jig_mp_host.ENVIRONMENT_VARIABLE} to one or put micropython on PATH")


class Scenario(pydantic.BaseModel):
    """One run of the suite: the board on the jig and the selection."""

    name: str
    board: str = "driver"
    """The selected kind."""
    on_jig: str = ""
    """The kind that is on the jig, when it differs from the selection."""
    action: str = "both"
    faults: dict[str, object] = pydantic.Field(default_factory=dict[str, object])
    jumpers: int = 0
    """Closed address jumpers of a driver board."""
    slots_in_use: int = 144
    """Number built into the firmware of a controller board."""
    result: str | None = None
    """Expected result, where the scenario is about one."""
    stored_image: str = "good"
    """``good``, ``none`` or ``other`` (the image of the other board)."""

    def jig(self) -> jig_sim.SimulatedJig:
        controller = (self.on_jig or self.board) == "controller"
        faults = jig_sim_controller.ControllerFaults() if controller else jig_sim.Faults()
        for name, value in self.faults.items():
            assert hasattr(faults, name), name
            setattr(faults, name, value)
        if isinstance(faults, jig_sim_controller.ControllerFaults):
            return jig_sim_controller.SimulatedControllerJig(faults, self.slots_in_use)
        return jig_sim.SimulatedJig(faults, self.jumpers)


def _driver(name: str, result: str | None = "FAIL", **faults: object) -> Scenario:
    return Scenario(name=f"driver-{name}", faults=faults, result=result)


def _controller(name: str, result: str | None = "FAIL", **faults: object) -> Scenario:
    return Scenario(name=f"controller-{name}", board="controller", faults=faults, result=result)


_SCENARIOS = [
    _driver("good", "PASS"),
    Scenario(name="driver-program", action="program", result="PASS"),
    Scenario(name="driver-test", action="test", faults={"firmware": "driver"}, result="PASS"),
    Scenario(name="driver-test-blank", action="test"),
    Scenario(name="driver-jumpers", jumpers=5, result="PASS"),
    _driver("locked", "PASS", locked=True),
    _driver("stuck-high", stuck_high={"L0"}),
    _driver("stuck-low", stuck_low={"P1"}),
    _driver("open-line", open_lines={"L2"}),
    _driver("shorted", shorted=[("L0", "L1")]),
    _driver("swapped", swapped_slots={3}),
    _driver("missing", None, board_missing=True),
    _driver("over-current", "ABORTED", short_circuit=True),
    _driver("powered-externally", None, powered_externally=True),
    _driver("signature", None, signature=b"\x1e\x00\x00"),
    _driver("fuses", None, fuses={0x1282: 0x01, 0x1287: 0x01, 0x1288: 0x00}),
    _driver("flash-corrupt", None, corrupt_flash_offset=200),
    _driver("no-echo", None, no_echo=True),
    _driver("wrong-echo", None, wrong_echo=True),
    _driver("nfault-low", None, nfault_stuck_low=True),
    _driver("nfault-low-awake", None, nfault_low_when_awake=True),
    _driver("address", None, answering_address=0x25),
    _driver("old-protocol", old_protocol=True),
    _driver("open-p9", None, open_pins={"P9"}),
    _driver("open-p3", None, open_pins={"P3"}),
    _driver("open-p10", None, open_pins={"P10"}),
    _driver("open-status-address", None, open_pins={"P7", "P11"}),
    _driver("open-outputs", None, open_pins={f"P{number}" for number in range(22, 30)}),
    _driver("open-supplies", None, open_pins={"P32", "P14", "P15", "P8"}),
    _driver("sj4-closed", None, sj4_closed=True),
    _driver("no-pullup", None, no_fault_pullup=True),
    Scenario(name="driver-no-image", stored_image="none", result="ABORTED"),
    Scenario(name="driver-wrong-image", stored_image="other", result="ABORTED"),
    Scenario(name="refused-controller-on-driver", on_jig="controller", result="ABORTED"),
    Scenario(name="refused-driver-on-controller", board="controller", on_jig="driver", result="ABORTED"),
    _controller("good", "PASS"),
    Scenario(name="controller-program", board="controller", action="program", result="PASS"),
    Scenario(name="controller-test", board="controller", action="test", faults={"firmware": "controller"},
             result="PASS"),
    Scenario(name="controller-few-slots", board="controller", slots_in_use=4, result="PASS"),
    _controller("locked", None, locked=True),
    _controller("over-current", "ABORTED", short_circuit=True),
    _controller("powered-externally", None, powered_externally=True),
    _controller("button", None, button_open=True),
    _controller("charger-stuck", None, charger_stuck_high=True),
    _controller("charger-open", None, open_pins={"P1"}),
    _controller("charger-dead", None, charger_dead=True),
    _controller("charger-latched", None, charger_latched=True),
    _controller("charger-surge", "ABORTED", surge_on_charger=True, surge_after_ms=200),
    _controller("battery", None, battery_reading=600),
    _controller("light-open", None, light_open=True),
    _controller("light-dark", None, light_reading=800),
    _controller("sda-low", None, sda_stuck_low=True),
    _controller("silent-address", None, silent_address=0x22),
    _controller("bad-frame", None, bad_frame=0x23),
    _controller("no-target", None, no_i2c_target=True),
    _controller("no-debug", None, no_debug=True),
    _controller("restarts", None, restarts=True),
    _controller("garbage", None, garbage=True),
    _controller("switch-stuck", None, sw_en_stuck=0.0),
    _controller("rail-off", None, rail_stuck_off=True),
    _controller("rail-on", None, rail_stuck_on=True),
    _controller("status-stuck", None, status_stuck=0.0),
]

_RUN = """
from jig_firmware import image, report as report_module, suite
report = report_module.Report()
report.begin(1, 12300, args["board"], args["action"], "button", "0123abcd")
buffer = bytearray(image.MAX_SIZE)
suite.run(codec.Jig(), report, args["board"], args["action"], lambda: image.load(args["board"], buffer))
report.finish(15000)
result = {"text": report.text(), "json": "".join(report.json_pieces(20000)), "result": report.result()}
"""


class _Run(pydantic.BaseModel):
    """The report of one run."""

    text: str
    document: dict[str, typing.Any]
    flash: bytes
    events: list[str]


@pytest.fixture(scope="module")
def suite_device(tmp_path_factory: pytest.TempPathFactory) -> collections.abc.Iterator[jig_mp_host.Device]:
    """One interpreter for all runs of the suite, so that the program is compiled once."""
    with _device(jig_mp_host.lay_out(tmp_path_factory.mktemp("suite"))) as device:
        yield device


@pytest.mark.parametrize("scenario", _SCENARIOS, ids=[scenario.name for scenario in _SCENARIOS])
def test_run_as_under_cpython(scenario: Scenario, suite_device: jig_mp_host.Device, tmp_path: pathlib.Path,
                              monkeypatch: pytest.MonkeyPatch) -> None:
    """The same run gives the same check lines, results and end state under both interpreters."""
    on_cpython = _run_on_cpython(scenario, tmp_path, monkeypatch)
    on_micropython = _run_on_micropython(scenario, suite_device)
    assert _verdicts(on_micropython.document) == _verdicts(on_cpython.document), on_micropython.text
    _assert_same_text(on_micropython.text, on_cpython.text)
    assert on_micropython.flash == on_cpython.flash
    assert on_micropython.events == on_cpython.events
    if scenario.result:
        assert on_micropython.document["result"] == scenario.result, on_micropython.text


#### Modules and memory ####

_IMPORT = """
import gc, sys
fakes.fake_time()
gc.collect()
sizes = []
before = gc.mem_alloc()
for name in args["names"]:
    start = gc.mem_alloc()
    __import__("jig_firmware." + name)
    gc.collect()
    sizes.append((name, gc.mem_alloc() - start))
total = gc.mem_alloc() - before
from jig_firmware import app
start = gc.mem_alloc()
instance = app.App(codec.Jig())
gc.collect()
result = {"modules": total, "app": gc.mem_alloc() - start, "sizes": sizes, "version": list(sys.implementation.version)}
"""


class _AppJig(jig_sim.SimulatedJig):
    """The simulated jig with what the app itself asks of it."""

    def __init__(self) -> None:
        super().__init__()
        self.pressed = False

    def start_pressed(self) -> bool:
        return self.pressed


def test_every_module_imports(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = jig_mp_host.lay_out(tmp_path)
    package = root / "app_a" / "jig_firmware"
    names = sorted(".".join(path.relative_to(package).with_suffix("").parts) for path in package.rglob("*.py")
                   if path.name != "__init__.py")
    with _device(root, _AppJig()) as device:
        report = device.run(_IMPORT, names=names)
    with capsys.disabled():
        largest = sorted(report["sizes"], key=lambda entry: -entry[1])[:6]
        print(f"\nMicroPython {report['version'][:3]}, 64 bit: modules {report['modules']} B, "
              f"App {report['app']} B; largest imports (with their imports): {largest}")


#### The server and its routes ####

_SERVE = """
if args["request"] is not None:
    fakes.Net.pending.append([args["request"], args["chunk"], args["ends"]])
del fakes.Net.sent[:]
for _ in range(args["steps"]):
    app.step()
result = [bytes(sent) for sent in fakes.Net.sent]
"""

_START_APP = """
from jig_firmware import app as app_module
fakes.BOARD.connected = True
app = app_module.App(codec.Jig())
"""


class _Client:
    """Signed requests to the app of a device, over the fake sockets."""

    def __init__(self, device: jig_mp_host.Device) -> None:
        self.device = device
        device.run(_START_APP)

    def step(self, request: bytes | None = None, *, chunk: int = 4096, ends: bool = True,
             steps: int = 1) -> list[jig_app_harness.Answer]:
        sent = self.device.run(_SERVE, request=request, chunk=chunk, ends=ends, steps=steps)
        return [_parse(data) for data in sent if data]

    def nonce(self) -> str:
        return self.step(_request("GET", "/status", {}, b""))[0].headers["x-jig-nonce"]

    def signed(self, method: str, path: str, body: bytes = b"", *, nonce: str | None = None,
               signed_body: bytes | None = None, chunk: int = 4096) -> jig_app_harness.Answer:
        used = nonce or self.nonce()
        headers = jig_app_harness.auth_headers(
            jig_mp_host.KEY, method, path, used, body if signed_body is None else signed_body)
        answer = self.step(_request(method, path, headers, body), chunk=chunk)[0]
        if "x-jig-response-auth" in answer.headers:
            assert answer.headers["x-jig-response-auth"] == jig_app_harness.response_signature(
                jig_mp_host.KEY, used, answer)
        return answer


@pytest.fixture
def client(tmp_path: pathlib.Path) -> collections.abc.Iterator[_Client]:
    with _device(jig_mp_host.lay_out(tmp_path, selection=None), _AppJig()) as device:
        yield _Client(device)


def test_routes(client: _Client) -> None:
    jig = typing.cast(_AppJig, client.device.jig)
    status = client.signed("GET", "/status")
    assert status.status == 200 and status.document()["board"] is None
    assert status.document()["micropython"].count(".") == 2
    assert client.signed("GET", "/report").status == 404
    assert client.signed("GET", "/report.json").status == 404
    assert client.signed("POST", "/run", b'{"action": "both"}').status == 409
    assert client.signed("PUT", "/board", b"other").status == 400
    assert client.signed("PUT", "/board", b"\xff").status == 400
    assert client.signed("PUT", "/board", b"driver").document() == {"board": "driver", "changed": True}
    assert client.signed("PUT", "/board", b"driver").document() == {"board": "driver", "changed": False}

    for board, data in (("driver", jig_sim.IMAGE), ("controller", jig_sim.CONTROLLER_IMAGE)):
        answer = client.signed("PUT", f"/image/{board}", data, chunk=100)
        assert answer.status == 200 and answer.document()["sha256"] == hashlib.sha256(data).hexdigest()
    assert client.signed("PUT", "/image/driver", jig_sim.CONTROLLER_IMAGE).status == 422
    assert client.signed("PUT", "/image/driver", b"").status == 422
    assert client.signed("PUT", "/image/driver", bytes(48 * 1024 + 1)).status == 413

    for body in (b"[]", b"{", b'{"action": "no"}', b'{"other": 1}', b"\xff"):
        assert client.signed("POST", "/run", body).status == 400, body
    assert client.signed("POST", "/run", b'{"action": "both", "board": "controller"}').status == 409
    assert client.signed("POST", "/run", b'{"action": "both", "board": "driver"}').status == 202
    client.step()
    text = client.signed("GET", "/report")
    assert text.status == 200 and b"RESULT: PASS" in text.body, text.body.decode()
    document = client.signed("GET", "/report.json").document()
    assert document["result"] == "PASS" and document["checks"] and document["image"]["size"] == len(jig_sim.IMAGE)
    status = client.signed("GET", "/status").document()
    assert status["run"]["state"] == "done" and status["history"][0]["result"] == "PASS"
    log = client.signed("GET", "/log")
    assert b"run 1 finished: PASS" in log.body

    assert client.signed("GET", "/nothing").status == 404
    assert client.signed("POST", "/status").status == 405
    assert client.signed("GET", "/update").document()["inactive"] == "b"
    assert client.signed("PUT", "/update/file/jig_firmware/wifi_config.py", b"x").status == 400
    assert client.signed("POST", "/update/activate", b"{").status == 400
    assert client.signed("POST", "/update/activate", b'{"id": "1", "files": {}}').status == 422
    assert jig.restarts == 0
    assert client.signed("POST", "/restart").document() == {"restart": True}
    jig.sleep_ms(1000)
    client.step()
    assert jig.restarts == 1


def test_button_runs_and_refusals(client: _Client) -> None:
    jig = typing.cast(_AppJig, client.device.jig)
    for selected in (False, True):
        if selected:
            assert client.signed("PUT", "/board", b"controller").status == 200
        jig.pressed = True
        client.step()
        jig.sleep_ms(50)
        client.step()
        jig.pressed = False
        client.step()
        jig.sleep_ms(50)
        client.step()
        report = client.signed("GET", "/report").body
        assert b"RESULT: ABORTED" in report, report.decode()
    assert b"this is a driver board" in report


def test_requests_during_a_run(client: _Client) -> None:
    jig = typing.cast(_AppJig, client.device.jig)
    assert client.signed("PUT", "/board", b"driver").status == 200
    nonces = [client.nonce() for _ in range(3)]
    requests: list[bytes] = []
    for nonce, (method, path, body) in zip(nonces, (
            ("GET", "/report.json", b""), ("PUT", "/image/driver", jig_sim.IMAGE), ("GET", "/status", b""))):
        headers = jig_app_harness.auth_headers(jig_mp_host.KEY, method, path, nonce, body)
        requests.append(_request(method, path, headers, body))
    jig.pressed = True
    client.step()
    jig.sleep_ms(50)
    client.device.run("for data in args['requests']:\n    fakes.Net.pending.append([data, 4096, True])",
                      requests=requests)
    # The first step after the debounce starts the run, which serves the waiting requests between its report lines.
    answers = client.step()
    assert [answer.status for answer in answers] == [200, 409, 200], answers
    assert answers[0].document()["state"] == "running" and answers[2].document()["run"]["state"] == "running"


def test_refused_requests(client: _Client) -> None:
    unsigned = client.step(_request("PUT", "/board", {}, b"driver"))[0]
    assert unsigned.status == 401 and unsigned.body == b"authentication required"
    used = client.nonce()
    assert client.signed("GET", "/status", nonce=used).status == 200
    assert client.signed("GET", "/status", nonce=used).status == 401
    headers = jig_app_harness.auth_headers(bytes(32), "GET", "/status", client.nonce(), b"")
    assert client.step(_request("GET", "/status", headers, b""))[0].status == 401
    assert client.signed("PUT", "/board", b"driver", signed_body=b"other").status == 400
    assert client.signed("PUT", "/board", b"x" * 17).status == 413

    for changed, expected in (({"Content-Length": "x"}, 400), ({"Transfer-Encoding": "chunked"}, 411),
                              ({"Content-Length": "9"}, 400)):
        headers = jig_app_harness.auth_headers(jig_mp_host.KEY, "PUT", "/board", client.nonce(), b"driver")
        head = "".join(f"{name}: {value}\r\n" for name, value in (headers | changed).items())
        answer = client.step(f"PUT /board HTTP/1.1\r\n{head}\r\n".encode() + b"driver")[0]
        assert answer.status == expected, changed
    # A client that stops in the middle of the body, one that only stops, one that sends no end and too long a head.
    headers = jig_app_harness.auth_headers(jig_mp_host.KEY, "PUT", "/board", client.nonce(), b"driver")
    assert client.step(_request("PUT", "/board", headers, b"driver")[:-3], ends=False)[0].status == 400
    assert not client.step(b"GET /status HTTP", ends=False)
    assert not client.step(b"GET /status HTTP")
    assert client.step(b"GET /status HTTP/1.1\r\nX: " + b"a" * 3000 + b"\r\n\r\n")[0].status == 401
    assert client.step(b"\xff\r\n\r\n")[0].status == 401
    assert client.step(b"GET\r\nX-Jig-Nonce: 1\r\n\r\n")[0].status == 401

    for _ in range(70):
        answer = client.signed("GET", "/status")
        if answer.status != 200:
            break
    assert answer.status == 503 and answer.headers["retry-after"] == "5"


def test_no_key_and_errors_in_the_loop(tmp_path: pathlib.Path) -> None:
    root = jig_mp_host.lay_out(tmp_path, selection=None)
    (root / "jig_key.txt").write_bytes(b"not a key")
    with _device(root, _AppJig()) as device:
        client = _Client(device)
        assert client.step(_request("GET", "/status", {}, b""))[0].status == 503
        result = device.run("""
fakes.Net.bind_error = True
app.server.close()
app.step()
first = app.last_error
def fail():
    raise ValueError("boom")
fakes.Net.bind_error = False
app.button.was_pressed = fail
app.step()
app.step()
result = [first, app.last_error]
""")
        assert result[0].startswith("OSError") and result[1] == "ValueError: boom"


#### The boot stage, the running program and updates ####

_BOOT = """
import fakes
fakes.fake_time()
fakes.mount_slots()
fakes.BOARD.connected = True
fakes.BOARD.inputs.update(args["inputs"])
# A reset ends the interpreter, as it ends the program on the Pico: nothing can catch it.
fakes.BOARD.on_reset = lambda: rpc("jig", "reset")

def idle():
    sent = bytes(fakes.Net.sent.pop()) if fakes.Net.sent else b""
    reply = rpc("jig", "idle", sent)
    if reply is None:
        raise KeyboardInterrupt
    request, advance_ms = reply
    fakes.BOARD.now += advance_ms
    if request:
        fakes.Net.pending.append([request, 4096, True])

fakes.BOARD.on_sleep = idle
try:
    exec(compile(open("main.py").read(), "main.py", "exec"), {"__name__": "__main__"})
    result = "returned"
except KeyboardInterrupt:
    result = "interrupted"
"""


class _Reset(Exception):
    """The device reset itself."""


_Exchange = collections.abc.Generator[tuple[bytes, int], jig_app_harness.Answer, None]


class _Script:
    """What happens to a running program: ``exchange`` yields (request, milliseconds to skip) and receives answers."""

    def __init__(self, exchange: _Exchange | None = None) -> None:
        self.exchange = exchange
        self.waiting = False
        self.started = False

    def idle(self, sent: bytes) -> tuple[bytes, int] | None:
        if self.exchange is None or (self.waiting and not sent):
            return None if self.exchange is None else (b"", 0)
        try:
            request, advance_ms = self.exchange.send(_parse(sent)) if sent else next(self.exchange)
        except StopIteration:
            return None
        self.waiting = bool(request)
        return request, advance_ms

    def reset(self) -> None:
        raise _Reset


def _boot(root: pathlib.Path, script: _Script, inputs: dict[int, int] | None = None) -> tuple[str, list[str]]:
    """One power-up through main.py: how it ended and what was printed."""
    with _device(root, script) as device:
        try:
            return device.run(_BOOT, inputs=inputs or {20: 1}), device.printed
        except _Reset:
            return "reset", device.printed


def _ask(method: str, path: str, body: bytes = b"") -> collections.abc.Generator[
        tuple[bytes, int], jig_app_harness.Answer, jig_app_harness.Answer]:
    nonce = (yield _request("GET", "/status", {}, b""), 0).headers["x-jig-nonce"]
    headers = jig_app_harness.auth_headers(jig_mp_host.KEY, method, path, nonce, body)
    return (yield _request(method, path, headers, body), 0)


def _wait(steps: int, advance_ms: int = 0) -> collections.abc.Generator[tuple[bytes, int], jig_app_harness.Answer,
                                                                          None]:
    for _ in range(steps):
        yield b"", advance_ms


def _new_program(root: pathlib.Path, program_id: str, broken: bool = False) -> dict[str, bytes]:
    package = root / "app_a" / "jig_firmware"
    files = {"jig_firmware/" + path.relative_to(package).as_posix(): path.read_bytes()
             for path in package.rglob("*.py")}
    files["jig_firmware/version.py"] = f'ID = "{program_id}"\nPROJECT = "test"\n'.encode()
    if broken:
        files["jig_firmware/app.py"] = b"raise ImportError('simulated broken program')\n"
    return files


def _update(files: dict[str, bytes], program_id: str, seen: list[object]) -> _Exchange:
    status = yield from _ask("GET", "/status")
    seen.append(status.document()["program"])
    for path, content in files.items():
        answer = yield from _ask("PUT", f"/update/file/{path}", content)
        assert answer.status == 200, (path, answer.body)
    digests = {path: hashlib.sha256(content).hexdigest() for path, content in files.items()}
    body = json.dumps({"id": program_id, "files": digests}).encode()
    seen.append((yield from _ask("POST", "/update/activate", body)).document())
    yield from _wait(100, 100)
    pytest.fail("the jig did not restart")


def _look(seen: list[object]) -> _Exchange:
    seen.append((yield from _ask("GET", "/status")).document()["program"])
    yield from _wait(3)


def test_start_up_through_main(tmp_path: pathlib.Path) -> None:
    root = jig_mp_host.lay_out(tmp_path)
    seen: list[object] = []
    ended, printed = _boot(root, _Script(_look(seen)))
    assert ended == "interrupted", printed
    assert seen == [{"id": "source", "project": "", "slot": "a", "pending": False, "boot_stage": 1}]
    assert any("http://192.168.1.2/" in line for line in printed)
    assert not (root / "boot_state.txt").exists()
    # START held at power-up: maintenance mode, no program.
    ended, printed = _boot(root, _Script(_wait(10)), inputs={20: 0})
    assert ended == "returned" and any("maintenance mode" in line for line in printed)


def test_update_is_confirmed(tmp_path: pathlib.Path) -> None:
    root = jig_mp_host.lay_out(tmp_path)
    seen: list[object] = []
    ended, printed = _boot(root, _Script(_update(_new_program(root, "second"), "second", seen)))
    assert ended == "reset", printed
    assert (root / "boot_state.txt").read_bytes() == b"active=a\npending=b\ntries=2\n"
    ended, printed = _boot(root, _Script(_look(seen)))
    assert ended == "interrupted", printed
    assert seen[1] == {"result": "activated"}
    assert seen[2] == {"id": "second", "project": "test", "slot": "b", "pending": True, "boot_stage": 1}
    assert (root / "boot_state.txt").read_bytes() == b"active=b\n"
    ended, printed = _boot(root, _Script(_look(seen)))
    assert typing.cast("dict[str, object]", seen[3])["pending"] is False


def test_broken_update_is_rolled_back(tmp_path: pathlib.Path) -> None:
    root = jig_mp_host.lay_out(tmp_path)
    seen: list[object] = []
    _boot(root, _Script(_update(_new_program(root, "bad", broken=True), "bad", seen)))
    ended, printed = _boot(root, _Script(_wait(10)))
    assert ended == "reset" and any("simulated broken program" in line for line in printed), printed
    assert (root / "boot_state.txt").read_bytes() == b"active=a\n"
    ended, printed = _boot(root, _Script(_look(seen)))
    assert typing.cast("dict[str, object]", seen[-1])["slot"] == "a"


def test_unconfirmed_update_is_given_up(tmp_path: pathlib.Path) -> None:
    root = jig_mp_host.lay_out(tmp_path)
    seen: list[object] = []
    _boot(root, _Script(_update(_new_program(root, "quiet"), "quiet", seen)))
    for tries in (1, 0):
        ended, printed = _boot(root, _Script(_wait(100, 10_000)))
        assert ended == "reset" and any("restarting" in line for line in printed), printed
        assert (root / "boot_state.txt").read_bytes() == f"active=a\npending=b\ntries={tries}\n".encode()
    ended, printed = _boot(root, _Script(_look(seen)))
    assert ended == "interrupted" and (root / "boot_state.txt").read_bytes() == b"active=a\n"
    assert typing.cast("dict[str, object]", seen[-1])["slot"] == "a"


@pytest.mark.parametrize("state", [b"nonsense", b"active=c\n", b"active=a\npending=a\ntries=1\n"])
def test_bad_state_file(tmp_path: pathlib.Path, state: bytes) -> None:
    root = jig_mp_host.lay_out(tmp_path)
    (root / "boot_state.txt").write_bytes(state)
    seen: list[object] = []
    ended, printed = _boot(root, _Script(_look(seen)))
    assert ended == "interrupted" and typing.cast("dict[str, object]", seen[0])["slot"] == "a", printed


def test_boot_stage_faults(tmp_path: pathlib.Path) -> None:
    """The boot stage where a whole start does not take it: a bouncing button, a refused watchdog, a failing program."""
    with _device(jig_mp_host.lay_out(tmp_path)) as device:
        assert device.run("fakes.fake_time()\nimport check_boot\nresult = check_boot.run()") == "done"


def test_start_without_wifi_settings(tmp_path: pathlib.Path) -> None:
    root = jig_mp_host.lay_out(tmp_path)
    (root / "wifi_config.py").unlink()
    with _device(root) as device:
        assert device.run("from jig_firmware import wifi\nresult = wifi.SSID == wifi.PLACEHOLDER_SSID") is True


#### Modules on their own ####

@pytest.mark.parametrize("snippet", ["storage", "hardware", "network", "small", "app", "checks", "updi"])
def test_on_the_device(tmp_path: pathlib.Path, snippet: str) -> None:
    """The assertions are in ``jig_mp_device/check_<snippet>.py``, which runs on the device."""
    with _device(jig_mp_host.lay_out(tmp_path)) as device:
        result = device.run(f"fakes.fake_time()\nimport check_{snippet}\nresult = check_{snippet}.run()")
    assert result == "done"


###### PRIVATE #######

def _device(root: pathlib.Path, jig: object = None) -> jig_mp_host.Device:
    assert _INTERPRETER is not None
    return jig_mp_host.Device(_INTERPRETER, root, jig)


def _run_on_cpython(scenario: Scenario, folder: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> _Run:
    _store_image(jig_mp_host.lay_out(folder), scenario)
    monkeypatch.chdir(folder)
    jig = scenario.jig()
    report = report_module.Report(echo=lambda line: None)
    report.begin(1, 12300, scenario.board, scenario.action, "button", "0123abcd")
    buffer = bytearray(image_module.MAX_SIZE)
    suite.run(jig, report, scenario.board, scenario.action, lambda: image_module.load(scenario.board, buffer))
    report.finish(15000)
    return _Run(text=report.text(), document=json.loads("".join(report.json_pieces(20000))),
                flash=bytes(jig.chip.flash), events=jig.events)


def _run_on_micropython(scenario: Scenario, device: jig_mp_host.Device) -> _Run:
    root = pathlib.Path(device.run("result = fakes.root()"))
    (root / "images" / "driver.bin").write_bytes(jig_sim.IMAGE)
    (root / "images" / "controller.bin").write_bytes(jig_sim.CONTROLLER_IMAGE)
    _store_image(root, scenario)
    jig = scenario.jig()
    device.jig = jig
    answer = device.run(_RUN, board=scenario.board, action=scenario.action)
    return _Run(text=answer["text"], document=json.loads(answer["json"]), flash=bytes(jig.chip.flash),
                events=jig.events)


def _store_image(root: pathlib.Path, scenario: Scenario) -> None:
    path = root / "images" / f"{scenario.board}.bin"
    if scenario.stored_image == "none":
        path.unlink()
    elif scenario.stored_image == "other":
        path.write_bytes(jig_sim.CONTROLLER_IMAGE if scenario.board == "driver" else jig_sim.IMAGE)


def _assert_same_text(shown: str, expected: str) -> None:
    """
    Line by line. A printed number may differ by one in its last place: MicroPython's float formatting does not round
    exactly as CPython's does.
    """
    lines, others = shown.splitlines(), expected.splitlines()
    assert len(lines) == len(others), shown
    for line, other in zip(lines, others):
        assert _NUMBER.sub("#", line) == _NUMBER.sub("#", other)
        for number, wanted in zip(_NUMBER.findall(line), _NUMBER.findall(other)):
            places = len(number.partition(".")[2])
            limit = 1.5 * 10**-places if places else 0
            assert abs(float(number) - float(wanted)) <= limit, (line, other)


def _verdicts(document: dict[str, typing.Any]) -> list[object]:
    checks = [(check["group"], check["name"], check["passed"]) for check in document["checks"]]
    return [document["result"], document["failed"], checks]


def _request(method: str, path: str, headers: dict[str, str], body: bytes) -> bytes:
    lines = [f"{method} {path} HTTP/1.1", "Host: card-tray-jig.local"]
    lines += [f"{name}: {value}" for name, value in headers.items()]
    if body or method in ("PUT", "POST"):
        lines.append(f"Content-Length: {len(body)}")
    return ("\r\n".join(lines) + "\r\n\r\n").encode() + body


def _parse(data: bytes) -> jig_app_harness.Answer:
    head, _, body = data.partition(b"\r\n\r\n")
    lines = head.decode().split("\r\n")
    headers = {name.lower(): value.strip() for name, _, value in (line.partition(":") for line in lines[1:])}
    assert int(headers["content-length"]) == len(body)
    return jig_app_harness.Answer(status=int(lines[0].split()[1]), headers=headers, body=body)
