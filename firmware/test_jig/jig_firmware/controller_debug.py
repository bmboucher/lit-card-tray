"""
Parser of the debug output of the controller board, and a monitor that collects its lines. The output is 115200 8N1,
one line per event: ``F=<version> J=<jumpers> R=<reset flags>`` once at start, ``S=<state> N=<slots>``,
``L=<reading> D=<0 or 1>``, ``B=1 P=<0 or 1>`` and ``V=<battery> U=<charger>`` (two raw readings, 0 to 1023).
"""

from jig_firmware import limits

TYPE_CHECKING = False
if TYPE_CHECKING:
    from jig_firmware import interfaces  # pyright: ignore[reportMissingModuleSource]

BOOT = "F"
"""Kind of the boot line."""
STATE = "S"
"""Kind of a state line."""
LIGHT = "L"
"""Kind of a light reading line."""
BUTTON = "B"
"""Kind of a button line."""
BATTERY = "V"
"""Kind of a line with the battery and charger readings."""

# The keys of each kind of line, by the first of them.
_KEYS = {BOOT: ("F", "J", "R"), STATE: ("S", "N"), LIGHT: ("L", "D"), BUTTON: ("B", "P"),
         BATTERY: ("V", "U")}
_DIGITS = "0123456789"


class Line:
    """One parsed line."""

    def __init__(self, kind: str, first: int, second: int, third: "int | None", time_ms: int) -> None:
        self.kind = kind
        """``F``, ``S``, ``L``, ``B`` or ``V``."""
        self.first = first
        """Value of the first field, the one the kind is named after."""
        self.second = second
        """Value of the second field."""
        self.third = third
        """Value of the third field of a boot line, None for the others."""
        self.time_ms = time_ms
        """Tick count at which the line was read."""


def parse_line(text: str) -> "tuple[str, int, int, int | None] | None":
    """Kind and values of a line without its line end; None for anything that is not exactly one of the five."""
    fields = text.split(" ")
    kind = fields[0][:1]
    keys = _KEYS.get(kind)
    if keys is None or len(fields) != len(keys):
        return None
    values: list[int] = []
    for key, field in zip(keys, fields):
        number = field[2:]
        if field[:2] != key + "=" or not number or any(char not in _DIGITS for char in number):
            return None
        values.append(int(number))
    return kind, values[0], values[1], values[2] if len(values) > 2 else None


class Monitor:
    """The lines received since the board was switched on with the capture running."""

    def __init__(self, jig: "interfaces.Jig") -> None:
        self.lines: list[Line] = []
        """Every parsed line, in the order received."""
        self.garbage = 0
        """Non-empty lines after the boot line that could not be parsed."""
        self._jig = jig
        self._partial = ""
        self._cursor = 0

    def poll(self) -> None:
        """Read and parse what has arrived."""
        received = self._jig.read_debug()
        if not received:
            return
        pieces = (self._partial + "".join(chr(value) for value in received)).split("\n")
        self._partial = pieces.pop()
        for piece in pieces:
            self._add(piece.rstrip("\r"))

    def wait_for(self, kind: str, timeout_ms: int, first: "int | None" = None,
                 second: "int | None" = None) -> "Line | None":
        """
        The first line of this kind (and with these values) after the line returned before; waits for it up to
        ``timeout_ms``. None when there is none, and then the position is not moved. The supply current is watched
        meanwhile; the capture runs by DMA, so no character is lost to the time that takes.
        """
        jig = self._jig
        started = jig.ticks_ms()
        index = self._cursor
        while True:
            jig.check_current()
            self.poll()
            while index < len(self.lines):
                line = self.lines[index]
                index += 1
                if (line.kind == kind and (first is None or line.first == first)
                        and (second is None or line.second == second)):
                    self._cursor = index
                    return line
            if jig.ticks_diff(jig.ticks_ms(), started) >= timeout_ms:
                return None
            jig.sleep_ms(limits.CTRL_DEBUG_POLL_MS)

    def count(self, kind: str) -> int:
        """Number of lines of a kind."""
        return sum(1 for line in self.lines if line.kind == kind)

    def lines_since(self, index: int) -> "list[Line]":
        """The lines from a position in ``lines`` on."""
        return self.lines[index:]

    ###### PRIVATE #######

    def _add(self, text: str) -> None:
        if not text:
            return
        parsed = parse_line(text)
        if parsed is not None:
            self.lines.append(Line(parsed[0], parsed[1], parsed[2], parsed[3], self._jig.ticks_ms()))
        elif self.count(BOOT):
            # Before the boot line the pin is not driven yet; the leading line end of that line separates the noise.
            self.garbage += 1
