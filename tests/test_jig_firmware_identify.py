"""Identification of the board on the jig: the rule itself, and whole runs that must refuse a board."""

import itertools

import pytest

from jig_firmware import boards, limits
from jig_firmware import image as image_module
from jig_firmware import report as report_module
from jig_firmware import suite
from jig_firmware.checks import identify
from tests import jig_sim, jig_sim_controller, jig_sim_rc

_DIODE = (0.4, 0.45)
_RAIL_OFF = (4.6, 4.6)
_RAIL_ON = (0.01, 0.01)
_UNSTEADY = (0.4, 0.65)
_SLOW = (False, True)
_FAST = (True, True)
_STUCK = (False, False)
_VBUS = 4.6
_FIRMWARES = ["blank", "driver", "controller"]
_CORNERS = [jig_sim_rc.Corner(pico_pullup_ohm=ohm, capacitance_factor=factor, threshold_v=threshold)
            for ohm, factor, threshold in itertools.product((30_000.0, 90_000.0), (0.6, 1.15), (0.8, 2.0))]
_ALL_PINS = [f"P{number}" for number in range(1, 33)]


def test_classify_over_the_whole_table() -> None:
    lines_high = ((0, 0, 0), (0xFF, 0xFF, 0xFF), (0xFB, 0xFB, 0xFB), (0, 0, 1))
    pullups = (True, False, None)
    rises = (_SLOW, _FAST, _STUCK, None)
    drops = (_DIODE, _RAIL_OFF, _RAIL_ON, _UNSTEADY, (0.4, 4.6))
    regulator = (4.2, 0.0, 2.5, 5.0)
    found = {boards.DRIVER: 0, boards.CONTROLLER: 0, boards.UNKNOWN: 0}
    for high, pullup, button, charger, drop, vin_ldo in itertools.product(
            lines_high, pullups, rises, rises, drops, regulator):
        charged = charger is not None and not charger[0]
        driver = pullup is True and drop == _DIODE and 0 not in high and button != _SLOW and not charged
        controller = pullup is False and drop != _DIODE and button == _SLOW and charged and vin_ldo == 4.2
        wanted = boards.DRIVER if driver else boards.CONTROLLER if controller else boards.UNKNOWN
        evidence = identify.Evidence(0, high, pullup, button, charger, drop, vin_ldo, _VBUS)
        assert identify.classify(evidence) == wanted
        found[wanted] += 1
    assert min(found.values()) > 0


def _run(jig: jig_sim.SimulatedJig, selected: str, action: str = "both") -> report_module.Report:
    images = {boards.DRIVER: jig_sim.IMAGE, boards.CONTROLLER: jig_sim.CONTROLLER_IMAGE}
    report = report_module.Report(echo=lambda line: None)
    report.begin(1, 0, selected, action, "button", "0123abcd")
    suite.run(jig, report, selected, action, lambda: image_module.Image(images[selected]))
    assert not jig.powered and not jig.serial_open and not jig.i2c_open
    assert jig.bias is None and not jig.nfault_pulled and jig.events[-1] == "power_off"
    assert not jig.chip.reset_held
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
    # UPDI is used only to hold the chip in reset: nothing is erased or written.
    assert "== Programming ==" not in report.text()
    assert jig.chip.erase_count == 0 and not jig.chip.page_buffer and not jig.chip.fuse_writes
    assert not jig.chip.programming


@pytest.mark.parametrize("firmware", _FIRMWARES)
def test_driver_board_is_recognised_in_every_state_and_tolerance(firmware: str) -> None:
    for corner in _CORNERS:
        jig = _driver(firmware)
        jig.corner = corner
        report = _run(jig, boards.DRIVER, "program")
        assert report.result() == "PASS", report.text()


@pytest.mark.parametrize("firmware", _FIRMWARES)
def test_controller_board_is_recognised_in_every_state_and_tolerance(firmware: str) -> None:
    for corner in _CORNERS:
        jig = _controller(firmware)
        jig.corner = corner
        report = _run(jig, boards.CONTROLLER, "program")
        assert report.result() == "PASS", report.text()


def test_driver_board_whose_charge_pump_pin_reads_the_supply_is_still_a_driver_board() -> None:
    """A sleeping driver may show the motor supply at P15, which is one sign of a controller board."""
    report = _run(_driver(vcp_asleep_follows_vm=True), boards.DRIVER, "program")
    assert report.result() == "PASS", report.text()


