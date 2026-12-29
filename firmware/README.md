# Driver board firmware

Firmware for the ATmega4808 on the LED driver board. It is plain C (avr-gcc) with no Arduino framework.

On hardware it has run on one driver board (revision B), on the test jig only, where it passed all checks of the jig on 2026-12-29. See "Not verified" at the end.

The firmware of the controller board, the master of the bus, is in [controller/](controller/README.md).

## What it does

- Keeps one brightness byte per slot for the 24 slots (0 = fully off, 255 = fully on). All start at 0.
- Scans the slots at 60 frames per second. Each frame is split into 24 equal slices, one per slot in slot order. A slot is lit only inside its own slice, for `brightness / 255` of the slice.
- Runs an I2C client at address `0x20 + jumper value` (0x20 to 0x27) through which a master reads and writes the 24 bytes.
- Turns the status LED on while nFAULT is low.

No fuse changes are needed: the factory defaults (20 MHz oscillator) work. The firmware sets the main clock prescaler to divide-by-2 and reads the oscillator frequency fuse, so it runs the CPU at 10 MHz (20 MHz fuse) or 8 MHz (16 MHz fuse). The CPU must not exceed 10 MHz at 3.3 V.

## I2C protocol

The address is `0x20 + jumper value`, where the jumper value is ADDR0 = 1, ADDR1 = 2, ADDR2 = 4 (a closed jumper counts as 1).

There are 24 registers, addresses 0 to 23. Register n is the brightness of slot n. There is one address pointer. Two further pointer values, 0x80 and 0x81, are commands that set all 24 registers.

- Master write: the first byte after the address is the pointer. A pointer byte of 24 or more that is not a command is NACKed and leaves the pointer past the end. Each further byte is stored at the pointer, then the pointer increments. A data byte written while the pointer is past 23 is NACKed and not stored. There is no wrap-around.
- Master read: each byte read returns the register at the pointer, then the pointer increments. Past 23 it returns 0xFF. The pointer persists between transactions, so "write pointer, repeated start, read N bytes" and "read N bytes from the current pointer" both work.

### Commands

A command is sent in place of the pointer byte. It leaves the pointer past the end, so a read after it returns 0xFF until another pointer is written.

| Pointer byte | Command | Data bytes | Effect |
|---|---|---|---|
| 0x80 | Mask | 3 | One bit per slot: 1 sets the register to 255, 0 sets it to 0. |
| 0x81 | Fill | 1 | All 24 registers get the byte. |

In the mask command byte 0 holds slots 0 to 7, byte 1 slots 8 to 15 and byte 2 slots 16 to 23. Bit n of a byte, counted from the least significant bit, is slot `8 * byte + n`. The registers do not change until the third byte has arrived; then all 24 are written. A transaction that ends before that changes nothing, and the next command starts afresh. A data byte after the last one of a command (a 4th mask byte, a 2nd fill byte) is NACKed and has no effect.

### All-boards address

Every board also answers address 0x30, whatever its jumpers, so one write (a command or a normal register write) reaches all boards on the bus at once.

- The write is acknowledged if at least one board acknowledges, so it cannot show that a board is missing.
- A read at 0x30 is not meaningful with more than one board on the bus.
- The boards store the values together, but each scans on its own oscillator, so they show the change up to one frame plus one slice (about 17 ms) apart.

### Clock stretching and examples

The client holds SCL low after the address and after every data byte until its interrupt handler has run. That normally takes tens of microseconds, and up to about 0.15 ms when the timer handler is inside its longest wait loop (about 1090 cycles at 8 MHz, plus the I2C handler itself). The last data byte of a mask or fill command writes all 24 registers in the handler, which adds an estimated 0.05 ms or less. The master must support clock stretching.

Examples (7-bit address 0x20 unless the transaction names 0x30):

| Goal | Transaction |
|---|---|
| Set slot 5 to full | write `05 FF` |
| Set all 24 slots | write `00` followed by 24 bytes |
| Read slot 5 | write `05`, repeated start, read 1 byte |
| Read all 24 slots | write `00`, repeated start, read 24 bytes |
| Light slots 0, 9 and 23 only | write `80 01 02 80` |
| Set all 24 slots to 128 | write `81 80` |
| Turn off every slot of every board | write `81 00` to address 0x30 |

These match MicroPython's `i2c.writeto_mem(0x20, 0, data)` and `i2c.readfrom_mem(0x20, 0, 24)`, which send the register address as one byte and then the data (for reads, with a repeated start).

## Timing

