"""Text outputs and image crop regions of the controller board."""

from lit_card_tray import constants
from lit_card_tray.layout import driver as driver_layout
from lit_card_tray.pcb import fabrication, models
from lit_card_tray.pcb.controller_board import design, jig_map, rules, silkscreen
from lit_card_tray.pcb.driver_board import design as driver_design

_CROP_MARGIN: float = 2.0
_TOP_CROP_HEIGHT: float = 12.0


def netlist_text(dump: models.BoardDump) -> str:
    """One line per net of the finished board: name, class, sorted pins (``reference.pad``)."""
    pins: dict[str, set[str]] = {}
    for footprint in dump.footprints:
        for pad in footprint.pads:
            if pad.net:
                pins.setdefault(pad.net, set()).add(f"{footprint.reference}.{pad.name}")
    lines = [
        f"{net} {rules.class_of(net)} " + " ".join(sorted(entries, key=_pin_key))
        for net, entries in sorted(pins.items())
    ]
    return "\n".join(lines) + "\n"


def fabrication_notes(dump: models.BoardDump) -> str:
    """Plain-text ordering notes."""
    bom = fabrication.bom_rows(dump)
    assembled = len(fabrication.cpl_rows(dump))
    holes = ", ".join(f"({hole.center.x:g}, {hole.center.y:g})" for hole in driver_layout.mount_holes())
    lines = [
        f"Fabrication notes: {design.BOARD_NAME}, revision {design.BOARD_REVISION}",
        "",
        "Layers: 2 (front copper = component side, faces the box wall; the back faces the tray)",
        f"Board thickness: {dump.thickness} mm FR4",
        "Copper weight: 1 oz",
        f"Outline: {constants.DRIVER_BOARD_WIDTH} x {constants.DRIVER_BOARD_HEIGHT} mm, "
        f"{constants.DRIVER_BOARD_CORNER_RADIUS} mm corner radius (the outline of the driver board)",
        f"Solder mask: {constants.DRIVER_BOARD_MASK_COLOR.lower()}; silkscreen: {constants.DRIVER_BOARD_SILK_COLOR.lower()}",
        "Surface finish: lead-free HASL",
        f"Minimum clearance {constants.DRIVER_BOARD_CLEARANCE} mm; vias {constants.VIA_DRILL} mm drill, "
        f"{constants.VIA_DIAMETER} mm pad (tented)",
        f"Mounting: four non-plated {constants.MOUNT_HOLE_DIAMETER} mm holes at {holes} mm from the lower-left corner, "
        f"M2 x {constants.SCREW_LENGTH:g} mm screws from the component side",
        "",
        f"Assembly: front side only, {assembled} parts from {len(bom)} BOM lines",
        "Not assembled (no BOM or placement entry): J2 and J3 (right-angle pin headers, fitted by hand), J4 (wire holes), "
        "J5 (pogo pads), TP1-TP10, TP15 and TP18 (test pads)",
        "",
        "LCSC parts (confirm library status and stock on the JLCPCB parts search; extended parts carry a setup fee):",
    ]
    lines += [f"  {row.lcsc}  {row.comment}  ({','.join(row.designators)})" for row in bom if row.lcsc]
    lines += [
        "",
        "Off the board: a momentary push button with a 7 mm bush and a body of at most 10 mm; a 5 mm light dependent "
        "resistor (GL5528 class); wires for the holes of J4 (AWG 22 stranded at most); a 5 V supply (a PowerBoost 1000C).",
        "",
        f"J2 (right-angle 1x6 pin header) plugs into J1 of the first driver board; pins from the top: "
        f"{', '.join(constants.CHAIN_PIN_NETS)}.",
        f"J4 (wire holes, {constants.DRIVER_LINK_HOLE_DRILL:g} mm) takes the wires of the supply, the charger and battery "
        f"sense, the button and the light sensor. Holes from the left as seen from the front, printed name and net: "
        f"{_hole_list()}.",
        "From a PowerBoost 1000C: its 5V and GND pins go to holes 1 (5V) and 2 (GND), its pin marked USB to hole 3 (USB) "
        "and its pin marked Bat to hole 4 (BAT). Hole 4 carries the battery voltage with no fuse: check the wires and the "
        "board for shorts before the battery is connected.",
        "The button goes between B1 (hole 7) and the GND at hole 8, the light sensor between LDR (hole 5) and the GND at "
        "hole 6.",
        "Insert each wire from the back and solder it on the component face, before the board is mounted.",
        "Before the first power-up, check with a meter that hole 1 (5V) is not shorted to hole 2 (GND) (the reading "
        "rises while the capacitors charge and does not stay near zero), and check the polarity of the supply at the "
        "holes. The input has no fuse and no reverse-polarity protection.",
        f"J5 (pads on the back) is the UPDI programming port: {', '.join(design.POGO_PAD_NETS)}. Program through them "
        "with a pogo clip or temporary wires.",
        "The test pads and J5 are under pogo pins of the driver board's test jig; its other pins press on solder mask. Do "
        "not put this board on a jig "
        "with the jig software of release 1.0.1: it does not refuse the board, erases it and writes the driver firmware. "
        f"pcb/{design.BOARD_NAME}/{jig_map.PINOUT_NAME} in the source repository lists what each pin touches.",
        f"J3 (right-angle 1x3 pin header, front, pins past the top edge) is the UPDI port for reprogramming the board in "
        f"the assembled box; pins from the left as seen from the front: {', '.join(design.POGO_PAD_NETS)}.",
        "To reflash the mounted board through J3 with the board on its own supply, connect only UPDI and GND and leave 3V3 "
        "unconnected; connect 3V3 only to power a bare board from the adapter. The connector is not keyed: reversed, UPDI "
        "and 3V3 change places and GND stays in the middle.",
        "",
        f"Supply current: the board is designed for {constants.CONTROLLER_BOARD_SUPPLY_DESIGN_CURRENT:g} A continuous "
        f"through J4, Q1 and J2; the build checks the copper drop at {constants.CONTROLLER_BOARD_SUPPLY_CURRENT:g} A.",
        "",
        *_load_test(),
        "",
        "Rotation: the CPL rotations include per-footprint offsets (fabrication.JLCPCB_ROTATION_OFFSETS). The offsets "
        "of CP_Elec (C1, C9), SOT-23 (U2, Q1, Q2) and TQFP-32 (U1) are community values and all UNVERIFIED.",
        "Check every polarised part (U1, U2, Q1, Q2, D1, C1, C9) in JLCPCB's placement preview before ordering. A "
        "reversed C1 is across the 5 V input and can overheat: check the polarity of C1 and C9 there.",
    ]
    return "\n".join(lines) + "\n"


