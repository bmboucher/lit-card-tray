"""Fake screen, touch, clock and tray bus for the bench tester; the bus carries simulated driver boards."""

from tester_firmware import app, config

_PAST_END = config.REGISTER_COUNT
_TICKS_PERIOD = 1 << 30


class FakeBoard:
    """The register rules of firmware/README.md."""

    def __init__(self) -> None:
        self.registers = bytearray(config.REGISTER_COUNT)
        self.pointer = 0
        self.present = True
        self.acknowledged_limit: int | None = None
        """When set, the bytes after this many are not acknowledged."""

    def write(self, data: bytes) -> int:
        """Take one write transaction; returns the number of acknowledged bytes."""
        limit = len(data) if self.acknowledged_limit is None else min(self.acknowledged_limit, len(data))
        if not limit:
            return 0
        self.pointer = min(data[0], _PAST_END)
        if data[0] == config.FILL_COMMAND and limit > 1:
            self.registers[:] = data[1:2] * config.REGISTER_COUNT
            return 2
        for count in range(1, limit):
            if self.pointer >= _PAST_END:
                return count
            self.registers[self.pointer] = data[count]
            self.pointer += 1
        return limit


class FakeBus:
    """``machine.I2C`` with driver boards on it."""

    def __init__(self, *addresses: int) -> None:
        self.boards = {address: FakeBoard() for address in addresses}
        self.writes: list[tuple[int, bytes]] = []
        """Every write transaction that was acknowledged."""

    def frames(self, address: int) -> list[bytes]:
        """The frames written to one address."""
        return [data[1:] for target, data in self.writes if target == address and len(data) > 2]

    def readfrom(self, address: int, count: int) -> bytes:
        board = self._board(address)
        data = bytes(board.registers[board.pointer:board.pointer + count])
        board.pointer = min(board.pointer + count, _PAST_END)
        return data + b"\xff" * (count - len(data))

    def writeto(self, address: int, data: bytes | bytearray) -> int:
        if address == config.ALL_BOARDS_ADDRESS:
            present = [board for board in self.boards.values() if board.present]
            if not present:
                raise OSError(5, "EIO")
            acknowledged = max(board.write(bytes(data)) for board in present)
        else:
            acknowledged = self._board(address).write(bytes(data))
        self.writes.append((address, bytes(data)))
        return acknowledged

    def readfrom_mem(self, address: int, register: int, count: int) -> bytes:
        self._board(address).pointer = register
        return self.readfrom(address, count)

    def _board(self, address: int) -> FakeBoard:
        board = self.boards.get(address)
        if board is None or not board.present:
            raise OSError(5, "EIO")
        return board


class FakeLcd:
    """Records what is drawn."""

    def __init__(self) -> None:
        self.rects: list[tuple[int, int, int, int, int]] = []
        self.texts: list[tuple[str, int, int]] = []

    def rect(self, x: int, y: int, width: int, height: int, color: int) -> None:
        assert x >= 0 and y >= 0 and width >= 0 and x + width <= config.WIDTH and y + height <= config.HEIGHT
        self.rects.append((x, y, width, height, color))

    def text(self, string: str, x: int, y: int, foreground: int, background: int, scale: int) -> None:
        assert x >= 0 and x + len(string) * config.GLYPH_PX * scale <= config.WIDTH
        self.texts.append((string, x, y))

    def clear(self) -> None:
        """Forget what was drawn."""
        self.rects.clear()
        self.texts.clear()


class FakeTouch:
    """The finger is where ``point`` says."""

    def __init__(self) -> None:
        self.point: tuple[int, int] | None = None

    def read(self) -> tuple[int, int] | None:
        return self.point


class FakeClock:
    """Time that passes only in ``sleep_ms``; the counter wraps as MicroPython's does."""

    def __init__(self, start: int = _TICKS_PERIOD - 500) -> None:
        self.now = start

    def sleep_ms(self, duration_ms: int) -> None:
        self.now += duration_ms

    def ticks_ms(self) -> int:
        return self.now % _TICKS_PERIOD

    def ticks_diff(self, later: int, earlier: int) -> int:
        half = _TICKS_PERIOD // 2
        return (later - earlier + half) % _TICKS_PERIOD - half


class Rig:
    """An app on the fakes, with helpers that act like a user."""

    def __init__(self, *addresses: int) -> None:
        self.bus = FakeBus(*addresses)
        self.lcd = FakeLcd()
        self.touch = FakeTouch()
        self.clock = FakeClock()
        self.app = app.App(self.lcd, self.touch, self.bus, self.clock)
        self.app.start()
        self.tick()

    def tick(self, count: int = 1) -> None:
        """Run ``count`` ticks."""
        for _ in range(count):
            self.clock.sleep_ms(config.TICK_MS)
            self.app.tick()

    def run_ms(self, duration_ms: int) -> None:
        """Run for a time."""
        self.tick(duration_ms // config.TICK_MS)

    def tap(self, rect: tuple[int, int, int, int]) -> None:
        """Touch the middle of a rectangle and lift the finger."""
        self.touch.point = (rect[0] + rect[2] // 2, rect[1] + rect[3] // 2)
        self.tick()
        self.touch.point = None
        self.tick(config.RELEASE_TICKS)

    def registers(self, address: int = config.ADDRESSES[0]) -> list[int]:
        """Registers of one simulated board."""
        return list(self.bus.boards[address].registers)
