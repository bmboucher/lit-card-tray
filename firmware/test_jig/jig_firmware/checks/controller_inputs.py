"""
Controller board: the two buttons, what it does asleep, and the light input. The buttons are pressed by pulling their
pins low; nothing is reported while one is held or while something timed is being watched, because a report line may
serve an HTTP request.
"""

from jig_firmware import checks, controller_debug, limits, pins
from jig_firmware.checks import controller_power

TYPE_CHECKING = False
if TYPE_CHECKING:
    from jig_firmware import interfaces, report as report_module  # pyright: ignore[reportMissingModuleSource]


def check_short_press(jig: "interfaces.Jig", report: "report_module.Report",
                      monitor: "controller_debug.Monitor") -> None:
    """A short press of button 1 ends the start animation: rail, STATUS and bus go off."""
    report.heading("Button 1, short press")
    monitor.poll()
    if any(line.kind == controller_debug.STATE and line.first == controller_power.STATE_IDLE
           for line in monitor.lines):
        report.check("Reached the button test within the wake time", False, "the board is already in IDLE")
        raise checks.Abort("the button test started too late")
    _press_and_expect_idle(jig, report, monitor, "Short press goes to IDLE")

    started = jig.ticks_ms()
    enable = controller_power.wait_voltage(jig, pins.CONTROLLER_SW_EN, controller_power.is_low,
                                           limits.CTRL_RAIL_OFF_TIMEOUT_MS)
    rail = controller_power.wait_voltage(jig, pins.CONTROLLER_RAIL, controller_power.is_off,
                                         limits.CTRL_RAIL_OFF_TIMEOUT_MS)
    fall_ms = jig.ticks_diff(jig.ticks_ms(), started)
    status = controller_power.wait_voltage(jig, "STATUS", controller_power.is_low, limits.CTRL_BUTTON_REPORT_MS)
    report.measure("SW_EN low", enable, None, limits.LOGIC_LOW_MAX_V)
    report.measure("Rail off", rail, None, limits.CTRL_RAIL_OFF_MAX_V)
    report.info("Rail discharge time", float(fall_ms), "ms")
    report.measure("STATUS off asleep", status, None, limits.LOGIC_LOW_MAX_V)
    sda_high, scl_high = controller_power.count_bus_high(jig)
    report.check("Bus held low with the rail off", sda_high == 0 and scl_high == 0,
                 "SDA high {}, SCL high {} of {}".format(sda_high, scl_high, limits.CTRL_BUS_READS))


def check_asleep(jig: "interfaces.Jig", report: "report_module.Report",
                 monitor: "controller_debug.Monitor") -> None:
    """The supply current asleep, and the sample the firmware takes of the light input."""
    report.heading("Asleep")
    controller_power.measure_current(jig, report, "Supply current asleep", limits.CTRL_CURRENT_IDLE_A)

    lowest, highest = _watch_light(jig)
    # Not inside the loop: reading the current moves the multiplexers, and the sensor pulse is short.
    jig.check_current()
    report.measure("Light input, sensor off", lowest, None, limits.CTRL_LIGHT_OFF_MAX_V)
    report.measure("Light input, sensor powered", highest, limits.CTRL_LIGHT_PULSE_V[0],
                   limits.CTRL_LIGHT_PULSE_V[1])

    line = monitor.wait_for(controller_debug.LIGHT, limits.CTRL_LIGHT_WAIT_MS)
    low, high = limits.CTRL_LIGHT_READING
    good = line is not None and low <= line.first <= high and line.second == 0
    detail = "no reading" if line is None else "L={} D={} (L from {} to {}, D=0)".format(
        line.first, line.second, low, high)
    report.check("Light reading", good, detail)


def check_button2(jig: "interfaces.Jig", report: "report_module.Report",
                  monitor: "controller_debug.Monitor") -> None:
    """Button 2 is reported and does nothing else."""
    report.heading("Button 2")
    monitor.poll()
    mark = len(monitor.lines)
    _press(jig, 2, limits.CTRL_PRESS_SHORT_MS)
    down = monitor.wait_for(controller_debug.BUTTON, limits.CTRL_BUTTON_REPORT_MS, 2, 1)
    up = monitor.wait_for(controller_debug.BUTTON, limits.CTRL_BUTTON_REPORT_MS, 2, 0)
    jig.sleep_ms(limits.CTRL_NO_CHANGE_MS)
    monitor.poll()
    changes = [line for line in monitor.lines_since(mark) if line.kind == controller_debug.STATE]

    report.check("Button 2 press reported", down is not None)
    report.check("Button 2 release reported", up is not None)
    report.check("Button 2 changes nothing", not changes,
                 " ".join("S={}".format(line.first) for line in changes))
    controller_power.measure_current(jig, report, "Supply current after button 2", limits.CTRL_CURRENT_IDLE_A)


