"""The driver boards on the I2C bus (see firmware/README.md, "I2C protocol")."""

from tester_firmware import config

TYPE_CHECKING = False
if TYPE_CHECKING:
    from tester_firmware import interfaces  # pyright: ignore[reportMissingModuleSource]


class Trays:
    """Scan, frame writes and register reads of every driver board; a board is named by its index in ``addresses``."""

    def __init__(self, bus: "interfaces.I2cBus") -> None:
        self.addresses: list[int] = []
        """Addresses found by the last ``scan``, ascending."""
        self._bus = bus
        # Register pointer 0 followed by the 24 brightness bytes; reused for every frame.
        self._message = bytearray(1 + config.REGISTER_COUNT)

    def scan(self) -> list[int]:
        """Find the boards that answer a one byte read."""
        found: list[int] = []
        for address in config.ADDRESSES:
            try:
                self._bus.readfrom(address, 1)
            except OSError:
                continue
            found.append(address)
        self.addresses = found
        return found

    def write_frame(self, index: int, frame: "bytes | bytearray") -> None:
        """Set the 24 registers of one board; raises OSError when any byte is not acknowledged."""
        if len(frame) != config.REGISTER_COUNT:
            raise ValueError("a frame has {} bytes".format(config.REGISTER_COUNT))
        self._message[1:] = frame
        self._write(self.addresses[index], self._message)

    def read_registers(self, index: int) -> bytes:
        """The 24 registers of one board."""
        return self._bus.readfrom_mem(self.addresses[index], 0, config.REGISTER_COUNT)

    def blank_all(self) -> None:
        """Switch every slot of every board off; raises OSError when no board acknowledges."""
        self._write(config.ALL_BOARDS_ADDRESS, bytes((config.FILL_COMMAND, 0)))

    ###### PRIVATE #######

    def _write(self, address: int, data: "bytes | bytearray") -> None:
        # On the RP2350 a NACKed data byte raises nothing; only the number of acknowledged bytes that the bus returns
        # shows it.
        acknowledged = self._bus.writeto(address, data)
        if acknowledged < len(data):
            raise OSError("NACK after {} of {} bytes".format(acknowledged, len(data)))
