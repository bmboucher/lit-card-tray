"""Text outputs and image crop regions of the driver board."""

import typing

from lit_card_tray import constants
from lit_card_tray.layout import driver as driver_layout
from lit_card_tray.pcb import fabrication, models
from lit_card_tray.pcb.driver_board import contact_table, design, parts, placement, rules, silkscreen, testpoints
from lit_card_tray.pcb.driver_board import models as driver_models

_CHAIN_CROP_WIDTH: float = 16.0
_CHAIN_CROP_MARGIN: float = 4.0
"""Width of the layer-plot crops of J1 and J2 from their board edge, and their margin beyond the rows of pins."""
_CROP_MARGIN: float = 4.0
"""Margin around the contacts of a crop of the back layer plot (room for their names)."""
_CROP_LABEL_REACH: float = 7.0
"""Extra margin at the right of a crop of contacts whose names lie to their right (3 mm to the name's centre and its length)."""
_PAGE_WIDTH: float = 420.0
_PAGE_HEIGHT: float = 297.0
_COLUMNS: int = 3
_ROWS: int = 2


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
    lines = [
        f"Fabrication notes: {design.BOARD_NAME}, revision {design.BOARD_REVISION}",
        "",
        "Layers: 2 (front copper = component side, faces the box wall; the back faces the tray)",
        f"Board thickness: {dump.thickness} mm FR4",
        "Copper weight: 1 oz",
        f"Outline: {constants.DRIVER_BOARD_WIDTH} x {constants.DRIVER_BOARD_HEIGHT} mm, "
        f"{constants.DRIVER_BOARD_CORNER_RADIUS} mm corner radius",
        f"Solder mask: {constants.DRIVER_BOARD_MASK_COLOR.lower()}; silkscreen: {constants.DRIVER_BOARD_SILK_COLOR.lower()}",
        "Surface finish: lead-free HASL",
        f"Minimum clearance {constants.DRIVER_BOARD_CLEARANCE} mm; vias {constants.VIA_DRILL} mm drill, {constants.VIA_DIAMETER} mm pad (tented)",
        "",
        f"Assembly: front side only, {assembled} parts from {len(bom)} BOM lines",
        f"Do not populate: {', '.join(dnp)}",
        "Not assembled (no BOM or placement entry): J1, J2 (chain connectors, fitted by hand), J3 (UPDI header holes), J4 (LED link holes), J5 (UPDI pogo pads), SJ1-SJ4 (solder jumpers), TP1-TP29 (test pads)",
        "",
        *_mounting_lines(dump),
        "",
        "LCSC parts (confirm library status and stock on the JLCPCB parts search; extended parts carry a setup fee):",
    ]
    for row in bom:
        lines.append(f"  {row.lcsc}  {row.comment}  ({','.join(row.designators)})")
    lines += [
        "",
        "Rotation: the CPL rotations include per-footprint offsets (fabrication.JLCPCB_ROTATION_OFFSETS) that",
        "are UNVERIFIED community values for SOT-23, TQFP-32 and HTSSOP-16.",
        "Check every polarised part (U1-U6, D1, D2) in JLCPCB's placement preview before ordering.",
    ]
    return "\n".join(lines) + "\n"


