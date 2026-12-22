"""
Checks of the frame signal and of the eight outputs. Each output has 10 kohm to BIAS: an output that is not driven
follows BIAS. Capturing once with BIAS low and once with BIAS high therefore shows which outputs are driven high,
which are driven low and which float.
"""

from jig_firmware import charlieplex, limits, pins, waveform
from jig_firmware.checks import faults

TYPE_CHECKING = False
if TYPE_CHECKING:
    from jig_firmware import driver_client, interfaces, report as report_module  # pyright: ignore[reportMissingModuleSource]

_MILLIAMPS = 1000


class Duty:
    """Per output, the fraction of two frames in which it is driven high and driven low."""

    def __init__(self, high: list[float], low: list[float]) -> None:
        self.high = high
        """Fraction of samples high with BIAS low."""
        self.low = low
        """Fraction of samples low with BIAS high."""


def check_frame_signal(jig: "interfaces.Jig", report: "report_module.Report") -> None:
    """PF3 toggles at every frame start, and PF4 pulses in the interrupt handler."""
    report.heading("Frame signals")
    samples = jig.capture_outputs()
    edges = waveform.edge_positions(samples, pins.SAMPLE_BIT_PF3)
    if len(edges) < 3:
        report.check("PF3 period", False, "{} edges in the capture".format(len(edges)))
    else:
        period_ms = (edges[2] - edges[0]) * 1000 / limits.SAMPLE_HZ
        margin = limits.PF3_PERIOD_MS * limits.PF3_PERIOD_TOLERANCE
        report.measure("PF3 period", period_ms, limits.PF3_PERIOD_MS - margin, limits.PF3_PERIOD_MS + margin, "ms")
    seen_low, seen_high = waveform.levels_seen(samples, pins.SAMPLE_BIT_PF4)
    report.check("PF4 toggles", seen_low and seen_high, "" if seen_low and seen_high else "it does not change")


def check_dark(jig: "interfaces.Jig", report: "report_module.Report") -> None:
    """With nothing lit every output follows BIAS in every sample."""
    report.heading("Outputs, all slots dark")
    for bias_high in (False, True):
        fractions = waveform.high_fractions(_capture_biased(jig, bias_high))
        wanted = 1.0 if bias_high else 0.0
        level = "high" if bias_high else "low"
        wrong = [name for name, fraction in zip(pins.LINE_NAMES, fractions) if fraction != wanted]
        problem = ", ".join("{} not {} in every sample".format(name, level) for name in wrong)
        report.check("Dark, BIAS " + level, not wrong, problem)


def check_slots(jig: "interfaces.Jig", report: "report_module.Report", client: "driver_client.DriverClient") -> None:
    """Light each slot alone: its anode is driven high, its cathode low, the other six outputs float."""
    report.heading("Outputs, one slot at a time")
    for slot in range(charlieplex.SLOT_COUNT):
        anode, cathode = charlieplex.lines_for_slot(slot)
        name = "Slot {:02d} {}>{}".format(slot, anode, cathode)
        try:
            client.light_only(slot, limits.BRIGHTNESS_MAX)
            duty = _measure_duty(jig)
        except OSError as error:
            report.check(name, False, "I2C error: {}".format(error))
        else:
            if duty is None:
                report.check(name, False, "no frame signal on PF3")
            else:
                problem = _slot_problem(duty, anode, cathode, 1 / limits.SLICES_PER_FRAME,
                                        limits.FULL_SLOT_TOLERANCE)
                report.check(name, not problem, problem)
        jig.check_current()


