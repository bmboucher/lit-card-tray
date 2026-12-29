"""Plain-text formatting of the fit report."""

from lit_card_tray import constants
from lit_card_tray.layout import battery_bay, driver
from lit_card_tray.mechanical import models as mech_models

_SIDE_SLACK: float = constants.BOX_INNER_WIDTH - constants.ROW_COUNT * constants.TRAY_WIDTH
"""Spare width of the box with the seven trays in it (nominal)."""

_SET_DOWN_GAP: float = driver.chain_pin_protrusion() + driver.chain_socket_protrusion()
"""Sideways travel to join two rows: the pins stand out of the side face of their tray by ``chain_pin_protrusion`` and must
clear the socket, which stands out of the face of the neighbouring tray by ``chain_socket_protrusion``."""

_PRINT_TOLERANCE: float = _SIDE_SLACK - battery_bay.face_protrusion()
"""Room for the over-width of the seven printed trays and any shortfall of the inner width of the box: the trays are
lowered in as one block, so all the spare width that the tongue tip and the battery lead do not take is available."""

_NOTES: tuple[str, ...] = (
    "Every line is measured on the exported meshes (the STL files as written, and the assembly parts exported by",
    "OpenSCAD as 3MF with six decimals) or read from the built KiCad files, and compared with a named limit or with the",
    "value the layout gives. Distances are searched up to a finite limit; a result that reaches it is an error, not a pass.",
    f"An overlap below {constants.INTERFERENCE_TOLERANCE_MM3} mm^3 counts as zero.",
    "Faces that touch on a slope would report rounding as interference, so two measures are used.",
    f"The drawn card stacks stand {constants.CARD_STACK_CLEARANCE} mm away from the divider face behind them and from the seat ramp,",
    "which lifts their top by that clearance times (sin + cos of the lean); the lid clearance of the drawn stacks",
    "is lower than the nominal value by the same amount, and the expected values above include it.",
    "The body and the light pipes of one piece touch on the tile sides and on the ramp end, which lies on the back",
    f"face of the next divider; their overlap must stay below {constants.TOUCHING_OVERLAP_TOLERANCE_MM3} mm^3.",
    f"Pad copper is modelled {constants.PAD_MODEL_THICKNESS} mm thick on the back faces of the boards for display.",
    "The most upright single card is found by turning a 0.3 mm card slab, with its back foot edge on the divider behind",
    "the slot and its front foot edge on the seat ramp, until it just clears the body and the light pipes; its lean and",
    "lid clearance are compared with the layout's. Only piles of ten cards have a lid clearance limit; the clearance",
    "over a full slot of twenty cards and over the most upright single card are reported as measurements.",
    "Soldering access assumes a fine iron tip held upright: a column under each pad, grown by 1.0 mm at each side, straight",
    "down to the box floor plane must be free of the tray. An iron held at a slant is not tested.",
    "Printing: each tray half is one print with its light pipes as a second filament, standing on its rails (print Z 0).",
    "Two surfaces are printed on support (area per piece under the findings): the underside of the floor of the tray, at",
    f"print Z {constants.BODY_BOTTOM_Z:g}, and, on the back piece, the top of the wire window, a bridge 21 mm long and 1.6 mm wide. A bridge is held",
    "at its edges that have material below them, and its span is twice the largest distance from a point of it to",
    "the nearest edge that has material below it; the window top is longer than the 12 mm accepted for an unsupported bridge,",
    "so it is counted as supported. A printer trusted to bridge 21 mm may leave it unsupported; if it sags, the wires pass",
    "below it with the margin given in the notes. The tile undersides over the cavities, the ends of the insert holes, the",
    "tops of the two solder reliefs, the hollow roof and the tops of the round horizontal holes are bridges or small",
    "overhangs of at most 12 mm that print without support, and the roofs of the connector notches are at 45 degrees. Each",
    "piece's findings say that nothing else needs support only when its bridge and sloped-overhang checks pass. The space",
    "under each of the two supported surfaces is checked to be open down to the bed, so the support can stand on it. The",
    "span measure is meant for bridges held on two opposite sides or all round, which every unsupported bridge of the tray",
    "is; a horizontal patch that is not a face of the layout fails the matching check whatever its span.",
    "The chain connectors are checked with the dimensions of the layout constants: body height "
    f"{constants.CHAIN_BODY_HEIGHT} mm above the board, pin axis {constants.CHAIN_PIN_AXIS_HEIGHT} mm above it, pins",
    f"{constants.CHAIN_HEADER_PIN_LENGTH} mm long beyond a body {constants.CHAIN_HEADER_BODY_DEPTH} mm deep, a socket "
    f"{constants.CHAIN_SOCKET_BODY_DEPTH} mm deep, and {constants.CHAIN_JOINT_LENGTH} mm of room (radius",
    f"{constants.CHAIN_JOINT_RADIUS} mm) behind the board for each solder joint. A connector with other dimensions needs",
    "these constants changed, and the notches and reliefs of the tray with them.",
    f"Joining two rows takes a sideways travel of {_SET_DOWN_GAP:.3f} mm: the header pins stand {driver.chain_pin_protrusion():.3f} mm out of the "
    f"side face of their tray and the socket entry face of the neighbour stands {driver.chain_socket_protrusion():.3f} mm out of its",
    f"face. The box has only {_SIDE_SLACK:.2f} mm of spare width, less than that travel, so a row cannot be plugged in by sliding it inside",
    "the box: all seven trays are plugged together outside the box and lowered in as one block. The driver board of the",
    "far-right row (seen from the back) is built without the pin header J2 and the controller board of the seventh row",
    "without the socket J1, so no connector stands out of either outer face of the block.",
    "The insert press path assumes a tool 5.0 mm wide and 10 mm long; the screwdriver path is 4.0 mm wide.",
    f"Each solder joint on the back of the PowerBoost, beside its two lugs, is taken as {2 * constants.POWERBOOST_BACK_JOINT_RADIUS:.1f} "
    f"mm across and {constants.POWERBOOST_BACK_JOINT_LENGTH:.1f} mm long.",
    "The side clearance of the tray in the box is the design value: seven trays in the box leave 0.15 mm at each side",
    f"of a tray. The seven trays plugged together must fit the box; the tip of the tongue and the battery wires stand "
    f"{battery_bay.face_protrusion():.2f} mm out of",
    f"the outer face of the controller tray, so the side slack of {_SIDE_SLACK:.2f} mm leaves {_PRINT_TOLERANCE:.3f} mm for the",
    "over-width of all seven trays (the squish of the first layer and the printer's error) plus any shortfall of the inner",
    f"width of the box: {_PRINT_TOLERANCE / constants.ROW_COUNT:.3f} mm per tray, {_PRINT_TOLERANCE / constants.ROW_COUNT / 2:.3f} mm per side. Measure the width of the first printed",
    "tray before printing the others.",
    "The controller is reflashed with the box assembled: a 3-pin female 2.54 mm connector is pushed down through the",
    "opening behind the deck onto the right-angle pin header J3 of the controller board. The connector's housing is taken",
    f"as {constants.CONTROLLER_PROGRAM_SOCKET_SIZE[0]} x {constants.CONTROLLER_PROGRAM_SOCKET_SIZE[1]} x "
    f"{constants.CONTROLLER_PROGRAM_SOCKET_SIZE[2]} mm; J3 has the body and pin dimensions of the chain's pin header.",
    "The controller tray is the seventh tray. Its three pieces are printed from the body material alone. The back piece is",
    "printed deck down, turned half a turn about X: the only support is under the faces of its two foot blocks and stands on",
    "the ceiling of the compartment. The middle and front piece stand as in the box and need no support. The flat tops of the",
    "battery bay and of the two screw head recesses are bridges, and the other roofs are at 45 degrees or steeper. The",
    "middle and front piece are glued; the back and middle piece are screwed together. The push button, the light sensor,",
    "the battery, its lead and plug and the PowerBoost are display models of the sizes in the constants: the PowerBoost's",
    "part heights, the shape of the pack, the place and length of its lead, the plugs and the stiffness of the printed",
    "tongue are assumptions. The back and middle piece of an earlier version were test-printed to check their fit; the",
    "present version has not been printed. The insert iron is taken as 10 mm thick at the",
    "PowerBoost bosses and lugs and 5 mm elsewhere, the screwdriver as 4 mm.",
)


