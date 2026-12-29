# Bench tester

A MicroPython program for a Raspberry Pi Pico 2 W with a touch screen. The Pico is the I2C master of one or more LED
driver boards, so that an assembled card tray can be tested without the controller board. On the screen you switch
single slots on and off, set the brightness and play animations.

On 2026-12-29 it ran on the Pico with the screen and one driver board; see "Verified and not verified" at the end.

## Parts

- Raspberry Pi Pico 2 W with MicroPython (written for 1.29).
- 4.0 inch 480x320 TFT with an ST7796S display controller and an FT6336U capacitive touch controller.
- An assembled driver board, or several chained, each flashed with the driver firmware, with its LED boards.
- Four wires from the Pico to connector J1 or J2 of a driver board, two 4.7 kohm resistors and a USB cable.

## Wiring

**The power pins of the tray bus carry 5 V, and SDA and SCL are 3.3 V logic.** Do not connect 5 V to GP10, GP11 or the
3V3 pin.

| Driver board J1 or J2 pin | Signal | Pico 2 W |
|---|---|---|
| 1 (or 6) | GND | pin 13 (GND) |
| 2 (or 5) | 5 V | pin 40 (VBUS, the 5 V of the USB cable) |
| 3 | SDA, 3.3 V logic | pin 14 (GP10) |
| 4 | SCL, 3.3 V logic | pin 15 (GP11) |

The driver board has no pull-up resistors fitted, so fit two: 4.7 kohm from SDA to 3V3 (Pico pin 36) and 4.7 kohm from
SCL to 3V3. The test jig has the same resistors, and that is the only bus arrangement that has worked on hardware. The
lines must never be pulled up to 5 V. The program uses I2C1 at 100 kHz. `machine.I2C` also switches on the Pico's
internal pull-ups to 3.3 V; these are weak (tens of kohm), and whether the bus works with them alone is untried.

One tray draws little: at any instant the driver firmware lights one slot (three LEDs). The main README estimates about
16 mA per LED; that figure is an assumption and not a measurement.

Screen pins (GPIO numbers):

| Screen signal | GPIO |
|---|---|
| Display clock (SCK) | 18 |
| Display data (driven by PIO) | 16 |
| Display CS | 17 |
| Display DC | 14 |
| Display RST | 15 |
| Backlight | 13 |
| Touch SDA (I2C0) | 0 |
| Touch SCL (I2C0) | 1 |
| Touch RST | 27 |
| Touch INT (unused) | 26 |
| SD card CS and GP19 (wired to the screen, unused) | 22, 19 |

## Running it

From the PC, without writing to the Pico's flash:

```
.venv\Scripts\python.exe -m mpremote mount firmware\bench_tester run firmware\bench_tester\main.py
```

To install it on the Pico, so that it starts at power-up (this replaces a `main.py` that is already there):

```
.venv\Scripts\python.exe -m mpremote cp -r firmware\bench_tester\tester_firmware :
.venv\Scripts\python.exe -m mpremote cp firmware\bench_tester\main.py :main.py
.venv\Scripts\python.exe -m mpremote reset
```

All boards are switched off at the start, and when the program is interrupted on the Pico (Ctrl-C at its REPL).

## The screens

A bar at the top has the buttons SLOTS and ANIMATE and a status button. The status button shows the selected board and
its state: `OK`, `NO ANSWER` (a transfer failed) or `MISMATCH` (the registers differ from what was sent, as after a
restart of the board; they are written again). With no board it shows `NO BOARD` and the bus is scanned once a second.
Tap the status button to scan again; with several boards this also selects the next one, and the button shows its
position, such as `2/3`. A board that is connected while another one is already found appears only after such a tap.

**SLOTS** controls the selected board. The 24 buttons are slots 0 to 23: the upper two rows are LED board A (slots 0 to
11), the lower two board B (slots 12 to 23). A tap switches a slot on or off. The row below sets the brightness (1 to
255) of every lit slot: `-` and `+` change it by 16, or slide the bar. ALL ON and ALL OFF act on the selected board.
With SOLO on, a tap lights that slot alone, on all boards; tapping the only lit slot switches it off.

**ANIMATE** plays over all boards found: slot n of the k-th board, in ascending address order and counting from 0, is
slot 24 k + n of the animation. The brightness row scales the output.

| Button | What it shows |
|---|---|
| WAKE | The comet of the controller firmware. |
| DRAW | The selection animation of the controller firmware: a flicker, then 10 random slots, held; a new draw every 6.6 s. |
| CHASE | One slot at a time, 250 ms each. |
| BREATHE | All slots rising and falling, period 4 s. |
| GRADIENT | A fixed ramp on each board, from 1 on slot 0 to 255 on slot 23. |
| ODD/EVEN | Even slots, then odd slots, 500 ms each. |
| SPARKLE | About a sixth of the slots at random values, a new set every 80 ms. |
| STOP | Ends the animation and switches all slots off. |

Going back to SLOTS ends the animation and shows the slots as they were set there.

## Scripted use from the PC

`hardware.open_trays()` scans the bus and returns an object with `addresses`, `scan()`,
`write_frame(index, 24 bytes)`, `read_registers(index)` and `blank_all()`. A failed transfer raises `OSError`. For
example, to light every slot of the first board at brightness 64 and read it back:

```
.venv\Scripts\python.exe -m mpremote mount firmware\bench_tester exec "from tester_firmware import hardware; trays = hardware.open_trays(); print(trays.addresses); trays.write_frame(0, bytes([64]) * 24); print(trays.read_registers(0))"
```

## Tests

The portable modules are tested on the PC with a fake screen, touch, clock and boards:

```
.venv\Scripts\python.exe -m pytest tests -q -k bench_tester
.venv\Scripts\python.exe -m pyright firmware\bench_tester\tester_firmware
```

`lcd.py`, `touch.py` and `hardware.py` use the hardware of the Pico and have no tests.

## Verified and not verified

Measured on 2026-12-29 on a Pico 2 W with MicroPython 1.29.0, the screen and one driver board (revision B, address 0x20):

- The display initialises, the touch controller answers at 0x38, and the loop takes 2.6 ms per tick on average (8.9 ms at
  most) with no board attached.
- The scan finds the board. 200 cycles of writing 24 registers and reading them back, through `hardware.open_trays()`,
  gave no error and no wrong byte; a cycle took 5.6 ms. After `blank_all()` all registers read 0.
- The program starts from the Pico's flash after the installation above.

Not verified:

- That every button is drawn where a touch finds it, and how the animations look. Nobody has reported on the screen yet.
- Whether the pull-up resistors were fitted in the bus test above is not recorded, so the bus with only the Pico's
  internal pull-ups counts as untried.
- More than one driver board on the bus.
- The tick time while an animation runs and a board is written every tick.
