"""Order of one test run, what stops it, and the guarantee that the board is switched off at its end."""

from jig_firmware import checks, image as image_module
from jig_firmware.checks import faults, outputs, programming, registers, startup, supplies

TYPE_CHECKING = False
if TYPE_CHECKING:
    from jig_firmware import driver_client, interfaces, report as report_module  # pyright: ignore[reportMissingModuleSource]


def run(jig: "interfaces.Jig", report: "report_module.Report", image_path: str = image_module.FILE_NAME) -> None:
    """Program and test the board. Never raises for a test failure or a fault; the result is in the report."""
    jig.set_leds(True, True)
    try:
        _run_steps(jig, report, image_path)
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

def _run_steps(jig: "interfaces.Jig", report: "report_module.Report", image_path: str) -> None:
    try:
        image = image_module.load(image_path)
    except image_module.ImageError as error:
        report.check("Flash image", False, str(error))
        raise checks.Abort("no usable flash image")
    report.note("Image: {} bytes, CRC32 {:08X}".format(len(image.data), image.crc32))

    # Unpowered, then powered and programmed.
    supplies.check_switch_off(jig, report)
    jig.power_on()
    vsw = supplies.check_before_programming(jig, report)
    jig.check_current()
    programming.program(jig, report, image)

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
