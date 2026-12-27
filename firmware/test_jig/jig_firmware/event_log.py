"""The event log and the run history, both in RAM only. No key, password or network name is ever added."""

from jig_firmware import limits


class EventLog:
    """The last lines of what happened, each with its time."""

    def __init__(self, lines: int = limits.LOG_LINES) -> None:
        self._capacity = lines
        self._lines: list[str] = []

    def add(self, uptime_ms: int, text: str) -> None:
        """Add a line, dropping the oldest one when full."""
        if len(self._lines) >= self._capacity:
            del self._lines[0]
        self._lines.append("{:.1f} {}\n".format(uptime_ms / 1000, text))

    def pieces(self) -> list[str]:
        """The lines, oldest first."""
        return list(self._lines)


class History:
    """Records of the last runs."""

    def __init__(self, runs: int = limits.HISTORY_RUNS) -> None:
        self._capacity = runs
        self._records: list[dict[str, object]] = []

    def add(self, record: "dict[str, object]") -> None:
        """Add a record, dropping the oldest one when full."""
        if len(self._records) >= self._capacity:
            del self._records[0]
        self._records.append(record)

    def records(self) -> "list[dict[str, object]]":
        """The records, oldest first."""
        return list(self._records)
