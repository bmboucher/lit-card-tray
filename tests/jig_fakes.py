"""
Fake ``machine``, ``rp2`` and ``network`` modules, and MicroPython's additions to ``time`` and ``gc``, for running
the device modules of the jig firmware on the PC. ``installed`` puts them in place; ``Board`` is what they act on.
"""

import collections.abc
import contextlib
import gc
import sys
import types
import typing

import pytest

import jig_firmware

PWR_EN = 16
"""GPIO that switches the board under test on."""
DEVICE_MODULES = ("hardware", "network_link", "app")
"""Modules of the jig firmware that import the fakes, and are therefore imported anew for every test."""
TICKS_PERIOD = 1 << 30
"""MicroPython's millisecond and microsecond counters wrap after this many counts."""
INPUT_ENABLE_CLEAR_GPIO0 = 0x4003B004
"""Address of the pad register of GPIO0 in the atomic clear alias."""
I2C_RAW_INTR_STAT = 0x40090034
"""Address of the raw interrupt status of I2C0."""
I2C_CLR_TX_ABRT = 0x40090054
"""Address of the register of I2C0 whose read clears a transmit abort."""
I2C_TX_ABRT_SOURCE = 0x40090080
"""Address of the transmit abort reason of I2C0."""


def wrapped(count: int) -> int:
    """A tick count as MicroPython's counters show it."""
    return count % TICKS_PERIOD


def ticks_diff(later: int, earlier: int) -> int:
    """MicroPython's ``ticks_diff``: right only for counts less than half a period apart."""
    half = TICKS_PERIOD // 2
    return (later - earlier + half) % TICKS_PERIOD - half


class Reset(BaseException):
    """Raised by the fake ``machine.reset``, which on the Pico does not return."""


class Board:
    """Shared state of the fakes: a log of pin and peripheral operations, a clock and ADC voltages."""

    def __init__(self) -> None:
        self.log: list[tuple[str, int, object]] = []
        self.modes: dict[int, str] = {}
        self.levels: dict[int, int] = {}
        self.input_levels: dict[int, int | collections.abc.Callable[[], int]] = {}
        """Level read from a pin that is not an output (or pulling low); without an entry ``levels`` is read."""
        self.now = 0
        """Milliseconds."""
        self.extra_us = 0
        """Microseconds spent in ``sleep_us``, on top of ``now``."""
        self.sleep_us_overhead = 0
        """Added to every ``sleep_us``, to make a timed read slow."""
        self.inputs_on: set[int] = set()
        self.vbus = 4.7
        self.vsw = 4.75
        self.status_claimed: set[int] = set()
        self.capture_hangs = False
        self.machines: list[int] = []
        self.irq_enabled = True
        self.reset_cause = 1
        """What ``machine.reset_cause`` returns; 1 is ``PWRON_RESET``."""
        self.watchdog_timeout: int | None = None
        self.watchdog_feeds = 0
        self.watchdog_limit_ms = 16777
        """Longest watchdog time accepted: 16777 in MicroPython 1.29, 8388 in 1.26 to 1.28."""
        self.dma_buffer: typing.Any = None
        """Write buffer of the latest DMA transfer."""
        self.dma_remaining = 0
        """Transfers left of it."""
        self.wifi_connected = False
        self.rssi = -50
        self.address = "192.168.1.2"
        self.i2c_raw_intr = 0
        """Raw interrupt status of I2C0."""
        self.i2c_abort_source = 0
        """Transmit abort reason of I2C0, with the flush count in bits 31:23."""
        self.i2c_count: int | None = None
        """What the next ``writeto`` returns; None is the length of the data."""
        self.i2c_left_raw_intr = 0
        """``i2c_raw_intr`` after the next transfer."""
        self.i2c_left_abort_source = 0
        """``i2c_abort_source`` after the next transfer."""
        self.i2c_error: OSError | None = None
        """Raised by the next transfer."""

    def i2c_transfer(self) -> None:
        """End an I2C transfer as configured; the SDK's restart of the controller drops what the last one left."""
        self.i2c_raw_intr, self.i2c_abort_source = self.i2c_left_raw_intr, self.i2c_left_abort_source
        if self.i2c_error is not None:
            raise self.i2c_error

    def powered(self) -> bool:
        return self.levels.get(PWR_EN) == 1

    def ticks_us(self) -> int:
        return wrapped(self.now * 1000 + self.extra_us)

    def receive_debug(self, data: bytes) -> None:
        """Deliver characters as the debug capture's DMA would: one word each, the character in the top byte."""
        for value in data:
            if not self.dma_remaining:
                return
            self.dma_buffer[len(self.dma_buffer) - self.dma_remaining] = value << 24
            self.dma_remaining -= 1


