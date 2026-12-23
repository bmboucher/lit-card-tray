"""
Geometry checks of the finished driver board, run on the dump of the saved board file.

Each check returns a list of problem descriptions (empty when it passes). The constraints are those of the board's
design: edge strips, the LED link strip at the bottom, component heights, connector and link pad
positions, mounting holes with their keep-outs, courtyards, track widths per net class, via placement and
silkscreen rules.
"""

import itertools
import math

import shapely.geometry

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.layout import driver as driver_layout
from lit_card_tray.pcb import copper, marks, models, mounting
from lit_card_tray.pcb.driver_board import board, contact_table, design, models as driver_models, parts, placement, rules, silkscreen, supply, testpoints

POGO_NETS: tuple[str, str, str] = ("UPDI", "GND", "+3V3")
"""Nets of the J5 pads 1 to 3."""
BACK_SIDE_REFERENCES: tuple[str, ...] = (design.LINK_REFERENCE, design.POGO_REFERENCE, "SJ1", "SJ2", "SJ3", "SJ4", *(point.reference for point in testpoints.test_points()))
"""The only parts on the back (J4, the programming pads J5, the solder jumpers and the test points TP1 to TP29); none has a body."""

LABEL_MAX_DISTANCE: float = 3.0
"""Farthest a part label of J1 or J2 may lie from the pads of its own connector."""

_TRACK_TOLERANCE: float = 1e-6
_BOTH_COPPER: tuple[models.Layer, models.Layer] = (models.Layer.FRONT_COPPER, models.Layer.BACK_COPPER)
_BOTH_MASK: tuple[models.Layer, models.Layer] = (models.Layer.FRONT_MASK, models.Layer.BACK_MASK)
_PASTE_LAYERS: tuple[models.Layer, models.Layer] = (models.Layer.FRONT_PASTE, models.Layer.BACK_PASTE)
_CLEARED_KINDS: tuple[driver_models.ContactKind, ...] = (
    driver_models.ContactKind.CHAIN_CONNECTOR_HOLE,
    driver_models.ContactKind.UPDI_HEADER_HOLE,
    driver_models.ContactKind.LINK_HOLE,
    driver_models.ContactKind.MOUNTING_HOLE,
)
"""The holes a test contact keeps its distance from (the jig plate needs reliefs for the connector tails, a fitted J3
header and the J4 wires, and alignment pins)."""

SUPPLY_POUR_PADS: dict[models.Layer, tuple[str, ...]] = {
    layer: tuple(pad for reference in design.CHAIN_REFERENCES for pad in supply.chain_pads(reference, net))
    for layer, net in rules.POUR_NETS.items()
}
"""The chain connector pads that one pour piece of each layer must touch, from ``constants.CHAIN_PIN_NETS`` and
``rules.POUR_NETS``: the 5 V pads on the front, the ground pads on the back. The front 5 V pour is cut into islands by the
signal copper, and the supply of the next board arrives through the pads of J2 and J1, so all four 5 V pads must lie on one
piece."""

_POUR_TOUCH_DISTANCE: float = 1e-3
"""Largest gap between a pour fill polygon and a pad for the pad to count as touching it."""

_CONNECTOR_KINDS: tuple[str, ...] = ("pad", "body", "silkscreen")
"""Items of J1 and J2 that reach into the edge strips on purpose."""


def run_all(
    dump: models.BoardDump, stored: driver_models.StoredRoutes, supply_results: list[driver_models.SupplyResult]
) -> list[str]:
    """Every check; the list of problems found. ``supply_results`` are the measured supply paths (``supply.measure``), which
    the caller also writes into the report, so the board is measured once."""
    problems: list[str] = []
    for check in (
        check_outline,
        check_edge_keepout,
        check_link_strip,
        check_heights_and_sides,
        check_connectors,
        check_connector_bodies,
        check_connector_labels,
        check_vias_clear_of_labels,
        check_link_pads,
        check_pogo_pads,
        check_test_pads,
        check_courtyards,
        check_track_widths,
        check_vias,
        check_silkscreen,
        check_repository_text,
        check_pours,
        check_chain_supply_pour_pieces,
    ):
        problems += check(dump)
    problems += check_supply_resistance(supply_results)
    problems += mounting.check_all(dump, driver_layout.mount_holes(), base_models.BoardSide.FRONT)
    problems += check_routes_applied(dump, stored)
    problems += marks.check_marks(dump, silkscreen.MARKS)
    return problems


