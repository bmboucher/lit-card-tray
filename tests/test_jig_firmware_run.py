"""Whole runs of the jig test suite against the simulated board of ``jig_sim``."""

import binascii
import collections
import pathlib

import pytest

from jig_firmware import image as image_module
from jig_firmware import limits
from jig_firmware import report as report_module
from jig_firmware import suite
from tests import jig_fakes, jig_sim, jig_sim_controller


_CHECK_NAMES_FILE = pathlib.Path(__file__).resolve().parent / "data" / "driver_check_names.txt"
"""Check names of a good driver run, saved before the jig software handled a second board."""
_DRIVER_LIMITS: dict[str, object] = {
    "ADC_FULL_SCALE_V": 3.3,
    "ADC_AVERAGES": 16,
    "MUX_SETTLE_MS": 8,
    "POWER_GUARD_MS": 100,
    "POWER_GUARD_PERIOD_MS": 1,
    "INRUSH_BLANKING_MS": 10,
    "OVERCURRENT_A": 0.1,
    "OFF_VOLTAGE_MAX_V": 1.0,
    "DISCHARGE_TIMEOUT_MS": 10000,
    "DISCHARGED_3V3_MAX_V": 0.5,
    "POLL_MS": 10,
    "SUPPLY_SETTLE_MS": 50,
    "VSW_V": (4.2, 5.3),
    "VBUS_MIN_V": 3.9,
    "RAIL_3V3_V": (3.1, 3.5),
    "VM_DROP_V": (0.2, 1.0),
    "CURRENT_ASLEEP_A": (0.0005, 0.04),
    "CURRENT_AWAKE_A": (0.003, 0.06),
    "NSLEEP_MIN_V": 2.6,
    "VINT_V": (2.9, 3.7),
    "VCP_ABOVE_VM_MIN_V": 2.0,
    "VCP_MAX_V": 13.0,
    "LOGIC_HIGH_MIN_V": 2.0,
    "LOGIC_LOW_MAX_V": 0.8,
    "JUMPER_OPEN_MIN_V": 2.5,
    "JUMPER_CLOSED_MAX_V": 0.5,
    "STATUS_PULSE_MS": (100, 300),
    "STATUS_PULSE_TIMEOUT_MS": 600,
    "STATUS_POLL_MS": 1,
    "FAULT_RESPONSE_MS": 50,
    "FAULT_SETTLE_MS": 5,
    "UPDI_BAUD": 115200,
    "UPDI_BREAK_BAUD": 300,
    "UPDI_BREAK_GAP_MS": 100,
    "UPDI_AFTER_BREAK_MS": 2,
    "UPDI_TIMEOUT_MS": 100,
    "UPDI_RX_BUFFER": 512,
    "UPDI_CONNECT_TRIES": 3,
    "UPDI_UNLOCK_TIMEOUT_MS": 100,
    "UPDI_ERASE_TIMEOUT_MS": 500,
    "NVM_TIMEOUT_MS": 100,
    "I2C_HZ": 100000,
    "I2C_TIMEOUT_US": 50000,
    "SAMPLE_HZ": 50000,
    "SAMPLE_COUNT": 3000,
    "CAPTURE_TIMEOUT_MS": 200,
    "PF3_PERIOD_MS": 1000.0 / 30.0,
    "PF3_PERIOD_TOLERANCE": 0.04,
    "SLICES_PER_FRAME": 24,
    "BRIGHTNESS_MAX": 255,
    "OUTPUT_SETTLE_MS": 40,
    "FULL_SLOT_TOLERANCE": 0.006,
    "STRAY_FRACTION_MAX": 0.002,
    "STUCK_FRACTION_MIN": 0.99,
    "BRIGHTNESS_STEPS": (64, 128, 192),
    "BRIGHTNESS_SLOTS": (0, 7, 18),
    "BRIGHTNESS_TOLERANCE": 0.004,
    "ALL_ON_SLOTS_PER_LINE": 3,
    "ALL_ON_TOLERANCE": 0.012,
}
"""The limits of the driver test as they were at that time. The test of the driver board must not get weaker."""


