"""
A simulated test jig with a driver board in it, for the tests of the jig firmware. The behaviour of the board is
written from the specifications (the UPDI and NVMCTRL descriptions, firmware/README.md and regmap.c, the
charlieplexing table of the README and jig_pinout.md), not by calling the code under test.

Only the over-current exception class is taken from the firmware, because the suite catches it by type.
"""

import collections.abc
import pathlib

from jig_firmware import checks

IMAGE = bytes((index * 7 + 3) & 0xFF for index in range(700))
"""A flash image of a few pages, the last one partly filled."""

SLOT_LINES: tuple[tuple[str, str], ...] = tuple(
    (prefix + anode, prefix + cathode)
    for prefix in ("L", "P")
    for anode, cathode in ("01", "02", "03", "10", "12", "13", "20", "21", "23", "30", "31", "32"))
"""(anode, cathode) of slots 0 to 23, copied from the table in the README."""

_LINE_ORDER = ("L0", "P0", "L1", "P1", "L2", "P2", "L3", "P3")
_FLASH_START = 0x4000
_FLASH_SIZE = 48 * 1024
_PAGE = 128
_FRAME_US = 1_000_000 / 60
_SAMPLE_US = 20
_SAMPLES = 3000
_LED_PULSE_MS = (5, 205)


class Faults:
    """What is wrong with the simulated board; everything is fine by default."""

    def __init__(self) -> None:
        self.stuck_high: set[str] = set()
        self.stuck_low: set[str] = set()
        self.open_lines: set[str] = set()
        self.shorted: list[tuple[str, str]] = []
        self.swapped_slots: set[int] = set()
        self.board_missing = False
        self.short_circuit = False
        self.powered_externally = False
        self.locked = False
        self.signature = b"\x1e\x96\x50"
        self.fuses = {0x1282: 0x02, 0x1287: 0x00, 0x1288: 0x00}
        self.corrupt_flash_offset: int | None = None
        self.no_echo = False
        self.wrong_echo = False
        self.nfault_stuck_low = False
        self.answering_address: int | None = None


class RegisterMap:
    """The I2C register rules of regmap.c."""

    def __init__(self) -> None:
        self.values = bytearray(24)
        self.pointer = 0
        self._expecting_pointer = False

    def begin_write(self) -> None:
        self._expecting_pointer = True

    def write_byte(self, value: int) -> bool:
        if self._expecting_pointer:
            self._expecting_pointer = False
            self.pointer = min(value, 24)
            return value < 24
        if self.pointer >= 24:
            return False
        self.values[self.pointer] = value
        self.pointer += 1
        return True

    def read_byte(self) -> int:
        if self.pointer >= 24:
            return 0xFF
        value = self.values[self.pointer]
        self.pointer += 1
        return value