@contextlib.contextmanager
def installed(monkeypatch: pytest.MonkeyPatch) -> collections.abc.Generator[Board]:
    """Install the fakes and forget the imported device modules, before and after."""
    board = Board()
    modules = (_machine_module(board), _rp2_module(board), _network_module(board))
    for module in modules:
        monkeypatch.setitem(sys.modules, module.__name__, module)
    _patch_time_and_gc(monkeypatch, board)
    _forget_device_modules()
    try:
        yield board
    finally:
        _forget_device_modules()


###### PRIVATE #######

def _forget_device_modules() -> None:
    for name in DEVICE_MODULES:
        sys.modules.pop("jig_firmware." + name, None)
        # "from jig_firmware import x" takes the attribute of the package when there is one.
        if name in dir(jig_firmware):
            delattr(jig_firmware, name)


def _patch_time_and_gc(monkeypatch: pytest.MonkeyPatch, board: Board) -> None:
    def sleep_ms(duration: int) -> None:
        board.now += duration

    def sleep_us(duration: int) -> None:
        board.extra_us += duration + board.sleep_us_overhead

    def ticks_ms() -> int:
        return wrapped(board.now)

    for function in (sleep_ms, sleep_us, ticks_ms, ticks_diff):
        monkeypatch.setattr("time." + function.__name__, function, raising=False)
    monkeypatch.setattr("time.ticks_us", board.ticks_us, raising=False)
    monkeypatch.setattr(gc, "mem_free", lambda: 200_000, raising=False)
    monkeypatch.setattr(gc, "mem_alloc", lambda: 100_000, raising=False)


def _pin_class(board: Board) -> type:
    class Pin:
        IN, OUT, OPEN_DRAIN, PULL_UP = "in", "out", "open_drain", "up"

        def __init__(self, number: int, mode: str | None = None, pull: str | None = None,
                     value: int | None = None) -> None:
            self.number = number
            if mode is not None:
                self.init(mode, pull, value=value)

        def init(self, mode: str, pull: str | None = None, value: int | None = None) -> None:
            board.modes[self.number] = mode
            board.inputs_on.add(self.number)
            if value is not None:
                board.levels[self.number] = value
            board.log.append((mode, self.number, pull if mode == self.IN else value))

        def value(self, level: int | None = None) -> int:
            if level is not None:
                board.levels[self.number] = level
                board.log.append(("value", self.number, level))
                return level
            mode = board.modes.get(self.number)
            driving = mode == self.OUT or (mode == self.OPEN_DRAIN and not board.levels.get(self.number))
            if driving or self.number not in board.input_levels:
                return board.levels.get(self.number, 0)
            source = board.input_levels[self.number]
            return source if isinstance(source, int) else source()

    return Pin


def _machine_module(board: Board) -> types.ModuleType:
    module = types.ModuleType("machine")
    vars(module).update(Pin=_pin_class(board), PWRON_RESET=1)
    vars(module).update(_peripherals(board))
    vars(module).update(_system(board))
    return module


def _peripherals(board: Board) -> dict[str, object]:
    class ADC:
        def __init__(self, pin: typing.Any) -> None:
            self.number: int = pin.number

        def read_u16(self) -> int:
            if not board.powered():
                volts = 0.0
            elif self.number == 28:
                volts = board.vbus / 2
            else:
                volts = board.vsw / 2
            return round(volts / 3.3 * 65535)

    class UART:
        def __init__(self, number: int, **settings: object) -> None:
            board.log.append(("uart", number, settings))
            board.modes[0] = board.modes[1] = "uart"

        def deinit(self) -> None:
            board.log.append(("uart_deinit", 0, None))

    class I2C:
        def __init__(self, number: int, **settings: object) -> None:
            board.log.append(("i2c", number, settings))
            board.modes[4] = board.modes[5] = "i2c"

        def readfrom(self, address: int, count: int) -> bytes:
            board.i2c_transfer()
            return bytes(count)

        def writeto(self, address: int, data: bytes) -> int:
            board.i2c_transfer()
            return len(data) if board.i2c_count is None else board.i2c_count

        def readfrom_mem(self, address: int, register: int, count: int) -> bytes:
            board.i2c_transfer()
            return bytes(count)

    class I2CTarget:
        def __init__(self, number: int, **settings: object) -> None:
            board.log.append(("i2c_target", number, settings))
            board.modes[4] = board.modes[5] = "i2c_target"

        def deinit(self) -> None:
            board.log.append(("i2c_target_deinit", 0, None))

    return {"ADC": ADC, "UART": UART, "I2C": I2C, "I2CTarget": I2CTarget}