def check_outline(dump: models.BoardDump) -> list[str]:
    """The outline is 62.4 x 40.0 (plus the outline stroke) at the lower-left origin."""
    outline = dump.outline
    if outline is None:
        return ["the board has no outline"]
    stroke = constants.PCB_OUTLINE_WIDTH
    expected = (-stroke / 2, -stroke / 2, constants.DRIVER_BOARD_WIDTH + stroke / 2, constants.DRIVER_BOARD_HEIGHT + stroke / 2)
    found = (outline.min_x, outline.min_y, outline.max_x, outline.max_y)
    if any(abs(actual - wanted) > constants.PCB_GEOMETRY_TOLERANCE for actual, wanted in zip(found, expected, strict=True)):
        return [f"outline {found} differs from {expected}"]
    if abs(dump.thickness - constants.DRIVER_BOARD_THICKNESS) > constants.PCB_GEOMETRY_TOLERANCE:
        return [f"board thickness {dump.thickness} is not {constants.DRIVER_BOARD_THICKNESS}"]
    return []


def check_edge_keepout(dump: models.BoardDump) -> list[str]:
    """Nothing within 1.5 mm of the left and right edges, on either side: pads, bodies, vias, tracks, silkscreen. The pads,
    body and graphics of J1 and J2 are exempt; their tracks and vias are not."""
    low = constants.DRIVER_EDGE_KEEPOUT
    high = constants.DRIVER_BOARD_WIDTH - constants.DRIVER_EDGE_KEEPOUT
    problems: list[str] = []
    for kind, reference, box in _items(dump):
        if kind in _CONNECTOR_KINDS and reference.split(".")[0] in design.CHAIN_REFERENCES:
            continue
        if box.min_x < low - constants.PCB_GEOMETRY_TOLERANCE or box.max_x > high + constants.PCB_GEOMETRY_TOLERANCE:
            problems.append(f"{kind} {reference} is within {constants.DRIVER_EDGE_KEEPOUT} mm of a side edge: x {box.min_x:.3f}..{box.max_x:.3f}")
    return problems


def check_link_strip(dump: models.BoardDump) -> list[str]:
    """Below y = 4.5: only J4, no via, no back pour (the front pour reaches down to ``MIN_COPPER_TO_EDGE``); tracks at
    least 1.0 above the edge; only tracks of the link nets (on either layer, since the J4 pads are on both)."""
    limit = constants.DRIVER_LINK_KEEPOUT_HEIGHT
    problems: list[str] = []
    for footprint in dump.footprints:
        if footprint.reference != design.LINK_REFERENCE and not mounting.is_hole(footprint):
            for box in _footprint_boxes(footprint):
                if box.min_y < limit - constants.PCB_GEOMETRY_TOLERANCE:
                    problems.append(f"{footprint.reference} extends into the LED link strip (y {box.min_y:.3f})")
    problems += [f"via at {via.position.x:.2f}, {via.position.y:.2f} is in the LED link strip" for via in dump.vias if via.position.y - via.diameter / 2 < limit - constants.PCB_GEOMETRY_TOLERANCE]
    for zone in dump.zones:
        allowed = constants.MIN_COPPER_TO_EDGE if zone.layers == [models.Layer.FRONT_COPPER] else limit
        if not zone.is_keepout and zone.bounds.min_y < allowed - constants.PCB_GEOMETRY_TOLERANCE:
            problems.append(f"zone {zone.net} {zone.layers} reaches y {zone.bounds.min_y:.3f}")
    link_nets = set(constants.BACK_END_PAD_NAMES)
    for track in dump.tracks:
        lowest = min(track.start.y, track.end.y) - track.width / 2
        if lowest < constants.DRIVER_LINK_TRACK_MIN_HEIGHT - constants.PCB_GEOMETRY_TOLERANCE:
            problems.append(f"track {track.net} reaches y {lowest:.3f} (minimum {constants.DRIVER_LINK_TRACK_MIN_HEIGHT})")
        if lowest < limit - constants.PCB_GEOMETRY_TOLERANCE and track.net not in link_nets:
            problems.append(f"track {track.net} on {track.layer.value} enters the LED link strip")
    return problems


def check_heights_and_sides(dump: models.BoardDump) -> list[str]:
    """Front parts have a known body height of at most DRIVER_FRONT_HEIGHT_LIMIT (6.0); the back carries only J4, J5, the jumpers and the test pads."""
    problems: list[str] = []
    for footprint in dump.footprints:
        package = footprint.lib_id.split(":", 1)[-1]
        if footprint.side == base_models.BoardSide.BACK:
            if footprint.reference not in BACK_SIDE_REFERENCES:
                problems.append(f"{footprint.reference} is on the back but is not a back-side part")
            continue
        if footprint.reference in BACK_SIDE_REFERENCES:
            problems.append(f"{footprint.reference} should be on the back")
        if package not in design.BODY_HEIGHTS:
            problems.append(f"{footprint.reference} ({package}) has no body height")
            continue
        height = design.BODY_HEIGHTS[package]
        if height is not None and height >constants.DRIVER_FRONT_HEIGHT_LIMIT + constants.PCB_GEOMETRY_TOLERANCE:
            problems.append(f"{footprint.reference} is {height} mm tall (limit {constants.DRIVER_FRONT_HEIGHT_LIMIT})")
    return problems


