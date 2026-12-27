"""
A small jig for the tests of the PC tools: it implements the signing of the HTTP protocol on its own, without any code
of the tools or of the jig firmware, and keeps just enough state to answer the routes.
"""

import collections.abc
import contextlib
import hashlib
import hmac
import http.server
import json
import secrets
import threading
import time

import pydantic


class Reply(pydantic.BaseModel):
    """An answer before signing."""

    status: int
    body: bytes


class FakeJig(pydantic.BaseModel):
    """State and behaviour knobs."""

    key: bytes
    board: str | None = None
    images: dict[str, bytes] = pydantic.Field(default_factory=dict[str, bytes])
    run_number: int = 0
    run_state: str = "none"
    run_action: str = "both"
    result: str = "PASS"
    boot: str = "b1"
    polls_left: int = 0
    polls_per_run: int = 1
    no_key: bool = False
    bad_response_signature: bool = False
    restart_during_run: bool = False
    forget_nonces: int = 0
    busy_replies: int = 0
    reports_still_running: int = 0
    """So many fetches of the JSON report show the run as unfinished."""
    stale_texts: int = 0
    """So many fetches of the text report give the previous run."""
    no_run_message: str = "no run since power-up"
    log_text: str = "0.1 started\n"
    run_delay_s: float = 0
    """Pause before ``POST /run`` is answered."""
    nonces: set[str] = pydantic.Field(default_factory=set[str])
    requests: list[str] = pydantic.Field(default_factory=list[str])
    """``METHOD path`` of every accepted request."""
    refused: int = 0

    def handle(self, method: str, path: str, body: bytes) -> Reply:
        """Act on an accepted request."""
        self.requests.append(f"{method} {path}")
        if method == "GET":
            return self._read(path)
        running = self.run_state in ("queued", "running")
        if running:
            return _json(409, {"error": "a run is in progress"})
        if (method, path) == ("PUT", "/board"):
            changed = body.decode() != self.board
            self.board = body.decode()
            return _json(200, {"board": self.board, "changed": changed})
        if method == "PUT" and path.startswith("/image/"):
            return self._store(path.removeprefix("/image/"), body)
        if (method, path) == ("POST", "/run"):
            return self._start(json.loads(body))
        if (method, path) == ("POST", "/restart"):
            return _json(200, {})
        return _json(404, {"error": "not found"})

    def report_document(self) -> bytes:
        """What ``GET /report.json`` answers."""
        document: dict[str, object] = {
            "run": self.run_number, "boot": self.boot, "board": self.board, "action": self.run_action,
            "trigger": "http", "state": self.run_state, "result": self.result, "age_s": 34.2, "checks": []}
        if self.reports_still_running:
            self.reports_still_running -= 1
            document |= {"state": "running", "result": None, "age_s": None}
        return json.dumps(document).encode()

    def _read(self, path: str) -> Reply:
        if path == "/status":
            return self._status()
        if path == "/log":
            return Reply(status=200, body=self.log_text.encode())
        if self.run_state == "none":
            return _json(404, {"error": self.no_run_message})
        if path == "/report":
            number = self.run_number
            if self.stale_texts:
                self.stale_texts -= 1
                number -= 1
            text = f"Title\nRESULT: {self.result}\nRun {number} since power-up (boot {self.boot}), driver\n"
            return Reply(status=200, body=text.encode())
        return Reply(status=200, body=self.report_document())

    def _status(self) -> Reply:
        if self.run_state == "running":
            if self.restart_during_run:
                self.boot, self.run_state, self.run_number = "b2", "none", 0
            elif self.polls_left == 0:
                self.run_state = "done"
            else:
                self.polls_left -= 1
        images = {
            kind: {"size": len(data), "crc32": 0x1234, "sha256": hashlib.sha256(data).hexdigest()}
            for kind, data in self.images.items()}
        run = {"number": self.run_number, "state": self.run_state, "board": self.board, "action": self.run_action}
        return _json(200, {
            "boot": self.boot, "board": self.board, "run": run, "images": images, "uptime_s": 12,
            "program": {"id": "abc", "project": "1.0.1", "slot": "a", "pending": False, "boot_stage": 1},
            "wifi": {"address": "10.0.0.2", "rssi": -50, "reconnects": 0}, "memory": {"free": 1000},
            "flash_writes": 0, "something_new": True})

    def _store(self, kind: str, body: bytes) -> Reply:
        result = "unchanged" if self.images.get(kind) == body else "stored"
        self.images[kind] = body
        return _json(200, {"result": result, "size": len(body), "crc32": 0x1234,
                           "sha256": hashlib.sha256(body).hexdigest()})

    def _start(self, request: dict[str, str]) -> Reply:
        if self.board is None:
            return _json(409, {"error": "no board selected"})
        if request.get("board", self.board) != self.board:
            return _json(409, {"error": "another board is selected"})
        time.sleep(self.run_delay_s)
        self.run_number += 1
        self.run_state = "running"
        self.run_action = request["action"]
        self.polls_left = self.polls_per_run
        return _json(202, {"run": self.run_number, "boot": self.boot, "board": self.board, "action": self.run_action})


