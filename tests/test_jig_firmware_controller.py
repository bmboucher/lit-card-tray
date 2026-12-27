"""Whole runs of the jig test suite against the simulated controller board of ``jig_sim_controller``."""

import pytest

from jig_firmware import boards, limits
from jig_firmware import controller_debug
from jig_firmware import image as image_module
from jig_firmware import report as report_module
from jig_firmware import suite
from jig_firmware.checks import controller_bus
from tests import jig_sim, jig_sim_controller


class _Run:
    def __init__(self, jig: jig_sim_controller.SimulatedControllerJig, action: str = "both",
                 image: bytes = jig_sim.CONTROLLER_IMAGE, stall_at: str = "") -> None:
        self.stall_at = stall_at
        self.jig = jig
        self.lines_while_held: list[str] = []
        self.report = report_module.Report(echo=self._echo)
        self.report.begin(1, 0, boards.CONTROLLER, action, "button", "0123abcd")
        suite.run(jig, self.report, boards.CONTROLLER, action, lambda: image_module.Image(image))
        # Whatever happened, the board ends up off with nothing driving its pins.
        assert not jig.powered and not jig.held and not jig.capture_on and jig.target is None
        assert jig.charger_drive is None and not jig.marked
        assert jig.bias is None and not jig.serial_open and not jig.i2c_open
        assert jig.events[-1] == "power_off"
        assert jig.leds == ((True, False) if self.report.result() == "PASS" else (False, True))

    def _echo(self, line: str) -> None:
        if self.jig.held:
            self.lines_while_held.append(line)
        if self.stall_at and self.stall_at in line:
            # As a slow HTTP client served from the report hook would.
            self.jig.sleep_ms(9000)

    def failed(self) -> set[str]:
        return set(self.report.failed_names)


def _jig(jumpers: int = 0, /, **settings: object) -> jig_sim_controller.SimulatedControllerJig:
    faults = jig_sim_controller.ControllerFaults()
    for name, value in settings.items():
        assert hasattr(faults, name)
        setattr(faults, name, value)
    return jig_sim_controller.SimulatedControllerJig(faults, jumpers)


_FRAMES = {f"Frame at 0x{address:02X}" for address in range(0x20, 0x26)}


def test_good_board_passes_and_is_programmed() -> None:
    jig = _jig()
    run = _Run(jig)
    assert run.report.result() == "PASS", run.report.text()
    assert bytes(jig.chip.flash[:len(jig_sim.CONTROLLER_IMAGE)]) == jig_sim.CONTROLLER_IMAGE
    assert jig.chip.fuse_writes == 0
    assert not run.lines_while_held
    assert jig.presses == 3
    names = {entry[1] for entry in run.report.entries}
    assert _FRAMES | {"SHOW lights the picked slots", "Light reading", "Reset cause is power-on",
                      "No battery seen", "No charger seen", "Charger seen", "Charger gone", "Charger changes no state",
                      "Supply current after the charger"} <= names
    assert "VBUS - VM (diode D1)" not in names


def test_program_only_presses_nothing() -> None:
    jig = _jig()
    run = _Run(jig, "program")
    assert run.report.result() == "PASS", run.report.text()
    assert not jig.presses and jig.events.count("power_on") == 1


@pytest.mark.parametrize("jumpers", [0, 4, 30])
def test_test_only_with_jumpers(jumpers: int) -> None:
    run = _Run(_jig(jumpers, firmware="controller"), "test")
    assert run.report.result() == "PASS", run.report.text()
    assert f"N={jumpers or 144}" in run.report.text()


def test_blank_board_fails_the_test_only() -> None:
    run = _Run(_jig(), "test")
    assert run.report.result() in ("FAIL", "ABORTED")
    assert {"Debug boot line", "Starts in WAKE"} <= run.failed()


def test_driver_image_is_refused_before_power_on() -> None:
    jig = _jig()
    run = _Run(jig, image=jig_sim.IMAGE)
    assert run.report.result() == "ABORTED" and run.failed() == {"Flash image"}
    assert "power_on" not in jig.events