def _mounting_lines(dump: models.BoardDump) -> list[str]:
    holes = driver_layout.mount_holes()
    positions = ", ".join(f"({hole.center.x:g}, {hole.center.y:g})" for hole in holes)
    return [
        f"Holes: {constants.VIA_DRILL} mm plated vias (tented); {len(holes)} non-plated {constants.MOUNT_HOLE_DIAMETER} mm "
        "mounting holes at board (x, y) mm from the lower-left corner, y from the J4 edge:",
        f"  {positions}",
        *_plated_hole_lines(dump),
        f"Mounting: {len(holes)} M2 x {constants.SCREW_LENGTH:g} mm screws (head at most {constants.SCREW_HEAD_HEIGHT} mm high "
        f"and {constants.SCREW_HEAD_DIAMETER} mm across) go through the holes from the component side into the heat-set "
        "inserts of the lugs of the tray. The back of the board rests on the lugs and faces the tray.",
        f"Copper keep-out: {holes[0].front_keepout_radius} mm from each hole centre on the front (screw head), "
        f"{constants.DRIVER_HOLE_BACK_WALL_CLEARANCE} mm from the hole wall on the back.",
        "",
        f"LED link: J4 is eight plated holes ({constants.DRIVER_LINK_HOLE_DRILL:g} mm drill, {constants.DRIVER_LINK_PAD_DIAMETER:g} mm "
        f"round pads on both faces, {constants.EDGE_PAD_PITCH:g} mm pitch, no paste) for hand-soldered wires: eight wires "
        f"({fabrication.wire_length_text()}) enter the holes from the back and are soldered on the component face, "
        f"{', '.join(pad.net for pad in driver_layout.link_pads())} by increasing x, and go to the back-end pads of the LED board "
        "that carry the same names. Order: solder the wires to J4 before the board is mounted; when the board is screwed on, "
        "the wires pass through the window of the compartment wall; solder their other ends to the back-end pads of the "
        "LED board from below.",
        f"Programming: J5 is three bare round copper pads ({constants.DRIVER_POGO_PAD_DIAMETER:g} mm, {constants.DRIVER_POGO_PAD_PITCH:g} mm "
        f"pitch, mask opening, no paste) on the back for the pogo pins of a programming jig: "
        f"{', '.join(silkscreen.POGO_PAD_NAMES)} from left to right as seen from the front, on the same nets as J3. "
        "J3 (three holes, not assembled) takes a pin header instead and is the programming port once the board is mounted.",
        f"Test pads: TP1-TP{len(testpoints.test_points())} are bare round copper pads ({constants.DRIVER_TEST_PAD_DIAMETER:g} mm, mask "
        f"opening, no paste) on the back for the pogo pins of a test jig ({constants.DRIVER_TEST_PAD_MIN_PITCH:g} mm or more apart, "
        f"{constants.DRIVER_TEST_PAD_HOLE_CLEARANCE:g} mm or more from the centres of the J1, J2, J3, J4 and mounting holes). "
        f"{contact_table.CONTACT_TABLE_NAME} lists every contact of the jig with its position.",
        "Address jumpers SJ1-SJ3 are on the back: close them (solder) before the board is mounted, the back faces the tray.",
        "",
        *_chain_lines(),
    ]


def crop_regions() -> dict[str, models.BoundingBox]:
    """Crops of the layer plots, in millimetres of the plotted image (the back plot is mirrored, so x is flipped)."""
    width = constants.DRIVER_BOARD_WIDTH
    centre = width / 2
    half_pins = (constants.CHAIN_PIN_COUNT - 1) / 2 * constants.CHAIN_PIN_PITCH
    chain_low = constants.CHAIN_CENTER_Y - half_pins - _CHAIN_CROP_MARGIN
    chain_high = constants.CHAIN_CENTER_Y + half_pins + _CHAIN_CROP_MARGIN
    return {
        "front_j1": _box(0.0, chain_low, _CHAIN_CROP_WIDTH, chain_high),
        "front_j2": _box(constants.DRIVER_BOARD_WIDTH - _CHAIN_CROP_WIDTH, chain_low, constants.DRIVER_BOARD_WIDTH, chain_high),
        "front_j3": _box(30.0, 31.5, 45.0, constants.DRIVER_BOARD_HEIGHT),
        "front_mcu": _box(20.0, 18.0, 44.0, 33.5),
        "front_driver_u4": _box(2.0, 4.0, 30.0, 20.0),
        "back_link_pads": _mirror(_box(centre - 14.0, 0.0, centre + 14.0, 11.0), width),
        "back_j5": _mirror(_crop_around([*_pogo_centres(), *_test_point_centres(("TP7", "TP2"))], _CROP_MARGIN), width),
        "back_driver_row": _mirror(_crop_around(_test_point_centres_where(lambda point: point.y <= testpoints.PAIR_Y), _CROP_MARGIN), width),
        "back_j1_side": _mirror(
            _crop_around(_test_point_centres_where(lambda point: point.label_style == driver_models.LabelStyle.RIGHT), _CROP_MARGIN, _CROP_LABEL_REACH),
            width,
        ),
    }


def schematic_crops() -> dict[str, models.BoundingBox]:
    """Crops of the schematic page in millimetres from the page's lower-left corner, y up."""
    crops: dict[str, models.BoundingBox] = {}
    for row in range(_ROWS):
        for column in range(_COLUMNS):
            crops[f"crop_{row + 1}_{column + 1}"] = _box(
                column * _PAGE_WIDTH / _COLUMNS,
                _PAGE_HEIGHT - (row + 1) * _PAGE_HEIGHT / _ROWS,
                (column + 1) * _PAGE_WIDTH / _COLUMNS,
                _PAGE_HEIGHT - row * _PAGE_HEIGHT / _ROWS,
            )
    return crops


