# type: ignore  # runs under MicroPython, whose modules and built-ins differ from those the type checker knows
"""Device-side checks of the refusals and failures of the app, its handlers and its server."""

import os

import fakes
from jig_firmware import api, image, limits, report as report_module, storage, suite, web_server


class _Jig:
    now = 0
    step_ms = 0

    def __init__(self):
        self.restarts = 0
        self.reset = True

    def ticks_ms(self):
        self.now += self.step_ms
        return self.now % (1 << 30)

    def ticks_diff(self, later, earlier):
        return (later - earlier + (1 << 29)) % (1 << 30) - (1 << 29)

    def sleep_ms(self, duration_ms):
        self.now += duration_ms

    def feed_watchdog(self):
        pass

    def start_pressed(self):
        return False

    def set_leds(self, pass_on, fail_on):
        pass

    def power_off(self):
        pass

    def restart(self):
        self.restarts += 1

    def restarted_by_reset(self):
        return self.reset


def _handle(app, method, path, body=b""):
    return app.handle_request(api.Request(method, path, {}, body)).status


def _full(*args, **settings):
    raise storage.StorageError("full")


def run():
    from jig_firmware import app as app_module

    os.remove("board.txt")
    jig = _Jig()
    app = app_module.App(jig)
    assert "reset" in app.no_run_message()
    assert app.request_run("both", "http")[0] is None
    assert _handle(app, "GET", "/nothing") == 404
    body = b'{"id": "9", "files": {}}'
    for name, method, path, content in (
            ("select_board", "PUT", "/board", b"driver"), ("store_image", "PUT", "/image/driver", b""),
            ("put_update_file", "PUT", "/update/file/jig_firmware/x.py", b""),
            ("activate_update", "POST", "/update/activate", body)):
        setattr(app, name, _full)
        assert _handle(app, method, path, content) == 507, path
        delattr(app, name)

    app.select_board("controller")
    stored = app.store_image("controller", b"LCTFW:controller;new")
    assert stored["result"] == "stored"
    image._cache.clear()
    assert "no image" in app.request_run("both", "http")[1]
    image.refresh()
    assert app.request_run("test", "http")[0]
    assert app.status()["run"]["state"] == "queued"
    assert app.update_refusal() == "a run is in progress"
    assert app.request_run("test", "http")[1] == "a run is in progress"
    assert _handle(app, "PUT", "/update/file/jig_firmware/x.py") == 409
    assert _handle(app, "POST", "/update/activate", body) == 409

    # A run that is interrupted leaves an aborted report and the board off; serving during it must not disturb it.
    original = suite.run

    def interrupted(jig_, report, board, action, load):
        assert load().data
        report.check("one", True)
        assert b"RUNNING" in "".join(report.text_pieces()).encode()
        app.server.poll = _full
        app._served_at = -10000
        report.note("served")
        assert app.last_error.startswith("StorageError")
        raise KeyboardInterrupt

    suite.run = interrupted
    try:
        app.step()
    except KeyboardInterrupt:
        pass
    else:
        raise AssertionError("not interrupted")
    suite.run = original
    assert app.report.result() == "ABORTED"

    assert app.activate_update({}, app_module.version.ID) == "unchanged"
    app._activated = True
    assert "waiting for the restart" in app.update_refusal()
    app._activated, app.pending = False, True
    assert "not confirmed" in app.update_refusal()
    app.pending = False
    app.schedule_restart()
    assert "restart" in app.request_run("test", "http")[1]

    # Passes that keep failing end in a restart, once the program has been up long enough.
    app._restart_asked = None
    app._serve_bench = _full
    jig.now += limits.STEP_FAILURE_RESTART_MIN_UPTIME_S * 1000
    for _ in range(limits.STEP_FAILURES_BEFORE_RESTART):
        app.step()
    assert jig.restarts == 1

    class Lost:
        def poll(self):
            return True

        def is_active(self):
            return False

        def address(self):
            return None

        def rssi(self):
            return None

    app.link = Lost()
    app._poll_network()
    _server(app, jig)
    return "done"


def _server(app, jig):
    """A handler that raises, a second start and the time limits of receiving and sending."""
    def fail(request):
        raise ValueError("broken handler")

    server = web_server.WebServer(jig, app.authenticator, fail, app.buffer)
    server.poll()
    server.start()
    server.start()
    fakes.Net.bind_error = True
    try:
        web_server.WebServer(jig, None, fail, app.buffer).start()
    except OSError:
        pass
    fakes.Net.bind_error = False

    def ask(data, chunk=4096):
        del fakes.Net.sent[:]
        fakes.Net.pending.append([data, chunk, True])
        server.poll()
        return bytes(fakes.Net.sent[0])

    def signed(method, path, body):
        nonce = app.authenticator.issue(server._now_s())
        digest = app_hex(body)
        signature = app.authenticator._sign(("LCTJIG1", method, path, nonce, digest))
        head = "{} {} HTTP/1.1\r\nContent-Length: {}\r\nX-Jig-Nonce: {}\r\nX-Jig-Body-SHA256: {}\r\nX-Jig-Auth: {}"
        return head.format(method, path, len(body), nonce, digest, signature).encode() + b"\r\n\r\n" + body

    try:
        ask(signed("GET", "/status", b""))
    except ValueError:
        pass
    else:
        raise AssertionError("the error of the handler was swallowed")
    assert bytes(fakes.Net.sent[0]).startswith(b"HTTP/1.1 500")
    refused = ask(b"PUT /board HTTP/1.1\r\nContent-Length: 4000\r\n\r\n" + bytes(4000), chunk=300)
    assert refused.startswith(b"HTTP/1.1 401")
    # A clock that jumps while data moves: each limit of time is then passed.
    request = signed("PUT", "/board", b"driver")

    def jump(milliseconds):
        def advance():
            jig.now += milliseconds
        fakes.Net.on_transfer = advance

    jump(limits.HTTP_HEADER_TIMEOUT_MS)
    assert ask(request, chunk=4) == b""
    jump(limits.HTTP_BODY_TOTAL_MS)
    # The same clock ends the sending of the answer after its headers.
    assert ask(request[:-6] + b"d", chunk=len(request) - 6).startswith(b"HTTP/1.1 400")
    jump(limits.HTTP_SEND_TIMEOUT_MS)
    answer = ask(b"GET / HTTP/1.1\r\n\r\n")
    assert answer.endswith(b"\r\n\r\n"), answer
    fakes.Net.on_transfer = None
    server.close()
    server.close()


def app_hex(body):
    import binascii
    import hashlib
    return binascii.hexlify(hashlib.sha256(body).digest()).decode()
