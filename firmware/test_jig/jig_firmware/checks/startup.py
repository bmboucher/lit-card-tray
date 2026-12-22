"""Power cycle after programming, and the start-up pulse of the STATUS signal."""

from jig_firmware import limits
from jig_firmware.checks import supplies

TYPE_CHECKING = False
if TYPE_CHECKING:
    from jig_firmware import interfaces, report as report_module  # pyright: ignore[reportMissingModuleSource]


def power_cycle_and_check_pulse(jig: "interfaces.Jig", report: "report_module.Report", vsw: float) -> None:
    """Switch the board off and on again and time the STATUS pulse of the new firmware."""
    report.heading("Power cycle and start-up")
    jig.power_off()
    report.check("3V3 discharges", supplies.wait_until_discharged(jig))

    # Select STATUS before switching on: the guard then records it while it watches VBUS.
    jig.read_voltage("STATUS")
    trace = jig.power_on(vsw_reference=vsw)
    width = _pulse_width_ms(jig, trace)
    if width is None:
        report.check("STATUS start-up pulse", False, "no complete high pulse seen")
    else:
        report.measure("STATUS start-up pulse", width, limits.STATUS_PULSE_MS[0], limits.STATUS_PULSE_MS[1], "ms")


###### PRIVATE #######

def _pulse_width_ms(jig: "interfaces.Jig", trace: list[tuple[int, float]]) -> int | None:
    """Time from the first high sample to the first low sample after it, None if either is not seen."""
    last_elapsed = trace[-1][0] if trace else 0
    started = jig.ticks_ms()
    rose_at: int | None = None
    index = 0
    while True:
        if index < len(trace):
            elapsed, level = trace[index]
            index += 1
        else:
            jig.sleep_ms(limits.STATUS_POLL_MS)
            elapsed = last_elapsed + jig.ticks_diff(jig.ticks_ms(), started)
            level = jig.read_voltage("STATUS")
        if rose_at is None and level > limits.LOGIC_HIGH_MIN_V:
            rose_at = elapsed
        elif rose_at is not None and level < limits.LOGIC_LOW_MAX_V:
            return elapsed - rose_at
        if elapsed >= limits.STATUS_PULSE_TIMEOUT_MS:
            return None
