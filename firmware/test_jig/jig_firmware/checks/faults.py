"""The nFAULT line and the status signal that mirrors it."""

from jig_firmware import limits

TYPE_CHECKING = False
if TYPE_CHECKING:
    from jig_firmware import interfaces, report as report_module  # pyright: ignore[reportMissingModuleSource]


def check_fault_line(jig: "interfaces.Jig", report: "report_module.Report") -> None:
    """Pull nFAULT low and see the firmware turn STATUS on, then off again."""
    report.heading("Fault line")
    jig.release_nfault()
    check_nfault_high(jig, report, "NFAULT high when released")
    report.measure("STATUS off without fault", jig.read_voltage("STATUS"), None, limits.LOGIC_LOW_MAX_V)
    try:
        jig.pull_nfault_low()
        report.measure("STATUS on with NFAULT low", _status_after_pull(jig), limits.LOGIC_HIGH_MIN_V, None)
    finally:
        jig.release_nfault()
    jig.sleep_ms(limits.FAULT_SETTLE_MS)
    check_nfault_high(jig, report, "NFAULT high after release")
    report.measure("STATUS off after release", jig.read_voltage("STATUS"), None, limits.LOGIC_LOW_MAX_V)


def check_nfault_high(jig: "interfaces.Jig", report: "report_module.Report", name: str) -> None:
    """No driver reports a fault."""
    high = jig.read_nfault()
    report.check(name, high, "" if high else "NFAULT is low")


###### PRIVATE #######

def _status_after_pull(jig: "interfaces.Jig") -> float:
    """STATUS voltage as soon as it is high, or after the response time."""
    jig.read_voltage("STATUS")
    started = jig.ticks_ms()
    while True:
        level = jig.read_voltage("STATUS")
        if level > limits.LOGIC_HIGH_MIN_V or jig.ticks_diff(jig.ticks_ms(), started) >= limits.FAULT_RESPONSE_MS:
            return level
        jig.sleep_ms(limits.STATUS_POLL_MS)