def check_connectors(dump: models.BoardDump) -> list[str]:
    """J1 (socket) and J2 (pin header): the right footprint, on the front at rotation 0 without silkscreen graphics of
    their own, every pad of the stock size and drill at its place in the pin row and on the net of ``CHAIN_PIN_NETS``,
    and pad k of both at the same y and on the same net."""
    problems: list[str] = []
    rows = {"J1": constants.CHAIN_SOCKET_ROW_X, "J2": constants.CHAIN_HEADER_ROW_X}
    footprint_names = {"J1": design.CHAIN_SOCKET_FOOTPRINT, "J2": design.CHAIN_HEADER_FOOTPRINT}
    found: dict[str, dict[str, models.PadDump]] = {}
    for reference, row_x in rows.items():
        footprint = _find(dump, reference)
        package = footprint.lib_id.split(":", 1)[-1]
        if package != footprint_names[reference]:
            problems.append(f"{reference} uses {package}, expected {footprint_names[reference]}")
        if footprint.silkscreen is not None:
            problems.append(f"{reference} has silkscreen graphics of its own")
        if footprint.side != base_models.BoardSide.FRONT:
            problems.append(f"{reference} is not on the front")
        if abs(footprint.rotation) > constants.PCB_GEOMETRY_TOLERANCE:
            problems.append(f"{reference} is rotated by {footprint.rotation}")
        pads = {pad.name: pad for pad in footprint.pads}
        found[reference] = pads
        if sorted(pads) != sorted(str(number) for number in range(1, constants.CHAIN_PIN_COUNT + 1)):
            problems.append(f"{reference} has pads {sorted(pads)}")
            continue
        for number in range(1, constants.CHAIN_PIN_COUNT + 1):
            pad = pads[str(number)]
            if pad.drill is None or abs(pad.drill - constants.CHAIN_PAD_DRILL) > constants.PCB_GEOMETRY_TOLERANCE:
                problems.append(f"{reference} pad {number} has drill {pad.drill}, expected {constants.CHAIN_PAD_DRILL}")
            if max(abs(pad.size.x - constants.CHAIN_PAD_SIZE), abs(pad.size.y - constants.CHAIN_PAD_SIZE)) > constants.PCB_GEOMETRY_TOLERANCE:
                problems.append(f"{reference} pad {number} is {pad.size.x:.3f} x {pad.size.y:.3f}, expected {constants.CHAIN_PAD_SIZE}")
            expected = (row_x, _chain_pin_y(number))
            if abs(pad.position.x - expected[0]) > constants.PCB_GEOMETRY_TOLERANCE or abs(pad.position.y - expected[1]) > constants.PCB_GEOMETRY_TOLERANCE:
                problems.append(f"{reference} pad {number} is at {pad.position.x:.3f}, {pad.position.y:.3f}, expected {expected[0]:.3f}, {expected[1]:.3f}")
            if pad.net != constants.CHAIN_PIN_NETS[number - 1]:
                problems.append(f"{reference} pad {number} is on net {pad.net!r}, expected {constants.CHAIN_PIN_NETS[number - 1]!r}")
    for number in range(1, constants.CHAIN_PIN_COUNT + 1):
        first, second = (found[reference].get(str(number)) for reference in rows)
        if first is None or second is None:
            continue
        if abs(first.position.y - second.position.y) > constants.PCB_GEOMETRY_TOLERANCE or first.net != second.net:
            problems.append(f"pad {number} of J1 and J2 differ in y or net")
    return problems


