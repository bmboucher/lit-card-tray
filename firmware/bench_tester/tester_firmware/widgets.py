"""Buttons and the slider. A widget draws only when its appearance differs from what it last drew."""

from tester_firmware import config

TYPE_CHECKING = False
if TYPE_CHECKING:
    from tester_firmware import interfaces  # pyright: ignore[reportMissingModuleSource]


class Button:
    """A rectangle with a centred label of one or more lines."""

    def __init__(self, rect: tuple[int, int, int, int], label: str = "") -> None:
        self.rect = rect
        """(x, y, width, height)."""
        self.label = label
        """Text of the button when ``show`` is not given another."""
        self._drawn: "tuple[str, int, int] | None" = None

    def hit(self, x: int, y: int) -> bool:
        """Whether the point lies inside."""
        return contains(self.rect, x, y)

    def show(self, lcd: "interfaces.Lcd", fill: int = config.DARK_GREY, ink: int = config.WHITE,
             label: "str | None" = None) -> None:
        """Draw, unless it already looks like this."""
        look = (self.label if label is None else label, fill, ink)
        if look == self._drawn:
            return
        self._drawn = look
        left, top, width, height = self.rect
        lcd.rect(left, top, width, height, fill)
        draw_centred(lcd, self.rect, look[0], ink, fill)

    def invalidate(self) -> None:
        """Draw again at the next ``show``, after the screen was cleared."""
        self._drawn = None


class Slider:
    """A horizontal track filled up to a value between the brightness limits."""

    def __init__(self, rect: tuple[int, int, int, int]) -> None:
        self.rect = rect
        """(x, y, width, height)."""
        self._drawn: "int | None" = None

    def hit(self, x: int, y: int) -> bool:
        """Whether the point lies inside."""
        return contains(self.rect, x, y)

    def value_at(self, x: int) -> int:
        """The value of a horizontal position; positions outside the track give the limits."""
        left, _, width, _ = self.rect
        offset = min(max(x - left, 0), width - 1)
        return config.BRIGHTNESS_MIN + offset * (config.BRIGHTNESS_MAX - config.BRIGHTNESS_MIN) // (width - 1)

    def show(self, lcd: "interfaces.Lcd", value: int) -> None:
        """Draw, unless it already shows this value."""
        if value == self._drawn:
            return
        self._drawn = value
        left, top, width, height = self.rect
        filled = width * value // config.BRIGHTNESS_MAX
        lcd.rect(left, top, filled, height, config.ACCENT)
        lcd.rect(left + filled, top, width - filled, height, config.GREY)

    def invalidate(self) -> None:
        """Draw again at the next ``show``, after the screen was cleared."""
        self._drawn = None


def contains(rect: tuple[int, int, int, int], x: int, y: int) -> bool:
    """Whether the point lies inside the rectangle."""
    left, top, width, height = rect
    return left <= x < left + width and top <= y < top + height


def draw_centred(lcd: "interfaces.Lcd", rect: tuple[int, int, int, int], label: str, ink: int, fill: int) -> None:
    """Draw the lines of a label in the middle of a rectangle."""
    left, top, width, height = rect
    char_px = config.GLYPH_PX * config.TEXT_SCALE
    lines = label.split("\n")
    line_top = top + (height - len(lines) * char_px) // 2
    for line in lines:
        lcd.text(line, left + (width - len(line) * char_px) // 2, line_top, ink, fill, config.TEXT_SCALE)
        line_top += char_px
