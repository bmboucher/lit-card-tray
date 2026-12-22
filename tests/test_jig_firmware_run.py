"""Whole runs of the jig test suite against the simulated board of ``jig_sim``."""

import binascii
import pathlib

import pytest

from jig_firmware import report as report_module
from jig_firmware import suite
from tests import jig_sim


def _silent(line: str) -> None:
    del line


def _run(tmp_path: pathlib.Path, jig: jig_sim.SimulatedJig) -> report_module.Report:
    report = report_module.Report(echo=_silent)
    report.begin(1, 12_300)
    suite.run(jig, report, jig_sim.write_image(tmp_path))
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


def test_good_board_passes_and_is_programmed(tmp_path: pathlib.Path) -> None:
    jig = jig_sim.SimulatedJig()
    report = _run(tmp_path, jig)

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


def test_closed_jumpers_set_the_expected_address(tmp_path: pathlib.Path) -> None:
    report = _run(tmp_path, jig_sim.SimulatedJig(jumpers=5))
    assert report.result() == "PASS", report.text()
    assert _line(report, "I2C address 0x25").startswith("PASS")


def test_locked_chip_is_erased_and_programmed(tmp_path: pathlib.Path) -> None:
    jig = jig_sim.SimulatedJig(_faults(locked=True))
    report = _run(tmp_path, jig)
    assert report.result() == "PASS", report.text()
    assert "The chip was locked" in report.text()
    assert bytes(jig.chip.flash[:len(jig_sim.IMAGE)]) == jig_sim.IMAGE


@pytest.mark.parametrize(("settings", "check_name", "words"), [
    ({"signature": b"\x1e\x93\x22"}, "Signature (ATmega4808)", "1E 93 22"),
    ({"fuses": {0x1282: 2, 0x1287: 0, 0x1288: 4}}, "Fuses", "BOOTEND 04"),
    ({"fuses": {0x1282: 0, 0x1287: 0, 0x1288: 0}}, "Fuses", "invalid MHz"),
])
def test_identity_failures_abort_before_the_erase(tmp_path: pathlib.Path, settings: dict[str, object],
                                                  check_name: str, words: str) -> None:
    jig = jig_sim.SimulatedJig(_faults(**settings))
    jig.chip.flash[:4] = b"keep"
    report = _run(tmp_path, jig)
    assert report.result() == "ABORTED"
    assert report.failed_names == [check_name]
    assert words in _line(report, check_name)
    assert jig.chip.erase_count == 0 and bytes(jig.chip.flash[:4]) == b"keep"


@pytest.mark.parametrize(("settings", "words"), [
    ({"corrupt_flash_offset": 300}, "verify error at flash address 0x012C"),
    ({"no_echo": True}, "no echo"),
    ({"wrong_echo": True}, "echo mismatch"),
])
def test_programming_errors_abort(tmp_path: pathlib.Path, settings: dict[str, object], words: str) -> None:
    report = _run(tmp_path, jig_sim.SimulatedJig(_faults(**settings)))
    assert report.result() == "ABORTED"
    assert report.failed_names == ["Programming"]
    assert words in _line(report, "Programming")


@pytest.mark.parametrize("line", ["L2", "P1"])
def test_stuck_high_output(tmp_path: pathlib.Path, line: str) -> None:
    report = _run(tmp_path, jig_sim.SimulatedJig(_faults(stuck_high={line})))
    every_slot = _slot_names({"L0", "L1", "L2", "L3", "P0", "P1", "P2", "P3"})
    assert {name for name in report.failed_names if name.startswith("Slot") and ">" in name} == every_slot
    assert "Dark, BIAS low" in report.failed_names and "Dark, BIAS high" not in report.failed_names
    assert f"{line} stuck high" in _line(report, "Slot 00 L0>L1")
    assert all(name.startswith(("Dark", "Slot", line)) for name in report.failed_names), report.text()


def test_stuck_low_output(tmp_path: pathlib.Path) -> None:
    report = _run(tmp_path, jig_sim.SimulatedJig(_faults(stuck_low={"P1"})))
    assert "Dark, BIAS high" in report.failed_names and "Dark, BIAS low" not in report.failed_names
    assert "P1 stuck low" in _line(report, "Slot 00 L0>L1")
    assert "P1 duty, all on" in report.failed_names
    assert all(name.startswith(("Dark", "Slot", "P1")) for name in report.failed_names), report.text()


def test_open_output_fails_only_its_slots(tmp_path: pathlib.Path) -> None:
    report = _run(tmp_path, jig_sim.SimulatedJig(_faults(open_lines={"L1"})))
    brightness = {f"Slot {slot:02d} at {value}" for slot in (0, 7) for value in (64, 128, 192)}
    assert set(report.failed_names) == _slot_names({"L1"}) | brightness | {"L1 duty, all on"}, report.text()
    assert "L1 not driven low" in _line(report, "Slot 00 L0>L1")
    assert "L1 not driven high" in _line(report, "Slot 03 L1>L0")


