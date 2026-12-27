"""The HTTP server of the jig firmware, over real sockets on the loopback interface."""

import collections.abc
import gc
import hashlib
import inspect
import pathlib
import socket
import time
import typing

import pytest

from jig_firmware import api, limits
from tests import jig_app_harness

_BODIES = {
    "/board": b"controller",
    "/image/driver": jig_app_harness.DRIVER_IMAGE,
    "/image/controller": jig_app_harness.CONTROLLER_IMAGE,
    "/run": b'{"action": "test"}',
    "/update/file/jig_firmware/extra.py": b"X = 1\n",
    # The running program: accepted, and nothing is changed.
    "/update/activate": b'{"id": "source", "files": {}}',
}
_PREFIX_EXAMPLES = {"/update/file/": "jig_firmware/extra.py"}
"""What completes the path of a prefix route."""
_ROUTES = [(route[0], route[1] + (_PREFIX_EXAMPLES[route[1]] if route[2] else "")) for route in api.ROUTES]


@pytest.fixture
def jig(monkeypatch: pytest.MonkeyPatch,
        tmp_path: pathlib.Path) -> collections.abc.Iterator[jig_app_harness.Harness]:
    with jig_app_harness.harness(monkeypatch, tmp_path, selection="driver") as instance:
        yield instance


def _state(jig: jig_app_harness.Harness) -> str:
    files = {str(path): path.read_bytes() for path in jig.folder.rglob("*") if path.is_file()}
    app: typing.Any = jig.app
    # "_restart_asked" and "_queued" are what a changing request would leave behind.
    return f"{files} {app.selection} {app.run_count} {vars(app)['_queued']} {vars(app)['_restart_asked']}"


@pytest.mark.parametrize(("method", "path"), _ROUTES)
@pytest.mark.parametrize("fault", ["unsigned", "wrong key", "replayed", "expired", "other salt", "altered body"])
def test_every_route_refuses(jig: jig_app_harness.Harness, method: str, path: str, fault: str) -> None:
    body = _BODIES.get(path, b"")
    before = _state(jig)
    expected = 401
    if fault == "unsigned":
        answer = jig.unsigned(method, path, body)
    elif fault == "wrong key":
        answer = jig.signed(method, path, body, key=bytes(32))
    elif fault == "replayed":
        nonce = jig.nonce()
        assert jig.signed("GET", "/status", nonce=nonce).status == 200
        jig.dispatched.clear()
        answer = jig.signed(method, path, body, nonce=nonce)
    elif fault == "expired":
        nonce = jig.nonce()
        jig.jig.offset_ms += (limits.NONCE_LIFETIME_S + 2) * 1000
        answer = jig.signed(method, path, body, nonce=nonce)
    elif fault == "other salt":
        nonce = jig.nonce()
        answer = jig.signed(method, path, body, nonce=("0" * 16 if nonce[0] != "0" else "1" * 16) + nonce[16:])
    else:
        sent = body[:-1] + bytes((body[-1] ^ 1,)) if body else body
        answer = jig.signed(method, path, sent, signed_body=body or b"x")
        expected = 400
    assert answer.status == expected, answer.body
    assert jig.dispatched == []
    assert _state(jig) == before


def test_every_handler_is_in_the_route_table() -> None:
    handlers = {function for _, function in inspect.getmembers(api, inspect.isfunction)
                if list(inspect.signature(function).parameters) == ["app", "request"]
                and function is not api.dispatch}
    assert handlers == {route[5] for route in api.ROUTES}


@pytest.mark.parametrize(("method", "path"), _ROUTES)
def test_every_route_answers_a_signed_request(jig: jig_app_harness.Harness, method: str, path: str) -> None:
    answer = jig.signed(method, path, _BODIES.get(path, b""))
    assert answer.status in (200, 202, 404), answer.body
    assert jig.dispatched == [f"{method} {path}"]
    assert "x-jig-response-auth" in answer.headers and answer.headers["cache-control"] == "no-store"
    assert answer.headers["connection"] == "close"


def test_the_401_says_nothing_but_a_nonce(jig: jig_app_harness.Harness) -> None:
    for path in ("/status", "/no/such/path"):
        answer = jig.unsigned("GET", path)
        assert answer.status == 401 and answer.body == b"authentication required"
        assert set(answer.headers) == {"content-type", "content-length", "cache-control", "connection", "x-jig-nonce"}
        assert len(answer.headers["x-jig-nonce"]) == 32


