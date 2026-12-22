"""
Every threshold and duration of the test. The comment of each value gives its derivation, or says ESTIMATE when
the value has not been derived from a data sheet and not been measured. Nothing has been verified on hardware.
"""

###### ADC ######

ADC_FULL_SCALE_V = 3.3
"""ADC reference: the 3.3 V rail of the Pico, a few percent accurate."""
ADC_AVERAGES = 16
"""Reads averaged per measurement."""
MUX_SETTLE_MS = 8
"""The jig rules ask for about 7 ms: 10 nF through up to 80 kohm is 0.8 ms per time constant."""

###### SUPPLY SWITCH ######

POWER_GUARD_MS = 100
"""How long the current is watched after switching on. ESTIMATE."""
POWER_GUARD_PERIOD_MS = 1
"""Sampling period of the guard."""
INRUSH_BLANKING_MS = 10
"""About 45 uF through 22 ohm has a time constant of 1 ms, so charging is over after 10 ms."""
OVERCURRENT_A = 0.100
"""A dead short draws 5 V / 22 ohm = 0.23 A, 1.1 W in the 1 W R20; the board needs far less than 0.1 A."""
OFF_VOLTAGE_MAX_V = 1.0
"""V_SW and VBUS below this count as switched off. ESTIMATE."""
DISCHARGE_TIMEOUT_MS = 10000
"""Longest wait for a supply to discharge. ESTIMATE."""
DISCHARGED_3V3_MAX_V = 0.5
"""The microcontroller is reset for certain below this. ESTIMATE."""
POLL_MS = 10
"""Period of the slow polling loops."""
SUPPLY_SETTLE_MS = 50
"""Wait after switching on, or after start-up, before measuring. ESTIMATE."""

###### SUPPLIES ######

VSW_V = (4.2, 5.3)
"""5 V supply less the diode D1 of the jig. ESTIMATE."""
VBUS_MIN_V = 3.9
"""VSW less the drop of R20 at 40 mA (0.9 V) is about 3.9 V. ESTIMATE."""
RAIL_3V3_V = (3.10, 3.50)
"""XC6206 regulator, 3.3 V +-2 %, plus the ADC reference error."""
VM_DROP_V = (0.2, 1.0)
"""VBUS - VM is the forward drop of D1 (SM4007PL) at a few mA. Below 0.2 V, solder jumper SJ4 is probably closed."""
CURRENT_ASLEEP_A = (0.0005, 0.040)
"""Supply current before programming. ESTIMATE."""
CURRENT_AWAKE_A = (0.003, 0.060)
"""Supply current with the four drivers awake. ESTIMATE."""
NSLEEP_MIN_V = 2.6
"""High level of a 3.3 V output, with margin."""
VINT_V = (2.9, 3.7)
"""DRV8833 internal supply, 3.3 V nominal. ESTIMATE of the tolerance."""
VCP_ABOVE_VM_MIN_V = 2.0
"""The charge pump has to be well above VM. ESTIMATE."""
VCP_MAX_V = 13.0
"""Upper bound of the charge pump voltage. ESTIMATE."""

###### LOGIC LEVELS ######

LOGIC_HIGH_MIN_V = 2.0
"""A signal above this is high."""
LOGIC_LOW_MAX_V = 0.8
"""A signal below this is low."""
JUMPER_OPEN_MIN_V = 2.5
"""An address line with an open jumper is pulled up to 3.3 V."""
JUMPER_CLOSED_MAX_V = 0.5
"""An address line with a closed jumper is at ground."""

###### START-UP AND FAULT ######

STATUS_PULSE_MS = (100, 300)
"""The firmware holds STATUS high for 200 ms at start-up (STARTUP_LED_MS); power-up time is inside the tolerance."""
STATUS_PULSE_TIMEOUT_MS = 600
"""Longest time after switching on in which the whole pulse must have been seen."""
STATUS_POLL_MS = 1
"""Sampling period of STATUS."""
FAULT_RESPONSE_MS = 50
"""The idle loop of the firmware copies nFAULT to STATUS on every interrupt, within 1 ms. ESTIMATE of the margin."""
FAULT_SETTLE_MS = 5
"""Wait after releasing nFAULT before reading it: R2 (10 kohm) recharges the line in microseconds. ESTIMATE."""