def check_connector_labels(dump: models.BoardDump) -> list[str]:
    """The front texts that name the part to fit at J1 and J2 exist once, lie on the board and are not under the
    connector's body (they would be hidden once the part is soldered)."""
    problems: list[str] = []
    board_box = shapely.geometry.box(0.0, 0.0, constants.DRIVER_BOARD_WIDTH, constants.DRIVER_BOARD_HEIGHT)
    for reference, label in (("J1", silkscreen.SOCKET_LABEL), ("J2", silkscreen.HEADER_LABEL)):
        found = [item for item in dump.texts if item.text == label and item.layer == models.Layer.FRONT_SILK]
        if len(found) != 1:
            problems.append(f"expected one front text {label!r}, found {len(found)}")
            continue
        box = copper.box_polygon(found[0].bounds)
        if not board_box.contains(box):
            problems.append(f"text {label!r} is not on the board")
        connector = _find(dump, reference)
        if connector.fabrication is not None and box.intersects(copper.box_polygon(connector.fabrication)):
            problems.append(f"text {label!r} is under the body of {reference}")
        own = _pad_distance(box, connector)
        other = _pad_distance(box, _find(dump, "J2" if reference == "J1" else "J1"))
        if own > LABEL_MAX_DISTANCE or own >= other:
            problems.append(f"text {label!r} is not beside {reference} ({own:.1f} mm from its pads, {other:.1f} mm from the other connector's)")
    return problems


def check_vias_clear_of_labels(dump: models.BoardDump) -> list[str]:
    """No via lies under a pin name of J1 or J2 or under one of the two part labels, on the text bounds of the board."""
    names = {*silkscreen.CHAIN_PIN_NAMES, silkscreen.SOCKET_LABEL, silkscreen.HEADER_LABEL}
    problems: list[str] = []
    for item in dump.texts:
        if item.layer != models.Layer.FRONT_SILK or item.text not in names:
            continue
        if item.text in silkscreen.CHAIN_PIN_NAMES and not _near_connector_row(dump, item):
            continue
        box = copper.box_polygon(item.bounds)
        for via in dump.vias:
            if box.intersects(shapely.geometry.Point(via.position.x, via.position.y).buffer(via.diameter / 2)):
                problems.append(f"via {via.net} at {via.position.x:.2f}, {via.position.y:.2f} is under the text {item.text!r}")
    return problems


def check_connector_bodies(dump: models.BoardDump) -> list[str]:
    """No other front part has its courtyard or body under or against the courtyard of J1 or J2 (which includes the part
    of the connector beyond the board edge)."""
    problems: list[str] = []
    for reference in design.CHAIN_REFERENCES:
        connector = _find(dump, reference)
        if connector.courtyard is None:
            problems.append(f"{reference} has no courtyard")
            continue
        zone = copper.box_polygon(connector.courtyard)
        for other in dump.footprints:
            if other.reference in design.CHAIN_REFERENCES or mounting.is_hole(other) or other.side != connector.side:
                continue
            for box in (other.courtyard, other.fabrication):
                if box is not None and zone.distance(copper.box_polygon(box)) < constants.PCB_GEOMETRY_TOLERANCE:
                    problems.append(f"{other.reference} is under or against the body of {reference}")
                    break
    return problems


def check_link_pads(dump: models.BoardDump) -> list[str]:
    """J4: eight plated holes on the back-side footprint, at the centres of ``layout.driver.link_pads()`` (seen from the
    front), 1.0 mm drill, round 1.7 mm pads on both copper layers with a mask opening on both sides, and its nets
    (L0, P0, L1, P1, L2, P2, L3, P3 by increasing x)."""
    footprint = _find(dump, design.LINK_REFERENCE)
    problems: list[str] = []
    if footprint.side != base_models.BoardSide.BACK:
        problems.append("J4 is not on the back")
    pads = {pad.name: pad for pad in footprint.pads}
    if sorted(pads) != sorted(str(number) for number in range(1, len(driver_layout.link_pads()) + 1)):
        return problems + [f"J4 has pads {sorted(pads)}"]
    centers = parts.link_pad_centers()
    for number, (link, center) in enumerate(zip(driver_layout.link_pads(), centers, strict=True), start=1):
        pad = pads[str(number)]
        found = (pad.position.x, pad.position.y, pad.size.x, pad.size.y, pad.drill if pad.drill is not None else 0.0)
        diameter = constants.DRIVER_LINK_PAD_DIAMETER
        expected = (center.x, center.y, diameter, diameter, constants.DRIVER_LINK_HOLE_DRILL)
        if any(abs(actual - wanted) > constants.PCB_GEOMETRY_TOLERANCE for actual, wanted in zip(found, expected, strict=True)):
            problems.append(f"J4 pad {number} is {found}, expected {expected}")
        if pad.net != link.net:
            problems.append(f"J4 pad {number} is on net {pad.net!r}, expected {link.net!r}")
        if pad.kind != models.PadKind.THROUGH_HOLE:
            problems.append(f"J4 pad {number} is not a plated through hole ({pad.kind.value})")
        problems += _missing_layers(f"J4 pad {number}", pad, _BOTH_COPPER + _BOTH_MASK)
        problems += _unexpected_layers(f"J4 pad {number}", pad, _PASTE_LAYERS)
    return problems