def crop_regions() -> dict[str, models.BoundingBox]:
    """Crops of the front layer plot, in millimetres of the plotted image."""
    width, height = constants.DRIVER_BOARD_WIDTH, constants.DRIVER_BOARD_HEIGHT
    return {
        "front_top": _box(0.0, height - _TOP_CROP_HEIGHT, width, height),
        "front_supply": _box(0.0, 0.0, width / 2 + _CROP_MARGIN, height / 2 + _CROP_MARGIN),
        "front_inputs": _box(width / 4, 0.0, 3 * width / 4, height / 2 + _CROP_MARGIN),
    }


###### PRIVATE ######


def _hole_list() -> str:
    """The holes of J4 as "name" or "name (net)" where the printed name differs from the net."""
    names = zip(silkscreen.WIRE_HOLE_NAMES, design.WIRE_HOLE_NETS, strict=True)
    return ", ".join(name if name == net else f"{name} ({net})" for name, net in names)


def _load_test() -> list[str]:
    """The load test of an assembled board, which the test jig cannot do."""
    return [
        "Load test of an assembled, programmed board (the test jig draws under 0.1 A). No driver board is plugged in.",
        "1. Connect a 3.3 ohm resistor rated for 10 W or more from J2 VBUS to J2 GND (use pins 2 and 5 together and pins 1 "
        "and 6 together). It dissipates about 7 W and gets hot: keep it off anything that can burn and do not touch it.",
        "2. Solder wires into holes 1 (5V) and 2 (GND) from a supply of at least 2 A set to 5.0 V, and into the B1 hole "
        "and a GND hole for a button (or touch the two wires together as the button).",
        "3. Switch the supply on, wait two seconds, then close the B1 contact for a full second and release it. Do this "
        "within a minute of switching on: without a light sensor the board takes the box as closed after that, and the "
        "first press then only wakes it (press again for a full second).",
        "4. The long press starts a draw, and the 5 V output then stays on for 10 minutes. The status LED stays lit because "
        "no driver board answers; that is expected and does not switch the output off.",
        "5. After about 8 minutes measure: the voltage from hole 1 to J2 pin 2 (VBUS) is at most 0.16 V and Q1 is at most "
        "80 C.",
    ]


def _box(min_x: float, min_y: float, max_x: float, max_y: float) -> models.BoundingBox:
    return models.BoundingBox(min_x=min_x, min_y=min_y, max_x=max_x, max_y=max_y)


def _pin_key(pin: str) -> tuple[str, int, str]:
    reference, pad = pin.split(".", 1)
    return (*driver_design.reference_sort_key(reference), pad.zfill(3))