def _silent(line: str) -> None:
    del line


def _loader() -> image_module.Image:
    return image_module.Image(jig_sim.IMAGE)


def _begin(report: report_module.Report, action: str = "both") -> None:
    report.begin(1, 12_300, "driver", action, "button", "0123abcd")


def _run(jig: jig_sim.SimulatedJig, action: str = "both") -> report_module.Report:
    report = report_module.Report(echo=_silent)
    _begin(report, action)
    suite.run(jig, report, "driver", action, _loader)
    report.finish(0)
    # Whatever happened, the board ends up off with nothing driving its pins.
    assert not jig.powered and not jig.i2c_open and not jig.serial_open
    assert jig.bias is None and not jig.nfault_pulled
    assert jig.events[-1] == "power_off"
    assert jig.leds == ((True, False) if report.result() == "PASS" else (False, True))
    return report


def _line(report: report_module.Report, name: str) -> str:
    lines = [line for line in report.text().splitlines() if line[6:].startswith(name + " ")
             or line[6:] == name]
    assert lines, f"no check line for {name}"
    return lines[0]


def _slot_names(involved: set[str]) -> set[str]:
    return {f"Slot {slot:02d} {anode}>{cathode}" for slot, (anode, cathode) in enumerate(jig_sim.SLOT_LINES)
            if involved & {anode, cathode}}


def _faults(**settings: object) -> jig_sim.Faults:
    faults = jig_sim.Faults()
    for name, value in settings.items():
        assert hasattr(faults, name)
        setattr(faults, name, value)
    return faults


def test_good_board_passes_and_is_programmed() -> None:
    jig = jig_sim.SimulatedJig()
    report = _run(jig)

    assert report.result() == "PASS", report.text()
    assert bytes(jig.chip.flash[:len(jig_sim.IMAGE)]) == jig_sim.IMAGE
    assert set(jig.chip.flash[len(jig_sim.IMAGE):]) == {0xFF}
    assert jig.chip.fuse_writes == 0 and jig.chip.disabled is False
    assert all(value == 0 for value in jig.registers.values)
    text = report.text()
    assert f"Image: {len(jig_sim.IMAGE)} bytes, CRC32 {binascii.crc32(jig_sim.IMAGE):08X}" in text
    assert text.splitlines()[1] == f"RESULT: PASS ({report.passed_count} passed, 0 failed)"
    assert report.passed_count > 70
    for name in ("STATUS start-up pulse", "PF3 period", "Slot 23 P3>P2", "Slot 18 at 192", "P3 duty, all on"):
        assert _line(report, name).startswith("PASS")
    assert text.isascii()


def test_firmware_without_the_commands_fails_their_checks() -> None:
    report = _run(jig_sim.SimulatedJig(_faults(old_protocol=True)))
    assert report.failed_names == ["Mask command", "Fill command", "All-boards address"], report.text()


def test_closed_jumpers_set_the_expected_address() -> None:
    report = _run(jig_sim.SimulatedJig(jumpers=5))
    assert report.result() == "PASS", report.text()
    assert _line(report, "I2C address 0x25").startswith("PASS")


def test_locked_chip_is_erased_and_programmed() -> None:
    jig = jig_sim.SimulatedJig(_faults(locked=True))
    report = _run(jig)
    assert report.result() == "PASS", report.text()
    assert "The chip was locked" in report.text()
    assert bytes(jig.chip.flash[:len(jig_sim.IMAGE)]) == jig_sim.IMAGE


