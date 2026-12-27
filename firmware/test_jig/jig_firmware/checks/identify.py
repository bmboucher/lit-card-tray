"""
Identification of the board on the jig from features that do not depend on what is programmed into it. It runs before
anything is written, and anything that is not clearly the selected board is refused.

The evidence: whether the eight line pins can be driven by BIAS (driver outputs) or are all low (ground pads of the
controller); whether GP15 returns high quickly after being pulled low (R2 of the driver board, against the slow or
absent pull-up with C11 of the controller); whether VBUS - VM is a steady diode drop (D1 of the driver board); and
whether the three address pads are at ground.
"""

from jig_firmware import boards, checks, limits, pins

TYPE_CHECKING = False
if TYPE_CHECKING:
    from jig_firmware import interfaces, report as report_module  # pyright: ignore[reportMissingModuleSource]

_ADDRESS_SIGNALS = ("ADDR0", "ADDR1", "ADDR2")
_ALL_LINES = 0xFF


class Evidence:
    """What was measured on the powered board."""

    def __init__(self, lines_low: int, lines_high: "tuple[int, ...]", pullup_fast: "bool | None",
                 drops: "tuple[float, float]", address_volts: "tuple[float, ...]") -> None:
        self.lines_low = lines_low
        """The eight lines with BIAS low, bit 0 for L0 (see ``pins.LINE_NAMES``)."""
        self.lines_high = lines_high
        """The same with BIAS high, one value per read."""
        self.pullup_fast = pullup_fast
        """GP15 was high shortly after its release; None when it could not be read in time."""
        self.drops = drops
        """VBUS - VM, twice, ``IDENTIFY_DROP_INTERVAL_MS`` apart."""
        self.address_volts = address_volts
        """Pads P11 to P13, each read after the multiplexer capacitor was charged."""


def check_board(jig: "interfaces.Jig", report: "report_module.Report", selected: str, switched_on_ms: int) -> None:
    """
    Identify the powered board and compare it with the selection. Raises ``checks.Abort`` unless it is the selected
    board. ``switched_on_ms`` is the tick count at which the board was switched on.
    """
    report.heading("Board identification")
    since = jig.ticks_diff(jig.ticks_ms(), switched_on_ms)
    if since < limits.IDENTIFY_AFTER_POWER_ON_MS:
        jig.sleep_ms(limits.IDENTIFY_AFTER_POWER_ON_MS - since)
    evidence = gather(jig)
    jig.check_current()

    _report_evidence(report, evidence)
    found = classify(evidence)
    name = "Board is a {} board".format(selected)
    if found == selected:
        if found == boards.CONTROLLER:
            jig.mark_controller()
        report.check(name, True)
        return
    if found == boards.UNKNOWN:
        detail = _likely_fault(evidence)
        report.check(name, False, "not identified: " + detail)
        raise checks.Abort("the board could not be identified ({}); nothing was written".format(detail))
    report.check(name, False, "this is a {} board".format(found))
    raise checks.Abort("this is a {} board but the {} board is selected; nothing was written".format(found, selected))


def gather(jig: "interfaces.Jig") -> Evidence:
    """Measure the evidence. Drives BIAS through 10 kohm and pulls GP15 low through 1 kohm, nothing else."""
    try:
        jig.set_bias(False)
        jig.sleep_ms(limits.IDENTIFY_BIAS_SETTLE_MS)
        lines_low = jig.read_lines()
        jig.set_bias(True)
        jig.sleep_ms(limits.IDENTIFY_BIAS_SETTLE_MS)
        reads: list[int] = []
        for _ in range(limits.IDENTIFY_LINE_READS):
            reads.append(jig.read_lines())
            jig.sleep_ms(limits.IDENTIFY_LINE_READ_GAP_MS)
    finally:
        jig.release_bias()

    pullup_fast = jig.nfault_recovers()
    first_drop = _supply_drop(jig)
    jig.sleep_ms(limits.IDENTIFY_DROP_INTERVAL_MS)
    second_drop = _supply_drop(jig)

    address_volts: list[float] = []
    for signal in _ADDRESS_SIGNALS:
        # Charge the capacitor of the multiplexer output first, so that an open pad does not read 0 V.
        jig.read_voltage("3V3")
        address_volts.append(jig.read_voltage(signal))
    return Evidence(lines_low, tuple(reads), pullup_fast, (first_drop, second_drop), tuple(address_volts))


def classify(evidence: Evidence) -> str:
    """``boards.DRIVER``, ``boards.CONTROLLER``, or ``boards.UNKNOWN`` when the evidence does not fit either."""
    diode = _is_diode(evidence.drops)
    if evidence.pullup_fast is True and diode and all(read != 0 for read in evidence.lines_high):
        return boards.DRIVER
    if (evidence.pullup_fast is False and not diode and evidence.lines_low == 0
            and all(read == 0 for read in evidence.lines_high)
            and all(volts < limits.ADDRESS_GROUNDED_MAX_V for volts in evidence.address_volts)):
        return boards.CONTROLLER
    return boards.UNKNOWN


###### PRIVATE #######

def _supply_drop(jig: "interfaces.Jig") -> float:
    return jig.read_voltage(pins.VBUS_SIGNAL) - jig.read_voltage("VM")


def _is_diode(drops: "tuple[float, float]") -> bool:
    low, high = limits.VM_DROP_V
    return all(low <= drop <= high for drop in drops) and abs(drops[0] - drops[1]) <= limits.IDENTIFY_DROP_STABLE_V


def _report_evidence(report: "report_module.Report", evidence: Evidence) -> None:
    report.info("Lines with BIAS low", "0x{:02X}".format(evidence.lines_low))
    report.info("Lines with BIAS high", " ".join("0x{:02X}".format(read) for read in evidence.lines_high))
    pullup = {True: "high", False: "low", None: "not read in time"}[evidence.pullup_fast]
    report.info("GP15 after release", pullup)
    report.info("VBUS - VM, first", evidence.drops[0], "V")
    report.info("VBUS - VM, second", evidence.drops[1], "V")
    for number, volts in enumerate(evidence.address_volts):
        report.info("Pad P{}".format(11 + number), volts, "V")


def _likely_fault(evidence: Evidence) -> str:
    """Which pin or part to look at, for evidence that fits neither board."""
    diode = _is_diode(evidence.drops)
    lines_high = any(evidence.lines_high)
    if evidence.pullup_fast is None:
        return "GP15 could not be read in time"
    if evidence.pullup_fast:
        if not diode:
            return "fast pull-up on P9 but no steady diode drop: P10 not touching, D1 open or SJ4 closed?"
        if _ALL_LINES not in evidence.lines_high:
            return "driver supply, but P22 to P29 stay low: BIAS or the outputs?"
        return "the reads of P22 to P29 do not agree"
    if diode:
        return "diode drop but no fast pull-up: P9 not touching, R2 missing or nFAULT stuck low?"
    if lines_high:
        return "no pull-up, no diode drop, lines not at ground: P22 to P29 not touching?"
    if evidence.lines_low:
        return "lines high with BIAS low"
    return "lines at ground but P11 to P13 are not: not touching?"
