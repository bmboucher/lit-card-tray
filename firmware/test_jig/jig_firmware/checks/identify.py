"""
Identification of the board on the jig from features of its circuit. It runs before anything is written, and anything
that is not clearly the selected board is refused.

The microcontroller is held in reset over UPDI meanwhile, so that all its pins float whatever firmware it holds; only
the parts around it are measured. Driver board firmware drives the pins behind P9 and P1 of a controller board low,
which would hide both of them.

Evidence for a driver board: GP15 returns high quickly after being pulled low (R2), VBUS - VM is a steady diode drop
(D1), and the eight line pins are not all low with BIAS high. Evidence for a controller board, all of it positive: P9
is still low shortly after the Pico's pull-up is switched on and high later (C11), P1 is still low shortly after it
(C12), and P15 carries the regulator input, close to VBUS (R1). An open contact is high at once on P9 and P1 and 0 V
on P15, so it never counts for a controller.
"""

from jig_firmware import boards, checks, limits, pins, updi

TYPE_CHECKING = False
if TYPE_CHECKING:
    from jig_firmware import interfaces, report as report_module  # pyright: ignore[reportMissingModuleSource]

_ALL_LINES = 0xFF
_LEVELS = {True: "high", False: "low"}


class Evidence:
    """What was measured on the powered board with its microcontroller held in reset."""

    def __init__(self, lines_low: int, lines_high: "tuple[int, ...]", pullup_fast: "bool | None",
                 button_rise: "tuple[bool, bool] | None", charger_rise: "tuple[bool, bool] | None",
                 drops: "tuple[float, float]", vin_ldo_v: float, vbus_v: float) -> None:
        self.lines_low = lines_low
        """The eight lines with BIAS low, bit 0 for L0 (see ``pins.LINE_NAMES``)."""
        self.lines_high = lines_high
        """The same with BIAS high, one value per read."""
        self.pullup_fast = pullup_fast
        """GP15 was high shortly after its release, without the Pico's pull-up; None when not read in time."""
        self.button_rise = button_rise
        """P9 with the Pico's pull-up, (high after the short time, high after the long time); None when not read."""
        self.charger_rise = charger_rise
        """The same for P1, which is never driven."""
        self.drops = drops
        """VBUS - VM, twice, ``IDENTIFY_DROP_INTERVAL_MS`` apart."""
        self.vin_ldo_v = vin_ldo_v
        """Voltage at P15."""
        self.vbus_v = vbus_v
        """VBUS, read next to ``vin_ldo_v``."""


def check_board(jig: "interfaces.Jig", report: "report_module.Report", selected: str) -> None:
    """
    Identify the powered board and compare it with the selection. Raises ``checks.Abort`` unless it is the selected
    board. The microcontroller is reset and the UPDI line released again before the return.
    """
    report.heading("Board identification")
    name = "Board is a {} board".format(selected)
    try:
        evidence = _gather_in_reset(jig)
    except updi.UpdiError as error:
        detail = "the microcontroller could not be held in reset ({}): P30 or the chip?".format(error)
        report.check(name, False, "not identified: " + detail)
        raise checks.Abort("the board could not be identified ({}); nothing was written".format(detail))
    jig.check_current()

    _report_evidence(report, evidence)
    found = classify(evidence)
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
    """
    Measure the evidence of a board whose microcontroller is held in reset. Drives BIAS through 10 kohm, pulls GP15
    low through 1 kohm and switches on the Pico's pull-ups of GP15 and GP2, nothing else.
    """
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
    button_rise = jig.button_input_rise()
    charger_rise = jig.charger_input_rise()
    first_drop = _supply_drop(jig)
    jig.sleep_ms(limits.IDENTIFY_DROP_INTERVAL_MS)
    second_drop = _supply_drop(jig)
    vin_ldo = jig.read_voltage(pins.CONTROLLER_VIN_LDO)
    vbus = jig.read_voltage(pins.VBUS_SIGNAL)
    return Evidence(lines_low, tuple(reads), pullup_fast, button_rise, charger_rise, (first_drop, second_drop),
                    vin_ldo, vbus)