@pytest.mark.parametrize("action", ["both", "program", "test"])
@pytest.mark.parametrize("firmware", _FIRMWARES)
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


@pytest.mark.parametrize("firmware", _FIRMWARES)
@pytest.mark.parametrize("pin", _ALL_PINS)
def test_no_open_pin_turns_one_board_into_the_other(pin: str, firmware: str) -> None:
    for jig, other in ((_driver(firmware, open_pins={pin}), boards.CONTROLLER),
                       (_controller(firmware, open_pins={pin}), boards.DRIVER)):
        report = _run(jig, other, "program")
        assert report.result() == "ABORTED" and f"this is a {other}" not in report.text(), report.text()
        assert jig.chip.erase_count == 0 and "== Programming ==" not in report.text()


@pytest.mark.parametrize("firmware", _FIRMWARES)
@pytest.mark.parametrize("fault", [
    {"no_fault_pullup": True}, {"d1_open": True}, {"sj4_closed": True}, {"nfault_stuck_low": True},
    {"board_missing": True}, {"open_pins": set(_ALL_PINS)}, {"open_pins": set(_ALL_PINS) - {"P3"}},
])
def test_no_faulty_driver_board_passes_as_a_controller_board(fault: dict[str, object], firmware: str) -> None:
    for corner in _CORNERS:
        jig = _driver(firmware, 0, **fault)
        jig.corner = corner
        report = _run(jig, boards.CONTROLLER, "program")
        assert report.result() == "ABORTED" and "this is a controller" not in report.text(), report.text()
        assert jig.chip.erase_count == 0


@pytest.mark.parametrize("firmware", _FIRMWARES)
@pytest.mark.parametrize("fault", [
    {"c11_open": True}, {"c12_open": True}, {"r1_open": True}, {"nfault_stuck_low": True}, {"charger_dead": True},
    {"board_missing": True}, {"open_pins": set(_ALL_PINS)}, {"open_pins": set(_ALL_PINS) - {"P3"}},
])
def test_no_faulty_controller_board_passes_as_a_driver_board(fault: dict[str, object], firmware: str) -> None:
    for corner in _CORNERS:
        jig = _controller(firmware, **fault)
        jig.corner = corner
        report = _run(jig, boards.DRIVER, "program")
        assert report.result() == "ABORTED" and "this is a driver" not in report.text(), report.text()
        assert jig.chip.erase_count == 0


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


@pytest.mark.parametrize(("settings", "words"), [
    ({"open_pins": {"P9"}}, "P9 not touching or C11"),
    ({"c11_open": True}, "P9 not touching or C11"),
    ({"open_pins": {"P1"}}, "P1 not touching or C12"),
    ({"c12_open": True}, "P1 not touching or C12"),
    ({"open_pins": {"P15"}}, "P15 not touching or R1"),
    ({"r1_open": True}, "P15 not touching or R1"),
    ({"nfault_stuck_low": True}, "P9 stays low"),
])
@pytest.mark.parametrize("selected", [boards.DRIVER, boards.CONTROLLER])
def test_controller_board_without_all_of_its_evidence_is_refused(
        settings: dict[str, object], words: str, selected: str) -> None:
    jig = _controller("blank", **settings)
    report = _run(jig, selected)
    _assert_refused(jig, report, selected)
    assert words in report.text()


@pytest.mark.parametrize("settings", [
    {"no_reset": True}, {"open_pins": {"P30"}}, {"supply_dip": True}, {"reset_request_lost": True},
])
def test_board_whose_microcontroller_cannot_be_held_in_reset_is_refused(settings: dict[str, object]) -> None:
    for jig, selected in ((_driver("blank", 0, **settings), boards.DRIVER),
                          (_controller("blank", **settings), boards.CONTROLLER)):
        report = _run(jig, selected, "test")
        assert report.result() == "ABORTED" and "could not be held in reset" in report.text(), report.text()
        assert jig.chip.erase_count == 0


@pytest.mark.parametrize("selected", [boards.DRIVER, boards.CONTROLLER])
def test_empty_jig_is_stopped_by_the_supply_check(selected: str) -> None:
    for jig in (_driver(board_missing=True), _controller(board_missing=True)):
        report = _run(jig, selected)
        assert report.result() == "ABORTED" and "the board is not programmed" in report.text()
        assert jig.chip.erase_count == 0


