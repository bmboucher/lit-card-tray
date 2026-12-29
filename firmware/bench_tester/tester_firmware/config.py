"""Every constant that the bench tester's modules share: pins, buses, screen, layout, timings and animations."""

###### SCREEN PINS ######

PIN_SCK = 18
"""Display clock."""
PIN_MOSI = 16
"""Display data, driven by PIO."""
PIN_CS = 17
"""Display chip select."""
PIN_DC = 14
"""Display data/command."""
PIN_RST = 15
"""Display reset."""
PIN_BACKLIGHT = 13
"""Display backlight."""
PIN_TOUCH_SDA = 0
"""Touch controller data (I2C0)."""
PIN_TOUCH_SCL = 1
"""Touch controller clock (I2C0)."""
PIN_TOUCH_RST = 27
"""Touch controller reset."""
PIN_TOUCH_INT = 26
"""Touch controller interrupt. Unused, listed so that nothing else takes it."""
PIN_SD_CS = 22
"""SD card select of the screen board. Unused, listed so that nothing else takes it."""
PIN_MISO = 19
"""Read-back line of the screen board. Unused, listed so that nothing else takes it."""

SPI_HZ = 16_000_000
"""Display bit rate."""

###### TOUCH CONTROLLER ######

TOUCH_I2C_ID = 0
"""I2C block of the touch controller."""
TOUCH_ADDRESS = 0x38
"""I2C address of the FT6336U."""
TOUCH_I2C_HZ = 400_000
"""Bus clock of the touch controller."""

###### TRAY BUS ######

TRAY_I2C_ID = 1
"""I2C block of the driver boards."""
PIN_TRAY_SDA = 10
"""SDA of the driver boards (Pico pin 14)."""
PIN_TRAY_SCL = 11
"""SCL of the driver boards (Pico pin 15)."""
TRAY_I2C_HZ = 100_000
"""Bus clock."""
TRAY_I2C_TIMEOUT_US = 50_000
"""Longest wait of one transfer; the client stretches the clock for up to 0.15 ms."""

###### DRIVER BOARD PROTOCOL (firmware/README.md, "I2C protocol") ######

ADDRESSES = tuple(range(0x20, 0x28))
"""Addresses selectable with the three solder jumpers."""
REGISTER_COUNT = 24
"""One brightness register per slot."""
ALL_BOARDS_ADDRESS = 0x30
"""Address that every driver board also answers."""
MASK_COMMAND = 0x80
"""Pointer value followed by one bit per slot."""
FILL_COMMAND = 0x81
"""Pointer value followed by one brightness for every slot."""

###### BRIGHTNESS ######

BRIGHTNESS_MIN = 1
"""Lowest selectable brightness."""
BRIGHTNESS_MAX = 255
"""Highest brightness, and the value at start."""
BRIGHTNESS_STEP = 16
"""Change made by one tap on - or +."""

###### TIMING ######

TICK_MS = 20
"""Period of the main loop."""
CHECK_PERIOD_MS = 1000
"""Period of the register read-back, or of the rescan while no board is found."""
RELEASE_TICKS = 2
"""Ticks without a touch before the finger counts as lifted, so that one missed sample does not make a second tap."""

###### ANIMATIONS ######

ANIMATION_NAMES = ("WAKE", "DRAW", "CHASE", "BREATHE", "GRADIENT", "ODD/EVEN", "SPARKLE")
"""Labels of the animations, in the order of their buttons."""
STOP_NAME = "STOP"
"""Label of the button that ends an animation."""

