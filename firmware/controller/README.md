# Controller board firmware

Firmware for the ATmega4808 on the controller board. It is plain C (avr-gcc) with no Arduino framework. The controller
is the I2C master of the six [driver boards](../README.md), reads the push button, the light sensor, the battery
voltage and the charger, and switches the driver boards' 5 V rail.

Nothing here has run on hardware. See "Not verified" at the end.

## What it does

| State (number in the log) | What happens | Leaves when |
|---|---|---|
| CLOSED (0) | Driver rail off, power-down sleep, light read twice a second. No selection. | Light, or any press (also in a dark room): to WAKE. |
| WAKE (1) | Rail on, a light runs over the slots. | Short press or 8 s: to IDLE. Long press: DRAW. |
| IDLE (2) | Rail off, asleep, light read once a second. | Short press: DRAW if there is no selection, else SHOW. Long press: DRAW. Dark for 60 s: to CLOSED. |
| DRAW (3) | Ten new slots are picked and a selection animation plays. Presses do nothing. | The animation ends: to SHOW. |
| SHOW (4) | The picked slots are lit. | Short press or 10 minutes: to IDLE, keeping the selection. Long press: DRAW. |
| BATTERY (5) | The battery gauge. | 5 s: to SHOW if it was called from there, else IDLE. Short press: to IDLE. Long press: DRAW. |
| LOCKOUT (6) | Low battery, no charger: rail off, power-down sleep. Presses and light do nothing. No selection. | Charger plugged in, or battery at 3.5 V: to CLOSED. |

- The box starts in WAKE when power is applied, or in LOCKOUT with a low battery and no charger.
- A long press acts when the button has been held for 800 ms, not on release.
- A press is judged by the state in which it began. One that began in DRAW or CLOSED does nothing. A short press is
  ignored if the state has changed before the release (a time limit ran out). A long press that began in WAKE, IDLE
  or SHOW draws a new ten even if the state has changed meanwhile.
- The press that wakes the box from CLOSED does nothing else, however long it is held.
- The dark time of 60 s starts again on entering IDLE and on every press.
- The light sensor is read only when the driver rail is off and has decayed. A closed lid is therefore noticed only
  in IDLE: after closing it during WAKE or SHOW, the state times out first.

### Battery and charger

Both inputs are read every 0.5 s in every state.

- **Double tap:** a second press that starts within 300 ms of the release of a short press shows the gauge. The first
  press acts at once, as always; a draw that it started is dropped. After a press the rail stays on, dark, until the
  300 ms are over. A double tap whose first press began in CLOSED, DRAW, BATTERY or LOCKOUT does nothing.
- **Gauge:** registers 0 up to the charge left, 1 to 24, on all six driver boards, whatever the number of slots in use.
  The charge comes from a table of the voltage of a resting cell and the average of the last eight readings with the
  rail off. While charging, 100 mV are taken off and the last lit slot blinks; the gauge
  then stops at 22 of 24 slots, even with a full battery.
- **Lockout:** eight readings in a row (4 s) below 3.3 V, with no charger. At power-up the first reading decides, so that
  a low battery does not light the LEDs after each restart. Two readings in a row (1 s) that show a
  charger end it, as do eight at 3.5 V or more. It goes to CLOSED, which reads the light at once: an open box wakes.
- **No battery:** a reading below 2.0 V, such as an open input. Then there is no lockout and no gauge, and a double tap
  is two presses.

### Slots in use

The number of card slots in use, 1 to 144, is built into the firmware: `CONFIG_SLOTS_IN_USE` in `src/config.h`, 144
as it stands. The box cannot read or change it. When cards are added, change the number and reflash through J3 (see
"Flashing"), or build with `--slots N` (see "Building"). The slots in use are slot 0 up to the number less one, without
gaps. With 1 to 9, all of them are lit as the selection. The animations and the draw use only the slots in use; the
battery gauge does not depend on the number.

Slot 0 is at the driver end of the tray furthest from the controller. Slot s is on the driver board at address
`0x20 + s / 24`, register `s % 24`.

### Driver rail

