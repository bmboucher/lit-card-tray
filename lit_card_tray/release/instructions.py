"""The README.txt of the release archive."""

import string

from lit_card_tray import constants
from lit_card_tray.dividers import plan
from lit_card_tray.layout import profile

_TEMPLATE = string.Template("""\
Lit card tray insert for board games, release $version
========================================================

A 3D-printed card tray with a light under each card slot, with its circuit boards
and firmware. This is an unofficial fan-made project, not affiliated with or
endorsed by any game publisher. It is sized for one particular box and card
size: check the dimensions on the project page before you make anything.

Status
------
This is an untested design. The owner has received the LED boards (1.6 mm) and
powered them. In that first light test, with cards in a slot of the earlier tray,
almost no light reached the top of the slot. The card tray was then changed to
use the acrylic sheets described below. On 2026-12-29 the owner had ordered ten
sheets of each of the three drawings in 3 mm clear acrylic, due in about two
weeks; they have not been received. Nothing has been cut-tested, the changed tray
has not been printed and no sheet has been lit. The owner has printed a test
piece of an earlier geometry of the card tray. The test jig has been ordered; it
has not been assembled or used.
The back and middle piece of an earlier version of the controller tray were
test-printed to check their fit; the present version has not been printed. The
driver board and the controller board have not been ordered. No firmware has run
on hardware. The checks of the design were made by software on the generated
files.

Source, full documentation and assembly
---------------------------------------
$repository_url
Read "Printing", "Before ordering the boards" and "Assembly" in its README
before you start. The parts that are not in these files (inserts, screws, wires,
connectors) are listed there. The corresponding source of this release is there.

Changes between releases
------------------------
The changes between releases, including the revision of each board, are listed
in CHANGELOG.md.

What to make
------------
The box holds six card trays and one controller tray.
- 3D print, per card tray: tray_back_body.stl and tray_front_body.stl in
  print/stl/.
- Laser cut: $sheets_per_row sheets per card tray, $sheets_in_box for the six card trays, plus
  spares, from the drawings in laser/ (section 2).
- 3D print, once: the three controller_tray_*.stl files in print/stl/.
- 3D print, once, for the sanded bevel: the seven bevel_jig_*.stl files in
  print/bevel_jig/ (section 2; five parts and the words of the two stop bars),
  with 8 M2 heat-set inserts (3.0 mm long) and 8 M2 x 4 mm screws.
- Boards: 2 LED boards and 1 driver board per card tray, and 1 controller board.
- Controller tray hardware: 12 M2 heat-set inserts (3.0 mm long) and 12 M2 x 4 mm
  screws.
- The solder jig for the chain connectors is optional: print/solder_jig/solder_jig.stl,
  with 8 M2 heat-set inserts (3.0 mm long) and 8 M2 x 4 mm screws (section 3).
- The test jig is optional.
Join all seven trays outside the box and lower them in as one block. The driver
board of the far-right card tray (seen from the back of the box) has no pin
header J2. The addresses of the driver boards and the assembly steps are in the
README of the project.

1. Printing
-----------
Each half of a card tray is one object, printed in one material:
tray_back_body.stl and tray_front_body.stl. The owner prints in PETG; the tray
must be opaque. The two halves are glued together.

Print controller_tray_back_body.stl, controller_tray_middle_body.stl and
controller_tray_front_body.stl each as one object. The back piece lies deck down
as exported and needs support only under its two foot blocks. The middle and
front pieces need none. The middle and front piece are glued; the back and middle
piece are screwed together.

Keep the orientation as exported (each piece stands as it does in the box, except
the controller tray's back piece, which lies on its deck). Supports are needed
only where the "Printing" section of the main README says so; follow it and check
the sliced preview.

2. The acrylic divider sheets (untested)
----------------------------------------
The dividers between the card slots are clear $thickness mm acrylic sheets, $width x $length mm
finished. Each stands in two grooves of the side walls over the LEDs of one slot.
Light enters its bottom edge, travels up inside the sheet and leaves at the top
onto the front of the pile of cards behind it (the pile toward the driver end).
You need $sheets_per_row sheets per card tray, $sheets_in_box for the six card trays;
order some spares.

Two finishes of the top edge are being tried. How well either one lights the
cards is an estimate, not a measurement, so order a few sheets of each and try
them in a tray before ordering all of them.

  laser/$bevel_file
    For the sanded bevel. The blank is $width x $blank_length mm: $allowance mm extra length at
    the top edge, which sanding removes.
$band_files
    For a matt band: square top, $width x $length mm, with an area-engraved band of the
    named height on one face, starting $band_inset mm below the top edge.
    These trial sheets stand about $square_rise mm above the wall tops, which does not
    matter: the lid is $lid_gap mm above the wall tops.

Ordering (the owner's choice of supplier is Ponoko): $thickness mm clear acrylic. The files
are AutoCAD 2007 DXF in millimetres, with the cut outline in blue on layer CUT
and the engraving outline in gray on layer ENGRAVE_AREA. At upload, assign
cutting to the blue colour and area engraving to the gray colour, and confirm in
the online proof that the band is shown filled. The drawings are not compensated
for the width of the cut: Ponoko states about 0.2 mm for $thickness mm acrylic, so the
parts come out about 0.2 mm smaller, which the fit allows.

Finishing. Leave the bottom edge as cut. The front face is the face the next
pile leans on; the rear face is the face toward the lit pile.
- Bevel: sand a $angle degree bevel on the top edge, sloping down from a tip at the
  rear face to the front face, which ends $drop mm lower. The tip is $length mm above
  the bottom edge. Cover the bevel with reflective foil tape.
- Matt band: the band is on the front face. Cover the band and the top edge with
  reflective foil tape.

Bevel sanding jig (untested). It holds one sheet at 25, 30, 35, 40 or 45 degrees
to the sandpaper and stops the cut at the finished length.
Print the files of print/bevel_jig/ as exported; none needs support. The
base lies upside down, the flat tops of its sides and its cross bar on the bed.
Each screw seat of the spring bar is a ring 1.1 mm wide that the printer bridges
over the 4.6 mm counterbore.
The words COARSE and FINE are separate files, bevel_jig_stop_bar_*_text.stl,
raised 0.6 mm from the bars, in a second colour. Load each bar and its _text file
together as one object with two parts, so that they keep their common
coordinates. With a multi-material printer assign the second filament to the
_text part; with one filament, change filament after the last layer of the bar
and before the first layer of the text: with 0.2 mm layers the bar ends with the
layer that tops out at 5.0 mm, and the text is the three layers above it, up to
5.6 mm. Keep anything taller than the bars off that plate. The colour is only
for reading the label: the bars work without the words.
Press two inserts into each side face of the carrier and four into its flat face.
First screw the spring bar and one stop bar (COARSE or FINE) onto the flat face.
Then put the carrier between the two sides of the base, that face down, and fit
two screws at the pivot and two at the wanted angle. The stop bar can be changed
later without taking anything apart. The spring bar screws are 3.5 mm from the
inner face of the sides: reaching them in the assembled jig needs a precision
screwdriver with a thin shaft.
To set the angle, use the numbers engraved on each side of the base: a line joins
each to its hole. Remove the two screws in the arc-shaped recesses, loosen the
two pivot screws, tilt the carrier until the insert shows in the wanted hole,
refit, press the carrier down and tighten all four. Press it down: the screws
have 0.2 mm of play in their holes, and the jig is designed for the carrier at
the bottom of that play. A carrier tightened in the middle of it stands 0.2 mm
higher and the sheets come out up to about 0.5 mm longer, which does no harm:
such a sheet only stands that much higher against the wall tops.
To sand, lay wet-and-dry paper at least 100 mm wide on a flat plate and wet it.
Slide a sheet in from the front, under the spring bar, until it meets the stop
bar. The face against the carrier becomes the rear face, the one with the tip.
Stroke until the front feet touch and the paper stops cutting. Sand all sheets
with the COARSE bar and coarse paper first, then all with the FINE bar and finer
paper. With the carrier pressed down, the expected tip is $length mm above the
bottom edge within about 0.4 mm and the angle within about 1 degree. The feet
ride on the paper and wear slowly; wear of the rear feet changes the angle only
slightly, and the base can be reprinted.

Fitting: remove any protective film. Slide each sheet down into its pair of
grooves, bottom edge first, until it rests on the floor of the tray: the bevel
tip toward the driver end, or the matt band facing away from the driver end.
The last sheet stands in front of the last pile, against the front block.

3. Ordering the boards
----------------------
LED board, driver board and controller board (JLCPCB, with assembly): upload the
Gerber zip, then for assembly the BOM (bom_jlcpcb.csv) and the placement file (cpl_jlcpcb.csv).
Set the options as in fabrication_notes.txt of each board. The LED board must be
1.6 mm thick with white solder mask. The rotations in the placement files are
not confirmed: check every polarised part in the placement preview. A reversed
capacitor C1 of the controller board can overheat. The chain connectors J1 and
J2 of the driver board and the headers J2 and J3 of the controller board are not
assembled; fit them by hand. The wires of the controller board (supply, button,
light sensor) are soldered by hand into its J4 holes.

Solder jig for the chain connectors (optional; not printed or used). It holds two
driver boards component side down, as far apart as in two neighbouring trays,
while J1 and J2 are soldered from the back. Print it as exported, base down,
without support. Press an M2 heat-set insert into the top of each of the eight
posts, flush with the post top (an insert that stands proud lifts the board off
its posts), and screw the boards down through their mounting holes. The controller
board has the same outline and fits it too. With the engraved names upright:
- Sockets J1 first, two boards at a time: set each socket on its pedestal with its
  leads up, lower the board onto the posts so that the leads pass through its
  holes, screw it down and solder.
- Then each pin header J2: screw a board with a soldered socket onto the left
  posts, plug the header into that socket with its leads up, lower its board onto
  the right posts, screw it down and solder. The header has no pedestal: the
  socket holds it.

Test jig board (optional): order it bare from test_jig_gerbers.zip with the
settings in fabrication_notes.md, and solder the parts of bom_digikey.csv by
hand, plus 32 pogo pins that are bought separately (fabrication_notes.md). Measure
a pin before printing print/jig/test_jig_spacer.stl (underside down, no
supports): the notes say what to change if its height differs.

4. Flashing the boards (untested)
---------------------------------
The test jig (section 5) programs and tests both boards. Without it:

The driver board has an ATmega4808, programmed over UPDI at 3.3 V. Connect a
serial UPDI adapter to header J3 (UPDI and GND; connect 3V3 only when the board
is not powered from its bus). COM3 is an example port:

  avrdude -c serialupdi -p atmega4808 -P COM3 -U flash:w:firmware/driver_board/$hex_name:i

This writes the flash only. Do not write the fuses; no fuse changes are needed.

The controller board has the same microcontroller. Solder its 3-pin header J3 by
hand before the board is mounted. Program it the first time through J3 or the
three J5 pads on its back (UPDI, GND, 3V3; connect 3V3 only when the board has
no 5 V input). With pymcuprog and a serial UPDI adapter switched to 3.3 V:

  pymcuprog write -t uart -u COM3 -d atmega4808 -f firmware/controller_board/$controller_hex_name --erase --verify

To reflash it in the assembled box, push a 3-pin female dupont connector down
through the opening in the top of the controller tray onto J3 and connect only
UPDI and GND. The number of card slots in use (144) is built into the firmware:
to change it, build with firmware/controller/tools/build.py --slots N in the
source repository.

No fuse changes are needed. See firmware/controller/README.md in the source
repository, also for how to set the light sensor thresholds.

5. Loading the test jig software (untested)
-------------------------------------------
1. Download the official MicroPython .uf2 for the board RPI_PICO2_W (version
   1.29 or later recommended, 1.26.0 at least) from micropython.org. Hold BOOTSEL
   while plugging in the Pico and copy the file to the USB drive that appears.
2. Install the two packages of the PC tools:

  python -m pip install mpremote pydantic

3. For WiFi, copy firmware/test_jig/jig_firmware/wifi_config.py.example to
   wifi_config.py in the same folder and set SSID and PASSWORD. The password is
   stored in plain text on the Pico.
4. With the Pico on USB, in the folder firmware/test_jig run:

  python tools/deploy.py

   This creates your own key in local/jig_key.txt and installs the program and
   both board images. Without WiFi settings, add --no-wifi, and select the board
   for the START button with --board driver or --board controller.
5. Over WiFi, with a board on the jig:

  python tools/jig.py flash driver
  python tools/jig.py flash controller
  python tools/jig.py

   The last command prints the last report. See firmware/test_jig/README.md in
   the source repository.

License
-------
Software and firmware: GPL-3.0-or-later. Hardware design: CERN-OHL-S-2.0.
$copyright_notice. There is no warranty.
The full texts are in LICENSE and LICENSES/ (including the notice of AVR-LibC,
which is linked into the firmware).
""")