- A frame is 1/60 s. A slice is 1/24 of a frame: `slice_ticks = round(clock_hz / (60 * 24))` timer ticks, 5556 at 8 MHz and 6944 at 10 MHz. The timer (TCA0) counts at the CPU clock.
- The on time is `on_ticks = (brightness * slice_ticks + 127) / 255`, so 0 gives 0 and 255 gives the whole slice. One brightness step is about 22 ticks at 8 MHz, which is shorter than the entry time of an interrupt. Edges that close together cannot be made with separate compare matches, so each slice is one of five kinds. With `gap = slice_ticks - on_ticks` and `MIN` = `SCAN_MIN_EVENT_TICKS` (640 ticks):

| Kind | Condition | How |
|---|---|---|
| DARK | `on_ticks == 0` | The slice-start edge writes the dark pattern. |
| FULL | `gap == 0` | The slice-start edge writes the lit pattern, which stays until the next slice-start edge. |
| SHORT_PULSE | `on_ticks < MIN` | One interrupt writes the lit pattern, waits in a cycle-counted loop, then writes dark. |
| SHORT_GAP | `gap < MIN` | One interrupt writes dark, waits in the cycle-counted loop, then writes the lit pattern, which stays until the next slice-start edge. |
| TIMED_PULSE | otherwise | The slice-start edge writes the lit pattern. A second compare match, `on_ticks + 2` ticks after the slice start, writes dark. |

- The timer handler (from interrupt entry to return, without the wait loop) takes about 330 cycles by one count and about 450 by a more conservative one (every store counted as 2 cycles). Edges closer than `MIN` ticks are therefore not made with separate compare matches. A timed dark edge and the next slice start can still be `MIN - 2` ticks apart. For shorter intervals a cycle-counted loop inside one interrupt gives an exact spacing. The longest wait loop adds about 640 cycles, which gives about 970 cycles (about 1090 by the conservative count). Longer intervals use two compare matches so that the processor is not busy in a loop for hundreds of cycles.
- Every edge is "break before make": both line ports are cleared, then the new values are written. One assembly routine in `src/scan_edges.S` makes every edge, with or without a wait, so the first pin write is at the same cycle after the compare match for every edge. It has a fixed cycle count. The comment at the top of that file gives the cycle accounting. A lit pattern stays lit for 4 * loops + 5 cycles (one port) or 4 * loops + 4 (two ports); a dark first pattern lasts 4 * loops + 9 or 4 * loops + 10 cycles.
- The byte for slot n is read at the start of the slice of slot n-1, so a write over I2C is shown at most one frame plus one slice later (about 17 ms).
- The timer interrupt has priority level 1, so it interrupts the I2C handler. All timed edges use that one vector.
- If the timer handler runs so late that the next compare time is less than 32 ticks away or already past, the compare is moved to 32 ticks after the current count. Otherwise a missed match would leave a slot lit for a whole timer wrap.

## Files

| File | Purpose |
|---|---|
| `src/board.h` | Pin tables (as X-macros), I2C base address, slot counts. Portable. |
| `src/charlieplex.h/.c` | Slot to pin pattern. Portable. |
| `src/slice.h` | On time and slice plan. Portable. |
| `src/scan_core.h/.c` | Scheduler: which pattern at which timer count. Portable. |
| `src/regmap.h/.c` | I2C register map and pointer rules. Portable. |
| `src/scan.h/.c` | Timer interrupt (AVR). |
| `src/scan_edges.S` | The edge routine (AVR assembly). |
| `src/i2c.h/.c` | TWI0 client (AVR). |
| `src/main.c` | Start-up and idle loop (AVR). |
| `src/image_marker.c` | The text `LCTFW:driver;`, by which the test jig and its tools know the image. |
| `host_tests/` | Tests of the portable code, built with CMake. |
| `tools/build.py` | Builds the firmware with avr-gcc directly. |
| `tools/check_pin_map.py` | Compares `src/board.h` with the board design. |
| `platformio.ini` | PlatformIO project (the build is tested, the upload is not). |
| `bench_tester/` | Program of a Pico 2 W with a touch screen that drives one or more driver boards without the controller board, with its own [README](bench_tester/README.md). |
| `test_jig/` | Software of the Pico 2 W of the test jig, for this board and the controller board, with its own [README](test_jig/README.md). |

## Building

All commands are run from the project folder (the parent of `firmware/`).

Direct build with avr-gcc (tested):

```
.venv\Scripts\python.exe firmware\tools\build.py
```

The script looks for the tools in the folder named by the environment variable `AVR_GCC_BIN`, otherwise in `C:\Program Files (x86)\Arduino\hardware\tools\avr\bin`. It writes `firmware/build/driver_board_firmware.elf`, `.hex` and `.lss` (disassembly with source) and prints `avr-size` output. It fails if anything is written to stderr, so warnings fail the build. The link flag `-Wl,--undefined=image_marker`, in the script and in `platformio.ini`, keeps the image marker, which no code refers to.

