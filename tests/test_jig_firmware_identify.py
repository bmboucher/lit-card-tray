"""Identification of the board on the jig: the rule itself, and whole runs that must refuse a board."""

import itertools

import pytest

from jig_firmware import boards, limits
from jig_firmware import image as image_module
from jig_firmware import report as report_module
from jig_firmware import suite
from jig_firmware.checks import identify
from tests import jig_sim, jig_sim_controller

_DIODE = (0.4, 0.45)
_RAIL_OFF = (4.6, 4.6)
_RAIL_ON = (0.01, 0.01)
_UNSTEADY = (0.4, 0.65)
_GROUNDED = (0.0, 0.0, 0.0)
_FLOATING = (1.65, 1.65, 1.65)


def _evidence(lines_low: int, lines_high: tuple[int, ...], pullup: bool | None, drops: tuple[float, float],
              address: tuple[float, ...]) -> identify.Evidence:
    return identify.Evidence(lines_low, lines_high, pullup, drops, address)


def test_classify_over_the_whole_table() -> None:
    lines_low = (0x00, 0x04)
    lines_high = ((0, 0, 0), (0xFF, 0xFF, 0xFF), (0xFB, 0xFB, 0xFB), (0, 0, 1))
    pullups = (True, False, None)
    drops = (_DIODE, _RAIL_OFF, _RAIL_ON, _UNSTEADY, (0.4, 4.6))
    addresses = (_GROUNDED, _FLOATING, (0.0, 0.0, 3.3))
    found = {boards.DRIVER: 0, boards.CONTROLLER: 0, boards.UNKNOWN: 0}
    for low, high, pullup, drop, address in itertools.product(lines_low, lines_high, pullups, drops, addresses):
        driver = pullup is True and drop == _DIODE and 0 not in high
        controller = (pullup is False and drop != _DIODE and low == 0 and high == (0, 0, 0)
                      and address == _GROUNDED)
        wanted = boards.DRIVER if driver else boards.CONTROLLER if controller else boards.UNKNOWN
        assert identify.classify(_evidence(low, high, pullup, drop, address)) == wanted
        found[wanted] += 1
    assert min(found.values()) > 0


def _run(jig: jig_sim.SimulatedJig, selected: str, action: str = "both") -> report_module.Report:
    images = {boards.DRIVER: jig_sim.IMAGE, boards.CONTROLLER: jig_sim.CONTROLLER_IMAGE}
    report = report_module.Report(echo=lambda line: None)
    report.begin(1, 0, selected, action, "button", "0123abcd")
    suite.run(jig, report, selected, action, lambda: image_module.Image(images[selected]))
    assert not jig.powered and not jig.serial_open and not jig.i2c_open
    assert jig.bias is None and not jig.nfault_pulled and jig.events[-1] == "power_off"
    return report


def _driver(firmware: str = "blank", jumpers: int = 0, /, **settings: object) -> jig_sim.SimulatedJig:
    faults = jig_sim.Faults()
    faults.firmware = firmware
    for name, value in settings.items():
        assert hasattr(faults, name)
        setattr(faults, name, value)
    return jig_sim.SimulatedJig(faults, jumpers)


def _controller(firmware: str = "blank", **settings: object) -> jig_sim_controller.SimulatedControllerJig:
    faults = jig_sim_controller.ControllerFaults()
    faults.firmware = firmware
    for name, value in settings.items():
        assert hasattr(faults, name)
        setattr(faults, name, value)
    return jig_sim_controller.SimulatedControllerJig(faults)


def _assert_refused(jig: jig_sim.SimulatedJig, report: report_module.Report, selected: str) -> None:
    assert report.result() == "ABORTED", report.text()
    assert f"Board is a {selected} board" in report.failed_names, report.text()
    assert "nothing was written" in report.text()
    assert "GP15 after release" in report.text() and "Lines with BIAS high" in report.text()
    # The UPDI serial port is never opened, so nothing can have been erased or written.
    assert "== Programming ==" not in report.text()
    assert jig.chip.erase_count == 0 and not jig.chip.page_buffer and not jig.chip.enabled


