"""The main loop: touch, the screens, the animation and the boards."""

from tester_firmware import animations, board_set, config, gestures, manual
from tester_firmware.screens import animate_screen, brightness_row, slots_screen, top_bar

TYPE_CHECKING = False
if TYPE_CHECKING:
    from tester_firmware import interfaces  # pyright: ignore[reportMissingModuleSource]

_DARK_FRAME = bytes(config.REGISTER_COUNT)


class App:
    """The bench tester. ``run`` loops forever; ``start`` and ``tick`` are its steps."""

    def __init__(self, lcd: "interfaces.Lcd", touch: "interfaces.Touch", bus: "interfaces.I2cBus",
                 clock: "interfaces.Clock") -> None:
        self.board_set = board_set.BoardSet(bus)
        """Boards on the bus and their state."""
        self.state = manual.ManualState()
        """Lit slots, brightness and SOLO."""
        self.screen = top_bar.SLOTS
        """``top_bar.SLOTS`` or ``top_bar.ANIMATE``."""
        self.running: "str | None" = None
        """Label of the running animation."""
        self._lcd = lcd
        self._touch = touch
        self._clock = clock
        self._gestures = gestures.GestureReader()
        row = brightness_row.BrightnessRow(self.state)
        self._top_bar = top_bar.TopBar()
        self._slots = slots_screen.SlotsScreen(self.state, row)
        self._animate = animate_screen.AnimateScreen(row)
        self._animation: "animations.Animation | None" = None
        # True after STOP: the slots stay off until another screen or animation is chosen.
        self._is_stopped = False
        self._raw = bytearray()
        self._elapsed_ms = 0
        self._last_ms = 0
        self._checked_ms = 0

    def run(self) -> None:
        """Start, then tick every ``config.TICK_MS`` until interrupted; the boards are switched off on the way out."""
        try:
            self.start()
            while True:
                started = self._clock.ticks_ms()
                self.tick()
                spent = self._clock.ticks_diff(self._clock.ticks_ms(), started)
                self._clock.sleep_ms(max(config.TICK_MS - spent, 0))
        finally:
            self.board_set.blank_all()

    def start(self) -> None:
        """Find the boards, switch them off and draw the screen."""
        self.board_set.rescan()
        self.board_set.blank_all()
        self._last_ms = self._checked_ms = self._clock.ticks_ms()
        self._lcd.rect(0, 0, config.WIDTH, config.HEIGHT, config.BLACK)
        self._draw()

    def tick(self) -> None:
        """One pass of the loop."""
        now = self._clock.ticks_ms()
        self._elapsed_ms += self._clock.ticks_diff(now, self._last_ms)
        self._last_ms = now
        gesture = self._gestures.update(self._touch.read())
        if gesture:
            self._dispatch(gesture)
        self._fill_frames()
        if self._clock.ticks_diff(now, self._checked_ms) >= config.CHECK_PERIOD_MS:
            self._checked_ms = now
            self.board_set.check()
            self._fill_frames()
        self.board_set.send_changed()
        self._draw()

    ###### PRIVATE #######

    def _dispatch(self, gesture: gestures.Gesture) -> None:
        target = self._top_bar.hit(gesture.x, gesture.y) if gesture.kind == gestures.DOWN else None
        if target == top_bar.STATUS:
            self.board_set.rescan_and_select_next()
        elif target is not None:
            self._open(target)
        elif self.screen == top_bar.SLOTS:
            self._slots.touch(gesture, self.board_set.selected_address)
        else:
            name = self._animate.touch(gesture)
            if name is not None:
                self._choose(name)

    def _open(self, screen: str) -> None:
        if screen == self.screen:
            return
        self.screen = screen
        if screen == top_bar.SLOTS:
            self.running, self._animation, self._is_stopped = None, None, False
        self._lcd.rect(0, config.TOP_BAR_HEIGHT, config.WIDTH, config.HEIGHT - config.TOP_BAR_HEIGHT, config.BLACK)
        self._slots.invalidate()
        self._animate.invalidate()

    def _choose(self, name: str) -> None:
        self._is_stopped = name == config.STOP_NAME
        self.running = None if self._is_stopped else name
        self._animation = None
        if not self._is_stopped:
            self._animation = animations.create(name, self._clock.ticks_ms())
            self._elapsed_ms = 0

    def _fill_frames(self) -> None:
        boards = self.board_set.boards
        if self._animation is None:
            for board in boards:
                if self._is_stopped:
                    board.frame[:] = _DARK_FRAME
                else:
                    self.state.frame_into(board.address, board.frame)
            return
        if len(self._raw) != len(boards) * config.REGISTER_COUNT:
            self._raw = bytearray(len(boards) * config.REGISTER_COUNT)
        self._animation.render(self._raw, self._elapsed_ms)
        for index, board in enumerate(boards):
            first = index * config.REGISTER_COUNT
            for slot in range(config.REGISTER_COUNT):
                board.frame[slot] = animations.scaled(self._raw[first + slot], self.state.brightness)

    def _draw(self) -> None:
        self._top_bar.show(self._lcd, self.screen, self.board_set.status_label())
        if self.screen == top_bar.SLOTS:
            self._slots.show(self._lcd, self.board_set.selected_address)
        else:
            self._animate.show(self._lcd, self.running)
