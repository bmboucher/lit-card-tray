"""Text outputs and image crop regions of the controller board."""

from lit_card_tray import constants
from lit_card_tray.layout import driver as driver_layout
from lit_card_tray.pcb import fabrication, models
from lit_card_tray.pcb.controller_board import design, rules
from lit_card_tray.pcb.driver_board import design as driver_design

_CROP_MARGIN: float = 2.0
_JUMPER_CROP_HEIGHT: float = 12.0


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
    dnp = sorted(item.reference for item in dump.footprints if item.dnp)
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
        f"Do not populate: {', '.join(dnp)} (parts of the second push button)",
        "Not assembled (no BOM or placement entry): J2, J3, J4 (right-angle pin headers, fitted by hand), J5 (wire pads), "
        "JP1-JP8 (solder jumpers), TP1-TP5 (test pads)",
        "",
        "LCSC parts (confirm library status and stock on the JLCPCB parts search; extended parts carry a setup fee):",
    ]
    lines += [f"  {row.lcsc}  {row.comment}  ({','.join(row.designators)})" for row in bom if row.lcsc]
    lines += [
        "",
        "Off the board: a momentary push button with a 7 mm bush and a body of at most 10 mm; a 5 mm light dependent "
        "resistor (GL5528 class); 2.54 mm jumper wires; a 5 V supply on two wires to J5 (+5V and GND). The input has no "
        "reverse polarity or short circuit protection.",
        "",
        f"J2 (right-angle 1x6 pin header) plugs into J1 of the first driver board; pins from the top: "
        f"{', '.join(constants.CHAIN_PIN_NETS)}.",
        f"J4 (right-angle 1x6 pin header, pins pointing into the board) takes the deck wires; pins from the top: "
        f"{', '.join(design.DECK_PIN_NETS)}. The button goes between BTN1_RAW and GND, the light sensor between "
        "LIGHT_RAW and GND.",
        "J3 (right-angle 1x3 pin header) is the UPDI programming port: UPDI, GND, 3V3.",
        "Count jumpers JP1-JP8 (front): the number of card slots in use is the sum of the values of the closed jumpers.",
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
        "front_jumpers": _box(0.0, height - _JUMPER_CROP_HEIGHT, width / 2 + _CROP_MARGIN, height),
        "front_supply": _box(width / 2, 0.0, width, height / 2 + _CROP_MARGIN),
        "front_inputs": _box(0.0, 0.0, width / 2 + _CROP_MARGIN, height / 2 + _CROP_MARGIN),
    }


###### PRIVATE ######


def _box(min_x: float, min_y: float, max_x: float, max_y: float) -> models.BoundingBox:
    return models.BoundingBox(min_x=min_x, min_y=min_y, max_x=max_x, max_y=max_y)


def _pin_key(pin: str) -> tuple[str, int, str]:
    reference, pad = pin.split(".", 1)
    return (*driver_design.reference_sort_key(reference), pad.zfill(3))
