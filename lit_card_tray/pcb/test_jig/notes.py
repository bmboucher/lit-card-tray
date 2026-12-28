"""Text outputs of the test jig: ordering and assembly notes, and the netlist listing."""

from lit_card_tray import constants
from lit_card_tray.pcb import models
from lit_card_tray.pcb.test_jig import bom, design, pinout, rules

NOTES_NAME: str = "fabrication_notes.md"
_PAD_RANK: int = 1000
"""Pin numbers are below this, so a reference sorts before its pin numbers."""


def netlist_text(dump: models.BoardDump) -> str:
    """One line per net of the finished board: name, class, sorted pins (``reference.pad``)."""
    pins: dict[str, set[str]] = {}
    for footprint in dump.footprints:
        for pad in footprint.pads:
            if pad.net:
                pins.setdefault(pad.net, set()).add(f"{footprint.reference}.{pad.name}")
    lines = [
        f"{net} {rules.class_of(net)} " + " ".join(sorted(entries, key=_pin_key)) for net, entries in sorted(pins.items())
    ]
    return "\n".join(lines) + "\n"


def fabrication_notes(dump: models.BoardDump) -> str:
    """Ordering and assembly notes in markdown."""
    lines = [
        f"# Fabrication notes: {constants.TEST_JIG_TITLE}, revision {design.BOARD_REVISION}",
        "",
        "## Bare board order (no assembly)",
        "",
        "- Layers: 2 (the front is the component side and faces up; the back has the ground pour and carries the feet)",
        f"- Ground pour: thermal reliefs on every ground pad, {constants.TEST_JIG_POUR_SPOKE_WIDTH:g} mm spokes and {constants.TEST_JIG_POUR_THERMAL_GAP:g} mm gap (no pad is connected solid)",
        f"- Size: {constants.TEST_JIG_BOARD_WIDTH:g} x {constants.TEST_JIG_BOARD_HEIGHT:g} mm, corner radius {constants.TEST_JIG_CORNER_RADIUS:g} mm",
        f"- Thickness: {dump.thickness:g} mm FR4, copper 1 oz, finish HASL, any solder mask colour",
        f"- Quantity: {constants.TEST_JIG_BARE_BOARD_QUANTITY} boards, no assembly (every part is through-hole and hand soldered)",
        "- Upload `test_jig_gerbers.zip` from this folder; do not order the pick-and-place or BOM files (there are none)",
        f"- Minimum clearance {constants.TEST_JIG_CLEARANCE:g} mm, minimum track {constants.SIGNAL_TRACE_WIDTH:g} mm, vias {constants.VIA_DRILL:g} / {constants.VIA_DIAMETER:g} mm",
        "",
        "## Parts order",
        "",
        f"`{bom.BOM_NAME}` is the Digi-Key list: one row per part, the sockets and the rubber feet as extra rows. "
        "The Pico 2 W and the pogo pins are not in it.",
        "",
        "## Also needed",
        "",
        f"- {design.POGO_COUNT} pogo pins per jig, a generic part without a maker's part number (sold in packs of 100): "
        f"{constants.POGO_FREE_HEIGHT + constants.POGO_TAIL_LENGTH:.1f} mm long overall; solder tail "
        f"{constants.POGO_TAIL_DIAMETER:.1f} mm in diameter and {constants.POGO_TAIL_LENGTH:.1f} mm long; flange "
        f"{constants.POGO_FLANGE_DIAMETER:.1f} mm in diameter; barrel {constants.POGO_BODY_DIAMETER:.1f} mm in diameter, its top "
        f"{constants.POGO_FREE_HEIGHT - constants.POGO_EXPOSED_LENGTH:.1f} mm above the underside of the flange; plunger "
        f"{constants.POGO_PLUNGER_DIAMETER:.1f} mm in diameter, {constants.POGO_EXPOSED_LENGTH:.1f} mm exposed. The spring force and "
        "the stroke are not known.",
        f"- Measure a pin from the underside of its flange to the plunger tip before printing the spacer. The spacer is designed for "
        f"{constants.POGO_FREE_HEIGHT:.1f} mm. If it differs, set `TEST_JIG_FLOOR_HEIGHT` in `lit_card_tray/constants.py` to the measured "
        "height minus 1.0 and build again.",
        "- One Raspberry Pi Pico 2 W with two 1x20 male headers soldered on (a Pico 2 WH has them already); it plugs into the two 1x20 sockets of U1",
        f"- {constants.TEST_JIG_INSERT_COUNT} M2 heat-set inserts, 3.0 mm long, for a {constants.INSERT_HOLE_DIAMETER_VERTICAL:.1f} mm hole (as the tray's vertical holes): six pressed into the underside of the "
        "spacer (the four holes near its corners and the two centre holes) for the screws that come up through the jig board, and four pressed "
        "into the holes in the pocket floor for the screws that hold the board under test. Every hole takes one insert",
        f"- {constants.TEST_JIG_SCREW_COUNT} M2 x 4 mm screws, pan or button head: six hold the spacer to the jig board, four hold the board under test",
        "- The printed spacer, `mechanical/jig/test_jig_spacer.stl` (printed underside down, no supports)",
        "",
        "## Assembly order",
        "",
        "1. Press the ten inserts into the spacer with a soldering iron, flush with the faces: six from the underside, four from the pocket floor.",
        "2. Put the 32 pogo pins into their holes from the front of the bare board, then screw the spacer on with six M2 x 4 screws from the back. "
        "The pin flanges sit in the counterbores under the spacer.",
        "3. Screw a driver board (a bare one is enough) into the pocket with four M2 x 4 screws: the pins stand no higher than the rim, and the "
        "driver board presses their flanges onto the jig board. Turn the assembly over, so that it rests on the driver board, prop up the part of "
        "the jig board that overhangs the spacer, and solder the 32 tails from the back. A flange covers the pad on the front, so each tail is "
        f"soldered from the back only; it stands out {constants.POGO_TAIL_LENGTH - constants.TEST_JIG_PCB_THICKNESS:.1f} mm there.",
        "4. Remove the driver board and unscrew the spacer. Solder the low parts first: resistors and diodes, then capacitors and transistors.",
        "5. Solder U2 and U3 (74HC4051) and U4 (74AHC541) straight into the board (no sockets), observing pin 1. Then solder the two sockets "
        "for the Pico, the switch, the LEDs, C1 and J1. Observe the polarity of D1 to D3 and C1.",
        "6. Plug in the Pico with its USB end at the left.",
        "7. Stick the four rubber feet on the back inside the printed circles, then screw the spacer back on.",
        "",
        "## Use",
        "",
        "Apply 5 V to J1 (+5V is pin 1, GND pin 2). The board under test goes in back-down with its J4 edge at the edge marked J4 EDGE. Four M2 x 4 screws",
        "through its mounting holes into the pocket-floor inserts hold it. "
        f"`{pinout.PINOUT_NAME}` lists the Pico pins and the channel table of each multiplexer.",
        "",
    ]
    return "\n".join(lines)


###### PRIVATE ######


def _pin_key(pin: str) -> tuple[str, int]:
    reference, _, pad = pin.partition(".")
    return design.reference_sort_key(reference)[0], design.reference_sort_key(reference)[1] * _PAD_RANK + (int(pad) if pad.isdigit() else 0)
