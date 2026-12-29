"""The bar at the top: the two screen buttons and the board status button."""

from tester_firmware import board_set, config, widgets

TYPE_CHECKING = False
if TYPE_CHECKING:
    from tester_firmware import interfaces  # pyright: ignore[reportMissingModuleSource]

SLOTS = "SLOTS"
"""Label of the SLOTS button and name of its screen."""
ANIMATE = "ANIMATE"
"""Label of the ANIMATE button and name of its screen."""
STATUS = "STATUS"
"""Name of the status button."""


class TopBar:
    """Hit test and drawing of the top bar."""

    def __init__(self) -> None:
        self._tabs = (widgets.Button(config.SLOTS_TAB_RECT, SLOTS), widgets.Button(config.ANIMATE_TAB_RECT, ANIMATE))
        self._status = widgets.Button(config.STATUS_RECT)

    def targets(self) -> list[tuple[int, int, int, int]]:
        """The rectangles that react to a touch."""
        return [tab.rect for tab in self._tabs] + [self._status.rect]

    def hit(self, x: int, y: int) -> "str | None":
        """``SLOTS``, ``ANIMATE``, ``STATUS`` or None."""
        for tab in self._tabs:
            if tab.hit(x, y):
                return tab.label
        return STATUS if self._status.hit(x, y) else None

    def show(self, lcd: "interfaces.Lcd", screen: str, status_label: str) -> None:
        """Draw what changed."""
        for tab in self._tabs:
            tab.show(lcd, config.ACCENT if tab.label == screen else config.DARK_GREY)
        is_good = " " + board_set.OK in status_label
        self._status.show(lcd, config.GREEN if is_good else config.RED,
                          config.BLACK if is_good else config.WHITE, status_label)

    def invalidate(self) -> None:
        """Draw everything again at the next ``show``."""
        for button in self._tabs + (self._status,):
            button.invalidate()
