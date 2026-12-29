"""The row with -, the slider, + and the number; it sets the brightness of ``manual.ManualState``."""

from tester_firmware import config, gestures, manual, widgets

TYPE_CHECKING = False
if TYPE_CHECKING:
    from tester_firmware import interfaces  # pyright: ignore[reportMissingModuleSource]


class BrightnessRow:
    """The slider follows a drag that started on it, also outside its rectangle."""

    def __init__(self, state: manual.ManualState) -> None:
        self._state = state
        self._minus = widgets.Button(config.BRIGHTNESS_MINUS_RECT, "-")
        self._plus = widgets.Button(config.BRIGHTNESS_PLUS_RECT, "+")
        self._slider = widgets.Slider(config.BRIGHTNESS_SLIDER_RECT)
        self._number = widgets.Button(config.BRIGHTNESS_NUMBER_RECT)
        self._is_dragging = False

    def targets(self) -> list[tuple[int, int, int, int]]:
        """The rectangles that react to a touch."""
        return [self._minus.rect, self._slider.rect, self._plus.rect]

    def touch(self, gesture: gestures.Gesture) -> None:
        """React to a touch event."""
        if gesture.kind == gestures.DOWN:
            self._press(gesture.x, gesture.y)
        elif gesture.kind == gestures.DRAG and self._is_dragging:
            self._state.set_brightness(self._slider.value_at(gesture.x))
        elif gesture.kind == gestures.UP:
            self._is_dragging = False

    def show(self, lcd: "interfaces.Lcd") -> None:
        """Draw what changed."""
        self._minus.show(lcd)
        self._plus.show(lcd)
        self._slider.show(lcd, self._state.brightness)
        self._number.show(lcd, config.BLACK, label=str(self._state.brightness))

    def invalidate(self) -> None:
        """Draw everything again at the next ``show``."""
        for widget in (self._minus, self._plus, self._number):
            widget.invalidate()
        self._slider.invalidate()

    ###### PRIVATE #######

    def _press(self, x: int, y: int) -> None:
        self._is_dragging = self._slider.hit(x, y)
        if self._is_dragging:
            self._state.set_brightness(self._slider.value_at(x))
        elif self._minus.hit(x, y):
            self._state.set_brightness(self._state.brightness - config.BRIGHTNESS_STEP)
        elif self._plus.hit(x, y):
            self._state.set_brightness(self._state.brightness + config.BRIGHTNESS_STEP)
