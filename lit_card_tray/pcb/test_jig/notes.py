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
        f"`{bom.BOM_NAME}` is the Digi-Key list: one row per part, the pogo pins as {constants.TEST_JIG_POGO_SPARES} spares more than the 32 fitted, "
        "the sockets and the rubber feet as extra rows. The Pico 2 W is not in it.",
        "",
        "## Also needed",
        "",
        "- One Raspberry Pi Pico 2 W with two 1x20 male headers soldered on (a Pico 2 WH has them already); it plugs into the two 1x20 sockets of U1",
        f"- {constants.TEST_JIG_INSERT_COUNT} M2 heat-set inserts, 3.0 mm long, for a 3.2 mm hole (the same as the tray's): six pressed into the underside of the "
        "spacer (the four corner holes and the two centre holes) for the screws that come up through the jig board, and four pressed into the "
        "corner holes from the pocket side for the screws that hold the board under test",
        f"- {constants.TEST_JIG_SCREW_COUNT} M2 x 4 mm screws, pan or button head: six hold the spacer to the jig board, four hold the board under test",
        "- The printed spacer, `jig/test_jig_spacer.stl` (printed underside down, no supports)",
        "",
        "## Assembly order",
        "",
        "1. Press the ten inserts into the spacer with a soldering iron, flush with the faces.",
        "2. Put the 32 pogo pins into their holes from the front of the bare board, then screw the spacer on with six M2 x 4 screws from the back. "
        "The pin flanges sit in the counterbores under the spacer.",
        "3. Lay the board spacer-down on a flat surface so the pin tips press the pins onto the board. Prop up the part of the board that "
        "overhangs the spacer, then solder the 32 tails from the back.",
        "4. Unscrew the spacer. Solder the low parts first: resistors and diodes, then capacitors and transistors.",
        "5. Solder the sockets (U2, U3, U4 and the two for the Pico), the switch, the LEDs, C1 and J1. Observe the polarity of D1 to D3 and C1.",
        "6. Fit U2 and U3 (74HC4051) and U4 (74AHC541) in their sockets, observing pin 1. Plug in the Pico with its USB end at the left.",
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
