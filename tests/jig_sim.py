"""
A simulated test jig with a driver board in it, for the tests of the jig firmware. The behaviour of the board is
written from the specifications (the UPDI and NVMCTRL descriptions, firmware/README.md and regmap.c, the
charlieplexing table of the README and jig_pinout.md), not by calling the code under test.

Only the over-current exception class is taken from the firmware, because the suite catches it by type, and the
table of pin names is written out here.
"""

import collections.abc
import pathlib

from jig_firmware import checks, limits
from tests import jig_fakes, jig_sim_rc

DRIVER_MARKER = b"LCTFW:driver;"
"""Text that marks a driver board image."""
CONTROLLER_MARKER = b"LCTFW:controller;"
"""Text that marks a controller board image."""


def _image(marker: bytes) -> bytes:
    filler = bytes((index * 7 + 3) & 0xFF for index in range(700))
    return filler[:64] + marker + filler[64 + len(marker):]


IMAGE = _image(DRIVER_MARKER)
"""A driver board image of a few pages, the last one partly filled."""
CONTROLLER_IMAGE = _image(CONTROLLER_MARKER)
"""A controller board image."""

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
_DROP_ASLEEP_V = 0.39
_DROP_AWAKE_V = 0.65
_DRIVER_PULLUP_OHM = 10_000.0
_DRIVER_NFAULT_F = 200e-12
"""The most that limits.py allows for."""
# Jig pins of the multiplexer signals. The channels with a series resistor keep the charge of the multiplexer
# capacitor when their pad is open; the dividers discharge it.
_SERIES_PINS = {"STATUS": "P7", "NSLEEP": "P8", "ADDR0": "P11", "ADDR1": "P12", "ADDR2": "P13"}
_DIVIDER_PINS = {"3V3": "P32", "VM": "P10", "VINT_U4": "P14", "VCP_U4": "P15", "VINT_U5": "P16", "VCP_U5": "P17",
                 "VINT_U3": "P18", "VCP_U3": "P19", "VINT_U2": "P20", "VCP_U2": "P21"}
_LINE_PINS = {"P22": "L0", "P23": "P0", "P24": "L1", "P25": "P1", "P26": "L2", "P27": "P2", "P28": "L3", "P29": "P3"}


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
        self.nfault_low_when_awake = False
        self.answering_address: int | None = None
        self.old_protocol = False
        """Firmware without the mask command, the fill command and the all-boards address."""
        self.open_pins: set[str] = set()
        """Jig pins that do not touch, ``P1`` to ``P32``."""
        self.sj4_closed = False
        self.no_fault_pullup = False
        """R2 open."""
        self.d1_open = False
        self.vcp_asleep_follows_vm = False
        """The charge pump pin of a sleeping driver reads the motor supply, not 0 V."""
        self.no_reset = False
        """The chip ignores a reset request over UPDI."""
        self.supply_dip = False
        """The supply dips during identification: the chip starts again, with UPDI off and no reset request."""
        self.reset_request_lost = False
        """The reset request ends during identification while UPDI still answers."""
        self.firmware = "blank"
        """What is on the chip at the start: ``blank``, ``driver`` or ``controller``."""


class MuxModel:
    """The multiplexer outputs: an open pad with a series resistor reads what the capacitor still holds."""

    def __init__(self) -> None:
        self.held = 0.0

    def read(self, signal: str, volts: float, open_pins: set[str]) -> float:
        """The voltage seen for a signal whose pad would be at ``volts``."""
        if signal in _SERIES_PINS:
            if _SERIES_PINS[signal] in open_pins:
                return self.held
            self.held = volts
            return volts
        if signal in ("V_SW", "3V3", "VM"):
            seen = 0.0 if _DIVIDER_PINS.get(signal) in open_pins else volts
            self.held = seen / 2
            return seen
        if signal != "VBUS" and _DIVIDER_PINS.get(signal) in open_pins:
            return 0.0
        return volts


