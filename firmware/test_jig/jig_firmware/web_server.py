"""
The HTTP server: one client at a time, polled from the idle loop and, during a run, between report lines. Every
request must be signed (see ``auth``), and every answer to a signed request is signed. A request takes effect only
after its signature, route, length and body hash have been checked.
"""

import binascii
import gc
import hashlib
import socket

from jig_firmware import api, limits

TYPE_CHECKING = False
if TYPE_CHECKING:
    import collections.abc

    from jig_firmware import auth, interfaces  # pyright: ignore[reportMissingModuleSource]

_BACKLOG = 2
_END_OF_HEADERS = b"\r\n\r\n"
_HEAD_CHUNK = 256
_CHUNK = 512
# A refused body is read and dropped, up to this size, so that the answer is not lost in a connection reset.
_DRAIN_MAX = 2 * 48 * 1024
_REASONS = {
    200: "OK", 202: "Accepted", 400: "Bad Request", 401: "Unauthorized", 404: "Not Found", 405: "Method Not Allowed",
    409: "Conflict", 411: "Length Required", 413: "Payload Too Large", 422: "Unprocessable Entity",
    500: "Internal Server Error", 503: "Service Unavailable", 507: "Insufficient Storage",
}
_UNAUTHENTICATED_BODY = b"authentication required"


