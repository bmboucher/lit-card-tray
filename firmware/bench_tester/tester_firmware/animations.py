"""
Animation frames: one byte per slot, over all boards. ``render`` fills the whole frame for the time since the
animation started, which must not decrease between calls. WAKE and DRAW are ports of firmware/controller/src/
animation.c.
"""

from tester_firmware import config

_WORD_MASK = 0xFFFF
_SCRAMBLE_FIRST = 0x2993
_SCRAMBLE_SECOND = 0xE877
# Geometric ramp from 1 on the first slot of a board to 255 on the last.
_GRADIENT = bytes(round(config.BRIGHTNESS_MAX ** (slot / (config.REGISTER_COUNT - 1)))
                  for slot in range(config.REGISTER_COUNT))


class Generator:
    """A small repeatable pseudo-random generator (16-bit xorshift)."""

    def __init__(self, seed: int) -> None:
        # The state 0 would repeat itself forever.
        self._state = (seed & _WORD_MASK) or 1

    def next(self) -> int:
        """A value from 1 to 65535."""
        state = self._state
        state ^= (state << 7) & _WORD_MASK
        state ^= state >> 9
        state ^= (state << 8) & _WORD_MASK
        self._state = state
        return state

    def below(self, limit: int) -> int:
        """A value from 0 to ``limit - 1``."""
        return self.next() % limit


class Animation:
    """One animation; subclasses light slots in a cleared frame."""

    def render(self, frame: bytearray, elapsed_ms: int) -> None:
        """Fill the frame for the time since the start."""
        for slot in range(len(frame)):
            frame[slot] = 0
        if frame:
            self._light(frame, elapsed_ms)

    def _light(self, frame: bytearray, elapsed_ms: int) -> None:
        raise NotImplementedError


class Wake(Animation):
    """A comet with a fading tail that runs over the slots."""

    def _light(self, frame: bytearray, elapsed_ms: int) -> None:
        count = len(frame)
        head = (elapsed_ms // config.WAKE_STEP_MS) % count
        for index in range(min(count, len(config.COMET_BRIGHTNESS))):
            frame[(head + count - index) % count] = config.COMET_BRIGHTNESS[index]


class Draw(Animation):
    """Slots flicker at random, then the picked slots appear one at a time and are held; then new picks."""

    def __init__(self, seed: int) -> None:
        self.picks: list[int] = []
        """Slots of the current round, in the order in which they appear."""
        self.shuffle_seed = 0
        """Seed of the flicker of the current round."""
        self._generator = Generator(seed)
        self._round = -1
        self._count = 0

    def _light(self, frame: bytearray, elapsed_ms: int) -> None:
        period = config.DRAW_MS + config.DRAW_HOLD_MS
        if elapsed_ms // period != self._round or len(frame) != self._count:
            self._round = elapsed_ms // period
            self._new_round(len(frame))
        elapsed_ms %= period
        if elapsed_ms < config.DRAW_SHUFFLE_MS:
            self._flicker(frame, elapsed_ms // config.DRAW_SHUFFLE_STEP_MS)
            return
        for index, slot in enumerate(self.picks):
            if elapsed_ms >= config.DRAW_SHUFFLE_MS + index * config.DRAW_REVEAL_STEP_MS:
                frame[slot] = config.SHOW_BRIGHTNESS

    def _new_round(self, count: int) -> None:
        self._count = count
        remaining = list(range(count))
        self.picks = [remaining.pop(self._generator.below(len(remaining)))
                      for _ in range(min(config.PICK_COUNT, count))]
        self.shuffle_seed = self._generator.next()

    def _flicker(self, frame: bytearray, step: int) -> None:
        for index in range(len(self.picks)):
            value = _scramble((self.shuffle_seed + step * config.PICK_COUNT + index) & _WORD_MASK)
            frame[value % len(frame)] = config.DRAW_SHUFFLE_BRIGHTNESS


class Chase(Animation):
    """One slot at full value, moving along."""

    def _light(self, frame: bytearray, elapsed_ms: int) -> None:
        frame[(elapsed_ms // config.CHASE_STEP_MS) % len(frame)] = config.BRIGHTNESS_MAX


class Breathe(Animation):
    """All slots rise and fall together."""

    def _light(self, frame: bytearray, elapsed_ms: int) -> None:
        half = config.BREATHE_PERIOD_MS // 2
        phase = elapsed_ms % config.BREATHE_PERIOD_MS
        rise = phase if phase < half else config.BREATHE_PERIOD_MS - phase
        value = rise * config.BRIGHTNESS_MAX // half
        for slot in range(len(frame)):
            frame[slot] = value


class Gradient(Animation):
    """A static geometric ramp over the slots of each board."""

    def _light(self, frame: bytearray, elapsed_ms: int) -> None:
        for slot in range(len(frame)):
            frame[slot] = _GRADIENT[slot % config.REGISTER_COUNT]


class OddEven(Animation):
    """Even slots, then odd slots."""

    def _light(self, frame: bytearray, elapsed_ms: int) -> None:
        for slot in range((elapsed_ms // config.ODD_EVEN_MS) % 2, len(frame), 2):
            frame[slot] = config.BRIGHTNESS_MAX


class Sparkle(Animation):
    """About a sixth of the slots at random values, a new set at every step."""

    def __init__(self, seed: int) -> None:
        self._generator = Generator(seed)
        self._step = -1
        self._set = bytearray()

    def _light(self, frame: bytearray, elapsed_ms: int) -> None:
        step = elapsed_ms // config.SPARKLE_STEP_MS
        if step != self._step or len(frame) != len(self._set):
            self._step = step
            self._set = bytearray(len(frame))
            for _ in range(max(len(frame) // config.SPARKLE_DIVISOR, 1)):
                self._set[self._generator.below(len(frame))] = 1 + self._generator.below(config.BRIGHTNESS_MAX)
        frame[:] = self._set


def create(name: str, seed: int) -> Animation:
    """The animation of a button label of ``config.ANIMATION_NAMES``."""
    makers = (Wake(), Draw(seed), Chase(), Breathe(), Gradient(), OddEven(), Sparkle(seed))
    return makers[config.ANIMATION_NAMES.index(name)]


def scaled(value: int, brightness: int) -> int:
    """An animation value at a brightness; a value that is not 0 does not become 0."""
    if not value:
        return 0
    return max(value * brightness // config.BRIGHTNESS_MAX, 1)


###### PRIVATE #######

def _scramble(value: int) -> int:
    """The scramble of the controller firmware, in 16-bit arithmetic."""
    value = ((value ^ (value >> 7)) * _SCRAMBLE_FIRST) & _WORD_MASK
    value = ((value ^ (value >> 5)) * _SCRAMBLE_SECOND) & _WORD_MASK
    return value ^ (value >> 9)