class Chip:
    """The ATmega4808 as seen over UPDI: keys, reset, lock, NVMCTRL, page buffer and flash."""

    def __init__(self, faults: Faults) -> None:
        self.faults = faults
        self.flash = bytearray(b"\xff" * _FLASH_SIZE)
        self.locked = faults.locked
        if faults.locked:
            self.flash[:4] = b"\x00\x00\x00\x00"
        self.responses = bytearray()
        self.page_buffer: dict[int, int] = {}
        self.erase_count = 0
        self.fuse_writes = 0
        self.disabled = False
        self.enabled = False
        self.control_a = 0
        self.programming = False
        self.program_key = False
        self.erase_key = False
        self.reset_held = False
        self.pointer = 0
        self.repeat = 0
        self.write_error = False
        self._breaks = 0
        self._decoder = self._decode()
        next(self._decoder)

    def power_cycle(self) -> None:
        self.disabled = self.enabled = self.programming = False
        self.program_key = self.erase_key = self.reset_held = False
        self._breaks = 0

    def receive_break(self) -> None:
        self._breaks += 1
        if self._breaks >= 2:
            self.enabled = True
            self.disabled = False
        self._decoder = self._decode()
        next(self._decoder)

    def receive(self, value: int) -> None:
        if self.enabled and not self.disabled:
            self._decoder.send(value)

    ###### PRIVATE #######

    def _decode(self) -> collections.abc.Generator[None, int, None]:
        while True:
            if (yield) != 0x55:
                continue
            opcode = yield
            if opcode & 0xF0 == 0x80:
                self.responses.append(self._load_control(opcode & 0x0F))
            elif opcode & 0xF0 == 0xC0:
                self._store_control(opcode & 0x0F, (yield))
            elif opcode == 0x04:
                address = (yield) | (yield) << 8
                if not self.locked:
                    self.responses.append(self._read(address))
            elif opcode == 0x44:
                address = (yield) | (yield) << 8
                self._ack()
                self._write(address, (yield))
                self._ack()
            elif opcode == 0x69:
                self.pointer = (yield) | (yield) << 8
                self._ack()
            elif opcode == 0x24:
                for _ in range(self.repeat + 1):
                    self.responses.append(self._read(self.pointer))
                    self.pointer += 1
                self.repeat = 0
            elif opcode == 0x65:
                for _ in range(self.repeat + 1):
                    for _ in range(2):
                        self._write(self.pointer, (yield))
                        self.pointer += 1
                    self._ack()
                self.repeat = 0
            elif opcode == 0xA0:
                self.repeat = yield
            elif opcode == 0xE0:
                key = bytearray()
                for _ in range(8):
                    key.append((yield))
                self.program_key |= bytes(key) == b" gorPMVN"
                self.erase_key |= bytes(key) == b"esarEMVN"

    def _ack(self) -> None:
        if not self.control_a & 0x08:
            self.responses.append(0x40)

    def _load_control(self, register: int) -> int:
        if register == 0x00:
            return 0x30
        if register == 0x07:
            return (0x10 if self.program_key else 0) | (0x08 if self.erase_key else 0)
        if register == 0x0B:
            return (0x01 if self.locked else 0) | (0x08 if self.programming else 0)
        return 0

    def _store_control(self, register: int, value: int) -> None:
        if register == 0x02:
            self.control_a = value
        elif register == 0x03 and value & 0x04:
            self.disabled = True
            self.enabled = False
            self._breaks = 0
        elif register == 0x08 and value == 0x59:
            self.reset_held = True
            self.programming = False
        elif register == 0x08 and value == 0 and self.reset_held:
            self.reset_held = False
            if self.erase_key:
                self._erase()
                self.locked = False
                self.erase_key = False
            elif self.program_key and not self.locked:
                self.programming = True
                self.program_key = False

    def _erase(self) -> None:
        self.flash[:] = b"\xff" * _FLASH_SIZE
        self.erase_count += 1

    def _read(self, address: int) -> int:
        if 0x1100 <= address < 0x1103:
            return self.faults.signature[address - 0x1100]
        if address in self.faults.fuses:
            return self.faults.fuses[address]
        if address == 0x1002:
            return 0x04 if self.write_error else 0
        if _FLASH_START <= address < _FLASH_START + _FLASH_SIZE:
            return self.flash[address - _FLASH_START]
        return 0

    def _write(self, address: int, value: int) -> None:
        if 0x1280 <= address < 0x128B:
            self.fuse_writes += 1
        elif address == 0x1000:
            self._nvm_command(value)
        elif _FLASH_START <= address < _FLASH_START + _FLASH_SIZE:
            self.page_buffer[address - _FLASH_START] = value

    def _nvm_command(self, command: int) -> None:
        if not self.programming:
            self.write_error = True
        elif command == 4:
            self.page_buffer.clear()
        elif command == 5:
            self._erase()
        elif command == 1:
            assert len({offset // _PAGE for offset in self.page_buffer}) == 1, "page buffer spans two pages"
            for offset, value in self.page_buffer.items():
                self.flash[offset] &= value
                if offset == self.faults.corrupt_flash_offset:
                    self.flash[offset] ^= 0x01
            self.page_buffer.clear()


class Uart:
    """UART0 with TX and RX joined on the UPDI line."""

    def __init__(self, faults: Faults, chip: Chip) -> None:
        self.faults = faults
        self.chip = chip
        self.received = bytearray()
        self.format = (115200, 8, 0, 2)

    def init(self, *, baudrate: int, bits: int, parity: int, stop: int) -> None:
        self.format = (baudrate, bits, parity, stop)

    def write(self, data: bytes) -> int:
        assert self.format == (115200, 8, 0, 2), "UPDI data must be sent at 115200 8E2"
        if self.faults.no_echo:
            return len(data)
        echo = bytearray(data)
        if self.faults.wrong_echo:
            echo[0] ^= 0xFF
        self.received += echo
        if not self.faults.board_missing:
            for value in data:
                self.chip.receive(value)
                self.received += self.chip.responses
                self.chip.responses.clear()
        return len(data)

    def read(self, count: int) -> bytes | None:
        data = bytes(self.received[:count])
        del self.received[:count]
        return data or None

    def any(self) -> int:
        return len(self.received)

    def sendbreak(self) -> None:
        assert self.format[0] == 300, "the break must be long"
        if not self.faults.board_missing:
            self.chip.receive_break()


class I2cBus:
    """The I2C bus with the driver board as its only client."""

    def __init__(self, jig: "SimulatedJig") -> None:
        self.jig = jig

    def readfrom(self, address: int, count: int) -> bytes:
        self._address(address)
        return bytes(self.jig.registers.read_byte() for _ in range(count))

    def writeto(self, address: int, data: bytes) -> int:
        """Like the RP2350: returns the number of acknowledged bytes; a NACKed data byte raises nothing."""
        self._address(address)
        registers = self.jig.registers
        registers.begin_write()
        for count, value in enumerate(data):
            if not registers.write_byte(value):
                return count
        return len(data)

    def readfrom_mem(self, address: int, register: int, count: int) -> bytes:
        self.writeto(address, bytes((register,)))
        return self.readfrom(address, count)

    def _address(self, address: int) -> None:
        if not self.jig.firmware_running() or address != self.jig.address():
            raise OSError(5, "EIO")


class SimulatedJig:
    """Implements the ``Jig`` interface of the firmware around a simulated driver board."""

    def __init__(self, faults: Faults | None = None, jumpers: int = 0) -> None:
        self.faults = faults or Faults()
        self.jumpers = jumpers
        self.chip = Chip(self.faults)
        self.registers = RegisterMap()
        self.now = 1000
        self.powered = False
        self.powered_at = 0
        self.bias: bool | None = None
        self.nfault_pulled = False
        self.leds = (False, False)
        self.i2c_open = False
        self.serial_open = False
        self.events: list[str] = []
        self.captures = 0
        self.fail_capture_number: int | None = None

    ###### Board state ######

    def address(self) -> int:
        if self.faults.answering_address is not None:
            return self.faults.answering_address
        return 0x20 + self.jumpers

    def firmware_running(self) -> bool:
        return (self.powered and not self.faults.board_missing and not self.chip.locked
                and bytes(self.chip.flash[:len(IMAGE)]) == IMAGE)

    def awake(self) -> bool:
        return self.firmware_running() and self.now - self.powered_at >= _LED_PULSE_MS[1] + 2

    def current(self) -> float:
        if not self.powered or self.faults.board_missing:
            return 0.0
        if self.faults.short_circuit:
            return 0.227
        return 0.015 if self.awake() else 0.006

    ###### Jig interface ######

    def sleep_ms(self, duration_ms: int) -> None:
        self.now += duration_ms

    def ticks_ms(self) -> int:
        return self.now

    def ticks_diff(self, later: int, earlier: int) -> int:
        return later - earlier

    def read_voltage(self, signal: str) -> float:
        live = self.powered or self.faults.powered_externally
        vsw = 4.75 if live else 0.0
        vbus = vsw - 22 * self.current()
        present = live and not self.faults.board_missing
        rail = 3.3 if present and not self.faults.short_circuit else 0.0
        vm = vbus - 0.5 if present else 0.0
        if signal in ("V_SW", "VBUS"):
            return vsw if signal == "V_SW" else vbus
        if signal in ("3V3", "VM"):
            return rail if signal == "3V3" else vm
        if signal == "STATUS":
            return 3.3 if self._status_high() else 0.0
        if signal == "NSLEEP":
            return 3.3 if self.awake() else 0.0
        if signal.startswith("ADDR"):
            closed = self.jumpers >> int(signal[-1]) & 1
            return 3.3 if self.firmware_running() and not closed else 0.0
        if signal.startswith("VINT_"):
            return 3.3 if self.awake() else 0.0
        assert signal.startswith("VCP_"), signal
        return vm + 4.0 if self.awake() else 0.0

    def supply_current(self) -> float:
        return self.current()

    def check_current(self) -> None:
        if self.powered and self.current() > 0.1:
            current = self.current()
            self.power_off()
            raise checks.OverCurrentError(current)

    def power_on(self, vsw_reference: float | None = None) -> list[tuple[int, float]]:
        self.events.append("power_on")
        self.powered = True
        self.powered_at = self.now
        self.chip.power_cycle()
        self.registers = RegisterMap()
        trace: list[tuple[int, float]] = []
        for elapsed in range(100):
            if elapsed == 10:
                self.check_current()
            if vsw_reference is not None:
                trace.append((elapsed, self.read_voltage("STATUS")))
            self.now += 1
        return trace

    def power_off(self) -> None:
        self.events.append("power_off")
        self.powered = self.i2c_open = self.serial_open = self.nfault_pulled = False
        self.bias = None

    def open_updi_serial(self) -> Uart:
        assert self.powered, "UPDI pins driven while the board is off"
        self.serial_open = True
        return Uart(self.faults, self.chip)

    def close_updi_serial(self) -> None:
        self.serial_open = False

    def open_i2c(self) -> I2cBus:
        assert self.powered, "I2C pull-ups enabled while the board is off"
        self.i2c_open = True
        return I2cBus(self)

    def close_i2c(self) -> None:
        self.i2c_open = False

    def set_bias(self, high: bool) -> None:
        assert self.powered, "BIAS driven while the board is off"
        self.bias = high

    def release_bias(self) -> None:
        self.bias = None

    def pull_nfault_low(self) -> None:
        assert self.powered, "NFAULT driven while the board is off"
        self.nfault_pulled = True

    def release_nfault(self) -> None:
        self.nfault_pulled = False

    def read_nfault(self) -> bool:
        return self.powered and not self.nfault_pulled and not self.faults.nfault_stuck_low

    def capture_outputs(self) -> list[int]:
        self.captures += 1
        if self.captures == self.fail_capture_number:
            raise RuntimeError("simulated failure")
        start_us = self.now * 1000
        self.now += _SAMPLES * _SAMPLE_US // 1000
        words: dict[tuple[int, bool], int] = {}
        return [self._sample(start_us + index * _SAMPLE_US, words) for index in range(_SAMPLES)]

    def set_leds(self, pass_on: bool, fail_on: bool) -> None:
        self.leds = (pass_on, fail_on)

    def start_pressed(self) -> bool:
        return False

    ###### PRIVATE #######

    def _status_high(self) -> bool:
        if not self.firmware_running():
            return False
        since = self.now - self.powered_at
        fault = self.nfault_pulled or self.faults.nfault_stuck_low
        return _LED_PULSE_MS[0] <= since < _LED_PULSE_MS[1] or (fault and since >= _LED_PULSE_MS[1])

    def _sample(self, time_us: float, words: dict[tuple[int, bool], int]) -> int:
        if not self.firmware_running():
            return self._line_word(0, False)
        frame, within = divmod(time_us, _FRAME_US)
        slice_us = _FRAME_US / 24
        slot = min(int(within // slice_us), 23)
        position = within - slot * slice_us
        lit = position < self.registers.values[slot] / 255 * slice_us
        key = (slot, lit)
        if key not in words:
            words[key] = self._line_word(slot, lit)
        return words[key] | int(frame) % 2 | (2 if position < 60 else 0)

    def _line_word(self, slot: int, lit: bool) -> int:
        driven: dict[str, int] = {}
        if lit:
            anode, cathode = SLOT_LINES[slot]
            if slot in self.faults.swapped_slots:
                anode, cathode = cathode, anode
            driven = {anode: 1, cathode: 0}
        for name in self.faults.open_lines:
            driven.pop(name, None)
        driven.update({name: 1 for name in self.faults.stuck_high})
        driven.update({name: 0 for name in self.faults.stuck_low})
        for first, second in self.faults.shorted:
            levels = [driven[name] for name in (first, second) if name in driven]
            if levels:
                driven[first] = driven[second] = min(levels)
        bias = 1 if self.bias else 0
        return sum(driven.get(name, bias) << (4 + bit) for bit, name in enumerate(_LINE_ORDER))


def write_image(folder: pathlib.Path) -> str:
    """Store the test image as the Pico would hold it; returns the path."""
    path = folder / "driver_image.bin"
    path.write_bytes(IMAGE)
    return str(path)