class WebServer:
    """
    Serves the requests that ``dispatch`` handles. ``buffer`` receives the bodies. Without an authenticator (no key on
    the Pico) every request is answered with 503.
    """

    def __init__(self, clock: "interfaces.Clock", authenticator: "auth.Authenticator | None",
                 dispatch: "collections.abc.Callable[[api.Request], api.Response]", buffer: bytearray,
                 host: str = "0.0.0.0", port: int = limits.HTTP_PORT) -> None:
        self._clock = clock
        self._authenticator = authenticator
        self._dispatch = dispatch
        self._buffer = memoryview(buffer)
        self._address = (host, port)
        self._listener: socket.socket | None = None
        self._uptime_ms = 0
        self._last_ticks = clock.ticks_ms()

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

    def poll(self, busy: bool = False) -> None:
        """Answer one waiting client, if any. ``busy`` is set during a run."""
        self._update_uptime()
        if self._listener is None:
            return
        try:
            client = self._listener.accept()[0]
        except OSError:
            return
        try:
            gc.collect()
            self._serve(client, busy)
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

    def _update_uptime(self) -> None:
        # Accumulated in steps because the tick counter wraps.
        now = self._clock.ticks_ms()
        self._uptime_ms += self._clock.ticks_diff(now, self._last_ticks)
        self._last_ticks = now

    def _now_s(self) -> int:
        self._update_uptime()
        return self._uptime_ms // 1000

    #### One request ####

    def _serve(self, client: socket.socket, busy: bool) -> None:
        received = self._read_head(client, busy)
        if received is None:
            return
        method, path, headers = _parse(received[0])
        authenticator = self._authenticator
        if authenticator is None:
            self._send(client, api.error_response(503, "no key on this jig"), busy=busy)
            return

        # An unsigned or wrongly signed request learns nothing but a nonce.
        now_s = self._now_s()
        full = authenticator.is_full(now_s)
        refusal = None
        if not authenticator.verify(method, path, headers, now_s):
            refusal = api.Response(401, lambda: (_UNAUTHENTICATED_BODY,), api.TEXT_TYPE,
                                   (("X-Jig-Nonce", authenticator.issue(now_s)),))
        elif full:
            retry = (("Retry-After", str(limits.NONCE_RETRY_AFTER_S)),)
            refusal = api.error_response(503, "too many requests", retry)
        if refusal is not None:
            self._send(client, refusal, busy=busy)
            self._discard_unread(client, headers, received[1])
            return

        nonce = headers["x-jig-nonce"]
        try:
            response = self._handle(client, method, path, headers, received[1], busy)
        except Exception:
            self._send(client, api.error_response(500, "internal error"), nonce, busy)
            raise
        self._send(client, response, nonce, busy)

    def _discard_unread(self, client: socket.socket, headers: "dict[str, str]", rest: bytes) -> None:
        """
        Drop the body of a request that was refused without reading it. Closing with unread data resets the
        connection, and the client may then lose the answer. Bounded by the short timeouts of a run.
        """
        length = _content_length(headers)
        if length is not None and length > len(rest):
            self._receive_body(client, rest, length, None, busy=True)

    def _handle(self, client: socket.socket, method: str, path: str, headers: "dict[str, str]", rest: bytes,
                busy: bool) -> api.Response:
        """Route, length, body and body hash of a signed request, then its handler."""
        route, status = api.find(method, path)
        length = _content_length(headers)
        if length is None:
            return api.error_response(400, "bad Content-Length")
        if route is None:
            self._receive_body(client, rest, length, None, busy)
            return api.error_response(status, "no such route")

        limit = min(route[3], len(self._buffer))
        chunked = "transfer-encoding" in headers
        if chunked or (limit and method != "GET" and "content-length" not in headers):
            return api.error_response(411, "Content-Length is required")
        if length > limit:
            self._receive_body(client, rest, length, None, busy)
            return api.error_response(413, "the body is larger than {} bytes".format(limit))
        # Refused before the body is read: during a run the shared buffer holds the image being programmed.
        if busy and not route[4]:
            self._receive_body(client, rest, length, None, busy)
            return api.error_response(409, "a run is in progress")

        if not self._receive_body(client, rest, length, self._buffer, busy):
            return api.error_response(400, "incomplete body")
        body = self._buffer[:length]
        if binascii.hexlify(hashlib.sha256(body).digest()).decode() != headers["x-jig-body-sha256"]:
            return api.error_response(400, "the body does not match its signed hash")
        return self._dispatch(api.Request(method, path, headers, body))

    #### Receiving ####

    def _read_head(self, client: socket.socket, busy: bool) -> tuple[bytes, bytes] | None:
        """
        The header block and what followed it; None when the client is too slow or closed. A block over the size limit
        is returned empty, which fails authentication.
        """
        timeout_ms = limits.HTTP_BUSY_HEADER_TIMEOUT_MS if busy else limits.HTTP_HEADER_TIMEOUT_MS
        started = self._clock.ticks_ms()
        data = b""
        while True:
            end = data.find(_END_OF_HEADERS)
            if end >= 0 and end + len(_END_OF_HEADERS) <= limits.HTTP_HEADER_MAX_BYTES:
                return data[:end], data[end + len(_END_OF_HEADERS):]
            if end >= 0 or len(data) >= limits.HTTP_HEADER_MAX_BYTES:
                return b"", b""
            remaining = timeout_ms - self._clock.ticks_diff(self._clock.ticks_ms(), started)
            if remaining <= 0:
                return None
            client.settimeout(remaining / 1000)
            chunk = client.recv(_HEAD_CHUNK)
            if not chunk:
                return None
            data += chunk
            self._clock.feed_watchdog()

    def _receive_body(self, client: socket.socket, rest: bytes, length: int, target: memoryview | None,
                      busy: bool) -> bool:
        """Receive ``length`` bytes into ``target``, or drop them; False when they do not all arrive in time."""
        if target is None:
            length = min(length, _DRAIN_MAX)
        idle_ms = limits.HTTP_BUSY_HEADER_TIMEOUT_MS if busy else limits.HTTP_BODY_IDLE_MS
        total_ms = limits.HTTP_BUSY_PERIOD_MS if busy else limits.HTTP_BODY_TOTAL_MS
        started = self._clock.ticks_ms()
        count = 0
        chunk = rest[:length]
        while True:
            if target is not None:
                target[count:count + len(chunk)] = chunk
            count += len(chunk)
            if count >= length:
                return True
            if self._clock.ticks_diff(self._clock.ticks_ms(), started) >= total_ms:
                return False
            client.settimeout(idle_ms / 1000)
            try:
                chunk = client.recv(min(_CHUNK, length - count))
            except OSError:
                return False
            if not chunk:
                return False
            self._clock.feed_watchdog()

    #### Sending ####

    def _send(self, client: socket.socket, response: api.Response, request_nonce: str | None = None,
              busy: bool = False) -> None:
        """
        Send an answer; it is signed when ``request_nonce`` is that of a verified request. During a run a slow reader
        is given up on quickly, so that it cannot delay the timed steps of the test.
        """
        digest = hashlib.sha256()
        length = 0
        for piece in response.pieces():
            data = piece.encode() if isinstance(piece, str) else piece
            digest.update(data)
            length += len(data)

        head = ["HTTP/1.1 {} {}".format(response.status, _REASONS.get(response.status, "")),
                "Content-Type: " + response.content_type, "Content-Length: {}".format(length),
                "Cache-Control: no-store", "Connection: close"]
        head.extend("{}: {}".format(name, value) for name, value in response.headers)
        if request_nonce is not None and self._authenticator is not None:
            next_nonce = self._authenticator.issue(self._now_s())
            body_hash = binascii.hexlify(digest.digest()).decode()
            signature = self._authenticator.sign_response(request_nonce, response.status, body_hash, next_nonce)
            head.append("X-Jig-Nonce: " + next_nonce)
            head.append("X-Jig-Response-Auth: " + signature)

        started = self._clock.ticks_ms()
        timeout_ms = limits.HTTP_BUSY_SEND_TIMEOUT_MS if busy else limits.HTTP_SEND_TIMEOUT_MS
        client.settimeout(timeout_ms / 1000)
        client.sendall(("\r\n".join(head) + "\r\n\r\n").encode())
        for piece in response.pieces():
            view = memoryview(piece.encode() if isinstance(piece, str) else piece)
            for offset in range(0, len(view), _CHUNK):
                if self._clock.ticks_diff(self._clock.ticks_ms(), started) >= timeout_ms:
                    return
                client.sendall(view[offset:offset + _CHUNK])
                self._clock.feed_watchdog()


###### PRIVATE #######

def _parse(head: bytes) -> "tuple[str, str, dict[str, str]]":
    """Method, path and headers (lower-case names); empty strings for what cannot be read."""
    try:
        lines = head.decode().split("\r\n")
    except UnicodeError:
        return "", "", {}
    words = lines[0].split(" ")
    headers: dict[str, str] = {}
    for line in lines[1:]:
        name, colon, value = line.partition(":")
        if colon:
            headers[name.strip().lower()] = value.strip()
    if len(words) != 3:
        return "", "", headers
    return words[0], words[1], headers


def _content_length(headers: "dict[str, str]") -> int | None:
    """The announced body length, 0 without one, None when it is not a number."""
    value = headers.get("content-length", "0")
    if not value or not all(char in "0123456789" for char in value):
        return None
    return int(value)
