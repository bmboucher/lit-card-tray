# type: ignore  # runs under MicroPython, whose modules and built-ins differ from those the type checker knows
"""
``machine``, ``rp2``, ``network`` and ``socket`` for the MicroPython process, and an ``os`` whose rename replaces an
existing file as the Pico's LittleFS does (the Windows port's does not). ``BOARD`` is what they act on; the fake clock
of ``fake_time`` is installed only for tests of the code that uses ``time`` itself.
"""

import builtins
import os
import sys

import codec

_real_open = open
_real_os = os
_real_time = __import__("time")

PWR_EN = 16


class Board:
    def __init__(self):
        self.log = []
        self.modes = {}
        self.levels = {}
        self.inputs = {}
        """Level of a pin that is not driving: an int, or a list consumed one value per read."""
        self.now = 1000
        self.extra_us = 0
        self.sleep_us_overhead = 0
        self.vbus = 4.7
        self.vsw = 4.75
        self.adc = {}
        """Volts at an ADC pin, replacing vbus and vsw."""
        self.claimed = []
        self.capture_hangs = False
        self.reset_cause = 1
        self.irq = True
        self.wdt_timeout = None
        self.wdt_feeds = 0
        self.dma_buffer = None
        self.dma_left = 0
        self.sample = 0
        """Value that a sampling DMA writes."""
        self.connected = False
        self.rssi_error = False
        self.sleeps = 0
        self.stop_after = None
        """Raise KeyboardInterrupt at this many calls of sleep_ms."""
        self.on_sleep = None
        self.on_reset = None
        self.registers = {}
        """What a read of mem32 returns at an address; 0 without an entry."""

    def powered(self):
        return self.levels.get(PWR_EN) == 1


BOARD = Board()


class Pin:
    IN, OUT, OPEN_DRAIN, PULL_UP = "in", "out", "open_drain", "up"

    def __init__(self, number, mode=None, pull=None, value=None):
        self.number = number
        if mode is not None:
            self.init(mode, pull, value=value)

    def init(self, mode, pull=None, value=None):
        BOARD.modes[self.number] = mode
        if value is not None:
            BOARD.levels[self.number] = value
        BOARD.log.append((mode, self.number, pull if mode == "in" else value))

    def value(self, level=None):
        if level is not None:
            BOARD.levels[self.number] = level
            BOARD.log.append(("value", self.number, level))
            return level
        mode = BOARD.modes.get(self.number)
        driving = mode == "out" or (mode == "open_drain" and not BOARD.levels.get(self.number))
        if driving or self.number not in BOARD.inputs:
            return BOARD.levels.get(self.number, 0)
        return BOARD.inputs[self.number]


class ADC:
    def __init__(self, pin):
        self.number = pin.number

    def read_u16(self):
        if self.number in BOARD.adc:
            volts = BOARD.adc[self.number]
        elif not BOARD.powered():
            volts = 0.0
        else:
            volts = (BOARD.vbus if self.number == 28 else BOARD.vsw) / 2
        return int(volts / 3.3 * 65535 + 0.5)


class Peripheral:
    def __init__(self, kind, number, settings):
        self.kind = kind
        BOARD.log.append((kind, number, settings))

    def deinit(self):
        BOARD.log.append((self.kind + "_deinit", 0, None))


def UART(number, **settings):
    return Peripheral("uart", number, settings)


class I2CController(Peripheral):
    def writeto(self, address, data):
        return len(data)

    def readfrom(self, address, count):
        return bytes(count)

    def readfrom_mem(self, address, register, count):
        return bytes(count)


def I2C(number, **settings):
    return I2CController("i2c", number, settings)


def I2CTarget(number, **settings):
    return Peripheral("i2c_target", number, settings)


class Mem32:
    def __getitem__(self, address):
        return BOARD.registers.get(address, 0)

    def __setitem__(self, address, value):
        BOARD.log.append(("mem32", address, value))


class WDT:
    def __init__(self, timeout):
        BOARD.wdt_timeout = timeout

    def feed(self):
        BOARD.wdt_feeds += 1


class Machine:
    Pin = Pin
    ADC = ADC
    WDT = WDT
    PWRON_RESET = 1

    def __init__(self):
        self.UART = UART
        self.I2C = I2C
        self.I2CTarget = I2CTarget
        self.mem32 = Mem32()

    def reset(self):
        BOARD.log.append(("reset", 0, None))
        if BOARD.on_reset is not None:
            BOARD.on_reset()
        raise codec.Reset()

    def reset_cause(self):
        return BOARD.reset_cause

    def disable_irq(self):
        state, BOARD.irq = BOARD.irq, False
        return state

    def enable_irq(self, state):
        BOARD.irq = state


class StateMachine:
    def __init__(self, number):
        if number in BOARD.claimed:
            raise ValueError("StateMachine claimed by external resource")
        self.number = number

    def init(self, program, **settings):
        BOARD.log.append(("sm_init", self.number, settings["freq"]))

    def active(self, on):
        BOARD.log.append(("sm_active", self.number, on))


class DMA:
    @property
    def count(self):
        return BOARD.dma_left

    def pack_ctrl(self, **fields):
        return fields

    def config(self, **settings):
        BOARD.dma_buffer = settings["write"]
        BOARD.dma_left = settings["count"]
        BOARD.log.append(("dma", 0, settings["ctrl"]))
        # A sampling transfer (16 bit samples) ends at once; a character capture is filled by receive_debug.
        if BOARD.dma_buffer is not None and len(BOARD.dma_buffer) != BOARD.dma_left:
            for index in range(len(BOARD.dma_buffer)):
                BOARD.dma_buffer[index] = BOARD.sample

    def active(self, on=None):
        return BOARD.capture_hangs


