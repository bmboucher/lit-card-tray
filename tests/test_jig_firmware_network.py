"""The report server of the jig firmware, over real sockets on the loopback interface."""

import collections.abc
import socket
import time

import pytest

from jig_firmware import limits, web_server

_TEXT = "Card tray driver board test jig\nRESULT: PASS\n"


class _Clock:
    def sleep_ms(self, duration_ms: int) -> None:
        time.sleep(duration_ms / 1000)

    def ticks_ms(self) -> int:
        return int(time.monotonic() * 1000)

    def ticks_diff(self, later: int, earlier: int) -> int:
        return later - earlier


@pytest.fixture
def server() -> collections.abc.Iterator[web_server.WebServer]:
    instance = web_server.WebServer(_Clock(), lambda: _TEXT, host="127.0.0.1", port=0)
    instance.start()
    instance.start()
    yield instance
    instance.close()


def _exchange(server: web_server.WebServer, request: bytes) -> tuple[list[str], bytes]:
    with socket.create_connection(("127.0.0.1", server.port()), timeout=5) as client:
        client.sendall(request)
        time.sleep(0.05)
        server.poll()
        response = b""
        while chunk := client.recv(4096):
            response += chunk
    head, _, body = response.partition(b"\r\n\r\n")
    return head.decode().split("\r\n"), body


def test_get_returns_the_report(server: web_server.WebServer) -> None:
    head, body = _exchange(server, b"GET / HTTP/1.1\r\nHost: card-tray-jig.local\r\n\r\n")
    assert head[0] == "HTTP/1.1 200 OK"
    assert "Content-Type: text/plain; charset=utf-8" in head
    assert f"Content-Length: {len(_TEXT)}" in head
    assert "Cache-Control: no-store" in head and "Connection: close" in head
    assert body.decode() == _TEXT


@pytest.mark.parametrize(("request_bytes", "status"), [
    (b"GET /favicon.ico HTTP/1.1\r\n\r\n", "404 Not Found"),
    (b"POST / HTTP/1.1\r\n\r\n", "405 Method Not Allowed"),
])
def test_other_requests(server: web_server.WebServer, request_bytes: bytes, status: str) -> None:
    head, _ = _exchange(server, request_bytes)
    assert head[0] == "HTTP/1.1 " + status


def test_request_with_long_headers_is_answered(server: web_server.WebServer) -> None:
    head, body = _exchange(server, b"GET / HTTP/1.1\r\nCookie: " + b"x" * 3000 + b"\r\n\r\n")
    assert head[0] == "HTTP/1.1 200 OK"
    assert body.decode() == _TEXT


def test_silent_client_is_dropped_and_the_next_is_served(server: web_server.WebServer) -> None:
    with socket.create_connection(("127.0.0.1", server.port()), timeout=10) as silent:
        time.sleep(0.05)
        started = time.monotonic()
        server.poll()
        timeout_s = limits.HTTP_TIMEOUT_MS / 1000
        assert 0.75 * timeout_s < time.monotonic() - started < timeout_s + 2
        assert silent.recv(10) == b""
    head, _ = _exchange(server, b"GET / HTTP/1.1\r\n\r\n")
    assert head[0] == "HTTP/1.1 200 OK"


def test_poll_without_a_client_returns_at_once(server: web_server.WebServer) -> None:
    started = time.monotonic()
    server.poll()
    assert time.monotonic() - started < 0.5
