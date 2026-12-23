"""
Geometry checks of the finished jig board, run on the dump of the saved board file.

Each check returns a list of problem descriptions (empty when it passes): the pogo pads, the mounting holes, the spacer
area, the antenna keep-out, the rubber feet, the through-hole rule, the part heights near the USB plug and under the J2
pins of the board under test, the netlist and the track widths.
"""

import math
import pathlib
import re

import shapely.geometry

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.jig import geometry
from lit_card_tray.jig import models as jig_models
from lit_card_tray.pcb import copper, kicad, library, marks, models, mounting
from lit_card_tray.pcb.test_jig import board, bom, design, placement, rules, silkscreen

UNCONNECTED_PREFIX: str = "unconnected-"
"""KiCad names the net of a pad left unconnected by a no-connect flag this way."""
_COPPER_TOLERANCE: float = 1e-6
_PROJECT_VARIABLE: str = "${KIPRJMOD}"
_PRESSED_INSERT_NAME: str = "H4"
"""Insert of a screw through the board under test that must lie between the feet."""


def run_all(dump: models.BoardDump) -> list[str]:
    """Every check; the list of problems found."""
    problems: list[str] = []
    for check in (
        check_outline,
        check_pogo_pads,
        check_mounting_holes,
        check_spacer_area,
        check_antenna_keepout,
        check_feet,
        check_feet_support,
        check_through_hole,
        check_bom_flags,
        check_usb_zone,
        check_overhang_clearance,
        check_netlist,
        check_track_widths,
        check_edge_clearance,
        check_references,
    ):
        problems += check(dump)
    return problems + marks.check_marks(dump, silkscreen.MARKS)


def check_outline(dump: models.BoardDump) -> list[str]:
    """The board is 100 x 100 mm with its lower-left corner at the origin."""
    box = dump.outline
    if box is None:
        return ["the board has no outline"]
    stroke = constants.PCB_OUTLINE_WIDTH
    expected = (
        -stroke / 2,
        -stroke / 2,
        constants.TEST_JIG_BOARD_WIDTH + stroke / 2,
        constants.TEST_JIG_BOARD_HEIGHT + stroke / 2,
    )
    found = (box.min_x, box.min_y, box.max_x, box.max_y)
    if any(abs(actual - wanted) > constants.PCB_GEOMETRY_TOLERANCE for actual, wanted in zip(found, expected, strict=True)):
        return [f"outline {found} differs from {expected}"]
    return []


def check_pogo_pads(dump: models.BoardDump) -> list[str]:
    """P1 to P32 are at the contact positions of the spacer geometry, on their nets, with the specified hole and pad."""
    problems: list[str] = []
    contacts = {contact.reference: contact for contact in design.pogo_contacts()}
    pogo = {footprint.reference: footprint for footprint in dump.footprints if footprint.reference in contacts}
    if len(pogo) != len(contacts):
        problems.append(f"{len(pogo)} pogo footprints found, {len(contacts)} expected")
    for reference, footprint in pogo.items():
        contact = contacts[reference]
        pad = footprint.pads[0]
        x_position = pad.position.x
        y_position = pad.position.y
        if math.hypot(x_position - contact.x, y_position - contact.y) > constants.PCB_GEOMETRY_TOLERANCE:
            problems.append(f"{reference} at ({x_position:.3f}, {y_position:.3f}), expected ({contact.x}, {contact.y})")
        if pad.net != contact.net:
            problems.append(f"{reference} is on net {pad.net}, expected {contact.net}")
        if pad.drill != constants.POGO_HOLE_DRILL:
            problems.append(f"{reference} drill {pad.drill}, expected {constants.POGO_HOLE_DRILL}")
        if abs(pad.size.x - constants.POGO_PAD_DIAMETER) > _COPPER_TOLERANCE or abs(pad.size.y - constants.POGO_PAD_DIAMETER) > _COPPER_TOLERANCE:
            problems.append(f"{reference} pad size {pad.size.x} x {pad.size.y}, expected {constants.POGO_PAD_DIAMETER}")
        if footprint.side != base_models.BoardSide.FRONT:
            problems.append(f"{reference} is not on the front")
    return problems


