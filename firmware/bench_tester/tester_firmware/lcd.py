"""ST7796S LCD driver over PIO SPI (the display's data pin GP16 cannot be driven by hardware SPI0)."""

import framebuf
import machine
import micropython
import rp2
import struct
import time

from tester_firmware import config

_BYTES_PER_PIXEL = 2
_FILL_CHUNK_PIXELS = 1024


@rp2.asm_pio(out_init=rp2.PIO.OUT_LOW, sideset_init=rp2.PIO.OUT_LOW,
             out_shiftdir=rp2.PIO.SHIFT_LEFT, autopull=True, pull_thresh=8)
def _spi_tx():
    out(pins, 1).side(0)[1]
    nop().side(1)[1]


class Lcd:
    """Drawing primitives: filled rectangles and scaled text."""

    def __init__(self):
        self._spi = _PioSpi(config.PIN_SCK, config.PIN_MOSI, config.SPI_HZ)
        self._cs = machine.Pin(config.PIN_CS, machine.Pin.OUT, value=1)
        self._dc = machine.Pin(config.PIN_DC, machine.Pin.OUT, value=0)
        self._rst = machine.Pin(config.PIN_RST, machine.Pin.OUT, value=1)
        self._backlight = machine.Pin(config.PIN_BACKLIGHT, machine.Pin.OUT, value=1)
        self._init_panel()

    def rect(self, x, y, width, height, color):
        """Fill a rectangle, clipped to the screen."""
        left, top = max(x, 0), max(y, 0)
        right, bottom = min(x + width, config.WIDTH), min(y + height, config.HEIGHT)
        if right <= left or bottom <= top:
            return
        self._begin_pixels(left, top, right - left, bottom - top)
        remaining = (right - left) * (bottom - top)
        chunk = struct.pack(">H", color) * min(remaining, _FILL_CHUNK_PIXELS)
        while remaining > 0:
            count = min(remaining, _FILL_CHUNK_PIXELS)
            self._spi.write(chunk if count * _BYTES_PER_PIXEL == len(chunk) else chunk[:count * _BYTES_PER_PIXEL])
            remaining -= count
        self._cs(1)

    def text(self, string, x, y, foreground, background, scale):
        """Draw 8x8-font text at an integer scale, cut off at the right edge."""
        string = string[:(config.WIDTH - x) // (config.GLYPH_PX * scale)]
        if not string:
            return
        glyph_width = config.GLYPH_PX * len(string)
        mask = bytearray(len(string) * config.GLYPH_PX)  # 1 bit per pixel: one byte per glyph per row
        framebuf.FrameBuffer(mask, glyph_width, config.GLYPH_PX, framebuf.MONO_HLSB).text(string, 0, 0, 1)
        pixels = bytearray(glyph_width * scale * config.GLYPH_PX * scale * _BYTES_PER_PIXEL)
        _expand(mask, pixels, glyph_width, config.GLYPH_PX, scale, foreground >> 8, foreground & 0xFF,
                background >> 8, background & 0xFF)
        self._begin_pixels(x, y, glyph_width * scale, config.GLYPH_PX * scale)
        self._spi.write(pixels)
        self._cs(1)

    ###### PRIVATE #######

    def _begin_pixels(self, x, y, width, height):
        self._command(0x2A, struct.pack(">HH", x, x + width - 1))
        self._command(0x2B, struct.pack(">HH", y, y + height - 1))
        self._command(0x2C)
        self._cs(0)
        self._dc(1)

    def _command(self, command, data=b""):
        self._cs(0)
        self._dc(0)
        self._spi.write(bytes([command]))
        if data:
            self._dc(1)
            self._spi.write(data)
        self._cs(1)

    def _init_panel(self):
        self._reset_panel()
        self._command(0xF0, b"\xC3")  # unlock extended commands
        self._command(0xF0, b"\x96")
        self._command(0x36, b"\x28")  # MADCTL: MV (landscape) + BGR
        self._command(0x3A, b"\x55")  # 16 bpp
        self._command(0xB4, b"\x01")  # column inversion
        self._command(0xB7, b"\xC6")
        self._command(0xC0, b"\x80\x45")
        self._command(0xC1, b"\x13")
        self._command(0xC2, b"\xA7")
        self._command(0xC5, b"\x0A")
        self._command(0xE8, b"\x40\x8A\x00\x00\x29\x19\xA5\x33")
        self._command(0xE0, b"\xD0\x08\x0F\x06\x06\x33\x30\x33\x47\x17\x13\x13\x2B\x31")
        self._command(0xE1, b"\xD0\x0A\x11\x0B\x09\x07\x2F\x33\x47\x38\x15\x16\x2C\x32")
        self._command(0xF0, b"\x3C")  # relock extended commands
        self._command(0xF0, b"\x69")
        self._command(0x20)  # inversion off (this panel showed inverted colours with 0x21)
        self._command(0x29)  # display on
        time.sleep_ms(50)

    def _reset_panel(self):
        self._rst(1)
        time.sleep_ms(20)
        self._rst(0)
        time.sleep_ms(20)
        self._rst(1)
        time.sleep_ms(150)
        self._command(0x01)  # software reset
        time.sleep_ms(150)
        self._command(0x11)  # sleep out
        time.sleep_ms(120)


class _PioSpi:
    """Write-only SPI mode 0 on arbitrary pins."""

    def __init__(self, sck, mosi, bit_rate):
        self._state_machine = rp2.StateMachine(0, _spi_tx, freq=bit_rate * 4, out_base=machine.Pin(mosi),
                                               sideset_base=machine.Pin(sck))
        self._state_machine.active(1)

    def write(self, data):
        """Shift out every byte of data, blocking until the FIFO drains."""
        self._state_machine.put(data, 24)
        while self._state_machine.tx_fifo():
            pass
        time.sleep_us(2)  # let the last byte finish shifting out


@micropython.viper
def _expand(mask: ptr8, out: ptr8, width: int, height: int, scale: int,
            fg_hi: int, fg_lo: int, bg_hi: int, bg_lo: int):
    """Expand a 1-bpp glyph mask into scaled RGB565 pixels."""
    stride = width >> 3
    row_bytes = width * scale * 2
    pos = 0
    for y in range(height):
        row_start = pos
        for x in range(width):
            lit = (mask[y * stride + (x >> 3)] >> (7 - (x & 7))) & 1
            hi = bg_hi
            lo = bg_lo
            if lit:
                hi = fg_hi
                lo = fg_lo
            for _ in range(scale):
                out[pos] = hi
                out[pos + 1] = lo
                pos += 2
        for _ in range(scale - 1):  # repeat the row vertically
            for i in range(row_bytes):
                out[pos + i] = out[row_start + i]
            pos += row_bytes
