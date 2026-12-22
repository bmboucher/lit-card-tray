# Changelog

## 1.0.1 (not yet released)

Driver board revision B and test jig revision B. The LED board is unchanged (revision A). A jig fits only boards of its own
revision once J1 and J2 are fitted: the tails of J1 and J2 of the other revision do not fit the reliefs in the spacer. A bare
board of the other revision (J1 and J2 not fitted) does seat, but its TP1 and TP2 are 1.1 mm from the pogo pins, which miss
their pads, so the tests that read them fail (PF3 period, PF4 toggles, and the output tests that need the PF3 frame signal).
Check the revision printed on the board ("rev A" or "rev B" at the top left) before testing.

### Driver board (revision B)

- **Decoupling of the microcontroller.** C7 (AVDD, U1 pin 18) moved from (50.5, 27.0) to (37.5, 23.9), rotated 90 degrees,
  so that it sits beside pins 18 and 19; its loop to AVDD falls from 49 nH to 0.64 nH. Fixed front-layer tracks join C7 to
  pins 18 and 19 and C6 to pins 28 and 29. C6 and C7 are 1 uF (LCSC C15849, the part of C4 and C5) instead of 100 nF
  (C14663): with C7 beside AVDD, a 100 nF C7 would have worked against the path to C6 and C5 and given an anti-resonance of
  7.1 ohm at 2.6 MHz at AVDD, over the target of 3.3 ohm. With 1 uF the largest |Z| from 0.1 to 100 MHz is 1.35 ohm at AVDD
  and 1.33 ohm at VDD (revision A: 13.6 ohm at AVDD, at 100 MHz). The loops of the local VM capacitors of the drivers are equal
  or lower. See [Decoupling and supply impedance](README.md#decoupling-and-supply-impedance).
- **Chain connectors moved 1.65 mm toward lower x.** J1 (socket) holes from board x 7.9 to 6.25, J2 (pin header) from 60.4 to
  58.75. The front 5 V pour now joins J1.2, J1.5, J2.2 and J2.5 in one piece, and the back ground pour joins J1.1, J1.6, J2.1
  and J2.6 in one piece (in revision A, J2.2 reached the other 5 V pads through one 0.4 mm back track and a via). A new
  build check, `check_chain_supply_pour_pieces`, enforces both. See
  [Driver board, revision B](README.md#driver-board-revision-b-1).
- **Test points** TP1 (PF3) and TP2 (PF4) moved from board x 56.5 to 55.4; y 28 and 31.5 are unchanged.
- **Silkscreen:** the name of J2 pin 6, "GND", is printed at the end of the row, centred on the row of holes, 2.05 mm beyond
  the pin (C16 occupies the place beside the pin). The other pin names are unchanged.
- **Silkscreen:** the title at the top left is now just "DRIVER" with "rev B" below it ("LIT CARD", "ROW DRIVER" and
  "3V3 LOGIC" are removed). The author name, email address, date and the open source hardware logo moved from the back to
  the front. The three author lines are between J1 and the microcontroller, in the order name, date, email address, so
  that the long email line runs in the strip below the lower left pins of the microcontroller. The logo, 6 mm high (4 mm
  on the other boards), is between the microcontroller and J2. The back carries the repository address,
  `github.com/bmboucher/lit-card-tray`, in one line. The routes are unchanged. New build check:
  `check_repository_text`.
- **Routing:** the board was routed again (567 s). KiCad ERC and DRC report no violations.
- **New build check:** the DC resistance of the two supply rails and of the decoupling paths of the four drivers
  (`lit_card_tray/pcb/resistance.py`, `check_supply_resistance`; the build fails if a path exceeds its limit and writes
  `pcb/driver_board/reports/supply_resistance.txt`). Rails, revision A to revision B: 5 V 12.26 to 8.06 milliohm (the front
  pour now passes J2), ground 3.67 to 3.94 milliohm. Limits: a rail 1.25 times its revision B value, a driver path kind 2 times
  the largest of the four drivers on revision A, both rounded up to the next 0.5 milliohm (5 V 10.5, ground 5.0; the driver
  paths 4.5 to 17.5). The grid reads a 0.25 mm track 20 % low to 80 % high, which the limits allow for. See
  [Power through the chain](README.md#driver-board-revision-b) and
  [Decoupling and supply impedance](README.md#decoupling-and-supply-impedance).

### Test jig (revision B)

- The pogo pins for TP1 and TP2 moved from (60.5, 28) and (60.5, 31.5) to (59.4, 28) and (59.4, 31.5), with their guide holes
  and counterbores.
- The reliefs under the tails of J1 and J2 in the spacer moved 1.65 mm: J1 from x 10.4 to 13.4 to x 8.75 to 11.75, J2 from
  62.9 to 65.9 to x 61.25 to 64.25.
- The jig PCB was routed again; ERC and DRC report no violations. The silkscreen and the engraved text read "TEST JIG B".
  The Pico pin map is unchanged.

### Tray

- The solder reliefs for the chain connector joints moved 1.65 mm along Y (`SOLDER_RELIEF_CUTTERS`). Only
  `stl/tray_back_body.stl` changes; the other three STL files are the same. The connector notches are unchanged.
- Effect of the connector move on the fit (revision A to revision B, from `cad/fit_report.txt`):

  | Measure (mm) | Revision A | Revision B |
  | --- | --- | --- |
  | Socket entry face against the side face of the tray | 0.305 inside | 1.345 outside |
  | Socket body past the board edge | 2.13 | 3.78 |
  | Header body face inside the side face | 0.395 | 2.045 |
  | Header body on the board | 0.5 | 2.15 |
  | Header pins beyond the side face | 5.605 | 3.955 |
  | Header body to the neighbouring tray, rows at the row pitch | 0.758 | 2.366 |
  | Socket body to the neighbouring tray, rows at the row pitch | 0.677 | 0.300 |
  | Pins in the socket, rows at the row pitch / trays touching | 4.999 / 5.300 | 4.999 / 5.300 |

  The socket now stands out of the side face. The box's side slack (2.11 mm over the seven trays) allows it to stand out by up
  to 1.61 mm (a layout check requires that, and the envelope line of the fit report uses the same limit). The seventh row is
  lowered beside the sixth with the slack gathered in that gap and then pushed against it. The slack in that gap must be at
  least the protrusion of 1.345 mm, which leaves 0.765 mm for the over-width of the seven printed trays plus any shortfall
  in the inner width of the box (about 0.11 mm per tray, 0.055 mm per side) (see item 9 of
  [Design decisions to review](README.md#design-decisions-to-review)).

### Documentation and release

- This file is new and is packed into the release archive.
- The README describes the revision B boards, the new connector positions and protrusions, the decoupling and supply
  impedance study, and the new checks. 670 tests pass (2 skipped).
- The fit report has 283 `[PASS]` lines.

## 1.0.0 (2026-12-22)

First public release. All boards are revision A.