def check_mounting_holes(dump: models.BoardDump) -> list[str]:
    """H1 to H6 against the insert holes in the underside of the spacer, with the keep-outs on both faces (screw heads on the back)."""
    return mounting.check_all(dump, geometry.mounting_holes(), base_models.BoardSide.BACK)


def check_spacer_area(dump: models.BoardDump) -> list[str]:
    """Nothing but the pogo pins and the mounting holes has a pad or courtyard within the margin of the spacer outline."""
    outline = geometry.spacer_outline()
    zone = shapely.geometry.box(
        outline.x_span.start - constants.TEST_JIG_SPACER_PART_MARGIN,
        outline.y_span.start - constants.TEST_JIG_SPACER_PART_MARGIN,
        outline.x_span.end + constants.TEST_JIG_SPACER_PART_MARGIN,
        outline.y_span.end + constants.TEST_JIG_SPACER_PART_MARGIN,
    )
    problems: list[str] = []
    for footprint in dump.footprints:
        if _is_pogo(footprint) or mounting.is_hole(footprint):
            continue
        for pad in footprint.pads:
            if copper.pad_polygon(pad).intersects(zone):
                problems.append(f"{footprint.reference}.{pad.name} lies in the spacer area")
        if footprint.courtyard is not None and copper.box_polygon(footprint.courtyard).intersects(zone):
            problems.append(f"the courtyard of {footprint.reference} reaches into the spacer area")
    return problems


def check_antenna_keepout(dump: models.BoardDump) -> list[str]:
    """No copper (track, via, pad or pour) in the antenna region."""
    region = board.antenna_region()
    box = shapely.geometry.box(region.min_x, region.min_y, region.max_x, region.max_y)
    problems = [
        f"{item.label} is in the antenna keep-out"
        for item in copper.copper_items(dump)
        if item.shape.intersects(box)
    ]
    for zone in dump.zones:
        if zone.is_keepout:
            continue
        for fill in zone.fill:
            polygon = shapely.geometry.Polygon(
                [(point.x, point.y) for point in fill.outline], [[(point.x, point.y) for point in ring] for ring in fill.holes]
            )
            if polygon.intersects(box) and polygon.intersection(box).area > _COPPER_TOLERANCE:
                problems.append(f"the pour on {fill.layer.value} reaches into the antenna keep-out")
    return problems


def check_feet(dump: models.BoardDump) -> list[str]:
    """Each foot disc is on the board and clear of every pad, hole and screw-head disc on the underside."""
    problems: list[str] = []
    holes = geometry.mounting_holes()
    for number, (x_position, y_position) in enumerate(constants.TEST_JIG_FOOT_CENTERS, start=1):
        radius = constants.TEST_JIG_FOOT_DIAMETER / 2
        disc = shapely.geometry.Point(x_position, y_position).buffer(radius + constants.TEST_JIG_FOOT_CLEARANCE)
        if not shapely.geometry.box(0, 0, constants.TEST_JIG_BOARD_WIDTH, constants.TEST_JIG_BOARD_HEIGHT).contains(disc.buffer(-constants.TEST_JIG_FOOT_CLEARANCE)):
            problems.append(f"foot {number} is not inside the board")
        for footprint in dump.footprints:
            for pad in footprint.pads:
                if models.Layer.BACK_COPPER in pad.layers or pad.drill:
                    if copper.pad_polygon(pad).intersects(disc):
                        problems.append(f"foot {number} is closer than {constants.TEST_JIG_FOOT_CLEARANCE} mm to {footprint.reference}.{pad.name}")
        for index, hole in enumerate(holes, start=1):
            head = shapely.geometry.Point(hole.center.x, hole.center.y).buffer(constants.SCREW_HEAD_DIAMETER / 2)
            if head.intersects(disc):
                problems.append(f"foot {number} is closer than {constants.TEST_JIG_FOOT_CLEARANCE} mm to the screw head of {mounting.reference(index)}")
    return problems


