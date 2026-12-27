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
"""Wait between the last break and the first SYNCH. Data sheet: the chip needs up to 200 us to enable UPDI (tUPDI)
and gives up after 200 us to 14 ms (tDebZ)."""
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

###### BOARD IDENTIFICATION ######

IDENTIFY_AFTER_RESET_MS = 200
"""Wait after the microcontroller was put in reset. The drivers then sleep, and after they had been awake the drop of
D1 at the few microamps of a sleeping board is by then moving by less than IDENTIFY_DROP_STABLE_V per reading interval.
ESTIMATE."""
IDENTIFY_BIAS_SETTLE_MS = 2
"""Wait after changing BIAS before reading the eight lines: 10 kohm into at most 1 nF is 10 us."""
IDENTIFY_LINE_READS = 3
"""Reads of the eight lines with BIAS high, which must agree on a controller board. ESTIMATE."""
IDENTIFY_LINE_READ_GAP_MS = 1
"""Time between those reads. ESTIMATE."""
NFAULT_DISCHARGE_MS = 2
"""How long the pull-up probe holds GP15 low: C11 100 nF through R13 and the jig's R7 (2 kohm) is 0.2 ms."""
NFAULT_RECOVERY_US = 150
"""Time after release at which GP15 is read. With R2 (10 kohm into at most 200 pF, 2 us) it is high; a controller's
C11 (100 nF), which has no pull-up while the chip is in reset, is still low."""
NFAULT_RECOVERY_MAX_US = 400
"""A read later than this is discarded. ESTIMATE."""
NFAULT_RECOVERY_TRIES = 3
"""Attempts to read in time before the probe gives no answer. ESTIMATE."""
IDENTIFY_DROP_INTERVAL_MS = 150
"""Time between the two readings of VBUS - VM: a rail discharging through 1 kohm and 110 uF (0.11 s) moves by volts
in this time; the rise takes under 30 ms (ESTIMATE)."""
IDENTIFY_DROP_STABLE_V = 0.1
"""Largest difference between the two readings of a diode drop. ESTIMATE."""
IDENTIFY_BUTTON_DISCHARGE_MS = 5
"""How long P9 is pulled low before its pull-up is switched on: C11 (at most 115 nF) through R13 and the jig's R7
(2 kohm) is 0.23 ms per time constant."""
IDENTIFY_CHARGER_SETTLE_MS = 60
"""Wait before the pull-up of GP2 is switched on: C12 (at most 115 nF) discharges through R16 (100 kohm) with 11.5 ms
per time constant. Nothing drives the pin."""
IDENTIFY_RISE_EARLY_US = 100
"""First read after a pull-up of the Pico is switched on. The pull-up is taken as 30 to 90 kohm (RP2350 data sheet,
table 1683: 32 to 86 kohm at 3.3 V) and C11 and C12 as 60 to 115 nF (ESTIMATE). P9 then has a time constant of at
least (30 + 2) kohm x 60 nF = 1.9 ms and is at 0.4 V or less; P1 has at least (31 || 100) kohm x 60 nF = 1.4 ms and is at
0.3 V or less. An open contact (under 200 pF, 18 us at 90 kohm) and a driver board are high."""
IDENTIFY_RISE_EARLY_MAX_US = 300
"""A first read later than this is discarded: P9 is then at 0.65 V and P1 at 0.6 V at most, below the 0.8 V low
level."""
IDENTIFY_RISE_LATE_MS = 20
"""Second read. P9 with the longest time constant, (90 + 2) kohm x 115 nF = 10.6 ms, is then at 2.8 V, above the
2.0 V high level. P1 ends between 1.7 and 2.5 V (the divider against R16), so its second level proves nothing and is
only reported."""
IDENTIFY_RISE_TRIES = 3
"""Attempts to make the first read in time before the probe gives no answer. ESTIMATE."""

###### CONTROLLER BOARD ######