_DEBUG_CHECKS = {
    "Debug boot line", "Reset cause is power-on", "Starts in WAKE", "No battery seen", "No charger seen",
    "Button press reported", "Button release reported", "Short press goes to IDLE", "Light reading", "Charger seen",
    "Charger gone", "Long press starts a draw while held", "Draw ends in SHOW", "Short press ends the show",
    "No restart during the test",
}


@pytest.mark.parametrize(("settings", "failed"), [
    ({"restarts": True}, {"No restart during the test"}),
    ({"garbage": True}, {"Debug output is clean"}),
    ({"sw_en_stuck": 0.0}, {"SW_EN high"}),
    ({"sw_en_stuck": 3.3}, {"SW_EN low"}),
    ({"rail_stuck_on": True}, {"Rail off", "Rail off at the end"}),
    ({"status_stuck": 0.0}, {"STATUS on with no driver board", "STATUS on in the draw"}),
    ({"status_stuck": 3.3}, {"STATUS off asleep"}),
    ({"charger_stuck_high": True}, {"No charger seen", "Charger seen"}),
    ({"open_pins": {"P1"}}, {"Charger seen"}),
    ({"charger_dead": True}, {"Charger seen"}),
    ({"charger_latched": True}, {"Charger gone"}),
    ({"battery_reading": 600}, {"No battery seen"}),
    ({"light_open": True}, {"Light input, sensor powered"}),
    ({"light_reading": 500}, {"Light reading"}),
    ({"sda_stuck_low": True}, {"Bus idles high", "SHOW lights the picked slots"} | _FRAMES),
    ({"silent_address": 0x22}, {"Frame at 0x22", "SHOW lights the picked slots"}),
    ({"bad_frame": 0x23}, {"Frame at 0x23", "SHOW lights the picked slots"}),
    ({"no_i2c_target": True}, {"Bus frames"}),
    ({"rail_stuck_off": True}, {"Rail on: VBUS - rail", "Rail up again", "Bus idles high",
                                "SHOW lights the picked slots"} | _FRAMES),
])
def test_each_fault_fails_its_checks(settings: dict[str, object], failed: set[str]) -> None:
    run = _Run(_jig(0, **settings))
    assert run.failed() == failed, run.report.text()
    assert run.report.result() == "FAIL" and not run.lines_while_held


def test_no_debug_output() -> None:
    run = _Run(_jig(no_debug=True))
    assert run.report.result() == "FAIL"
    assert _DEBUG_CHECKS - {"Draw ends in SHOW"} <= run.failed(), run.report.text()


def test_open_button() -> None:
    run = _Run(_jig(button_open=True))
    assert {"Button press reported", "Button release reported",
            "Long press starts a draw while held"} <= run.failed(), run.report.text()


@pytest.mark.parametrize("log_samples", [1, 3, 16])
@pytest.mark.parametrize("phase_ms", [0, 130, 260, 390])
def test_periodic_lines_and_sample_phase(phase_ms: int, log_samples: int) -> None:
    """A line after only the first of the two samples, or an old one, causes no failure."""
    run = _Run(_jig(battery_phase_ms=phase_ms, battery_log_samples=log_samples))
    assert run.report.result() == "PASS", run.report.text()


class _UndrivenJig(jig_sim_controller.SimulatedControllerJig):
    def __init__(self) -> None:
        super().__init__()
        self.driven: list[bool] = []

    def set_charger(self, present: bool) -> None:
        self.driven.append(present)


def test_blank_board_is_not_driven_on_the_charger_input() -> None:
    """Without a boot line after the power cycle nothing says the board is a controller."""
    jig = _UndrivenJig()
    run = _Run(jig, "test")
    assert {"Charger seen", "Charger gone"} <= run.failed() and True not in jig.driven, run.report.text()


def test_late_button_test_aborts() -> None:
    """A start-up group that takes longer than the wake time leaves nothing for the button to end."""
    jig = _jig()
    run = _Run(jig, stall_at="Bus idles high")
    assert run.report.result() == "ABORTED"
    assert run.failed() == {"Reached the button test within the wake time"}, run.report.text()
    assert not jig.presses


def test_bus_check_switched_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(limits, "CONTROLLER_BUS_CHECK", False)
    run = _Run(_jig(no_i2c_target=True))
    assert run.report.result() == "PASS", run.report.text()
    assert "Frame checks skipped" in run.report.text() and "Frame at" not in run.report.text()