class RegisterMap:
    """The I2C register rules of firmware/README.md."""

    def __init__(self, faults: Faults) -> None:
        self.faults = faults
        self.values = bytearray(24)
        self.pointer = 0
        self._expecting_pointer = False
        self._command_length = 0
        """Data bytes that the last command takes; 0 without a command."""
        self._command_data = bytearray()

    def begin_write(self) -> None:
        self._expecting_pointer = True

    def write_byte(self, value: int) -> bool:
        if self._expecting_pointer:
            self._expecting_pointer = False
            self.pointer = min(value, 24)
            self._command_length = 0 if self.faults.old_protocol else {0x80: 3, 0x81: 1}.get(value, 0)
            self._command_data = bytearray()
            return value < 24 or self._command_length > 0
        if len(self._command_data) < self._command_length:
            self._take_command_data(value)
            return True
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

    def _take_command_data(self, value: int) -> None:
        self._command_data.append(value)
        if len(self._command_data) < self._command_length:
            return
        if self._command_length == 1:
            self.values[:] = bytes((value,)) * 24
        else:
            bits = int.from_bytes(self._command_data, "little")
            self.values[:] = bytes(255 if bits & (1 << slot) else 0 for slot in range(24))


class Chip:
    """The ATmega4808 as seen over UPDI: keys, reset, lock, NVMCTRL, page buffer and flash."""

    def __init__(self, faults: Faults) -> None:
        self.faults = faults
        self.flash = bytearray(b"\xff" * _FLASH_SIZE)
        self.locked = faults.locked
        if faults.locked:
            self.flash[:4] = b"\x00\x00\x00\x00"
        images = {"driver": IMAGE, "controller": CONTROLLER_IMAGE}
        if faults.firmware in images:
            content = images[faults.firmware]
            self.flash[:len(content)] = content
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
        self.reset_seen = True
        """RSTSYS of a past reset: set by every reset, cleared when read."""
        self.pointer = 0
        self.repeat = 0
        self.write_error = False
        self._breaks = 0
        self._decoder = self._decode()
        next(self._decoder)

    def power_cycle(self) -> None:
        self.disabled = self.enabled = self.programming = False
        self.program_key = self.erase_key = self.reset_held = False
        self.reset_seen = True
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
        if register == 0x08:
            return 0x01 if self.reset_held and not self.faults.no_reset else 0
        if register == 0x0B:
            held = self.reset_held and not self.faults.no_reset
            in_reset = 0x20 if held or self.reset_seen else 0
            self.reset_seen = False
            return in_reset | (0x01 if self.locked else 0) | (0x08 if self.programming else 0)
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
            self.reset_seen = True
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
        if not self.faults.board_missing and "P30" not in self.faults.open_pins:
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
        self._address(address, writing=True)
        registers = self.jig.registers
        registers.begin_write()
        for count, value in enumerate(data):
            if not registers.write_byte(value):
                return count
        return len(data)

    def readfrom_mem(self, address: int, register: int, count: int) -> bytes:
        self.writeto(address, bytes((register,)))
        return self.readfrom(address, count)

    def _address(self, address: int, *, writing: bool = False) -> None:
        all_boards = writing and address == 0x30 and not self.jig.faults.old_protocol
        if not self.jig.firmware_running() or (address != self.jig.address() and not all_boards):
            raise OSError(5, "EIO")


