"""The ANIMATE screen: one button per animation, STOP and the brightness row."""

from tester_firmware import config, gestures, widgets
from tester_firmware.screens import brightness_row

TYPE_CHECKING = False
if TYPE_CHECKING:
    from tester_firmware import interfaces  # pyright: ignore[reportMissingModuleSource]


class AnimateScreen:
    """Reports which animation button was tapped and draws the running one highlighted."""

    def __init__(self, row: brightness_row.BrightnessRow) -> None:
        self._row = row
        names = config.ANIMATION_NAMES + (config.STOP_NAME,)
        self._buttons = [widgets.Button(_button_rect(index), name) for index, name in enumerate(names)]

    def targets(self) -> list[tuple[int, int, int, int]]:
        """The rectangles that react to a touch."""
        return [button.rect for button in self._buttons] + self._row.targets()

    def touch(self, gesture: gestures.Gesture) -> "str | None":
        """React to a touch event; returns the label of the animation button or STOP that was tapped."""
        self._row.touch(gesture)
        if gesture.kind == gestures.DOWN:
            for button in self._buttons:
                if button.hit(gesture.x, gesture.y):
                    return button.label
        return None

    def show(self, lcd: "interfaces.Lcd", running: "str | None") -> None:
        """Draw what changed."""
        for button in self._buttons:
            button.show(lcd, config.ACCENT if button.label == running else config.DARK_GREY)
        self._row.show(lcd)

    def invalidate(self) -> None:
        """Draw everything again at the next ``show``."""
        for button in self._buttons:
            button.invalidate()
        self._row.invalidate()


###### PRIVATE #######

def _button_rect(index: int) -> tuple[int, int, int, int]:
    row, column = divmod(index, config.ANIMATION_COLUMNS)
    left = config.ANIMATION_LEFT + column * (config.ANIMATION_WIDTH + config.ANIMATION_GAP)
    top = config.ANIMATION_TOP + row * (config.ANIMATION_HEIGHT + config.ANIMATION_GAP)
    return left, top, config.ANIMATION_WIDTH, config.ANIMATION_HEIGHT
