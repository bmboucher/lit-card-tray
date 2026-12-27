"""
The report of one run: check lines as text with the result and the failed checks put at the top, and the same checks
as records for the JSON document. Kept in RAM only.
"""

import io
import json

from jig_firmware import boards

TYPE_CHECKING = False
if TYPE_CHECKING:
    import collections.abc

NEVER_RUN_TEXT = "No test has been run since power-up. Press START.\n"
"""Text of a report that has not begun."""

_NAME_AND_DETAIL = "{}  {:<28} {}"
_PRINTABLE_FIRST = 32
_PRINTABLE_LAST = 126
# Field order of one entry, which is a tuple to save memory.
_ENTRY_KEYS = ("group", "name", "passed", "value", "unit", "low", "high", "detail")


class Report:
    """
    Collects the lines of one run. ``echo`` receives every line as it is added (the USB serial output); ``on_line``
    is called after it, without arguments.
    """

    def __init__(self, echo: "collections.abc.Callable[[str], object]" = print,
                 on_line: "collections.abc.Callable[[], object] | None" = None) -> None:
        self.passed_count = 0
        """Number of passed checks."""
        self.failed_names: list[str] = []
        """Names of the failed checks, in order."""
        self.aborted = False
        """True when the run was stopped before its end."""
        self.entries: list[tuple[object, ...]] = []
        """Checks and reported values: (group, name, passed, value, unit, low, high, detail)."""
        self.notes: list[str] = []
        """Lines that are neither checks nor headings."""
        self.run_number = 0
        """Number of the run since power-up; 0 before ``begin``."""
        self.boot = ""
        """Identifier of the boot in which the run was made."""
        self.board = boards.UNKNOWN
        """Kind of board the run was for."""
        self.action = ""
        """``both``, ``program`` or ``test``."""
        self.trigger = ""
        """What started the run."""
        self.image: "dict[str, int | str] | None" = None
        """Size, CRC32 and SHA-256 of the image that was loaded, if one was."""
        self.finished_ms: "int | None" = None
        """Uptime at the end of the run; None while it runs."""
        self.started_ms = 0
        """Uptime at the start of the run."""
        self.group = ""
        """Title of the group of checks being made."""
        # Value, unit and limits of the measurement that ``check`` is about to record.
        self._measured: "tuple[float | None, str, float | None, float | None]" = (None, "", None, None)
        self._echo = echo
        self._on_line = on_line
        self._buffer = io.StringIO()

    def begin(self, run_number: int, uptime_ms: int, board: str, action: str, trigger: str, boot: str) -> None:
        """Identify the run; its line is part of the head of the text."""
        self.run_number = run_number
        self.started_ms = uptime_ms
        self.board = board
        self.action = action
        self.trigger = trigger
        self.boot = boot
        self._echo(self._identification())

    def finish(self, uptime_ms: int) -> None:
        """Mark the run as done."""
        self.finished_ms = uptime_ms

    def heading(self, title: str) -> None:
        """Start a group of checks."""
        self.group = _ascii(title)
        self._add_line("")
        self._add_line("== {} ==".format(self.group))

    def note(self, text: str) -> None:
        """Add a line that is not a check."""
        line = _ascii(text)
        if line:
            self.notes.append(line)
        self._add_line(line)

    def info(self, name: str, value: "float | str", unit: str = "") -> None:
        """Report a value that has no pass or fail."""
        name = _ascii(name)
        if isinstance(value, str):
            value = _ascii(value)
        shown = "{:.2f}".format(value) if isinstance(value, float) else str(value)
        detail = "{} {}".format(shown, unit).rstrip()
        self.entries.append((self.group, name, None, value, unit, None, None, ""))
        self._add_line(_NAME_AND_DETAIL.format("INFO", name, detail).rstrip())

    def check(self, name: str, passed: bool, detail: str = "") -> bool:
        """Add one check line and count it; returns ``passed``."""
        value, unit, low, high = self._measured
        self._measured = (None, "", None, None)
        self._record(name, passed, detail, value, unit, low, high)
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
        self._measured = (value, unit, low, high)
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
        """The whole report as one string (the server sends ``text_pieces`` instead)."""
        return "".join(self.text_pieces())

    def text_pieces(self) -> "collections.abc.Iterator[str]":
        """The report in pieces: title, result, failed checks, the run, then its lines."""
        if not self.run_number:
            yield NEVER_RUN_TEXT
            return
        yield boards.TITLES.get(self.board, boards.TITLES[boards.UNKNOWN]) + "\n"
        yield self._state_line() + "\n"
        for name in self.failed_names:
            yield "  failed: " + name + "\n"
        yield self._identification() + "\n"
        yield self._buffer.getvalue()

    def json_pieces(self, now_ms: int) -> "collections.abc.Iterator[str]":
        """The report as one JSON document, in pieces; ``now_ms`` is the uptime, for the age and duration."""
        done = self.finished_ms is not None
        end_ms = self.finished_ms if self.finished_ms is not None else now_ms
        head = {
            "run": self.run_number, "boot": self.boot, "board": self.board, "action": self.action,
            "trigger": self.trigger, "state": "done" if done else "running",
            "result": self.result() if done else None, "passed": self.passed_count, "failed": self.failed_names,
            "started_s": self.started_ms / 1000, "age_s": (now_ms - end_ms) / 1000 if done else None,
            "duration_s": (end_ms - self.started_ms) / 1000, "image": self.image,
        }
        yield json.dumps(head)[:-1]
        yield ', "checks": ['
        for index, entry in enumerate(self.entries):
            yield (", " if index else "") + json.dumps(dict(zip(_ENTRY_KEYS, entry)))
        yield '], "notes": '
        yield json.dumps(self.notes)
        yield "}"

    ###### PRIVATE #######

    def _state_line(self) -> str:
        """The result line, or that there is none yet: an unfinished run must not read as passed."""
        if self.finished_ms is not None:
            return self.summary()
        return "RESULT: RUNNING ({} passed so far, {} failed)".format(self.passed_count, len(self.failed_names))

    def _identification(self) -> str:
        return "Run {} since power-up (boot {}), {}, {}, started by {}, {:.1f} s after power-up".format(
            self.run_number, self.boot, self.board, self.action, self.trigger, self.started_ms / 1000)

    def _record(self, name: str, passed: bool, detail: str, value: "float | None", unit: str,
                low: "float | None", high: "float | None") -> None:
        name, detail = _ascii(name), _ascii(detail)
        passed = bool(passed)
        if passed:
            self.passed_count += 1
        else:
            self.failed_names.append(name)
        self.entries.append((self.group, name, passed, value, unit, low, high, detail))
        self._add_line(_NAME_AND_DETAIL.format("PASS" if passed else "FAIL", name, detail).rstrip())

    def _add_line(self, line: str) -> None:
        self._buffer.write(line + "\n")
        self._echo(line)
        if self._on_line is not None:
            self._on_line()


###### PRIVATE #######

def _ascii(text: str) -> str:
    return "".join(char if _PRINTABLE_FIRST <= ord(char) <= _PRINTABLE_LAST else " " for char in text)
