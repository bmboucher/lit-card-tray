# Changelog

## 1.1.0 (not yet released)

The seventh tray, with a controller, and card trays with acrylic divider sheets. The back and middle piece of an earlier
version of the controller tray were test-printed to check their fit; the present version has not been printed. Nothing of
it has been assembled, powered or ordered, and the controller firmware has not run on hardware. The LED board (revision A), the driver
board (revision B) and the test jig hardware are unchanged. The test jig has been assembled, and on
2026-12-29 one driver board was programmed on it and passed all 96 checks (see "First driver board on the jig" below). The owner has received the LED boards and powered them; in that first light test, with cards in a slot of the 1.0.1
tray, almost no light reached the top of the slot. On 2026-12-29 the owner had ordered ten sheets of each of
the three drawings in 3 mm clear acrylic; they have not been received. Nothing has been cut-tested, the changed card
tray has not been printed and no sheet has been lit.

- **Bench tester.** A new MicroPython program (`firmware/bench_tester/`) for a Pico 2 W with a 480x320 touch screen,
  which is the I2C master of one or more driver boards: single slots on and off, brightness and animations. It has been
  tested on the PC against simulated boards. On 2026-12-29 it started on the Pico with the screen, found one driver board
  and wrote and read back its registers 200 times without error; the owner reported that the screen looks fine.
- **Acrylic divider sheets.** The printed dividers and the translucent light pipes of the card tray are replaced by clear
  3 mm acrylic sheets, 63.0 x 57.2 mm finished, which stand in grooves of the side walls over the three LEDs of one slot.
  Light enters the bottom edge of a sheet and leaves at its top onto the front of the pile of cards behind it. A card tray
  takes 24 sheets, the six card trays 144. The LED boards and the firmware are unchanged.
- **Laser drawings.** `python -m lit_card_tray.dividers.build` writes three DXF files to `mechanical/dxf/`: a blank for a
  sanded 30 degree bevel on the top edge, and two sheets with a square top and an engraved matt band of 6 or 10 mm. The
  two finishes are to be tried against each other; how well either lights the cards is an estimate. `ezdxf` is a new
  dependency.
- **Bevel sanding jig.** A new printed jig of five parts (`bevel_jig_*.stl`, made by
  `python -m lit_card_tray.bevel_jig.build`) for sanding the bevel on the sheets by hand: it holds a sheet at 25, 30, 35,
  40 or 45 degrees to sandpaper on a flat plate, with a stop for the finished length and a second, 0.3 mm deeper stop for
  the finer paper. It takes eight M2 heat-set inserts and eight M2 x 4 mm screws.
  The words COARSE and FINE on the two stop bars are raised parts of their own (`bevel_jig_stop_bar_*_text.stl`), for a
  second colour. The angles are engraved large on both sides of the base, each joined to its hole by a line. It has not
  been printed or used.
- **Solder jig for the chain connectors.** A new printed jig (`solder_jig.stl`, made by
  `python -m lit_card_tray.solder_jig.build`) that holds two driver boards, or a driver board and the controller board,
  component side down and one row pitch apart while their chain connectors are soldered: eight posts for M2 heat-set
  inserts, 20 mm high, and a pedestal under each socket. A pin header is soldered while it is plugged into the socket of
  the other board. It takes eight M2 heat-set inserts and eight M2 x 4 mm screws. It has not been printed or used.
- **Card tray.** Two STL files in one material (`tray_back_body.stl`, `tray_front_body.stl`);
  `tray_back_light_pipes.stl` and `tray_front_light_pipes.stl` no longer exist. The cards lean 27 degrees instead of 30.
  The LED boards sit 2 mm lower (underside 2.0 mm above the box floor), after the owner measured the solder joints (at
  most 1.7 mm) and screw heads (about 1.2 mm) under the soldered boards. The card seat is at 6.385 mm instead of 10.0.
  The lid clearance over a pile of ten cards is 4.771 mm instead of 3.292, the back card of the first slot clears the box
  wall by 1.424 mm instead of 2.036, and each slot is 5.91 mm thick instead of 6.0, so a full slot holds 19 cards instead
  of 20. The controller tray keeps the 30 degree lean.