def test_shorted_outputs(tmp_path: pathlib.Path) -> None:
    report = _run(tmp_path, jig_sim.SimulatedJig(_faults(shorted=[("L0", "L3")])))
    slots = {name for name in report.failed_names if ">" in name}
    assert slots == _slot_names({"L0", "L3"})
    assert "L3 and L0 both low" in _line(report, "Slot 05 L1>L3")
    assert "L0 and L3 both high" in _line(report, "Slot 01 L0>L2")
    assert _line(report, "Slot 04 L1>L2").startswith("PASS")
    assert _line(report, "Slot 12 P0>P1").startswith("PASS")
    assert _line(report, "Dark, BIAS low").startswith("PASS")


def test_swapped_anode_and_cathode(tmp_path: pathlib.Path) -> None:
    report = _run(tmp_path, jig_sim.SimulatedJig(_faults(swapped_slots={5})))
    assert report.failed_names == ["Slot 05 L1>L3", "L1 duty, all on", "L3 duty, all on"], report.text()
    line = _line(report, "Slot 05 L1>L3")
    assert "L1 not driven high" in line and "L1 driven low" in line and "L3 driven high" in line


def test_short_circuit_switches_off_at_once(tmp_path: pathlib.Path) -> None:
    jig = jig_sim.SimulatedJig(_faults(short_circuit=True))
    report = _run(tmp_path, jig)
    assert report.result() == "ABORTED"
    assert report.failed_names == ["Supply current"]
    assert "227 mA" in report.text()
    assert jig.events.count("power_on") == 1 and jig.chip.erase_count == 0


def test_missing_board(tmp_path: pathlib.Path) -> None:
    jig = jig_sim.SimulatedJig(_faults(board_missing=True))
    report = _run(tmp_path, jig)
    assert report.result() == "ABORTED"
    assert {"3V3", "Supply current"} <= set(report.failed_names)
    assert "board not seated or missing?" in _line(report, "3V3")
    assert jig.events.count("power_on") == 1


def test_externally_powered_board_is_never_driven(tmp_path: pathlib.Path) -> None:
    jig = jig_sim.SimulatedJig(_faults(powered_externally=True))
    report = _run(tmp_path, jig)
    assert report.result() == "ABORTED"
    assert "V_SW switched off" in report.failed_names
    assert "power_on" not in jig.events


def test_wrong_address(tmp_path: pathlib.Path) -> None:
    report = _run(tmp_path, jig_sim.SimulatedJig(_faults(answering_address=0x23)))
    assert report.failed_names == ["I2C address 0x20"], report.text()
    assert "answering: 0x23" in _line(report, "I2C address 0x20")


def test_no_i2c_answer_skips_the_dependent_checks(tmp_path: pathlib.Path) -> None:
    report = _run(tmp_path, jig_sim.SimulatedJig(_faults(answering_address=0x50)))
    assert report.failed_names == ["I2C address 0x20"], report.text()
    assert "checks skipped" in report.text() and "Slot 00" not in report.text()
    assert _line(report, "PF3 period").startswith("PASS")
    assert _line(report, "Dark, BIAS high").startswith("PASS")


def test_nfault_stuck_low(tmp_path: pathlib.Path) -> None:
    report = _run(tmp_path, jig_sim.SimulatedJig(_faults(nfault_stuck_low=True)))
    assert "NFAULT high when released" in report.failed_names
    assert "STATUS off without fault" in report.failed_names
    # STATUS follows nFAULT, so it also never falls after the start-up pulse.
    assert all("NFAULT" in name or "STATUS" in name for name in report.failed_names), report.text()


def test_unexpected_exception_switches_off_first(tmp_path: pathlib.Path) -> None:
    jig = jig_sim.SimulatedJig()
    jig.fail_capture_number = 7
    report = _run(tmp_path, jig)
    assert report.result() == "ABORTED"
    assert "ABORTED: RuntimeError: simulated failure" in report.text()


def test_missing_and_empty_image(tmp_path: pathlib.Path) -> None:
    for content, words in ((None, "is missing"), (b"", "is empty")):
        path = tmp_path / "driver_image.bin"
        if content is not None:
            path.write_bytes(content)
        jig = jig_sim.SimulatedJig()
        report = report_module.Report(echo=_silent)
        report.begin(1, 0)
        suite.run(jig, report, str(path))
        assert report.result() == "ABORTED" and words in report.text()
        assert "power_on" not in jig.events


def test_report_text() -> None:
    echoed: list[str] = []
    report = report_module.Report(echo=echoed.append)
    assert report.text() == "No test has been run since power-up. Press START.\n"
    report.begin(2, 61_000)
    assert report.measure("VM supply", 3.94, 3.0, 5.0)
    assert not report.check("Bad \u00b5 line", False, "text")
    lines = report.text().splitlines()
    assert lines[:3] == ["Card tray driver board test jig", "RESULT: FAIL (1 passed, 1 failed)", "  failed: Bad   line"]
    assert "Run 2 since power-up, started 61.0 s after power-up" in lines
    assert "PASS  VM supply                    3.94 V     (limits 3.00 to 5.00)" in lines
    assert echoed[-1] == "FAIL  Bad   line                   text"
