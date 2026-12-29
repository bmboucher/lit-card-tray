"""The tray bus and the clock of the Pico."""

import machine
import time

from tester_firmware import config, trays

TYPE_CHECKING = False
if TYPE_CHECKING:
    from tester_firmware import interfaces  # pyright: ignore[reportMissingModuleSource]


def open_tray_bus() -> "interfaces.I2cBus":
    """I2C1 to the driver boards. ``machine.I2C`` switches the Pico's internal pull-ups on."""
    return machine.I2C(config.TRAY_I2C_ID, sda=machine.Pin(config.PIN_TRAY_SDA), scl=machine.Pin(config.PIN_TRAY_SCL),
                       freq=config.TRAY_I2C_HZ, timeout=config.TRAY_I2C_TIMEOUT_US)


def open_trays() -> "trays.Trays":
    """The driver boards on the bus, already scanned; for use from the REPL."""
    boards = trays.Trays(open_tray_bus())
    boards.scan()
    return boards


class Clock:
    """MicroPython's millisecond counter."""

    def sleep_ms(self, duration_ms):
        """Wait."""
        time.sleep_ms(duration_ms)

    def ticks_ms(self):
        """Millisecond counter that wraps; compare with ``ticks_diff``."""
        return time.ticks_ms()

    def ticks_diff(self, later, earlier):
        """Milliseconds from ``earlier`` to ``later``."""
        return time.ticks_diff(later, earlier)
