# type: ignore  # runs under MicroPython, whose modules and built-ins differ from those the type checker knows
"""
MicroPython side of the values that cross between the two processes, and the proxies of the host's objects. Bytes,
bytearrays and tuples keep their types; sample buffers arrive as real ``array.array`` objects and I2C target memory is
written into the device's own bytearray.
"""

import array
import binascii
import struct
import sys

rpc = None
CLOCK = []
"""
The tick count and the over-current state after the latest call of the host. The simulator changes only in calls, so
reading them needs no further one; a controller run would otherwise take 20000.
"""
TARGETS = {}
"""The bytearray of each open I2C target, by the key the host knows it by."""


def encode(value):
    if isinstance(value, float):
        return {"$f": binascii.hexlify(struct.pack("<d", value)).decode()}
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, bytearray):
        return {"$ba": binascii.hexlify(value).decode()}
    if isinstance(value, (bytes, memoryview)):
        return {"$b": binascii.hexlify(value).decode()}
    if isinstance(value, tuple):
        return {"$t": [encode(item) for item in value]}
    if isinstance(value, list):
        return [encode(item) for item in value]
    if isinstance(value, dict):
        return {"$d": [[encode(key), encode(item)] for key, item in value.items()]}
    raise TypeError("cannot send a " + type(value).__name__)


def decode(value):
    if isinstance(value, list):
        return [decode(item) for item in value]
    if not isinstance(value, dict):
        return value
    if "$f" in value:
        return struct.unpack("<d", binascii.unhexlify(value["$f"]))[0]
    if "$b" in value:
        return binascii.unhexlify(value["$b"])
    if "$ba" in value:
        return bytearray(binascii.unhexlify(value["$ba"]))
    if "$t" in value:
        return tuple([decode(item) for item in value["$t"]])
    if "$samples" in value:
        return array.array("H", binascii.unhexlify(value["$samples"]))
    if "$uart" in value:
        return Uart(value["$uart"])
    if "$i2c" in value:
        return I2c(value["$i2c"])
    return {decode(key): decode(item) for key, item in value["$d"]}


class Reset(BaseException):
    """``machine.reset`` or ``jig.restart``, which do not return on the Pico."""


def throw(description):
    name, args = description
    args = decode(args)
    if name == "OverCurrentError":
        raise sys.modules["jig_firmware.checks"].OverCurrentError(*args)
    kinds = {"OSError": OSError, "RuntimeError": RuntimeError, "ValueError": ValueError,
             "AssertionError": AssertionError, "Reset": Reset, "KeyboardInterrupt": KeyboardInterrupt}
    raise kinds[name](*args)


class Remote:
    """A host object; every method call is forwarded."""

    def __init__(self, key):
        self._key = key

    def __getattr__(self, name):
        def call(*args):
            return rpc(self._key, name, *args)
        return call


class Uart(Remote):
    def init(self, *, baudrate, bits, parity, stop):
        rpc(self._key, "init", {"baudrate": baudrate, "bits": bits, "parity": parity, "stop": stop})


class I2c(Remote):
    pass


class Jig(Remote):
    """The ``Jig`` interface around the simulator of the host."""

    def __init__(self):
        super().__init__("jig")

    def ticks_ms(self):
        return CLOCK[0] if CLOCK else rpc("jig", "ticks_ms")

    def check_current(self):
        if not CLOCK or CLOCK[1]:
            rpc("jig", "check_current")

    def ticks_diff(self, later, earlier):
        # A pure function of its arguments, so it needs no trip to the host.
        return (later - earlier + (1 << 29)) % (1 << 30) - (1 << 29)

    def power_on(self, vsw_reference=None, capture_debug=False):
        return rpc("jig", "power_on", vsw_reference, capture_debug)

    def open_i2c_target(self, address, memory):
        key = "target{}".format(address)
        TARGETS[key] = memory
        return rpc("jig", "open_i2c_target", address, memory)
