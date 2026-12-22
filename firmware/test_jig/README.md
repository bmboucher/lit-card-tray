# Test jig firmware

MicroPython firmware for the Raspberry Pi Pico 2 W of the test jig. Press START and it programs the driver board over
UPDI, tests it, and keeps the result in memory as a text report that a web browser can read over WiFi.

This is the software of test jig revision B, for revision B driver boards. In revision B, test pads TP1 and TP2 are at board x 55.4 (revision A: 56.5) and the pogo pins for them moved with them. A jig fits only boards of its own revision once J1 and J2 are fitted, because the reliefs for their tails moved too. A bare board of the other revision does seat, but its TP1 and TP2 are 1.1 mm from the pogo pins, which miss their pads, so the checks that need PF3 and PF4 fail (PF3 period, PF4 toggles and the output tests that need the frame signal on PF3). Check the revision printed on the board ("rev A" or "rev B" at the top left) before testing. The Pico pin map is unchanged.

**Not verified on hardware.** Nothing here has run on a Pico, a jig or a driver board. It has been tested on the PC
against a simulated board and compiled with `mpy-cross`. Several limits are estimates (see [Limits](#limits)).

## One-time setup of the Pico

1. Download the official MicroPython `.uf2` file for the board `RPI_PICO2_W` (version 1.25 or later) from
   micropython.org.
2. Hold BOOTSEL while plugging the Pico into the PC. It appears as a USB drive. Copy the `.uf2` file onto it.

The PC needs `mpremote` (`python -m pip install mpremote`), `pydantic`, and the AVR toolchain that
`firmware/tools/build.py` uses.

## WiFi settings

The credentials are in `firmware/test_jig/jig_firmware/wifi_config.py`. That file is not in the repository (git ignores
it), so create it once after cloning, by copying the template next to it:

```
copy firmware\test_jig\jig_firmware\wifi_config.py.example firmware\test_jig\jig_firmware\wifi_config.py
```

Set `SSID` and `PASSWORD` in the copy, then deploy. If they change, edit and deploy again. Do not edit the template: it is
in the repository. Without `wifi_config.py` the jig works but stays off the network, and the deploy script asks for
`--no-wifi`.

**The password is stored in plain text** in that source file and on the Pico. The report server has no password and no
encryption: **anyone on the network can read the report.**

## Deploy

With the Pico on USB:

```
python firmware/test_jig/tools/deploy.py
```

The script always builds the driver board firmware first, so the image on the Pico matches the source. It stages
`main.py`, the package `jig_firmware` and `driver_image.bin` in `firmware/test_jig/build/`, prints the size and CRC32
of the image, copies the files with `mpremote` and resets the Pico. Options:

| Option | Effect |
| --- | --- |
| `--port COM5` | Serial port of the Pico (otherwise `mpremote` picks one). |
| `--dry-run` | Build and stage only; no device is touched. |
| `--no-wifi` | Deploy although `wifi_config.py` is missing or still holds the placeholders. The jig then stays off the network. |
| `--release-dir DIR` | Build and fill `DIR` for a release, without `wifi_config.py`; no device is touched. |

## Use

1. Put the driver board back-down in the pocket and screw it down.
2. Power the jig (5 V on J1, or the Pico's USB).
3. Press START. A run takes some tens of seconds (an estimate).
4. Read the LEDs, then open `http://card-tray-jig.local/` (or the IP address that the Pico prints on its USB serial
   port when it connects). The same report lines are printed on USB serial while the run goes on.

While a run is in progress the server does not answer; a page requested then is delivered when the run has finished.
The report is kept in memory only: a new run replaces it, and it is lost at power-off. The jig has no clock, so the
report gives the run number and the time since power-up instead of a date. The image size and CRC32 in the report are
those of the file on the Pico; compare them with what the deploy script printed. The jig works without WiFi.

| LEDs | Meaning |
| --- | --- |
| Both blink once | The Pico has started. |
| Both on | A run is in progress. |
| PASS (green) alone | The last run passed. |
| FAIL (red) alone | The last run failed or was aborted. |
| Both off | No run since power-up. |

The first lines of the report are the result (`PASS`, `FAIL` or `ABORTED`) and the names of the failed checks. Slots
are numbered 0 to 23 as the I2C registers are (silkscreen number on an LED board is one more, per board).

## Order of checks

1. Switch off: V_SW and VBUS are low with the board switched off. A failure aborts, because driving the board's pins
   would be unsafe.
2. Switch on, watching the current (over 100 mA after 10 ms switches off at once). V_SW, VBUS, 3V3, the drop across
   D1 and the current. A bad VBUS, 3V3 or current aborts before programming.
3. Program: signature, fuses (read only), chip erase, write, verify. Any error aborts. A locked chip is erased first,
   which happens before its signature can be read.
4. Power cycle; the STATUS start-up pulse.
5. Supplies with the drivers awake, nSLEEP, VINT and VCP of the four drivers.
6. Address jumper lines and the I2C address. If nothing answers, the register and slot checks are skipped.
7. Register map: patterns, single write, refused pointer, read past the end.
8. nFAULT pulled low must light STATUS.
9. PF3 period and PF4 activity.
10. All outputs dark: they follow the bias resistors.
11. Each of the 24 slots alone: anode driven high, cathode driven low, the other six floating.
12. Brightness of three slots at three values.
13. All slots on: nFAULT, current, duty of every line.

The board is switched off at the end of every run, also after an error. The current is checked between the groups and
after every slot. While the board is off, the jig's pins that lead to it are inputs without pulls and with their input
buffers off, so that they neither feed the board nor keep its 3.3 V rail from discharging (RP2350 erratum E9).

## Limits

All thresholds are in `jig_firmware/limits.py`, each with its derivation or the word ESTIMATE. The estimates include
the supply current ranges, the V_SW and VBUS limits, the VINT and VCP ranges, the duty tolerances and most timeouts.
Expect to adjust some of them after the first good board has been measured. The ADC uses the Pico's 3.3 V rail as its
reference, which is a few percent accurate.

## What the jig cannot detect

- Anything about the LED boards.
- The contacts of the chain connectors J1 and J2.
- The programming holes J3.
- The J4 holes and their solder joints (the outputs are measured on the test points).
- Whether the outputs can deliver the LED current: they are loaded with 10 kohm only.
- The unused driver outputs.

## Not verified on hardware

Besides the limits, these rest on reading data sheets and MicroPython's source only: the UPDI sequences, the
sampling with PIO and DMA, sharing the PIO with the WiFi driver, the I2C behaviour on a refused byte, the `.local`
host name, and the timing of the start-up pulse.

## Files

| File | Purpose |
| --- | --- |
| `main.py` | Entry point. |
| `jig_firmware/app.py` | Idle loop: START button, WiFi, server. |
| `jig_firmware/suite.py`, `checks/` | The test run. |
| `jig_firmware/hardware.py` | The only module that uses `machine` and `rp2`; keeps the pins safe. |
| `jig_firmware/updi.py`, `driver_client.py`, `charlieplex.py`, `waveform.py` | Programming, I2C access, slot table, analysis of the samples. |
| `jig_firmware/report.py`, `web_server.py`, `network_link.py` | Report, HTTP server, WiFi. |
| `jig_firmware/pins.py`, `limits.py`, `wifi.py`, `image.py` | Pin map, limits, network settings, flash image. |
| `jig_firmware/wifi_config.py.example` | Template of `wifi_config.py`, the WiFi credentials. |
| `jig_firmware/interfaces.pyi` | Types for the type checker; not copied to the Pico. |
| `tools/deploy.py` | Builds, stages and copies. |

The tests are `tests/test_jig_firmware_*.py` with the simulated board in `tests/jig_sim.py`:

```
.venv\Scripts\python.exe -m pytest tests\test_jig_firmware_run.py tests\test_jig_firmware_hardware.py tests\test_jig_firmware_network.py tests\test_jig_firmware_tools.py
```