def check_brightness(jig: "interfaces.Jig", report: "report_module.Report",
                     client: "driver_client.DriverClient") -> None:
    """The lit time follows the brightness byte."""
    report.heading("Brightness")
    for slot in limits.BRIGHTNESS_SLOTS:
        anode, cathode = charlieplex.lines_for_slot(slot)
        for brightness in limits.BRIGHTNESS_STEPS:
            name = "Slot {:02d} at {}".format(slot, brightness)
            wanted = brightness / limits.BRIGHTNESS_MAX / limits.SLICES_PER_FRAME
            try:
                client.light_only(slot, brightness)
                duty = _measure_duty(jig)
            except OSError as error:
                report.check(name, False, "I2C error: {}".format(error))
                continue
            if duty is None:
                report.check(name, False, "no frame signal on PF3")
                continue
            problem = _slot_problem(duty, anode, cathode, wanted, limits.BRIGHTNESS_TOLERANCE)
            detail = "duty {:.4f}, expected {:.4f}".format(duty.high[pins.LINE_NAMES.index(anode)], wanted)
            report.check(name, not problem, problem or detail)


def check_all_on(jig: "interfaces.Jig", report: "report_module.Report", client: "driver_client.DriverClient") -> None:
    """All slots at full brightness: the largest load of the outputs."""
    report.heading("All slots on")
    try:
        client.fill(limits.BRIGHTNESS_MAX)
        duty = _measure_duty(jig)
    except OSError as error:
        report.check("All slots on", False, "I2C error: {}".format(error))
        return
    faults.check_nfault_high(jig, report, "NFAULT high with all on")
    low_a, high_a = limits.CURRENT_AWAKE_A
    report.measure("Supply current, all on", jig.supply_current() * _MILLIAMPS, low_a * _MILLIAMPS,
                   high_a * _MILLIAMPS, unit="mA")
    if duty is None:
        report.check("Every line, all on", False, "no frame signal on PF3")
        return
    wanted = limits.ALL_ON_SLOTS_PER_LINE / limits.SLICES_PER_FRAME
    for line, name in enumerate(pins.LINE_NAMES):
        high, low = duty.high[line], duty.low[line]
        good = abs(high - wanted) <= limits.ALL_ON_TOLERANCE and abs(low - wanted) <= limits.ALL_ON_TOLERANCE
        report.check(name + " duty, all on", good, "high {:.3f}, low {:.3f}".format(high, low))
    jig.check_current()


###### PRIVATE #######

def _capture_biased(jig: "interfaces.Jig", bias_high: bool):
    try:
        jig.set_bias(bias_high)
        return jig.capture_outputs()
    finally:
        jig.release_bias()


def _measure_duty(jig: "interfaces.Jig") -> Duty | None:
    """Wait for the new registers to be shown, then capture with both bias levels and cut two frames."""
    jig.sleep_ms(limits.OUTPUT_SETTLE_MS)
    biased_low = waveform.two_frames(_capture_biased(jig, False))
    biased_high = waveform.two_frames(_capture_biased(jig, True))
    if biased_low is None or biased_high is None:
        return None
    low = [1.0 - fraction for fraction in waveform.high_fractions(biased_high)]
    return Duty(waveform.high_fractions(biased_low), low)


def _slot_problem(duty: Duty, anode: str, cathode: str, wanted: float, tolerance: float) -> str:
    """Empty when the outputs are as they should be, otherwise what was seen, line by line."""
    problems: list[str] = []
    for line, name in enumerate(pins.LINE_NAMES):
        high, low = duty.high[line], duty.low[line]
        if high >= limits.STUCK_FRACTION_MIN:
            problems.append(name + " stuck high")
            continue
        if low >= limits.STUCK_FRACTION_MIN:
            problems.append(name + " stuck low")
            continue
        if name == anode:
            if abs(high - wanted) > tolerance:
                verb = "not driven high" if high < wanted else "high too long"
                problems.append("{} {} ({:.3f})".format(name, verb, high))
            if low > limits.STRAY_FRACTION_MAX:
                problems.append(name + " driven low")
        elif name == cathode:
            if abs(low - wanted) > tolerance:
                verb = "not driven low" if low < wanted else "low too long"
                problems.append("{} {} ({:.3f})".format(name, verb, low))
            if high > limits.STRAY_FRACTION_MAX:
                problems.append(name + " driven high")
        else:
            if high > limits.STRAY_FRACTION_MAX:
                problems.append("{} and {} both high".format(anode, name))
            if low > limits.STRAY_FRACTION_MAX:
                problems.append("{} and {} both low".format(cathode, name))
    return ", ".join(problems)
