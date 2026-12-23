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
1.6 mm. The owner has printed a test piece of an earlier geometry of the card
tray. Nothing else has been printed, assembled or powered, and the driver board,
the controller board and the test jig have not been ordered. No firmware has run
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
- 3D print, per card tray: the four tray_*.stl files in print/stl/.
- 3D print, once: the two controller_tray_*.stl files in print/stl/.
- Boards: 2 LED boards and 1 driver board per card tray, and 1 controller board.
- The test jig is optional.
Join all seven trays outside the box and lower them in as one block. The driver
board of the far-right card tray (seen from the back of the box) has no pin
header J2. The addresses of the driver boards and the assembly steps are in the
README of the project.

1. Printing
-----------
Each half of a card tray is ONE object with TWO parts. Load the two files of one
half together, so that they keep their common coordinates:

  back half:  tray_back_body.stl  + tray_back_light_pipes.stl
  front half: tray_front_body.stl + tray_front_light_pipes.stl

The controller tray has no light pipes: print controller_tray_back_body.stl and
controller_tray_front_body.stl each as one object.

Do not load the back and the front half as one object. Print the body in opaque
PETG and the light pipes in translucent PETG. Keep the orientation as exported
(each half stands on its rails). Supports are needed only where the "Printing"
section of the main README says so; follow it and check the sliced preview.

2. Ordering the boards
----------------------
LED board, driver board and controller board (JLCPCB, with assembly): upload the
Gerber zip, then for assembly the BOM (bom_jlcpcb.csv) and the placement file (cpl_jlcpcb.csv).
Set the options as in fabrication_notes.txt of each board. The LED board must be
1.6 mm thick with white solder mask. The rotations in the placement files are
not confirmed: check every polarised part in the placement preview. A reversed
capacitor C1 of the controller board can overheat. The chain connectors J1 and
J2 of the driver board and the headers J2, J3 and J4 of the controller board are
not assembled; fit them by hand.

Test jig board (optional): order it bare from test_jig_gerbers.zip with the
settings in fabrication_notes.md, and solder the parts of bom_digikey.csv by
hand, plus 32 pogo pins that are bought separately (fabrication_notes.md). Measure
a pin before printing print/jig/test_jig_spacer.stl (underside down, no
supports): the notes say what to change if its height differs.

3. Flashing the boards (untested)
---------------------------------
The driver board has an ATmega4808, programmed over UPDI at 3.3 V. Connect a
serial UPDI adapter to header J3 (UPDI and GND; connect 3V3 only when the board
is not powered from its bus). COM3 is an example port:

  avrdude -c serialupdi -p atmega4808 -P COM3 -U flash:w:firmware/driver_board/$hex_name:i

This writes the flash only. Do not write the fuses; no fuse changes are needed.

The controller board has the same microcontroller and its own UPDI header J3
(UPDI, GND, 3V3; connect 3V3 only when the board has no 5 V input). With
pymcuprog and a serial UPDI adapter switched to 3.3 V:

  pymcuprog write -t uart -u COM3 -d atmega4808 -f firmware/controller_board/$controller_hex_name --erase --verify

No fuse changes are needed. See firmware/controller/README.md in the source
repository, also for how to set the light sensor thresholds.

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

The jig programs the driver board itself, so step 3 is not needed for it
if it goes on the jig.

License
-------
Software and firmware: GPL-3.0-or-later. Hardware design: CERN-OHL-S-2.0.
$copyright_notice. There is no warranty.
The full texts are in LICENSE and LICENSES/ (including the notice of AVR-LibC,
which is linked into the firmware).
""")


def render(version: str, hex_name: str, controller_hex_name: str) -> str:
    """The text of README.txt for one release."""
    return _TEMPLATE.substitute(
        version=version,
        hex_name=hex_name,
        controller_hex_name=controller_hex_name,
        repository_url=constants.REPOSITORY_URL,
        copyright_notice=constants.COPYRIGHT_NOTICE,
    )