Switch-on: SW_EN high, wait for the rail (VSENSE at 4.5 V), release SDA and SCL, power the pull-ups (PF3), free a
stuck bus, enable the TWI host, then send zeros to all six addresses every 20 ms until all answer, for at most 600 ms.
The driver firmware waits 200 ms after start before it listens.

Switch-off: all brightness to zero, 20 ms, TWI disabled, then PF3, SDA and SCL driven low, then SW_EN low. Then wait
for the rail to fall below 0.3 V, for at most 3 s.

The sequence never blocks, so a press during switch-off is handled. If the rail is still above 4.5 V it is switched on
again at once. If it has already started to fall, the fall is completed first so that the driver boards reset
cleanly, and the rail then comes up again.

### Faults

- A driver board that does not answer is skipped; the others are still written. Every wait on the bus has a time
  limit (estimated at about 4 ms per wait). A board that holds SDA or SCL low for good stops the whole bus: no software can prevent that.
- If the rail is below 3.0 V after 300 ms, it is switched off again and the states run on without LEDs. It is tried
  again the next time the LEDs are needed.
- The status LED is on while the LEDs are wanted and a driver board or the rail has failed.

### Random selection

A partial Fisher-Yates shuffle with rejection sampling, so there are no repeats and no modulo bias. The numbers come
from a 32-bit xorshift generator. It is stirred at each button event with the millisecond time and with the TCB0
count that the pin interrupt took at the last edge (0.1 us steps at 10 MHz), and with each light reading. Its state
is saved in EEPROM after each draw.

The count is unpredictable for edges that arrive while TCB0 runs: the release of a short press, and presses during
the animations. An edge that wakes the processor from power-down finds TCB0 where it stopped, so it adds little; a
long press from IDLE or SHOW therefore relies mostly on the state carried over from earlier events.

### Sleep

In CLOSED, IDLE, SHOW and LOCKOUT the processor is in power-down and wakes on the button (PD6) or the periodic interrupt of the
RTC (every 1/16 s). It uses idle sleep with a 1 ms timer while a press is being timed, during the animations and the gauge and
while the rail is switching. Unused and analog pins have their input buffers off, the ADC is enabled only for a
reading, and the sensor divider is powered only around a sample.

## Wires

The button and the light sensor are wired to the bottom row of holes: the button to B1 and the GND hole beside it, the
sensor to LDR and the GND hole beside it. The hole USB takes the wire from the pin USB of the PowerBoost 1000C and the
hole BAT the wire from its pin Bat.

## Constants to tune

All are in `src/config.h`.

| Constant | Value | Meaning |
|---|---|---|
| `CONFIG_LIGHT_DARK_READING` | 460 | Dark at or above this reading (0.45 of 1023). |
| `CONFIG_LIGHT_LIGHT_READING` | 297 | Light at or below this reading (0.29 of 1023). |
| `CONFIG_SLOTS_IN_USE` | 144 | Card slots in use: see "Slots in use". |
| `CONFIG_DARK_HOLD_MS` | 60000 | Dark time in IDLE before CLOSED. |
| `CONFIG_LONG_PRESS_MS`, `CONFIG_DEBOUNCE_MS` | 800, 30 | Button timing. |
| `CONFIG_WAKE_TIMEOUT_MS`, `CONFIG_SHOW_TIMEOUT_MS` | 8000, 600000 | State time limits. |
| `CONFIG_SHOW_BRIGHTNESS` | 180 | Brightness of the picked slots. |
| `CONFIG_BATTERY_FULL_SCALE_MV` | 6600 | Battery voltage at a reading of 1023: see "Calibrating the battery gauge". |
| `CONFIG_BATTERY_LOW_MV`, `CONFIG_BATTERY_OK_MV` | 3300, 3500 | Lockout below, release at or above. |
| `CONFIG_BATTERY_SHOW_MS`, `CONFIG_BATTERY_BRIGHTNESS` | 5000, 120 | Duration and brightness of the gauge. |
| `CONFIG_DOUBLE_TAP_MS` | 300 | Longest pause between the two taps. |
| `CONFIG_BUS_HZ` | 400000 | Set to 100000 if the bus is unreliable. |
| `CONFIG_DEBUG_UART_ENABLE` | 1 | Set to 0 after tuning: see below. The test jig needs 1. |