def check_feet_support(dump: models.BoardDump) -> list[str]:
    """The centre of the board under test and the insert H4 lie inside the convex hull of the four feet, so the jig does not
    tip when the board under test is pressed on the pogo pins."""
    hull = shapely.geometry.MultiPoint(list(constants.TEST_JIG_FOOT_CENTERS)).convex_hull
    dut = geometry.dut_outline()
    centre = shapely.geometry.Point((dut.x_span.start + dut.x_span.end) / 2, (dut.y_span.start + dut.y_span.end) / 2)
    insert = next(
        hole.center
        for hole in geometry.insert_holes()
        if hole.name == _PRESSED_INSERT_NAME and hole.face == jig_models.InsertFace.POCKET_FLOOR
    )
    problems: list[str] = []
    if not hull.contains(centre):
        problems.append("the centre of the board under test is outside the polygon of the feet")
    if not hull.contains(shapely.geometry.Point(insert.x, insert.y)):
        problems.append(f"insert {_PRESSED_INSERT_NAME} is outside the polygon of the feet")
    return problems


def check_3d_models(dump: models.BoardDump, output_root: pathlib.Path) -> list[str]:
    """Every footprint except the mounting holes has a 3D model in its library footprint, and the model file exists.
    ``output_root`` is the directory with ``lib`` and the board directory (not part of ``run_all``: it reads files)."""
    footprint_dir = library.footprint_library_dir(output_root / "lib")
    problems: list[str] = []
    for footprint in dump.footprints:
        if mounting.is_hole(footprint):
            continue
        name = footprint.lib_id.split(":", 1)[-1]
        text = (footprint_dir / f"{name}{library.FOOTPRINT_FILE_SUFFIX}").read_text(encoding="utf-8")
        match = _MODEL_REFERENCE.search(text)
        if match is None:
            problems.append(f"{footprint.reference}: the footprint {name} has no 3D model")
            continue
        path = _resolve_model_path(match.group(1), output_root / design.BOARD_NAME)
        if not path.is_file():
            problems.append(f"{footprint.reference}: the 3D model {match.group(1)} does not exist")
    return problems


def check_through_hole(dump: models.BoardDump) -> list[str]:
    """Every pad of every part is a through-hole pad (or the plain hole of a mounting hole)."""
    return [
        f"{footprint.reference}.{pad.name} is not a through-hole pad"
        for footprint in dump.footprints
        for pad in footprint.pads
        if pad.drill is None
    ]


def check_bom_flags(dump: models.BoardDump) -> list[str]:
    """Every placed part appears in the References column of the bill of materials, except P1 to P32 (the pogo pins have
    their own row, quantity and spares), H1 to H6 and the Pico (the user has one). The position files list the same parts."""
    listed = {
        reference.strip()
        for row in bom.rows()
        for reference in row.references.split(",")
    }
    problems: list[str] = []
    for footprint in dump.footprints:
        if footprint.reference == design.PICO:
            continue
        expected_excluded = _is_pogo(footprint) or mounting.is_hole(footprint)
        if not expected_excluded and footprint.reference not in listed:
            problems.append(f"{footprint.reference} is not in the bill of materials")
        if footprint.exclude_from_pos_files != expected_excluded:
            problems.append(f"{footprint.reference}: position file exclusion is {footprint.exclude_from_pos_files}")
    return problems