@contextlib.contextmanager
def serving(jig: FakeJig) -> collections.abc.Generator[str]:
    """Serve the fake jig on a loopback port; yields ``host:port``."""
    server = http.server.HTTPServer(("127.0.0.1", 0), _handler(jig))
    thread = threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True)
    thread.start()
    try:
        yield f"127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()


###### PRIVATE #######

def _json(status: int, document: object) -> Reply:
    return Reply(status=status, body=json.dumps(document).encode())


def _mac(key: bytes, *fields: str) -> str:
    return hmac.new(key, ("\n".join(fields) + "\n").encode(), hashlib.sha256).hexdigest()


def _handler(jig: FakeJig) -> type[http.server.BaseHTTPRequestHandler]:
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self._serve()

        def do_PUT(self) -> None:
            self._serve()

        def do_POST(self) -> None:
            self._serve()

        def log_message(self, format: str, *args: object) -> None:
            pass

        def _serve(self) -> None:
            if jig.no_key:
                self._send(Reply(status=503, body=b'{"error": "no key on this jig"}'), {})
                return
            nonce = self.headers.get("X-Jig-Nonce", "")
            body_hash = self.headers.get("X-Jig-Body-SHA256", "")
            expected = _mac(jig.key, "LCTJIG1", self.command, self.path, nonce, body_hash)
            if nonce and jig.forget_nonces:
                jig.forget_nonces -= 1
                jig.nonces.clear()
            if nonce not in jig.nonces or self.headers.get("X-Jig-Auth") != expected:
                jig.refused += 1
                self._send(Reply(status=401, body=b"authentication required"), {"X-Jig-Nonce": self._issue()})
                return
            if jig.busy_replies:
                jig.busy_replies -= 1
                self._send(Reply(status=503, body=b'{"error": "too many requests"}'), {"Retry-After": "0"})
                return
            jig.nonces.discard(nonce)
            body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
            if hashlib.sha256(body).hexdigest() != body_hash:
                reply = _json(400, {"error": "body does not match"})
            else:
                reply = jig.handle(self.command, self.path, body)
            following = self._issue()
            signature = _mac(jig.key, "LCTJIG1-RESPONSE", nonce, str(reply.status),
                             hashlib.sha256(reply.body).hexdigest(), following)
            if jig.bad_response_signature:
                signature = "0" * len(signature)
            self._send(reply, {"X-Jig-Nonce": following, "X-Jig-Response-Auth": signature})

        def _issue(self) -> str:
            nonce = secrets.token_hex(16)
            jig.nonces.add(nonce)
            return nonce

        def _send(self, reply: Reply, headers: dict[str, str]) -> None:
            self.send_response(reply.status)
            for name, value in {**headers, "Content-Length": str(len(reply.body)), "Connection": "close"}.items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(reply.body)

    return Handler