@pytest.mark.parametrize(("text", "parsed"), [
    ("F=3 J=0 R=1", ("F", 3, 0, 1)),
    ("S=1 N=144", ("S", 1, 144, None)),
    ("L=336 D=0", ("L", 336, 0, None)),
    ("B=1 P=1", ("B", 1, 1, None)),
    ("V=1 U=1013", ("V", 1, 1013, None)),
    ("V=1", None),
    ("", None),
    ("S=1", None),
    ("S=1  N=144", None),
    ("S=1 N=144 ", None),
    ("S=1 D=144", None),
    ("S=-1 N=4", None),
    ("F=2 J=0", None),
    ("X=1 N=4", None),
    ("S=a N=4", None),
])
def test_parse_line(text: str, parsed: tuple[str, int, int, int | None] | None) -> None:
    assert controller_debug.parse_line(text) == parsed


class _Feed(jig_sim_controller.SimulatedControllerJig):
    def __init__(self, chunks: list[bytes]) -> None:
        super().__init__()
        self.chunks = chunks

    def read_debug(self) -> bytes:
        return self.chunks.pop(0) if self.chunks else b""


def test_monitor_joins_pieces_and_waits() -> None:
    monitor = controller_debug.Monitor(_Feed([b"\x00\r\nF=2 J", b"=0 R=1\r\nS=1 N=144\r\nzz\r\n", b"S=2 N=144\r\n"]))
    boot = monitor.wait_for("F", 100)
    assert boot is not None and boot.third == 1
    idle = monitor.wait_for("S", 100, first=2)
    assert idle is not None and idle.second == 144
    assert monitor.garbage == 1 and monitor.count("S") == 2
    assert monitor.wait_for("S", 20) is None
    assert [line.kind for line in monitor.lines_since(1)] == ["S", "S"]


class _MicroPythonBytearray(bytearray):
    """What MicroPython's ``bytearray`` cannot do: be multiplied, or be searched for an ``int``."""

    def __mul__(self, count: object) -> bytearray:
        raise TypeError("unsupported types for __mul__: 'bytearray', 'int'")

    def __contains__(self, value: object) -> bool:
        if isinstance(value, int):
            raise NotImplementedError
        assert isinstance(value, bytes)
        return super().__contains__(value)


def test_frame_checks_use_only_what_micropython_offers(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(controller_bus, "bytearray", _MicroPythonBytearray, raising=False)
    run = _Run(_jig())
    assert run.report.result() == "PASS", run.report.text()


@pytest.mark.parametrize(("supply", "drop"), [(5.25, 0.15), (4.3, 0.9), (4.75, -0.1)])
def test_regulator_input_is_judged_against_the_supply(supply: float, drop: float) -> None:
    run = _Run(_jig(supply_v=supply, ldo_drop_v=drop))
    assert run.report.result() == "PASS", run.report.text()


@pytest.mark.parametrize(("drop", "failed"), [(1.2, "VBUS - VIN_LDO"), (-0.3, "VBUS - VIN_LDO")])
def test_regulator_input_out_of_range(drop: float, failed: str) -> None:
    run = _Run(_jig(ldo_drop_v=drop))
    assert run.failed() == {failed}, run.report.text()


def test_slow_3v3_discharge_is_waited_for() -> None:
    run = _Run(_jig(discharge_3v3_ms=15_000))
    assert run.report.result() == "PASS", run.report.text()


@pytest.mark.parametrize(("settings", "missing"), [
    ({"surge_press": 1, "surge_after_ms": 250}, "Rail off"),
    ({"surge_press": 2, "surge_after_ms": 400}, "Long press starts a draw while held"),
    ({"surge_on_charger": True, "surge_after_ms": 200}, "Charger seen"),
    ({"surge_on_target": True}, "Frame at 0x20"),
])
def test_over_current_inside_a_group_ends_the_run_at_once(settings: dict[str, object], missing: str) -> None:
    run = _Run(_jig(0, **settings))
    assert run.report.result() == "ABORTED" and "over-current" in run.report.text(), run.report.text()
    assert "Supply current" in run.failed()
    assert missing not in {entry[1] for entry in run.report.entries}