def check_pogo_pads(dump: models.BoardDump) -> list[str]:
    """J5: three pads of ``DRIVER_POGO_PAD_DIAMETER`` width and height in one row at ``DRIVER_POGO_PAD_PITCH``, from the placement of
    J5 to the right (as seen from the front), on the back copper and mask only (no hole, no paste, no front copper), on the
    nets UPDI, GND and +3V3 in that order, with the part on the back."""
    footprint = _find(dump, design.POGO_REFERENCE)
    problems: list[str] = []
    if footprint.side != base_models.BoardSide.BACK:
        problems.append("J5 is not on the back")
    origin = next(item for item in placement.placements() if item.reference == design.POGO_REFERENCE)
    pads = {pad.name: pad for pad in footprint.pads}
    if sorted(pads) != ["1", "2", "3"]:
        return problems + [f"J5 has pads {sorted(pads)}"]
    for number, net in enumerate(POGO_NETS, start=1):
        pad = pads[str(number)]
        diameter = constants.DRIVER_POGO_PAD_DIAMETER
        expected = (origin.x + (number - 1) * constants.DRIVER_POGO_PAD_PITCH, origin.y, diameter, diameter)
        found = (pad.position.x, pad.position.y, pad.size.x, pad.size.y)
        if any(abs(actual - wanted) > constants.PCB_GEOMETRY_TOLERANCE for actual, wanted in zip(found, expected, strict=True)):
            problems.append(f"J5 pad {number} is {found}, expected {expected}")
        if pad.net != net:
            problems.append(f"J5 pad {number} is on net {pad.net!r}, expected {net!r}")
        problems += _surface_pad_problems(f"J5 pad {number}", pad)
    return problems


def check_test_pads(dump: models.BoardDump) -> list[str]:
    """TP1 to TP29 (``testpoints.test_points()``): each footprint is on the back with one pad of ``DRIVER_TEST_PAD_DIAMETER``
    width and height (the dump has no pad shape; the library footprint is round) on the back copper and mask only, at its
    place on its net; the board has no test point that is not in the table. Every two test contacts (the test pads and the
    pads of J5) are at least ``DRIVER_TEST_PAD_MIN_PITCH`` apart; each lies at least ``DRIVER_TEST_PAD_HOLE_CLEARANCE`` from
    the centre of every J1, J2, J3 and J4 hole and every mounting hole, and clear of the link strip."""
    problems: list[str] = []
    wanted = {point.reference: point for point in testpoints.test_points()}
    on_board = {item.reference: item for item in dump.footprints}
    for reference, point in wanted.items():
        if reference not in on_board:
            problems.append(f"{reference} is missing")
        else:
            problems += _test_point_problems(on_board[reference], point)
    problems += [
        f"{reference} is not in the test point table"
        for reference in on_board
        if design.reference_sort_key(reference)[0] == testpoints.REFERENCE_PREFIX and reference not in wanted
    ]
    contacts = contact_table.surface_rows(dump)
    for first, second in itertools.combinations(contacts, 2):
        distance = _distance(first, second)
        if distance < constants.DRIVER_TEST_PAD_MIN_PITCH - constants.PCB_GEOMETRY_TOLERANCE:
            problems.append(f"test contacts {first.reference}.{first.pad} and {second.reference}.{second.pad} are {distance:.3f} apart")
    holes = [row for row in contact_table.rows(dump) if row.kind in _CLEARED_KINDS]
    for contact, hole in itertools.product(contacts, holes):
        distance = _distance(contact, hole)
        if distance < constants.DRIVER_TEST_PAD_HOLE_CLEARANCE - constants.PCB_GEOMETRY_TOLERANCE:
            problems.append(f"test contact {contact.reference}.{contact.pad} is {distance:.3f} from the centre of {hole.reference} {hole.pad}")
    problems += [
        f"test contact {contact.reference}.{contact.pad} is in the LED link strip"
        for contact in contacts
        if contact.y - contact.pad_diameter / 2 < constants.DRIVER_LINK_KEEPOUT_HEIGHT - constants.PCB_GEOMETRY_TOLERANCE
    ]
    return problems


def check_courtyards(dump: models.BoardDump) -> list[str]:
    """No two courtyards on the same side overlap."""
    problems: list[str] = []
    for side in base_models.BoardSide:
        boxes = [
            (item.reference, copper.box_polygon(item.courtyard))
            for item in dump.footprints
            if item.side == side and item.courtyard is not None and item.reference != design.LINK_REFERENCE and not mounting.is_hole(item)
        ]
        for (first, first_box), (second, second_box) in itertools.combinations(boxes, 2):
            if first_box.intersection(second_box).area > _TRACK_TOLERANCE:
                problems.append(f"courtyards of {first} and {second} overlap on the {side.value}")
    return problems