def receive_debug(data):
    """Characters as the capture's DMA delivers them: one word each, the character in the top byte."""
    for value in data:
        if not BOARD.dma_left:
            return
        BOARD.dma_buffer[len(BOARD.dma_buffer) - BOARD.dma_left] = value << 24
        BOARD.dma_left -= 1


class Rp2:
    StateMachine = StateMachine
    DMA = DMA

    class PIO:
        SHIFT_RIGHT = 1

    def asm_pio(self, **settings):
        # The program bodies are PIO assembly and are never executed by Python.
        return lambda program: program


class Wlan:
    PM_NONE = 0x10

    def __init__(self, interface):
        BOARD.log.append(("wlan", interface, None))

    def active(self, on):
        BOARD.log.append(("wlan_active", 0, on))

    def config(self, **settings):
        BOARD.log.append(("wlan_config", 0, settings))

    def isconnected(self):
        return BOARD.connected

    def connect(self, ssid, password):
        BOARD.log.append(("connect", 0, ssid))

    def ifconfig(self):
        return "192.168.1.2", "255.255.255.0", "192.168.1.1", "192.168.1.1"

    def status(self, parameter):
        if BOARD.rssi_error:
            raise OSError(1)
        return -50


class Network:
    STA_IF = 0
    WLAN = Wlan

    def hostname(self, name):
        BOARD.log.append(("hostname", 0, name))


#### Sockets ####

class Net:
    pending = []
    """Requests that wait to be accepted: [data, chunk size, close after the data]."""
    sent = []
    """What each accepted client received, as a list of bytearray."""
    bind_error = False
    on_transfer = None
    """Called at every recv and send, for a clock that moves while data does."""


class Client:
    def __init__(self, data, chunk, ends):
        self.data = data
        self.chunk = chunk
        self.ends = ends
        self.received = bytearray()
        Net.sent.append(self.received)

    def settimeout(self, seconds):
        pass

    def recv(self, count):
        if Net.on_transfer is not None:
            Net.on_transfer()
        count = min(count, self.chunk)
        piece, self.data = self.data[:count], self.data[count:]
        if not piece and not self.ends:
            raise OSError(110)
        return piece

    def sendall(self, data):
        if Net.on_transfer is not None:
            Net.on_transfer()
        self.received.extend(data)

    def close(self):
        pass


class Listener:
    def __init__(self, family, kind):
        pass

    def setsockopt(self, level, option, value):
        pass

    def bind(self, address):
        if Net.bind_error:
            raise OSError(98)

    def listen(self, backlog):
        pass

    def settimeout(self, seconds):
        pass

    def accept(self):
        if not Net.pending:
            raise OSError(11)
        return Client(*Net.pending.pop(0)), ("192.168.1.9", 1234)

    def close(self):
        pass


class Socket:
    AF_INET, SOCK_STREAM, SOL_SOCKET, SO_REUSEADDR = 2, 1, 1, 4
    socket = Listener


#### os and time ####

class Os:
    def __init__(self):
        for name in ("listdir", "stat", "mkdir", "remove", "rmdir", "urandom", "chdir", "getcwd"):
            setattr(self, name, getattr(_real_os, name))

    def rename(self, source, target):
        try:
            _real_os.remove(target)
        except OSError:
            pass
        _real_os.rename(source, target)


class Time:
    """The clock of ``BOARD``; counters wrap as MicroPython's do."""

    def sleep_ms(self, duration):
        BOARD.now += duration
        BOARD.sleeps += 1
        if BOARD.on_sleep is not None:
            BOARD.on_sleep()
        if BOARD.stop_after is not None and BOARD.sleeps >= BOARD.stop_after:
            BOARD.stop_after = None
            raise KeyboardInterrupt

    def sleep(self, seconds):
        BOARD.log.append(("sleep", seconds, None))

    def sleep_us(self, duration):
        BOARD.extra_us += duration + BOARD.sleep_us_overhead

    def ticks_ms(self):
        return BOARD.now % (1 << 30)

    def ticks_us(self):
        return (BOARD.now * 1000 + BOARD.extra_us) % (1 << 30)

    def ticks_diff(self, later, earlier):
        return _real_time.ticks_diff(later, earlier)


def _open(path, mode="r", *args, **settings):
    # Host ports of MicroPython (extmod/vfs_posix_file.c) allocate the file object, with its finaliser, before they
    # open the file: a failed open leaves an object whose finaliser closes descriptor 0, the pipe from the test.
    # The Pico's LittleFS has its own file objects. So fail here, without reaching the real open.
    writes = "w" in mode or "a" in mode
    checked = path.rsplit("/", 1)[0] if writes and "/" in path else None if writes else path
    if checked is not None and bool(_real_os.stat(checked)[0] & 0x4000) != writes:
        raise OSError(2)
    return _real_open(path, mode, *args, **settings)


def install():
    """Put the fake modules in place, before any module of the program is imported."""
    builtins.open = _open
    sys.modules["machine"] = Machine()
    sys.modules["rp2"] = Rp2()
    sys.modules["network"] = Network()
    sys.modules["socket"] = Socket()
    sys.modules["os"] = Os()


def root():
    """The folder that stands for the root of the Pico."""
    return _real_os.getcwd()


def mount_slots():
    """Make ``/app_a`` and ``/app_b``, which main.py puts on the path, the slot folders."""
    for slot in ("app_a", "app_b"):
        if slot not in _real_os.listdir("."):
            _real_os.mkdir(slot)
        _real_os.mount(_real_os.VfsPosix(_real_os.getcwd() + "/" + slot), "/" + slot)


def fake_time():
    """Replace ``time`` for the modules imported from now on."""
    sys.modules["time"] = Time()
