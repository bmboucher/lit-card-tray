# Lit card tray insert for board games

A 3D-printed insert that holds piles of cards in a board game box and lights each pile from below.

**What it fits.** Every dimension is chosen to fit exactly the Dominion big box (interior 289 x 473 x 93.6 mm) and
stacks of ten Dominion kingdom cards. For another game, the dimensions in `lit_card_tray/constants.py` have to be changed
and the files generated again. This is an unofficial, fan-made project. It is not affiliated with, endorsed by or
sponsored by the publisher or the designer of Dominion. The name belongs to its owner and is used here only to say what
the insert fits.

The box is divided into seven rows. Six rows hold cards: each has 24 slots of cards that lean back at 27 degrees,
separated by clear acrylic sheets, and every slot has its own light under one sheet, which carries the light up to the
cards. The seventh row holds the controller that lights the slots, and an open card bin. A row uses the whole 289 mm
length of the box.

**To build one**, download the latest
[release](https://github.com/bmboucher/lit-card-tray/releases): it has the STL files, the files for ordering the boards
and the compiled firmware (the latest release, 1.0.1, holds the earlier tray without acrylic sheets). The STL files are not in this repository; [Regenerating the files](#regenerating-the-files)
makes them.

This project contains:

- for **each of the six card rows**: a 3D-printed tray (the row is 288.4 mm long, longer than the 256 mm print bed),
  printed as two halves (two STL files, one material, rails included) that are glued together, 24 laser-cut
  [acrylic divider sheets](#acrylic-divider-sheets), two LED boards (KiCad) with 36 LEDs and 36 resistors each, and a driver board (KiCad) with an I2C
  microcontroller, eight tri-state line drivers and two connectors (a socket and a pin header) that join the driver boards
  of neighbouring rows,
- for the **seventh row**: the controller tray (three STL files), the controller board (KiCad) that switches the 5 V supply
  of the rows and talks to the driver boards over I2C, and its firmware,
- an OpenSCAD model of the card row inside the box and of the controller tray, with a generated fit report and pictures,
- firmware for the driver board in `firmware/`, with its own [README](firmware/README.md), and for the controller board
  in `firmware/controller/`, with its own [README](firmware/controller/README.md),
- test software for the Raspberry Pi Pico 2 W of the test jig in `firmware/test_jig/`, with its own
  [README](firmware/test_jig/README.md).

The driver board firmware has run on one driver board, on the test jig; the controller firmware has not run on
hardware. No controller board has been made. The back and middle piece of an earlier version of
the controller tray were test-printed to check their fit; the present version has not been printed.

![One row in the box](mechanical/renders/row_assembly.png)

*The whole row with cards and acrylic sheets, standing on the box floor, seen from the front and above (box walls and
lid are left out). Slots 3, 4 and 17 are drawn without cards on purpose. The pins of the chain
connector stand out of the side wall at the back end, at the left of the picture.*

## Contents

- [Status](#status)
- [Design decisions to review](#design-decisions-to-review)
- [What is where](#what-is-where)
- [Design](#design)
- [Acrylic divider sheets](#acrylic-divider-sheets)
- [Electrical overview](#electrical-overview)
- [The boards](#the-boards)
- [Test jig](#test-jig)
- [Controller tray and controller board](#controller-tray-and-controller-board)
- [The seven trays in the box](#the-seven-trays-in-the-box)
- [Parts list for one row](#parts-list-for-one-row)
- [Printing](#printing)
- [Tolerances to check on the first print](#tolerances-to-check-on-the-first-print)
- [Before ordering the boards](#before-ordering-the-boards)
- [Assembly](#assembly)
- [Firmware notes](#firmware-notes)
- [Regenerating the files](#regenerating-the-files)
- [Making a release](#making-a-release)
- [Checks](#checks)
- [License](#license)

## Status

The repository holds the design of version 1.1.0, which is **not released**; the latest release is 1.0.1. It is: LED
board revision A (1.6 mm thick), driver board revision B, a card tray of two STL files with 24 acrylic divider sheets,
controller board revision A, a controller tray of three STL files, and a test jig for the driver board (jig PCB
revision B and a printed spacer). What changed is in [CHANGELOG.md](CHANGELOG.md).

**The owner has received the LED boards and powered them. In that first light test, with cards in a slot of the earlier
tray (printed dividers and translucent light pipes), almost no light reached the top of the slot.** The card tray was
changed for this reason: the dividers are now clear acrylic sheets that carry the light up. **On 2026-12-29 the owner had
ordered ten trial sheets of each of the three drawings in 3 mm clear acrylic, due in about two weeks; they have not been
received. Nothing has been cut-tested, the changed tray has not been printed and no sheet has been lit.** The owner has printed a test piece of an earlier geometry of the card tray. The
test jig has been assembled, and on 2026-12-29 one driver board (revision B) was programmed on it and passed all 96
checks of the jig; no LED boards were connected. The back and middle piece of an earlier version of the
controller tray were test-printed to check their fit; the present version has not been printed. The controller board
has not been ordered. Everything below that is called checked was checked by software on the
generated files, not on a physical part.

What exists:

| Part | Files | State |
| --- | --- | --- |
| Card tray, two STL files | `mechanical/stl/` | Generated. Fit checks on these exact files pass. These files have not been printed; a test piece of an earlier geometry was. |
| Acrylic divider sheets, three drawings | `mechanical/dxf/` | Generated. The drawing checks of their build pass. Ten trial sheets of each drawing ordered; not received, finished or tried. |
| Controller tray, three STL files | `mechanical/stl/` | Generated. Fit checks on these exact files pass. The back and middle piece of an earlier version were test-printed to check their fit; the present version has not been printed. |
| LED board, revision A | `pcb/led_board/` | Generated. KiCad ERC and DRC report no violations. Ordered by the owner at 1.6 mm thickness, received and powered. In the first light test almost no light reached the top of a slot of the earlier tray. |
| Driver board, revision B | `pcb/driver_board/` | Generated. KiCad ERC and DRC report no violations. Not ordered. The two chain connectors are not part of the factory assembly. |
| Controller board, revision A | `pcb/controller_board/` | Generated. KiCad ERC and DRC report no violations. Not ordered. The two pin headers, wire holes, pogo pads and test pads are not part of the factory assembly. |
| Test jig PCB, revision B | `pcb/test_jig/` | Generated. KiCad ERC and DRC report no violations. Ordered; not assembled or used. Every part is through-hole: the board is ordered bare and soldered by hand. The Digi-Key parts list is `bom_digikey.csv`. |
| Bevel sanding jig, seven STL files (five parts, two words) | `mechanical/stl/` | Generated. The checks of its build pass. Not printed or used. |
| Test jig spacer | `mechanical/jig/` | Generated: `test_jig_spacer.stl` and its OpenSCAD source. Its checks pass. Not printed. |
| Solder jig for the chain connectors, one STL file | `mechanical/stl/` | Generated. The checks of its build pass. Not printed or used. |
| Fit model, report and pictures | `mechanical/cad/`, `mechanical/renders/` | Generated. |
| Firmware for the driver board | `firmware/` | Written and built. Has run on one driver board on the test jig, where it passed all checks of the jig; not yet with LED boards or a controller. See `firmware/README.md`. |
| Firmware for the controller board | `firmware/controller/` | Written and built (8117 bytes of flash); the portable code has host tests against a model of the board. Has not run on hardware. See `firmware/controller/README.md`. |
| Software of the test jig | `firmware/test_jig/` | Written for the driver board and the controller board; tested against simulated boards. Has run on one jig, where it programmed and tested one driver board; the part for the controller board has not run on hardware. See `firmware/test_jig/README.md`. |

What was checked, and by what:

- **Fit checks** (`mechanical/cad/fit_report.txt`): 601 lines marked `[PASS]`, no line marked `[FAIL]` or
  `[WARN]`. They are
  measured on the exported STL files, on the assembly parts exported from
  OpenSCAD and on the built KiCad files. [Checks](#checks) lists what they cover.
- **KiCad ERC and DRC** on the four boards (KiCad 10.0.9): the reports in `pcb/*/reports/` list no
  violations and no unconnected items. For the driver board, the controller board and the test jig the DRC also
  reports no schematic parity problems, and the ERC has no exclusions.
- **The project's own board checks**, run by every board build: outline, part positions, pads,
  vias, silkscreen, keep-outs around the mounting holes, and for the driver board, the controller board and the
  test jig the stored copper routes. The builds of the driver board and the controller board also check that the
  chain supply pads lie on one piece of pour on each layer, check the DC resistance of the supply paths against
  limits and write `reports/supply_resistance.txt` in the folder of the board (see [Checks](#checks)).
- **Bevel sanding jig checks**, run by `python -m lit_card_tray.bevel_jig.build`: see [Checks](#checks).
- **Spacer checks**, run by `python -m lit_card_tray.jig.build`: see [Checks](#checks).
- **A test suite** in `tests/` for the layout rules, the mechanical model, the board generators, the release
  packaging, the test jig software and its PC tools.
  Run it with `python -m pytest`. On the last run 1588 tests passed and 86 were skipped: 84 that need
  MicroPython, which was not available in that run, the full routing of the driver board (it runs only when the
  environment variable `LIT_CARD_TRAY_ROUTER_FULL` is set to 1) and a test that applies only to an unrouted board.
  `python -m pyright` reports 0 errors.
- **Pin tables of the firmware:** `firmware/tools/check_pin_map.py` compares them with the board
  design and reports "board.h agrees with the board design: 8 lines, 10 signals". For the controller,
  `firmware/controller/tools/check_pin_map.py` reports "board.h agrees with the board design: 12 signals, 15
  unused pins". Run them again after any pin change.
- **OpenSCAD:** `mechanical/cad/row_assembly.scad` evaluates, also with `-D show_neighbours=true`.

What is not done:

- Apart from the LED boards, which the owner has received and powered, the test piece of the card tray (earlier
  geometry, before the foot blocks) and a test print of the back and middle piece of an earlier version of the
  controller tray, made to check their fit, nothing has been printed, glued, soldered or put in a box. The changed card
  tray and the present controller tray have not been made. Trial acrylic sheets have been ordered and not yet received;
  none has been cut-tested or lit. The controller board has not been ordered.
  The test jig has been assembled, and one driver board (revision B) has been programmed and tested on it
  (2026-12-29), without LED boards. The driver board firmware has run on that board only; the controller firmware
  has not run on hardware.
- The test jig software (`firmware/test_jig/`) has run on one jig with one driver board. Its part for the
  controller board has not run on hardware, and several of its limits are estimates.
- The power source is a one-cell lithium-ion pack on an Adafruit PowerBoost 1000C (see [Battery and charger](#battery-and-charger)).
  Nothing of it has been tried. The 5 V input of the controller board has no protection of its own.
- The card bin of the controller tray is one open space. Dividers for it are not designed.
- [What has not been verified](#what-has-not-been-verified) lists the properties that only a
  real print or a real board can show.

## Design decisions to review

These choices were made on the owner's behalf. Each has a reason; change the design if the reason
does not hold. **Item 4 needs a confirmation from the owner.**

1. **The two LED boards are identical and lie the same way round.** The second board is the first
   one moved along the row, not turned around. Because of this, eight wires run from the driver
   board to the first LED board and four short solder links join the two boards (a board that is
   turned around could be joined by facing pads directly, but then the slot pattern of the row
   would have to be symmetric).
2. **The dividers between the slots are clear 3 mm acrylic sheets, not printed walls.** The first light test showed
   that the earlier design (a translucent tile under each pile) left the top of a slot almost unlit. A sheet takes the
   light of three LEDs in at its bottom edge and lets it out at its top. The tray is printed in one material. See
   [Acrylic divider sheets](#acrylic-divider-sheets). How much light this gives has not been measured.
3. **The chain connectors are through-hole parts.** Both connectors that join the driver boards (a
   socket and a pin header) are through-hole and are soldered by hand. The reason: JLCPCB lists
   surface-mount right-angle 1x6 pin headers (male), but no surface-mount right-angle 1x6 socket
   (female) with 2.54 mm pitch was found, so both are through-hole, which the owner allowed. That
   was a catalogue search on one day and no guarantee. If a surface-mount socket exists or
   appears, it needs a new footprint and the board has to be placed and routed again.
4. **Which edge carries which connector (an assumption to confirm).** The owner asked for a socket
   on the left edge and a pin header on the right edge. "Left" and "right" are taken as seen
   looking at the component side of the driver board, the side that faces the box wall. In the row,
   the socket is then on the +Y side and the pin header on the -Y side. The two ways of looking:
   - Standing at the front of the box and looking along the rows toward the driver boards, +Y is to
     the right. The pin header of each row is on the left, and the pins of the leftmost row point
     at the box wall.
   - Seen from outside the box wall at the driver end, looking at the component sides, it is the
     other way round: the socket is on the left and the pin header on the right.

   If the owner meant the opposite, the connectors have to swap sides. That is possible but not
   small: `CHAIN_SOCKET_ROW_X` and `CHAIN_HEADER_ROW_X` in `lit_card_tray/constants.py` change, the
   notches and the solder reliefs follow them, and the driver board has to be placed and routed
   again and every output rebuilt and checked.
5. **Pin order.** Both connectors have six pins. From pin 1 (the top pin, seen from the component
   side) to pin 6: GND, 5V, SDA, SCL, 5V, GND. Pin k of the pin header enters pin k of the socket of
   the next board. The power pins are symmetric about the middle (GND on the outer pins, 5 V next to
   them), so two boards plugged together with one of them turned over would swap SDA and SCL but
   not short the supply. **The 5 V pins carry 5 V, not 3.3 V.**
6. **Connector dimensions assumed.** The footprints are the KiCad stock footprints
   `PinSocket_1x06_P2.54mm_Horizontal` and `PinHeader_1x06_P2.54mm_Horizontal`. The model and the
   checks use these dimensions: body 2.54 high, pin axis 1.27 above the board, pins of the header
   6.0 beyond the body, body of the socket 8.51 deep. No real part was measured against them. One
   supplier drawing was compared, that of a common through-hole pin header (XFCN PZ254R-11 series,
   JLCPCB part C492414): pins 0.64 square, 6.0 of pin beyond a body 2.5 high and 2.5 deep, the far
   face of the body 4.08 from the axis of the tail (the drawing gives 4.4 to the outside of the
   0.64 tail; the model has 4.04 from the axis of the holes), and a tail 3.0 long from the board
   face, which leaves 1.4 behind a 1.6 mm board. These agree with the assumed dimensions to within
   0.05. For the socket only catalogue entries were found (body 8.5), no drawing. The parts to buy
   are a "1x6 right-angle pin header, 2.54 mm, through-hole" and a "1x6 right-angle socket (female
   header), 2.54 mm, through-hole, 8.5 mm body". A part with other dimensions changes how the pins
   mate, and the constants in the section `CHAIN CONNECTORS` of `lit_card_tray/constants.py` and
   with them the notches and reliefs of the tray have to change.
7. **The connector bodies hang over the board edges.** The body of the socket projects 3.78 mm past
   the left edge of the board (2.13 mm in revision A), and the body of the pin header 0.39 mm past the
   right edge (2.04 mm in revision A). 2.15 mm of the pin header body rests on the board (0.5 mm in
   revision A). The socket entry face stands 1.345 mm outside the side face of the tray (item 9).
   Advice for soldering: solder the socket first. To solder a pin header, plug it into the
   socket of another board so that it stays at the right height, keep it square, solder one pin,
   check it, then solder the rest.
8. **Engagement.** With the rows at the row pitch the header pins are 4.999 mm inside the next
   socket (of 6.0 mm of pin). With the trays touching it is 5.300 mm. If all the side slack of the
   box (2.11 mm for seven rows) opened in one gap between two trays, it would be 3.190 mm, which is
   less than the 4.0 mm the checks require at the row pitch. Push the rows together. If they drift
   apart, fill the slack at one box wall with a strip of card.
9. **The seven trays are joined outside the box and lowered in as one block.** Joining two rows takes a sideways
   travel: the pins stand 3.955 mm out of the side face of the tray (5.605 mm in revision A) and must clear the socket
   of the neighbouring row, which stands 1.345 mm out of its face (0.305 mm inside it in revision A). A row is therefore
   set down more than 5.3 mm from its neighbour (about 6 mm) and slid toward it. Seven trays leave only 2.11 mm of
   spare width in the box, so this cannot be done inside it: plug all seven trays together on a table and lower the
   block in. Do not lift the block by one tray: the pins would carry the weight. The socket entry face may stand out of
   the side face of its tray by at most 1.845 mm (the recess of the pin header body face, 2.045, less a 0.2 mm gap),
   which the layout check requires.

10. **The ends of the chain.** The driver board of the far-right row (seen from the back) is built without the pin
    header J2, and the controller board has no socket J1, so no connector stands out of either outer face of the block
    of trays.
11. **The solder joints have windows.** The back face of the driver board is 1.5 mm from the wall
    of the compartment. In KiCad's 3D models the pin tails stand about 1.4 mm (pin header) and
    1.7 mm (socket) past a 1.6 mm board. The wall therefore has a window (solder relief) behind
    each row of holes. The checks allow joints 2.0 mm long and 2.0 mm in diameter. Trim longer
    tails.
12. **Two surfaces of the tray are printed on support** (see [Printing](#printing)): the underside
    of the floor between the rails, and the top of the wire window in the back half. Nothing else is
    supported, because support inside the cavities, the insert holes and the hollow would be hard
    to remove. Check the sliced preview before printing.
13. **The front block is solid in the model.** How much plastic it takes depends on the slicer's
    infill; the masses in this file are for solid plastic.
14. **Cards lean 27 degrees; slots are 5.91 mm thick** (a pile of ten cards is 3 mm); **the slot pitch is 10 mm; side
    walls are 56 mm high** above the box floor, and the tip of a sheet is 0.011 mm below them. The controller tray keeps
    a lean of 30 degrees.
15. **The heat-set insert holes are 2.8 mm in diameter where their axis is vertical in the print and
    2.9 mm where it is horizontal** (`INSERT_HOLE_DIAMETER_VERTICAL` and
    `INSERT_HOLE_DIAMETER_HORIZONTAL` in `lit_card_tray/constants.py`). In a card tray these are
    twelve vertical holes in the floor under the card slots, for the LED boards, and four horizontal holes in the
    driver-board lugs.
    Both values were chosen with the fit coupon for inserts that measure 3.0 mm over the knurls and
    have a 2.7 mm smooth pilot end. The right diameter depends on the brand of insert. For another
    brand, print the fit coupon (`mechanical/stl/insert_fit_coupon.stl`), press inserts into it and
    take the diameters that seat best.
16. **The trays have 0.15 mm of clearance at each side in the box.** Seven trays 67.27 mm wide
    stand side by side across the 473 mm of the box (`BOX_INNER_WIDTH`; the row itself runs along
    the 289 mm). The pitch is 67.571 mm, so each tray has 0.151 mm of clearance at each side, which
    makes 0.301 mm between two neighbouring trays. The seven trays plugged together touch or nearly touch, so the
    2.11 mm of spare width of the box is the room for the over-width of all seven trays (the widening of the first
    layers and the printer error) plus any shortfall in the inner width of the box, less the 0.93 mm that the lip of
    the battery tongue and the battery wires stand out of the controller tray: 1.18 mm.
    **Measure the width of the first printed piece before
    printing the others.** The width is `TRAY_WIDTH`
    in `lit_card_tray/constants.py`. It is set by hand to `ROW_PITCH` minus `ROW_SIDE_CLEARANCE`,
    rounded down; no code derives it. If the first print is too wide, reduce `TRAY_WIDTH` and
    rebuild everything (`python -m lit_card_tray.mechanical.build`). The pocket between the side
    walls (60.47 mm) narrows by the same amount; the layout check accepts a pocket 1.0 to 2.0 mm
    wider than the 59 mm card (it is 1.47 mm), so about 0.47 mm can be taken off the width
    without changing the wall thickness. The LED boards (59.5 mm) must still fit in the pocket.
17. **The tray stands on its rails and its two foot blocks.** The LED boards are screwed up against the underside of the
    tray (their tops touch the floor between the cavities, which is how the screws clamp them) and hang 2 mm above the
    box floor. They do not support the tray.
18. **The rails have gaps for the wires, and two foot blocks stand under the back end.** The owner
    printed a test piece of the tray from the earlier geometry. Only the rails touched the bed, and
    the piece lifted from the bed in places; bed adhesive mostly fixed that. Two foot blocks now
    stand on the box floor (and on the bed) under the back end, one at each side: X 0.3 to 43.5,
    |Y| 10.5 to 33.635, Z 0 to 4.6. Between them (|Y| below 10.5) the wire passage stays open
    below the floor underside, from the back end to the LED board compartment. The driver board
    is 0.5 mm above the foot blocks. The two cross rails that the driver wires cross (the wall rail
    and the board rail) have a gap over their full height. The wire window of the compartment wall,
    the hollow, the wire passage and both gaps are open toward the box floor. The wires are laid in
    from below with the tray upside down and are never threaded through a closed opening, the pads of
    the first LED board can be reached with a soldering iron, and the driver board can be taken out
    with its wires attached.
19. **Both ends of an LED board are marked on both faces:** "TO DRIVER" at the end with eight pads
    and "TO FRONT" at the end with four pads. Both boards are mounted with "TO DRIVER" toward the
    driver end. The assembly steps use these words.
20. **The LED boards sit 2 mm lower than in release 1.0.1.** Their underside is 2.0 mm above the box floor (it was 4.0).
    The owner measured the soldered boards: the solder joints stand at most 1.7 mm under a board and the screw heads
    about 1.2 mm, which leaves 0.3 mm and 0.8 mm to the box floor. A solder joint taller than the measured one would
    hold the board against the floor. The insert holes are 3.2 deep, 0.2 deeper than the 3.0 mm inserts. If 0.2 mm is
    too little room for the plastic that an insert pushes ahead of it, a shorter insert leaves more. The M2 x 4 screw
    ends 2.4 mm into the insert, so an insert at least 2.4 mm long keeps the same engagement (`INSERT_LENGTH` is also
    used for the four inserts of the driver board). Insert depth and screw length matter here (see
    [Assembly](#assembly), step 2).

## What is where

STL and STEP files are generated and not in the repository. The builds in
[Regenerating the files](#regenerating-the-files) write them to the paths below, and a release contains the STL files
to print.

| Path | Contents |
| --- | --- |
| `mechanical/stl/tray_back_body.stl`, `mechanical/stl/tray_front_body.stl` | Back half (driver end) and front half of the tray body, rails included. |
| `mechanical/dxf/` | Laser cutting drawings of the [acrylic divider sheets](#acrylic-divider-sheets): `divider_bevel_blank.dxf`, `divider_matt_band_6mm.dxf`, `divider_matt_band_10mm.dxf`. |
| `mechanical/stl/controller_tray_back_body.stl`, `mechanical/stl/controller_tray_middle_body.stl`, `mechanical/stl/controller_tray_front_body.stl` | The three pieces of the controller tray. |
| `mechanical/cad/controller_tray_piece.scad`, `mechanical/cad/controller_assembly.scad` | OpenSCAD sources of one piece of the controller tray and of the controller tray with its board and deck parts. |
| `mechanical/cad/tray_piece.scad` | OpenSCAD source of one printable piece. Parameter: `piece` (`"back"` or `"front"`). |
| `mechanical/cad/row_assembly.scad` | OpenSCAD model of the whole row in the box: tray, acrylic sheets, boards, chain connectors, screws, wires, cards, box and lid. |
| `mechanical/cad/lib/` | OpenSCAD modules the two files above use (tray, boards, small parts, box). |
| `mechanical/cad/dimensions.scad` | Every dimension the OpenSCAD files use. Generated from `lit_card_tray/constants.py`; do not edit by hand. |
| `CHANGELOG.md` | What changed in each release. It is packed into the release archive. |
| `mechanical/cad/fit_report.txt` | Generated fit report: every check with its measured value and limit, printed volumes and masses. |
| `pcb/led_board/` | KiCad project, Gerbers (`led_board_gerbers.zip`), `bom_jlcpcb.csv`, `cpl_jlcpcb.csv`, `fabrication_notes.txt`, `placement.json`, STEP and STL of the assembled board, ERC and DRC reports in `reports/`, pictures in `renders/`. |
| `pcb/driver_board/` | The same set of files for the driver board, plus `netlist.txt` and `test_points.csv` (every contact a test jig touches or must clear). The BOM and the placement file for the factory do not list J1 to J5 or the test points. |
| `pcb/controller_board/` | The same set of files for the controller board, plus `netlist.txt`, `test_points.csv` and `jig_pinout.md` (what each pin of the test jig touches). The BOM and the placement file do not list J2, J3, J4, J5 or the 12 test pads. |
| `pcb/test_jig/` | The test jig PCB: KiCad project, Gerbers (`test_jig_gerbers.zip`), `bom_digikey.csv` (the Digi-Key order), `fabrication_notes.md`, `jig_pinout.md` (the Pico pins and the multiplexer channels, for the test software), `netlist.txt`, `placement.json`, STEP and STL of the assembled board (the pogo pins are in the STL only: their model is VRML, which KiCad cannot put in a STEP file), ERC and DRC reports in `reports/`, pictures in `renders/`. |
| `mechanical/jig/` | The printed spacer of the test jig: `test_jig_spacer.stl`, its generated OpenSCAD source `test_jig_spacer.scad` and two pictures in `renders/`. |
| `mechanical/stl/insert_fit_coupon.stl`, `mechanical/cad/insert_fit_coupon.scad` | The fit coupon for the heat-set inserts and its generated OpenSCAD source. Two pictures of it are in `mechanical/renders/`. |
| `mechanical/stl/solder_jig.stl`, `mechanical/cad/solder_jig.scad` | The [solder jig for the chain connectors](#solder-jig-for-the-chain-connectors) and its generated OpenSCAD source. Three pictures of it are in `mechanical/renders/`. |
| `mechanical/stl/bevel_jig_*.stl`, `mechanical/cad/bevel_jig_parts.scad` | The five parts of the [bevel sanding jig](#bevel-sanding-jig), the words of its stop bars and their generated OpenSCAD source. Three pictures of it are in `mechanical/renders/`. |
| `pcb/lib/` | The KiCad symbol and footprint libraries the four boards use, and `lit_card_tray.3dshapes/`, the 3D model of the pogo pin that the test jig build writes from its dimensions. |
| `firmware/` | Firmware for the driver board and its tools, with its own [README](firmware/README.md). |
| `firmware/controller/` | Firmware for the controller board, with its own [README](firmware/controller/README.md). |
| `firmware/test_jig/` | MicroPython software for the Pico 2 W of the test jig and its PC tools (`jig.py`, `deploy.py`), with its own [README](firmware/test_jig/README.md). |
| `mechanical/renders/` | Pictures of the row, the printed pieces, the chain connectors and dimensioned sections. |
| `lit_card_tray/` | The Python package that generates all of the above (except the firmware) and packs the release archive. The DC resistance of the driver board's supply paths is computed in `lit_card_tray/pcb/resistance.py`. |
| `tests/` | Tests for the layout rules, the mechanical model, the board generators, the release packaging and the test jig software. |

## Design

All lengths are in millimetres. The **row frame** has X along the row from the inside face of the
box wall at the driver end (X = 0) to the far wall (X = 289), Y across the row with zero on the
centreline, and Z up from the box floor (Z = 0) to the underside of the lid (Z = 93.6). The
**back end** (also called the **driver end**) of the row is at X = 0; the **front end** is at
X = 289. Cards lean with their tops toward the back and their faces toward the front.

**Slot numbering.** The code, the fit report and the part names of the CAD model count the slots of
a row from 0 at the driver end to 23. The silkscreen of an LED board numbers its own twelve slots
1 to 12, starting at the end marked "TO DRIVER". This file uses the row numbering, **slots 0 to
23**, everywhere. The silkscreen number of board slot `i` is `i + 1`. Slots 0 to 11 are on LED
board A (the one at the driver end), slots 12 to 23 on LED board B.

Terms used below:

- **slot**: the space in which a pile of cards stands, between two acrylic sheets (slot 0: between the back block and
  the first sheet).
- **sheet** (**divider sheet**): a clear acrylic sheet that leans like the cards. Sheets are numbered 0 to 23. Sheet `j`
  stands over the three LEDs of position `j` and lights pile `j`, which is behind it (toward the driver end); the next
  pile leans on its front face. Sheet 23 stands in front of the last pile, against the front block.
- **groove**: the 3.5 wide recess in each side wall, and the slot through the floor, in which a sheet stands.
- **cavity**: the opening in the underside of the floor, under a sheet, that holds the LEDs and resistors.
- **rail**: the foot of the tray between the box floor (Z = 0) and the underside of the tray's
  floor (Z = 3.6). It is printed as part of the body. See [Underside](#underside).
- **deck**: the flat top of the back block or of the front block.
- **hollow**: the open space in the back block, behind slot 0, that the driver wires cross.
- **driver compartment**: the space at the back end that holds the driver board.
- **lug**: a block in the compartment that carries a driver-board screw.
- **wire window**: the opening in the compartment wall through which the eight wires pass.
- **chain connector**: one of the two connectors on the driver board, the socket J1 or the pin
  header J2, that join the driver boards of neighbouring rows.
- **connector notch**: the cut through a side wall of the compartment for the body and the pins of
  a chain connector.
- **solder relief**: the window through the compartment wall behind a row of connector holes, for
  the solder joints.
- **seam link**: a short solder link that joins the two LED boards.

### Row layout

| Item | Value |
| --- | --- |
| Box interior | 289 x 473 x 93.6 |
| Row pitch | 67.571 (473 / 7) |
| Tray | 288.4 long (X 0.3 to 288.7), 67.27 wide, 56.0 high above the box floor (rails and body) |
| Side walls | 3.4 thick. Clear width between them (the pocket) 60.47; a card is 59 wide, so 0.735 each side |
| Slots | 24, pitch 10.0 along the row. The LEDs and sheet 0 are at X = 51.0, those of slot 23 at X = 281.0 |
| Lean | 27 degrees from vertical |
| Slot thickness | 5.910 between sheet faces (and between the back block and the first sheet), measured across the cards (6.633 along the row) |
| Sheets | 3.0 thick (3.367 along the row), 63.0 wide, 57.2 long up the lean; their tips are at Z = 55.989, so 49.6 above the card seat |
| Slot capacity | Up to 19 unsleeved cards (5.91 / 0.3 mm). A pile of ten cards is 3.0 thick |
| Lid clearance, pile of ten | 4.771 (checked: at least 3.0) |
| Lid clearance, full slot of 19 cards | 3.545 (a measurement, not a check) |
| Lid clearance, most upright single card | 2.076, a measurement, not a check: the card leans 20.917 degrees when it rests with its foot on the ramp and its front face on the sheet in front of it |
| Back card of slot 0 to the box wall | 1.424 (checked: at least 1.0) |

Sleeved cards do not fit: the pocket is only 1.47 mm wider than a card. Lid clearances are the
nominal layout values; the fit report also lists the values measured on the drawn card piles (4.744
for a pile of ten, 0.027 lower because the drawn piles stand 0.02 mm away from the sheet and
the ramp).

The seat of each slot is a ramp at right angles to the sheets. It starts at Z = 6.385 at the foot
of the sheet (or block) behind the slot and rises to Z = 9.068 over the 5.91 mm of the slot. Cards lie flat against
the face behind them and do not slide forward.

![Tray seen from above](mechanical/renders/row_top_view.png)

*The tray from above without cards: the back deck (17.16), the 24 acrylic sheets in their grooves at a pitch of 10,
the front deck (30.68) and the tray width (67.27).*

![Longitudinal section of the row](mechanical/renders/section_longitudinal.png)

*Section of the whole row at Y = 0, in two strips, with its main dimensions: the back end with the
driver compartment, the hollow and the first slots, and the front end with the joint, the last
slots, the front block and the front deck.*

![Section through two slots](mechanical/renders/section_slot.png)

*Section through two neighbouring slots with their sheets: through the middle LED (Y = 0) and through an LED board
screw (Y = 20).*

### Back end

The back block fills the back end of the row up to slot 0. Its face toward the cards leans like them: it meets the seat
of slot 0 at X = 42.737 (Z = 6.385) and reaches the wall tops at X = 17.458. Its top is the **back deck** (X 0.3 to
17.458 at Z = 56.0); nothing under it can be seen from above. Under it, from the back:

- **Driver compartment** (X 0.3 to 9.95, |Y| up to 31.7, so the side walls are 1.935 thick there).
  It is open at the back face and at the underside above the foot blocks and the wire passage,
  closed above by a ceiling that rises at 45 degrees toward the back (Z = 44.95 at X = 9.95,
  Z = 54.6 at X = 0.3) so that it prints without support. The driver board stands in it with its
  components toward the box wall.
- **Four lugs** at the corners of the board, 1.5 mm proud of the compartment wall (X 8.45 to 9.95),
  with a horizontal insert hole each at |Y| = 27.7 and Z = 8.6 (lower pair) or Z = 41.6 (upper
  pair). Each lug reaches from its hole to the side wall and is 6.4 high around the hole. The two
  **lower lugs run down to the box floor** (Z 0 to 11.8) and stand in the foot blocks, so they
  carry part of the weight of the tray. The upper lugs (Z 38.4 to 44.8) have a 45 degree underside
  so that they print without support.
- **Two foot blocks** under the back end, one at each side: X 0.3 to 43.5 (the back end of the tray
  to the back face of the board rail), |Y| 10.5 to 33.635, Z 0 to 4.6. They stand on the box floor
  (and on the bed when the piece is printed). Between them, |Y| below 10.5, the **wire passage**
  stays open below the floor underside from the back end to the LED board compartment. Beside the
  driver compartment (X 0.3 to 9.95) the side rails are only as thick as the compartment side
  walls (|Y| 31.7 to 33.635), so the edges of the lowered board (|Y| 31.2) clear them; from X 9.95
  to the front end they are as before (|Y| 30.235 to 33.635). In the printed part all of this is one
  solid with the body.
- **Connector notches**: one through each side wall of the compartment, open toward the back, with
  its end wall at X = 7.15, a flat bottom at Z = 19.8 and a roof that is at Z = 36.4 at the end wall
  and rises at 45 degrees toward the back. The body and the pins of a chain connector lie in them.
  The pins of the pin header stand out of the side face of the tray, and so does the entry face of the socket (by 1.345).
- **Compartment wall** (X 9.95 to 11.55, 1.6 thick) between the compartment and the hollow.
- **Solder reliefs**: two windows through the compartment wall, one behind each row of connector
  holes, 3.0 wide across the row (half width 1.5) and Z 20.25 to 35.95. The solder joints of the
  chain connectors reach into them. They lie at Y 23.45 to 26.45 (socket) and Y -29.05 to -26.05 (pin
  header), 1.65 mm further along Y than in revision A. In revision A the relief of the pin header lay
  partly beside the hollow and was a pocket in the wall there; in revision B both reliefs lie inside
  the width of the hollow and open into it.
- **Wire window** in the compartment wall: |Y| up to 10.5 (21.0 wide), up to Z = 10.0, which is 6.4
  above the floor of the tray (Z 3.6). The gap in the wall rail continues it down to the box floor.
- **Hollow** behind slot 0: X 11.55 to 39.752 at the bottom, open toward the box floor, with a flat roof at Z = 54.0
  (2.0 thick; a printed bridge 3.94 long and 60.47 wide). Its front boundary is vertical up to the height of the card
  seat and then follows the back of the printed wall behind slot 0 (2.66 thick across the wall). The eight wires run
  along it.

The driver board is 62.4 x 40.0 x 1.6 mm. Its back face (the side the J4 wires enter from) rests on
the lugs at X = 8.45 and faces the tray; its component face is at X = 6.85 and faces the box wall.
Its bottom edge is at Z = 5.1, 0.5 above the foot blocks, and its top edge at Z = 45.1, 1.35 below
the ceiling at the board's back face; it has 0.5 mm free on each side. The fit report measures the
tallest part of the layout 5.100 from the tray's back plane (X = 0.3) and 5.400 from the box wall.
For the imported board model, whose tallest features are the chain connectors (2.555 above the
component face), the distances are 3.995 and 4.295.

Parts on the component face may be up to 6.0 mm tall (`DRIVER_FRONT_HEIGHT_LIMIT`), and the parts
envelope on that face is 6.025 deep; the back end of the tray still lies 0.525 beyond it. This
admits SMD electrolytic capacitors 5.4 mm tall (the common 4 x 5.4, 5 x 5.4 and 6.3 x 5.4 mm
cans) with their tolerance. Revision B of the driver board has no electrolytic capacitor; the
driver board build checks the limit.

The chain connectors lie on the component side, in the strips along the two side edges of the
board. The socket (J1) is at the left edge of the board as seen from the component side, which is
the +Y side of the row, and the pin header (J2) is at the right edge, the -Y side. The socket body
projects past the board edge by 3.78, and its open face stands 1.345 outside the side face of the tray (in
revision A it was 2.13 past the edge and 0.305 inside the face). The body of the pin header is 2.045 inside
the side face, and its pins stand 3.955 out of it (0.395 and 5.605 in revision A). The header body lies
in the driver compartment, inboard of the notch, 0.320 from the tray.

![Driver compartment seen from behind](mechanical/renders/driver_compartment.png)

*The driver compartment seen from behind without the box wall. Left: the board screwed to the lugs,
the socket (left) and the pin header (right) in the notches of the side walls, the socket face
and the header pins standing out of the side face. Right: the board removed, showing the lugs with their inserts (the
lower pair reaches the box floor, standing in the foot blocks), the wire window, the sloped ceiling, the two connector notches
and the two solder reliefs. In both, the two foot blocks at the bottom, with the wire passage between them.*

![Section through the back end](mechanical/renders/section_back_end.png)

*Top: section through a driver board screw and the socket of the chain connector at Y = 27.7: the
compartment, the lugs (the lower lug runs down to the box floor, in the foot block), the notch in the side wall
(dashed), the connector, the board and the screws. Bottom: section through the wire nearest the
centreline: the board, the wire window, the hollow and the gaps in the rails.*

![The chain connectors](mechanical/renders/chain_connectors.png)

*The chain connectors. Top: the back ends of three neighbouring rows at the row pitch (67.57), seen
from the box wall at the driver end, each driver board with its socket and pin header on the
component side. Bottom: the junction of two rows, with the pins of the header of one row reaching
through the notches of both side walls into the socket of the next row.*

![Section through the chain connectors](mechanical/renders/section_chain.png)

*Four sections of the junction of two rows, from top to bottom. First: a plan cut through pin 3 of
the pin header (the pins stand 3.96 out of the tray and 5.0 deep in the socket). Second: an enlarged
detail of the gap between the two trays (the face of the header body 2.045 inside the side face,
the socket face 1.345 outside, 1.001 between the two faces, 0.301 between the trays). Third: a cut
across the row at X 2.53 seen from the back: a side wall with its notch, the header body, six pins
at a pitch of 2.54, clearance 0.68 below the body. Fourth: a cut along the row at Y 24.95 through
the board, the room for the solder joints (2.0), the solder relief in the compartment wall and the
1.5 standoff.*

### Front end

There is no bin. The **front block** stands in front of the last sheet: solid across the pocket from the seat of the
last station (Z = 6.612 at its face) to 56.0, between the front face of the groove of sheet 23 (leaning like the
sheets) and the tray end at X = 288.7. Its top is a flat deck from X = 258.019 to 288.7. It exists because the
cards lean: the wedge in front of the last sheet would otherwise be an open space that is not part of
any slot, and the owner wanted the whole row length used and nothing open at the front. It is solid
in the model; a slicer fills it with sparse infill.

![Section through the front end](mechanical/renders/section_front_end.png)

*Section on the centreline at the front end: the last slots and sheets, the front block with its deck, the
front rail of the tray and the end of LED board B.*

### Underside

Seen from below (with the tray upside down), the body has:

- **24 cavities**, one per slot: X 4.0 long (centred on the LEDs), |Y| up to 29.2, Z 3.6 to 5.0
  (1.4 high). Each holds the three LEDs and three resistors of its slot. Above it an opening leads to the bottom edge
  of the sheet, which stands on a ledge of the floor (1.4 wide) and, at its two ends, on the ends of the side wall
  grooves. The floor between neighbouring cavities is 6.0 long.
- **Twelve insert holes** for the LED-board screws, vertical, 2.8 in diameter and 3.2 deep (Z 3.6 to
  6.8), in the floor between cavities at X = 56, 106, 156 (board A) and 176, 226, 276 (board B), at Y = +20 and -20.
  Each leaves 1.6 mm of plastic to the nearest cavity and about 0.5 mm under the seat ramp above it (the layout
  check, measured perpendicular to the ramp, and the check on the meshes, in any direction, both require 0.4).
- **The rails**, which are part of the body. There are five. They are 3.6 high (Z 0 to 3.6) and
  stand on the box floor. They are:
  - two **side rails** under the side walls over the whole length (X 0.3 to 288.7); beside the
    driver compartment (X 0.3 to 9.95) they are only as thick as the compartment side walls
    (|Y| 31.7 to 33.635), from X 9.95 to the front end |Y| 30.235 to 33.635;
  - a **wall rail** under the compartment wall (X 9.95 to 11.55) and a **board rail** (X 43.5 to
    45.1), the two **cross rails** that the driver wires cross. Each has a gap |Y| up to 10.5 over
    its full height;
  - a **front rail** at the front end (X 286.9 to 288.7).
- **Two foot blocks** under the back end, one at each side: X 0.3 to 43.5, |Y| 10.5 to 33.635,
  Z 0 to 4.6 (0.5 below the lower edge of the driver board). They stand on the box floor.

  The tray rests on the box floor on the rails, the foot blocks and the feet of the two lower lugs:
  the report measures 3837.5 mm2 of contact, the whole underside of the rails, the foot blocks and
  the lug feet.
- **The wire passage is open below the driver board.** Between the foot blocks (|Y| below 10.5),
  from the back end to the LED board compartment, there is no tray material below the floor
  underside. The fit report checks this.

Nothing lies under an LED board except the floor of the tray, so each board can be put in and taken
out straight from below. The LED boards lie between the rails, X 45.1 to 286.9: 1.0 mm clear of
each board end, 0.485 mm clear at each side. Board A occupies X 46.1 to 165.9 and board B
X 166.1 to 285.9 (0.2 between them), both with Z 2.0 to 3.6. Each board is screwed to the underside
of the tray with six M2 x 4 screws; with heads of 1.2 mm, as the owner measured them, the heads are 0.8 mm above the
box floor. A screw engages 2.4 mm of its 3.0 mm insert (the checks require 2.0), and its tip ends 0.8 mm before the end
of the hole. The solder joints under a board (at most 1.7 mm, measured) end 0.3 mm above the box floor. The foot
blocks, which lie under the driver board, are 0.5 mm below its lower edge.

![Row from below](mechanical/renders/row_underside.png)

*The row from below without the box (driver end on the left): the rails and foot blocks of the tray, both LED
boards with their screw heads, the seam links and the driver wires. Below: the back end from below
and behind, with the driver compartment, the wires through the hollow and the gaps in the rails to
the pads of LED board A, and the two chain connectors at the left (the pins of the pin header at
the top).*

![Cross sections](mechanical/renders/section_cross.png)

*Cross sections (planes of constant X): at a cavity (rail one solid with the side wall, LED board
between the rails), at an LED board screw, and in the driver compartment seen from behind (lugs dashed,
the lower pair down to the box floor, the foot blocks under the board with the open wire passage
between them, the connector notches dashed in the side walls).*

### Printed pieces and joints

The tray is designed as one shape and cut into two printed halves, each one body (rails included): two STL files, one
joint.

- **Cut**: between the grooves of sheets 11 and 12, parallel to them, through the middle of the solid side wall between
  the two grooves. At and below Z = 7.84 it is the vertical plane X = 165.593; above that it leans with the sheets
  (X = 141.055 at the top, Z = 56.0). The cut runs over the whole height, through the rails as well
  as the side walls. The **back half** holds sheets and slots 0 to 11 and the **front half** 12 to 23.
- **Keys**: a trapezoid key on the back half in each side wall (0.6 deep, 1.0 wide at the tip, 2.2
  wide at the base, flanks at 45 degrees, centred in the 3.4 mm wall) enters the front half. The
  key runs through the rail as well. The halves are 0.1 mm apart in the model, which is the glue
  gap; the smallest distance between them is 0.067 (at the key flanks).

| Piece | X extent | Z extent (row frame) | Solid volume |
| --- | --- | --- | --- |
| `tray_back_body` | 0.3 to 166.093 | 0 to 56.0 | 97.107 cm3 |
| `tray_front_body` | 141.055 to 288.7 | 0 to 56.0 | 118.750 cm3 |

![The two printed halves from above](mechanical/renders/tray_pieces_top.png)

*The two printed halves as they are printed, the back half standing on its rails and foot blocks and
the front half on its rails (the front half moved 30 mm along X): body with its rails. The acrylic sheets are not
printed.*

![The printed pieces from below](mechanical/renders/tray_pieces_underside.png)

*The halves from below (driver end on the left; the front half moved 30 mm along X): the rails, the
foot blocks, the lugs that reach the box floor and the cut through the rails. The two labels mark the floor between the rails, which is printed on
support. Below: the back end of the back half, the joint (key of the back half, socket of the front
half) and the front end of the front half.*

![The joint](mechanical/renders/joint_detail.png)

*The keyed joint. Top left: the halves 22 mm apart, seen from the side. Top right: from below and
outside, the cut and the keys run through the rail and the side wall in one plane. Bottom left: the
joint face of the front half seen from behind, with the sockets in both side walls. Bottom right:
the joint face of the back half seen from the front, with the keys in both side walls.*

![Sections of the joint](mechanical/renders/section_joint.png)

*Plan sections of the joint at the +Y side wall: below the card seat (Z = 5.0), above the seat
(Z = 22.0, where the cut leans back with the sheets) and through the rail (Z = 1.4). The keys and
the gap are the same in all three.*

![Exploded row](mechanical/renders/row_exploded.png)

*Every part kind separated: box, LED screws, LED boards, LED inserts, tray, acrylic sheets (drawn out of their grooves
along the lean), cards, lid and, pulled out toward the back, the driver board with its chain connectors and its screws
and inserts.*

### Height stack

Levels above the box floor, at a slot:

| Level | Z |
| --- | --- |
| Box floor | 0 |
| Underside of a solder joint under an LED board (1.7, measured) | 0.3 |
| Underside of an LED-board screw head (1.2, measured) | 0.8 |
| LED board underside | 2.0 |
| LED board top, rail top, body underside | 3.6 |
| Top of an LED (0.6 high) | 4.2 |
| Cavity roof | 5.0 |
| Bottom edge of a sheet (leaning), over the middle of the LEDs | 5.5 |
| Card seat at the back of a slot | 6.385 |
| Top of the insert holes | 6.8 |
| Top of the seat ramp (front of the slot) | 9.068 |
| Tip of a sheet | 55.989 |
| Top of the side walls and decks | 56.0 |
| Top of a pile of ten cards | 88.829 |
| Top of a full slot of 19 cards | 90.055 |
| Underside of the lid | 93.6 |

The bottom edge of a sheet is 1.3 mm above the top of its LEDs (at the middle of the LED). The LED bodies are at least
1.6 mm from the cavity wall along the row (the check requires 0.5).

### Lighting

Each slot has three white LEDs, each with its own 100 ohm resistor, in a cavity under one acrylic sheet. The three LEDs
sit at the centre of the slot width and 20.5 mm to either side. Their light enters the bottom edge of the sheet, travels
up inside it and leaves at the top, onto the front of the pile of cards behind the sheet
([Acrylic divider sheets](#acrylic-divider-sheets)). The printed tray is opaque. The white solder mask of the LED board
reflects light inside the cavities.

**How much light reaches the cards, and how much reaches the neighbouring slots, has not been measured.** The numbers
of this design are estimates until the owner has tested a row.

## Acrylic divider sheets

Each divider between two slots is a clear 3 mm acrylic sheet, laser cut, **63.0 wide and 57.2 long** when finished. It
slides from above into a groove in each side wall (3.5 wide and 1.5 deep, leaving 1.9 of the wall) and stands directly
over the three LEDs of one slot. A card tray takes 24 sheets, the six card trays 144; order spares. The last sheet
stands in front of the last pile, against the front block. The LED boards and the firmware are unchanged: LED position
`j` still belongs to pile `j`.

![The drawings of the divider sheets](mechanical/renders/divider_sheets.png)

*The three drawings and the side view of the bevelled top edge.*

### Drawings

`python -m lit_card_tray.dividers.build` writes them to `mechanical/dxf/` and draws the picture above. The release has
them in `laser/`.

| File | Size drawn | Use |
| --- | --- | --- |
| `divider_bevel_blank.dxf` | 63.0 x 58.2 | For the sanded bevel. The extra 1.0 at the top edge is removed by sanding. |
| `divider_matt_band_6mm.dxf` | 63.0 x 57.2 | Square top, with an area-engraved band 6 high on one face, from 1.0 below the top edge and 1.0 inside the side edges. |
| `divider_matt_band_10mm.dxf` | 63.0 x 57.2 | The same with a band 10 high. |

### Ordering

The files are AutoCAD 2007 DXF in millimetres, with the cut outline in blue on layer `CUT` and the engraving outline in
gray on layer `ENGRAVE_AREA`. Order them from Ponoko in 3 mm clear acrylic. At upload, assign cutting to the blue colour
and area engraving to the gray colour, and confirm in the online proof that the band is shown filled. The drawings are
not compensated for the width of the cut (Ponoko states about 0.2 mm for 3 mm acrylic), so the parts come out about
0.2 smaller, which the fit allows.

Two finishes of the top edge are being tried, and which is better is not known: order a few sheets of each and try them
in a tray before ordering 144. On 2026-12-29 the owner had ordered ten sheets of each of the three drawings in 3 mm
clear acrylic, due in about two weeks; they have not been received. The square-topped trial sheets stand about 1.4 above the wall tops (front top corner at
Z 57.35, wall tops at 56.0), which does not matter, because the underside of the lid is at Z 93.6, far above them.

### Finishing

Leave the bottom edge as cut. The **front face** is the face the next pile leans on; the **rear face** faces the lit
pile, toward the driver end.

- **Bevel:** sand a 30 degree bevel on the top edge. It slopes down from a tip at the rear face to the front face, which
  ends 5.2 lower. The tip is 57.2 above the bottom edge. Sand it with the [bevel sanding jig](#bevel-sanding-jig) and
  cover the bevel with reflective foil tape.
- **Matt band:** the top stays square, and the engraved band is on the front face. Cover the band and the top edge with
  reflective foil tape, so that the light scattered by the band leaves through the rear face onto the lit pile.

### Bevel sanding jig

A printed jig holds one sheet at a set angle to sandpaper on a flat plate and stops the cut at the finished length, so
that no bench sander is needed. **It has not been printed or used**; its dimensions and its spring were checked by
software only.

![The jig on the paper](mechanical/renders/bevel_jig.png)

![The parts of the jig](mechanical/renders/bevel_jig_exploded.png)

![Sections at 25, 30 and 45 degrees](mechanical/renders/bevel_jig_section.png)

**Print** five parts and the words of the two stop bars (`mechanical/stl/bevel_jig_*.stl`, `print/bevel_jig/` in a
release), each as exported. One of the two stop bars is fitted at a time.

| File | Part | Printed |
| --- | --- | --- |
| `bevel_jig_base.stl` | Two sides joined at the back, with four feet. | Upside down, as exported: the flat tops of the sides and the cross bar on the bed. No support. |
| `bevel_jig_carrier.stl` | The plate that the sheet lies against. | Back on the bed, no support. |
| `bevel_jig_stop_bar_coarse.stl`, `bevel_jig_stop_bar_fine.stl` | Depth stops, with a flat exposed face. | That face up, no support. |
| `bevel_jig_stop_bar_coarse_text.stl`, `bevel_jig_stop_bar_fine_text.stl` | The words COARSE and FINE, raised 0.6 from the face of their bar, capitals 5.5 high. | With their bar, in a second colour: see below. |
| `bevel_jig_spring_bar.stl` | Holds the sheet against the carrier. | Outer face on the bed, no support. Each screw seat is a ring 1.1 wide that the printer bridges over the 4.6 counterbore. |

**Second colour:** load each bar and its `_text` file together as **one object with two parts**, so that they keep their
common coordinates. Then either assign a second filament to the `_text` part, or, on a printer with one filament,
change filament after the last layer of the bar and before the first layer of the text: with 0.2 layers the bar ends with
the layer that tops out at 5.0, and the text is the three layers above it, up to 5.6 (put nothing taller than the bars on
that plate). The colour is only for reading the label: the bars work without the words.

**Hardware:** eight M2 heat-set inserts (3.0 mm long) and eight M2 x 4 mm screws. Press two inserts into each side face
of the carrier and four into its flat face. First screw the spring bar and one stop bar onto the flat face. Then put the
carrier between the two sides of the base with that face down, and fit two screws at the pivot and two at the wanted
angle. The stop bar can be changed later without taking anything apart. The spring bar screws are 3.5 from the inner
face of the sides: reaching them in the assembled jig needs a precision screwdriver with a thin shaft.

**Set the angle** (25, 30, 35, 40 or 45 degrees): each side of the base has the numbers engraved large behind the
arc-shaped recess, and a line joins each number to its hole. Remove the two screws in the recesses, loosen the two pivot
screws, tilt the carrier until the insert shows in the wanted hole, refit the screws, press the carrier down and tighten
all four. **Press it down**: the screws have 0.2 of play in their holes, and the jig is
designed for the carrier resting at the bottom of that play. A carrier tightened in the middle of it stands 0.2 higher,
and the sheets come out up to about 0.5 longer. That does no harm, because such a sheet only stands that much higher
against the wall tops.

**Sand:** lay wet-and-dry paper at least 100 mm wide on a flat plate and wet it. Slide a sheet in from the front, under
the spring bar, until it meets the stop bar. The face against the carrier becomes the rear face, the one with the tip.
Stroke until the front feet touch and the paper stops cutting. Sand all sheets with the COARSE bar and coarse paper
first, then all of them with the FINE bar and finer paper: the FINE bar holds each sheet 0.3 further out, so that the
finer paper removes another 0.13 to 0.21 and takes out the coarse scratches.

**Expected result:** with the carrier pressed down, the tip 57.2 from the bottom edge within about 0.4, and the angle
within about 1 degree. Both are estimates. The feet ride on the paper and wear slowly; wear of the rear feet changes the
angle only slightly, and the base can be reprinted.

The sizes come from the `BEVEL SANDING JIG` constants; `python -m lit_card_tray.bevel_jig.build` generates and checks the
files.

### Fitting

Remove any protective film. Slide each sheet down into its two grooves, bottom edge first, until it rests on the floor:
the bevel tip toward the driver end, or the matt band facing away from the driver end. A sheet slides out again along
the lean. In the model a finished sheet has 0.235 clearance at each end in its grooves, 0.5 in the groove width, and its
tip 0.011 below the wall tops.

## Electrical overview

```
 neighbour at +Y --[J1 socket]--+--[J2 pin header]-- neighbour at -Y   (5 V, SDA, SCL, GND)
                                |
          driver board (ATmega4808 + 4 x DRV8833)
                   |
        8 wires: L0, P0, L1, P1, L2, P2, L3, P3   (J4 on the driver board)
                   |
   LED board A (slots 0-11)  ==4 seam links==  LED board B (slots 12-23)
```

J1 and J2 are wired pin for pin in parallel, so the 5 V and the I2C bus run through the board from
the socket to the pin header. The chain is a bus: the supply and the controller can be connected at
either end of it.

### Charlieplexing

Each LED board has four lines, L0 to L3, and twelve slots. Each slot is one group of three LEDs in
parallel, each LED in series with its own 100 ohm resistor, connected between two lines: an anode
line and a cathode line. The twelve slots are the twelve ordered pairs of two different lines. To
light a slot, drive its anode line high, its cathode line low, and leave the other two lines
unconnected (high impedance).

For slot `i` of a board (0 to 11; silkscreen number `i + 1`), the anode line is `i // 3` and the
cathode line is entry `i % 3` of the three other lines in ascending order:

| Board slot | Silkscreen | Anode | Cathode | | Board slot | Silkscreen | Anode | Cathode |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | 1 | L0 | L1 | | 6 | 7 | L2 | L0 |
| 1 | 2 | L0 | L2 | | 7 | 8 | L2 | L1 |
| 2 | 3 | L0 | L3 | | 8 | 9 | L2 | L3 |
| 3 | 4 | L1 | L0 | | 9 | 10 | L3 | L0 |
| 4 | 5 | L1 | L2 | | 10 | 11 | L3 | L1 |
| 5 | 6 | L1 | L3 | | 11 | 12 | L3 | L2 |

### The link between the boards and the driver

- The first board (A) uses its own lines **L0 to L3**, which the driver board drives directly.
- The second board (B) is driven through board A. The driver board has four more lines, **P0 to
  P3**. They pass along board A on its back copper and reach board B through four seam links; on
  board B they arrive on the pads named L0 to L3 and are board B's own lines.
- The **eight pads at the back (driver) end** of an LED board are, from +Y to -Y across the
  board (in the row frame, 2.54 pitch, Y = +8.89 to -8.89): L0, P0, L1, P1, L2, P2, L3, P3.
- The **four pads at its front end** are P0 to P3 at the Y positions of the back-end pads L0 to L3
  (Y = +8.89, +3.81, -1.27, -6.35). Because the second board is not turned, pad P_k at the front
  end of board A faces pad L_k at the back end of board B across a 0.8 mm gap, and a seam link
  joins them. Each P line moves over by one pad pitch near the front end of the board to do this.
- On board B the P pads at the back end and the pads at the front end stay unused.

So driver line Lk drives board A, and driver line Pk drives board B. Row slot `n` from 12 to 23 is
slot `n - 12` of board B with the line names of the table above read as P0 to P3 on the driver.

### Driver board (revision B)

An ATmega4808 (U1) and four DRV8833 dual H-bridge drivers (U2 to U5). Only output 1 of each bridge
is used, which gives eight outputs that can drive high, drive low or float. The input pair of an
output is the "high" pin (drives the output to the driver supply VM) and the "low" pin (drives it
to ground); both low leaves the output floating.

| Line | Driver output | MCU pin, high side | MCU pin, low side |
|---|---|---|---|
| L0 | U4 AOUT1 | PA0 | PA1 |
| P0 | U4 BOUT1 | PA3 | PA2 |
| L1 | U5 AOUT1 | PA4 | PA5 |
| P1 | U5 BOUT1 | PA7 | PA6 |
| L2 | U3 AOUT1 | PD0 | PD1 |
| P2 | U3 BOUT1 | PD3 | PD2 |
| L3 | U2 AOUT1 | PD4 | PD5 |
| P3 | U2 BOUT1 | PD7 | PD6 |

(Each line also appears at hole J4.1 to J4.8 in the order L0, P0, L1, P1, L2, P2, L3, P3.)

| Microcontroller pin | Function |
| --- | --- |
| PC0 | nSLEEP of all four drivers |
| PC1 | nFAULT of all four drivers (pulled up to 3.3 V by R2) |
| PC2, PC3 | I2C SDA, SCL |
| PF0, PF1, PF2 | Address jumpers SJ1, SJ2, SJ3 (a closed jumper connects the pin to ground) |
| PF3, PF4 | Test pads TP1, TP2 on the back (debug signals of the firmware) |
| PF5 | Status LED D2 through R1 (high = on) |
| UPDI | Programming header holes J3 and pogo pads J5 (UPDI, GND, 3V3) |

R1 is 1 kohm and R2 is 10 kohm. PF6 (reset) is not connected.

**Decoupling of the microcontroller.** C4 (1 uF) is on the 5 V net at the input of the regulator U6, and C5 (1 uF) is on
the +3V3 net at its output. C7 (AVDD, U1 pin 18) and C6 (VDD, U1 pin 28) are 1 uF as well, the same part as C4 and C5 (LCSC C15849); in revision A
they were 100 nF (C14663). C7 sits beside pins 18 and 19 at board (37.5, 23.9), rotated 90 degrees (it was at (50.5, 27.0)),
and fixed front-layer tracks join C7 to pins 18 and 19 and C6 to pins 28 and 29. The reasons and the numbers are in
[Decoupling and supply impedance](#decoupling-and-supply-impedance).

**Chain connectors J1 and J2** are 1x6 right-angle connectors with a pitch of 2.54 mm, wired in
parallel pin for pin. J1 is a socket on the left edge and J2 a pin header on the right edge of the
board, as seen from the component side (see [Design decisions](#design-decisions-to-review), item
4). The pins of J1 and J2 are:

| Pin (1 is at the top) | Signal on both J1 and J2 |
| --- | --- |
| 1 | GND |
| 2 | VBUS, **5 V** |
| 3 | SDA (3.3 V logic) |
| 4 | SCL (3.3 V logic) |
| 5 | VBUS, **5 V** |
| 6 | GND |

**The power pins carry 5 V. Do not plug 3.3 V-only devices into this bus.** A series diode D1
lowers the supply of the drivers (VM) below the bus voltage, and a 3.3 V regulator (U6) supplies
the microcontroller from VBUS. SDA and SCL must be pulled up to 3.3 V, not to 5 V. The driver board
has no pull-ups assembled: R3 and R4 (4.7 kohm, to 3.3 V) are footprints that are not populated;
populate them on one driver board only, and only if nothing else on the bus supplies pull-ups.

**I2C address:** 0x20 plus the value of the closed solder jumpers SJ1, SJ2 and SJ3 on the back of
the board, labelled A0, A1 and A2 (values 1, 2 and 4). That gives 0x20 to 0x27. The firmware in
`firmware/` reads the jumpers; see `firmware/README.md`.

**SJ4** (back of the board, labelled VM BYPASS) joins VBUS to VM, bypassing D1. It is open as
delivered. Leave it open on a 5 V bus. The reason: charlieplexed LEDs that are not lit can see the
whole supply voltage in the reverse direction, and VM bypassing D1 raises it by the diode drop.
Check the reverse rating of the LED in its data sheet before closing it.

**Current.** Each lit LED draws about (VM - V_F) / 100 ohm, where V_F is the forward voltage of the
LED and VM is the bus voltage less the drop of D1. Neither value is recorded in this folder (they
come from the data sheets of C2290 and C64898). When a board lights the three slots that share one
anode line, nine LEDs conduct together.

**Power through the chain (estimates, not measurements).** The 5 V of a row passes through each
board from J1 to J2 in the copper pour on the front layer; ground passes through the pour on the back
layer.

- From a resistor-grid calculation on the copper of the board at 1 oz (`lit_card_tray/pcb/resistance.py`, run by the board
  build, which writes `pcb/driver_board/reports/supply_resistance.txt`): 8.06 milliohm per board for 5 V (J1 pins 2 and 5 to J2
  pins 2 and 5) and 3.94 milliohm for ground (J1 pins 1 and 6 to J2 pins 1 and 6). Two connector pins carry each rail.
  The same code gives 12.26 milliohm for 5 V and 3.67 milliohm for ground on revision A (earlier versions of this text
  gave about 12 and about 3.5 from a coarser hand calculation). The 5 V figure is a third lower in revision B because
  the front pour now passes J2 and joins all four 5 V pads; the ground figure is 7 % higher because the reroute changed
  the back pour. In revision A the upper 5 V pin of J2
  was joined to the rest of the 5 V only through one 0.4 mm back track and a via; in revision B one front pour piece
  joins all four 5 V pads (see [Chain connector pads](#driver-board-revision-b-1)).
- An example of the largest load the hardware allows, with values that are assumptions and not from
  data sheets: a 5.0 V bus, 0.35 V across D1 and V_F of 3.0 V give about 16 mA per LED, about
  0.15 A per LED board when it lights nine LEDs and about 0.3 A per row with both boards doing so.
  For the six rows that carry a driver board (the seventh row holds the controller) that is about
  1.8 A, and the first board of a chain fed at one end passes up to 1.8 A. The 5 V at the last row
  is then lower by 0.04 to 0.05 V in the boards (15 to 21 x 0.3 A x 0.0081 ohm, depending on where
  along its pass-through each board takes its own supply; revision A: 0.06 to 0.08 V), and the ground of the last
  row is higher by a further 0.02 V (15 to 21 x 0.3 A x 0.0039 ohm), plus the contact resistance of the six
  mated connections (unknown; 10 to 20 milliohm per rail and junction would add 0.1 to 0.25 V for
  the 5 V and the ground pins together). Feeding the chain in the middle halves the largest
  current and cuts the drop in the boards to a third or less. The controller board is designed for 1.5 A continuous
  (0.25 A for each driver board), which is less than this example (see [The controller board](#the-controller-board)).
- The firmware in `firmware/` lights one slot of a row at a time (three LEDs). With the values of
  the example that is about 0.05 A per row and 0.3 A for six rows, plus the supply current of the
  chips, and the drops are a sixth of the figures above.

J3 (UPDI programming holes) is three plated holes for a 1x3 vertical pin header, on the component
face, not assembled. The labels on the front read UPDI, GND, 3V3 from left to right; seen from the
back they read 3V3, GND, UPDI. J5 is three bare round pads of 2.0 mm on the back, for the
pogo pins of a programming jig, also not assembled. They carry the same nets as J3, UPDI, GND and
3V3 from left to right as seen from the front, and each name is printed below its pad on the back.
With the board mounted only J3 can be reached, from the component face.

#### Test contacts on the back

Every test point is a round bare copper pad of 1.5 mm on the back (copper and mask opening, no paste),
not assembled; J5 is three pads of 2.0 mm. Positions are in the board frame seen from the front
(origin at the lower-left corner, y up); seen from the back, x is 62.4 - x. `pcb/driver_board/test_points.csv`
lists the same contacts, computed from the built board.

| Reference | Net | Printed name | x (mm) | y (mm) | Use |
| --- | --- | --- | --- | --- | --- |
| TP1 | PF3 | PF3 | 55.4 | 28 | firmware timing output (toggles at the start of every frame: a 30 Hz square wave at 60 frames per second) |
| TP2 | PF4 | PF4 | 55.4 | 31.5 | firmware timing output (interrupt handler) |
| TP3 | VBUS | 5V | 12.6 | 26.9 | 5 V supply input of the board |
| TP4 | GND | GND | 12.6 | 29.5 | ground |
| TP5 | SDA | SDA | 12.6 | 24.3 | I2C data (needs a pull-up in the jig) |
| TP6 | SCL | SCL | 12.6 | 21.7 | I2C clock (needs a pull-up in the jig) |
| TP7 | STATUS | STATUS | 44.6 | 37.2 | status LED drive (PF5) |
| TP8 | NSLEEP | NSLEEP | 21.05 | 12.6 | nSLEEP of all four drivers |
| TP9 | NFAULT | NFAULT | 45.4 | 12.6 | nFAULT of all four drivers |
| TP10 | VM | VM | 31.05 | 12.6 | driver supply after D1 |
| TP11 | ADDR0 | (row label A0 to A2) | 48.4 | 22 | address jumper line A0 (PF0) |
| TP12 | ADDR1 | (row label A0 to A2) | 48.4 | 25 | address jumper line A1 (PF1) |
| TP13 | ADDR2 | (row label A0 to A2) | 48.4 | 28 | address jumper line A2 (PF2) |
| TP14 | VINT_U4 | VINT | 14.3 | 12.6 | internal supply of U4 |
| TP15 | VCP_U4 | VCP | 16.9 | 12.6 | charge pump of U4 |
| TP16 | VINT_U5 | VINT | 25.2 | 12.6 | internal supply of U5 |
| TP17 | VCP_U5 | VCP | 27.8 | 12.6 | charge pump of U5 |
| TP18 | VINT_U3 | VINT | 37.1 | 12.6 | internal supply of U3 |
| TP19 | VCP_U3 | VCP | 39.7 | 12.6 | charge pump of U3 |
| TP20 | VINT_U2 | VINT | 51.1 | 12.6 | internal supply of U2 |
| TP21 | VCP_U2 | VCP | 53.7 | 12.6 | charge pump of U2 |
| TP22 | L0 | L0 | 10.9 | 9.2 | output L0 (measure here, not at the J4 hole) |
| TP23 | P0 | P0 | 19.3 | 9.2 | output P0 (measure here, not at the J4 hole) |
| TP24 | L1 | L1 | 22.8 | 9.2 | output L1 (measure here, not at the J4 hole) |
| TP25 | P1 | P1 | 30.2 | 9.2 | output P1 (measure here, not at the J4 hole) |
| TP26 | L2 | L2 | 34.7 | 9.2 | output L2 (measure here, not at the J4 hole) |
| TP27 | P2 | P2 | 42.6 | 9.2 | output P2 (measure here, not at the J4 hole) |
| TP28 | L3 | L3 | 48.2 | 9.2 | output L3 (measure here, not at the J4 hole) |
| TP29 | P3 | P3 | 57 | 9.2 | output P3 (measure here, not at the J4 hole) |
| J5.1 | UPDI | UPDI | 47.2 | 37.2 | UPDI programming line |
| J5.2 | GND | GND | 49.74 | 37.2 | ground |
| J5.3 | +3V3 | 3V3 | 52.28 | 37.2 | output of the 3.3 V regulator U6; UPDI reference |

A test point has its name printed beside it on the back, or below it (above it for NSLEEP, NFAULT and VM).
TP11 to TP13 sit in the row of the address jumpers and take the names A0 to A2 printed left of SJ1 to SJ3.
The pairs VINT and VCP lie behind their driver (U4, U5, U3, U2 from the left) and are told apart by position.

#### What the board offers a test jig

The jig made for it is described in [Test jig](#test-jig). These are the properties of the board that a jig relies on:

- **Alignment:** the four mounting holes (2.6 mm) at (3.5, 3.5), (58.9, 3.5), (3.5, 36.5) and (58.9, 36.5). Align the jig on them.
  In `test_points.csv`, x and y are as seen from the front. A plate under a board that lies back-down on the pins has its pins at
  (x, y) as seen from above. A plate above a board that lies back-up has its pins at (`x_from_back`, y) as seen from above;
  `x_from_back` is also the x of the back renders.
- **Contacts:** 32 contacts at 2.54 mm or more from each other are pogo-pin positions (TP1 to TP29 and the three pads of J5); a jig with
  100-mil pins fits. Every contact is at least 3.5 mm from the centre of every J1, J2, J3, J4 and mounting hole, and the lowest are at
  y = 9.2. The plate needs reliefs for the tails and solder joints of J1 and J2 (back face), for the holes of J3 (a header may be fitted),
  and for the J4 holes and the wires along the bottom edge. The jig can therefore be used with the connectors and the wires fitted.
- **Power:** put 5 V on TP3 (VBUS) and ground on TP4. The 3.3 V regulator then supplies the board: J5 pad 3 is its output and the UPDI reference
  of the programmer, and J5 pad 1 is the UPDI line.
- **I2C:** R3 and R4 (the pull-ups) are not fitted, so the jig must pull SDA (TP5) and SCL (TP6) up to 3.3 V and can talk to the board at
  0x20 plus the address.
- **Drivers:** NSLEEP (TP8) and NFAULT (TP9) show whether the drivers are awake and faulted; VM (TP10) is their supply; VINT and VCP of each driver
  (TP14 to TP21) show that its internal supply and charge pump work. The eight outputs are measured on TP22 to TP29, not on the J4 holes.
- **Order:** program through J5 first (UPDI, GND, 3V3), then test. The J5 pads are on the back, so this is possible only before the board is
  mounted; with it mounted, program through J3.

## The boards

Every board carries the name and email address of the author, the date of the design and the open source hardware logo on its
silkscreen: the LED board and the test jig on the back, the driver board on the front (its back carries the repository address,
`github.com/bmboucher/lit-card-tray`, instead). The texts are `AUTHOR_NAME`, `AUTHOR_EMAIL` and `BOARD_DATE` in `lit_card_tray/constants.py`; if you make a
changed version of the boards, put your own there.

### LED board, revision A

![LED board from the LED side](pcb/led_board/renders/front_copper_silk.png)

*Front (LED) face: copper, silkscreen, twelve slots of three LEDs and resistors, six mounting
holes. The end marked TO DRIVER is at the left.*

![LED board back](pcb/led_board/renders/back_copper.png)

*Back face seen from behind (mirrored, so the text reads): the four charlieplex lines, the pad names,
the slot numbers 1 to 12, the six holes, TO DRIVER at the right.*

- Outline 119.8 x 59.5 mm, 1.6 mm thick (as ordered), 0.5 mm corner radius, white solder mask,
  black silkscreen ("rev A").
- 36 LEDs (LCSC C2290, KENTO KT-0603W) and 36 resistors (C22775, 100 ohm), all on the LED face,
  and no other part. The LED side faces the tray.
- **Six mounting holes**, not plated, 2.6 mm: at x = 9.9, 59.9, 109.9 from the back (driver)
  edge, at 20 mm from the centreline on each side. No copper within 2.5 mm of a hole centre on the
  back (screw head) and within 1.6 mm on the front.
- **Connection pads on the back** (the face toward the box floor, reachable from below when the
  tray is upside down): 1.9 wide and 2.0 long, 0.3 from the board edge, 2.54 pitch. Eight at the
  TO DRIVER end, four at the TO FRONT end. They are bare copper, with no paste, and are soldered by
  hand. The pad names are printed beside them.
- Two boards are ordered per row. They are identical and both lie the same way round.

![Pads at the TO DRIVER end](pcb/led_board/renders/crop_back_end_pads.png)

*Back face, TO DRIVER end: the eight pads L0, P0, L1, P1, L2, P2, L3, P3 and the first slots.*

![Pads at the TO FRONT end](pcb/led_board/renders/crop_front_end_pads.png)

*Back face, TO FRONT end: the four pads P0 to P3, each fed by a line that steps one pad pitch
sideways at 45 degrees.*

![The boards as exported from KiCad, in place](mechanical/renders/detailed_boards.png)

*The imported board models in place: both LED boards between the rails, seen from below, the back
end from below and behind, and the driver board in its compartment from behind, with the socket
and the pin header of the board model.*

### Driver board, revision B

![Driver board, component face](pcb/driver_board/renders/render_3d_top.png)

*Component face (front): U1 microcontroller, U2 to U5 drivers, the socket J1 on the left edge and
the pin header J2 on the right edge, with the pin names GND, 5V, SDA, SCL, 5V, GND beside the holes
of both (the name of J2 pin 6, GND, is printed below the end of the row, because C16 occupies the place beside the pin), the UPDI holes J3 and the silkscreen "J1 SOCKET" and "J2 PIN HEADER". The title "DRIVER" with "rev B" below it is at the top left. The three author lines (name, date, email address) are between J1 and the microcontroller, and the open source hardware logo, 6 mm high, is between the microcontroller and J2. The front pour (5 V) reaches the bottom edge.
The socket body hangs over the left edge and the pins of the header point past the right edge.*

![Driver board, back](pcb/driver_board/renders/render_3d_bottom.png)

*Back face (seen from the back, so left and right are swapped): the two rows of solder joints of the
chain connectors, the eight link holes J4 on the lower edge (L0 at the right), the address jumpers
A0 to A2, the VM bypass jumper, the 29 test pads and the three pogo pads J5 with their names, the UPDI holes J3 (3V3, GND, UPDI) and the
note that this face faces the tray.*

![Connector J1 on the front silkscreen](pcb/driver_board/renders/crop_front_j1.png)

*Front face, the holes of the socket J1: pad 1 (GND) is square, then 5V, SDA, SCL, 5V, GND, with
the label "J1 SOCKET".*

![Connector J2 on the front silkscreen](pcb/driver_board/renders/crop_front_j2.png)

*Front face, the holes of the pin header J2: GND (square), 5V, SDA, SCL, 5V, GND, with the label
"J2 PIN HEADER". The name of pin 6 is centred on the row of holes, 2.05 mm beyond the pin (board x 58.75, y 14.6), clear of C16. The outlines of the stock connector footprints are not printed.*

![Pogo pads J5 and the STATUS pad on the back](pcb/driver_board/renders/crop_back_j5.png)

*Back face (seen from the back), the three pogo pads J5 (3V3, GND, UPDI from the left) and TP7 (STATUS), with their names printed below
them, and PF4 (TP2).*

![Driver row on the back](pcb/driver_board/renders/crop_back_driver_row.png)

*Back face, the driver row: the VINT and VCP pairs behind each driver, NSLEEP, NFAULT and VM above their pads, and the output pads
P3 to L0 below them (the mounting holes and the J4 holes are at the lower edge).*

![Test pads at the J1 side on the back](pcb/driver_board/renders/crop_back_j1_side.png)

*Back face, the column of test pads at the side of J1: GND, 5V, SDA and SCL (TP4, TP3, TP5, TP6).*

![Link holes on the back](pcb/driver_board/renders/crop_back_link_pads.png)

*Back face, the eight plated link holes J4 with their names P3 to L0 (seen from the back).*

- Outline 62.4 x 40.0 mm, 1.6 mm thick, green solder mask, white silkscreen ("DRIVER", "rev B"; the repository address is printed on the back). The front pour (5 V) reaches 0.3 mm from the bottom edge; the back pour (ground) stops at 4.5 mm.
- All 29 assembled parts are on the front (component) face, which faces the box wall once the board
  is mounted. J1, J2 and J3 are on the same face and are not assembled; J1 and J2 are fitted by
  hand.
- **Four mounting holes**, not plated, 2.6 mm, at (x, y) = (3.5, 3.5), (58.9, 3.5), (3.5, 36.5),
  (58.9, 36.5) measured from the lower-left corner, y from the J4 edge. No copper
  within 2.5 mm of a hole centre on the front and within 0.5 mm of the hole wall on the back.
- **J4** (eight plated holes, 1.0 mm drill, round pads of 1.7 mm on both faces, mask open on both
  faces, no paste, pitch 2.54 mm, centres 1.55 mm above the bottom edge) and the jumpers SJ1 to SJ4, the pogo pads J5
  and the 29 test pads TP1 to TP29 are on the back. The wires enter the J4 holes from the back face and
  are soldered on the component face. J4 holes, by increasing board x: L0, P0, L1, P1, L2, P2, L3,
  P3. In the row, the board is mounted so that J4 is at the bottom, facing the wire window, at the
  same Y as the pads of LED board A.
- **J3** (three plated holes for a 1x3 vertical pin header, not assembled) is on the front
  (component) face; its holes go through the board. **J5** (three round bare copper pads of 2.0 mm,
  pitch 2.54 mm, on the back copper and mask only, no hole, no paste, not assembled) is on the
  back face. Pad 1 of J5 is at board (x, y) = (47.2, 37.2) and the pads are at x = 47.2, 49.74 and
  52.28 (as seen from the front). Both carry UPDI, GND and 3V3 from left to right as seen from the front.
- **J1** (socket) has its holes at board x = 6.25 and **J2** (pin header) at board x = 58.75 (7.9 and 60.4 in
  revision A; both rows moved 1.65 mm toward lower x). The row of J2 leaves a strip of 1.0 mm between its pads and the
  1.5 mm edge keep-out (60.9 - (58.75 + 0.85 + 0.3)), so that the front 5 V pour and the back ground pour pass the
  connector. Only the front strip is protected during routing: the router keeps tracks and vias out of it on the front
  layer (`router_input._supply_strip_keepouts`) and allows the pour, and nothing keeps tracks or vias out of the strip on
  the back. The build confirms the result on the routed board: `check_chain_supply_pour_pieces` requires that J1.2, J1.5,
  J2.2 and J2.5 touch one and the same piece of the front 5 V pour and that J1.1, J1.6, J2.1 and J2.6 touch one and the
  same piece of the back ground pour (the round outline of each pad counts, so a ring of pour without spokes does not
  touch it), and the ground rail limit of the resistance check also fails if the back pour is cut. In revision A the upper
  5 V pin of J2 (J2.2) was joined to the rest of the 5 V only through one 0.4 mm back track and a via. Pads 1
  to 6 of both are at board y = 29.35, 26.81, 24.27, 21.73, 19.19, 16.65 (nets GND, VBUS, SDA,
  SCL, VBUS, GND). Each pad is 1.7 mm in diameter with a 1.0 mm hole, plated through, and pad 1 is
  square. The through-hole pads are also on the back, where the connectors are soldered.

#### Decoupling and supply impedance

The placement of the capacitors on revision A of the driver board was checked with an impedance calculation on the routed
copper. Revision B was laid out from its findings and checked the same way.

**Method.** The routed copper was modelled as a 3-D network of current filaments, and their partial inductances were
computed (the PEEC method). The model covers the tracks, the vias, the pads and the back ground pour, on a 0.4 mm grid.
The network was reduced to the loop between each capacitor and the supply pins it serves. From that, the impedance
|Z| at the supply pins of each IC was computed from 10 kHz to 1 GHz. Each capacitor is a derated capacitance in series
with its resistance and inductance; the 5 V supply and the 3.3 V regulator have simple models. The calculation agrees
with textbook formulas (Grover's straight bar within 0.2 %, a square loop within 0.3 %) and with an independent
image-method calculation on the same geometry within 1.4 %. It is a one-off calculation, not one of the checks that the
build runs. The impedance figures come from a PEEC model run outside this repository; the tool is not included, so they
cannot be reproduced from the repository alone.

**Targets.** The |Z| that keeps the supply ripple to 5 % of the rail:

- DRV8833 motor supply VM: the outputs switch in 160 to 180 ns, so frequencies up to about 2 MHz matter, and a driver
  switches at most 150 mA. Target about 1.5 ohm.
- ATmega4808, 3.3 V: the I/O edges take a few ns, so frequencies up to about 100 MHz matter, and the current steps are
  20 to 50 mA. Target about 3.3 ohm.

**Revision A.**

- Drivers: the loop from each driver's 100 nF VM capacitor (C8 to C11) to its VM and GND pins is 4.25 to 8.44 nH. The VINT
  loops are 4.15 to 8.60 nH and the VCP loops 2.75 to 2.76 nH. |Z| at the VM pins stays at or below 0.42 ohm up to 2 MHz.
  The datasheet asks for 10 uF per driver; the two shared 10 uF capacitors C2 and C3 are enough for this load.
- Microcontroller VDD (pin 28): C6 is 3.35 nH away, and |Z| is 2.3 ohm at 100 MHz, within the target.
- Microcontroller AVDD (pin 18): C7 was 15.5 mm away in a straight line (from its centre at (50.5, 27.0) to the pin) and
  about 29 mm away along the +3V3 tracks, with a loop of 49 nH. The nearest working capacitor was C6, 23
  nH away through the 3.3 V tracks. |Z| was 1.2 ohm at 10 MHz, 4.0 ohm at 30 MHz and 13.6 ohm at 100 MHz: over the
  target above about 25 MHz. AVDD also supplies PD0 to PD7, which drive U2 and U3, and the firmware's scan writes all of
  PORTD at once.

**Revision B.** C7 sits beside pins 18 and 19. Fixed tracks on the front layer join C7 to pins 18 and 19, and C6 to pins
28 and 29, so neither loop passes through a via. C6 and C7 are 1 uF instead of 100 nF. With C7 beside AVDD, a 100 nF C7
worked against the path to C6 and C5, which is about 31 nH through the +3V3 tracks and the ground pour; that gave an
anti-resonance of 7.1 ohm at 2.6 MHz at AVDD, over the target of 3.3 ohm. With both capacitors at 1 uF there is no
anti-resonance: from 0.1 to 100 MHz the largest |Z| is 1.35 ohm at AVDD and 1.33 ohm at VDD, both at the low end of the
band, where the model of the regulator and the total capacitance set the value. In revision A the largest |Z| at AVDD was
13.6 ohm, at 100 MHz.

Microcontroller (loops in nH; |Z| in ohm; revision A, then revision B):

| Supply pins | Capacitor | Loop A | Loop B | 10 MHz | 30 MHz | 100 MHz | Largest, 0.1 to 100 MHz |
| --- | --- | --- | --- | --- | --- | --- | --- |
| AVDD (18, 19) | C7 | 49.08 | 0.64 | 1.23 to 0.056 | 4.04 to 0.208 | 13.6 to 0.707 | 13.6 (at 100 MHz) to 1.35 (at 0.1 MHz) |
| VDD (28, 29) | C6 | 3.35 | 1.19 | 0.077 to 0.089 | 0.65 to 0.307 | 2.29 to 1.04 | 3.10 (at 0.15 MHz) to 1.33 (at 0.1 MHz) |
| Regulator output U6 | C5 | 2.82 | 2.82 | 0.168 to 0.167 | 0.545 to 0.533 | 1.83 to 1.79 | 3.08 (at 0.15 MHz) to 1.79 (at 100 MHz) |

The loops of the other capacitors to the MCU supply pins (revision A to revision B): C7 to VDD 44.9 to 32.3, C5 to VDD 14.6
to 13.2, C6 to AVDD 23.0 to 31.2 and C5 to AVDD 34.3 to 41.1 nH. The C6 to AVDD loop is longer in revision B, and the
local C7 now serves AVDD.

Drivers (VM pins). The VM loops of the local capacitors C8 to C11 are equal or lower in revision B:

| Driver | Capacitor | Loop A (nH) | Loop B (nH) | 1 MHz | 2 MHz | 10 MHz | 30 MHz | 100 MHz |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| U2 | C8 | 4.25 | 4.23 | 0.024 to 0.023 | 0.089 to 0.089 | 0.134 to 0.132 | 0.757 to 0.752 | 2.61 to 2.60 |
| U3 | C9 | 8.44 | 7.07 | 0.037 to 0.030 | 0.115 to 0.084 | 0.300 to 0.259 | 1.04 to 0.967 | 3.51 to 3.27 |
| U4 | C10 | 5.92 | 5.21 | 0.136 to 0.086 | 0.416 to 0.261 | 0.205 to 0.182 | 0.954 to 0.839 | 3.29 to 2.89 |
| U5 | C11 | 6.96 | 5.32 | 0.088 to 0.036 | 0.267 to 0.119 | 0.251 to 0.181 | 0.974 to 0.739 | 3.32 to 2.52 |

Every |Z| at a VM pin is equal or lower in revision B, and at 2 MHz the largest is 0.261 ohm, against the target of 1.5 ohm.
The loops of the shared capacitors C2 and C3 to the VM pins also change with the placement: the C2 loops fall (U2 50.4 to 28.1,
U3 38.4 to 16.3, U4 30.7 to 16.8, U5 29.9 to 9.2 nH) and the C3 loops are lower, except U5
to C3, which rises by 0.14 nH (23.95 to 24.09). The VINT loops of the drivers are equal or lower (4.12 to 8.07 nH) and the VCP
loops are unchanged (2.75 to 2.76 nH).

**Limits.** The capacitor values are typical derated figures, not taken from the parts' datasheets. The package
inductance of the ICs and their on-chip capacitance are left out. Copper resistance is ignored at high frequency, which
overstates the resonance peaks a little. Where the current enters a pad shifts the short loops by about 0.5 to 1 nH. The
supply models set |Z| below about 200 kHz, including a peak near 150 kHz on the 3.3 V rail; that peak comes from the XC6206
regulator and the total capacitance, not from the placement. With the larger C6 and C7 the peak falls from about 3.1
ohm to about 1.3 ohm.

**DC resistance.** The build also computes the DC resistance of the two supply rails through the board and of the
decoupling paths of the four drivers, and fails if a path exceeds its limit (`check_supply_resistance`;
report `pcb/driver_board/reports/supply_resistance.txt`, kept in the repository and not packed into the release archive).
Method: a resistor grid over the copper of one net of the saved board, in cells of 0.1 mm, with 1 oz copper (0.035 mm,
1.72e-8 ohm m, about 0.491 milliohm per square). A cell is copper when its centre lies inside the copper, and each pad has
its true outline. Front and back copper are joined through the plated walls of the vias and holes (20 um plating, an
assumption), and each pad is one potential. Grid error: wide copper is within a few percent, but a 0.25 mm track (the VINT
and VCP supply tracks) reads 20 % low to 80 % high of its true resistance, depending on how it lies on the grid (a straight
track -17 % to +25 %, one at 45 degrees +17 % to +76 %); the tests keep the error inside that band. Results in milliohm, for
revision A (the same code run on the HEAD board), revision B and the limit; per-driver values are in the order U4, U5, U3, U2, and a single value means
all four are equal:

| Path | Revision A | Revision B | Limit |
| --- | --- | --- | --- |
| 5 V rail, J1 pins 2 and 5 to J2 pins 2 and 5 | 12.26 | 8.06 | 10.5 |
| Ground rail, J1 pins 1 and 6 to J2 pins 1 and 6 | 3.67 | 3.94 | 5.0 |
| VM pin (12) to the VM capacitor (C8 to C11) | 2.22 | 2.22 | 4.5 |
| Ground pins (13 and exposed pad) to the ground pad of the VM capacitor | 5.71, 6.55, 6.70, 5.48 | 5.64, 7.08, 4.84, 5.49 | 13.5 |
| VINT pin (14) to the VINT capacitor (C12 to C15) | 4.26, 4.79, 4.79, 4.79 | 4.26, 4.79, 5.29, 4.79 | 10.0 |
| Ground pins to the ground pad of the VINT capacitor | 3.70, 8.72, 4.69, 3.47 | 3.63, 5.07, 7.06, 3.48 | 17.5 |
| VCP pin (11) to the charge pump capacitor (C16 to C19) | 4.92 | 4.92 | 10.0 |
| VM pin to the VM pad of the charge pump capacitor | 5.25 | 5.25 | 10.5 |

Some driver ground paths are higher in revision B and some lower: the largest ground path to a VM capacitor is 7.08 (U5;
6.70 at U3 in revision A) and the largest to a VINT capacitor is 7.06 (U3; 8.72 at U5 in revision A). The limit rule: each
rail gets 1.25 times its revision B value, rounded up to the next 0.5 milliohm; each kind of per-driver path gets 2 times
the largest revision A value of the four drivers, rounded up to the next 0.5 milliohm. The reason: the rails were
redesigned in revision B (the front 5 V pour now passes J2), so only revision B values describe them; the driver paths
are the decoupling loops that the impedance study found adequate on revision A. The limits allow for the grid error and
for changes of routing, so the check catches a cut pour or a detour and not small differences between routings. An intermediate reroute during this
revision raised the ground path of U5 from about 7 to 36 milliohm without any DRC finding; that routing was not kept, and
the check was added because of it. The paths and limits are in `lit_card_tray/pcb/driver_board/supply.py`. The paths of the
microcontroller are fixed tracks (`fixed_tracks.py`) and are not part of this check.

### Solder jig for the chain connectors

A printed fixture for soldering J1 and J2 by hand (`mechanical/stl/solder_jig.stl`). It holds two driver boards
component side down, back face up, one row pitch (67.57) apart, which is how they lie in two neighbouring trays. The
controller board has the same outline and mounting holes and fits it too. The jig has not been printed or used.

![The solder jig](mechanical/renders/solder_jig.png)

*The jig: eight posts and the two pedestals for the sockets.*

![The solder jig with two boards](mechanical/renders/solder_jig_in_use.png)

*With two boards screwed down. Of the boards only the outline, the mounting holes and the chain connectors are drawn.*

![Cut through the junction](mechanical/renders/solder_jig_junction.png)

*Cut through the front contact at the junction of the two boards: the socket of the left board lies on its pedestal and
holds the pin header of the right board.*

| Dimension | mm |
| --- | --- |
| Base plate | 139.97 x 50.0 x 3.0, reaching 5.0 beyond the two boards |
| Height over all | 23.0 |
| Posts | 20.0 high, 6.0 across at the top and 9.5 at the base plate |
| Insert holes | 2.8 across, 8.0 deep |
| Pedestals | 8.51 x 15.24, 17.46 high above the base plate, with a 0.5 chamfer round the top |

- **Posts.** One under each mounting hole. An M2 heat-set insert goes into the top of each, and an M2 x 4 screw holds the
  board on it. The tops are flat and nothing stands up into the board holes, so a board can be slid across them. The
  boards' parts hang in the 20 mm below; the tallest, the 5.7 capacitors of the controller board, are clear of the posts.
- **Pedestals.** A socket J1 rests on the pedestal of its board position, which is as high as the underside of the socket
  body when the board lies on the posts, so the socket is pressed flat against the board. The pin header J2 has no
  pedestal: it is soldered while it is plugged into the socket of the other board, so that the socket alone sets its
  height, as it does in the trays.
- **Positions.** With the engraved names upright, each board has its pin header at its left edge and its socket at its
  right edge. Both positions take a socket. A pin header can be soldered on the right board only, plugged into the socket
  of the left board. The left board's header points out past the end of the jig and nothing holds it.

Use:

1. Press the eight inserts into the posts from above, flush with the post tops.
2. Solder the sockets first, two boards at a time. Set each socket on its pedestal with its leads up, lower the board
   onto the posts so that the leads pass through its J1 holes, screw it down and solder. The socket can also be put into
   the board first and held there while the board is turned over onto the posts.
3. Then solder the pin headers, one at a time. Screw a board with a soldered socket onto the left posts, plug the header
   into that socket with its leads up, lower its board onto the right posts so that the leads enter the J2 holes, screw it
   down and solder.

For six driver boards and the controller board: three loads of sockets, then six loads of headers. The driver board of
the far-right card tray gets no pin header, and the controller board gets no socket; the controller board's header is
soldered with the controller board on the right.

The heights rest on the connector dimensions in `lit_card_tray/constants.py`; the 2.54 mm height of the connector bodies
was not measured. `SOLDER_JIG_PEDESTAL_GAP` (0.0) is the value to change if a printed pedestal turns out too high (the
board does not reach its posts: raise it) or too low (the socket is loose: make it negative). The checks accept -0.3 to
0.3. Run the build again after changing it.

## Test jig

The test jig programs the driver board and tests it before the board goes into the tray. It does the same for the
[controller board](#programming-and-testing-on-the-jig), which has its pads at the same places. One jig has been
assembled; one driver board has been programmed and tested on it, and no controller board. This is revision B of the
jig. A jig fits only boards of its own revision once J1 and J2 are fitted; a bare board of the other revision seats but its
TP1 and TP2 miss the pogo pins and the tests of PF3 and PF4 fail, so check the revision printed on the board before testing.
Revision B differs
from A in the pogo pins for TP1 and TP2 (see below), the type of pogo pin, the height and screw holes of the spacer, the
reliefs under the tails of J1 and J2 and the text "TEST JIG B" on the silkscreen and the spacer; the Pico pin map is
unchanged. It is a jig PCB
(`pcb/test_jig/`, revision B) with a Raspberry Pi Pico 2 W and 32 pogo pins, and a printed spacer
(`mechanical/jig/test_jig_spacer.stl`) screwed onto it. The driver board lies back-down in the pocket of the spacer, and
four M2 x 4 screws through its mounting holes hold it on the pins. The pins touch TP1 to TP29 and the three pads of J5.
The jig needs only 5 V and ground, on its screw terminal J1. The test software for the Pico is in `firmware/test_jig/`;
see its [README](firmware/test_jig/README.md). It is controlled over WiFi with `firmware/test_jig/tools/jig.py`, and has
not run on hardware.

![Test jig PCB, component side](pcb/test_jig/renders/render_3d_top.png)

*Jig PCB from above: the Pico 2 W along the top edge with its USB end at the left, the power block (J1, D1, C1, Q1, Q2)
at the top left with the sense resistor R20 vertical to its right, multiplexer U3 with the VINT and VCP dividers at the
left, multiplexer U2 at the right edge, the buffer U4 with its bias resistors at the lower right, and START, PASS and
FAIL. The outline marked SPACER holds only the 32 pogo pins and the six screw holes; the J4 edge of the driver board lies
along the edge marked J4 EDGE.*

![Spacer from above](mechanical/jig/renders/test_jig_spacer_top.png)

*Spacer from above: the pocket for the driver board, open at the front for the J4 wires, the 32 guide holes, the four
insert holes for the screws of the driver board, the reliefs under the tails of J1, J2 and J3 and under the solder jumpers, and the engraved name
on the right rim.*

### How it fits together

- **Jig PCB:** 100 x 100 mm, two layers, 1.6 mm. Every part is through-hole.
- **Frame:** x and y on the jig PCB from its lower-left corner, seen from above. The spacer covers x 0 to 70.4 and
  y 0 to 44.0. The driver board lies with its lower-left corner at (4.0, 0.0) and its J4 edge along the front edge of
  the jig PCB. A test contact at (x, y) in `pcb/driver_board/test_points.csv` (seen from the front) is touched by the
  pin at (4.0 + x, y). The board lies back-down, so nothing is mirrored. In revision B the pins of TP1 and TP2 are at
  (59.4, 28) and (59.4, 31.5), with their guide holes and counterbores (revision A: x 60.5).
- **Pogo pins:** a generic pin without a maker's part number, 9.0 mm long, sold in packs of 100; a jig takes 32. Solder
  tail 1.0 mm across and 2.0 mm long, flange 2.0 mm across, barrel 1.5 mm with its top 5.0 mm above the flange, plunger
  0.9 mm with 2.0 mm exposed, so 7.0 mm high above the jig PCB without load. The dimensions are from the seller's drawing;
  the flange thickness (0.7 mm) is scaled from its picture, and the stroke and the spring force are not given. The pins
  stand on the jig PCB in 1.2 mm holes with 2.0 mm pads, with their flanges in 2.4 mm counterbores under the spacer, and
  pass through 1.8 mm guide holes. The back of the driver board rests on the pocket floor, 6.0 mm above the jig PCB, so
  each pin is pressed 1.0 mm.
- **Measure a pin before printing the spacer,** from the underside of its flange to the plunger tip. If it is not 7.0 mm,
  set `TEST_JIG_FLOOR_HEIGHT` in `lit_card_tray/constants.py` to the measured height minus 1.0, then run the
  `jig.build` and `pcb.build test_jig` commands of [Regenerating the files](#regenerating-the-files) (the second checks
  the clearance under J2).
- **Spacer:** 70.4 x 44.0 x 7.0 mm. The pocket is 1.0 mm deep, 0.3 mm larger than the board on each side and open at
  the front. Reliefs: 4.0 mm deep under the tails of J1 (x 8.75 to 11.75 in revision B, 10.4 to 13.4 in revision A) and J2 (x 61.25 to 64.25, 62.9 to 65.9 in revision A) and the holes of J3, 0.8 mm deep under the solder jumpers
  SJ1 to SJ4, and a slot through the whole spacer under the J4 holes for the wires. The driver board can therefore be
  tested with its chain connectors and J4 wires fitted. The thinnest wall is 0.74 mm, between the J5 guide holes; the
  checks require 0.7 mm.
- **Overhang:** the pins of J2 reach 6.4 mm past the right edge of the driver board, 2.4 mm past the spacer, 8.55 mm above
  the jig PCB. A check keeps every part of the jig PCB under them at least 0.5 mm lower.
- **Screws:** ten M2 heat-set inserts (3.0 mm long, as in the tray) and ten M2 x 4 screws. Every insert has its own blind
  hole, 3.5 mm deep, that opens to one face of the spacer. Six screws come up through the jig PCB into inserts in the
  underside: four near the corners, at (2.8, 3.5), (67.6, 3.5), (2.8, 40.5) and (67.6, 40.5), and two in the middle. The
  other four go through the mounting holes of the driver board into inserts pressed into the pocket floor; the jig PCB has
  no holes under these.
- **Printing:** underside down, no supports, 0.2 mm layers, at least four perimeters and 40 % infill, PETG or PLA. If a
  pin does not slide freely in its guide hole, ream the hole with a 1.8 mm drill.

### Circuit

- **Power:** 5 V on J1 (pin 1 +5V, pin 2 GND) goes through the Schottky diode D1 to the 5 V rail, which feeds VSYS of
  the Pico. Q1 (2N3906) switches the rail to the driver board, driven by Q2 (2N3904) from GP16. The supply passes R20
  (22 ohm, 1 W) on its way to TP3, so the current drawn is the voltage across R20 divided by 22 ohm (0.44 V at 20 mA).
  Both ends of R20 are measured through 1:2 dividers of 0.1 % resistors: V_SW on multiplexer A, channel 0, and VBUS on
  GP28.
- **USB:** with a USB cable in the Pico, the jig also runs without J1. The Pico feeds VSYS, which is the jig's 5 V rail,
  through its own diode, and D1 keeps that from flowing back into J1. J1 and USB may be connected at the same time.
- **Programming:** UPDI on J5 pad 1, from GP0 (transmit) and GP1 (receive) through 1 kohm each.
- **I2C:** SDA and SCL of the driver board go directly to GP4 and GP5 and are pulled up to the board's own 3.3 V (R5 and
  R6, 4.7 kohm), because R3 and R4 on the driver board are not fitted. The board answers at 0x20 plus its address.
- **Outputs:** L0 to P3 swing up to the driver supply, at most about 4.6 V. U4 (a 74AHC541 at 3.3 V, whose inputs take up
  to 5.5 V) passes them to GP6 to GP13. Each line also has 10 kohm to BIAS (GP14): an output that is not driven follows
  BIAS, a driven one does not.
- **Analog:** two 74HC4051 multiplexers share the select lines GP17 (S0), GP18 (S1) and GP19 (S2). Multiplexer A (U2)
  feeds ADC0 (GP26) with V_SW, the 3.3 V and VM of the board (each halved), STATUS, NSLEEP and the three address lines
  (through 10 kohm). Multiplexer B (U3) feeds ADC1 (GP27) with VINT and VCP of the four drivers, through 390 kohm and
  100 kohm dividers. `pcb/test_jig/jig_pinout.md` lists every channel with its ratio.
- **Timing and fault lines:** PF3 and PF4 reach GP2 and GP3 through 1 kohm. NFAULT reaches GP15 through 1 kohm, so the
  Pico can read it and also pull it low.
- **Controls:** START (SW1) on GP20, closing to ground; PASS (green) on GP21 and FAIL (red) on GP22.

The multiplexers and the buffer run from the 3.3 V output of the Pico. RUN, ADC_VREF, 3V3_EN and VBUS of the Pico are not
connected.

### Rules for the test software

- The Pico is powered whenever the jig is, the board on the jig only while GP16 is high.
- Identify the board before programming or testing it, and write nothing to a board that is not the selected kind.
- While the board is off, keep GP0, GP1, GP14 and GP15 low or as inputs, and GP4 and GP5 as inputs without
  pull-ups. Otherwise they feed current into the unpowered board through its pins.
- After switching a multiplexer channel, wait about 7 ms before reading. The 10 nF capacitor on the common pin charges
  through the divider, up to 80 kohm, a time constant of 0.8 ms.
- Use the ADC pins with their digital inputs disabled; the Pico SDK's `adc_gpio_init` does this. Pico 2 W boards with
  the RP2350 A2 stepping have erratum E9, a leakage on enabled digital inputs.
- Program the board through J5 (UPDI, GND, 3V3) before testing it.

### Ordering and assembly

- **Jig PCB:** `pcb/test_jig/test_jig_gerbers.zip`, as a bare two-layer board, 1.6 mm, without assembly.
  `pcb/test_jig/fabrication_notes.md` has the settings.
- **Parts:** `pcb/test_jig/bom_digikey.csv` loads into Digi-Key's BOM manager. It holds the parts of the jig PCB, the
  two sockets for the Pico, two 1x20 male headers for the Pico (not needed for a Pico 2 WH, which has them) and four
  rubber feet. The part numbers and stock were checked on digikey.ca in December 2026. Not in it: the 32 pogo pins, the
  Pico 2 W, the ten M2 heat-set inserts and the ten M2 x 4 screws.
- **Order of assembly:**
  1. Press the ten inserts into the spacer with a soldering iron, flush with the faces: six from the underside (near the
     corners and in the middle), four into the holes in the pocket floor.
  2. Put the 32 pogo pins into their holes from the front of the bare board, and screw the spacer on with six screws from
     the back.
  3. Screw a driver board (a bare one is enough) into the pocket with four screws. The pins stand no higher than the rim,
     and the driver board presses their flanges onto the jig board. Turn the assembly over, so that it rests on the driver
     board, prop up the part of the jig board that overhangs the spacer, and solder the 32 tails from the back. A flange
     covers the pad on the front, so each tail is soldered from the back only; it stands out 0.4 mm there.
  4. Remove the driver board and unscrew the spacer. Solder the resistors and diodes, then the capacitors and transistors,
     then U2 and U3 (74HC4051) and U4 (74AHC541), pin 1 as marked (they go straight into the board, without sockets), then
     the two sockets for the Pico, the switch, the LEDs, C1 and J1. Observe the polarity of D1 to D3 and C1.
  5. Plug in the Pico with its USB end at the left.
  6. Stick the four feet into the printed circles on the back, and screw the spacer back on.
- **Ground pads:** every ground pad joins the back pour through a thermal relief (0.5 mm spokes across a 0.3 mm gap),
  which keeps the pour from drawing heat away from the joint.
- **Use:** lay the driver board back-down in the pocket with its J4 edge at the edge marked J4 EDGE, and screw it down
  with four M2 x 4 screws.

## Controller tray and controller board

![The controller tray](mechanical/renders/controller_tray.png)

![The controller tray from above](mechanical/renders/controller_tray_top.png)

![The three pieces of the controller tray apart](mechanical/renders/controller_tray_exploded.png)

![A section along the controller tray](mechanical/renders/section_controller.png)

![The battery bay and the PowerBoost](mechanical/renders/battery_bay.png)

![The grille of the deck with the electronics below it](mechanical/renders/controller_deck.png)

![A section through the programming header with the connector plugged in](mechanical/renders/controller_program_header.png)

### The controller tray

The controller tray is the seventh tray, at the left end of the block seen from the back (the driver end). It has the
size of a card tray and is printed in three pieces:

| Piece | STL file | Joined to the next piece by |
| --- | --- | --- |
| Back piece: the compartment of the controller board and the deck | `controller_tray_back_body` | four M2 x 4 screws |
| Middle piece: the slanted wall, the battery bay and the start of the card bin | `controller_tray_middle_body` | glue, with the keys of the card tray |
| Front piece: the far end of the card bin | `controller_tray_front_body` | |

The middle and the front piece glued together are called the card part below.

#### Back piece

- **Back end:** the compartment of the card tray under a flat ceiling of its own, the underside of the deck at Z 53,
  7.9 mm above the board; the same lugs, insert holes, wire window and solder reliefs, with the 45 degree faces of the
  lugs on top of them instead of under the upper two. It has one connector notch, on the side toward the card rows, with
  a flat roof and a bottom that falls at 45 degrees toward the back end. These shapes let the piece be printed deck
  down. The controller board is mounted in the compartment like a driver board. The compartment wall is called the panel
  below; its front face is at X 11.55.
- **Programming opening:** a rectangular opening, 3.54 x 8.62 mm (X 3.81 to 7.35, Y -10.65 to -2.03), goes straight
  down through the top of the back piece, behind the panel, to the compartment. It is over the programming header J3 of
  the board and takes a 1x3 female dupont housing, with 0.5 mm clearance all round. The housing is **assumed** to be
  2.54 x 7.62 x 14.0 mm; no real connector has been measured. Seated on the pins it stands 2.14 mm above the top of the
  deck, with 6.0 mm of pin inside it. The pin tips are 5.86 mm below the top, and the header clears the tray by 2.86 mm
  while the board slides in from the back. The opening guides the housing over the 3 mm of the slab above the
  compartment only. The board can be seen from above only down this opening.
- **Programming pocket:** a blind pocket 1.0 mm deep in the compartment face of the panel (X 9.95 to 10.95,
  Y -10.38 to -2.30, Z 38.6 to 41.6) gives the solder joints of J3 room and leaves 0.6 mm of the panel.
- **Open panel:** with the card part off, nothing stands in front of the panel except the deck above, the two
  bosses and two lugs of the PowerBoost, two small tenons at the sides and the two lugs of the lower joint screws near
  the floor, so both faces of the panel can be reached.
- **Deck:** 3.0 mm thick at Z 53 to 56, over the full width of the tray, from the panel to X 36.9. Its front edge is a
  45 degree bevel that goes under a lip of the slanted wall. It carries the push button (a 7.2 mm through hole at
  Y -19; room below it for a body of at most 10 mm diameter and 20 mm), the light sensor (at Y -8, in a seat 5.4 mm in
  diameter whose bottom is a 45 degree cone, on which the sensor rests 2.2 mm below the top, with a 4.0 mm hole for the
  leads) and the USB opening over the micro-B connector of the PowerBoost, which lies 5.9 mm below the top of the deck.
  The USB opening is an obround 6.8 x 11.1 mm, 0.5 mm round a plug sheath measured at 5.8 x 10.1 mm on one cable. A
  plug with a larger body does not reach the connector.
- **Grille:** 18 slits across the tray (along Y), 1.2 mm wide, in eight rows 2.4 mm apart with 1.6 mm cross ribs. Each is
  cut at a slant of 26.6 degrees through the deck. They have 227 mm2 open at the top, 203 mm2 measured across the
  slits, which is about 14.5 % of the top of the deck. The deck stays solid within 9 mm of the button axis, within 5.5 mm of
  the sensor axis, round the USB opening, over the PowerBoost and over the joint. No straight line from above passes a
  slit. A line of sight passes only when it goes toward the front at 5.7 to 42 degrees from vertical on its way down,
  which is the view of someone who leans over the back wall of the box.
- **PowerBoost:** it stands upright in front of the panel at Y 6.5, components toward the front, held by four M2 x 4
  screws from the front into heat-set inserts. The upper two go through the board's mounting holes into two bosses; the
  insert axes there are 5.4 mm under the deck. The lower two go through the two shield leg holes of the USB-A socket,
  which is not fitted, into two lugs. The holes are 13.14 mm apart, and the solder joints of the 5 V and GND leads lie
  between them: each lug has 45 degree shoulders on its upper side, which leave 0.44 mm round a joint taken as 2.2 mm in
  diameter on the pads of the USB-A pins, and a 45 degree gusset over its ridge so that it prints without support. The
  positions of the holes and pads are from Adafruit's Eagle board file of the Rev B board. The battery socket faces +Y,
  toward the outer side wall, 4.3 mm from it for the wires to turn.
- **Tenons:** two tabs on the front face of the panel lie inside the side walls of the middle piece and set the two
  pieces in Y. Their upper ends are cut back at 45 degrees.

![The panel of the back piece from both sides](mechanical/renders/controller_panel.png)

#### Middle piece

- **Slanted wall:** the cards of the bin lean on it. It is 2.0 mm thick, meets the bin floor at X 52.2 and leans 14.16
  degrees from vertical. The angle is derived, not chosen: it leaves 3.29 mm between a leaning card and the lid, the
  clearance that a pile of ten cards had in the card tray of release 1.0.1 (the card trays now have 4.771). The
  controller tray keeps the 30 degree lean and the card seat at Z = 10.0 of that tray for its cut, keys and card bin.
  The head of the wall has a lip over the deck and a ledge under it.
- **Battery pack:** one obround sleeve (37.2 x 18.9 mm in section, 66 mm long) with an insulating insert in each open
  end. The two wires lie across the insert of one end, which makes the pack 67.5 mm long there.
- **Battery bay:** a slanted hole behind the wall, through both side walls, closed on the face toward the next tray
  (-Y) by a 0.6 mm skin. The pack slides in and out along Y through the +Y side wall, leaning at the angle of the wall,
  its front flat 0.35 mm from the wall and its lowest line at Z 3.01. Each side wall holds 2.7 to 2.8 mm of its length.
  A cradle between the walls guides its lower edge. The roof of the bay is an 8 mm flat at Z 40.06, 0.4 mm above the
  pack, with 45 degree slopes.
- **Retaining tongue:** a flat strip, 8 mm wide and 2.2 mm thick, in a 9.2 mm channel under the bay, from a root at
  Y -11 to the +Y face (about 45 mm). A lip at its tip, 1.0 mm thick with upright faces and a flat top, stands 3.0 mm
  above the lowest line of the pack, 0.5 mm from the end of the pack. Bending the lip down 3.3 mm (below the box floor)
  frees the pack. Computed for PETG with a modulus of 2000 MPa and a fixed root: stiffness 0.47 N/mm at the lip, 1.5 N
  to free the pack, strain 0.54 % (limit 0.8 %). In the box the floor stops the tongue from bending down. A recess
  11 mm wide and 3 mm deep beside the tip leaves room for a finger nail.
- **Width:** the lip and the wires stand 0.93 mm out of the +Y face, into the spare width of the box (2.11 mm, of which
  1.18 mm is left). Nothing stands out of the face toward the next tray, and the pack cannot slide out that way when
  the trays are apart.
- **Lead notch:** a notch in the +Y side wall, 5.7 mm wide and 2.2 mm deep along the back flat of the pack, through
  which the wires run from the end of the pack into the chamber.
- **Inlet slots and air:** three slots 1.6 mm wide, Z 8 to 26.8, low in the +Y side wall (about 88 mm2). Air also
  enters through the wire window from the compartment and through the clearance round the pack, and leaves through the
  grille.

#### The joint of the back and the middle piece

The two pieces butt at the panel (0.1 mm gap). The front edge of the deck goes under the lip of the slanted wall and
rests on its ledge and on the tops of the side walls. Four M2 x 4 screws hold them:

- **Two at the back end**, along X at Y -28.4 and 28.4 and Z 50. They go through the panel from the compartment into
  heat-set inserts in a boss on each side wall of the middle piece. They are reached from the back end of the tray,
  above the top edge of the controller board, under the ceiling of the compartment, so they go in and out with the board
  mounted, with the trays lifted out of the box.
- **Two from below**, vertical at X 15.2 and Y -22 and 22. Each goes through a pad of the middle piece (top at Z 3.2)
  into a heat-set insert in a lug of the back piece in front of the panel. The head sits in a recess in the underside of
  the middle piece, 0.2 mm above the box floor, with 1.4 mm of plastic over it; 2.5 mm of the screw lie in the insert.
  These screws are reached with the tray lifted out of the box and load their inserts in pull-out: tighten them snugly
  only.

#### Card bin

One open space with a flat floor 233.1 mm long (X 52.2 to 285.3), 2.0 mm thick on the box floor, and a 3.4 mm front
wall. Its back is the slanted wall, so cards on the flat floor stack slightly offset from each other. Larger
compartments for the cards that do not go in slots are not designed yet. The rear card stays 3.6 mm outside the solid
zone of the button, 7.1 mm outside that of the sensor and 9.2 mm from the sheath of a charging plug. With a full bin, the
cards limit the view of the light sensor toward the front to 20 degrees from vertical.

#### Wires

The wires of the button and the light sensor are soldered into the holes J4 along the bottom edge of the controller
board. They leave the back face of the board and run straight back through the wire window into the chamber in front of
the panel and up to the deck. The four wires of the PowerBoost are soldered into the same row of holes and end in the
chamber.

#### Orientation of the battery pack

The end with the wires goes toward +Y (away from the neighbouring tray, toward the box wall). The flat at whose edge
the wires leave the sleeve goes toward the front, against the slanted wall. The wires then lie across the insert to the
back flat, and from there run through the lead notch into the chamber. Nothing bears on the wires: the lip of the tongue
bears on the lower end of the pack.

#### Changing the battery

The battery plug and the PowerBoost are reached by opening the joint of the back and the middle piece.

1. Lift the block of trays out of the box.
2. Take out the four joint screws of the controller tray: two at the back end, two from below.
3. Slide the card part 30 to 35 mm forward. The back piece stays on the header pins of the next tray.
4. Pull the plug out of the PowerBoost from the +Y side. The card part is now free.
5. Hold the tongue down with a finger nail and slide the pack out toward +Y, drawing the lead and the plug out after it.
6. Put the new pack in and close the joint as in steps 4, 6 and 7 of [the assembly](#controller-tray-1).

Step 3 needs about 110 mm of lead from the point where the wires leave the sleeve: the path to the socket is about 76 mm
in the model, and the card part moves up to 35 mm. The length of the lead has not been measured. The model assumes
100 mm beyond the far edge of the insert (about 120 mm from the sleeve); the slack is stowed behind the lower end of
the pack, under the PowerBoost. The envelope of the plug, the push button and the light sensor are assumptions too.

### The controller board

The board (revision A) has the outline, mounting holes and pin header J2 of the driver board (62.4 x 40.0 mm). Its
assembled parts are on the front. Its pin headers are J2 and J3; both are soldered by hand. The back has the pogo pads
J5 and 12 test pads: TP1 to TP10, TP15 and TP18.

- **Programming header J3:** a three-pin right-angle 2.54 mm header on the component face at the top edge, its pins
  pointing up past the edge. From pin 1: UPDI, GND, 3V3, the order of J5 and of J3 of the driver board; its holes are at
  the places of those of the driver board's J3. The silkscreen reads "J3 PROGRAM" with the three pin names. It is for
  [reflashing in place](#reflashing-in-place).

- **Wire holes J4:** eight plated holes (1.0 mm drill) along the bottom edge, at the places of the driver board's J4.
  From the left as seen from the front: 5V, GND, USB, BAT, LDR, GND, B1, GND. The wires are AWG 22 stranded at most. Each
  is inserted from the back and soldered on the component face, before the board is mounted.
- **Input:** 5 V on the 5V hole and the GND hole beside it, with a 100 uF can (C1) and 10 uF (C2). There is **no reverse
  polarity or short circuit protection**. Before the first power-up, check with a meter that 5V is not shorted to GND,
  and check the polarity of the supply.
- **Switched 5 V rail** to the driver boards: a P-channel MOSFET (Q1, AO3401A) driven by Q2 from the microcontroller,
  off while the microcontroller does not drive it, with 100 uF (C9) and 10 uF (C8) behind it, a 1 kohm bleed resistor
  (R6) and a divider (R11, R12) by which the firmware reads the rail voltage. C5 (100 nF), C10 (1 uF) and R4 (47 kohm)
  set the switch-on slew. A hand-written simulation with a square-law model of Q1 (**an estimate, not measured**) gives
  a rail up in 15 to 29 ms with a peak inrush of 0.20 to 0.26 A, and a rail below 0.5 V about 0.5 s after switching off.
- **Logic supply:** 3.3 V from an XC6206 (U2) behind 100 ohm and 10 uF.
- **Bus:** 1.5 kohm pull-ups (R7, R8) fed from a microcontroller pin, so that they are off while the driver boards are
  unpowered. SDA on PC2, SCL on PC3.
- **Inputs:** button on PD6 (hole B1) through 1 kohm and 100 nF; charger on PD2 (hole USB) and battery on PD3 (hole BAT),
  each through a divider by two (100 kohm and 100 kohm) with 100 nF. The back pad TP1 is on the PD2 side of the charger
  divider. Light sensor between the LDR hole and ground with a 1 Mohm resistor (R10) from a pin that is high only while sampling.
- **Other:** status LED D1. PA0 to PA7 are not connected. The debug output is on the back pad TP2 (marked TX, PF0).

#### Battery and charger

The board is made to be fed by an Adafruit PowerBoost 1000C (product 2465) with a 3.7 V, 4400 mAh lithium-ion pack
(product 354). Four wires join them; the names are those printed on the PowerBoost:

| PowerBoost pin | Hole of J4 | Use |
| --- | --- | --- |
| 5V | 5V | supply, about 5.2 V |
| GND | GND (beside 5V) | ground |
| USB | USB | charger plugged in or not |
| Bat | BAT | battery voltage |

The hole BAT carries the battery voltage without a fuse of its own: check for shorts before the battery is connected.
Everything below is calculated from data sheets; **none of it is measured**.

- **Current:** the PowerBoost gives about 1 A at 5 V with a low battery. The firmware lights one slot of each driver board
  at a time, 0.3 to 0.4 A at the peak. The 1.5 A that the controller board is designed for is more than this source gives.
- **Standby:** the boost converter stays on, because the controller runs from its 5 V. As sold it draws about 5 mA, which
  empties the pack in about five weeks. Most of that is its blue LED: remove the resistor R5 of the PowerBoost. Its red
  LED (R20) draws about 1.3 mA once the battery is low. Without both, about 0.3 mA is expected.
- **Charging:** 1 A, from a supply of 2 A. The charger chip gets hot. If it gets too hot in the box, changing R16 of the
  PowerBoost from 1 kohm to 2 kohm halves the charging current.
- **No battery wire:** below 2.0 V at the hole BAT the firmware takes it that no battery is connected, and neither locks nor
  shows the gauge, so that the board also runs from a plain 5 V supply. A broken wire therefore also switches the
  low battery lockout off; the pack's own protection remains.

#### Supply current

The board is designed for 1.5 A continuous from the wire holes through Q1 and J2: 0.25 A for each of the six driver
boards. All figures here are calculated from the board and from assumed part and contact values; **none is measured**.

- **Copper resistance:** 3.33 milliohm from the 5V hole to Q1, 6.49 and 3.05 milliohm from Q1 to pins 2 and 5 of J2, and
  3.22 and 3.21 milliohm for the ground return. At 1.8 A the worst path in series drops about 24 mV (the build fails above
  50 mV).
- **Voltage drop at 1.5 A** from the holes to J2, both rails together: about 100 mV typical and 147 mV worst, almost all
  of it in Q1. With the 3.4 V gate drive of a 5 V input, Q1 has about 70 milliohm at 25 C (estimated between the data
  sheet maxima) and 82 to 87 milliohm when warm. It dissipates about 0.2 W and reaches about 65 to 80 C in a 40 C box
  (limit 150 C).
- **J2 contacts:** the two 5 V pins share the current according to their contact resistance; the worst pin carries about
  0.89 A, against an assumed rating of 3 A per pin.
- **Chain:** the last driver board is about 150 mV below J2 (20 milliohm per contact).

The test jig draws under 0.1 A, so it cannot load the rail. `pcb/controller_board/fabrication_notes.txt` has a bench
load test (a 3.3 ohm resistor on J2): after about 8 minutes the voltage from the 5V hole to J2 pin 2 should be at most
0.16 V and Q1 at most 80 C.

#### Decoupling and supply impedance of the controller board

This was calculated on the routed copper with the method of [the driver board](#decoupling-and-supply-impedance) (a
one-off calculation whose tool is not in the repository). Capacitor, regulator, diode, lead and source values are assumed.

- **Loops**, copper and capacitor together: C6 and C7 at the microcontroller 1.7 and 1.2 nH, C3 and C4 at the regulator
  4.0 and 3.0 nH, C2 and C1 at Q1 2.7 and 9.8 nH, C8 at J2 3.3 nH (pins 5 and 6) and 9.1 nH (pins 2 and 1), C9 at J2
  9.5 and 15.2 nH.
- **3.3 V:** |Z| at the microcontroller is at most 1.4 ohm with nominal values and 3.5 ohm with pessimistic ones, against
  a target of 3.3 ohm that assumes far larger current steps than this firmware makes.
- **Chain supply:** each driver board puts only C1 and C4 on VBUS (11 uF, 6.9 uF effective); its other large capacitors
  are behind D1. The design aim at J2 is 0.25 ohm up to 1 MHz; it is an aim, not a requirement. The following assumes a
  0.1 ohm source. With six boards lit |Z| is at most 0.18 ohm for leads of 0.3 to 2 uH. It is above the aim with no board
  plugged in (up to 0.90 ohm, with no load there), with one board lit and a 2 uH lead with a cold or aged capacitor (up to
  0.41 ohm), with one board's LEDs off and a long lead or a cold or aged capacitor (up to 0.64 ohm), and with six boards'
  LEDs off, a 2 uH lead and pessimistic values (0.28 ohm).
- **Voltage at the last board** with a 5.00 V source, six boards switching on 0.25 A each: at least 4.47 V on VBUS and
  3.69 V on the driver supply VM. With a 4.75 V source that is 4.22 V and 3.44 V; the regulator of a driver board needs
  about 3.6 V and the DRV8833 2.7 V.
- **Connecting a live 5 V supply** can ring up to about 9 V on the input capacitors (16 and 25 V parts).
- The controller's own current through R1 (100 ohm) is estimated at 7.5 mA during a frame write and 9 mA with the status
  LED lit. With a 4.75 V source and 1.5 A on the chain, the input of the regulator U2 is then at about 3.7 V; it needs 3.5 V
  at worst. Measure the current: above about 11 mA the 3.3 V supply would start to fall.

No capacitor or layout change follows from these figures.

#### Programming and testing on the jig

The pogo pads J5 (UPDI, GND, 3V3) and the test pads TP1 to TP10, TP15 and TP18 are on the back at the positions of the
pads of the same names on the driver board, so the board goes on the [test jig](#test-jig) like a driver board, J4 edge at the edge marked J4 EDGE. The same Pico
program handles both boards: select the board (or run `jig.py flash controller`), and every run identifies the board on
the jig before it programs or tests it (see the [jig README](firmware/test_jig/README.md); not run on hardware).
The test drives the charger sense input through TP1. The battery input has no pad, so of it the test only checks that
it reads "no battery". The jig's other 17 pins press on solder mask. Under each of them, within 1.2 mm of the pin centre,
the back has only the ground pour or no copper, so a pin that wears through the mask meets ground; the router keeps to
this and the build checks it.
`pcb/controller_board/jig_pinout.md` lists what each pin touches and the rules for the software. The jig does the
first programming through J5. Its spacer already has a relief at the holes of J3 (for the driver board's J3), so the
board seats on the jig with J3 soldered on. Without the jig, program through J5 with a pogo clip or temporary wires,
or through J3.

#### Reflashing in place

The controller board is the one board that will be reprogrammed after the full box is assembled, and that should be
possible without taking anything apart. A three-pin female dupont connector from a serial UPDI adapter is pushed down
through the programming opening of the back piece onto J3. Seen from above, UPDI (pin 1) is the pin nearest the
centreline of the tray and 3V3 the one toward the card rows. **The connector is not keyed:** reversed, it swaps UPDI
and 3V3, with GND still in the middle. With the board powered by its own supply, connect only UPDI and GND and leave
3V3 unconnected. The command is in the [controller firmware README](firmware/controller/README.md#flashing). Nothing
of this has been tried.

The board has not been ordered. Its part numbers were read from the LCSC or JLCPCB catalogue pages; stock and the
assembly library status were not checked, and the leakage current of the 100 uF capacitor (C1 stays on the 5 V input at
all times) was not found on those pages. The height check takes the capacitor can as 5.4 mm plus 0.3 mm tolerance; the
tolerance is an assumption.

### What the controller does

This is what the firmware is written to do; **none of it has run on hardware**. The
[controller firmware README](firmware/controller/README.md) has the details, the constants and the flashing command.

| State | Behaviour |
| --- | --- |
| CLOSED | Rail off, LEDs off, power-down sleep, light read twice a second. No selection. Light, or any press (also in a dark room), goes to WAKE; that press does nothing else. |
| WAKE | A light runs over the slots. A short press or 8 s goes to IDLE; a long press draws. |
| IDLE | Rail off, asleep, light read once a second. A short press shows the current selection, or draws one if there is none; a long press draws. Dark for 60 s goes to CLOSED. |
| DRAW | Ten new slots are picked and a selection animation plays, then SHOW. Presses do nothing. |
| SHOW | The picked slots are lit. A short press or 10 minutes goes to IDLE, keeping the selection; a long press draws. |
| BATTERY | Battery gauge, on a double tap in WAKE, IDLE or SHOW: 1 to 24 slots of every card tray are lit for the charge left. After 5 s it goes back to SHOW if it was called from there, else to IDLE. While charging, the last lit slot blinks. |
| LOCKOUT | Battery below 3.3 V for 4 s and no charger: LEDs off, asleep, presses and light do nothing, the selection is dropped. A charger, or a battery at 3.5 V, goes to CLOSED; with the lid open the box then wakes. |

- The box starts in the WAKE animation when power is applied, or in LOCKOUT with a low battery and no charger.
- A long press is a press held for 800 ms. The selection does not survive closing the lid.
- The light is read only while the rail is off, so a lid closed during WAKE or SHOW is noticed after that state ends.
- The status LED shows a driver board that does not answer or a rail that does not come up.
- The debug UART on the back pad TP2 (marked TX, 115200 baud) prints the light readings and the states, for tuning the
  light thresholds; to use it in the box, solder a wire to TP2 before mounting the board. The firmware README says to
  switch the output off after tuning. The thresholds (dark at 0.45 of full scale or above, light at 0.29 or below) are **estimates that have not
  been tuned** on a real sensor in a real box.

## The seven trays in the box

**Joining.** Plug all seven trays together on a table, outside the box, with the controller tray at the left end (seen
from the back, the driver end), then lower the block into the box ([Design decisions](#design-decisions-to-review),
item 9). The driver board of the far-right tray is built without the pin header J2.

**Driver board addresses.** The address is 0x20 plus the value of the closed jumpers on the back of the driver board
(A0 = 1, A1 = 2, A2 = 4). Seen from the back of the box:

| Tray | Address | Jumpers to close |
| --- | --- | --- |
| Far right (no J2) | 0x20 | none |
| Second from the right | 0x21 | A0 |
| Third | 0x22 | A1 |
| Fourth | 0x23 | A0 and A1 |
| Fifth | 0x24 | A2 |
| Sixth, next to the controller | 0x25 | A0 and A2 |

**Slot order.** The controller counts the slots of the whole box from 0 to 143. Slot 0 is at the driver end of the
far-right tray, and slot s is in the tray with address 0x20 + s / 24 (whole number), in register s mod 24, counted from
the driver end.

**Slots in use.** The number of card slots that hold cards, 1 to 144, is built into the controller firmware:
`CONFIG_SLOTS_IN_USE` in `firmware/controller/src/config.h`, 144 as it stands. The slots in use are slot 0 up to the
number less one. When new cards are added, change the number and reflash the controller
([Reflashing in place](#reflashing-in-place)), or build with `firmware/controller/tools/build.py --slots N`. With 1 to
9 slots in use, the selection lights all of them.

## Parts list for one row

| Part | Count | Notes |
| --- | --- | --- |
| Printed pieces | 2 | `tray_back_body` and `tray_front_body`. Rails are part of the bodies. |
| Acrylic divider sheets, 63.0 x 57.2 x 3 mm | 24 | Laser cut and finished ([Acrylic divider sheets](#acrylic-divider-sheets)). |
| Reflective foil tape | | Over the top edge (and the matt band) of each sheet. |
| LED board, revision A | 2 | Identical. See [Before ordering the boards](#before-ordering-the-boards). |
| Driver board, revision B | 1 | |
| Chain connector, pin header | 1 | 1x6 right-angle pin header, 2.54 mm, through-hole. Not fitted by the factory. |
| Chain connector, socket | 1 | 1x6 right-angle socket (female header), 2.54 mm, through-hole, 8.5 mm body. Not fitted by the factory. |
| M2 heat-set inserts, 3.0 mm long | 16 | Measured 3.0 mm over the knurls with a 2.7 mm pilot end. 12 under the card slots (2.8 mm holes), 4 in the lugs (2.9 mm holes). |
| M2 x 4 mm screws | 16 | Pan or button head at most 1.6 mm high and 4.0 mm across: 6 per LED board, 4 for the driver board. Not longer than 4 mm for the LED boards. |
| Wires | 8 | About 48 mm long, at most 0.8 mm outside diameter (the fit model uses 0.8). The run is 42 mm. |
| Solder | | For the four seam links (a solder bridge or a 3 mm piece of wire each), the wire joints and the twelve joints of the chain connectors. |
| Glue | | For the joint of the two printed halves. |

There are no cables between rows: the rows plug into each other (see
[The seven trays in the box](#the-seven-trays-in-the-box)). The far-right row has no pin header.

### Controller tray

One per box:

| Part | Count | Notes |
| --- | --- | --- |
| Printed pieces | 3 | `controller_tray_back_body`, `controller_tray_middle_body` and `controller_tray_front_body`. |
| Controller board, revision A | 1 | |
| Right-angle 1x6 pin header, 2.54 mm | 1 | J2, to the driver board of the card tray next to it (address 0x25). Fitted by hand. |
| Right-angle 1x3 pin header, 2.54 mm | 1 | J3, the programming header. Fitted by hand. The fit model gives it the body and pin dimensions of the 1x6 header. |
| M2 heat-set inserts, 3.0 mm long | 12 | 4 in the lugs of the compartment, 2 in the PowerBoost bosses, 2 in the PowerBoost lugs, 2 in the joint bosses, 2 in the lower joint lugs of the back piece. The same inserts as in the card trays: 2.9 mm holes, except 2.8 mm in the two lower joint lugs. |
| M2 x 4 mm screws | 12 | 4 for the controller board, 4 for the PowerBoost, 4 for the joint. Pan or button head at most 1.6 mm high and 4.0 mm across. |
| Momentary push button | 1 | 7 mm bush, body at most 10 mm diameter. No part has been chosen. |
| Light dependent resistor | 1 | 5 mm, GL5528 class. No part has been bought or measured. |
| Adafruit PowerBoost 1000C (product 2465) | 1 | Without its USB-A socket. |
| Lithium-ion pack 3.7 V, 4400 mAh (Adafruit 354) | 1 | 66 x 37.2 x 18.9 mm as measured. |
| Insulated stranded wire, AWG 22 at most | | Button, sensor, 5 V, ground, USB and Bat, soldered into J4. |
| Glue | | For the joint of the middle and the front piece. |

To reflash the controller, a serial UPDI adapter and a 3-pin female dupont connector (or jumper wires with such a
housing) are needed; they are tools and stay outside the box.

## Printing

Print jobs:

| Job | Files | Filament |
| --- | --- | --- |
| Back half | `mechanical/stl/tray_back_body.stl` | Opaque. |
| Front half | `mechanical/stl/tray_front_body.stl` | Opaque. |
| Controller tray, back piece | `mechanical/stl/controller_tray_back_body.stl` | Opaque. |
| Controller tray, middle piece | `mechanical/stl/controller_tray_middle_body.stl` | Opaque. |
| Controller tray, front piece | `mechanical/stl/controller_tray_front_body.stl` | Opaque. |

The [solder jig](#solder-jig-for-the-chain-connectors) (`mechanical/stl/solder_jig.stl`, optional) is printed as
exported, base down, without support.

The controller tray pieces are printed as exported. The back piece lies deck down (turned half a turn about X, the top of
the deck on the bed); the middle and the front piece stand as in the box.

| Piece | Extent X x Y x Z (mm) | Support |
| --- | --- | --- |
| Back piece | 36.62 x 67.27 x 56.00 | under the two foot blocks only |
| Middle piece | 153.31 x 68.20 x 56.00 | none |
| Front piece | 150.79 x 67.27 x 56.00 | none |

- **Back piece:** the only support is under the face of each of the two foot blocks (2 x 194 mm2, at print Z 51.4). It
  stands on the flat ceiling of the compartment at print Z 3.0, so it is 48.4 mm tall. Three short bridges print without
  support: the ends of the two solder reliefs at print Z 35.75 (1.6 x 3.0 mm) and the end of the programming pocket at
  print Z 17.4 (1.0 x 8.08 mm). The pocket leaves 0.6 mm of the panel; check that this thin wall is in the sliced
  preview. The deck top is the first layer: keep elephant foot out of the 1.2 mm slits, the sensor seat and the USB
  opening. The owner prints PETG with PLA support, which comes off smooth.
- **Middle piece:** the tongue lies flat on the bed, so it bends along the layers. Its lip makes the piece 68.20 mm wide,
  0.93 mm more than the tray; keep the 0.6 mm slits beside the tongue free of elephant foot, or clear them with a knife.
  The two flat roofs of the battery bay are 8 mm bridges; the other roofs are at 45 degrees. The ceiling of each of the
  two screw head recesses is a ring bridge 0.9 mm wide at print Z 1.8, on which the screw head bears.

The rest of this section describes the card tray.

- **Orientation:** as exported. Each half **stands on its rails** (the back half also on its foot blocks), the same way it stands in the
  box, so the print Z is the row Z. The floor of the tray, between the rails, is 3.6 mm above the
  bed.
- **Support.** Two surfaces are printed on support:
  - **the underside of the floor between the rails**, at print Z 3.6, on both halves: 4552.4 mm2 on
    the back half and 4495.4 mm2 on the front half;
  - **the top of the wire window** on the back half, at print Z 10.0: a bridge 21.0 mm long and
    1.6 mm wide (33.6 mm2). It is longer than the 12 mm that the checks accept for an unsupported
    bridge. Below it the wire passage is open down to the bed, and the support comes out from below or
    through the open back of the compartment. A printer that is trusted to bridge 21 mm can leave
    this surface unsupported; if it sags a little, the wires still pass 2.95 mm below the window
    top.

  **Nothing else is supported.** Everything else that faces down is either a bridge that is accepted
  without support (the cavity ceilings, the ends of the insert holes, the tops of the two solder
  reliefs, the hollow roof) or slopes at 45 degrees (the ceiling of the compartment, the roofs of
  the connector notches). There must be **no support inside the cavities, the insert holes and the
  hollow**: it would be hard to remove, and automatic support would fill the hollow up to its roof.
  The simplest way is to switch automatic support off and mark the two surfaces by hand. "Support on
  build plate only" does not help, because the cavities are open down to the plate too, and so is
  the hollow over the wire passage (over the foot blocks it is open down to their tops at print
  Z 4.6). **Check the sliced preview before printing** that only the two surfaces carry support.
- The widest horizontal bridge without support is the roof of the hollow (3.941 mm span, over 60.47
  mm width, at print Z 54.0, in the back half); the check allows up to 12 mm. The other bridges are
  the ends of the vertical insert holes (2.8, at print Z 6.8), the cavity roofs (1.076 wide, at print Z 5.0, in both
  halves) and the tops of the two solder reliefs (3.0, at print Z 35.95). The
  tops of the four horizontal insert holes in the lugs are sloped overhangs between 45 degrees and
  horizontal, at most 2.05 mm wide.
- **Standing area.** The area standing on the bed, the rails, the foot blocks and the feet of the
  lower lugs, is 2893.5 mm2 for the back half and 944.1 mm2 for the front half. Both halves are 56.0
  mm tall. The foot blocks were added after the owner's test piece lifted from the bed in places
  (only its rails touched the bed). The front half still stands on its rails alone; on the test
  piece, bed adhesive mostly stopped the lifting.
- **Plate size.** Extents of the pieces as exported (X x Y x Z, bed 256 x 256 x 256):

  | Piece | Extent (mm) |
  | --- | --- |
  | Back body | 165.793 x 67.270 x 56.000 |
  | Front body | 147.645 x 67.270 x 56.000 |

  Each piece fits the plate alone. Two pieces side by side across Y need 67.27 + 10 + 67.27 =
  144.54 mm in Y (10 mm is `PRINT_PART_SPACING`) and the longer of the two in X, so they also fit
  one plate (arrange them in the slicer).
- **Layers.** The design is tuned for 0.2 mm layers (`PRINT_LAYER_HEIGHT`).
- **Material.** The owner prints the tray in PETG with PLA as the support material, so that the
  supported floor comes off the support smooth; the mass figures use PETG (1.27 g/cm3). The tray must
  be opaque.
- **Solid volumes and masses** (from the fit report; for solid plastic, infill reduces them):

  | Piece | Volume | Mass |
  | --- | --- | --- |
  | Back half | 97.107 cm3 | 123.3 g |
  | Front half | 118.750 cm3 | 150.8 g |
  | Both | 215.857 cm3 | 274.1 g |

  The masses do not include the support.

## Tolerances to check on the first print

The design relies on these clearances. "Design value" is the value in the model; "Result" is the
measured value from `mechanical/cad/fit_report.txt` (on the exported meshes). Rows marked **tight** have little
margin over the limit of their check or leave no margin to spare for printer error.

| Fit | Design value | Result in the fit report | Constant or place |
| --- | --- | --- | --- |
| Insert hole diameter | 2.8 vertical, 2.9 horizontal | wall around an LED hole at least 1.601 (limit 1.2); around a driver hole 1.751 (limit 1.2) | `INSERT_HOLE_DIAMETER_VERTICAL`, `INSERT_HOLE_DIAMETER_HORIZONTAL` |
| Glue gap, joint of the halves | 0.1 along X | 0.100, also in the two side rails; smallest distance 0.067 at the key flanks | `JOINT_GAP`, `JOINT_KEY_DEPTH` |
| Key flank clearance | 0.1 | engaged: a sideways move of 0.15 overlaps | `JOINT_GAP` |
| Tray to box wall, each end | 0.3 | 0.300 | `ROW_END_CLEARANCE` |
| Tray in its row pitch, clearance at each side (**tight**) | 0.15 | 0.151 (limit 0.150) | `TRAY_WIDTH`, `ROW_SIDE_CLEARANCE` |
| Card in the pocket | 0.735 each side | | `SIDE_WALL_THICKNESS` |
| LED board between the rails, ends | 1.0 | 1.000 | `BOARD_COMPARTMENT_END_CLEARANCE`, `LED_BOARD_END_INSET` |
| LED board between the rails, sides | 0.485 | 0.485 | `TRAY_WIDTH`, `LED_BOARD_WIDTH` |
| Between LED boards A and B | 0.2 | 0.200 | `LED_BOARD_END_INSET` |
| LED screw head to box floor | 0.8 (measured head, 1.2) | 0.800 | `LED_BOARD_BOTTOM_Z`, `LED_SCREW_HEAD_MEASURED_HEIGHT` |
| LED board underside above the box floor | 2.0 | 2.000 | `LED_BOARD_BOTTOM_Z` |
| Solder joints under the LED boards to the box floor (**tight**: joint height measured on the owner's boards) | 0.3 | 0.300 (layout) | `LED_SOLDER_JOINT_HEIGHT` |
| Acrylic sheet in its grooves, each end | 0.235 | | `DIVIDER_SHEET_WIDTH`, `DIVIDER_GROOVE_DEPTH` |
| Acrylic sheet in the width of its groove | 0.5 (groove 3.5, sheet 3.0 nominal; cast acrylic may differ by 10 %) | | `DIVIDER_GROOVE_WIDTH` |
| Sheet tip below the wall tops | 0.011 | 0.011 (limit 0.100) | `DIVIDER_SHEET_LENGTH` |
| Side wall left behind a groove | 1.9 | 1.900 | `DIVIDER_GROOVE_DEPTH` |
| LED screw thread in the insert (**tight**) | 2.4 | 2.400 (limit 2.0) | `SCREW_LENGTH`, `LED_BOARD_THICKNESS` |
| Driver board to side walls | 0.5 | 0.500 | |
| Driver board to the foot blocks below | 0.5 | 0.500 | `FOOT_BLOCK_BOARD_CLEARANCE` |
| Driver board top edge to the ceiling | 1.35 | 1.350 | `DRIVER_CEILING_Z` |
| Tallest driver part to the tray's back plane | 0.525 | 5.100; imported board 3.995 (limit 0.525) | `DRIVER_COMPONENT_MARGIN` |
| Tallest driver part to the box wall | | 5.400; imported board 4.295 (limit 0.3) | |
| Parts on the back of the driver board to the lugs and wall (**tight**) | | smallest 0.336 (TP2; limit 0.25; 35 parts, including TP3 to TP29 and J5) | |
| Screw hole in the PCB (2.6) around the screw (2.0) | 0.3 per side | 0.299 | `MOUNT_HOLE_DIAMETER`, `SCREW_DIAMETER` |
| Wire window / rail gap width | 21.0 | 21.000 at each | `WIRE_WINDOW_HALF_WIDTH` |
| Outermost wire to the edge of the window and of both gaps | | 1.210 (limit 0.5) | |
| Roof of the wire window above the wires | | 2.950 (limit 0.5) | `WIRE_WINDOW_TOP_Z` |
| Wires to the tray body / to the box floor | | 1.210 / 1.150 (limit 0.3) | |
| Connector notch: below the body | 0.680 | 0.680 | `CHAIN_NOTCH_BOTTOM_Z` |
| Connector notch: above the front end of the body | 0.980 | 0.980 | `CHAIN_NOTCH_TOP_Z` |
| Connector notch: body top to the roof at the end of the notch | 0.680 | 0.680 | `CHAIN_NOTCH_END_X` |
| Connector notch: front face of the body to the end of the notch | 0.300 | 0.300 (also the smallest distance of a body to the tray) | `CHAIN_NOTCH_END_X` |
| Solder joint to the tray, all round | 0.5 | 0.500 (limit 0.4) | `CHAIN_JOINT_LENGTH`, `CHAIN_JOINT_RADIUS` |
| Driver screw head to the connectors and their joints | | smallest 3.880 (limit 0.5) | |
| Pin header pins beyond the side face of the tray | 3.955 | 3.955 (revision A: 5.605) | `CHAIN_HEADER_PIN_LENGTH`, `CHAIN_HEADER_ROW_X` |
| Socket entry face outside the side face of the tray | | 1.345 (layout limit 1.845, the recess of the pin header body face less 0.2; revision A: 0.305 inside) | `CHAIN_SOCKET_ROW_X` |
| Seven trays plugged together in the box | 2.11 spare, 1.18 with the lip and the battery wires of the controller tray | the over-width of the seven trays plus any shortfall of the box width must stay below 1.18 in total | `TRAY_WIDTH`, `BOX_INNER_WIDTH` |
| Pin header body face inside the side face of the tray | | 2.045 (limit 0; revision A: 0.395) | `CHAIN_HEADER_ROW_X` |
| Pin header body (in the driver compartment) to the tray, inboard of the notch | | 0.320 (limit 0.3) | |
| Rows at the row pitch: pins in the socket (**tight**) | | 4.999 (limit 4.0); gap between connector bodies 1.001; tips 3.511 from the closed end | |
| Rows at the row pitch: connector body to the neighbouring tray | | header body 2.366, socket body 0.300 (limit 0.2; revision A: 0.758 and 0.677) | |
| Trays touching: pins in the socket | | 5.300; gap between connector bodies 0.700; tips 3.210 from the closed end | |
| Trays touching: connector body to the neighbouring tray | | header body 2.067, socket body 0.300 (limit 0.2; revision A: 0.496 and 0.428) | |
| All side slack (2.11) in one gap: pins in the socket | | 3.190, which does not meet the 4.0 the checks require at the row pitch | |
| Controller tray: seam gap between back and middle piece | 0.1 | between 0.05 and 0.2 | `CONTROLLER_SEAM_GAP` |
| Controller tray: deck front edge to the slanted wall, and tenons to the side walls | 0.15 | | `CONTROLLER_LAP_GAP` |
| Controller tray: battery pack in its hole | 0.35 | 0.350 | `CONTROLLER_BAY_CLEARANCE` |
| Controller tray: skin over the battery bay at the -Y end (**tight**). It needs thin-wall (Arachne) printing in the slicer: check that it is in the sliced preview | 0.6 | 0.600 (limit 0.6) | `CONTROLLER_BAY_SKIN_THICKNESS` |
| Controller tray: wall round the insert holes of the joint (**tight**) | 1.4 | smallest 1.400 (limit 1.2) | `CONTROLLER_JOINT_BOSS_WALL` |
| Controller tray: wall round the insert holes of the two PowerBoost lugs, thinnest at their 45 degree shoulders (**tight**) | 1.096 | smallest 1.096 (limit 1.0) | `CONTROLLER_POWERBOOST_LUG_TOP_HEIGHT`, `CONTROLLER_POWERBOOST_LUG_RIDGE_HALF_WIDTH` |
| Controller tray: solder joints on the back of the PowerBoost to its lugs (**tight**: the joint size is assumed) | 0.44 | 0.441 (limit 0.4) | `POWERBOOST_BACK_JOINT_RADIUS` |
| Controller tray: programming connector in its opening (**tight**: the housing size is assumed; measure the connector before printing) | 0.5 per side | 0.500 (limit 0.5); 2.14 above the deck (limit 1.5) | `CONTROLLER_PROGRAM_SOCKET_SIZE`, `CONTROLLER_PROGRAM_SOCKET_CLEARANCE` |
| Controller tray: panel behind the pocket of the programming header (**tight**) | 0.6 | 0.600 (limit 0.6) | `CONTROLLER_PROGRAM_RELIEF_DEPTH` |
| Controller tray: sheath of the USB charging plug in the deck opening (**tight**: measured on one cable) | 0.5 per side | 0.499 (limit 0.45) | `CONTROLLER_USB_PLUG_SHEATH_SIZE`, `CONTROLLER_USB_PLUG_MARGIN` |

Small printed holes usually come out narrower than drawn, and the first layers widen. Check on the
first prints: that an insert fits its hole (and that the hole is not too loose), that the keys go
into the front half, that the width of the first piece is 67.27 mm or less (item 16 of
[Design decisions](#design-decisions-to-review)), that an acrylic sheet slides into its grooves
and rests on the floor, that the driver board with its connectors slides
into the compartment, and that the connectors lie in their notches with clearance.

## Before ordering the boards

The LED, driver and controller boards are prepared for JLCPCB with assembly. Each board folder holds the Gerber zip
(`led_board_gerbers.zip`, `driver_board_gerbers.zip`, `controller_board_gerbers.zip`), the bill of materials (`bom_jlcpcb.csv`), the
placement file (`cpl_jlcpcb.csv`) and `fabrication_notes.txt` with the order details. Upload the
three files; read the notes.

| | LED board | Driver board | Controller board |
| --- | --- | --- | --- |
| Size | 119.8 x 59.5 | 62.4 x 40.0 | 62.4 x 40.0 |
| Layers | 2 | 2 | 2 |
| Thickness | **1.6 mm** | 1.6 mm | 1.6 mm |
| Solder mask | **white** | green | green |
| Silkscreen | black | white | white |
| Surface finish | lead-free HASL | lead-free HASL | lead-free HASL |
| Assembled side | front only (72 parts: 36 LEDs, 36 resistors) | front only (29 parts, 12 BOM lines) | front only (36 parts, 18 BOM lines) |
| Number needed | 2 per card row | 1 per card row | 1 |

- The LED boards were ordered at 1.6 mm (and have arrived), and the tray is designed for 1.6 mm. A reorder must also
  be 1.6 mm. The white mask reflects light inside the cavities of the tray.
- The notes say the LED board has no edge plating and no castellations, so JLCPCB's Economic
  assembly applies. Confirm on the order form that the option you choose offers white solder
  mask.
- **Not assembled:** on the driver board, **J1 and J2 (the chain connectors, fitted by hand)**, J3
  (UPDI header holes), J4 (LED link holes), J5 (UPDI pogo pads, on the back), SJ1 to SJ4 (solder jumpers), TP1
  to TP29 (test pads on the back), and R3 and R4 (do not populate). The BOM and the placement file do not list J1 to J5. On
  the LED board, the pads J1 and J2 are bare copper with no paste.
- On the controller board, J2 and J3 (pin headers, fitted by hand), J4 (wire holes), J5 (pogo pads) and the 12 test pads
  (TP1 to TP10, TP15 and TP18) are not assembled. The placement rotations of C1 and C9 (CP_Elec), U2, Q1 and Q2 (SOT-23) and U1 (TQFP-32)
  are community values and **unverified**. A reversed C1 is across the 5 V input and can overheat: check the polarity of
  C1 and C9, and of U1, U2, Q1, Q2 and D1, in the placement preview.
- **Check the connector you buy against the dimensions** of
  [Design decisions](#design-decisions-to-review), item 6: body 2.54 high, pin axis 1.27 above the
  board, header pins 6.0 beyond the body, socket body about 8.5 deep. The holes of the board are
  1.0 mm in diameter (23 plated component holes: J1 6, J2 6, J3 3, J4 8).
- **Check the orientation of every polarised part in the assembler's placement preview.** The
  rotation offsets in the placement files are community values that have not been confirmed on an
  order. For the LED board: all 36 LEDs (anode toward -y, cathode toward its resistor at +y). For
  the driver board: the footprints SOT-23, TQFP-32 and HTSSOP-16; the polarised parts are U1 to U6,
  D1 and D2.
- Confirm the stock of every LCSC part number in the BOM on the day of ordering. The notes list
  them: C2290 (LED) and C22775 (100 ohm) on the LED board; on the driver board C2052755 ATmega4808,
  C50506 DRV8833PWPR, C5446 XC6206P332MR, C64898 SM4007PL, C2286 red LED, and the capacitors and
  resistors listed in `pcb/driver_board/fabrication_notes.txt`. Extended parts carry a setup fee at
  JLCPCB.
- Any other white 0603 LED of at most 0.8 mm height could replace the LED without changing the
  board: the cavity roof is 1.4 mm above the board, so such an LED would still be 0.6 mm below it. The resistor value would then have to be checked against its forward voltage.
- Close the address jumpers on the driver board after delivery and before it is mounted (step 4
  of the [assembly](#assembly)). They are not assembled.
- The driver board copper was routed by the router in this project; look at the layout in KiCad
  before ordering. The board has 29 test pads and the three pads of J5 on the back, a front 5 V pour that
  reaches 0.3 mm from the bottom edge (around the J4 wire joints: take care not to scratch the mask there), and `test_points.csv` for a jig.

## Assembly

Do the steps in this order. A step done in a different order can make a later step impossible; the
reason is given where it matters.

1. **Glue the two halves together.** Dry-fit first: the keys of the back half go into the front
   half. Put glue on the joint faces and press the halves together on a flat surface with the
   rails down. Keep glue out of the grooves beside the joint. The joint runs
   through the rails too, so wipe off glue that squeezes out on the underside of the rails.
2. **Press in the 16 heat-set inserts** with a soldering iron: twelve from below into the holes in
   the floor under the card slots, flush with the underside; four from the back into the holes in the lugs of the driver
   compartment, flush with the lug face. The fit check assumes a tool 5 mm wide. The LED holes are
   only 0.2 mm deeper than the 3.0 mm inserts: press each insert in until it is flush with the
   underside and stop there. Plastic pushed up around an insert that stands above the underside
   must be cut flat, or the board will not lie flat. Do not use screws longer than 4 mm for the
   LED boards.
3. **Solder the two chain connectors to the driver board**, fitted from the component side, with
   the solder joints on the back. The board has no connectors in the factory assembly. Follow the
   advice of item 7 of [Design decisions](#design-decisions-to-review): the socket first; for the
   pin header, hold it at height by plugging it into the socket of another board, keep it square,
   solder one pin, check, then solder the rest. Trim the tails so that each joint is at most 2.0 mm
   long behind the board, so that it fits the solder relief. The socket goes on the left edge and
   the pin header on the right edge as seen from the component side (the silkscreen says "J1
   SOCKET" and "J2 PIN HEADER"). This has to be done before the board is mounted, because the
   joints cannot be reached afterwards. The [solder jig](#solder-jig-for-the-chain-connectors) holds
   two boards for this at the spacing of two neighbouring trays, with the sockets on pedestals and
   each pin header plugged into the socket of the other board. Without it, hold the header at height
   as described above.
4. **On the driver board, close the address jumpers** for this row (A0, A1, A2, on the back) and
   **solder the eight wires** (cut to about 48 mm): push each wire through its J4 hole from the back
   face and solder it on the component face. Trim each wire end so that the joint stands at most
   2.0 mm proud of the component face (the limit of step 3 for the connector tails). Do this
   before the board is mounted: the back face, where the wires enter, and the jumpers cannot be
   reached once the board is mounted.
5. **Lay both LED boards between the rails** with the tray upside down: LEDs toward the tray, both
   with the end marked **TO DRIVER** toward the driver end, and screw each down with six M2 x 4
   screws into the inserts. Board A goes at the driver end.
6. **Solder the four seam links** between the two boards on their back faces: each joins a TO
   FRONT pad P0 to P3 of board A to the TO DRIVER pad L0 to L3 of board B across the 0.8 mm gap.
   The other pads of board B stay unconnected.
7. **Slide the driver board into its compartment from the back**, components toward the box wall,
   with its chain connectors soldered on. The socket and the pin header lie in the notches of the
   side walls, and the solder joints lie in the reliefs of the compartment wall. Lay its wires into
   the wire window, the wire passage between the foot blocks and the gaps of the two cross rails;
   they are all open toward the box floor, which is the upper side while the tray lies upside down.
   The board slides in over the foot blocks, 0.5 mm above them. Then screw the board to the four
   lugs with four screws from the back.
8. **Solder the other ends of the eight wires** to the eight pads at the TO DRIVER end of LED board
   A, each wire to the pad of the same name. The names L0, P0, L1, P1, L2, P2, L3, P3 are printed on
   the back of the LED board beside the pads and on the back of the driver board next to the J4
   holes. The pads are reached from below.
9. **Build the other five card rows the same way**, and on the far-right row leave the pin header J2 off.
   Set the address jumpers as in [The seven trays in the box](#the-seven-trays-in-the-box).
10. **Slide 24 finished acrylic sheets into each card tray** ([Fitting](#fitting)).
11. **Build the controller tray** (below). Its steps include joining the seven trays and putting the battery in.
12. **Lower the seven trays into the box** as one block. Do not lift the block by one tray.

The eight wires can instead be soldered to LED board A on the bench before it is mounted
(step 5), because nothing has to be threaded through a closed opening. Every board can be
unscrewed and taken out again without cutting plastic. The driver board slides out straight
backward with its chain connectors and, once the wires are unsoldered at LED board A, with its eight
wires still in J4. The LED boards come out straight down.

The component face of the driver board stays open toward the back of the tray, so J3 (UPDI header
holes) can be reached from behind with the row out of the box. J5 (pogo pads) and the test pads are on the back,
which faces the tray, so they are used before the board is mounted.

### Controller tray

Nothing of this has been assembled. Do the steps in this order.

1. **Press in the twelve heat-set inserts** with a soldering iron. Back piece: four into the lugs of the compartment,
   four into the two bosses and two lugs of the PowerBoost from the front, under the deck, and two into the lower joint
   lugs from below. Middle piece: two into the joint bosses from its open
   back face. A straight iron reaches all of them.
2. **Glue the middle and the front piece** at the key joint, as the two halves of a card tray in step 1 of
   [Assembly](#assembly). Check that the tongue moves freely in
   its channel.
3. **Wire and mount the electronics in the back piece.** Both faces of the panel are open while this is done.
   - Solder the pin headers J2 and J3 to the controller board, from the component side. J3 has its pins pointing up past
     the top edge. Trim its tails so that each joint is at most 2.0 mm long behind the board. It must be on before the
     board is mounted. Program the board on the [test jig](#test-jig), or through the J5 pads on its back or through J3.
     To read the light level in the box later, solder a wire to TP2.
   - Bring the push button in under the deck from the front, above the lower joint lug, push it up into its hole **from
     below** and fit its nut **from above**. Put the light sensor into its seat from above, leads down through the lead
     hole. Solder a wire to each of their contacts, and solder wires
     to 5V, GND, USB and Bat of the PowerBoost. The two PowerBoost lugs stand behind the lower end of its
     board: keep each solder joint on its back at most 2.0 mm long and 2.2 mm across. Lead all wires back through the
     wire window.
   - **Solder the wires into J4 before the board is mounted:** insert each from the back and solder it on the component
     face. The PowerBoost goes to 5V, the GND beside it, USB and BAT, the button to B1 and the GND beside it, the sensor
     to LDR and the GND beside it. **Take care of the polarity of the supply: nothing protects the board against a swap.**
   - Check with a meter that 5V is not shorted to GND (the reading rises while the capacitors charge and does not stay
     near zero).
   - Slide the board into the compartment from the back and screw it to the lugs with four M2 x 4 screws. Bring the
     PowerBoost, connector up, straight back onto its bosses and lugs from the front, so that its joints pass beside the
     lugs, and screw it down with four M2 x 4 screws.
4. **Put the pack into the card part.** Pass the plug and the lead through the hole in the +Y side wall. Hold the tongue
   down with a finger nail and slide the pack in after them, oriented as under
   [Orientation of the battery pack](#orientation-of-the-battery-pack), until the tongue comes up and its lip stands in
   front of the end. The lip has no lead-in: the pack does not go in unless the tongue is held down. Lay the two wires
   into the notch.
5. **Join the seven trays** outside the box, the controller tray's back piece alone at this stage
   ([The seven trays in the box](#the-seven-trays-in-the-box)). The battery is connected after this, so that no connector
   is mated while the controller is powered.
6. **Close the joint.** Hold the card part about 35 mm in front of the back piece, push the plug into the socket of the
   PowerBoost from the +Y side, lay the slack of the lead behind the lower end of the pack and slide the card part
   back: the front edge of the deck goes under the lip of the slanted wall, the tenons go between the side walls and the
   lower joint lugs go over the pads. No wire may lie on a wall top, on a pad or between the panel and the ends of the walls.
7. **Fit the four joint screws** (M2 x 4): two from the back end, above the top edge of the controller board, and two from
   below, through the recesses in the middle piece into the lower joint lugs.

## Firmware notes

The firmware for the ATmega4808 is in `firmware/`, with its own `firmware/README.md`. It
has run on one driver board, on the test jig only. The controller board talks to the drivers over I2C; its firmware is in `firmware/controller/`,
with its own [README](firmware/controller/README.md), which also has its flashing command. The firmware README of the driver describes the register map, the I2C protocol and the scan timing; this file does
not repeat them. This section lists what the hardware fixes, and the pin tables were compared
with the board design by `firmware/tools/check_pin_map.py` (see [Status](#status)).

- **Controller:** ATmega4808 at 3.3 V. See `firmware/README.md` for the clock the firmware uses.
- **I2C:** SDA on PC2, SCL on PC3. The pull-ups are not on the driver board (R3 and R4 are not populated); they are on the
  controller board.
- **Programming (driver board):** UPDI through J3 pad 1 (board mounted) or J5 pad 1 (on the back, before the board is mounted; pad 2 is ground, pad 3 is 3.3 V on both). The
  3.3 V pad is the board's 3.3 V net. See `firmware/README.md` for how to connect it. The
  controller board is programmed through its J5 pads or its header J3; see the controller firmware README.
- **Address jumpers:** PF0 to PF2 read the jumpers. A closed jumper connects its pin to ground, so
  the pins need the internal pull-ups; a closed jumper then reads low and adds its value (1, 2 or
  4) to the address.
- **Drivers:** PC0 (nSLEEP) wakes all four drivers; the nFAULT outputs are joined on PC1. For each
  line, "high" input high and "low" input low drives the line to VM; the opposite drives it to
  ground; both low floats it. The combination with both inputs high is not used.
- **Slot to line pair.** Row slots 0 to 11 are slots 0 to 11 of board A, on the driver lines L0 to
  L3, with the pairs of the table in [Electrical overview](#charlieplexing). Row slots 12 to 23 are
  slots 0 to 11 of board B, with the same table and the driver lines P0 to P3 in place of L0 to L3,
  because board B is not turned around. In row terms: row slot `n` uses board slot `n % 12`.
- **How many slots at once, and why.** All twelve slots of a board share the same four lines, so
  slots can be lit at the same moment only when they use the same anode line. The hardware allows
  up to three slots of one anode line at once per board (nine LEDs conduct together). Only one line
  of a board is high at any time. Both boards can be driven at the same time, since the driver lines
  Lk and Pk are separate. The firmware lights one slot at a time; see `firmware/README.md`.

## Regenerating the files

Requirements: Python 3.12 or later, KiCad 10 and OpenSCAD 2021.01. The generators look for KiCad
and OpenSCAD in their default Windows install folders (`KICAD_DEFAULT_INSTALL_DIR` and
`OPENSCAD_DEFAULT_PATH` in `lit_card_tray/constants.py`); set the environment variables
`KICAD_INSTALL_DIR` and `OPENSCAD` to use other locations.

Set up the environment from `pyproject.toml`, in the project folder:

```
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
```

The `dev` extra adds pytest, pyright and PyMuPDF. None of them is needed to generate the files (use
`pip install -e .`). PyMuPDF only draws the copper, detail and schematic pictures in `pcb/*/renders/`; without it a board
build prints which pictures it skipped and leaves the ones in the repository as they are.

Then:

```
.venv\Scripts\python -m lit_card_tray.pcb.build led_board
.venv\Scripts\python -m lit_card_tray.pcb.build driver_board
.venv\Scripts\python -m lit_card_tray.pcb.build controller_board
.venv\Scripts\python -m lit_card_tray.mechanical.build
.venv\Scripts\python -m lit_card_tray.dividers.build
.venv\Scripts\python -m lit_card_tray.pcb.build test_jig
.venv\Scripts\python -m lit_card_tray.jig.build
.venv\Scripts\python -m lit_card_tray.coupon.build
.venv\Scripts\python -m lit_card_tray.solder_jig.build
.venv\Scripts\python -m lit_card_tray.bevel_jig.build
.venv\Scripts\python firmware\controller\tools\build.py
.venv\Scripts\python -m pytest
```

- `pcb.build led_board`, `pcb.build driver_board` and `pcb.build controller_board` write, for each board, the KiCad project,
  the Gerbers and their zip, the BOM, the placement files, the fabrication notes, the STEP and STL
  of the assembled board, `reports/` (ERC and DRC) and `renders/`; the driver board and the controller board
  also get `netlist.txt`, and the controller board build writes `test_points.csv` and `jig_pinout.md`. Every board build runs ERC and DRC and fails if either reports anything.
- Run the board builds first. The mechanical build reads the part positions from
  `pcb/*/placement.json` and the assembled board meshes, and checks them against the tray.
- `mechanical.build` writes `mechanical/cad/dimensions.scad`, the five STL files in `mechanical/stl/`, the
  intermediate meshes in `build/mechanical/`, `mechanical/cad/fit_report.txt`, and the pictures in
  `mechanical/renders/`. It then stops with an error if a fit check failed. It takes about a minute and a
  half. It deletes every other `.stl` file in `mechanical/stl/`, so keep STL files of your own elsewhere;
  slicer projects (`.3mf`) saved in `mechanical/stl/` are left alone.
- `dividers.build` writes the three DXF files to `mechanical/dxf/` and the picture
  `mechanical/renders/divider_sheets.png`, then reads the files back and checks them.
- `pcb.build test_jig` writes the files of the test jig PCB listed under [What is where](#what-is-where). Like the driver
  board, it applies stored routes (see below).
- `jig.build` reads `pcb/driver_board/test_points.csv` and `placement.json`, checks the plan of the spacer, writes
  `mechanical/jig/test_jig_spacer.scad`, exports `mechanical/jig/test_jig_spacer.stl` with OpenSCAD, checks the mesh and
  draws the two pictures in `mechanical/jig/renders/`. It stops with an error if a check failed. The export takes about
  a minute and a half. Run it again after a driver board build that moves a contact, a hole or a connector.
- `coupon.build` writes `mechanical/cad/insert_fit_coupon.scad`, exports
  `mechanical/stl/insert_fit_coupon.stl` with OpenSCAD, checks the plan and the mesh and draws two pictures
  (`insert_fit_coupon_top.png` and `insert_fit_coupon_bottom.png`) in `mechanical/renders/`. The coupon is a small test print with insert holes of 2.6 to 3.1 mm in the four
  orientations in which the printed parts have them. It stops with an error if a check failed.
- `solder_jig.build` reads `placement.json` of the driver board and the controller board, checks the plan of the
  [solder jig](#solder-jig-for-the-chain-connectors), writes `mechanical/cad/solder_jig.scad`, exports
  `mechanical/stl/solder_jig.stl` with OpenSCAD, checks the mesh and draws `solder_jig.png`, `solder_jig_in_use.png` and
  `solder_jig_junction.png` in `mechanical/renders/`. It stops with an error if a check failed.
- `bevel_jig.build` checks the plan of the [bevel sanding jig](#bevel-sanding-jig), writes
  `mechanical/cad/bevel_jig_parts.scad`, exports the seven `mechanical/stl/bevel_jig_*.stl` with OpenSCAD, checks the
  meshes and draws `bevel_jig.png`, `bevel_jig_exploded.png` and `bevel_jig_section.png` in `mechanical/renders/`. It
  prints one PASS or FAIL line per check and stops with an error if one failed.
- `python -m pytest` runs the tests. Most tests of the mechanical model need the STL files of the LED, driver and
  controller boards: in a fresh clone they are skipped until those three boards have been built.

The KiCad project files are generated, and a build overwrites them. To edit a board by hand in
KiCad, copy the `pcb/` folder somewhere else first. The firmware is not generated; its build
commands are in `firmware/README.md`.

To look at the model, open `mechanical/cad/row_assembly.scad` in OpenSCAD. Its parameters (`part`,
`show_cards`, `show_box`, `show_lid`, `show_neighbours`, `explode`) are described at the top of the
file; `show_neighbours` also draws the back piece of the tray body and the driver board with its
chain connectors of the neighbouring rows, one row pitch to each side, so that the mated connectors
can be looked at. To look at one printable piece, open `mechanical/cad/tray_piece.scad` and set `piece` to
`"back"` or `"front"`.

### Driver board routing

The tracks of the LED board are written directly by its generator. The driver board is routed by
the router in `lit_card_tray/pcb/router/`. The result is stored in
`lit_card_tray/pcb/driver_board/routes.json` together with a hash of everything it was made from
(placement, netlist, net classes, design rules, via size, outline). A normal build applies the
stored routes and never runs the router. After a change to the placement, the netlist or the design
rules, the stored routes no longer match and a normal build stops with an error. Route the board
again (this takes about ten minutes; 567 s for revision B):

```
.venv\Scripts\python -m lit_card_tray.pcb.build driver_board --reroute
```

The controller board is routed the same way; its stored routes are in
`lit_card_tray/pcb/controller_board/routes.json` and `pcb.build controller_board --reroute` routes it again. Its stored
routes also depend on its silkscreen texts, which keep vias away from the labels.

The router input of the driver board also holds fixed tracks: front-layer tracks from U1 pins 18 and 19 to C7 and from
pins 28 and 29 to C6, laid before routing (`lit_card_tray/pcb/driver_board/fixed_tracks.py`). The router routes around
them, and the reroute step stores them in `routes.json` with the routed copper.

The router input of the driver board adds a strip on the back above the middle pad of J3 that other nets' tracks leave free (so that
the pour around that pad stays joined to the rest of the back pour), and the reroute step splits any track on whose middle another
track of its net ends, dropping repeated pieces (`lit_card_tray/pcb/driver_board/junctions.py`). The pour on the front layer reaches 0.3 mm from the bottom edge;
the router's plane area (the back pour) stops at 4.5 mm. `POUR_NETS` in `lit_card_tray/pcb/driver_board/rules.py` says which layer
carries 5 V and which ground; to swap them, exchange the two there, set `PLANE_TRAVEL_COST` (5 front, 10 back routed cleanly with 5 V on the back), then reroute.

`--unrouted` stores an empty route set instead, so that the board is built without tracks; the DRC
then reports its unconnected items.

The test jig PCB is routed the same way. Its stored routes are in `lit_card_tray/pcb/test_jig/routes.json`, and this
routes it again (about ten minutes; the router's search limits are raised for this board):

```
.venv\Scripts\python -m lit_card_tray.pcb.build test_jig --reroute
```

Its router input keeps copper away from the antenna of the Pico (x 91 to 100, between its rows of pins) and reserves thirteen
rectangles on the back for ground only (`TEST_JIG_GROUND_CORRIDORS` in `lit_card_tray/constants.py`). Three keep the back
pour joined across the bundles of signal tracks. The other ten link ground pads in pairs, so that the pour around each
of these pads reaches a second ground item: KiCad's DRC reports a pad whose thermal spokes reach only an isolated piece
of pour as a starved thermal. After moving parts, check that the corridors still run between the pads they link.

## Making a release

The release archive has only what is needed to build the hardware: the STL files, the laser drawings of the sheets, the Gerbers, parts lists and placement
files, the compiled firmware of the driver and controller boards, the test jig software with its PC tools, short instructions and the licenses. It is written to
`dist/`, which is not in the repository. To regenerate everything and pack it:

```
.venv\Scripts\python -m lit_card_tray.release.build --version 1.1.0 --rebuild
```

Without `--rebuild` it packs the generated files as they are, and stops with a list if any are missing. Both ways compile
both firmwares, so they need the AVR toolchain described in [firmware/README.md](firmware/README.md). The WiFi credentials
of the test jig (`wifi_config.py`) and its key (`firmware/test_jig/local/`) are never packed. Then create a GitHub release with the tag `v1.1.0` and attach the
`.zip` and `.zip.sha256` files from `dist/`.

## Checks

The fit report groups its lines under these headings; each line is measured on the exported meshes
or the built KiCad files and compared with a named limit or with the layout's value.

- **Printed pieces (the two STL files as written):** each STL file is watertight, one solid,
  with the bounding box the layout gives; widest unsupported span;
  every horizontal bridge is one the design contains; every horizontal patch is anchored; sloped
  overhangs are only the tops of the round horizontal holes; the floor underside and the top of the
  wire window are one patch each, at their places, with their areas printed on support, and the
  space under each is open down to the bed; the area standing on the bed; each piece fits the 256 mm
  build volume.
- **Joints:** the gap on the cut, also in the two side rails; the halves overlap when moved along X
  by more than the gap; the keys engage; the key of the back half reaches past the cut of the front
  half; smallest distance between the halves.
- **Box envelope and cards:** every part lies inside the box; clearances to the box walls; the width
  of the tray in the row pitch; the lid clearance over a pile of ten cards (at least 3.0), the
  only lid limit; the clearances over a full slot of twenty cards and over the most upright single
  card are reported as measurements; the back card of slot 0 clears the box wall.
- **Nothing visible from the top beside the card slots:** sections below the wall tops against the layout's plan;
  vertical rays over the back and front decks hit the opaque body; the plan view between the decks
  shows only side walls, sheet grooves and the card bin; the grooves in the plane of the wall tops.
- **Divider sheets:** one per slot; in place they overlap nothing (tray, cards, LED boards, lid); the tip of each is
  within 0.1 of the wall top; each bottom edge rests on the ledge and on the groove ends; each slides out along the
  lean without touching the tray or another sheet.
- **LED boards in their compartment:** gaps to the rails; contact with the floor; boards and the tray
  do not overlap; the tray on the box floor, with the whole underside of the rails, foot blocks and lug
  feet resting on it; LEDs and resistors against the cavity walls and the tray above; seam links touch both
  pads; every screw and insert is at its position, with its engagement, its tip clearance, its
  head clearance to the box floor and the plastic wall around the insert; each board can be put in
  and taken out straight from below.
- **Controller tray and controller board:** the three STL files are watertight, one solid each, fit the build volume and
  have only the expected overhangs and bridges; the keys of the glued joint engage; at the screwed joint the pieces do
  not overlap, the card part slides 40 mm away from the back piece with the pack in it, no vertical ray passes the seam,
  and the screws, inserts and screwdriver path are clear; the slits of the grille are open along their slant, closed to
  a vertical ray and outside the solid zones; the board's clearances, lugs, screws and solder joints and its straight
  way in from the back; J4 on the holes of the driver board's J4 and its wires running straight back into the chamber;
  the holes and outline of J3 in the board file against the layout; the programming opening (walls, clear to the top, at
  least 2.0 mm of plastic to the back end, the panel and every other opening, the bridge behind it at most 12 mm); the
  connector in it (at least 0.5 mm from the tray, overlapping nothing, not past the board's component face, at least 1.5 mm above the deck, at least 4.0 mm of
  pin inside it); the pin tips at least 1.0 mm below the top and the header at least 0.5 mm from the tray as the board
  slides in; the programming pocket (depth, at least 0.6 mm of panel left, reach round each hole, at least 0.5 mm from
  the PowerBoost bosses, lugs and gussets, the insert holes, tenons and wire window); room for the button body and the sensor wires; room for an iron over the PowerBoost inserts; the walls of the two PowerBoost lugs, their room to the solder joints
  on the back of the board and to the wires below; the pack held in its bay,
  sliding in with the tongue bent and blocked with the tongue up; the plug going into its socket with the card part slid
  forward; and the lip and the wires within the spare width of the box.
- **Driver board in its compartment:** gaps to walls, foot blocks and ceiling; the wire passage
  between the foot blocks is open below the floor underside from the back end to the LED board
  compartment; parts
  against the ceiling, the tray's back plane and the box wall; the board rests on the four lugs;
  screws and inserts as above; the board goes in straight from the back, with its parts, link holes,
  chain connectors and solder joints; widths of the wire window and rail gaps; J4 holes and LED
  board pads inside the openings; eight wires, each touching the pads of its net, with clearances to
  the tray, the box floor, each other and the openings; soldering access to the pads from below.
- **Chain connectors on the driver board and the openings they use:** the connector models against
  the layout's boxes; the pins stand out of the side face by the layout's amount, the socket entry face
  stands out by the layout's amount and by no more than the recess of the pin header body face less 0.2 mm, and the pin header body lies inside the
  side face; the socket body in its notch with clearance below, above, to the roof and to the end of the notch, and the pin header body in the driver compartment with its distance to the tray; the
  twelve solder joints clear the tray; the notches are open to the back over the whole height and
  through the side wall, with the layout's bottom, end wall and roof; the solder reliefs have the
  layout's top and bottom and a free run through the wall; the driver screw heads clear the
  connectors.
- **Chain of rows: two rows side by side:** at the row pitch, and with the trays touching: how far
  the pins reach into the socket and how far from its closed end, the pins on the axes of the socket
  contacts, the gap between the connector bodies, and the clearances of the pins and of both
  connector bodies to the trays and the driver board.
- **Tool access:** a 4.0 mm path to each driver screw head from the back and to each LED screw head
  from below; a 5.0 mm path to each insert hole for pressing in the inserts.
- **PCB cross-checks:** board sizes, mounting holes, pads and holes (the J4 holes and the LED board
  pads) and the chain connector holes in the KiCad files against the layout; parts at their layout
  positions; every LED and resistor inside its cavity; the board STL files contain every body listed
  in `placement.json`; the board models against the tray, screws, box wall and each other; the
  imported connector models against the layout's boxes.
- **Interference:** overlap volume between every pair of part groups (tray, boards, chain
  connectors and their joints, wires, links, screws, inserts, cards, box).
- **Clearances and dimensions, printed parts:** the layout's values and the volumes and masses.
- **Findings** are reported and are neither a pass nor a failure: bridges by print height, what
  needs support, and the pins in the socket with all the side slack in one gap.

**Drawing checks** (`python -m lit_card_tray.dividers.build`): each DXF file is read back and checked for version,
units, layers and colours, closed rectangles and sizes.

**KiCad ERC and DRC** run in every board build. The **board checks** of the project cover, for the
LED board: outline, LED and resistor positions, pads, vias, the 45 degree steps of the P lines,
silkscreen outside the cavity region, silkscreen clearance and pad labels; and for the driver board:
outline, edge keep-out, the link strip along the J4 edge, heights and sides of the parts, the chain
connector holes, link holes, the J5 pogo pads (on the back), the test pads (positions, nets, layers, a pitch of at least 2.54 mm,
at least 3.5 mm from the centre of every J1 to J4 hole and mounting hole, none in the link strip), courtyards, track widths, vias,
silkscreen, the repository address on the back (`check_repository_text`: once, mirrored, clear of pads, holes and other back texts), copper pours (the 5 V pour on the front down to 0.3 mm, the ground pour on the back to 4.5 mm) and the stored routes. The driver board check `check_chain_supply_pour_pieces` requires that on the front layer the 5 V pads J1.2, J1.5, J2.2 and J2.5
touch one and the same piece of the pour, and on the back layer the ground pads J1.1, J1.6, J2.1 and J2.6 touch one and the same piece. The build also
computes the DC resistance of the two supply rails (J1 to J2) and of the decoupling paths of the four drivers
(`lit_card_tray/pcb/resistance.py`, paths and limits in `lit_card_tray/pcb/driver_board/supply.py`); `check_supply_resistance` fails the
build if a path exceeds its limit (each rail 1.25 times its revision B value, each kind of driver path 2 times the largest revision A value of
the four drivers, both rounded up to 0.5 milliohm), and the values are written to `pcb/driver_board/reports/supply_resistance.txt`. Every build also writes `test_points.csv` from the built board. The impedance study of the decoupling (see
[Decoupling and supply impedance](#decoupling-and-supply-impedance)) is a one-off calculation and is not run by the build.

For the controller board the board checks cover: outline, edge keep-out, the netlist against the design, parts on the
front within the height limit, J2 equal to the driver board's, J2 and J3 the only pin headers, J3 with its holes at the
places of the driver board's J3, on the programming nets and with its pins past the top edge, the orientation of polarised parts,
the J4 holes on those of the driver board, every test pad and J5 pad on the back under the jig pin of the driver board's
contact of the same name, only ground copper on the back within 1.2 mm of each jig pin that has no pad, nothing past the left edge, through-hole joints
over the openings of the compartment wall or the programming pocket, courtyards, track widths, pours, the stored routes, and the copper resistance
of the supply paths, per path and as a voltage drop at 1.8 A. The layout checks of the programming header
(`lit_card_tray/layout/check_program_header.py`, run with those of the controller tray) hold the same limits against the
layout's boxes.

For the test jig PCB the board checks cover: outline; the 32 pogo pads at the contact positions the spacer uses, on their
nets, with a 1.2 mm hole and a 2.0 mm pad; the six screw holes at the insert holes in the underside of the spacer, with
copper kept clear on both faces; nothing but pogo pins and screw holes under the spacer; no copper under the antenna of the Pico; the four feet clear
of every pad, hole and screw head, with the centre of the board under test and the insert H4 inside the outline through
the four feet, so that the jig does not tip when a board is pressed down; every pad through-hole; every placed part named
in the References column of `bom_digikey.csv`, except the pogo pins (bought separately), the screw
holes and the Pico; nothing taller than 8 mm in the path of the USB plug; nothing under the J2 pins of the board under
test tall enough to reach them; the netlist against the design, with the Pico
pins against the published pin map; a 3D model for every part except the screw holes, with each model file present;
track widths; edge clearance; references; and the stored routes.

The **spacer checks** (`python -m lit_card_tray.jig.build`) cover: one guide hole per pin, each at the position computed
again from `test_points.csv`; at least 0.7 mm of plastic between any two cavities, between a cavity and an outer face,
and above or below each closed cavity; the guide holes at least 0.7 mm inside the pocket and the insert holes at least
1.0 mm from the outer faces; a pin compression of 0.3 to 0.8 of the stroke and a pocket shallower than the board; the
pin's barrel and plunger narrower than the guide hole, its flange smaller than the counterbore in both diameter and
depth, and its tail narrower than the PCB hole and longer than the PCB is thick; every insert hole open to one face only,
deeper than its screw reaches, at least as deep as the insert and with 0.7 mm at its closed end; the spacer inside the jig PCB; every relief inside the pocket; and a
watertight mesh of the planned size. The tests also probe the exported STL: it must be open at every guide hole, every
insert hole and the J4 wire slot, closed at the end of every insert hole, solid at a list of points that must hold
plastic, and within 5 mm3 of the planned volume.

The **solder jig checks** (`python -m lit_card_tray.solder_jig.build`) cover: at least 1.0 of post wall round every
insert hole, a hole deep enough for the insert and the screw, and at least 1.0 of plastic below it; posts and pedestals on
the base plate, the posts clear of each other and 1.0 clear of the pedestals; `SOLDER_JIG_PEDESTAL_GAP` between -0.3 and
0.3; each pedestal top that gap below the underside of the socket body, its flat top inside the body's outline, and 0.5
clear of the neighbouring board's pin header body; the header pins on the axes of the neighbouring socket and as deep in
it as in two trays; every part with a height on the component face of a driver board or a controller board, the
controller board's programming header J3 among them, in either position, 1.0 clear of every post and at least 0.5 clear
above any pedestal under it; at least 5.0 more free height than the driver board's part height; and the engraved names on
the base, 1.0 clear of posts and pedestals (their widths are estimated). On the exported mesh: one watertight solid of
the planned size; in every post a wall and a blind insert hole, empty just above its planned bottom; the height of both
pedestals, measured to within 0.05; and empty space under the middle of each board.

The **bevel sanding jig checks** (`python -m lit_card_tray.bevel_jig.build`) cover, at every angle setting: the finished
tip within 0.15 of the paper and the finished length within 0.3 of 57.2; the COARSE pass 0.10 to 0.25 shallower than the
FINE pass; everything but the feet and the sheet at least 1.5 above the paper; the carrier clear of the cross bar; the
material between and around the index holes; at least 2.0 of screw thread in every insert; at least 1.0 of plastic
around every insert hole; the spring's preload, clearance and estimated bending stress; the play of the blank between
the spring blocks; the width over the feet; and at least 1.0 of wall beside every counterbore. The tip and length are
those of a carrier pressed down, and the length with the carrier left centred in its screw holes is printed for
information. On the exported meshes: closed solids, one of the planned size for each of the five parts; in the assembled
jig with a blank no overlap other than the spring's designed deflection, and nothing below the paper except the part of
the blank to be sanded away; the cross bar on the print bed and no edge of the base's side outline overhanging more than
45 degrees from the vertical (the holes and the spring bar's screw seats are printed as bridges and are not measured);
the holes of the sides measured where the insert and the pivot need them; for every screw a clear path for its shank,
head and screwdriver, solid material under its head, the cheek screws resting on the bottoms of their holes, and every
insert hole empty and open. The words of the stop bars, seen from above their faces, are compared with plain references
of COARSE and FINE, and must stand on the faces, centred within 0.5, inside their margins and with capitals 5.5 high. On
both sides of the base every engraved number, seen from outside, is compared with a plain reference of it, and must be
joined by its line to its own hole; the depth of the engraving, the width of the lines, the digit height and the margins
are measured.

`tests/test_jig_micropython.py` runs the Pico program of the test jig, unmodified, under a real MicroPython against the
same simulated boards as the CPython tests, and compares the reports of the two. It needs the `unix` or `windows` port of
MicroPython (1.22 or later): set the environment variable `MICROPYTHON` to the executable, or put `micropython` on PATH.
Without one the tests are skipped. They do not replace a run on the Pico: `machine`, `rp2`, `network` and sockets are
fakes, and the PC ports use double-precision floats.

The **test jig software** is also checked by `tests/test_jig_firmware_*.py` and `tests/test_jig_tools_*.py`: whole test runs
against simulated driver and controller boards with injected faults, the identification of the board, the pin handling
against fake `machine` and `rp2` modules, the signed HTTP server, the flash writes, the program update and rollback,
the PC tools against that server, the deploy script, the pin and slot tables against the two `jig_pinout.md` files and
the charlieplexing table above,
and a compile of every device file with `mpy-cross` (skipped when WSL or that program is missing). None of
this runs on the real hardware.

### What has not been verified

Apart from the LED boards, which the owner has powered, and the test print of the tray (earlier geometry, before the
foot blocks), nothing on a real part has been tried. In particular:

- how much light a lit sheet puts on the cards, how much reaches the neighbouring slots, and which of the two finishes
  is better;
- whether the acrylic sheets fit their grooves as cut (thickness and width of the cut), stand still, and whether the
  bevel can be sanded accurately by hand;
- whether the soldered LED boards clear the box floor with 0.3 mm under the tallest joint;
- whether the heat-set inserts fit their holes and hold;
- whether the printed pieces come out at the drawn size (width, the joint gap, the connector
  notches);
- whether the back half (with the foot blocks) and the front half (on its rails alone) stick to the
  bed without adhesive (on the test piece, which had no foot blocks, the rails lifted from the bed
  in places and bed adhesive mostly fixed that), whether the support under
  the floor prints, can be removed and leaves a usable surface, and whether the wire window top
  prints well with or without support;
- the glue joint, which is cut through the rails and the keys;
- whether the real connectors have the assumed dimensions (one supplier drawing of a pin header
  was compared, no drawing of a socket, and no real part was measured), and whether the pins mate
  with the sockets as drawn;
- whether the pin header can be soldered square, with 2.15 mm of its body on the board (0.5 mm in revision A);
- the J4 solder joints and wire ends on the component face of the driver board: the fit model does
  not include them (the parts envelope on that face is 6.025 mm deep and the tray's back end lies
  0.525 mm beyond it), and the limit of 2.0 mm proud of the face is only an instruction to the
  assembler;
- whether the pogo pads J5 and the 29 test pads work with the test jig: neither has been made and no pad has been touched with a
  pogo pin; the pad positions in `test_points.csv` come from the design and the 3.5 mm and 2.54 mm distances are the project's
  own rules;
- the test jig itself: whether the pogo pins match the seller's drawing and what stroke and spring force they have, whether
  they slide in the printed 1.8 mm guide holes and stand square, the pin compression with real
  print and board tolerances (1.0 mm drawn, of at most 2.0 mm of travel), the inputs of the 74AHC541 at 4.6 V (taken from its data
  sheet), and the current reading across R20;
- the reading of "left edge" and "right edge" (see
  [Design decisions](#design-decisions-to-review), item 4);
- whether the seven trays can be plugged together and lowered in as one block;
- the controller board: none has been made. Not tried: the switch-on and switch-off of the 5 V rail (simulated
  only), the inrush, the sleep current, the capacitor leakage, the light sensor and its thresholds, the bus at 400 kHz,
  fitting the button from below, soldering the J4 wires, the supply current of 1.5 A and the bench load test, the battery, the charger and the gauge, programming
  and testing on the jig, and the placement rotations;
- the controller tray as a printed part (the back and middle piece of an earlier version were test-printed to check
  their fit; the present version has not been printed): whether the real pack fits its bay, the length of its lead and the size of its
  plug (the service step needs about 110 mm of lead from the sleeve), whether the printed tongue holds the pack and
  survives bending, whether the grille prints cleanly, whether the support under the foot blocks comes off, whether the
  lower joint screws hold, and whether the card part slides off and on with the wires in place;
- reflashing in place: the size of the real dupont housing (2.54 x 7.62 x 14.0 mm is assumed; measure it before
  printing), whether it goes down the opening onto J3 and can be gripped and pulled off, whether the thin wall behind the
  pocket prints, and programming through J3;
- the power figures: the resistance of the board and the contacts, the current drawn and the
  voltage drop along the chain are estimates;
- whether the seam links and the wire joints can be soldered as the model assumes;
- the rotation offsets of the placement files (see
  [Before ordering the boards](#before-ordering-the-boards));
- the firmware on the real boards, and the I2C bus with several rows.

### Assumptions the fit checks rest on

The fit checks assume the following (listed in the notes at the end of `mechanical/cad/fit_report.txt`):

- the chain connectors have the dimensions of the constants in the section `CHAIN CONNECTORS` of
  `lit_card_tray/constants.py`: body height 2.54 mm above the board, pin axis 1.27 mm above it,
  pins 6.0 mm long beyond a body 2.54 mm deep, a socket 8.51 mm deep, and 2.0 mm of room (radius
  1.0 mm) behind the board for each solder joint;
- the pads reached from below are soldered with a fine iron tip held **upright**: a column under
  each pad, grown by **1.0 mm** at each side, straight down to the box floor must be free; an iron
  held at a slant is not tested;
- the tool that presses in an insert is **5.0 mm** wide and **10 mm** long (the path along the hole
  axis outside the hole);
- the path for the screwdriver is **4.0 mm** wide;
- each solder joint on the back of the PowerBoost, beside its two lugs, is **2.2 mm** across and stands **2.0 mm** out of
  the board;
- the housing of the 3-pin female connector on J3 is **2.54 x 7.62 x 14.0 mm**, and J3 has the body and pin dimensions
  of the chain's pin header;
- the side clearance of the tray in the box is the design value (0.15 mm at each side); the seven trays are lowered in
  as one block, so the squish of the first layer and the printer's error may use 1.18 mm in total over the seven trays;
- two surfaces of a card tray count as printed on support (the floor underside and the wire window top), and on the
  controller tray the faces of the two foot blocks of the back piece; a printer that bridges 21 mm may leave the
  wire window tops of the card tray unsupported;
- the mass figures use the density of PETG, 1.27 g/cm3.

## License

Copyright (C) 2026 Brian Boucher. [LICENSE](LICENSE) lists exactly what each license covers.

- **Software** (`lit_card_tray/`, `firmware/`, `tests/`): [GPL-3.0-or-later](LICENSES/GPL-3.0-or-later.txt).
- **Hardware** (`mechanical/`, `pcb/`): [CERN-OHL-S-2.0](LICENSES/CERN-OHL-S-2.0.txt). If you pass on
  a changed design, or things made from it, you must offer its sources under the same license.
- **KiCad library parts** (`pcb/lib/` and the footprint data copied from it): [CC BY-SA 4.0](LICENSES/CC-BY-SA-4.0.txt),
  see [pcb/lib/README.md](pcb/lib/README.md).
- **Open source hardware logo** on the boards: designed by Macklin Chaffee, under a Creative Commons Attribution-ShareAlike
  license. It says that the design meets the [Open Source Hardware
  Definition](https://oshwa.org/resources/open-source-hardware-definition/). The boards are not certified by the Open Source
  Hardware Association.