def test_a_driver_board_that_was_awake_gives_a_steady_drop_in_reset() -> None:
    jig = _driver("driver")
    report = _run(jig, boards.DRIVER, "program")
    drops = [entry[3] for entry in report.entries if str(entry[1]).startswith("VBUS - VM, ")]
    assert len(drops) == 2 and drops[0] == drops[1] == pytest.approx(0.39)
    assert limits.IDENTIFY_AFTER_RESET_MS >= 100

def test_the_reset_status_of_a_past_reset_is_cleared_on_read() -> None:
    chip = jig_sim.Chip(jig_sim.Faults())
    for _ in range(2):
        chip.receive_break()
    for value in (0x55, 0x8B, 0x55, 0x8B, 0x55, 0x88):
        chip.receive(value)
    first, second, request = chip.responses
    assert first & 0x20 and not second & 0x20 and not request & 0x01


_VIL_V = 0.8
_VIH_V = 2.0
_OPEN_CONTACT_F = 200e-12


def _is_below(node: jig_sim_rc.Node, corner: jig_sim_rc.Corner, seconds: float, start_v: float) -> bool:
    return not node.rise_is_high(corner.model_copy(update={"threshold_v": _VIL_V}), seconds, start_v)


def _is_above(node: jig_sim_rc.Node, corner: jig_sim_rc.Corner, seconds: float, start_v: float) -> bool:
    return node.rise_is_high(corner.model_copy(update={"threshold_v": _VIH_V}), seconds, start_v)


@pytest.mark.parametrize("corner", _CORNERS)
def test_read_times_give_certain_levels(corner: jig_sim_rc.Corner) -> None:
    """The times of limits.py against the circuits, with the chip in reset and the data sheet input levels."""
    controller, driver = _controller(), _driver()
    for jig in (controller, driver):
        jig.corner, jig.powered, jig.chip.reset_held = corner, True, True
    empty = jig_sim_rc.Node(capacitance_f=_OPEN_CONTACT_F)
    early_times = (limits.IDENTIFY_RISE_EARLY_US * 1e-6, limits.IDENTIFY_RISE_EARLY_MAX_US * 1e-6)
    assert early_times[0] <= early_times[1]
    late = limits.IDENTIFY_RISE_LATE_MS * 1e-3
    button_s = limits.IDENTIFY_BUTTON_DISCHARGE_MS * 1e-3
    settle_s = limits.IDENTIFY_CHARGER_SETTLE_MS * 1e-3

    button, charger = controller.button_node(), controller.charger_node()
    button_start = button.volts_after_discharge(button_s, True)
    charger_start = charger.volts_after_discharge(settle_s, False)
    for early in early_times:
        assert _is_below(button, corner, early, button_start)
        assert _is_below(charger, corner, early, charger_start)
    assert _is_above(button, corner, late, button_start)

    for node, driven_low, seconds in ((driver.button_node(), True, button_s), (driver.charger_node(), False, settle_s),
                                      (empty, True, button_s), (empty, False, settle_s)):
        start = node.volts_after_discharge(seconds, driven_low)
        for when in (*early_times, late):
            assert _is_above(node, corner, when, 0.0 if node is empty else min(start, _VIL_V))


@pytest.mark.parametrize("corner", _CORNERS)
def test_recovery_time_of_nfault_gives_certain_levels(corner: jig_sim_rc.Corner) -> None:
    controller, driver = _controller(), _driver()
    for jig in (controller, driver):
        jig.corner, jig.powered, jig.chip.reset_held = corner, True, True
    assert limits.NFAULT_RECOVERY_US < limits.NFAULT_RECOVERY_MAX_US
    for microseconds in (limits.NFAULT_RECOVERY_US, limits.NFAULT_RECOVERY_MAX_US):
        low = corner.model_copy(update={"threshold_v": _VIL_V})
        high = corner.model_copy(update={"threshold_v": _VIH_V})
        assert driver.button_node().released_is_high(high, microseconds * 1e-6)
        assert not controller.button_node().released_is_high(low, microseconds * 1e-6)
        assert not jig_sim_rc.Node(capacitance_f=_OPEN_CONTACT_F).released_is_high(low, microseconds * 1e-6)