def check_long_press(jig: "interfaces.Jig", report: "report_module.Report",
                     monitor: "controller_debug.Monitor") -> None:
    """A long press of button 1 starts a draw while the button is still held."""
    report.heading("Button 1, long press")
    started = jig.ticks_ms()
    try:
        jig.press_button(1)
        draw = monitor.wait_for(controller_debug.STATE, limits.CTRL_PRESS_LONG_MS, controller_power.STATE_DRAW)
        remaining = limits.CTRL_PRESS_LONG_MS - jig.ticks_diff(jig.ticks_ms(), started)
        if remaining > 0:
            jig.sleep_ms(remaining)
    finally:
        jig.release_button(1)

    level = controller_power.wait_voltage(jig, pins.CONTROLLER_RAIL, _rail_is_up, limits.CTRL_RAIL_UP_TIMEOUT_MS)
    status = controller_power.wait_voltage(jig, "STATUS", controller_power.is_high,
                                           limits.CTRL_STATUS_ON_TIMEOUT_MS)
    report.check("Long press starts a draw while held", draw is not None)
    report.measure("Rail up again", level, limits.VBUS_MIN_V - limits.CTRL_RAIL_DROP_MAX_V, None)
    report.measure("STATUS on in the draw", status, limits.LOGIC_HIGH_MIN_V, None)


def check_end(jig: "interfaces.Jig", report: "report_module.Report", monitor: "controller_debug.Monitor") -> None:
    """Back to sleep, and what must be true of the whole test."""
    report.heading("End")
    _press_and_expect_idle(jig, report, monitor, "Short press ends the show")
    rail = controller_power.wait_voltage(jig, pins.CONTROLLER_RAIL, controller_power.is_off,
                                         limits.CTRL_RAIL_OFF_TIMEOUT_MS)
    report.measure("Rail off at the end", rail, None, limits.CTRL_RAIL_OFF_MAX_V)
    boots = monitor.count(controller_debug.BOOT)
    report.check("No restart during the test", boots == 1, "{} boot lines".format(boots))
    report.check("Debug output is clean", monitor.garbage == 0,
                 "" if not monitor.garbage else "{} unreadable lines".format(monitor.garbage))


###### PRIVATE #######

def _rail_is_up(level: float) -> bool:
    return level >= limits.VBUS_MIN_V - limits.CTRL_RAIL_DROP_MAX_V


def _press(jig: "interfaces.Jig", number: int, duration_ms: int) -> None:
    try:
        jig.press_button(number)
        jig.sleep_ms(duration_ms)
    finally:
        jig.release_button(number)


def _press_and_expect_idle(jig: "interfaces.Jig", report: "report_module.Report",
                           monitor: "controller_debug.Monitor", name: str) -> None:
    _press(jig, 1, limits.CTRL_PRESS_SHORT_MS)
    down = monitor.wait_for(controller_debug.BUTTON, limits.CTRL_BUTTON_REPORT_MS, 1, 1)
    up = monitor.wait_for(controller_debug.BUTTON, limits.CTRL_BUTTON_REPORT_MS, 1, 0)
    idle = monitor.wait_for(controller_debug.STATE, limits.CTRL_BUTTON_REPORT_MS, controller_power.STATE_IDLE)
    report.check("Button 1 press reported", down is not None)
    report.check("Button 1 release reported", up is not None)
    report.check(name, idle is not None)


def _watch_light(jig: "interfaces.Jig") -> tuple[float, float]:
    """Lowest and highest voltage of the light input over one sampling period of the firmware."""
    started = jig.ticks_ms()
    lowest = highest = jig.read_voltage(pins.CONTROLLER_LIGHT)
    while jig.ticks_diff(jig.ticks_ms(), started) < limits.CTRL_LIGHT_WAIT_MS:
        jig.sleep_ms(limits.POLL_MS)
        level = jig.read_voltage(pins.CONTROLLER_LIGHT)
        lowest = min(lowest, level)
        highest = max(highest, level)
    return lowest, highest