PlatformIO (build tested, upload untested): with the `atmelmegaavr` platform 1.10.0 (avr-gcc 7.3.0), `pio run -d firmware` builds without warnings and its flash image is byte-identical to the one from `tools/build.py`. For that reason `platformio.ini` removes the platform's default `-w` and `-flto`. When `pio` is not on the PATH it is at `%USERPROFILE%\.platformio\penv\Scripts\pio.exe`.

```
pio run -d firmware
```

## Flashing

The test jig programs the board through J5 as the first part of its test; see
[test_jig/README.md](test_jig/README.md) (`jig.py flash driver`). Without the jig:

Untested. Use a serial UPDI adapter: a USB serial adapter with a series resistor between its TX and the UPDI line, switched to 3.3 V (for example the Adafruit UPDI Friend). Connect it to J3 or J5: UPDI and GND. J3 is three unassembled holes for a 1x3 pin header on the component face; J5 is three bare round pads on the back, near the top edge, for the pogo pins of a programming and test jig. J5 is used by the jig before the board is mounted, because the back faces the tray afterwards; with the board mounted, program through J3 from the component face. Both carry UPDI, GND and 3V3 from left to right seen from the front. Connect one adapter at a time. Connect 3V3 only when the board is not powered from its bus. With `pymcuprog` (`COM3` is an example port):

```
pymcuprog write -t uart -u COM3 -d atmega4808 -f firmware\build\driver_board_firmware.hex --erase --verify
```

With PlatformIO (untested): uncomment `upload_port` in `platformio.ini`, then `pio run -d firmware -t upload`. The upload uses avrdude 8.1 with the serialupdi programmer. A plain upload writes only the flash; do not run the `fuses` target, because no fuse changes are needed.

## Host tests

The portable files are tested on the PC against a simulated timer, using CMake and the MSVC build tools:

```
cmake -S firmware\host_tests -B firmware\host_tests\build
cmake --build firmware\host_tests\build --config Debug
ctest --test-dir firmware\host_tests\build -C Debug --output-on-failure
```

The scheduler test applies each edge to a model of the two output ports, write by write, as the assembly routine makes them. For 8 MHz and 10 MHz it sweeps all 256 brightness values on a slot whose pattern is on port A only, one on port D only and one on both ports, and also runs mixed, ramp and change-in-the-middle cases. It checks that slices are evenly spaced and in slot order, that a slot is lit only inside its own slice, that the lit time is within a tolerance of the wanted time for each slice kind (0 ticks for DARK, 1 for TIMED_PULSE and FULL, 3 for the SHORT kinds, whose mean error must also be within 1 tick), that edges are far enough apart, and that the frame flag comes once per 24 slices.

## Pin check

```
.venv\Scripts\python.exe firmware\tools\check_pin_map.py
```

It reads the tables in `src/board.h`, converts the board design's microcontroller pin numbers to port pins using the ATmega4808 32-pin TQFP pinout, prints every difference, and exits 0 only when everything agrees. Run it after changing either the board design or `board.h`.

## Debug pads

- TP1 (PF3) toggles at the start of every frame, so it is a 30 Hz square wave at 60 frames per second.
- TP2 (PF4) is high from just after the handler has saved the registers until just before it restores them, so it leaves out interrupt entry and the register save and restore. It covers the edge, including any wait loop.
- TP3 to TP29 are further test pads on the back for the test jig: the 5 V supply, GND, SDA, SCL, STATUS, nSLEEP, nFAULT, VM, the three address lines, VINT and VCP of each driver, and the eight outputs L0 to P3. They need no firmware. The main README lists them in a table (section "Test contacts on the back" under "Driver board (revision B)").

## Not verified

- On hardware the firmware has run on one board, on the test jig only: the outputs loaded with 10 kohm, no LED boards, no other board on the bus, the address jumpers open. There the NACK of pointer 24 and of a data byte past register 23, and a write to the second address 0x30, behaved as written.
- Timing has been checked on the host model and by reading the disassembly; on the jig only the frame period (33.2 ms) and the duty of three slots at three brightness values were measured, and were inside the jig's limits. The cycle counts of the edge routine and the timer handler are estimates from the AVRxt instruction timings.
- The I2C client logic has no host test for the TWI register sequence. Only the register map is tested; the TWI interrupt handler was written from the data sheet.
- The PlatformIO upload and the `pymcuprog` command are untested. (The PlatformIO build is tested.)
- DRV8833 propagation delay may distort the shortest pulses and gaps.