@pytest.mark.parametrize(("settings", "check_name", "words"), [
    ({"signature": b"\x1e\x93\x22"}, "Signature (ATmega4808)", "1E 93 22"),
    ({"fuses": {0x1282: 2, 0x1287: 0, 0x1288: 4}}, "Fuses", "BOOTEND 04"),
    ({"fuses": {0x1282: 0, 0x1287: 0, 0x1288: 0}}, "Fuses", "invalid MHz"),
])
def test_identity_failures_abort_before_the_erase(settings: dict[str, object],
                                                  check_name: str, words: str) -> None:
    jig = jig_sim.SimulatedJig(_faults(**settings))
    jig.chip.flash[:4] = b"keep"
    report = _run(jig)
    assert report.result() == "ABORTED"
    assert report.failed_names == [check_name]
    assert words in _line(report, check_name)
    assert jig.chip.erase_count == 0 and bytes(jig.chip.flash[:4]) == b"keep"


@pytest.mark.parametrize(("settings", "words"), [
    ({"corrupt_flash_offset": 300}, "verify error at flash address 0x012C"),
])
def test_programming_errors_abort(settings: dict[str, object], words: str) -> None:
    report = _run(jig_sim.SimulatedJig(_faults(**settings)))
    assert report.result() == "ABORTED"
    assert report.failed_names == ["Programming"]
    assert words in _line(report, "Programming")


@pytest.mark.parametrize(("settings", "words"), [
    ({"no_echo": True}, "no echo"),
    ({"wrong_echo": True}, "echo mismatch"),
])
def test_updi_line_errors_stop_at_identification(settings: dict[str, object], words: str) -> None:
    """Identification already needs UPDI, to hold the chip in reset."""
    jig = jig_sim.SimulatedJig(_faults(**settings))
    report = _run(jig)
    assert report.result() == "ABORTED"
    assert report.failed_names == ["Board is a driver board"]
    assert words in _line(report, "Board is a driver board") and jig.chip.erase_count == 0


@pytest.mark.parametrize("line", ["L2", "P1"])
def test_stuck_high_output(line: str) -> None:
    report = _run(jig_sim.SimulatedJig(_faults(stuck_high={line})))
    every_slot = _slot_names({"L0", "L1", "L2", "L3", "P0", "P1", "P2", "P3"})
    assert {name for name in report.failed_names if name.startswith("Slot") and ">" in name} == every_slot
    assert "Dark, BIAS low" in report.failed_names and "Dark, BIAS high" not in report.failed_names
    assert f"{line} stuck high" in _line(report, "Slot 00 L0>L1")
    assert all(name.startswith(("Dark", "Slot", line)) for name in report.failed_names), report.text()


def test_stuck_low_output() -> None:
    report = _run(jig_sim.SimulatedJig(_faults(stuck_low={"P1"})))
    assert "Dark, BIAS high" in report.failed_names and "Dark, BIAS low" not in report.failed_names
    assert "P1 stuck low" in _line(report, "Slot 00 L0>L1")
    assert "P1 duty, all on" in report.failed_names
    assert all(name.startswith(("Dark", "Slot", "P1")) for name in report.failed_names), report.text()


def test_open_output_fails_only_its_slots() -> None:
    report = _run(jig_sim.SimulatedJig(_faults(open_lines={"L1"})))
    brightness = {f"Slot {slot:02d} at {value}" for slot in (0, 7) for value in (64, 128, 192)}
    assert set(report.failed_names) == _slot_names({"L1"}) | brightness | {"L1 duty, all on"}, report.text()
    assert "L1 not driven low" in _line(report, "Slot 00 L0>L1")
    assert "L1 not driven high" in _line(report, "Slot 03 L1>L0")


def test_shorted_outputs() -> None:
    report = _run(jig_sim.SimulatedJig(_faults(shorted=[("L0", "L3")])))
    slots = {name for name in report.failed_names if ">" in name}
    assert slots == _slot_names({"L0", "L3"})
    assert "L3 and L0 both low" in _line(report, "Slot 05 L1>L3")
    assert "L0 and L3 both high" in _line(report, "Slot 01 L0>L2")
    assert _line(report, "Slot 04 L1>L2").startswith("PASS")
    assert _line(report, "Slot 12 P0>P1").startswith("PASS")
    assert _line(report, "Dark, BIAS low").startswith("PASS")


