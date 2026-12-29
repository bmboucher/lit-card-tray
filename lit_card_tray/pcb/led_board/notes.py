"""Plain-text ordering and assembly notes of the LED board."""

from lit_card_tray import constants
from lit_card_tray.layout import board as board_layout
from lit_card_tray.pcb import fabrication, models
from lit_card_tray.pcb.led_board import names


def fabrication_notes(dump: models.BoardDump) -> str:
    """Ordering notes, mounting and wiring instructions of the board."""
    assembled = len(fabrication.cpl_rows(dump))
    hole_count = len(board_layout.mount_holes())
    via_count = len(dump.vias)
    seam_links = len(board_layout.seam_link_ys())
    lines = [
        f"Fabrication notes: {names.BOARD_NAME}, revision {names.BOARD_REVISION}",
        "",
        "Layers: 2 (front copper = LED side, against the tray; back copper = the solder pads and the lane of each line)",
        f"Board thickness: {dump.thickness} mm FR4",
        "Copper weight: 1 oz",
        f"Outline: {constants.LED_BOARD_LENGTH} x {constants.LED_BOARD_WIDTH} mm, {constants.LED_BOARD_CORNER_RADIUS} mm corner radius",
        f"Solder mask: {constants.LED_BOARD_MASK_COLOR.lower()} (it reflects light inside the LED cavities of the tray)",
        f"Silkscreen: {constants.LED_BOARD_SILK_COLOR.lower()}",
        "Surface finish: lead-free HASL",
        "No edge plating, no castellations (JLCPCB Economic assembly applies)",
        f"Holes: {via_count} x {constants.VIA_DRILL} mm plated vias (tented); "
        f"{hole_count} non-plated {constants.MOUNT_HOLE_DIAMETER} mm mounting holes",
        "",
        f"Assembly: top side only, {assembled} parts ({len(board_layout.led_sites())} LEDs, {len(board_layout.led_sites())} resistors)",
        "J1 (8 pads, back end) and J2 (4 pads, front end) are on the back copper, unpopulated and paste-free "
        "(copper and mask opening only)",
        "Order two identical boards per card row; they are placed one behind the other, not rotated",
        "",
        "Mounting:",
        f"  {hole_count} M2 x {constants.SCREW_LENGTH:g} mm screws per board, pan or button head at most "
        f"{constants.SCREW_HEAD_HEIGHT} mm high and {constants.SCREW_HEAD_DIAMETER} mm across, go through the "
        f"{constants.MOUNT_HOLE_DIAMETER} mm holes from the back into the heat-set inserts in the floor of the tray.",
        f"  The tray checks assume heads about {constants.LED_SCREW_HEAD_MEASURED_HEIGHT:g} mm high, as measured, which leave "
        f"{constants.LED_BOARD_BOTTOM_Z - constants.LED_SCREW_HEAD_MEASURED_HEIGHT:g} mm to the box floor; a "
        f"{constants.SCREW_HEAD_HEIGHT:g} mm head leaves {constants.LED_BOARD_BOTTOM_Z - constants.SCREW_HEAD_HEIGHT:g} mm.",
        f"  The back copper is kept clear within {constants.LED_HOLE_BACK_KEEPOUT_RADIUS} mm of each hole centre "
        f"(screw head) and the front copper within {constants.LED_HOLE_FRONT_KEEPOUT_RADIUS} mm.",
        "",
        "Wiring:",
        "  Eight wires from J4 of the driver board are soldered to the J1 pads on the back, in the order printed there "
        f"({', '.join(constants.BACK_END_PAD_NAMES)} from +y to -y); {fabrication.wire_length_text()}.",
        "  Both boards of a row lie the same way round: the end marked TO DRIVER (J1, eight pads) points toward the driver "
        "board and the end marked TO FRONT (J2, four pads) toward the front of the row.",
        f"  Where two boards lie in line, {seam_links} seam links join the J2 pads (P0-P3) of the first board to the J1 pads "
        f"L0-L3 of the second board across the {board_layout.seam_pad_gap():g} mm gap: a solder bridge or a "
        f"{constants.SEAM_LINK_LENGTH:g} mm wire on the back.",
        "  The J1 pads P0-P3 and J2 pads of the second board stay unused.",
        "",
        "Rotation: JLCPCB's pick-and-place orientation convention differs from KiCad's for some packages.",
        "Confirm the orientation of every LED (anode toward -y, cathode toward its resistor at +y)",
        "in JLCPCB's placement preview before ordering; adjust the rotation offset table if needed.",
    ]
    return "\n".join(lines) + "\n"