CTRL_BOOT_LINE_TIMEOUT_MS = 500
"""Longest wait for the first debug line: 64 ms start-up time of the default fuse, plus the regulator. ESTIMATE."""
CTRL_DEBUG_POLL_MS = 5
"""Period of polling the debug output. ESTIMATE."""
CTRL_SW_EN_TIMEOUT_MS = 500
"""Longest wait for SW_EN to go high after the start. ESTIMATE."""
CTRL_STATUS_ON_TIMEOUT_MS = 1500
"""CONFIG_RAIL_UP_TIMEOUT_MS 300 + CONFIG_BOOT_TIMEOUT_MS 600 of the firmware, plus margin. ESTIMATE."""
CTRL_RAIL_UP_TIMEOUT_MS = 600
"""Longest wait for the switched rail to reach VBUS. ESTIMATE."""
CTRL_RAIL_DROP_MAX_V = 0.2
"""Largest VBUS - rail with the rail on: Q1 drops millivolts at 5 mA, the rest is the difference between two ADC
paths. ESTIMATE."""
CTRL_RAIL_OFF_MAX_V = 0.5
"""The switched rail counts as off below this. ESTIMATE."""
CTRL_RAIL_OFF_TIMEOUT_MS = 3000
"""CONFIG_RAIL_OFF_TIMEOUT_MS of the firmware."""
CTRL_VIN_LDO_MIN_V = 3.0
"""Lowest regulator input. ESTIMATE."""
CTRL_VIN_LDO_DROP_V = (-0.15, 1.0)
"""VBUS less the regulator input, so that the limit follows the 5 V supply. The drop is across R1, 100 ohm: 1.0 V at
10 mA. The two are read through different dividers (0.5 from 0.1 % parts, 390k / 100k from 1 % parts), which can differ
by about 0.1 V at 5 V, hence the negative lower limit. ESTIMATE."""
CTRL_DISCHARGE_TIMEOUT_MS = 20000
"""Longest wait for the 3.3 V of the controller board to fall after switching off: it has a regulator behind 100 ohm
and little load on it, so it takes longer than the driver board's. ESTIMATE."""
CTRL_CURRENT_START_A = (0.0005, 0.040)
"""Supply current before programming. ESTIMATE."""
CTRL_CURRENT_WAKE_A = (0.004, 0.040)
"""Supply current with the rail on. ESTIMATE."""
CTRL_CURRENT_IDLE_A = (0.0008, 0.0030)
"""Supply current asleep: 2 x 3.3 V / 4.7 kohm = 1.4 mA through the jig's pull-ups while the firmware holds the bus
low. ESTIMATE."""
CTRL_BUS_READS = 20
"""Reads of SDA and SCL, one per CTRL_BUS_READ_GAP_MS. ESTIMATE."""
CTRL_BUS_READ_GAP_MS = 1
"""Time between those reads. ESTIMATE."""
CTRL_BUS_HIGH_MIN = 18
"""Reads of CTRL_BUS_READS that must be high on an idle bus with the rail on. ESTIMATE."""
CTRL_PRESS_SHORT_MS = 150
"""A short press; the firmware debounces for 30 ms and takes 800 ms as a long press. ESTIMATE."""
CTRL_PRESS_LONG_MS = 1000
"""A long press, above the 800 ms of the firmware. ESTIMATE."""
CTRL_BUTTON_REPORT_MS = 300
"""Longest wait for the debug line of a button edge. ESTIMATE."""
CTRL_NO_BATTERY_READING_MAX = 8
"""Battery reading with nothing on the input: the firmware README gives 0 to 2 for an open input (R18 holds it at
ground). 8 is 26 mV at the pin. ESTIMATE of the margin."""
CTRL_NO_CHARGER_READING_MAX = 20
"""Charger reading with the input held low: 0 V apart from the offset of the converter and the ground difference
between jig and board; 20 is 65 mV. ESTIMATE."""
CTRL_CHARGER_READING = (940, 1023)
"""Charger reading with GP2 high. The pad is at the Pico's 3.3 V less the drop of 1 kohm against R16 100 kohm (factor
100/101), and is read against the board's own 3.3 V: 1023 x 100/101 = 1013 nominal. With the Pico's supply 3 % low, the
board's 3 % high and 1 % resistors it is 953; with the errors the other way the converter clips at 1023. The limit is
below 953; the firmware itself takes 667 and more as a charger. ESTIMATE of the tolerances."""
CTRL_CHARGER_WAIT_MS = 1600
"""Time the input is held each way. The firmware takes a change after two samples 0.5 s apart, so at most 1.0 s passes
before its line; the rest is margin for the tick of 62.5 ms and the tolerance of its 32 kHz oscillator. ESTIMATE."""
CTRL_LIGHT_PULSE_V = (0.95, 1.22)
"""Light line while the firmware powers it, with no sensor: 3.3 x 490 / 1490 = 1.085 V, 12 % either way. ESTIMATE."""
CTRL_LIGHT_OFF_MAX_V = 0.15
"""Light line outside the pulse. ESTIMATE."""
CTRL_LIGHT_READING = (300, 375)
"""Reading of the firmware on the jig: 1.085 / 3.3 x 1023 = 336. ESTIMATE."""
CTRL_LIGHT_WAIT_MS = 1500
"""The firmware samples once per second and powers the sensor for 125 ms. ESTIMATE."""
CTRL_DRAW_TIMEOUT_MS = 6500
"""300 + 600 + CONFIG_DRAW_MS 3600 of the firmware, plus margin. ESTIMATE."""
CTRL_FRAME_DWELL_MS = 100
"""Longest wait for a frame to one address; frames come every 20 ms. ESTIMATE."""
CTRL_REFRESH_WAIT_MS = 1300
"""Longest wait for a frame after the draw; the firmware refreshes every second. ESTIMATE."""
CTRL_PICK_COUNT = 10
"""Slots the firmware picks in one draw (all of them when there are fewer)."""
CTRL_PICK_BRIGHTNESS = 180
"""Brightness byte of a picked slot in the firmware."""
CONTROLLER_BUS_CHECK = True
"""False skips the frame checks, for a jig where machine.I2CTarget does not work."""
DEBUG_BAUD = 115200
"""Debug output of the controller; its internal oscillator is a few percent off and mid-bit sampling tolerates about
5 %. ESTIMATE."""
DEBUG_BUFFER_CHARS = 4096
"""Characters the capture holds between power-on and power-off. ESTIMATE."""

