"""The test report: a string buffer of check lines, with the result and the failed checks put at the top."""

import io

TYPE_CHECKING = False
if TYPE_CHECKING:
    import collections.abc

TITLE = "Card tray driver board test jig"
"""First line of every report."""
NEVER_RUN_TEXT = "No test has been run since power-up. Press START.\n"
"""Text served before the first run."""

_NAME_AND_DETAIL = "{}  {:<28} {}"
_PRINTABLE_FIRST = 32
_PRINTABLE_LAST = 126


class Report:
    """Collects the lines of one run. ``echo`` receives every line as it is added (the USB serial output)."""

    def __init__(self, echo: "collections.abc.Callable[[str], object]" = print) -> None:
        self.passed_count = 0
        """Number of passed checks."""
        self.failed_names: list[str] = []
        """Names of the failed checks, in order."""
        self.aborted = False
        """True when the run was stopped before its end."""
        self._echo = echo
        self._buffer = io.StringIO()
        self._started = False

    def begin(self, run_number: int, uptime_ms: int) -> None:
        """Write the title and the identification of the run."""
        self._started = True
        self.note("Run {} since power-up, started {:.1f} s after power-up".format(run_number, uptime_ms / 1000))

    def heading(self, title: str) -> None:
        """Start a group of checks."""
        self.note("")
        self.note("== {} ==".format(title))

    def note(self, text: str) -> None:
        """Add a line that is not a check."""
        line = _ascii(text)
        self._buffer.write(line + "\n")
        self._echo(line)

    def check(self, name: str, passed: bool, detail: str = "") -> bool:
        """Add one check line and count it; returns ``passed``."""
        if passed:
            self.passed_count += 1
        else:
            self.failed_names.append(name)
        line = _NAME_AND_DETAIL.format("PASS" if passed else "FAIL", name, detail)
        self.note(line.rstrip())
        return passed

    def measure(self, name: str, value: float, low: float | None, high: float | None, unit: str = "V",
                hint: str = "") -> bool:
        """Check that a value lies within limits (either may be None); ``hint`` is added to a failed line."""
        passed = (low is None or value >= low) and (high is None or value <= high)
        decimals = 1 if unit == "mA" or unit == "ms" else 2
        number = "{:." + str(decimals) + "f}"
        shown = "{:<10}".format(number.format(value) + " " + unit)
        if low is None:
            limits_text = "at most " + number.format(high)
        elif high is None:
            limits_text = "at least " + number.format(low)
        else:
            limits_text = number.format(low) + " to " + number.format(high)
        detail = "{} (limits {})".format(shown, limits_text)
        if hint and not passed:
            detail += "  " + hint
        return self.check(name, passed, detail)

    def abort(self, reason: str) -> None:
        """Mark the run as stopped and say why."""
        self.aborted = True
        self.note("ABORTED: {}".format(reason))

    def result(self) -> str:
        """``PASS``, ``FAIL`` or ``ABORTED``."""
        if self.aborted:
            return "ABORTED"
        return "FAIL" if self.failed_names else "PASS"

    def summary(self) -> str:
        """The result line."""
        return "RESULT: {} ({} passed, {} failed)".format(self.result(), self.passed_count, len(self.failed_names))

    def text(self) -> str:
        """The whole report: title, result, failed checks, then the lines of the run."""
        if not self._started:
            return NEVER_RUN_TEXT
        head = [TITLE, self.summary()]
        head.extend("  failed: " + _ascii(name) for name in self.failed_names)
        return "\n".join(head) + "\n" + self._buffer.getvalue()


###### PRIVATE #######

def _ascii(text: str) -> str:
    return "".join(char if _PRINTABLE_FIRST <= ord(char) <= _PRINTABLE_LAST else " " for char in text)
