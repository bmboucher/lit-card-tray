"""The SLOTS screen: 24 slot buttons of the selected board, the brightness row, ALL ON, ALL OFF and SOLO."""

from tester_firmware import config, gestures, manual, widgets
from tester_firmware.screens import brightness_row

TYPE_CHECKING = False
if TYPE_CHECKING:
    from tester_firmware import interfaces  # pyright: ignore[reportMissingModuleSource]

_SLOTS_PER_LED_BOARD = 12


class SlotsScreen:
    """Changes the manual state on a touch and draws it."""

    def __init__(self, state: manual.ManualState, row: brightness_row.BrightnessRow) -> None:
        self._state = state
        self._row = row
        self._slots = [widgets.Button(_slot_rect(slot), str(slot)) for slot in range(config.REGISTER_COUNT)]
        self._all_on = widgets.Button(config.ALL_ON_RECT, "ALL ON")
        self._all_off = widgets.Button(config.ALL_OFF_RECT, "ALL OFF")
        self._solo = widgets.Button(config.SOLO_RECT, "SOLO")

    def targets(self) -> list[tuple[int, int, int, int]]:
        """The rectangles that react to a touch."""
        buttons = self._slots + [self._all_on, self._all_off, self._solo]
        return [button.rect for button in buttons] + self._row.targets()

    def touch(self, gesture: gestures.Gesture, address: int) -> None:
        """React to a touch event; buttons act on ``down`` only."""
        self._row.touch(gesture)
        if gesture.kind != gestures.DOWN:
            return
        for slot, button in enumerate(self._slots):
            if button.hit(gesture.x, gesture.y):
                self._state.tap(address, slot)
        if self._all_on.hit(gesture.x, gesture.y):
            self._state.all_on(address)
        elif self._all_off.hit(gesture.x, gesture.y):
            self._state.all_off(address)
        elif self._solo.hit(gesture.x, gesture.y):
            self._state.toggle_solo()

    def show(self, lcd: "interfaces.Lcd", address: int) -> None:
        """Draw what changed."""
        for slot, button in enumerate(self._slots):
            if self._state.is_lit(address, slot):
                button.show(lcd, config.YELLOW, config.BLACK)
            else:
                button.show(lcd)
        self._row.show(lcd)
        self._all_on.show(lcd)
        self._all_off.show(lcd)
        self._solo.show(lcd, config.ACCENT if self._state.is_solo else config.DARK_GREY)

    def invalidate(self) -> None:
        """Draw everything again at the next ``show``."""
        for button in self._slots + [self._all_on, self._all_off, self._solo]:
            button.invalidate()
        self._row.invalidate()


###### PRIVATE #######

def _slot_rect(slot: int) -> tuple[int, int, int, int]:
    row, column = divmod(slot, config.SLOT_COLUMNS)
    top = config.SLOT_TOP + row * (config.SLOT_HEIGHT + config.SLOT_GAP)
    if slot >= _SLOTS_PER_LED_BOARD:
        top += config.SLOT_BOARD_GAP
    left = config.SLOT_LEFT + column * (config.SLOT_WIDTH + config.SLOT_GAP)
    return left, top, config.SLOT_WIDTH, config.SLOT_HEIGHT
