"""A minimal HTTP server for the report: one client at a time, polled from the idle loop."""

import gc
import socket

from jig_firmware import limits

TYPE_CHECKING = False
if TYPE_CHECKING:
    import collections.abc

    from jig_firmware import interfaces  # pyright: ignore[reportMissingModuleSource]

_BACKLOG = 5
_END_OF_HEADERS = b"\r\n\r\n"
_CHUNK = 256


class WebServer:
    """Serves the text returned by ``get_text`` at ``/``."""

    def __init__(self, clock: "interfaces.Clock", get_text: "collections.abc.Callable[[], str]",
                 host: str = "0.0.0.0", port: int = limits.HTTP_PORT) -> None:
        self._clock = clock
        self._get_text = get_text
        self._address = (host, port)
        self._listener: socket.socket | None = None

    def start(self) -> None:
        """Bind and listen; does nothing when already listening."""
        if self._listener is not None:
            return
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            listener.bind(self._address)
            listener.listen(_BACKLOG)
            listener.settimeout(0)
        except OSError:
            listener.close()
            raise
        self._listener = listener

    def port(self) -> int:
        """Port actually bound (CPython only, used by the tests)."""
        return self._listener.getsockname()[1] if self._listener is not None else self._address[1]

    def poll(self) -> None:
        """Answer one waiting client, if any."""
        if self._listener is None:
            return
        try:
            client = self._listener.accept()[0]
        except OSError:
            return
        try:
            client.settimeout(limits.HTTP_TIMEOUT_MS / 1000)
            request = self._read_request(client)
            if request:
                client.sendall(self._response(request))
        except OSError:
            pass
        finally:
            client.close()

    def close(self) -> None:
        """Stop listening."""
        if self._listener is not None:
            self._listener.close()
            self._listener = None

    ###### PRIVATE #######

    def _read_request(self, client: socket.socket) -> bytes:
        """The request up to the blank line or the size limit; empty when the client is too slow or closed."""
        request = b""
        started = self._clock.ticks_ms()
        while _END_OF_HEADERS not in request and len(request) < limits.HTTP_REQUEST_MAX_BYTES:
            chunk = client.recv(min(_CHUNK, limits.HTTP_REQUEST_MAX_BYTES - len(request)))
            if not chunk or self._clock.ticks_diff(self._clock.ticks_ms(), started) > limits.HTTP_TIMEOUT_MS:
                return b""
            request += chunk
        return request

    def _response(self, request: bytes) -> bytes:
        words = request.split(b"\r\n", 1)[0].split()
        method = words[0] if words else b""
        path = words[1] if len(words) > 1 else b""
        if method != b"GET":
            return _build("405 Method Not Allowed", b"Only GET is supported.\n")
        if path != b"/":
            return _build("404 Not Found", b"The report is at /\n")
        gc.collect()
        return _build("200 OK", self._get_text().encode())


def _build(status: str, body: bytes) -> bytes:
    head = ("HTTP/1.1 {}\r\nContent-Type: text/plain; charset=utf-8\r\nContent-Length: {}\r\n"
            "Cache-Control: no-store\r\nConnection: close\r\n\r\n").format(status, len(body))
    return head.encode() + body