- **Controller tray.** Three printed pieces (`controller_tray_back_body.stl`, `controller_tray_middle_body.stl`,
  `controller_tray_front_body.stl`). The back piece is printed deck down, with support only under its two foot blocks.
  It has the back compartment of the card tray under a flat ceiling, with one connector notch and a deck with a push
  button, a light sensor, a slanted grille and an obround USB opening, over a PowerBoost 1000C held by four M2 x 4
  screws in heat-set inserts: two through its mounting holes and two through the shield leg holes of its unfitted USB-A
  socket, with room between those two for the solder joints of the 5 V and ground leads. The middle piece has a
  slanted wall on which the cards lean, at an angle derived so that they clear
  the lid like a pile of ten cards in the card tray of 1.0.1 (14.16 degrees), a slanted battery bay behind it and inlet slots. The
  two are held by four M2 x 4 screws, two along the tray and two from below; the middle and front piece are glued, and the card bin has a flat floor. The battery
  pack slides in through the outer side wall and a flat tongue with a lip holds it. Its stiffness and strain are
  calculated only. A 3.54 x 8.62 mm opening through the top of the back piece, over the programming header of the
  controller board, takes a 3-pin female dupont connector (its size is assumed), and a 1.0 mm pocket in the panel takes
  the header's solder joints.
- **Controller board, revision A.** ATmega4808 that switches the 5 V supply of the driver boards, reads the button and
  the light sensor, and drives the rows over I2C. It senses the battery voltage (hole BAT) and the charger (hole USB, back
  pad TP1) of a PowerBoost 1000C.
  Its pin headers, both soldered by hand, are J2, to the driver boards, and J3 (UPDI, GND, 3V3) at the top edge, for
  reflashing the board in the assembled box without taking anything apart. The supply, sense, button and light sensor wires (AWG 22 at most) are
  soldered into the eight holes J4 on the bottom edge (5V, GND, USB, BAT, LDR, GND, B1, GND). Designed for 1.5 A continuous
  (calculated, not measured). 5 V input without protection.
- **Programming and test pads** of the controller board (J5, TP1 to TP10, TP15 and TP18) are on its back at the
  positions of the driver board's, for the same test jig, which does the first programming and the test. The jig's other 17 pins press on solder mask; under them the
  back has only the ground pour or no copper.
- **Controller firmware** in `firmware/controller/`. The number of card slots in use is built into it (144 unless
  changed in `src/config.h` or with `tools/build.py --slots N`). Debug output on the back pad TP2: a line at start, and lines for
  state changes, light, battery and charger readings and button presses.
- **Battery functions of the controller firmware:** a double tap lights 1 to 24 slots of every card tray for the charge
  left; with a low battery and no charger the LEDs stay off until the charger is plugged in.
- **Test jig software for both boards.** One Pico program with a stored board selection; every run identifies the board
  on the jig, with its microcontroller held in reset over UPDI, and refuses a mismatch. Controller test sequence, including the charger sense input; the battery input
  is only checked to read "no battery".
- **Control over WiFi** with `firmware/test_jig/tools/jig.py`, in place of the report web page: every request is signed
  with a key that `deploy.py` creates. Firmware images are uploaded and the jig program is updated, with rollback,
  over the network. MicroPython 1.29 or later is recommended; 1.26.0 is the minimum.
- **Insert fit coupon.** A new test print (`mechanical/stl/insert_fit_coupon.stl`, made by
  `python -m lit_card_tray.coupon.build`) with insert holes of 2.6 to 3.1 mm in four print orientations, for choosing the
  hole diameter.
- **Insert holes.** The holes for the M2 heat-set inserts changed from 3.2 mm to 2.8 mm where their axis is vertical in
  the print and 2.9 mm where it is horizontal, for inserts that measure 3.0 mm over the knurls with a 2.7 mm pilot end.
  The diameters were chosen from the printed fit coupon. Vertical: the twelve LED board holes of each card tray, the two
  lower joint lugs of the back piece of the controller tray and the ten holes of the jig spacer. Horizontal: the driver board
  lugs, the controller board lugs, the PowerBoost bosses and the upper joint bosses, whose inner faces and undersides
  move with the hole (each wall keeps its thickness). `INSERT_HOLE_DIAMETER` is replaced by
  `INSERT_HOLE_DIAMETER_HORIZONTAL` and `INSERT_HOLE_DIAMETER_VERTICAL`.
- **Driver firmware I2C commands:** a mask command (one bit per slot, full or off), a fill command (one brightness for
  all 24 slots) and the address 0x30, which every driver board answers. The test jig checks all three.
