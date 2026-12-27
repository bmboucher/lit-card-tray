"""
An ``app.App`` of the jig firmware on a stub jig in a temporary folder, a signed client over loopback sockets and a
stand-in for ``suite.run``, for the tests of the server, the API and the flash writes. The signing here is written
from the protocol with the standard library, not with the code under test.
"""

import collections.abc
import contextlib
import hashlib
import hmac
import importlib
import json
import pathlib
import socket
import threading
import time
import typing

import pydantic
import pytest

from jig_firmware import api, image, report as report_module, storage, web_server
from tests import jig_fakes

KEY = bytes(range(32))
DRIVER_IMAGE = b"\x01\x02" * 300 + b"LCTFW:driver;" + b"\x03" * 100
CONTROLLER_IMAGE = b"\x04\x05" * 700 + b"LCTFW:controller;" + b"\x06" * 100
_EMPTY_HASH = hashlib.sha256(b"").hexdigest()


class StubJig:
    """The parts of the jig that the app itself uses. ``sleep_ms`` advances the clock without waiting."""

    start_ms: int | None = None
    """Tick count at which a new jig starts; None for the PC's clock."""

    def __init__(self) -> None:
        self.offset_ms = 0 if self.start_ms is None else self.start_ms - int(time.monotonic() * 1000)
        self.pressed = False
        self.reset = False
        self.restarts = 0
        self.power_offs = 0
        self.feeds = 0
        self.leds: list[tuple[bool, bool]] = []

    def ticks_ms(self) -> int:
        return jig_fakes.wrapped(int(time.monotonic() * 1000) + self.offset_ms)

    def ticks_diff(self, later: int, earlier: int) -> int:
        return jig_fakes.ticks_diff(later, earlier)

    def sleep_ms(self, duration_ms: int) -> None:
        self.offset_ms += duration_ms

    def feed_watchdog(self) -> None:
        self.feeds += 1

    def start_pressed(self) -> bool:
        return self.pressed

    def set_leds(self, pass_on: bool, fail_on: bool) -> None:
        self.leds.append((pass_on, fail_on))

    def power_off(self) -> None:
        self.power_offs += 1

    def restart(self) -> None:
        self.restarts += 1

    def restarted_by_reset(self) -> bool:
        return self.reset


class Answer(pydantic.BaseModel):
    """A response as received."""

    status: int
    headers: dict[str, str]
    body: bytes

    def document(self) -> dict[str, typing.Any]:
        return json.loads(self.body)


class Harness:
    """The app, its server on a loopback port and the calls of the stand-in suite."""

    def __init__(self, app: typing.Any, jig: StubJig, folder: pathlib.Path) -> None:
        self.app = app
        self.jig = jig
        self.folder = folder
        self.dispatched: list[str] = []
        self.runs: list[tuple[str, str, bytes | None]] = []
        self.during_run: collections.abc.Callable[[report_module.Report], None] | None = None
        app.server = web_server.WebServer(
            jig, app.authenticator, self._dispatch, app.buffer, host="127.0.0.1", port=0)
        app.server.start()

    def run_suite(self, jig: object, report: report_module.Report, board: str, action: str,
                  load_image: collections.abc.Callable[[], image.Image]) -> None:
        """Stand-in for ``suite.run``: loads the image when the action programs and makes two checks."""
        loaded = None
        if action != "test":
            try:
                loaded = bytes(load_image().data)
            except image.ImageError as error:
                report.check("Flash image", False, str(error))
                report.abort("no usable flash image")
        self.runs.append((board, action, loaded))
        report.heading("Stand-in")
        report.measure("Volts", 3.3, 3.0, 3.6)
        if self.during_run is not None:
            self.during_run(report)
        report.check("Stand-in check", True)

    def handle(self, method: str, path: str, body: bytes = b"") -> tuple[int, typing.Any]:
        """Call the handler of a route directly: status and body (parsed when JSON)."""
        response = self.app.handle_request(api.Request(method, path, {}, body))
        data = b"".join(piece.encode() if isinstance(piece, str) else piece for piece in response.pieces())
        return response.status, json.loads(data) if response.content_type == api.JSON_TYPE else data.decode()

    #### Over the sockets ####

    def exchange(self, request: bytes, busy: bool = False, close_after_send: bool = False) -> Answer | None:
        """Send raw bytes from a thread while polling the server; None when nothing comes back."""
        port = self.app.server.port()
        received: list[bytes] = []
        reset: list[bool] = []

        def client() -> None:
            with socket.create_connection(("127.0.0.1", port), timeout=15) as connection:
                try:
                    connection.sendall(request)
                    if close_after_send:
                        connection.shutdown(socket.SHUT_WR)
                    while chunk := connection.recv(65536):
                        received.append(chunk)
                except ConnectionError:
                    reset.append(True)

        thread = threading.Thread(target=client)
        thread.start()
        while thread.is_alive():
            self.app.server.poll(busy)
            time.sleep(0.002)
        data = b"".join(received)
        # A server that closes with unread bytes resets the connection, which can cut off its answer.
        if reset and not _complete(data):
            return None
        return _parse(data)

    def unsigned(self, method: str, path: str, body: bytes = b"") -> Answer:
        answer = self.exchange(_request(method, path, {}, body))
        assert answer is not None
        return answer

    def nonce(self) -> str:
        return self.unsigned("GET", "/status").headers["x-jig-nonce"]

    def signed(self, method: str, path: str, body: bytes = b"", *, nonce: str | None = None, busy: bool = False,
               signed_body: bytes | None = None, key: bytes = KEY) -> Answer:
        """A signed request; ``signed_body`` signs another body than the one sent."""
        used = nonce or self.nonce()
        headers = auth_headers(key, method, path, used, body if signed_body is None else signed_body)
        answer = self.exchange(_request(method, path, headers, body), busy)
        assert answer is not None
        if "x-jig-response-auth" in answer.headers:
            assert answer.headers["x-jig-response-auth"] == response_signature(key, used, answer)
        return answer

    def _dispatch(self, request: api.Request) -> api.Response:
        self.dispatched.append(request.method + " " + request.path)
        return self.app.handle_request(request)