The two light thresholds are estimates for a 1 Mohm resistor and a common 5 mm light dependent resistor. They have to
be set on the real box.

### Calibrating the battery gauge

The readings are ratios of the 3.3 V supply, which can be 2 % off, and the voltage of the cell changes little between a
quarter and three quarters full. Without calibration the gauge can be 25 to 35 points off in that range; with it about
8 points, and about 20 while charging (calculated, not measured). With the charger unplugged and the LEDs off, measure
the battery with a meter and read V from the debug output, then set
`CONFIG_BATTERY_FULL_SCALE_MV` to 1023 x battery voltage in mV / V.

### Debug output and reading the light level

The debug output is on TP2 (marked TX, PF0), a test pad on the back of the board. Connect the RX line of a 3.3 V USB
serial adapter to it and the adapter's ground to any GND hole or pad, at 115200 baud, 8 data bits, no parity, 1 stop
bit. The board only sends; it has no serial input.

The back of the board faces into the box once it is mounted. To tune the light level inside the box, solder a wire to
TP2 before mounting the board.

There are five kinds of line:

- `F=4 N=<slots> R=<flags>`: once at start, with the firmware version, the slots in use and the reset cause
  (1 = power-on).
- `S=2 N=144`: the state (numbers in the table above) and the slots in use, at start and at each change.
- `L=412 D=0`: a light reading (0 to 1023, more dark = higher) and the answer (1 = dark).
- `B=1 P=<1 or 0>`: the button pressed or released.
- `V=<battery> U=<charger>`: the two raw readings (0 to 1023, about 155 per volt at the hole), at start, when the battery
  or the charger appears or goes or the battery becomes low or good, and every 8 s.

**Set `CONFIG_DEBUG_UART_ENABLE` to 0 after tuning.** The debug output is estimated to add about 6 uA in CLOSED,
more than the rest of the microcontroller draws there (calculated, not measured).

Readings come only in CLOSED and IDLE. Wake the box, press once to reach IDLE, and read the values with the lid open
in your dimmest room, then with the lid closed. Set the dark threshold below the closed reading and the light
threshold above the open reading, with the light one lower than the dark one. If the closed reading is not clearly
above the dim room reading, the sensor or the 1 Mohm resistor needs changing.

## Files

| File | Purpose |
|---|---|
| `src/config.h` | Constants, including those to tune. Portable. |
| `src/board.h` | Pin tables and fixed numbers. Portable. |
| `src/controller.h/.c` | Joins everything below. Portable. |
| `src/state.h/.c` | State machine. Portable. |
| `src/power.h/.c` | Rail and bus sequencer. Portable. |
| `src/button.h/.c`, `src/light.h/.c` | Press classifier, light filter. Portable. |
| `src/battery.h/.c` | Battery and charger decisions, gauge value. Portable. |
| `src/slots.h`, `src/draw.h/.c`, `src/rng.h/.c`, `src/animation.h/.c` | Slot map, draw, generator, frames. Portable. |
| `src/twi_baud.h` | TWI baud value. Portable. |
| `src/hal.h` | What the portable code asks of the hardware. |
| `src/hal_avr.h/.c` | Pins, ADC, debug UART, EEPROM (AVR). |
| `src/image_marker.c` | The text `LCTFW:controller;`, by which the test jig and its tools know the image. |
| `src/twi.h/.c` | TWI0 host on PC2/PC3 (AVR). |
| `src/main.c` | Clock, timers, interrupts and sleep (AVR). |
| `host_tests/` | Tests of the portable code against a model of the board. |
| `tools/build.py` | Builds the firmware with avr-gcc. |
| `tools/check_pin_map.py` | Compares `src/board.h` with the board design. |

There is no PlatformIO project for this firmware.

## Building

All commands are run from the project folder (the parent of `firmware/`).

```
.venv\Scripts\python.exe firmware\controller\tools\build.py
```