- **First driver board on the jig (2026-12-29).** The jig program was installed on a new Pico 2 W with MicroPython
  1.29.0 and updated over WiFi. One revision B driver board was programmed and passed all 96 checks. Three register
  checks failed at first although the board was right: `machine.I2C.writeto` did not report a NACK of the last byte
  of a write and left the abort flag of the Pico's I2C controller set, which made the next write time out. The jig
  now reads the abort registers of that controller after every transfer.
- **Image markers:** both firmwares carry a text that names their board; the jig and its tools check it.
- **The seven trays are joined outside the box** and lowered in as one block. The far-right tray (seen from the back) is
  built without the pin header J2. The limit on how far the socket may stand out of a tray is now set by the header
  notch of the neighbouring row (1.845 mm) instead of by the spare width of the box (1.61 mm).
- **Release archive:** adds the controller board order files, the three controller tray STL files, the three laser
  drawings (in `laser/`) and the controller firmware image (`firmware/controller_board/controller_firmware.hex`). The two
  light pipe STL files are no longer in it. The test jig folder holds the program, the PC
  tools and both board images.
- **Repository layout:** the folders `cad/`, `stl/`, `renders/` and `jig/` moved under `mechanical/`. The paths inside the
  release archive are unchanged.

## 1.0.1 (2026-12-22)