def test_swapped_anode_and_cathode() -> None:
    report = _run(jig_sim.SimulatedJig(_faults(swapped_slots={5})))
    assert report.failed_names == ["Slot 05 L1>L3", "L1 duty, all on", "L3 duty, all on"], report.text()
    line = _line(report, "Slot 05 L1>L3")
    assert "L1 not driven high" in line and "L1 driven low" in line and "L3 driven high" in line


def test_short_circuit_switches_off_at_once() -> None:
    jig = jig_sim.SimulatedJig(_faults(short_circuit=True))
    report = _run(jig)
    assert report.result() == "ABORTED"
    assert report.failed_names == ["Supply current"]
    assert "227 mA" in report.text()
    assert jig.events.count("power_on") == 1 and jig.chip.erase_count == 0


def test_missing_board() -> None:
    jig = jig_sim.SimulatedJig(_faults(board_missing=True))
    report = _run(jig)
    assert report.result() == "ABORTED"
    assert {"3V3", "Supply current"} <= set(report.failed_names)
    assert "board not seated or missing?" in _line(report, "3V3")
    assert jig.events.count("power_on") == 1


def test_externally_powered_board_is_never_driven() -> None:
    jig = jig_sim.SimulatedJig(_faults(powered_externally=True))
    report = _run(jig)
    assert report.result() == "ABORTED"
    assert "V_SW switched off" in report.failed_names
    assert "power_on" not in jig.events


def test_wrong_address() -> None:
    report = _run(jig_sim.SimulatedJig(_faults(answering_address=0x23)))
    assert report.failed_names == ["I2C address 0x20"], report.text()
    assert "answering: 0x23" in _line(report, "I2C address 0x20")


def test_no_i2c_answer_skips_the_dependent_checks() -> None:
    report = _run(jig_sim.SimulatedJig(_faults(answering_address=0x50)))
    assert report.failed_names == ["I2C address 0x20"], report.text()
    assert "checks skipped" in report.text() and "Slot 00" not in report.text()
    assert _line(report, "PF3 period").startswith("PASS")
    assert _line(report, "Dark, BIAS high").startswith("PASS")


def test_nfault_low_once_the_drivers_are_awake() -> None:
    report = _run(jig_sim.SimulatedJig(_faults(nfault_low_when_awake=True)))
    assert "NFAULT high when released" in report.failed_names
    assert "STATUS off without fault" in report.failed_names
    # STATUS follows nFAULT, so it also never falls after the start-up pulse.
    assert all("NFAULT" in name or "STATUS" in name for name in report.failed_names), report.text()


def test_nfault_stuck_low_is_refused_before_programming() -> None:
    jig = jig_sim.SimulatedJig(_faults(nfault_stuck_low=True))
    report = _run(jig)
    assert report.result() == "ABORTED"
    assert report.failed_names == ["Board is a driver board"]
    assert "R2 missing or nFAULT stuck low" in report.text()
    assert jig.chip.erase_count == 0


def test_program_only_stops_after_programming() -> None:
    jig = jig_sim.SimulatedJig()
    report = _run(jig, "program")
    assert report.result() == "PASS", report.text()
    assert bytes(jig.chip.flash[:len(jig_sim.IMAGE)]) == jig_sim.IMAGE
    assert jig.events.count("power_on") == 1 and jig.captures == 0


def test_test_only_does_not_load_or_program() -> None:
    jig = jig_sim.SimulatedJig(_faults(firmware="driver"))

    def refuse() -> image_module.Image:
        raise AssertionError("the image was loaded")

    report = report_module.Report(echo=_silent)
    _begin(report, "test")
    suite.run(jig, report, "driver", "test", refuse)
    assert report.result() == "PASS", report.text()
    assert jig.chip.erase_count == 0 and not jig.serial_open and "== Programming ==" not in report.text()