def format_report(report: mech_models.FitReport) -> str:
    """The report as text: the checks under their headings, then interference, measurements, notes and printed parts."""
    lines = ["FIT REPORT"]
    headings: list[str] = []
    for check in report.checks:
        if check.heading not in headings:
            headings.append(check.heading)
    for heading in headings:
        lines += ["", heading]
        lines += [f"  [{_status(check.passed)}] {check.name}: {check.detail}" for check in report.checks if check.heading == heading]
    lines += ["", "Interference (overlap volume, must equal the expected value, which is zero unless stated)"]
    lines += [
        f"  [{_interference_status(item)}] {item.first_label} vs {item.second_label}: {item.volume_mm3:.6f} mm^3"
        f"{_expected_note(item)}{_limit_note(item)}"
        for item in report.interferences
    ]
    lines += ["", "Clearances and dimensions (mm)"]
    lines += [_measurement_line(item) for item in report.measurements]
    lines += ["", "Printed parts"]
    lines += [
        f"  {item.name}: volume {item.volume_cm3:.3f} cm^3, mass {item.mass_g:.1f} g at "
        f"{constants.PETG_DENSITY_G_PER_CM3} g/cm^3, watertight={item.watertight}"
        for item in report.meshes
    ]
    lines += ["", "Findings (reported, neither a pass nor a failure)"] + [f"  {note}" for note in report.notes]
    lines += ["", "Notes"] + [f"  {note}" for note in _NOTES]
    return "\n".join(lines) + "\n"


###### PRIVATE ######


def _status(passed: bool) -> str:
    return "PASS" if passed else "FAIL"


def _interference_status(item: mech_models.Interference) -> str:
    return _status(item.as_expected)


def _expected_note(item: mech_models.Interference) -> str:
    if item.expected_mm3 == 0.0:
        return ""
    return f" (expected {item.expected_mm3:.3f})"


def _limit_note(item: mech_models.Interference) -> str:
    if item.tolerance_mm3 == constants.INTERFERENCE_TOLERANCE_MM3:
        return ""
    return f" (limit {item.tolerance_mm3} mm^3, touching faces)"


def _measurement_line(item: mech_models.Measurement) -> str:
    if item.expected_mm is None:
        return f"  {item.name}: {item.value_mm:.3f}"
    status = _status(item.matches_expectation)
    return f"  [{status}] {item.name}: {item.value_mm:.3f} (expected {item.expected_mm:.3f})"
