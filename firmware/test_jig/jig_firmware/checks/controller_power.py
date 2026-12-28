"""
Controller board: power cycle and start-up, up to the fault it must report because no driver board answers. Also the
waiting and bus level helpers that the other controller checks use.
"""

from jig_firmware import controller_debug, limits, pins
from jig_firmware.checks import supplies

TYPE_CHECKING = False
if TYPE_CHECKING:
    import collections.abc

    from jig_firmware import interfaces, report as report_module  # pyright: ignore[reportMissingModuleSource]

STATE_WAKE = 1
"""State numbers of the debug output."""
STATE_IDLE = 2
"""The rail is off and the box waits for a press."""
STATE_DRAW = 3
"""The selection animation."""
STATE_SHOW = 4
"""The picked slots are lit."""

_MILLIAMPS = 1000
_RESET_POWER_ON = 1


def check_start(jig: "interfaces.Jig", report: "report_module.Report") -> "controller_debug.Monitor":
    """Switch off and on with the debug capture running; returns the monitor of the debug output."""
    report.heading("Power cycle and start-up")
    jig.power_off()
    report.check("3V3 discharges", supplies.wait_until_discharged(jig, limits.CTRL_DISCHARGE_TIMEOUT_MS))
    level = wait_voltage(jig, pins.CONTROLLER_RAIL, is_off, limits.CTRL_RAIL_OFF_TIMEOUT_MS)
    report.check("Rail discharges", is_off(level), "{:.2f} V".format(level))

    jig.power_on(capture_debug=True)
    monitor = controller_debug.Monitor(jig)
    _check_boot_lines(report, monitor)
    _check_first_readings(report, monitor)
    _check_rail_on(jig, report)

    report.measure("3V3 with the rail on", jig.read_voltage("3V3"), limits.RAIL_3V3_V[0], limits.RAIL_3V3_V[1])
    vin_ldo = jig.read_voltage(pins.CONTROLLER_VIN_LDO)
    report.measure("VIN_LDO", vin_ldo, limits.CTRL_VIN_LDO_MIN_V, None)
    report.measure("VBUS - VIN_LDO", jig.read_voltage(pins.VBUS_SIGNAL) - vin_ldo, limits.CTRL_VIN_LDO_DROP_V[0],
                   limits.CTRL_VIN_LDO_DROP_V[1])
    measure_current(jig, report, "Supply current awake", limits.CTRL_CURRENT_WAKE_A)
    check_status_on(jig, report, "STATUS on with no driver board")
    # The firmware releases the bus only once the rail is up, which STATUS need not show.
    wait_bus_high(jig, limits.CTRL_STATUS_ON_TIMEOUT_MS)
    sda_high, scl_high = count_bus_high(jig)
    detail = "SDA high {}, SCL high {} of {}".format(sda_high, scl_high, limits.CTRL_BUS_READS)
    report.check("Bus idles high", min(sda_high, scl_high) >= limits.CTRL_BUS_HIGH_MIN, detail)
    return monitor


def wait_voltage(jig: "interfaces.Jig", signal: str, wanted: "collections.abc.Callable[[float], bool]",
                 timeout_ms: int) -> float:
    """
    Poll a signal until ``wanted`` is true of its voltage, or the time is up; returns the last voltage. The supply
    current is watched meanwhile.
    """
    started = jig.ticks_ms()
    while True:
        jig.check_current()
        level = jig.read_voltage(signal)
        if wanted(level) or jig.ticks_diff(jig.ticks_ms(), started) >= timeout_ms:
            return level
        jig.sleep_ms(limits.POLL_MS)


def is_off(level: float) -> bool:
    """The switched rail counts as off."""
    return level <= limits.CTRL_RAIL_OFF_MAX_V


def is_high(level: float) -> bool:
    """A logic high."""
    return level >= limits.LOGIC_HIGH_MIN_V


def is_low(level: float) -> bool:
    """A logic low."""
    return level <= limits.LOGIC_LOW_MAX_V


