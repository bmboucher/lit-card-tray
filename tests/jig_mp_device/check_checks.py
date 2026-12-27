# type: ignore  # runs under MicroPython, whose modules and built-ins differ from those the type checker knows
"""Device-side checks of the failure branches of the checks that no simulated fault reaches."""

from jig_firmware import boards, image, limits, report as report_module, suite
from jig_firmware.checks import (controller_bus, controller_inputs, identify, outputs, registers, supplies)


def _nothing(*args):
    pass


class _Jig:
    now = 0

    def ticks_ms(self):
        return self.now

    def ticks_diff(self, later, earlier):
        return later - earlier

    def sleep_ms(self, duration_ms):
        self.now += duration_ms

    def read_voltage(self, signal):
        return 3.3

    def check_current(self):
        pass

    def set_leds(self, pass_on, fail_on):
        pass

    def power_off(self):
        pass


class _Broken:
    """A driver client whose bus fails at every access."""

    def __getattr__(self, name):
        def fail(*args):
            raise OSError(5)
        return fail


def _report():
    return report_module.Report(echo=_nothing)


def run():
    jig = _Jig()
    assert supplies.wait_until_discharged(jig) is False

    slow, fast, stuck, diode, off = (False, True), (True, True), (False, False), (0.5, 0.5), (3.0, 3.0)
    for evidence, words in (
            (((1, 1), None, fast, fast, (1.0, 1.0), 0.0), "in time"),
            (((1, 1), True, None, fast, diode, 0.0), "in time"),
            (((0, 1), True, fast, fast, diode, 0.0), "stay low"),
            (((0xFF, 0), True, fast, fast, diode, 0.0), "do not agree"),
            (((0xFF,), True, fast, stuck, diode, 0.0), "P1 is held low"),
            (((0xFF,), True, fast, fast, off, 0.0), "no steady diode drop"),
            (((0xFF,), False, fast, fast, diode, 0.0), "R2 missing"),
            (((0xFF,), False, fast, slow, off, 4.5), "P9 rises at once"),
            (((0xFF,), False, stuck, slow, off, 4.5), "P9 stays low"),
            (((0xFF,), False, slow, fast, off, 4.5), "P1 rises at once"),
            (((0xFF,), False, slow, slow, off, 0.0), "P15")):
        lines_high, pullup, button, charger, drops, vin_ldo = evidence
        text = identify._likely_fault(
            identify.Evidence(0, lines_high, pullup, button, charger, drops, vin_ldo, 4.6))
        assert words in text, (text, words)

    limits.CONTROLLER_BUS_CHECK = False

    class Monitor:
        def wait_for(self, *args):
            return None

        def poll(self):
            pass

    report = _report()
    controller_bus.check_frames(jig, report, Monitor())
    limits.CONTROLLER_BUS_CHECK = True
    assert "only 1 are in use" in controller_bus._show_problem([b"\x00\xb4" + bytes(22)] + [bytes(24)] * 5, 1)

    class Line:
        kind, first = "S", 2

    idle = Monitor()
    idle.lines = [Line()]
    try:
        controller_inputs.check_short_press(jig, _report(), idle)
    except Exception as error:
        assert "too late" in str(error), error
    else:
        raise AssertionError("not aborted")

    # A bus that fails, and a board without the frame signal: PF3 never changes.
    report = _report()
    broken = _Broken()
    capture = outputs._capture_biased
    outputs._capture_biased = lambda jig_, bias_high: [0] * 10

    class Silent:
        def light_only(self, *args):
            pass

        fill = light_only

    outputs.faults.check_nfault_high = _nothing
    jig.supply_current = lambda: 0.015
    for client in (broken, Silent()):
        outputs.check_slots(jig, report, client)
        outputs.check_brightness(jig, report, client)
        outputs.check_all_on(jig, report, client)
    outputs._capture_biased = capture
    registers.check_registers(report, broken)
    assert any("I2C error" in entry[7] for entry in report.entries), report.entries
    assert "reads nothing" in registers._difference(b"\x01", b"\x01\x02")

    class Wrong:
        def write(self, register, values):
            pass

        def read(self, register, count):
            return bytes(count)

    assert registers._read_past_end(Wrong()) == "read 00 00 00"

    original = suite._run_steps

    def failing(*args):
        raise ValueError("unexpected")

    suite._run_steps = failing
    report = _report()
    suite.run(jig, report, "driver", "both", None)
    suite._run_steps = original
    assert report.result() == "ABORTED" and "ValueError: unexpected" in " ".join(report.notes), report.notes

    try:
        suite._load_image(_report(), "driver", lambda: image.Image(b"LCTFW:controller;"))
    except Exception as error:
        assert "no usable flash image" in str(error)
    else:
        raise AssertionError("not refused")

    class Client:
        def fill(self, value):
            raise OSError(5)

    for module, name in ((suite.faults, "check_nfault_high"), (outputs, "check_slots"),
                         (outputs, "check_brightness"), (outputs, "check_all_on")):
        setattr(module, name, _nothing)
    report = _report()
    suite._run_lit_checks(jig, report, Client())
    assert "Registers cleared at the end" in report.failed_names

    with open("board.txt", "wb") as target:
        target.write(b"junk")
    assert boards.load_selection() is None

    class Short:
        def readinto(self, view):
            return 0

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

    image.open = lambda *args: Short()
    try:
        image.load("driver", bytearray(image.MAX_SIZE))
    except image.ImageError as error:
        assert "cannot be read" in str(error)
    else:
        raise AssertionError("a short read was accepted")
    return "done"