def check_track_widths(dump: models.BoardDump) -> list[str]:
    """No track is narrower than the width of its net class."""
    return [
        f"track on {track.net} is {track.width} wide, class {rules.class_of(track.net)} needs {rules.track_width(track.net)}"
        for track in dump.tracks
        if track.width < rules.track_width(track.net) - _TRACK_TOLERANCE
    ]


def check_vias(dump: models.BoardDump) -> list[str]:
    """Vias are 0.3/0.6 and none lies in the solderable area (mask opening) of a pad."""
    problems: list[str] = []
    solderable = [
        (footprint.reference, pad.name, copper.pad_polygon(pad))
        for footprint in dump.footprints
        for pad in footprint.pads
        if models.Layer.FRONT_MASK in pad.layers or models.Layer.BACK_MASK in pad.layers
    ]
    for via in dump.vias:
        if abs(via.drill - constants.VIA_DRILL) > constants.PCB_GEOMETRY_TOLERANCE or abs(via.diameter - constants.VIA_DIAMETER) > constants.PCB_GEOMETRY_TOLERANCE:
            problems.append(f"via {via.net} is {via.drill}/{via.diameter}")
        disc = shapely.geometry.Point(via.position.x, via.position.y).buffer(via.diameter / 2)
        problems += [
            f"via {via.net} at {via.position.x:.2f}, {via.position.y:.2f} is inside the mask opening of {reference}.{pad}"
            for reference, pad, polygon in solderable
            if disc.intersects(polygon)
        ]
    return problems


def check_silkscreen(dump: models.BoardDump) -> list[str]:
    """Silkscreen text is at least 1.0 high and 0.15 thick, off every pad, and never overlaps other text."""
    problems: list[str] = []
    silk = [item for item in dump.texts if item.layer in (models.Layer.FRONT_SILK, models.Layer.BACK_SILK)]
    for item in silk:
        if item.height < constants.PCB_SILK_MIN_TEXT_HEIGHT - constants.PCB_GEOMETRY_TOLERANCE or item.thickness < constants.PCB_SILK_MIN_STROKE - constants.PCB_GEOMETRY_TOLERANCE:
            problems.append(f"text {item.text!r} is {item.height} high, {item.thickness} thick")
    for first, second in itertools.combinations(silk, 2):
        if first.layer == second.layer and copper.box_polygon(first.bounds).intersection(copper.box_polygon(second.bounds)).area > _TRACK_TOLERANCE:
            problems.append(f"texts {first.text!r} and {second.text!r} overlap")
    for item in silk:
        copper_layer = models.Layer.FRONT_COPPER if item.layer == models.Layer.FRONT_SILK else models.Layer.BACK_COPPER
        for footprint in dump.footprints:
            for pad in footprint.pads:
                on_side = copper_layer in pad.layers or models.Layer.FRONT_COPPER in pad.layers and models.Layer.BACK_COPPER in pad.layers
                if on_side and copper.box_polygon(item.bounds).intersects(copper.pad_polygon(pad)):
                    problems.append(f"text {item.text!r} touches pad {footprint.reference}.{pad.name}")
    return problems


def check_repository_text(dump: models.BoardDump) -> list[str]:
    """The repository address is on the back silkscreen exactly once, mirrored, and at least ``PCB_SILK_PAD_CLEARANCE``
    from every pad, hole and other back text."""
    found = [item for item in dump.texts if item.layer == models.Layer.BACK_SILK and item.text == silkscreen.REPOSITORY_TEXT]
    if len(found) != 1:
        return [f"the repository address {silkscreen.REPOSITORY_TEXT!r} is on the back {len(found)} times, expected once"]
    problems: list[str] = []
    if not found[0].mirrored:
        problems.append(f"the repository address {silkscreen.REPOSITORY_TEXT!r} is not mirrored on the back")
    return problems + marks.check_clearance(dump, models.Layer.BACK_SILK, [(found[0].text, found[0].bounds)])


def check_pours(dump: models.BoardDump) -> list[str]:
    """Each copper layer has exactly one filled pour, on the net of ``rules.POUR_NETS``, with the expected outline (the
    front one reaches down to ``MIN_COPPER_TO_EDGE``, the back one stops at the link strip)."""
    problems: list[str] = []
    for layer, net in rules.POUR_NETS.items():
        outline = board.pour_outline(layer)
        expected = (outline[0].x, outline[0].y, outline[2].x, outline[2].y)
        zones = [zone for zone in dump.zones if zone.layers == [layer] and not zone.is_keepout]
        if len(zones) != 1 or zones[0].net != net:
            problems.append(f"expected one {net} pour on {layer.value}, found {[zone.net for zone in zones]}")
            continue
        bounds = zones[0].bounds
        found = (bounds.min_x, bounds.min_y, bounds.max_x, bounds.max_y)
        if any(abs(actual - wanted) > constants.PCB_GEOMETRY_TOLERANCE for actual, wanted in zip(found, expected, strict=True)):
            problems.append(f"{net} pour on {layer.value} spans {found}, expected {expected}")
        if not zones[0].filled:
            problems.append(f"{net} pour on {layer.value} is not filled")
    return problems