# WAKE and DRAW: the values of firmware/controller/src/config.h and board.h.
WAKE_STEP_MS = 30
"""Time the comet takes to advance one slot."""
COMET_BRIGHTNESS = (220, 130, 75, 42, 22, 10)
"""Head and tail of the comet."""
PICK_COUNT = 10
"""Slots picked in one draw."""
DRAW_SHUFFLE_MS = 1800
"""Length of the flicker before the picks appear."""
DRAW_SHUFFLE_STEP_MS = 90
"""Time between two flicker patterns."""
DRAW_SHUFFLE_BRIGHTNESS = 90
"""Brightness of a flickering slot."""
DRAW_REVEAL_STEP_MS = 150
"""Time between the appearance of two picked slots."""
DRAW_MS = 3600
"""Length of the selection animation."""
SHOW_BRIGHTNESS = 180
"""Brightness of a picked slot."""
DRAW_HOLD_MS = 3000
"""Time the result is held after DRAW_MS before the next draw."""

CHASE_STEP_MS = 250
"""Time the chase stays on one slot."""
BREATHE_PERIOD_MS = 4000
"""One rise and fall."""
ODD_EVEN_MS = 500
"""Time before even and odd slots swap."""
SPARKLE_STEP_MS = 80
"""Time between two sparkle sets."""
SPARKLE_DIVISOR = 6
"""One slot in this many sparkles."""

###### COLOURS (RGB565) ######

BLACK = 0x0000
"""Background."""
WHITE = 0xFFFF
"""Normal text."""
RED = 0xF800
"""Board problem."""
GREEN = 0x07E0
"""Board answers."""
YELLOW = 0xFFE0
"""Lit slot."""
DARK_GREY = 0x2104
"""Unlit slot and plain button."""
GREY = 0x8410
"""Unfilled part of the slider."""
ACCENT = 0x041F
"""Active tab, running animation, SOLO on and the filled part of the slider."""

###### LAYOUT (pixels, landscape; rectangles are (x, y, width, height)) ######

WIDTH = 480
"""Screen width."""
HEIGHT = 320
"""Screen height."""
GLYPH_PX = 8
"""Size of the built-in font's glyphs."""
TEXT_SCALE = 2
"""Scale of all text: 16 pixel characters."""

TOP_BAR_HEIGHT = 40
"""Height of the bar at the top of both screens."""
SLOTS_TAB_RECT = (0, 0, 88, TOP_BAR_HEIGHT)
"""Button that opens the SLOTS screen."""
ANIMATE_TAB_RECT = (92, 0, 120, TOP_BAR_HEIGHT)
"""Button that opens the ANIMATE screen."""
STATUS_RECT = (216, 0, 264, TOP_BAR_HEIGHT)
"""Selected board and its state; tapping rescans."""

SLOT_COLUMNS = 6
"""Slot buttons in one row."""
SLOT_LEFT, SLOT_TOP = 2, 46
"""Corner of the slot grid."""
SLOT_WIDTH, SLOT_HEIGHT = 76, 40
"""Size of a slot button."""
SLOT_GAP = 4
"""Space between slot buttons."""
SLOT_BOARD_GAP = 4
"""Extra space between the rows of LED board A (slots 0 to 11) and board B (12 to 23)."""

BRIGHTNESS_MINUS_RECT = (2, 228, 56, 40)
"""Button that lowers the brightness."""
BRIGHTNESS_SLIDER_RECT = (62, 228, 296, 40)
"""Brightness slider."""
BRIGHTNESS_PLUS_RECT = (362, 228, 56, 40)
"""Button that raises the brightness."""
BRIGHTNESS_NUMBER_RECT = (424, 228, 52, 40)
"""Brightness as a number; not a touch target."""

ALL_ON_RECT = (2, 274, 156, 42)
"""Button that lights every slot of the selected board."""
ALL_OFF_RECT = (162, 274, 156, 42)
"""Button that switches every slot of the selected board off."""
SOLO_RECT = (322, 274, 156, 42)
"""Toggle of the one-slot-only mode."""

ANIMATION_COLUMNS = 3
"""Animation buttons in one row."""
ANIMATION_LEFT, ANIMATION_TOP = 2, 48
"""Corner of the animation grid."""
ANIMATION_WIDTH, ANIMATION_HEIGHT = 156, 54
"""Size of an animation button."""
ANIMATION_GAP = 4
"""Space between animation buttons."""