def check_usb_zone(dump: models.BoardDump) -> list[str]:
    """Parts taller than the limit stay out of the USB plug zone; a footprint without a height in the table is a problem."""
    zone = usb_zone()
    problems: list[str] = []
    for footprint in dump.footprints:
        name = footprint.lib_id.split(":", 1)[-1]
        if name not in design.BODY_HEIGHTS:
            problems.append(f"{footprint.reference}: no body height is known for {name}")
            continue
        height = design.BODY_HEIGHTS[name]
        if height is None or height <= constants.TEST_JIG_TALL_PART_HEIGHT or footprint.reference == design.PICO:
            continue
        if footprint.courtyard is not None and copper.box_polygon(footprint.courtyard).intersects(zone):
            problems.append(f"{footprint.reference} ({height} mm tall) is in the USB plug zone")
    return problems


def usb_zone() -> shapely.geometry.Polygon:
    """The USB plug zone: the "USB Cable" rule area of the Pico footprint, in the board frame."""
    return shapely.geometry.box(
        constants.TEST_JIG_USB_ZONE_MIN_X,
        constants.TEST_JIG_USB_ZONE_MIN_Y,
        constants.TEST_JIG_USB_ZONE_MAX_X,
        constants.TEST_JIG_USB_ZONE_MAX_Y,
    )


def check_overhang_clearance(dump: models.BoardDump) -> list[str]:
    """The pins of J2 of the board under test reach past the spacer; every jig PCB part near them in plan is lower than
    their underside by ``TEST_JIG_OVERHANG_HEIGHT_CLEARANCE``."""
    zone = header_overhang()
    limit = header_underside_height() - constants.TEST_JIG_OVERHANG_HEIGHT_CLEARANCE
    problems: list[str] = []
    for footprint in dump.footprints:
        if _is_pogo(footprint) or mounting.is_hole(footprint):
            continue
        name = footprint.lib_id.split(":", 1)[-1]
        height = design.BODY_HEIGHTS.get(name)
        if height is None or height <= limit:
            continue
        shapes = [copper.pad_polygon(pad) for pad in footprint.pads]
        if footprint.courtyard is not None:
            shapes.append(copper.box_polygon(footprint.courtyard))
        if any(shape.intersects(zone) for shape in shapes):
            problems.append(f"{footprint.reference} ({height} mm tall) is under the J2 pins of the board under test (limit {limit:.2f} mm)")
    return problems


def header_overhang() -> shapely.geometry.Polygon:
    """Plan of the J2 pins of the board under test beyond its right edge, grown by the plan margin, in the jig frame."""
    tip_x = (
        constants.TEST_JIG_DUT_X
        + constants.CHAIN_HEADER_ROW_X
        + constants.CHAIN_HEADER_BODY_OFFSET
        + constants.CHAIN_HEADER_BODY_DEPTH
        + constants.CHAIN_HEADER_PIN_LENGTH
    )
    half_row = constants.CHAIN_PIN_COUNT * constants.CHAIN_PIN_PITCH / 2
    center_y = constants.TEST_JIG_DUT_Y + constants.CHAIN_CENTER_Y
    margin = constants.TEST_JIG_OVERHANG_PLAN_MARGIN
    return shapely.geometry.box(
        geometry.dut_outline().x_span.end, center_y - half_row - margin, tip_x + margin, center_y + half_row + margin
    )


def header_underside_height() -> float:
    """Height above the jig PCB of the underside of the J2 pins of a board that lies on the pocket floor."""
    return (
        constants.TEST_JIG_FLOOR_HEIGHT
        + constants.DRIVER_BOARD_THICKNESS
        + constants.CHAIN_PIN_AXIS_HEIGHT
        - constants.CHAIN_HEADER_PIN_WIDTH / 2
    )


def check_netlist(dump: models.BoardDump) -> list[str]:
    """The pad nets of the board are those of the design table (the Pico pin map and the circuit)."""
    expected = design.net_of_pin()
    found = {
        f"{footprint.reference}.{pad.name}": pad.net
        for footprint in dump.footprints
        for pad in footprint.pads
        if pad.net and not pad.net.startswith(UNCONNECTED_PREFIX)
    }
    problems = [f"{pin} is on {found.get(pin)!r}, expected {net!r}" for pin, net in expected.items() if found.get(pin) != net]
    problems += _pico_map_problems(dump)
    problems += [f"{pin} is on net {net!r}, which the design table does not list" for pin, net in found.items() if pin not in expected]
    return problems