def test_response_signature_covers_the_body(jig: jig_app_harness.Harness) -> None:
    nonce = jig.nonce()
    answer = jig.signed("GET", "/status", nonce=nonce)
    altered = answer.model_copy(update={"body": answer.body + b" "})
    signature = answer.headers["x-jig-response-auth"]
    assert jig_app_harness.response_signature(jig_app_harness.KEY, nonce, altered) != signature


def test_next_nonce_of_an_answer_is_usable(jig: jig_app_harness.Harness) -> None:
    first = jig.signed("GET", "/status")
    assert jig.signed("GET", "/status", nonce=first.headers["x-jig-nonce"]).status == 200


def test_unsigned_requests_cost_nothing(jig: jig_app_harness.Harness, monkeypatch: pytest.MonkeyPatch) -> None:
    # A thousand exchanges can take longer than a nonce lives on a loaded machine.
    monkeypatch.setattr(limits, "NONCE_LIFETIME_S", 3600)
    # The server collects garbage for every request, which in a whole test session takes CPython tens of ms.
    monkeypatch.setattr(gc, "collect", lambda: 0)
    nonce = jig.nonce()
    logged = jig.app.log.pieces()
    for _ in range(1000):
        assert jig.unsigned("GET", "/status").status == 401
    assert vars(jig.app.authenticator)["_used"] == {}
    assert jig.app.log.pieces() == logged
    assert jig.signed("GET", "/status", nonce=nonce).status == 200


def test_used_nonces_are_capped(jig: jig_app_harness.Harness) -> None:
    nonce = jig.nonce()
    for _ in range(limits.NONCE_MAX_USED):
        answer = jig.signed("GET", "/status", nonce=nonce)
        assert answer.status == 200
        nonce = answer.headers["x-jig-nonce"]
    jig.dispatched.clear()
    answer = jig.signed("GET", "/status", nonce=nonce)
    assert answer.status == 503 and answer.headers["retry-after"] == str(limits.NONCE_RETRY_AFTER_S)
    assert "x-jig-response-auth" not in answer.headers and jig.dispatched == []
    jig.jig.offset_ms += (limits.NONCE_LIFETIME_S + 1) * 1000
    assert jig.signed("GET", "/status").status == 200