###### UPDI ######

UPDI_BAUD = 115200
"""Normal UPDI baud rate."""
UPDI_BREAK_BAUD = 300
"""A UART break at this rate is 13 bits = 43 ms; UPDI needs at most 24.6 ms."""
UPDI_BREAK_GAP_MS = 100
"""Wait between the two breaks."""
UPDI_AFTER_BREAK_MS = 2
"""Wait between the last break and the first SYNCH: the chip needs about 0.2 ms to enable UPDI and gives up after about
14 ms. ESTIMATE: these two figures are from memory of the data sheet and have not been looked up."""
UPDI_TIMEOUT_MS = 100
"""Read and write timeout of the UART. ESTIMATE."""
UPDI_RX_BUFFER = 512
"""Holds the echo of a whole page write."""
UPDI_CONNECT_TRIES = 3
"""Attempts at the double break."""
UPDI_UNLOCK_TIMEOUT_MS = 100
"""Longest wait for the chip to leave reset unlocked. ESTIMATE."""
UPDI_ERASE_TIMEOUT_MS = 500
"""Longest wait for a locked chip to be erased and unlocked. ESTIMATE."""
NVM_TIMEOUT_MS = 100
"""Longest wait for the flash controller; a chip erase takes a few ms. ESTIMATE."""

###### I2C ######

I2C_HZ = 100000
"""Bus clock."""
I2C_TIMEOUT_US = 50000
"""The client stretches the clock for up to 0.15 ms; this is far above it."""

###### SAMPLING ######

SAMPLE_HZ = 50000
"""Samples per second of the eight outputs and PF3, PF4."""
SAMPLE_COUNT = 3000
"""60 ms, which always holds two whole frames of 16.7 ms between three PF3 edges."""
CAPTURE_TIMEOUT_MS = 200
"""A capture takes 60 ms."""

###### FRAME AND OUTPUTS ######

PF3_PERIOD_MS = 1000.0 / 30.0
"""PF3 toggles at every frame start, 60 per second, so its period is 33.3 ms."""
PF3_PERIOD_TOLERANCE = 0.04
"""Relative tolerance: oscillator tolerance of the microcontroller and sampling. ESTIMATE."""
SLICES_PER_FRAME = 24
"""Each slot is lit only within its own 1/24 of a frame."""
BRIGHTNESS_MAX = 255
"""Brightness byte for a whole slice."""
OUTPUT_SETTLE_MS = 40
"""A write is shown within one frame plus one slice (17 ms)."""
FULL_SLOT_TOLERANCE = 0.006
"""Allowed error of the 1/24 duty of a lit slot. ESTIMATE; sampling error over two frames is about 0.001."""
STRAY_FRACTION_MAX = 0.002
"""A line that should not be driven may differ from the bias level in this fraction of samples. ESTIMATE."""
STUCK_FRACTION_MIN = 0.99
"""A line at one level in at least this fraction of samples is reported as stuck."""
BRIGHTNESS_STEPS = (64, 128, 192)
"""Brightness values tried on the slots of BRIGHTNESS_SLOTS."""
BRIGHTNESS_SLOTS = (0, 7, 18)
"""One slot on each of three different anode lines, on both LED boards."""
BRIGHTNESS_TOLERANCE = 0.004
"""Allowed error of the duty at part brightness. ESTIMATE."""
ALL_ON_SLOTS_PER_LINE = 3
"""With all slots lit, each line is anode in three slices of a frame and cathode in three."""
ALL_ON_TOLERANCE = 0.012
"""Three times the tolerance of one slice, roughly. ESTIMATE."""

###### USER INTERFACE AND NETWORK ######

DEBOUNCE_MS = 30
"""The start button must be stable this long."""
IDLE_PERIOD_MS = 10
"""Period of the idle loop."""
BLINK_MS = 200
"""Length of the LED blink at boot."""
WIFI_RETRY_MS = 15000
"""Time between connection attempts."""
HTTP_PORT = 80
"""Port of the report server."""
HTTP_TIMEOUT_MS = 500
"""A client that has not sent its request after this long is dropped. Browsers open spare connections that send nothing, and these hold up the idle loop."""
HTTP_REQUEST_MAX_BYTES = 4096
"""At most this much of a request is read."""