class SimulatedJig:
    """Implements the ``Jig`` interface of the firmware around a simulated driver board."""

    def __init__(self, faults: Faults | None = None, jumpers: int = 0) -> None:
        self.faults = faults or Faults()
        self.jumpers = jumpers
        self.chip = Chip(self.faults)
        self.corner = jig_sim_rc.Corner()
        self.registers = RegisterMap(self.faults)
        self.now: int = 1000
        self.powered = False
        self.powered_at: int = 0
        self.bias: bool | None = None
        self.nfault_pulled = False
        self.leds = (False, False)
        self.i2c_open = False
        self.serial_open = False
        self.events: list[str] = []
        self.captures = 0
        self.fail_capture_number: int | None = None
        self.mux = MuxModel()
        self.watchdog_feeds = 0
        self.watchdog_started = False
        self.restarts = 0

    ###### Board state ######

    def address(self) -> int:
        if self.faults.answering_address is not None:
            return self.faults.answering_address
        return 0x20 + self.jumpers

    def firmware_running(self) -> bool:
        return (self.powered and not self.faults.board_missing and not self.chip.locked and not self.chip.reset_held
                and bytes(self.chip.flash[:len(IMAGE)]) == IMAGE)

    def controller_firmware(self) -> bool:
        return (self.powered and not self.chip.locked and not self.chip.reset_held
                and bytes(self.chip.flash[:len(CONTROLLER_IMAGE)]) == CONTROLLER_IMAGE)

    def present(self) -> bool:
        return not self.faults.board_missing and "P3" not in self.faults.open_pins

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
        return jig_fakes.wrapped(self.now)

    def ticks_diff(self, later: int, earlier: int) -> int:
        return jig_fakes.ticks_diff(later, earlier)

    def read_voltage(self, signal: str) -> float:
        return self.mux.read(signal, self._pad_voltage(signal), self.faults.open_pins)

    def _pad_voltage(self, signal: str) -> float:
        live = self.powered or self.faults.powered_externally
        vsw = 4.75 if live else 0.0
        vbus = vsw - 22 * self.current()
        present = live and self.present()
        rail = 3.3 if present and not self.faults.short_circuit else 0.0
        drop = 0.0 if self.faults.sj4_closed else _DROP_AWAKE_V if self.awake() else _DROP_ASLEEP_V
        vm = vbus - drop if present and not self.faults.d1_open else 0.0
        if signal in ("V_SW", "VBUS"):
            return vsw if signal == "V_SW" else vbus
        if signal in ("3V3", "VM"):
            return rail if signal == "3V3" else vm
        if signal == "STATUS":
            return 3.3 if self._status_high() else 0.0
        if signal == "NSLEEP":
            return 3.3 if self.awake() else 0.0
        if signal.startswith("ADDR"):
            if not present or self.jumpers >> int(signal[-1]) & 1:
                return 0.0
            # Pulled up by the driver firmware; controller firmware drives ADDR0 as its serial output; else it floats.
            driven = self.firmware_running() or (signal == "ADDR0" and self.controller_firmware())
            return 3.3 if driven else self.mux.held
        if signal.startswith("VINT_"):
            return 3.3 if self.awake() else 0.0
        assert signal.startswith("VCP_"), signal
        if self.awake():
            return vm + 4.0
        return vm if self.faults.vcp_asleep_follows_vm else 0.0

    def supply_current(self) -> float:
        return self.current()

    def check_current(self) -> None:
        if self.powered and self.current() > 0.1:
            current = self.current()
            self.power_off()
            raise checks.OverCurrentError(current)

    def power_on(self, vsw_reference: float | None = None,
                 capture_debug: bool = False) -> list[tuple[int, float]]:
        assert not capture_debug, "the driver board has no debug output"
        self.events.append("power_on")
        self.powered = True
        self.powered_at = self.now
        self.chip.power_cycle()
        self.registers = RegisterMap(self.faults)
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
        if "P9" in self.faults.open_pins:
            return False
        return self.powered and not self.nfault_pulled and not self._drivers_report_fault()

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

    def feed_watchdog(self) -> None:
        self.watchdog_feeds += 1

    def start_watchdog(self) -> None:
        self.watchdog_started = True

    def restart(self) -> None:
        self.power_off()
        self.restarts += 1

    def restarted_by_reset(self) -> bool:
        return False

    def read_lines(self) -> int:
        word = self._line_word(0, False) >> 4
        return word if self.present() else (0xFF if self.bias else 0)

    def nfault_recovers(self) -> bool | None:
        assert self.powered, "NFAULT driven while the board is off"
        return self.button_node().released_is_high(self.corner, limits.NFAULT_RECOVERY_US * 1e-6)

    def button_input_rise(self) -> tuple[bool, bool] | None:
        assert self.powered, "a pull-up switched on while the board is off"
        return self._rise(self.button_node(), limits.IDENTIFY_BUTTON_DISCHARGE_MS, True)

    def charger_input_rise(self) -> tuple[bool, bool] | None:
        assert self.powered, "a pull-up switched on while the board is off"
        return self._rise(self.charger_node(), limits.IDENTIFY_CHARGER_SETTLE_MS, False)

    def button_node(self) -> jig_sim_rc.Node:
        """What hangs on P9: nFAULT, with R2 and the fault outputs of the drivers."""
        if self.faults.board_missing or "P9" in self.faults.open_pins:
            return jig_sim_rc.Node()
        sources: list[jig_sim_rc.Source] = []
        if not self.faults.no_fault_pullup:
            sources.append(jig_sim_rc.Source(ohm=_DRIVER_PULLUP_OHM, volts=3.3))
        if self._drivers_report_fault():
            sources.append(jig_sim_rc.Source(ohm=jig_sim_rc.DRIVEN_OHM, volts=0.0))
        return jig_sim_rc.Node(capacitance_f=_DRIVER_NFAULT_F, sources=sources)

    def charger_node(self) -> jig_sim_rc.Node:
        """What hangs on P1: PF3, an output unless the chip is blank or held in reset."""
        if self.faults.board_missing or "P1" in self.faults.open_pins:
            return jig_sim_rc.Node()
        if self.firmware_running() or self.controller_firmware():
            return jig_sim_rc.Node(sources=[jig_sim_rc.Source(ohm=jig_sim_rc.DRIVEN_OHM, volts=0.0)])
        return jig_sim_rc.Node()

    # The driver board has no buttons and no debug output: its test must never use these.

    def press_button(self) -> None:
        raise AssertionError("a button was pressed on a driver board")

    def release_button(self) -> None:
        pass

    def mark_controller(self) -> None:
        raise AssertionError("a driver board was marked as a controller")

    def set_charger(self, present: bool) -> None:
        raise AssertionError("GP2 was driven on a driver board")

    def read_bus_lines(self) -> tuple[bool, bool]:
        return self.powered, self.powered

    def read_debug(self) -> bytes:
        return b""

    def open_i2c_target(self, address: int, memory: bytearray) -> bool:
        raise AssertionError("an I2C target was opened against a driver board")

    def close_i2c_target(self) -> None:
        pass

    ###### PRIVATE #######

    def _rise(self, node: jig_sim_rc.Node, discharge_ms: int, driven_low: bool) -> tuple[bool, bool]:
        self.now += discharge_ms + limits.IDENTIFY_RISE_LATE_MS
        start_v = node.volts_after_discharge(discharge_ms * 1e-3, driven_low)
        early = node.rise_is_high(self.corner, limits.IDENTIFY_RISE_EARLY_US * 1e-6, start_v)
        late = node.rise_is_high(self.corner, limits.IDENTIFY_RISE_LATE_MS * 1e-3, start_v)
        if self.faults.supply_dip:
            self.chip.power_cycle()
        if self.faults.reset_request_lost:
            self.chip.reset_held = False
        return early, late

    def _drivers_report_fault(self) -> bool:
        return self.faults.nfault_stuck_low or (self.faults.nfault_low_when_awake and self.awake())

    def _status_high(self) -> bool:
        if not self.firmware_running():
            return False
        since = self.now - self.powered_at
        fault = self.nfault_pulled or self._drivers_report_fault()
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
        open_lines = self.faults.open_lines | {_LINE_PINS[pin] for pin in self.faults.open_pins if pin in _LINE_PINS}
        for name in open_lines:
            driven.pop(name, None)
        driven.update({name: 1 for name in self.faults.stuck_high if name not in open_lines})
        driven.update({name: 0 for name in self.faults.stuck_low if name not in open_lines})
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