Driver board revision B and test jig revision B. The LED board is unchanged (revision A). A jig fits only boards of its own
revision once J1 and J2 are fitted: the tails of J1 and J2 of the other revision do not fit the reliefs in the spacer. A bare
board of the other revision (J1 and J2 not fitted) does seat, but its TP1 and TP2 are 1.1 mm from the pogo pins, which miss
their pads, so the tests that read them fail (PF3 period, PF4 toggles, and the output tests that need the PF3 frame signal).
Check the revision printed on the board ("rev A" or "rev B" at the top left) before testing.
The tray's driver compartment is deeper, and the back end of the tray has two foot blocks.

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
- **Pogo pins:** the Mill-Max 7939 is replaced by a generic 9.0 mm pin sold in packs of 100 (7.0 mm high above the jig PCB,
  2.0 mm of plunger exposed; dimensions from the seller's drawing, stroke and spring force not known). The footprint and 3D
  model are now `PogoPin_D1.5mm_L9.0mm`, with a 1.2 mm hole and a 2.0 mm pad. The pocket floor is 6.0 mm above the jig PCB
  instead of 8.0 mm and the spacer 7.0 mm high instead of 9.0 mm; each pin is pressed 1.0 mm. Measure a pin before printing
  the spacer and set `TEST_JIG_FLOOR_HEIGHT` to the measured height minus 1.0.
- **Screw holes:** no insert hole takes inserts from both faces any more. The four holes under the mounting holes of the
  driver board are blind and open to the pocket floor only, and the jig PCB has no holes under them. The spacer is held to
  the jig PCB by four new holes at (2.8, 3.5), (67.6, 3.5), (2.8, 40.5) and (67.6, 40.5) and the two central ones. Still 10
  inserts and 10 screws.
- **Assembly:** the pins are soldered with a driver board screwed into the pocket, because they no longer stand above the rim.
  U2, U3 and U4 are soldered straight into the board, without sockets.
- **New build check:** no part of the jig PCB under the J2 pins of the board under test is tall enough to reach them
  (`check_overhang_clearance`), since that board now sits 2 mm lower.
- **Parts list:** the pogo pins and the DIP sockets (ED16DT, ED20DT) are no longer in `bom_digikey.csv`. The 1 kohm resistors
  are MFR-25FRF52-1K, the 100 nF capacitors C2 to C4 are Vishay K104K15X7RF53L2, the feet are Bumper Specialties
  BS02BL02X02RP (5.08 mm tall), and the Digi-Key number of the male headers is 35-PRPC020SAAN-RC-ND.
- The jig PCB was routed again; ERC and DRC report no violations. The silkscreen and the engraved text read "TEST JIG B".
  The Pico pin map is unchanged.

### Tray

- The solder reliefs for the chain connector joints moved 1.65 mm along Y (`SOLDER_RELIEF_CUTTERS`). Only
  `stl/tray_back_body.stl` changes; the other three STL files are the same. The connector notches are unchanged by this
  move (the next two bullets move them along X).
- **Deeper driver compartment** (`DRIVER_FRONT_HEIGHT_LIMIT` 2.95 to 6.0). Parts on the component face of the driver board
  may now be up to 6.0 mm tall, which admits SMD electrolytic capacitors 5.4 mm tall (the common 4 x 5.4, 5 x 5.4 and
  6.3 x 5.4 mm cans) with their tolerance. The parts envelope on that face is 6.025 deep (was 2.975); the back end of the
  tray still lies 0.525 beyond it. The driver board design is unchanged (revision B has no electrolytic capacitor); the
  driver board build checks the limit. The driver board moved 3.05 mm deeper (+X) and 1.0 mm lower (old to new, in
  mm):

  | Measure | Before | After |
  | --- | --- | --- |
  | Board back face, X | 5.4 | 8.45 |
  | Board component face, X | 3.8 | 6.85 |
  | Board bottom edge, Z | 6.1 | 5.1 |
  | Board top edge, Z | 46.1 | 45.1 |
  | Compartment wall, X | 6.9 to 8.5 | 9.95 to 11.55 |
  | Ceiling at the wall, Z (the 45 degree plane did not move: Z 54.6 at the back end) | 48.0 | 44.95 |
  | Board top edge to the ceiling | 3.4 | 1.35 |
  | Lower / upper lug holes, Z | 9.6 / 42.6 | 8.6 / 41.6 |
  | Connector notch end wall X, flat bottom Z, roof Z at the end wall | 4.1, 20.8, 37.4 | 7.15, 19.8, 36.4 |
  | Solder reliefs, Z | 21.25 to 36.95 | 20.25 to 35.95 |
  | Hollow, X | 8.5 to 43.5 | 11.55 to 43.5 |
  | Hollow roof bridge, span | 10.561 | 7.510 |
  | Roof of the wire window above the wires | 1.950 | 2.950 |
  | J4 pads below the roof of the wire window | 1.500 | 2.500 |
  | Tallest part to the tray's back plane / to the box wall | 2.050 / 2.350 | 5.100 / 5.400 |
  | Imported board, tallest part to the back plane / to the box wall | 0.945 / 1.245 | 3.995 / 4.295 |

- **Foot blocks.** The owner printed a test piece of the tray from the earlier geometry. Only the rails touched the bed,
  and it lifted from the bed in places; bed adhesive mostly fixed that. Two foot blocks now stand on the box floor (and on
  the bed) under the back end, one at each side: X 0.3 to 43.5, |Y| 10.5 to 33.635, Z 0 to 4.6 (0.5 below the lower edge
  of the driver board, `FOOT_BLOCK_BOARD_CLEARANCE`). Between them the wire passage stays open below the floor underside
  from the back end to the LED board compartment. Beside the driver compartment (X 0.3 to 9.95) the side rails are only as
  thick as the compartment side walls (|Y| 31.7 to 33.635), so that the edges of the lowered board clear them; from X 9.95
  to the front end they are as before. The lower lugs (Z 0 to 11.8) now stand in the foot blocks. Area of the back half
  standing on the bed 1261.1 to 2885.8 mm2 (the front half is unchanged at 951.7); contact on the box floor 2212.8 to
  3837.5 mm2.
- **Wires.** The run is 41 mm (was 45) and the wires are cut to about 47 mm (was 51), in the fabrication notes of both
  boards. The board designs and their Gerber files are unchanged.
- **Checks.** The layout check of the driver board against the body underside is now a check of every rail and foot block
  in the board's path (at least 0.4 below the lower edge of the board). A new layout check keeps the wires at least 0.3 mm
  clear of the foot blocks and rails in plan. The fit check of the open back end is now a check of the open wire passage
  between the foot blocks, and the fit check of the board against the rails below is now one against the foot blocks.
- Of these two changes, only `stl/tray_back_body.stl` changes (194.176 cm3, 246.6 g; was 185.984 cm3, 236.2 g); the
  other three STL files are the same. All four pieces: 440.852 cm3, 559.9 g (was 432.660 cm3, 549.5 g).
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
  impedance study, the deeper driver compartment and the foot blocks of the tray, and the new checks. 682 tests pass
  (2 skipped).
- The fit report has 283 `[PASS]` lines.

## 1.0.0 (2026-12-22)

First public release. All boards are revision A.