def _system(board: Board) -> dict[str, object]:
    class Memory:
        def __getitem__(self, address: int) -> int:
            if address == I2C_RAW_INTR_STAT:
                return board.i2c_raw_intr
            if address == I2C_TX_ABRT_SOURCE:
                # mem32 returns a signed number.
                source = board.i2c_abort_source
                return source - (1 << 32) if source >= 1 << 31 else source
            assert address == I2C_CLR_TX_ABRT
            board.i2c_raw_intr &= ~0x40
            board.i2c_abort_source = 0
            board.log.append(("i2c_clear_abort", 0, None))
            return 0

        def __setitem__(self, address: int, value: int) -> None:
            assert value == 0x40
            number, remainder = divmod(address - INPUT_ENABLE_CLEAR_GPIO0, 4)
            assert remainder == 0 and 0 <= number < 30
            board.inputs_on.discard(number)
            board.log.append(("input_off", number, None))

    class WDT:
        def __init__(self, timeout: int) -> None:
            if timeout > board.watchdog_limit_ms:
                raise ValueError("timeout exceeds maximum")
            board.watchdog_timeout = timeout

        def feed(self) -> None:
            board.watchdog_feeds += 1

    def reset() -> None:
        board.log.append(("reset", 0, None))
        raise Reset

    def reset_cause() -> int:
        return board.reset_cause

    def disable_irq() -> bool:
        state, board.irq_enabled = board.irq_enabled, False
        board.log.append(("disable_irq", 0, None))
        return state

    def enable_irq(state: bool) -> None:
        board.irq_enabled = state
        board.log.append(("enable_irq", 0, None))

    return {"mem32": Memory(), "WDT": WDT, "reset": reset, "reset_cause": reset_cause,
            "disable_irq": disable_irq, "enable_irq": enable_irq}


def _rp2_module(board: Board) -> types.ModuleType:
    class StateMachine:
        def __init__(self, number: int) -> None:
            if number in board.status_claimed:
                raise ValueError("StateMachine claimed by external resource")
            board.machines.append(number)

        def init(self, program: object, **settings: object) -> None:
            board.log.append(("sm_init", 0, settings))

        def active(self, on: int) -> None:
            board.log.append(("sm_active", on, None))

    class DMA:
        @property
        def count(self) -> int:
            return board.dma_remaining

        def pack_ctrl(self, **fields: object) -> dict[str, object]:
            return fields

        def config(self, **settings: typing.Any) -> None:
            board.dma_buffer = settings.get("write")
            board.dma_remaining = settings.get("count", 0)
            board.log.append(("dma", 0, settings))

        def active(self, on: int | None = None) -> bool:
            return board.capture_hangs

    def asm_pio(**settings: object) -> collections.abc.Callable[[object], object]:
        return lambda program: program

    module = types.ModuleType("rp2")
    vars(module).update(asm_pio=asm_pio, PIO=types.SimpleNamespace(SHIFT_RIGHT=1), StateMachine=StateMachine,
                        DMA=DMA)
    return module


def _network_module(board: Board) -> types.ModuleType:
    class WLAN:
        PM_NONE = 0x10

        def __init__(self, interface: int) -> None:
            self.attempts = 0

        def active(self, on: bool) -> None:
            board.log.append(("wlan_active", 0, on))

        def config(self, **settings: object) -> None:
            board.log.append(("wlan_config", 0, settings))

        def isconnected(self) -> bool:
            return board.wifi_connected

        def connect(self, ssid: str, password: str) -> None:
            board.log.append(("connect", 0, ssid))

        def disconnect(self) -> None:
            board.log.append(("disconnect", 0, None))

        def ifconfig(self) -> tuple[str, str, str, str]:
            return board.address, "255.255.255.0", "192.168.1.1", "192.168.1.1"

        def status(self, parameter: str) -> int:
            assert parameter == "rssi"
            return board.rssi

    def hostname(name: str) -> None:
        board.log.append(("hostname", 0, name))

    module = types.ModuleType("network")
    vars(module).update(STA_IF=0, WLAN=WLAN, hostname=hostname)
    return module
