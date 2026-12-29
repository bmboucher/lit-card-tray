"""Turns touch samples, one per tick, into down, drag and up."""

from tester_firmware import config

DOWN = "down"
"""The finger has just touched the screen."""
DRAG = "drag"
"""The finger has moved."""
UP = "up"
"""The finger has been lifted."""


class Gesture:
    """One event at a screen position."""

    def __init__(self, kind: str, x: int, y: int) -> None:
        self.kind = kind
        """``DOWN``, ``DRAG`` or ``UP``."""
        self.x = x
        """Pixels from the left."""
        self.y = y
        """Pixels from the top."""


class GestureReader:
    """Keeps the state of the finger between samples."""

    def __init__(self) -> None:
        self._last: "tuple[int, int] | None" = None
        self._missed = 0

    def update(self, point: "tuple[int, int] | None") -> "Gesture | None":
        """Take the sample of this tick; returns what happened, if anything."""
        if point is None:
            return self._missing()
        previous, self._last, self._missed = self._last, point, 0
        if previous is None:
            return Gesture(DOWN, point[0], point[1])
        return Gesture(DRAG, point[0], point[1]) if point != previous else None

    ###### PRIVATE #######

    def _missing(self) -> "Gesture | None":
        if self._last is None:
            return None
        self._missed += 1
        if self._missed < config.RELEASE_TICKS:
            return None
        x, y = self._last
        self._last = None
        return Gesture(UP, x, y)