def test_without_a_key_everything_is_503(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    with jig_app_harness.harness(monkeypatch, tmp_path, key=False) as jig:
        for method, path in _ROUTES:
            answer = jig.unsigned(method, path)
            assert answer.status == 503 and b"no key on this jig" in answer.body
            assert "retry-after" not in answer.headers and "x-jig-nonce" not in answer.headers
        assert jig.dispatched == []


@pytest.mark.parametrize(("method", "path", "body", "status"), [
    ("GET", "/nothing", b"", 404),
    ("POST", "/status", b"", 405),
    ("PUT", "/board", b"x" * 17, 413),
    ("PUT", "/image/driver", bytes(49153), 413),
    ("GET", "/status", b"x", 413),
])
def test_signed_requests_that_are_refused(jig: jig_app_harness.Harness, method: str, path: str, body: bytes,
                                          status: int) -> None:
    answer = jig.signed(method, path, body)
    assert answer.status == status and "error" in answer.document()
    assert jig.dispatched == []


def _head(jig: jig_app_harness.Harness, extra: str, body: bytes = b"") -> bytes:
    headers = jig_app_harness.auth_headers(jig_app_harness.KEY, "PUT", "/board", jig.nonce(), b"controller")
    lines = ["PUT /board HTTP/1.1"] + [f"{name}: {value}" for name, value in headers.items()]
    return ("\r\n".join(lines) + "\r\n" + extra + "\r\n").encode() + body


@pytest.mark.parametrize(("extra", "status"), [
    ("", 411),
    ("Transfer-Encoding: chunked\r\n", 411),
    ("Content-Length: ten\r\n", 400),
])
def test_length_header(jig: jig_app_harness.Harness, extra: str, status: int) -> None:
    answer = jig.exchange(_head(jig, extra))
    assert answer is not None and answer.status == status and jig.dispatched == []


def test_short_body(jig: jig_app_harness.Harness) -> None:
    answer = jig.exchange(_head(jig, "Content-Length: 10\r\n", b"contr"), close_after_send=True)
    assert answer is not None and answer.status == 400 and jig.app.selection == "driver"


def test_slow_body_times_out(jig: jig_app_harness.Harness, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(limits, "HTTP_BODY_IDLE_MS", 200)
    answer = jig.exchange(_head(jig, "Content-Length: 10\r\n", b"contr"))
    assert answer is not None and answer.status == 400 and jig.dispatched == []


def test_oversized_header_block_fails_authentication(jig: jig_app_harness.Harness) -> None:
    headers = jig_app_harness.auth_headers(jig_app_harness.KEY, "GET", "/status", jig.nonce(), b"")
    lines = ["GET /status HTTP/1.1"] + [f"{name}: {value}" for name, value in headers.items()]
    lines.append("Cookie: " + "x" * limits.HTTP_HEADER_MAX_BYTES)
    answer = jig.exchange(("\r\n".join(lines) + "\r\n\r\n").encode())
    assert answer is None or answer.status == 401
    assert jig.dispatched == []


def test_stalled_header_is_dropped(jig: jig_app_harness.Harness, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(limits, "HTTP_HEADER_TIMEOUT_MS", 300)
    with socket.create_connection(("127.0.0.1", jig.app.server.port()), timeout=10) as silent:
        silent.sendall(b"GET /status HT")
        time.sleep(0.05)
        started = time.monotonic()
        jig.app.server.poll()
        assert 0.2 < time.monotonic() - started < 2
        assert silent.recv(10) == b""
    assert jig.signed("GET", "/status").status == 200


def test_poll_without_a_client_returns_at_once(jig: jig_app_harness.Harness) -> None:
    started = time.monotonic()
    jig.app.server.poll()
    assert time.monotonic() - started < 0.5


@pytest.mark.parametrize(("method", "path"), _ROUTES)
def test_during_a_run(jig: jig_app_harness.Harness, method: str, path: str) -> None:
    route = api.find(method, path)[0]
    assert route is not None
    allowed = route[4]
    body = _BODIES.get(path, b"")
    jig.app.buffer[:4] = b"keep"
    before = _state(jig)
    answer = jig.signed(method, path, body, busy=True)
    if allowed:
        assert answer.status in (200, 404)
    else:
        assert answer.status == 409 and answer.document() == {"error": "a run is in progress"}
        # The shared buffer holds the image being programmed: a refused body must not reach it.
        assert bytes(jig.app.buffer[:4]) == b"keep"
        assert jig.dispatched == [] and _state(jig) == before


def test_body_hash_of_the_largest_upload(jig: jig_app_harness.Harness) -> None:
    data = bytes(49152 - 13) + b"LCTFW:driver;"
    answer = jig.signed("PUT", "/image/driver", data)
    assert answer.status == 200 and answer.document()["sha256"] == hashlib.sha256(data).hexdigest()
    assert (jig.folder / "images" / "driver.bin").read_bytes() == data


class _SlowReader:
    """A client that takes its answer slowly; every send advances the jig's clock."""

    def __init__(self, jig: jig_app_harness.Harness, request: bytes) -> None:
        self.jig = jig
        self.request = request
        self.timeouts: list[float] = []
        self.sends = 0

    def settimeout(self, seconds: float) -> None:
        self.timeouts.append(seconds)

    def recv(self, count: int) -> bytes:
        data, self.request = self.request[:count], self.request[count:]
        return data

    def sendall(self, data: bytes) -> None:
        del data
        self.sends += 1
        self.jig.jig.offset_ms += 100


@pytest.mark.parametrize(("busy", "limit_ms"), [(True, 250), (False, 5000)])
def test_a_slow_reader_cannot_hold_up_a_run(jig: jig_app_harness.Harness, busy: bool, limit_ms: int) -> None:
    for number in range(200):
        jig.app.log.add(number, "x" * 500)
    headers = jig_app_harness.auth_headers(jig_app_harness.KEY, "GET", "/log", jig.nonce(), b"")
    lines = ["GET /log HTTP/1.1"] + [f"{name}: {value}" for name, value in headers.items()]
    client: typing.Any = _SlowReader(jig, ("\r\n".join(lines) + "\r\n\r\n").encode())
    jig.app.server._serve(client, busy)  # pyright: ignore[reportPrivateUsage]
    assert client.timeouts[-1] == limit_ms / 1000
    assert client.sends <= limit_ms // 100 + 2