def check_track_widths(dump: models.BoardDump) -> list[str]:
    """Every track is as wide as the net class of its net says."""
    return [
        f"track on {track.net} is {track.width} mm wide, expected {rules.track_width(track.net)}"
        for track in dump.tracks
        if abs(track.width - rules.track_width(track.net)) > _COPPER_TOLERANCE
    ]


def check_edge_clearance(dump: models.BoardDump) -> list[str]:
    """Copper keeps the minimum distance from the board edge (the Pico pads are the exception only by their own position)."""
    inner = shapely.geometry.box(
        constants.MIN_COPPER_TO_EDGE,
        constants.MIN_COPPER_TO_EDGE,
        constants.TEST_JIG_BOARD_WIDTH - constants.MIN_COPPER_TO_EDGE,
        constants.TEST_JIG_BOARD_HEIGHT - constants.MIN_COPPER_TO_EDGE,
    )
    return [
        f"{item.label} is closer than {constants.MIN_COPPER_TO_EDGE} mm to the board edge"
        for item in copper.copper_items(dump)
        if not inner.buffer(_COPPER_TOLERANCE).contains(item.shape)
    ]


def check_references(dump: models.BoardDump) -> list[str]:
    """Every reference of the design table is on the board once, and no other."""
    expected = {item.reference for item in placement.placements()} | {
        mounting.reference(number) for number in range(1, len(geometry.mounting_holes()) + 1)
    }
    found = [footprint.reference for footprint in dump.footprints]
    problems = [f"{reference} is missing from the board" for reference in sorted(expected - set(found))]
    problems += [f"{reference} is on the board but not in the design table" for reference in sorted(set(found) - expected)]
    problems += [f"{reference} appears twice" for reference in sorted({item for item in found if found.count(item) > 1})]
    return problems


###### PRIVATE ######


_MODEL_REFERENCE = re.compile(r'\(model "([^"]+)"')


def _resolve_model_path(reference: str, project_dir: pathlib.Path) -> pathlib.Path:
    """The file a model reference names, with the KiCad 3D model directory and the project directory substituted."""
    resolved = reference.replace(library.MODEL_DIR_VARIABLE, str(kicad.share_dir() / "3dmodels"))
    resolved = resolved.replace(_PROJECT_VARIABLE, str(project_dir))
    return pathlib.Path(resolved).resolve()


def _pico_map_problems(dump: models.BoardDump) -> list[str]:
    """Each pad of the Pico is on the net of ``design.PICO_PIN_MAP`` (the map that ``jig_pinout.md`` publishes), and a pin
    without a net carries none."""
    pico = next((footprint for footprint in dump.footprints if footprint.reference == design.PICO), None)
    if pico is None:
        return [f"{design.PICO} is not on the board"]
    nets = {pad.name: pad.net for pad in pico.pads}
    problems: list[str] = []
    for entry in design.PICO_PIN_MAP:
        found = nets.get(entry.pin)
        connected = bool(found) and not str(found).startswith(UNCONNECTED_PREFIX)
        if found is None:
            problems.append(f"pin {entry.pin} ({entry.name}) is not on the Pico footprint")
        elif entry.net and found != entry.net:
            problems.append(f"Pico pin {entry.pin} ({entry.name}) is on {found!r}, the pin map says {entry.net!r}")
        elif not entry.net and connected:
            problems.append(f"Pico pin {entry.pin} ({entry.name}) is on {found!r}, the pin map says it is not connected")
    return problems


def _is_pogo(footprint: models.FootprintDump) -> bool:
    return footprint.lib_id.endswith(design.POGO_FOOTPRINT)
