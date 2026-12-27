"""
UPDI programming of the ATmega4808 over a UART whose TX and RX are joined on the UPDI line, so that every byte sent
is received again (the echo). The sequences follow pymcuprog serialupdi and the register names of iom4808.h.
Takes a serial object with the methods of ``machine.UART``; imports nothing hardware specific.
"""

from jig_firmware import limits

TYPE_CHECKING = False
if TYPE_CHECKING:
    from jig_firmware import interfaces  # pyright: ignore[reportMissingModuleSource]

SIGNATURE = b"\x1e\x96\x50"
"""Device signature of the ATmega4808."""
FLASH_START = 0x4000
"""Address of the flash in the data space."""
FLASH_SIZE = 48 * 1024
"""Flash bytes."""
PAGE_SIZE = 128
"""Bytes of one flash page."""

_SYNCH = 0x55
_ACK = 0x40
_LDCS = 0x80
_STCS = 0xC0
_LDS8 = 0x04
_STS8 = 0x44
_ST_POINTER = 0x69
_LD_INCREMENT_BYTE = 0x24
_ST_INCREMENT_WORD = 0x65
_REPEAT = 0xA0
_KEY = 0xE0

_CS_STATUSA = 0x00
_CS_CTRLA = 0x02
_CS_CTRLB = 0x03
_CS_KEY_STATUS = 0x07
_CS_RESET_REQUEST = 0x08
_CS_SYSTEM_STATUS = 0x0B

_CTRLA_ACK_DELAY = 0x80
_CTRLA_NO_ACK = 0x08
_CTRLB_NO_CONTENTION_DETECT = 0x08
_CTRLB_DISABLE = 0x0C
_RESET_ON = 0x59
_RESET_OFF = 0x00
_KEY_STATUS_PROGRAM = 0x10
_KEY_STATUS_ERASE = 0x08
_SYSTEM_LOCKED = 0x01
_SYSTEM_PROGRAMMING = 0x08
_SYSTEM_IN_RESET = 0x20
_RESET_REQUEST_ACTIVE = 0x01

_KEY_PROGRAM = b"NVMProg "
_KEY_ERASE = b"NVMErase"

_SIGNATURE_ADDRESS = 0x1100
_FUSE_OSCCFG = 0x1282
_FUSE_APPEND = 0x1287
_FUSE_BOOTEND = 0x1288
_NVM_CONTROL = 0x1000
_NVM_STATUS = 0x1002
_NVM_BUSY = 0x03
_NVM_WRITE_ERROR = 0x04
_NVM_WRITE_PAGE = 1
_NVM_BUFFER_CLEAR = 4
_NVM_CHIP_ERASE = 5

_NO_ECHO = "no echo: is the board seated / UPDI pin?"


class UpdiError(Exception):
    """The programming interface did not behave as expected."""