@pytest.mark.parametrize(("board", "action", "words"), [
    ("unknown", "both", "no board is selected"),
    ("driver", "erase", "unknown action"),
])
def test_bad_request_powers_nothing(board: str, action: str, words: str) -> None:
    jig = jig_sim.SimulatedJig()
    report = report_module.Report(echo=_silent)
    _begin(report, action)
    suite.run(jig, report, board, action, _loader)
    assert report.result() == "ABORTED" and words in report.text()
    assert "power_on" not in jig.events


def test_image_of_the_other_board_is_refused_before_power_on() -> None:
    jig = jig_sim.SimulatedJig()
    report = report_module.Report(echo=_silent)
    _begin(report)
    suite.run(jig, report, "driver", "both", lambda: image_module.Image(jig_sim.CONTROLLER_IMAGE))
    assert report.result() == "ABORTED" and report.failed_names == ["Flash image"]
    assert "power_on" not in jig.events


def test_unexpected_exception_switches_off_first() -> None:
    jig = jig_sim.SimulatedJig()
    jig.fail_capture_number = 7
    report = _run(jig)
    assert report.result() == "ABORTED"
    assert "ABORTED: RuntimeError: simulated failure" in report.text()


def test_unusable_image_powers_nothing() -> None:
    def missing() -> image_module.Image:
        raise image_module.ImageError("images/driver.bin is missing")

    jig = jig_sim.SimulatedJig()
    report = report_module.Report(echo=_silent)
    _begin(report)
    suite.run(jig, report, "driver", "both", missing)
    assert report.result() == "ABORTED" and "is missing" in report.text()
    assert "power_on" not in jig.events


def test_report_text() -> None:
    echoed: list[str] = []
    report = report_module.Report(echo=echoed.append)
    assert report.text() == "No test has been run since power-up. Press START.\n"
    report.begin(2, 61_000, "driver", "both", "button", "0123abcd")
    assert report.measure("VM supply", 3.94, 3.0, 5.0)
    assert not report.check("Bad \u00b5 line", False, "text")
    report.finish(62_000)
    lines = report.text().splitlines()
    assert lines[:3] == ["Card tray driver board test jig", "RESULT: FAIL (1 passed, 1 failed)", "  failed: Bad   line"]
    assert lines[3].startswith("Run 2 since power-up (boot 0123abcd), driver, both, started by button, 61.0 s")
    assert "PASS  VM supply                    3.94 V     (limits 3.00 to 5.00)" in lines
    assert echoed[-1] == "FAIL  Bad   line                   text"


def test_driver_limits_are_unchanged() -> None:
    assert {name: getattr(limits, name) for name in _DRIVER_LIMITS} == _DRIVER_LIMITS


def test_good_driver_run_makes_every_saved_check() -> None:
    report = report_module.Report(echo=_silent)
    _begin(report)
    suite.run(jig_sim.SimulatedJig(), report, "driver", "both", _loader)
    saved = collections.Counter(_CHECK_NAMES_FILE.read_text(encoding="utf-8").splitlines())
    assert not saved - collections.Counter(str(entry[1]) for entry in report.entries if entry[2] is not None)
    assert report.result() == "PASS"


@pytest.mark.parametrize("before_wrap_ms", [50, 500, 2000, 10000])
def test_runs_across_the_wrap_of_the_tick_counter(before_wrap_ms: int) -> None:
    driver = jig_sim.SimulatedJig()
    driver.now = jig_fakes.TICKS_PERIOD - before_wrap_ms
    assert _run(driver).result() == "PASS"
    controller = jig_sim_controller.SimulatedControllerJig()
    controller.now = jig_fakes.TICKS_PERIOD - before_wrap_ms
    report = report_module.Report(echo=_silent)
    _begin(report, "both")
    suite.run(controller, report, "controller", "both", lambda: image_module.Image(jig_sim.CONTROLLER_IMAGE))
    assert report.result() == "PASS", report.text()