def render(version: str, hex_name: str, controller_hex_name: str) -> str:
    """The text of README.txt for one release."""
    drawings = plan.build_plan().drawings
    bevel_blank = next(drawing for drawing in drawings if drawing.band_height is None)
    band_files = (f"  laser/{drawing.file_name}" for drawing in drawings if drawing.band_height is not None)
    sheets_in_box = constants.SLOTS_PER_ROW * (constants.ROW_COUNT - 1)

    return _TEMPLATE.substitute(
        sheets_per_row=constants.SLOTS_PER_ROW,
        sheets_in_box=sheets_in_box,
        thickness=f"{constants.DIVIDER_SHEET_THICKNESS:g}",
        width=f"{constants.DIVIDER_SHEET_WIDTH:.1f}",
        length=f"{constants.DIVIDER_SHEET_LENGTH:.1f}",
        blank_length=f"{bevel_blank.length:.1f}",
        allowance=f"{constants.DIVIDER_SANDING_ALLOWANCE:.1f}",
        angle=f"{constants.DIVIDER_BEVEL_ANGLE:g}",
        drop=f"{profile.sheet_bevel_drop():.1f}",
        band_inset=f"{constants.DIVIDER_MATT_BAND_INSET:.1f}",
        square_rise=f"{profile.square_sheet_top_z() - constants.WALL_TOP_Z:.1f}",
        lid_gap=f"{constants.BOX_INNER_HEIGHT - constants.WALL_TOP_Z:.1f}",
        bevel_file=bevel_blank.file_name,
        band_files="\n".join(band_files),
        version=version,
        hex_name=hex_name,
        controller_hex_name=controller_hex_name,
        repository_url=constants.REPOSITORY_URL,
        copyright_notice=constants.COPYRIGHT_NOTICE,
    )