@pytest.mark.parametrize("firmware", ["blank", "driver", "controller"])
def test_driver_board_is_recognised_in_every_state(firmware: str) -> None:
    report = _run(_driver(firmware), boards.DRIVER, "program")
    assert report.result() == "PASS", report.text()


@pytest.mark.parametrize("firmware", ["blank", "driver", "controller"])
def test_controller_board_is_recognised_in_every_state(firmware: str) -> None:
    report = _run(_controller(firmware), boards.CONTROLLER, "program")
    assert report.result() == "PASS", report.text()


@pytest.mark.parametrize("action", ["both", "program", "test"])
@pytest.mark.parametrize("firmware", ["blank", "driver", "controller"])
def test_controller_board_with_driver_selected_is_refused(firmware: str, action: str) -> None:
    jig = _controller(firmware)
    flash = bytes(jig.chip.flash)
    report = _run(jig, boards.DRIVER, action)
    _assert_refused(jig, report, boards.DRIVER)
    assert "this is a controller board" in report.text()
    assert bytes(jig.chip.flash) == flash and not jig.presses


@pytest.mark.parametrize("action", ["both", "program", "test"])
@pytest.mark.parametrize(("firmware", "jumpers"), [("blank", 0), ("blank", 7), ("driver", 0), ("driver", 7),
                                                   ("controller", 0)])
def test_driver_board_with_controller_selected_is_refused(firmware: str, jumpers: int, action: str) -> None:
    jig = _driver(firmware, jumpers)
    flash = bytes(jig.chip.flash)
    report = _run(jig, boards.CONTROLLER, action)
    _assert_refused(jig, report, boards.CONTROLLER)
    assert "this is a driver board" in report.text() and bytes(jig.chip.flash) == flash


@pytest.mark.parametrize(("settings", "words"), [
    ({"open_pins": {"P9"}}, "P9 not touching"),
    ({"no_fault_pullup": True}, "R2 missing"),
    ({"open_pins": {"P10"}}, "P10 not touching"),
    ({"sj4_closed": True}, "SJ4 closed"),
])
def test_doubtful_driver_board_is_refused(settings: dict[str, object], words: str) -> None:
    jig = _driver("blank", 0, **settings)
    report = _run(jig, boards.DRIVER)
    _assert_refused(jig, report, boards.DRIVER)
    assert words in report.text()


@pytest.mark.parametrize("pins_open", [
    {f"P{number}" for number in range(22, 30)}, {"P22"}, {"P29"}, {"P11"}, {"P12"}, {"P13"},
])
@pytest.mark.parametrize("selected", [boards.DRIVER, boards.CONTROLLER])
def test_controller_board_with_open_pins_is_refused(pins_open: set[str], selected: str) -> None:
    """The bottom row not touching reads as floating lines, which alone must not make it a driver board."""
    jig = _controller("blank", open_pins=pins_open)
    _assert_refused(jig, _run(jig, selected), selected)


def test_open_button_pad_of_a_controller_board_does_not_matter_to_the_rule() -> None:
    report = _run(_controller(open_pins={"P9"}), boards.CONTROLLER, "program")
    assert report.result() == "PASS", report.text()


@pytest.mark.parametrize("selected", [boards.DRIVER, boards.CONTROLLER])
def test_empty_jig_is_stopped_by_the_supply_check(selected: str) -> None:
    for jig in (_driver(board_missing=True), _controller(board_missing=True)):
        report = _run(jig, selected)
        assert report.result() == "ABORTED" and "the board is not programmed" in report.text()
        assert jig.chip.erase_count == 0


def test_identification_waits_until_the_driver_firmware_has_woken_the_drivers() -> None:
    jig = _driver("driver")
    report = _run(jig, boards.DRIVER, "program")
    drops = [entry[3] for entry in report.entries if str(entry[1]).startswith("VBUS - VM, ")]
    assert len(drops) == 2 and drops[0] == drops[1] and isinstance(drops[0], float) and drops[0] > 0.5
    assert limits.IDENTIFY_AFTER_POWER_ON_MS > 270