`--slots N` builds for N card slots in use (1 to 144) without editing `src/config.h`, for example
`build.py --slots 60`. The build prints the number it used. A later build without the option, including the one the
test jig's `flash` command runs, uses the number in `src/config.h` again, so put a number that is to stay into that
file.

The tools are found as for the driver firmware (`AVR_GCC_BIN`, else the Arduino IDE's toolchain). The outputs are
`firmware/controller/build/controller_firmware.elf`, `.hex` and `.lss`. Warnings fail the build. The link flag
`--undefined=image_marker` keeps the marker, which no code refers to.

Host tests (CMake and the MSVC build tools) and pin check:

```
cmake -S firmware\controller\host_tests -B firmware\controller\host_tests\build
cmake --build firmware\controller\host_tests\build --config Debug
ctest --test-dir firmware\controller\host_tests\build -C Debug --output-on-failure
.venv\Scripts\python.exe firmware\controller\tools\check_pin_map.py
```

The pin check imports the `lit_card_tray` package, so the package must be installed in the virtual environment
(`pip install -e .`), or `PYTHONPATH` must name the project folder.

## Flashing

Untested.

### First programming and test

The [test jig](../test_jig/README.md) programs and tests the board through the J5 pads on the back, before the board is
mounted:

```
.venv\Scripts\python.exe firmware\test_jig\tools\jig.py flash controller
```

Without the jig, use a serial UPDI adapter switched to 3.3 V, as for the driver board, on the three J5 pads: UPDI, GND,
3V3 in the driver board's order. Reach them with a pogo clip or temporary wires, or use J3 if its pin header is
fitted. Connect 3V3 only when the board has no 5 V input.

### Reflashing in the assembled box

J3 is a three-pin right-angle header at the top edge of the board (not part of the factory assembly: solder it before
the board is mounted), reached through the opening in the top of the back piece of the tray, so nothing
has to be taken apart. Its pins are UPDI, GND and 3V3, in the order of J3 of the driver board. Seen from above, UPDI is
the pin nearest the centreline of the tray (taken from the layout, not checked on a printed tray).
Plug a three-pin female dupont connector from the serial UPDI adapter onto it. **The connector is not keyed:** reversed,
it swaps UPDI and 3V3, with GND still in the middle.

**With the board powered by its own supply (battery and PowerBoost in the box), connect only UPDI and GND and leave
the adapter's 3V3 pin unconnected.** Connecting it would join two 3.3 V sources. Connect 3V3 only to power a bare board
from the adapter.

### Command

For either set of pads, after a build, with `pymcuprog` (`COM3` is an example port):

```
pymcuprog write -t uart -u COM3 -d atmega4808 -f firmware\controller\build\controller_firmware.hex --erase --verify
```

No fuse changes are needed: the firmware divides the 20 MHz (or 16 MHz) oscillator by two. A chip erase also erases
the saved generator state, which does no harm.

## Not verified

- Nothing has run on hardware. The AVR files (`main.c`, `hal_avr.c`, `twi.c`) have no tests; they were written from
  the data sheet (DS40002173C) and compile without warnings. The host tests use a simple model of the rail, the
  driver boards and the sensor.
- Errata: a review read Microchip's online errata for revision B and found nothing that affects this firmware
  (RTC.CTRLA is never written, and the ADC clock is below 1.5 MHz).
- Current consumption in each state. The periodic interrupt, the debug output and a button held down (the pull-up
  draws about 0.1 mA) all add to the sleep current.
- The rail thresholds and time limits against the real switch circuit, and whether the driver boards restart cleanly.
- The bus at 400 kHz over the chain of six boards; the rise time used for the baud rate (200 ns) is assumed.
- The light thresholds, the debounce time, and how the animations look.
- The battery thresholds and the charge table, the charger detection, and the gauge on a real cell.
- Brown-out detection is off (the factory fuse setting). Removing power during the EEPROM write can corrupt the saved
  generator state; any value is accepted at the next start. If the battery's protection cuts the supply and the charger
  comes back while the 3.3 V is still falling, the processor may not restart cleanly; unplug and wait if it hangs.
