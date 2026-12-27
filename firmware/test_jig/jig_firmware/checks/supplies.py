"""Checks of the supply switch, the supply voltages and the supply current."""

from jig_firmware import boards, checks, limits, pins

TYPE_CHECKING = False
if TYPE_CHECKING:
    from jig_firmware import interfaces, report as report_module  # pyright: ignore[reportMissingModuleSource]

_SEATING_HINT = "board not seated or missing?"
_SJ4_HINT = "solder jumper SJ4 closed?"
_MILLIAMPS = 1000


def check_switch_off(jig: "interfaces.Jig", report: "report_module.Report") -> None:
    """With PWR_EN low the board must be unpowered. Aborts otherwise: driving its pins would be unsafe."""
    report.heading("Power switch off")
    started = jig.ticks_ms()
    while True:
        vsw = jig.read_voltage("V_SW")
        vbus = jig.read_voltage(pins.VBUS_SIGNAL)
        off = vsw < limits.OFF_VOLTAGE_MAX_V and vbus < limits.OFF_VOLTAGE_MAX_V
        if off or jig.ticks_diff(jig.ticks_ms(), started) >= limits.DISCHARGE_TIMEOUT_MS:
            break
        jig.sleep_ms(limits.POLL_MS)
    report.measure("V_SW switched off", vsw, None, limits.OFF_VOLTAGE_MAX_V)
    report.measure("VBUS switched off", vbus, None, limits.OFF_VOLTAGE_MAX_V)
    if not off:
        raise checks.Abort("the board is powered with the switch off (Q1 shorted, or powered through J1/J2)")


def check_before_programming(jig: "interfaces.Jig", report: "report_module.Report",
                             board: str = boards.DRIVER) -> float:
    """
    Supplies of the board as delivered. Aborts if it must not be programmed; returns V_SW. The controller board has no
    diode between VBUS and VM (there VM is its switched rail), and its own current limits.
    """
    report.heading("Supplies")
    jig.sleep_ms(limits.SUPPLY_SETTLE_MS)
    driver = board == boards.DRIVER
    vsw, good = _measure_supplies(jig, report, limits.CURRENT_ASLEEP_A if driver else limits.CTRL_CURRENT_START_A,
                                  diode=driver)
    if not good:
        raise checks.Abort("VBUS, 3V3 or supply current is wrong; the board is not programmed")
    return vsw


def check_with_drivers_awake(jig: "interfaces.Jig", report: "report_module.Report") -> None:
    """Supplies again with the firmware running, plus nSLEEP and the two internal supplies of each driver."""
    report.heading("Supplies with the drivers awake")
    jig.sleep_ms(limits.SUPPLY_SETTLE_MS)
    _measure_supplies(jig, report, limits.CURRENT_AWAKE_A)
    report.measure("NSLEEP", jig.read_voltage("NSLEEP"), limits.NSLEEP_MIN_V, None)
    vm = jig.read_voltage("VM")
    for driver in pins.DRIVER_NAMES:
        report.measure(driver + " VINT", jig.read_voltage("VINT_" + driver), limits.VINT_V[0], limits.VINT_V[1])
        report.measure(driver + " VCP", jig.read_voltage("VCP_" + driver), vm + limits.VCP_ABOVE_VM_MIN_V,
                       limits.VCP_MAX_V)


def wait_until_discharged(jig: "interfaces.Jig", timeout_ms: int = limits.DISCHARGE_TIMEOUT_MS) -> bool:
    """With the board switched off, wait for its 3.3 V to fall; False on timeout."""
    started = jig.ticks_ms()
    while jig.read_voltage("3V3") >= limits.DISCHARGED_3V3_MAX_V:
        if jig.ticks_diff(jig.ticks_ms(), started) >= timeout_ms:
            return False
        jig.sleep_ms(limits.POLL_MS)
    return True


###### PRIVATE #######

def _measure_supplies(jig: "interfaces.Jig", report: "report_module.Report",
                      current_limits: tuple[float, float], diode: bool = True) -> tuple[float, bool]:
    """Returns V_SW, and whether VBUS, 3V3 and the current are all good."""
    vsw = jig.read_voltage("V_SW")
    vbus = jig.read_voltage(pins.VBUS_SIGNAL)
    rail = jig.read_voltage("3V3")
    vm = jig.read_voltage("VM") if diode else 0.0
    current = jig.supply_current()
    vbus_good = vbus >= limits.VBUS_MIN_V
    absent = vbus_good and (rail < limits.DISCHARGED_3V3_MAX_V or current < current_limits[0])
    hint = _SEATING_HINT if absent else ""

    report.measure("V_SW", vsw, limits.VSW_V[0], limits.VSW_V[1])
    report.measure("VBUS", vbus, limits.VBUS_MIN_V, None)
    rail_good = report.measure("3V3", rail, limits.RAIL_3V3_V[0], limits.RAIL_3V3_V[1], hint=hint)
    if diode:
        drop = vbus - vm
        report.measure("VBUS - VM (diode D1)", drop, limits.VM_DROP_V[0], limits.VM_DROP_V[1],
                       hint=_SJ4_HINT if drop < limits.VM_DROP_V[0] else "")
    current_good = report.measure("Supply current", current * _MILLIAMPS, current_limits[0] * _MILLIAMPS,
                                  current_limits[1] * _MILLIAMPS, unit="mA", hint=hint)
    return vsw, vbus_good and rail_good and current_good
