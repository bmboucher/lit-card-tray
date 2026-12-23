"""The README.txt of the release archive."""

import string

from lit_card_tray import constants

_TEMPLATE = string.Template("""\
Lit card tray insert for board games, release $version
========================================================

A 3D-printed card tray with a light under each card slot, with its circuit boards
and firmware. This is an unofficial fan-made project, not affiliated with or
endorsed by any game publisher. It is sized for one particular box and card
size: check the dimensions on the project page before you make anything.

Status
------
This is an untested design. The LED boards have been ordered by the owner, at
1.6 mm. Nothing has been printed, assembled or powered, and neither the driver
board nor the test jig has been ordered. The firmware has not run on hardware.
The checks of the design were made by software on the generated files.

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

What to make for one row of cards
---------------------------------
- 3D print: the four STL files in print/stl/, once each.
- Boards: 2 LED boards and 1 driver board.
- The test jig is optional.

1. Printing
-----------
Each half of the tray is ONE object with TWO parts. Load the two files of one
half together, so that they keep their common coordinates:

  back half:  tray_back_body.stl  + tray_back_light_pipes.stl
  front half: tray_front_body.stl + tray_front_light_pipes.stl

Do not load the back and the front half as one object. Print the body in opaque
PETG and the light pipes in translucent PETG. Keep the orientation as exported
(each half stands on its rails). Supports are needed only where the "Printing"
section of the main README says so; follow it and check the sliced preview.

2. Ordering the boards
----------------------
LED board and driver board (JLCPCB, with assembly): upload the Gerber zip, then
for assembly the BOM (bom_jlcpcb.csv) and the placement file (cpl_jlcpcb.csv).
Set the options as in fabrication_notes.txt of each board. The LED board must be
1.6 mm thick with white solder mask. The rotations in the placement files are
not confirmed: check every polarised part in the placement preview. The chain
connectors J1 and J2 of the driver board are not assembled; fit them by hand.

Test jig board (optional): order it bare from test_jig_gerbers.zip with the
settings in fabrication_notes.md, and solder the parts of bom_digikey.csv by
hand, plus 32 pogo pins that are bought separately (fabrication_notes.md). Measure
a pin before printing print/jig/test_jig_spacer.stl (underside down, no
supports): the notes say what to change if its height differs.

3. Flashing the driver board (untested)
---------------------------------------
The driver board has an ATmega4808, programmed over UPDI at 3.3 V. Connect a
serial UPDI adapter to header J3 (UPDI and GND; connect 3V3 only when the board
is not powered from its bus). COM3 is an example port:

  avrdude -c serialupdi -p atmega4808 -P COM3 -U flash:w:firmware/driver_board/$hex_name:i

This writes the flash only. Do not write the fuses; no fuse changes are needed.

4. Loading the test jig firmware (untested)
-------------------------------------------
1. Download the official MicroPython .uf2 for the board RPI_PICO2_W (version
   1.25 or later) from micropython.org. Hold BOOTSEL while plugging in the Pico
   and copy the file to the USB drive that appears.
2. For WiFi, copy firmware/test_jig/jig_firmware/wifi_config.py.example to
   wifi_config.py in the same folder and set SSID and PASSWORD. Leave it out for
   no WiFi. The password is stored in plain text on the Pico.
3. Install mpremote (python -m pip install mpremote). In the folder
   firmware/test_jig run:

  mpremote cp -r jig_firmware : + cp driver_image.bin :driver_image.bin + cp main.py :main.py + reset

The jig programs the driver board itself, so step 3 of this file is not needed
for a board that goes on the jig.

License
-------
Software and firmware: GPL-3.0-or-later. Hardware design: CERN-OHL-S-2.0.
$copyright_notice. There is no warranty.
The full texts are in LICENSE and LICENSES/ (including the notice of AVR-LibC,
which is linked into the driver firmware).
""")


def render(version: str, hex_name: str) -> str:
    """The text of README.txt for one release."""
    return _TEMPLATE.substitute(
        version=version,
        hex_name=hex_name,
        repository_url=constants.REPOSITORY_URL,
        copyright_notice=constants.COPYRIGHT_NOTICE,
    )