def check_chain_supply_pour_pieces(dump: models.BoardDump) -> list[str]:
    """On each copper layer the pads of ``SUPPLY_POUR_PADS`` are all touched by one and the same fill polygon of the pour
    (on the front the 5 V pads, on the back the ground pads), so the chain supply does not depend on a single thin track."""
    problems: list[str] = []
    for layer, labels in SUPPLY_POUR_PADS.items():
        net = rules.POUR_NETS[layer]
        fills = [
            (index, copper.fill_polygon(fill))
            for index, fill in enumerate(fill for zone in dump.zones if zone.net == net and not zone.is_keepout for fill in zone.fill)
            if fill.layer == layer
        ]
        touching: dict[str, set[int]] = {}
        for label in labels:
            reference, pad_name = label.split(".")
            pad = next((item for item in _find(dump, reference).pads if item.name == pad_name), None)
            if pad is None:
                problems.append(f"{label} does not exist")
                continue
            pad_shape = copper.pad_outline(pad)
            touching[label] = {index for index, polygon in fills if polygon.distance(pad_shape) < _POUR_TOUCH_DISTANCE}
        if len(touching) < len(labels):
            continue
        shared = {index for index, _ in fills}
        for indexes in touching.values():
            shared &= indexes
        if not shared:
            groups = "; ".join(f"{label}: {sorted(indexes)}" for label, indexes in touching.items())
            problems.append(f"the {net} pads {', '.join(labels)} on {layer.value} do not touch one pour piece (fill polygons {groups})")
    return problems


def check_supply_resistance(results: list[driver_models.SupplyResult]) -> list[str]:
    """Each supply path (the rails and the decoupling loops of every driver) has a resistance within the limit of its kind
    (``supply.SUPPLY_LIMITS_MILLIOHM``); a cut pour or a long detour exceeds it, and so does a path that has no pad at one
    end."""
    return [
        f"{result.path.description} ({result.path.net}): {supply.describe(result)}, limit {result.path.limit_milliohm:.1f} milliohm"
        for result in results
        if not result.within_limit
    ]


def check_routes_applied(dump: models.BoardDump, stored: driver_models.StoredRoutes) -> list[str]:
    """The board carries exactly the stored tracks and vias."""
    problems: list[str] = []
    if len(dump.tracks) != len(stored.tracks):
        problems.append(f"board has {len(dump.tracks)} tracks, the stored routes have {len(stored.tracks)}")
    if len(dump.vias) != len(stored.vias):
        problems.append(f"board has {len(dump.vias)} vias, the stored routes have {len(stored.vias)}")
    return problems


###### PRIVATE ######


def _pad_layers(pad: models.PadDump) -> set[models.Layer]:
    """The layers of a pad, with ``*.Cu`` and ``*.Mask`` expanded to both sides."""
    present = set(pad.layers)
    if models.Layer.ALL_COPPER in present:
        present |= set(_BOTH_COPPER)
    if models.Layer.ALL_MASK in present:
        present |= set(_BOTH_MASK)
    return present


def _missing_layers(label: str, pad: models.PadDump, wanted: tuple[models.Layer, ...]) -> list[str]:
    """One problem when the pad lacks some of the layers."""
    missing = [layer.value for layer in wanted if layer not in _pad_layers(pad)]
    return [f"{label} lacks the layers {missing}"] if missing else []


def _unexpected_layers(label: str, pad: models.PadDump, unwanted: tuple[models.Layer, ...]) -> list[str]:
    """One problem when the pad is on any of the layers."""
    found = [layer.value for layer in unwanted if layer in _pad_layers(pad)]
    return [f"{label} is on the layers {found}"] if found else []


def _surface_pad_problems(label: str, pad: models.PadDump) -> list[str]:
    """Problems of a bare surface pad that must lie on the back only: a hole, a missing back layer, front copper or mask, or paste."""
    problems: list[str] = []
    if pad.kind != models.PadKind.SMD or pad.drill is not None:
        problems.append(f"{label} is not a plain surface pad ({pad.kind.value}, drill {pad.drill})")
    problems += _missing_layers(label, pad, (models.Layer.BACK_COPPER, models.Layer.BACK_MASK))
    problems += _unexpected_layers(label, pad, (models.Layer.FRONT_COPPER, models.Layer.FRONT_MASK, *_PASTE_LAYERS))
    return problems