###### HTTP SERVER AND UPKEEP ######

HTTP_HEADER_MAX_BYTES = 2048
"""Largest header block of a request."""
HTTP_HEADER_TIMEOUT_MS = 2000
"""A client that has not sent its header block after this long is dropped. ESTIMATE."""
HTTP_BUSY_HEADER_TIMEOUT_MS = 150
"""The same during a run, which waits meanwhile. ESTIMATE."""
HTTP_BUSY_PERIOD_MS = 250
"""During a run the server is polled at most this often. ESTIMATE."""
HTTP_BODY_IDLE_MS = 3000
"""Longest time without progress while a body is received. ESTIMATE."""
HTTP_BODY_TOTAL_MS = 20000
"""Longest time for a whole body. ESTIMATE."""
HTTP_SEND_TIMEOUT_MS = 5000
"""Longest time to send a response. ESTIMATE."""
HTTP_BUSY_SEND_TIMEOUT_MS = 250
"""The same during a run: a controller test step has about 8 s. ESTIMATE."""
UPDATE_FILE_MAX_BYTES = 32768
"""Largest program file accepted by an update; the largest module is about 12 KB."""
NONCE_LIFETIME_S = 30
"""Age at which a nonce stops being valid. ESTIMATE."""
NONCE_MAX_USED = 64
"""Used nonces remembered; one poll per second fills 30."""
NONCE_RETRY_AFTER_S = 5
"""Retry-After of the 503 answer when the used set is full. ESTIMATE."""
RESTART_DELAY_MS = 500
"""Time between answering a request that restarts the Pico and the restart. ESTIMATE."""
WATCHDOG_FALLBACK_MS = 8300
"""Watchdog time where MicroPython refuses WATCHDOG_MS: 1.26 to 1.28 allow at most 8388 ms on the RP2350. Every wait
feeds the watchdog more often than this."""
WATCHDOG_MS = 16000
"""Watchdog period; the port's limit on the RP2350 is 16777 ms. main.py uses the same for a pending program."""
UPDATE_CONFIRM_TIMEOUT_S = 180
"""An updated program that has had no signed request after this long is restarted. ESTIMATE."""
UPDATE_TRIES = 2
"""Boots an updated program gets to be confirmed before the old one returns. ESTIMATE."""
UPDATE_ACTIVATE_MAX_BYTES = 8192
"""Largest body of an activation; 30 files take about 3 KB."""
STEP_FAILURES_BEFORE_RESTART = 50
"""Passes of the idle loop that may fail in a row before the Pico is restarted. ESTIMATE."""
STEP_FAILURE_RESTART_MIN_UPTIME_S = 120
"""No restart for failing passes before this uptime, so that a lasting fault cannot restart in a quick loop. ESTIMATE."""
WIFI_REINIT_AFTER_MS = 300000
"""After this long offline the WiFi interface is switched off and on. ESTIMATE."""
LOG_LINES = 200
"""Lines of the event log kept in RAM."""
HISTORY_RUNS = 10
"""Runs listed in the status."""
