"""I2C register access of the driver board under test (see firmware/README.md, "I2C protocol")."""

TYPE_CHECKING = False
if TYPE_CHECKING:
    from jig_firmware import interfaces  # pyright: ignore[reportMissingModuleSource]

ADDRESSES = tuple(range(0x20, 0x28))
"""Addresses selectable with the three solder jumpers."""
BASE_ADDRESS = ADDRESSES[0]
"""Address with all jumpers open."""
REGISTER_COUNT = 24
"""One brightness register per slot."""


def probe(bus: "interfaces.I2cBus") -> list[int]:
    """The addresses that answer a one byte read."""
    found: list[int] = []
    for address in ADDRESSES:
        try:
            bus.readfrom(address, 1)
        except OSError:
            continue
        found.append(address)
    return found


class DriverClient:
    """Register reads and writes of one driver board."""

    def __init__(self, bus: "interfaces.I2cBus", address: int) -> None:
        self.address = address
        """I2C address of the board."""
        self._bus = bus

    def read(self, register: int, count: int) -> bytes:
        """Read ``count`` registers starting at ``register``."""
        return self._bus.readfrom_mem(self.address, register, count)

    def read_all(self) -> bytes:
        """Read the 24 registers."""
        return self.read(0, REGISTER_COUNT)

    def write(self, register: int, values: bytes) -> None:
        """Write registers starting at ``register``; raises OSError when any byte is not acknowledged."""
        # On the RP2350 a NACKed data byte raises nothing; only the returned number of ACKs shows it.
        data = bytes((register,)) + values
        acknowledged = self._bus.writeto(self.address, data)
        if acknowledged < len(data):
            raise OSError("NACK after {} of {} bytes".format(acknowledged, len(data)))

    def pointer_is_refused(self, pointer: int) -> bool:
        """True when a write of this register pointer is not acknowledged."""
        try:
            self.write(pointer, b"")
        except OSError:
            return True
        return False

    def light_only(self, slot: int, brightness: int) -> None:
        """Set one slot to a brightness and every other slot to 0, in one write."""
        values = bytearray(REGISTER_COUNT)
        values[slot] = brightness
        self.write(0, bytes(values))

    def fill(self, brightness: int) -> None:
        """Set every slot to the same brightness."""
        self.write(0, bytes((brightness,)) * REGISTER_COUNT)