def wait_bus_high(jig: "interfaces.Jig", timeout_ms: int) -> None:
    """Wait until SDA and SCL both read high, or the time is up."""
    started = jig.ticks_ms()
    while jig.read_bus_lines() != (True, True) and jig.ticks_diff(jig.ticks_ms(), started) < timeout_ms:
        jig.check_current()
        jig.sleep_ms(limits.CTRL_BUS_READ_GAP_MS)


def count_bus_high(jig: "interfaces.Jig") -> tuple[int, int]:
    """Read SDA and SCL ``CTRL_BUS_READS`` times; returns how often each was high."""
    sda_high = 0
    scl_high = 0
    for _ in range(limits.CTRL_BUS_READS):
        sda, scl = jig.read_bus_lines()
        sda_high += sda
        scl_high += scl
        jig.sleep_ms(limits.CTRL_BUS_READ_GAP_MS)
    return sda_high, scl_high


def measure_current(jig: "interfaces.Jig", report: "report_module.Report", name: str,
                    current_limits: tuple[float, float]) -> None:
    """Check the supply current, shown in mA."""
    report.measure(name, jig.supply_current() * _MILLIAMPS, current_limits[0] * _MILLIAMPS,
                   current_limits[1] * _MILLIAMPS, unit="mA")


def check_status_on(jig: "interfaces.Jig", report: "report_module.Report", name: str) -> None:
    """The firmware turns STATUS on when no driver board answers."""
    level = wait_voltage(jig, "STATUS", is_high, limits.CTRL_STATUS_ON_TIMEOUT_MS)
    report.measure(name, level, limits.LOGIC_HIGH_MIN_V, None)


###### PRIVATE #######

def _check_boot_lines(report: "report_module.Report", monitor: "controller_debug.Monitor") -> None:
    boot = monitor.wait_for(controller_debug.BOOT, limits.CTRL_BOOT_LINE_TIMEOUT_MS)
    state = monitor.wait_for(controller_debug.STATE, limits.CTRL_BOOT_LINE_TIMEOUT_MS)
    report.check("Debug boot line", boot is not None, "" if boot is not None else "nothing received on P2")
    report.check("Reset cause is power-on", boot is not None and boot.third == _RESET_POWER_ON,
                 "R={}".format(boot.third) if boot is not None else "no boot line")
    if boot is not None:
        report.info("Firmware version", str(boot.first))
        report.info("Slots in use", str(boot.second))
        report.info("Reset flags", str(boot.third))
    detail = "no state line" if state is None else "S={} N={}".format(state.first, state.second)
    report.check("Starts in WAKE", state is not None and state.first == STATE_WAKE, detail)


def _check_first_readings(report: "report_module.Report", monitor: "controller_debug.Monitor") -> None:
    """The readings the firmware sends at its start, when nothing is connected to the battery and charger inputs."""
    first = None
    for line in monitor.lines:
        if line.kind == controller_debug.BATTERY:
            first = line
            break
    for name, key, value, maximum in (
            ("No battery seen", "V", None if first is None else first.first, limits.CTRL_NO_BATTERY_READING_MAX),
            ("No charger seen", "U", None if first is None else first.second, limits.CTRL_NO_CHARGER_READING_MAX)):
        detail = "no V= line" if value is None else "{}={} (at most {})".format(key, value, maximum)
        report.check(name, value is not None and value <= maximum, detail)


def _check_rail_on(jig: "interfaces.Jig", report: "report_module.Report") -> None:
    level = wait_voltage(jig, pins.CONTROLLER_SW_EN, lambda volts: volts >= limits.NSLEEP_MIN_V,
                         limits.CTRL_SW_EN_TIMEOUT_MS)
    report.measure("SW_EN high", level, limits.NSLEEP_MIN_V, None)

    started = jig.ticks_ms()
    while True:
        jig.check_current()
        drop = jig.read_voltage(pins.VBUS_SIGNAL) - jig.read_voltage(pins.CONTROLLER_RAIL)
        if drop <= limits.CTRL_RAIL_DROP_MAX_V \
                or jig.ticks_diff(jig.ticks_ms(), started) >= limits.CTRL_RAIL_UP_TIMEOUT_MS:
            break
        jig.sleep_ms(limits.POLL_MS)
    report.measure("Rail on: VBUS - rail", drop, None, limits.CTRL_RAIL_DROP_MAX_V)