def _test_point_problems(footprint: models.FootprintDump, point: driver_models.TestPoint) -> list[str]:
    """Problems of one test point: side, number of pads, size, place, net, layers."""
    reference = footprint.reference
    problems: list[str] = []
    if footprint.side != base_models.BoardSide.BACK:
        problems.append(f"{reference} is not on the back")
    if len(footprint.pads) != 1:
        return problems + [f"{reference} has {len(footprint.pads)} pads"]
    pad = footprint.pads[0]
    diameter = constants.DRIVER_TEST_PAD_DIAMETER
    found = (pad.position.x, pad.position.y, pad.size.x, pad.size.y)
    expected = (point.x, point.y, diameter, diameter)
    if any(abs(actual - wanted) > constants.PCB_GEOMETRY_TOLERANCE for actual, wanted in zip(found, expected, strict=True)):
        problems.append(f"{reference} pad is {found}, expected {expected}")
    if pad.net != point.net:
        problems.append(f"{reference} is on net {pad.net!r}, expected {point.net!r}")
    return problems + _surface_pad_problems(reference, pad)


def _distance(first: driver_models.ContactRow, second: driver_models.ContactRow) -> float:
    return math.hypot(first.x - second.x, first.y - second.y)


def _pad_distance(box: shapely.geometry.Polygon, connector: models.FootprintDump) -> float:
    """Distance from a text box to the nearest pad of a connector."""
    return min(box.distance(copper.pad_polygon(pad)) for pad in connector.pads)


def _near_connector_row(dump: models.BoardDump, item: models.TextDump) -> bool:
    """Whether a text lies beside a row of holes of J1 or J2 (the pin names print only there)."""
    box = copper.box_polygon(item.bounds)
    return any(_pad_distance(box, _find(dump, reference)) <= LABEL_MAX_DISTANCE for reference in design.CHAIN_REFERENCES)


def _chain_pin_y(number: int) -> float:
    """Board y of pin ``number`` of J1 and J2; written out again here so that the check does not depend on the
    placement code it checks."""
    top = constants.CHAIN_CENTER_Y + (constants.CHAIN_PIN_COUNT - 1) / 2 * constants.CHAIN_PIN_PITCH
    return top - (number - 1) * constants.CHAIN_PIN_PITCH


def _find(dump: models.BoardDump, reference: str) -> models.FootprintDump:
    return next(item for item in dump.footprints if item.reference == reference)


def _footprint_boxes(footprint: models.FootprintDump) -> list[models.BoundingBox]:
    boxes = [box for box in (footprint.courtyard, footprint.fabrication) if box is not None]
    return boxes + [_pad_box(pad) for pad in footprint.pads]


def _pad_box(pad: models.PadDump) -> models.BoundingBox:
    return models.BoundingBox(
        min_x=pad.position.x - pad.size.x / 2,
        min_y=pad.position.y - pad.size.y / 2,
        max_x=pad.position.x + pad.size.x / 2,
        max_y=pad.position.y + pad.size.y / 2,
    )


def _items(dump: models.BoardDump) -> list[tuple[str, str, models.BoundingBox]]:
    """Every object the edge keep-out applies to: (kind, name, bounding box)."""
    items: list[tuple[str, str, models.BoundingBox]] = []
    for footprint in dump.footprints:
        items += [("pad", f"{footprint.reference}.{pad.name}", _pad_box(pad)) for pad in footprint.pads]
        for kind, box in (("body", footprint.fabrication), ("silkscreen", footprint.silkscreen)):
            if box is not None:
                items.append((kind, footprint.reference, box))
    for via in dump.vias:
        radius = via.diameter / 2
        items.append(("via", via.net, models.BoundingBox(min_x=via.position.x - radius, min_y=via.position.y - radius, max_x=via.position.x + radius, max_y=via.position.y + radius)))
    for track in dump.tracks:
        half = track.width / 2
        items.append(
            (
                "track",
                track.net,
                models.BoundingBox(
                    min_x=min(track.start.x, track.end.x) - half,
                    min_y=min(track.start.y, track.end.y) - half,
                    max_x=max(track.start.x, track.end.x) + half,
                    max_y=max(track.start.y, track.end.y) + half,
                ),
            )
        )
    items += [("text", text.text, text.bounds) for text in dump.texts if text.layer in (models.Layer.FRONT_SILK, models.Layer.BACK_SILK)]
    return items