def sign(key: bytes, *fields: str) -> str:
    return hmac.new(key, "".join(field + "\n" for field in fields).encode(), hashlib.sha256).hexdigest()


def auth_headers(key: bytes, method: str, path: str, nonce: str, body: bytes) -> dict[str, str]:
    body_hash = hashlib.sha256(body).hexdigest() if body else _EMPTY_HASH
    return {"X-Jig-Nonce": nonce, "X-Jig-Body-SHA256": body_hash,
            "X-Jig-Auth": sign(key, "LCTJIG1", method, path, nonce, body_hash)}


def response_signature(key: bytes, request_nonce: str, answer: Answer) -> str:
    return sign(key, "LCTJIG1-RESPONSE", request_nonce, str(answer.status), hashlib.sha256(answer.body).hexdigest(),
                answer.headers["x-jig-nonce"])


@contextlib.contextmanager
def harness(monkeypatch: pytest.MonkeyPatch, folder: pathlib.Path, key: bool = True,
            selection: str | None = None) -> collections.abc.Generator[Harness]:
    """An app started in ``folder``, which stands for the root of the Pico."""
    monkeypatch.chdir(folder)
    if key and not (folder / "jig_key.txt").exists():
        (folder / "jig_key.txt").write_bytes(KEY.hex().encode())
    if selection is not None:
        (folder / "board.txt").write_bytes(selection.encode())
    with jig_fakes.installed(monkeypatch):
        app_module = importlib.import_module("jig_firmware.app")
        jig = StubJig()
        instance = Harness(app_module.App(jig), jig, folder)
        monkeypatch.setattr(app_module.suite, "run", instance.run_suite)
        monkeypatch.setattr(storage, "on_chunk", jig.feed_watchdog)
        try:
            yield instance
        finally:
            instance.app.server.close()


###### PRIVATE #######

def _request(method: str, path: str, headers: dict[str, str], body: bytes) -> bytes:
    lines = [f"{method} {path} HTTP/1.1", "Host: card-tray-jig.local"]
    lines += [f"{name}: {value}" for name, value in headers.items()]
    if body or method in ("PUT", "POST"):
        lines.append(f"Content-Length: {len(body)}")
    return ("\r\n".join(lines) + "\r\n\r\n").encode() + body


def _complete(data: bytes) -> bool:
    head, separator, body = data.partition(b"\r\n\r\n")
    return bool(separator) and f"content-length: {len(body)}\r\n".encode() in head.lower() + b"\r\n"


def _parse(data: bytes) -> Answer | None:
    if not data:
        return None
    head, _, body = data.partition(b"\r\n\r\n")
    lines = head.decode().split("\r\n")
    headers = {name.lower(): value.strip() for name, _, value in (line.partition(":") for line in lines[1:])}
    assert int(headers["content-length"]) == len(body)
    return Answer(status=int(lines[0].split()[1]), headers=headers, body=body)
