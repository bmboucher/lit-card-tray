# Test jig firmware

One MicroPython program for the Raspberry Pi Pico 2 W of the test jig. It programs and tests a driver board or a
controller board, keeps the report of the last run in memory, and is controlled over WiFi with `tools/jig.py`.

**Verified on hardware in part.** On 2026-12-29 one jig programmed one revision B driver board and passed it on all
96 checks. The part for the controller board has only been tested on the PC against simulated boards. See
[Not verified on hardware](#not-verified-on-hardware).

All commands here are run from the project folder.

## The last report

```
.venv\Scripts\python.exe firmware\test_jig\tools\jig.py
```

It needs the [setup](#setup) done once. The first line gives the run number, the board, the action and the age of the
run, then follows the report: `PASS`, `FAIL` or `ABORTED`, the failed checks and every check line. The exit code is 0
for PASS and 1 for FAIL or ABORTED.

## Program and test a board

Screw the board back-down into the pocket, J4 edge at the edge marked J4 EDGE, then run one of:

```
.venv\Scripts\python.exe firmware\test_jig\tools\jig.py flash driver
.venv\Scripts\python.exe firmware\test_jig\tools\jig.py flash controller
```

`flash` builds the firmware of that board, selects the board on the jig, uploads the image, programs and tests the
board and prints the report. Do not handle the board while both LEDs are on.

This is the software of jig revision B, for revision B driver boards and revision A controller boards. A driver board of
the other revision can seat, but its TP1 and TP2 miss the pogo pins. Check the revision printed on the board.

## Setup

1. Download the official MicroPython `.uf2` for the board `RPI_PICO2_W` from micropython.org: **version 1.29 or later
   is recommended, 1.26.0 is the minimum** (the controller test needs `machine.I2CTarget`; see
   [the watchdog](#updating-the-program-over-wifi) for the difference). Hold BOOTSEL while plugging the Pico into the PC
   and copy the file onto the drive that appears.
2. Install `mpremote`: `.venv\Scripts\python.exe -m pip install mpremote`. The deploy script also needs the AVR
   toolchain of `firmware/tools/build.py`.
3. Create the WiFi settings once, then set `SSID` and `PASSWORD` in the copy. git ignores `wifi_config.py`.

   ```
   copy firmware\test_jig\jig_firmware\wifi_config.py.example firmware\test_jig\jig_firmware\wifi_config.py
   ```

4. With the Pico on USB:

   ```
   .venv\Scripts\python.exe firmware\test_jig\tools\deploy.py
   ```

It builds both board firmwares, creates the key file `firmware/test_jig/local/jig_key.txt` when there is none, and
copies the program, the two images, the key and the WiFi settings to the Pico. `local/` is private: git ignores it and
no release holds it.

| Option of `deploy.py` | Effect |
| --- | --- |
| `--port COM5` | Serial port of the Pico (otherwise `mpremote` picks one). |
| `--board driver` or `controller` | Also select this board. Without it the selection stays as it is. |
| `--keep-images` | Do not build or replace the two images on the Pico. |
| `--rotate-key` | Make a new key. It replaces the old one only after the copy to the Pico has succeeded; until then it is in `local/jig_key.txt.new`. After a failure run `deploy.py` again. |
| `--no-wifi` | Deploy although `wifi_config.py` is missing or holds the placeholders. No settings are copied. |
| `--dry-run` | Build and stage in `firmware/test_jig/build/`; no device is touched and no key is made. |
| `--release-dir DIR` | Fill `DIR` for a release, without key or WiFi settings. `DIR` must be new, empty or an earlier stage; inside this folder only `build/`. |

The jig is reached as `card-tray-jig.local`. If that name does not resolve, use the IP address that the Pico prints on
its USB serial port: give it with `--host`, the environment variable `JIG_HOST`, or one line in
`firmware/test_jig/local/jig_host.txt` (looked up in that order). A leading `http://` is allowed, and `jig_host.txt` may
be in any text encoding that PowerShell writes. `curl.exe -i http://card-tray-jig.local/status` needs
no key: a 401 answer shows that the jig is on the network.

**From a release archive,** run the same scripts in the extracted `firmware/test_jig` folder as `python tools/deploy.py`
and `python tools/jig.py`, after `python -m pip install mpremote pydantic`. `wifi_config.py` goes into
`jig_firmware/` there. The first deploy creates your own key in `local/` of that folder. The images are the ones in
`images/`; no toolchain is needed.

## Board selection

The jig stores one selection, `driver` or `controller`. A new Pico has none and refuses to run.

```
.venv\Scripts\python.exe firmware\test_jig\tools\jig.py board
.venv\Scripts\python.exe firmware\test_jig\tools\jig.py board controller
```

`flash` sets the selection itself. The START button programs and tests with the selected board.

Every run, also a test without programming, first identifies the board on the jig from its hardware, and writes nothing
unless that matches the selection. See [Identification](#identification).

Each firmware image carries a marker of its kind, `LCTFW:driver;` or `LCTFW:controller;`, which is checked on the PC, at
upload and again before programming.

A driver board that **already** holds controller firmware and has SJ1 closed shorts PF0 to ground whenever it is
powered, on the jig as well. The jig refuses to create that combination but cannot prevent it once it exists.

## Identification

The jig holds the microcontroller in reset over UPDI (P30) while it measures, and requires the chip to report that it is
in reset and that the request for the reset is active, at the start and again after the measurements. All its pins
then float, so the result does not depend on the firmware on the chip. This matters on a
controller board with driver board firmware, which drives the pins behind P9 and P1 low. Holding the reset writes
nothing.

| Evidence | Driver board | Controller board |
| --- | --- | --- |
| GP15 pulled low through 1 kohm and released: high after 150 us | yes (R2) | no |
| VBUS minus VM (P10) a steady 0.2 to 1.0 V | yes (D1) | no |
| P22 to P29 not all low with BIAS high | yes | not used |
| P9 with the Pico's pull-up: low after 100 us, high after 20 ms | no | yes (C11) |
| P1 with the Pico's pull-up: low after 100 us | no | yes (C12) |
| P15 at least 3.0 V, and VBUS minus it -0.15 to 1.0 V | not used | yes (R1) |

A board is taken for one kind only if every row of its column that is not "not used" agrees. Anything else is refused,
and the report gives the measurements and the pin or part to look at. An open contact is high at once on P9 and P1 and
reads 0 V on P15, so it is never evidence for a controller board. GP2 is only given a pull-up here, never driven,
because on a driver board it is an output of the board.

The two read times come from these ranges: the Pico's pull-up 30 to 90 kohm (the RP2350 data sheet, table 1683,
gives 32 to 86 kohm at 3.3 V) and, assumed, C11 and C12 60 to 115 nF. At 100 us (accepted up to 300 us) a controller board's P9 is at most 0.65 V
and its P1 at most 0.6 V, below the 0.8 V low level; an open contact or a driver board is high within microseconds. At
20 ms P9 is at least 2.8 V. P1 ends between 1.7 and 2.5 V against R16 (100 kohm), which is not a certain level, so it is
not used; P15 is the further evidence. All of this is calculated, not measured. The probes pull P9 low for 5 ms; the
firmware is in reset then, so it sees no button press.

## Pins without a pad on the controller board

The controller board has pads under 15 of the 32 pogo pins. The other 17 (P11 to P14, P16, P17, P19 to P29) press on
solder mask. Mask can wear through, so within 1.2 mm of each pin centre the back of that board has only the ground pour
or no copper: no track or via of another net and no via at all. The radius is the plunger's radius (0.45 mm) plus
0.75 mm for the position of the pin against the board: 0.3 mm for the board in the pocket, 0.3 mm for the screw holes of
the spacer against the jig PCB, and about 0.15 mm for the pin in its drilled hole and guide hole. These are estimates
from the drawn clearances, not measured. A worn spot makes its pin read ground, which no controller check uses.

## Commands

`jig.py` is `firmware\test_jig\tools\jig.py`, run with `.venv\Scripts\python.exe`. Every command takes
`--host NAME`. `jig.py --help` and `jig.py COMMAND --help` list the options.

| Command | Does |
| --- | --- |
| `jig.py` or `jig.py report` | Prints the last report. `--wait` waits for a run in progress, `--json` prints the JSON document, `--save FILE` also writes what is printed. |
| `jig.py status` | Board, program, images, run, uptime, WiFi, memory, flash writes, last error. `--json` also has the last 10 runs. |
| `jig.py board [driver or controller]` | Prints or sets the selection. |
| `jig.py upload driver` or `controller` `[FILE]` | Builds (or takes a `.hex` or `.bin` FILE), checks the marker, uploads. |
| `jig.py run [both, program or test]` | Runs with the selected board, waits and prints the report. `--no-wait` only starts it. |
| `jig.py flash driver` or `controller` | Build, select, upload, run, report. `--action program` or `test` as above. |
| `jig.py log` | The event log (last 200 lines). |
| `jig.py restart` | Restarts the Pico. |
| `jig.py update` | Sends the program of this folder to the jig. `--dry-run` lists the files without sending them. |

Reports, history and log are kept in RAM only: a new run replaces the report, and a restart or power-off loses all
three. The jig has no clock, so times are counted from power-up. The START button works without WiFi.

The report of an unfinished run reads `RESULT: RUNNING`; `jig.py` prints it only when the run has finished (`--wait`).
If the answer to the start of a run is lost, `jig.py` says that the run may have started: check with `status` or
`report --wait` before starting another. During a run the jig drops a reader that takes longer than 250 ms.

The Pico restarts itself after 50 passes of its idle loop have failed in a row, but not before 120 s of uptime. A WiFi
outage alone does not count. Like any restart, this loses the report.

| Exit code | Meaning |
| --- | --- |
| 0 | Done; a printed report says PASS. |
| 1 | A printed report says FAIL or ABORTED. |
| 2 | Wrong arguments, or a local file error. |
| 3 | No run since power-up. After a reset of the Pico the message also warns that a board may hold a partial image. |
| 4 | A run is in progress, or the report is that of a run still going. |
| 5 | The jig cannot be reached. |
| 6 | No key file. |
| 7 | The jig refuses the key (or has none). |
| 8 | The jig refused the request, or its answer was not understood. |
| 9 | The jig restarted while being waited for, a wait timed out, the report kept changing, or an answer was not signed with the key. |
| 10 | The update was rolled back. |
| 11 | A build failed, or a file is not an image of that board. |
| 12 | Unexpected error. |

## Updating the program over WiFi

```
.venv\Scripts\python.exe firmware\test_jig\tools\jig.py update
```

- The jig needs one USB deploy first. That installs the boot stage `main.py`, which an update does not replace.
- The program has two slots. Only the files that differ from what is in the unused slot are sent; then the jig restarts
  into that slot.
- The new program is confirmed by the first signed request it answers, which `jig.py update` sends while it waits.
- With no signed request in 180 s it restarts; after two such starts the old version returns.
- A new program that fails to load is rolled back at once. A hang is ended by the watchdog.
- The watchdog time is 16 s. MicroPython 1.26 to 1.28 allow at most 8388 ms on the RP2350, and the program then uses
  8.3 s: an updated program that takes over about 8 s to load is rolled back. The load time has not been measured.
- `jig.py` exits with 4 during a run, 8 when the jig refuses, 9 when nothing is confirmed, 10 after a rollback.
- The key, the WiFi settings, the images and the selection stay as they are.

To change a limit, edit `jig_firmware/limits.py` and run `update`.

## Recovery

If the jig cannot be reached, keeps restarting, or `deploy.py` fails: hold START while plugging in the Pico. Both LEDs
stay on and no program or watchdog runs (maintenance mode). Then run `deploy.py`.

## What needs USB

- Installing MicroPython and the first install.
- Replacing the boot stage, creating or rotating the key, and changing the WiFi settings.
- Recovery when a confirmed program later fails to load, or an accepted program can no longer be updated.

## Flash writes on the Pico

| What is written | When |
| --- | --- |
| Program, images, key, WiFi settings, selection | `deploy.py` (USB). |
| `board.txt` | A selection that differs from the stored one. |
| `images/driver.bin`, `images/controller.bin` | An upload whose bytes differ from the stored file. |
| Files of the unused slot | An update: only files that differ; files no longer in the program are removed. |
| `boot_state.txt` | An update: at activation, at each start of the unconfirmed program (at most 2), at confirmation or rollback. |
| Nothing | Boot, runs, reading reports, status and log, refused requests, unchanged uploads and selection. |

A file is written under a temporary name, read back and then renamed, so a failed write keeps the old file.

## Test sequences

Both begin the same way: load and check the image (when programming); check that V_SW and VBUS are low with the board
switched off; switch on, watching the current (over 100 mA after 10 ms switches off at once); check V_SW, VBUS, 3V3 and
the current (a bad VBUS, 3V3 or current aborts); identify the board; program (signature, fuses read only, chip erase,
write, verify). `run program` stops there; `run test` skips loading and programming. The board is switched off at the
end of every run, also after an error. The current is checked between the groups.

### Driver board

1. Power cycle and the STATUS start-up pulse.
2. Supplies with the drivers awake, nSLEEP, VINT and VCP of the four drivers.
3. Address jumper lines and the I2C address. If nothing answers, the register and slot checks are skipped.
4. Register map: patterns, single write, refused pointer, read past the end, mask command, fill command, and a write to
   the all-boards address 0x30.
5. nFAULT pulled low must light STATUS.
6. PF3 period and PF4 activity.
7. All outputs dark: they follow the bias resistors.
8. Each of the 24 slots alone: anode driven high, cathode driven low, the other six floating.
9. Brightness of three slots at three values.
10. All slots on: nFAULT, current, duty of every line.

Slots are numbered 0 to 23 as the I2C registers are (the silkscreen number on an LED board is one more, per board).

### Controller board

The Pico presses the button by pulling its pin low, drives the charger sense input from GP2 and reads the debug output
of the board (see the [controller firmware README](../controller/README.md)). The steps are written for controller
firmware version 4.

1. Power cycle and start-up (3V3 gets up to 20 s to discharge): boot line with reset cause power-on, state WAKE, and
   in the first `V=` line no battery (V at most 8) and no charger (U at most 20); SW_EN high, the 5 V rail up, 3V3, the
   regulator input (at least 3.0 V, and VBUS minus it -0.15 to 1.0 V), the current, STATUS on (no driver board
   answers), SDA and SCL idle high.
2. Short press: IDLE, SW_EN, the rail and STATUS off, SDA and SCL held low.
3. Asleep: current, the pulse on the light input and the firmware's light reading.
4. Charger input, asleep: GP2 is driven high for 1.6 s and a `V=` line with U from 940 to 1023 must arrive; then low
   for 1.6 s and a line with U at most 20. No state line may follow, and the current is in the sleep range afterwards.
   A line with a high reading before GP2 was driven fails "Charger seen"; if the charger is not seen, the removal is
   not checked. GP2 is then held low until the board is switched off.
5. Long press: a draw starts while the button is held, the rail and STATUS come on.
6. Bus frames: the Pico answers at each address 0x20 to 0x25 in turn. During the draw every byte is 0, 90 or 180;
   afterwards exactly min(10, slots in use) slots are at 180 and none beyond the slots in use.
7. End: a short press goes to IDLE, the rail is off, there was one boot line and no unreadable line.

GP2 is an output of the driver board. The software drives it only on a powered board that was identified as a
controller; after the power cycle of step 1 the boot line of the board has to say so again.

The current is also checked inside most waits; not during the short button presses and the light pulse, but right after them.

A firmware built with `CONFIG_DEBUG_UART_ENABLE 0` fails these checks: use `flash controller --action program`.

## Limits

All thresholds are in `jig_firmware/limits.py`, each with its derivation or the word ESTIMATE. The estimates include the
supply current ranges, the V_SW and VBUS limits, the VINT and VCP ranges, the duty tolerances, most timeouts and most
controller limits. Expect to adjust some after the first good boards have been measured. The ADC reference is the Pico's
3.3 V rail, a few percent accurate. `CONTROLLER_BUS_CHECK = False` skips the frame checks.

## What the jig cannot test

Driver board:

- The LED boards, the chain connectors J1 and J2, the programming holes J3, the J4 holes and their solder joints.
- Whether the outputs can deliver the LED current (they are loaded with 10 kohm only), and the unused driver outputs.

Controller board:

- J2, the J4 holes and their solder joints.
- The battery input. It has no test pad and is open on the jig, so the only check is that it reads "no battery": hole 4,
  R17 and the divider's ratio are not proven, and the lockout, the gauge and the double tap are not exercised.
- Hole 3 (USB) and R14. The jig drives the sense input behind R14, so it proves R16, C12's not being shorted, and the
  path to the microcontroller, not the divider or the charger thresholds.
- The rail under load, the heating of Q1 and the copper drop (see the load test in the fabrication notes).
- The sleep current of the board: the jig's pull-ups draw about 1.4 mA.
- The light sensor, the thresholds and the CLOSED state: the reading on the jig lies between the two thresholds.
- The LED D1 itself, the pull-ups R7 and R8 (the jig's own hide them) and the number of slots in use built into the
  firmware (only reported).
- Saving to EEPROM, brown-out, and STATUS going off with all driver boards present.

## Security

Every request is signed with HMAC-SHA256 using the key, over a nonce that the jig issues and that is used once; every
answer to a signed request is signed too. **Signed, not encrypted.**

- Anyone who can capture the network traffic reads reports, status, log, uploaded images and program files.
- Without the key a client learns only that a jig is there and can change nothing. It can still occupy the server or
  jam the WiFi.
- A key holder can do everything, including installing any program on the Pico, and can program a wrong image of the
  right kind.
- The key and the WiFi password are in plain text on the Pico, and in `local/` and `wifi_config.py` on the PC. Physical
  access to either gives them.
- A remote run powers whatever is on the jig.

## LEDs

| LEDs | Meaning |
| --- | --- |
| Both blink once | The program has started. |
| Then green once, green twice, or red three times | Selected: driver, controller, or none. Also after a change. |
| Both on | A run is in progress, or (from power-up, START held) maintenance mode. |
| PASS (green) alone | The last run passed. |
| FAIL (red) alone | The last run failed or was aborted, or a press of START was refused (the report says why). |
| Both off | No run to show. |

## Not verified on hardware

On 2026-12-29 one jig ran this program under MicroPython 1.29.0. It was installed over USB on a new Pico and updated
three times over WiFi. One revision B driver board was programmed and passed all 96 checks, and passed again in a run
without programming. A run with an empty pocket, and one started with START, aborted at the supply checks as intended.

On that day three register checks failed although the board was right: `machine.I2C.writeto` did not report a NACK of
the last byte of a write and left the abort flag of the Pico's I2C controller set, which made the next write time out;
a NACK of an earlier byte was counted one byte late. `hardware.py` now reads the abort registers of that controller
after every transfer, returns the number of acknowledged bytes and clears the flag.

With an empty pocket and the supply switched on, the 3V3 contact reads about 2.3 V instead of 0 V. The enabled input
buffers of GP4 and GP5 feed it through R5 and R6 (erratum E9). Measured: 2.28 V as switched on, 2.22 V with the buffer
of GP4 off, 0.02 V with both off. With both on again it stayed at 0.02 V until V_SW was measured before it, then read
2.28 V again. A board in the pocket holds the line at 3.3 V, and the buffers are off while the board is switched off.

Besides the limits, these still rest on data sheets, sources and simulation only:

- everything for the controller board: its identification, with the reading of P15 on the first real board (leakage at
  the ADC pin could shift it and refuse a good board), the serial reception of its debug output, its timing on the jig,
  and `machine.I2CTarget` at 400 kHz;
- the rollback of an update, maintenance mode, the watchdog stop used by `deploy.py` (the addresses match the Pico SDK
  headers; the Pico was new, so no watchdog was running), the program's load time against the watchdog and WiFi
  reconnection;
- the `.local` name: on the owner's PC it did not resolve in two of ten requests; `--host` with the address worked;
- memory: under a 64-bit MicroPython on a PC the modules take about 150 KB and the `App` object 52 KB, and a driver run
  fails with a 384 KB heap and passes with 512 KB. On the Pico `status` showed 230 to 258 KB free between runs; the
  least free memory during a run was not measured.

## Files

| File | Purpose |
| --- | --- |
| `main.py` | Boot stage: chooses the program slot, maintenance mode, rollback. USB only. |
| `jig_firmware/app.py`, `api.py`, `web_server.py`, `auth.py` | Idle loop, routes, HTTP server, signing. |
| `jig_firmware/suite.py`, `checks/`, `controller_debug.py` | The test runs, identification, the controller's debug lines. |
| `jig_firmware/hardware.py` | The pins, ADC, PIO and DMA; keeps the pins safe. |
| `jig_firmware/updi.py`, `driver_client.py`, `charlieplex.py`, `waveform.py` | Programming, I2C access, slot table, analysis of the samples. |
| `jig_firmware/report.py`, `event_log.py`, `image.py`, `boards.py`, `storage.py`, `update.py` | Report, log, images, selection, flash writes, update. |
| `jig_firmware/network_link.py`, `wifi.py`, `pins.py`, `limits.py`, `version.py` | WiFi, settings, pin map, limits, program identification. |
| `jig_firmware/wifi_config.py.example` | Template of `wifi_config.py`. |
| `jig_firmware/interfaces.pyi` | Types for the type checker; not copied to the Pico. |
| `tools/jig.py`, `tools/deploy.py`, `tools/jig_tools/`, `tools/pico_prepare.py` | The PC tools. |

The pins of the jig are listed in `pcb/test_jig/jig_pinout.md`, those of the controller board in
`pcb/controller_board/jig_pinout.md`. The tests use simulated boards:

```
.venv\Scripts\python.exe -m pytest tests -k "jig_firmware or jig_tools or jig_micropython"
```

`tests/test_jig_micropython.py` runs the Pico program of the test jig, unmodified, under a real MicroPython against the
same simulated boards as the CPython tests, and compares the reports of the two. It needs the `unix` or `windows` port of
MicroPython (1.22 or later): set the environment variable `MICROPYTHON` to the executable, or put `micropython` on PATH.
Without one the tests are skipped. They do not replace a run on the Pico: `machine`, `rp2`, `network` and sockets are
fakes, and the PC ports use double-precision floats.
