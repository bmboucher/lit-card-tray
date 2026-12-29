"""State of the SLOTS screen: which slots of which board are lit, the brightness and the SOLO toggle."""

from tester_firmware import config


class ManualState:
    """
    Lit slots are kept per address, so they stay with their board when boards are found or lost. The brightness is
    one value for all lit slots and for the animations.
    """

    def __init__(self) -> None:
        self.brightness = config.BRIGHTNESS_MAX
        """Brightness of every lit slot, 1 to 255."""
        self.is_solo = False
        """True when a tap lights one slot alone."""
        self._lit = {address: bytearray(config.REGISTER_COUNT) for address in config.ADDRESSES}

    def is_lit(self, address: int, slot: int) -> bool:
        """Whether the slot of the board is on."""
        return bool(self._lit[address][slot])

    def tap(self, address: int, slot: int) -> None:
        """Toggle a slot; with SOLO, light it alone, or switch it off when it is the only lit one."""
        if not self.is_solo:
            self._lit[address][slot] ^= 1
            return
        was_alone = self.is_lit(address, slot) and sum(sum(lit) for lit in self._lit.values()) == 1
        for other in config.ADDRESSES:
            self.all_off(other)
        self._lit[address][slot] = 0 if was_alone else 1

    def toggle_solo(self) -> None:
        """Switch SOLO on or off; the lit slots stay as they are."""
        self.is_solo = not self.is_solo

    def all_on(self, address: int) -> None:
        """Light every slot of the board."""
        self._lit[address][:] = bytes((1,)) * config.REGISTER_COUNT

    def all_off(self, address: int) -> None:
        """Switch every slot of the board off."""
        self._lit[address][:] = bytes(config.REGISTER_COUNT)

    def set_brightness(self, value: int) -> None:
        """Set the brightness, limited to its range."""
        self.brightness = min(max(value, config.BRIGHTNESS_MIN), config.BRIGHTNESS_MAX)

    def frame_into(self, address: int, frame: bytearray) -> None:
        """Write the 24 bytes of the board into ``frame``."""
        lit = self._lit[address]
        for slot in range(config.REGISTER_COUNT):
            frame[slot] = self.brightness if lit[slot] else 0