###### PRIVATE ######


def _plated_hole_lines(dump: models.BoardDump) -> list[str]:
    """The plated component holes of the board, by drill diameter and the parts that carry them."""
    holes: dict[float, dict[str, int]] = {}
    for footprint in dump.footprints:
        for pad in footprint.pads:
            if pad.kind == models.PadKind.THROUGH_HOLE and pad.drill is not None:
                by_part = holes.setdefault(pad.drill, {})
                by_part[footprint.reference] = by_part.get(footprint.reference, 0) + 1
    return [
        f"Plated component holes: {sum(by_part.values())} x {drill:g} mm drill ("
        + ", ".join(f"{reference} {count}" for reference, count in sorted(by_part.items(), key=lambda item: _pin_key(f"{item[0]}.1")))
        + ")"
        for drill, by_part in sorted(holes.items())
    ]


def _chain_lines() -> list[str]:
    pins = ", ".join(f"{number} {net}" for number, net in enumerate(constants.CHAIN_PIN_NETS, start=1))
    pitch = f"{constants.CHAIN_PIN_PITCH:g} mm pitch"
    row = f"1x{constants.CHAIN_PIN_COUNT}"
    return [
        f"Chain connectors (hand-fitted, not assembled by the board house): J1 is a right-angle {row} socket, {pitch}, "
        f"body about {constants.CHAIN_SOCKET_BODY_DEPTH:.1f} mm long, contact axis {constants.CHAIN_PIN_AXIS_HEIGHT:g} mm above "
        f"the board; J2 is a right-angle {row} pin header, {pitch}, {constants.CHAIN_HEADER_PIN_LENGTH:g} mm mating pins. "
        "Fit both from the component side and solder them on the back.",
        f"The rows of holes are marked on the front silkscreen: {silkscreen.SOCKET_LABEL!r} beside J1's and "
        f"{silkscreen.HEADER_LABEL!r} beside J2's, so the socket and the pin header are not mixed up.",
        f"Pin order of both, from the top pin (seen from the component side with J1 at the left): {pins}.",
        "J1 opens toward the left edge and the pins of J2 point past the right edge, so the J2 of one row plugs into the "
        "J1 of the next. On the board at the end of the chain the pin header can be left off or its pins cut.",
    ]


def _test_point_centres(references: tuple[str, ...]) -> list[tuple[float, float]]:
    return [(point.x, point.y) for point in testpoints.test_points() if point.reference in references]


def _test_point_centres_where(keep: typing.Callable[[driver_models.TestPoint], bool]) -> list[tuple[float, float]]:
    return [(point.x, point.y) for point in testpoints.test_points() if keep(point)]


def _pogo_centres() -> list[tuple[float, float]]:
    origin = next(item for item in placement.placements() if item.reference == design.POGO_REFERENCE)
    return [(origin.x + offset, origin.y) for offset in parts.pogo_pad_offsets()]


def _crop_around(centres: list[tuple[float, float]], margin: float, extra_right: float = 0.0) -> models.BoundingBox:
    """The box around the centres, with ``margin`` on every side and ``extra_right`` more at the right, within the board."""
    return _box(
        max(0.0, min(x_position for x_position, _ in centres) - margin),
        max(0.0, min(y_position for _, y_position in centres) - margin),
        min(constants.DRIVER_BOARD_WIDTH, max(x_position for x_position, _ in centres) + margin + extra_right),
        min(constants.DRIVER_BOARD_HEIGHT, max(y_position for _, y_position in centres) + margin),
    )


def _box(min_x: float, min_y: float, max_x: float, max_y: float) -> models.BoundingBox:
    return models.BoundingBox(min_x=min_x, min_y=min_y, max_x=max_x, max_y=max_y)


def _mirror(box: models.BoundingBox, width: float) -> models.BoundingBox:
    return _box(width - box.max_x, box.min_y, width - box.min_x, box.max_y)


def _pin_key(pin: str) -> tuple[str, int, str]:
    reference, pad = pin.split(".", 1)
    prefix = reference.rstrip("0123456789")
    number = int(reference[len(prefix) :])
    return prefix, number, pad.zfill(3)
