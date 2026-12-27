"""
Order of one run, what stops it, and the guarantee that the board is switched off at its end. Nothing is programmed
or tested before the board on the jig has been identified as the selected kind.
"""

from jig_firmware import boards, checks, image as image_module
from jig_firmware.checks import (controller_bus, controller_charger, controller_inputs, controller_power, faults,
                                 identify, outputs, programming, registers, startup, supplies)

TYPE_CHECKING = False
if TYPE_CHECKING:
    from jig_firmware import driver_client, interfaces, report as report_module  # pyright: ignore[reportMissingModuleSource]

PROGRAM = "program"
"""Action: identify and program, no test."""
TEST = "test"
"""Action: identify and test what is on the board."""
BOTH = "both"
"""Action: identify, program and test."""
ACTIONS = (BOTH, PROGRAM, TEST)
"""Every action of a run."""


def run(jig: "interfaces.Jig", report: "report_module.Report", board: str, action: str,
        image: "interfaces.ImageLoader") -> None:
    """
    Program and test the board of kind ``board``, as ``action`` says. ``image`` is called, before the board is
    powered, only for an action that programs. Never raises for a test failure or a fault; the result is in the
    report.
    """
    jig.set_leds(True, True)
    try:
        _run_steps(jig, report, board, action, image)
    except checks.Abort as abort:
        jig.power_off()
        report.abort(str(abort))
    except checks.OverCurrentError as error:
        jig.power_off()
        report.check("Supply current", False, str(error))
        report.abort("over-current; the board was switched off")
    except Exception as error:
        jig.power_off()
        report.abort("{}: {}".format(type(error).__name__, error))
    finally:
        jig.power_off()
        report.note("")
        report.note(report.summary())
        passed = report.result() == "PASS"
        jig.set_leds(passed, not passed)


###### PRIVATE #######

def _run_steps(jig: "interfaces.Jig", report: "report_module.Report", board: str, action: str,
               image: "interfaces.ImageLoader") -> None:
    if board not in boards.KINDS:
        raise checks.Abort("no board is selected")
    if action not in ACTIONS:
        raise checks.Abort("unknown action: {}".format(action))
    loaded = None if action == TEST else _load_image(report, board, image)

    # Unpowered, then powered, identified and programmed.
    supplies.check_switch_off(jig, report)
    switched_on = jig.ticks_ms()
    jig.power_on()
    vsw = supplies.check_before_programming(jig, report, board)
    jig.check_current()
    identify.check_board(jig, report, board, switched_on)
    if loaded is not None:
        jig.check_current()
        programming.program(jig, report, loaded)
    if action == PROGRAM:
        return

    if board == boards.DRIVER:
        _test_driver(jig, report, vsw)
    else:
        _test_controller(jig, report)


def _load_image(report: "report_module.Report", board: str,
                image: "interfaces.ImageLoader") -> "image_module.Image":
    try:
        loaded = image()
    except image_module.ImageError as error:
        report.check("Flash image", False, str(error))
        raise checks.Abort("no usable flash image")
    # The loader checks the marker too; an image of the other kind must not get past here by any path.
    reason = image_module.problem(loaded.data, board)
    if reason:
        report.check("Flash image", False, reason)
        raise checks.Abort("no usable flash image")
    report.note("Image: {} bytes, CRC32 {:08X}".format(len(loaded.data), loaded.crc32))
    return loaded


def _test_driver(jig: "interfaces.Jig", report: "report_module.Report", vsw: float) -> None:
    # Restart with the new firmware.
    jig.check_current()
    startup.power_cycle_and_check_pulse(jig, report, vsw)
    jig.check_current()
    supplies.check_with_drivers_awake(jig, report)

    jig.check_current()
    client = registers.check_address(jig, report)
    if client is not None:
        jig.check_current()
        registers.check_registers(report, client)
    jig.check_current()
    faults.check_fault_line(jig, report)
    jig.check_current()
    outputs.check_frame_signal(jig, report)
    jig.check_current()
    outputs.check_dark(jig, report)
    if client is None:
        report.note("Register and slot checks skipped: nothing answers on I2C.")
        return
    _run_lit_checks(jig, report, client)


def _run_lit_checks(jig: "interfaces.Jig", report: "report_module.Report",
                    client: "driver_client.DriverClient") -> None:
    jig.check_current()
    faults.check_nfault_high(jig, report, "NFAULT high before slots")
    outputs.check_slots(jig, report, client)
    jig.check_current()
    outputs.check_brightness(jig, report, client)
    jig.check_current()
    outputs.check_all_on(jig, report, client)
    faults.check_nfault_high(jig, report, "NFAULT high after slots")
    try:
        client.fill(0)
    except OSError as error:
        report.check("Registers cleared at the end", False, "I2C error: {}".format(error))


def _test_controller(jig: "interfaces.Jig", report: "report_module.Report") -> None:
    jig.check_current()
    monitor = controller_power.check_start(jig, report)
    jig.check_current()
    controller_inputs.check_short_press(jig, report, monitor)
    jig.check_current()
    controller_inputs.check_asleep(jig, report, monitor)
    jig.check_current()
    controller_charger.check_charger(jig, report, monitor)
    jig.check_current()
    controller_inputs.check_long_press(jig, report, monitor)
    jig.check_current()
    controller_bus.check_frames(jig, report, monitor)
    jig.check_current()
    controller_inputs.check_end(jig, report, monitor)
