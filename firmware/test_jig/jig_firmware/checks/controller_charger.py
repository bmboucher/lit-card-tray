"""
Controller board: the charger sense input, driven by the jig while the board is asleep. The firmware samples it every
0.5 s and takes a change after two samples in a row, and then sends a line with its readings. It also sends such a line
at every 16th sample, which can arrive at any moment, so only lines received after the jig changed the input are
looked at, and only for a reading on the new side.
"""

from jig_firmware import controller_debug, limits
from jig_firmware.checks import controller_power

TYPE_CHECKING = False
if TYPE_CHECKING:
    from jig_firmware import interfaces, report as report_module  # pyright: ignore[reportMissingModuleSource]

_PRESENT = "Charger seen"
_REMOVED = "Charger gone"


def check_charger(jig: "interfaces.Jig", report: "report_module.Report",
                  monitor: "controller_debug.Monitor") -> None:
    """A charger is applied and removed: the reading follows, and nothing else changes."""
    report.heading("Charger input")
    monitor.poll()
    mark = len(monitor.lines)
    if not monitor.count(controller_debug.BOOT):
        # The board was switched off and on since it was identified; only its boot line says what it is now.
        for name in (_PRESENT, _REMOVED):
            report.check(name, False, "no boot line since the power cycle, so GP2 is not driven")
        return
    jig.mark_controller()
    try:
        _apply_and_remove(jig, report, monitor)
    finally:
        jig.set_charger(False)

    states = [line for line in monitor.lines_since(mark) if line.kind == controller_debug.STATE]
    report.check("Charger changes no state", not states, " ".join("S={}".format(line.first) for line in states))
    controller_power.measure_current(jig, report, "Supply current after the charger", limits.CTRL_CURRENT_IDLE_A)


###### PRIVATE #######

def _apply_and_remove(jig: "interfaces.Jig", report: "report_module.Report",
                      monitor: "controller_debug.Monitor") -> None:
    earlier = [line.second for line in monitor.lines if line.kind == controller_debug.BATTERY]
    low, high = limits.CTRL_CHARGER_READING
    readings = _readings_after(jig, monitor, True)
    seen = [reading for reading in readings if low <= reading <= high]
    # A reading that was high before the jig drove it says nothing about this input.
    already = bool(earlier) and earlier[-1] > limits.CTRL_NO_CHARGER_READING_MAX
    if already:
        report.check(_PRESENT, False, "U={} before the jig applied it".format(earlier[-1]))
    else:
        report.check(_PRESENT, bool(seen), _detail(seen, readings, low, high))
    if already or not seen:
        report.note("Removal not checked: the charger was not seen to appear.")
        return

    readings = _readings_after(jig, monitor, False)
    gone = [reading for reading in readings if reading <= limits.CTRL_NO_CHARGER_READING_MAX]
    report.check(_REMOVED, bool(gone), _detail(gone, readings, 0, limits.CTRL_NO_CHARGER_READING_MAX))


def _readings_after(jig: "interfaces.Jig", monitor: "controller_debug.Monitor", present: bool) -> "list[int]":
    """
    Drive the input and listen for the whole wait, so that the firmware has taken both samples even when the first
    line came after one; returns the charger readings of the lines received meanwhile.
    """
    monitor.poll()
    mark = len(monitor.lines)
    jig.set_charger(present)
    started = jig.ticks_ms()
    while jig.ticks_diff(jig.ticks_ms(), started) < limits.CTRL_CHARGER_WAIT_MS:
        jig.check_current()
        monitor.poll()
        jig.sleep_ms(limits.CTRL_DEBUG_POLL_MS)
    monitor.poll()
    return [line.second for line in monitor.lines_since(mark) if line.kind == controller_debug.BATTERY]


def _detail(matching: "list[int]", readings: "list[int]", low: int, high: int) -> str:
    if matching:
        return "U={} (from {} to {})".format(matching[-1], low, high)
    if readings:
        return "U={}, expected {} to {}".format(readings[-1], low, high)
    return "no V= line"
