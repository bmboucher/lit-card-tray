# type: ignore  # runs under MicroPython, whose modules and built-ins differ from those the type checker knows
"""Device-side checks of the small modules, at the edges that whole runs do not reach."""

import array

import fakes
from jig_firmware import (auth, charlieplex, controller_debug, driver_client, event_log, limits, report as report_module,
                          suite, updi, waveform)


def _raises(kind, function, *args):
    try:
        function(*args)
    except kind as error:
        return str(error)
    raise AssertionError("nothing raised")


def run():
    log = event_log.EventLog(2)
    for number in range(3):
        log.add(number * 1500, "line {}".format(number))
    assert log.pieces() == ["1.5 line 1\n", "3.0 line 2\n"], log.pieces()
    history = event_log.History(1)
    history.add({"a": 1})
    history.add({"a": 2})
    assert history.records() == [{"a": 2}]

    assert auth.load_key("missing") is None and len(auth.load_key()) == 32
    with open("bad_key", "wb") as target:
        target.write(b"\xff\xfe")
    assert auth.load_key("bad_key") is None
    signer = auth.Authenticator(auth.load_key(), b"12345678")
    nonce = signer.issue(5)
    assert not signer.verify("GET", "/", {}, 5)
    assert not signer.verify("GET", "/", {"x-jig-nonce": nonce, "x-jig-body-sha256": "0" * 64, "x-jig-auth": "1"}, 5)
    for number in range(limits.NONCE_MAX_USED):
        signer._used[str(number)] = 0
    assert signer.is_full(1) and not signer.is_full(limits.NONCE_LIFETIME_S + 1)

    empty = report_module.Report()
    assert empty.text() == report_module.NEVER_RUN_TEXT
    empty.measure("low", 1.0, 2.0, None)
    empty.measure("high", 3.0, None, 2.0, unit="ms", hint="hint")
    empty.info("text", "value \u00e9")
    assert empty.result() == "FAIL" and "hint" in empty.text() if empty.run_number else len(empty.failed_names) == 2
    assert '"state": "running"' in "".join(empty.json_pieces(1))

    assert charlieplex.lines_for_slot(23) == ("P3", "P2")
    samples = array.array("H", [0, 1, 1, 0, 0, 1, 1, 0])
    assert waveform.edge_positions(samples, 0) == [1, 3, 5, 7]
    assert list(waveform.two_frames(samples)) == [1, 1, 0, 0]
    assert waveform.two_frames(samples[:2]) is None and waveform.edge_positions(samples[:0], 0) == []
    assert waveform.high_fractions(samples)[0] == 0 and waveform.levels_seen(samples, 0) == (True, True)

    for text in ("", "Q=1", "S=1", "S=1 N=x", "S=1 X=2"):
        assert controller_debug.parse_line(text) is None
    assert controller_debug.parse_line("F=4 N=144 R=1") == ("F", 4, 144, 1)
    assert controller_debug.parse_line("V=1 U=1013") == ("V", 1, 1013, None)

    class Bus:
        def writeto(self, address, data):
            return 1

    client = driver_client.DriverClient(Bus(), 0x20)
    assert client.pointer_is_refused(24) is False
    assert "NACK" in _raises(OSError, client.fill, 1)

    class Silent:
        """A jig on which the suite must not get past its first line."""

        def set_leds(self, pass_on, fail_on):
            pass

        def power_off(self):
            pass

    for board, action in (("none", "both"), ("driver", "x")):
        refused = report_module.Report()
        suite.run(Silent(), refused, board, action, None)
        assert refused.result() == "ABORTED"

    _raises(updi.UpdiError, lambda: list(updi._pages(bytes(updi.FLASH_SIZE + 1))))
    return "done"