def classify(evidence: Evidence) -> str:
    """``boards.DRIVER``, ``boards.CONTROLLER``, or ``boards.UNKNOWN`` when the evidence does not fit either."""
    diode = _is_diode(evidence.drops)
    button = _has_button_capacitor(evidence)
    charger = _has_charger_capacitor(evidence)
    if (evidence.pullup_fast is True and diode and all(read != 0 for read in evidence.lines_high)
            and not button and not charger):
        return boards.DRIVER
    if evidence.pullup_fast is False and not diode and button and charger and _has_regulator_input(evidence):
        return boards.CONTROLLER
    return boards.UNKNOWN


###### PRIVATE #######

def _gather_in_reset(jig: "interfaces.Jig") -> Evidence:
    serial = jig.open_updi_serial()
    try:
        programmer = updi.Programmer(serial, jig)
        programmer.connect()
        try:
            programmer.hold_reset()
            jig.sleep_ms(limits.IDENTIFY_AFTER_RESET_MS)
            evidence = gather(jig)
            programmer.check_reset_held()
            return evidence
        finally:
            programmer.leave()
    finally:
        jig.close_updi_serial()


def _supply_drop(jig: "interfaces.Jig") -> float:
    return jig.read_voltage(pins.VBUS_SIGNAL) - jig.read_voltage("VM")


def _is_diode(drops: "tuple[float, float]") -> bool:
    low, high = limits.VM_DROP_V
    return all(low <= drop <= high for drop in drops) and abs(drops[0] - drops[1]) <= limits.IDENTIFY_DROP_STABLE_V


def _has_button_capacitor(evidence: Evidence) -> bool:
    """P9 rose slowly: low, then high."""
    return evidence.button_rise == (False, True)


def _has_charger_capacitor(evidence: Evidence) -> bool:
    """P1 was still low after the short time. Its level later is between the logic levels and is not used."""
    return evidence.charger_rise is not None and not evidence.charger_rise[0]


def _has_regulator_input(evidence: Evidence) -> bool:
    low, high = limits.CTRL_VIN_LDO_DROP_V
    return evidence.vin_ldo_v >= limits.CTRL_VIN_LDO_MIN_V and low <= evidence.vbus_v - evidence.vin_ldo_v <= high


def _report_evidence(report: "report_module.Report", evidence: Evidence) -> None:
    report.info("Lines with BIAS low", "0x{:02X}".format(evidence.lines_low))
    report.info("Lines with BIAS high", " ".join("0x{:02X}".format(read) for read in evidence.lines_high))
    pullup = "not read in time" if evidence.pullup_fast is None else _LEVELS[evidence.pullup_fast]
    report.info("GP15 after release", pullup)
    for name, rise in (("P9 with pull-up", evidence.button_rise), ("P1 with pull-up", evidence.charger_rise)):
        report.info(name, "not read in time" if rise is None else "{}, then {}".format(
            _LEVELS[rise[0]], _LEVELS[rise[1]]))
    report.info("VBUS - VM, first", evidence.drops[0], "V")
    report.info("VBUS - VM, second", evidence.drops[1], "V")
    report.info("Pad P15", evidence.vin_ldo_v, "V")


def _likely_fault(evidence: Evidence) -> str:
    """Which pin or part to look at, for evidence that fits neither board."""
    if evidence.pullup_fast is None or evidence.button_rise is None or evidence.charger_rise is None:
        return "GP15 or GP2 could not be read in time"
    diode = _is_diode(evidence.drops)
    if evidence.pullup_fast:
        if not diode:
            return "fast pull-up on P9 but no steady diode drop: P10 not touching, D1 open or SJ4 closed?"
        if _ALL_LINES not in evidence.lines_high:
            return "driver supply, but P22 to P29 stay low: BIAS or the outputs?"
        if _has_charger_capacitor(evidence):
            return "driver supply, but P1 is held low: TP1 shorted to ground?"
        return "the reads of P22 to P29 do not agree"
    if diode:
        return "diode drop but no fast pull-up: P9 not touching, R2 missing or nFAULT stuck low?"
    if not _has_button_capacitor(evidence):
        if evidence.button_rise[0]:
            return "no diode drop, and P9 rises at once: P9 not touching or C11 missing?"
        return "P9 stays low: nFAULT or the button input stuck low?"
    if not _has_charger_capacitor(evidence):
        return "P1 rises at once: P1 not touching or C12 missing?"
    return "P15 is not close to VBUS: P15 not touching or R1 open?"
