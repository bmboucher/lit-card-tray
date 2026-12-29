"""FT6336U capacitive touch reader."""

import machine
import time

from tester_firmware import config

_TOUCH_REGISTER = 0x02
_TOUCH_BYTES = 5
_RESET_PULSE_MS = 10
_BOOT_DELAY_MS = 300


class Touch:
    """Polls the touch controller; coordinates are mapped into the landscape display frame."""

    def __init__(self):
        reset = machine.Pin(config.PIN_TOUCH_RST, machine.Pin.OUT, value=1)
        reset(0)
        time.sleep_ms(_RESET_PULSE_MS)
        reset(1)
        time.sleep_ms(_BOOT_DELAY_MS)
        self._i2c = machine.I2C(config.TOUCH_I2C_ID, sda=machine.Pin(config.PIN_TOUCH_SDA),
                                scl=machine.Pin(config.PIN_TOUCH_SCL), freq=config.TOUCH_I2C_HZ)

    def read(self):
        """Return (x, y) of the first touch point, or None if untouched or the read failed."""
        try:
            data = self._i2c.readfrom_mem(config.TOUCH_ADDRESS, _TOUCH_REGISTER, _TOUCH_BYTES)
        except OSError:
            return None
        if data[0] & 0x0F == 0:
            return None
        raw_x = ((data[1] & 0x0F) << 8) | data[2]
        raw_y = ((data[3] & 0x0F) << 8) | data[4]
        # The controller reports in the panel's native portrait frame; rotate into landscape.
        return min(raw_y, config.WIDTH - 1), max(config.HEIGHT - 1 - raw_x, 0)