class Programmer:
    """Programs one chip. Call ``connect``, then ``enter_programming``, the operations, then ``leave``."""

    def __init__(self, serial: "interfaces.Serial", clock: "interfaces.Clock") -> None:
        self._serial = serial
        self._clock = clock

    def connect(self) -> None:
        """Reset the UPDI interface with a double break and configure it."""
        failure = "no answer"
        for _ in range(limits.UPDI_CONNECT_TRIES):
            try:
                self._double_break()
                self._store_control(_CS_CTRLB, _CTRLB_NO_CONTENTION_DETECT)
                self._store_control(_CS_CTRLA, _CTRLA_ACK_DELAY)
                if self._load_control(_CS_STATUSA) != 0:
                    return
                failure = "status register A reads 0"
            except UpdiError as error:
                failure = str(error)
        raise UpdiError("cannot connect: " + failure)

    def enter_programming(self) -> bool:
        """Enter NVM programming mode. A locked chip is erased first; returns True in that case."""
        if self._try_enter():
            return False
        self._send_key(_KEY_ERASE)
        if not self._load_control(_CS_KEY_STATUS) & _KEY_STATUS_ERASE:
            raise UpdiError("chip erase key refused")
        self._reset()
        if not self._wait_unlocked(limits.UPDI_ERASE_TIMEOUT_MS):
            raise UpdiError("the chip stays locked after the erase")
        if not self._try_enter():
            raise UpdiError("the chip is still locked")
        return True

    def read_signature(self) -> bytes:
        """The three signature bytes."""
        return bytes(self._load(_SIGNATURE_ADDRESS + offset) for offset in range(len(SIGNATURE)))

    def read_fuses(self) -> tuple[int, int, int]:
        """OSCCFG, APPEND and BOOTEND. Fuses are never written."""
        return self._load(_FUSE_OSCCFG), self._load(_FUSE_APPEND), self._load(_FUSE_BOOTEND)

    def chip_erase(self) -> None:
        """Erase the flash."""
        self._nvm_command(_NVM_CHIP_ERASE)

    def write_flash(self, data: "bytes | memoryview") -> None:
        """Write the data from the start of the flash, page by page."""
        for offset, page in _pages(data):
            self._clock.feed_watchdog()
            self._nvm_command(_NVM_BUFFER_CLEAR)
            self._set_pointer(FLASH_START + offset)
            self._store_control(_CS_CTRLA, _CTRLA_ACK_DELAY | _CTRLA_NO_ACK)
            self._repeat(PAGE_SIZE // 2)
            self._send(bytes((_SYNCH, _ST_INCREMENT_WORD)) + page)
            self._store_control(_CS_CTRLA, _CTRLA_ACK_DELAY)
            self._nvm_command(_NVM_WRITE_PAGE)

    def verify_flash(self, data: "bytes | memoryview") -> None:
        """Read back every page and compare; raises with the first wrong address."""
        for offset, page in _pages(data):
            self._clock.feed_watchdog()
            self._set_pointer(FLASH_START + offset)
            self._repeat(PAGE_SIZE)
            self._send(bytes((_SYNCH, _LD_INCREMENT_BYTE)))
            actual = self._receive(PAGE_SIZE)
            for index in range(PAGE_SIZE):
                if actual[index] != page[index]:
                    raise UpdiError("verify error at flash address 0x{:04X}: {:02X}, expected {:02X}".format(
                        offset + index, actual[index], page[index]))

    def hold_reset(self) -> None:
        """
        Keep the chip in reset until ``leave``, which floats all its pins. Raises unless the chip reports that it is
        in reset and that the request for it is active. The first alone is not enough: that bit is cleared on read and
        can show a past reset. Nothing is written.
        """
        self._store_control(_CS_RESET_REQUEST, _RESET_ON)
        if not self._load_control(_CS_SYSTEM_STATUS) & _SYSTEM_IN_RESET:
            raise UpdiError("the chip does not report that it is in reset")
        self.check_reset_held()

    def check_reset_held(self) -> None:
        """Raises unless the reset requested by ``hold_reset`` is still active; a dip of the supply ends it."""
        if not self._load_control(_CS_RESET_REQUEST) & _RESET_REQUEST_ACTIVE:
            raise UpdiError("the reset request is not active")

    def leave(self) -> None:
        """Reset the chip and switch the UPDI interface off."""
        self._reset()
        self._store_control(_CS_CTRLB, _CTRLB_DISABLE)

    ###### PRIVATE #######

    #### Link ####

    def _double_break(self) -> None:
        self._serial.init(baudrate=limits.UPDI_BREAK_BAUD, bits=8, parity=0, stop=1)
        self._serial.sendbreak()
        self._clock.sleep_ms(limits.UPDI_BREAK_GAP_MS)
        self._serial.sendbreak()
        self._serial.init(baudrate=limits.UPDI_BAUD, bits=8, parity=0, stop=2)
        self._clock.sleep_ms(limits.UPDI_AFTER_BREAK_MS)
        while self._serial.any():
            self._serial.read(self._serial.any())

    def _read_exactly(self, count: int) -> bytes:
        """Up to ``count`` bytes; fewer only if the UART times out."""
        received = b""
        while len(received) < count:
            chunk = self._serial.read(count - len(received))
            if not chunk:
                break
            received += chunk
        return received

    def _send(self, data: bytes) -> None:
        self._serial.write(data)
        echo = self._read_exactly(len(data))
        if not echo:
            raise UpdiError(_NO_ECHO)
        if echo != data:
            raise UpdiError("echo mismatch")

    def _receive(self, count: int) -> bytes:
        data = self._read_exactly(count)
        if len(data) != count:
            raise UpdiError("no answer from the chip: is the board seated?")
        return data

    def _expect_ack(self) -> None:
        answer = self._receive(1)[0]
        if answer != _ACK:
            raise UpdiError("expected ACK, got 0x{:02X}".format(answer))

    #### Instructions ####

    def _load_control(self, register: int) -> int:
        self._send(bytes((_SYNCH, _LDCS | register)))
        return self._receive(1)[0]

    def _store_control(self, register: int, value: int) -> None:
        self._send(bytes((_SYNCH, _STCS | register, value)))

    def _load(self, address: int) -> int:
        self._send(bytes((_SYNCH, _LDS8, address & 0xFF, address >> 8)))
        return self._receive(1)[0]

    def _store(self, address: int, value: int) -> None:
        self._send(bytes((_SYNCH, _STS8, address & 0xFF, address >> 8)))
        self._expect_ack()
        self._send(bytes((value,)))
        self._expect_ack()

    def _set_pointer(self, address: int) -> None:
        self._send(bytes((_SYNCH, _ST_POINTER, address & 0xFF, address >> 8)))
        self._expect_ack()

    def _repeat(self, count: int) -> None:
        self._send(bytes((_SYNCH, _REPEAT, count - 1)))

    def _send_key(self, key: bytes) -> None:
        self._send(bytes((_SYNCH, _KEY)) + bytes(reversed(key)))

    #### Sequences ####

    def _reset(self) -> None:
        self._store_control(_CS_RESET_REQUEST, _RESET_ON)
        self._store_control(_CS_RESET_REQUEST, _RESET_OFF)

    def _wait_unlocked(self, timeout_ms: int) -> bool:
        started = self._clock.ticks_ms()
        while self._load_control(_CS_SYSTEM_STATUS) & _SYSTEM_LOCKED:
            if self._clock.ticks_diff(self._clock.ticks_ms(), started) >= timeout_ms:
                return False
            self._clock.sleep_ms(1)
        return True

    def _try_enter(self) -> bool:
        """False when the chip is locked."""
        self._store_control(_CS_RESET_REQUEST, _RESET_ON)
        self._send_key(_KEY_PROGRAM)
        if not self._load_control(_CS_KEY_STATUS) & _KEY_STATUS_PROGRAM:
            raise UpdiError("programming key refused")
        self._reset()
        if not self._wait_unlocked(limits.UPDI_UNLOCK_TIMEOUT_MS):
            return False
        if not self._load_control(_CS_SYSTEM_STATUS) & _SYSTEM_PROGRAMMING:
            raise UpdiError("the chip did not enter programming mode")
        return True

    def _wait_nvm_ready(self) -> None:
        started = self._clock.ticks_ms()
        while True:
            status = self._load(_NVM_STATUS)
            if status & _NVM_WRITE_ERROR:
                raise UpdiError("flash write error")
            if not status & _NVM_BUSY:
                return
            if self._clock.ticks_diff(self._clock.ticks_ms(), started) >= limits.NVM_TIMEOUT_MS:
                raise UpdiError("flash controller stays busy")

    def _nvm_command(self, command: int) -> None:
        self._wait_nvm_ready()
        self._store(_NVM_CONTROL, command)
        self._wait_nvm_ready()


def _pages(data: "bytes | memoryview"):
    """Yield (offset, page) pairs, the last page filled with 0xFF."""
    if len(data) > FLASH_SIZE:
        raise UpdiError("the image is larger than the flash")
    for offset in range(0, len(data), PAGE_SIZE):
        # ``data`` may be a memoryview, which cannot be joined to bytes.
        page = bytes(data[offset:offset + PAGE_SIZE])
        yield offset, page + b"\xff" * (PAGE_SIZE - len(page))
