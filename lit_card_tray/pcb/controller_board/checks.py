"""
Geometry checks of the finished controller board, run on the dump of the saved board file.

Each check returns a list of problem descriptions (empty when it passes). The checks that hold for every board of the
driver board's outline (outline, side edge strips, vias, silkscreen size and overlap, stored routes) are those of the
driver board.
"""

import itertools
import typing

import shapely.geometry
import shapely.geometry.base

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.jig import geometry
from lit_card_tray.layout import compartment, frames
from lit_card_tray.layout import driver as driver_layout
from lit_card_tray.pcb import copper, marks, models, mounting
from lit_card_tray.pcb.controller_board import board, design, rules, silkscreen, supply, testpoints
from lit_card_tray.pcb.controller_board import models as controller_models
from lit_card_tray.pcb.driver_board import checks as driver_checks
from lit_card_tray.pcb.driver_board import contact_table
from lit_card_tray.pcb.driver_board import models as driver_models
from lit_card_tray.pcb.driver_board import parts as driver_parts
from lit_card_tray.pcb.driver_board import placement as driver_placement
from lit_card_tray.pcb.test_jig import design as jig_design

UNCONNECTED_PREFIX: str = "unconnected-"
"""KiCad names the net of a pad left unconnected by a no-connect flag this way."""

_PIN_CONNECTOR_NAMES: tuple[str, ...] = ("PinHeader", "PinSocket")
"""Parts of a footprint name that mark a pin header or socket."""

_PIN_ONE_SIDES: dict[str, tuple[int, int]] = {
    "C1": (1, 0),
    "C9": (-1, 0),
    "D1": (1, 0),
    "Q1": (-1, 1),
    "Q2": (1, 1),
    "U1": (-1, 1),
    "U2": (1, 1),
}
"""For each polarised or pin-critical part, the side of its centre that pad 1 lies on: the sign of x and of y, 0 for
level with the centre."""

_TOLERANCE: float = 1e-6
_POUR_TOUCH_DISTANCE: float = 1e-3
_MILLIOHM_PER_OHM: float = 1e3
_POUR_PADS: dict[models.Layer, tuple[str, ...]] = {
    layer: tuple(
        f"{design.HEADER_REFERENCE}.{number}"
        for number, pin_net in enumerate(constants.CHAIN_PIN_NETS, start=1)
        if pin_net == net
    )
    for layer, net in rules.POUR_NETS.items()
}
"""The pads of J2 that one piece of the pour of each layer touches."""


def run_all(
    dump: models.BoardDump,
    stored: driver_models.StoredRoutes,
    supply_results: list[controller_models.SupplyResult],
) -> list[str]:
    """Every check; the list of problems found. A board that is not routed has no supply results and no pour checks."""
    problems: list[str] = []
    for check in (
        driver_checks.check_outline,
        driver_checks.check_edge_keepout,
        driver_checks.check_vias,
        driver_checks.check_silkscreen,
        check_netlist,
        check_parts_front_and_low,
        check_only_pin_header,
        check_part_orientation,
        check_wire_holes,
        check_jig_contacts,
        check_bare_pin_places,
        check_nothing_past_left_edge,
        check_header,
        check_jumper_labels,
        check_iron_clearance,
        check_through_hole_joints,
        check_courtyards,
        check_track_widths,
        check_pours,
    ):
        problems += check(dump)
    if stored.complete:
        problems += check_supply_pour_pieces(dump)
    problems += check_supply_resistance(supply_results)
    problems += mounting.check_all(dump, driver_layout.mount_holes(), base_models.BoardSide.FRONT)
    problems += driver_checks.check_routes_applied(dump, stored)
    return problems + marks.check_marks(dump, silkscreen.MARKS)


def check_netlist(dump: models.BoardDump) -> list[str]:
    """The pad nets of the board are those of the design table."""
    expected = design.net_of_pin()
    found = {
        f"{footprint.reference}.{pad.name}": pad.net
        for footprint in dump.footprints
        for pad in footprint.pads
        if pad.net and not pad.net.startswith(UNCONNECTED_PREFIX)
    }
    problems = [f"{pin} is on {found.get(pin)!r}, expected {net!r}" for pin, net in expected.items() if found.get(pin) != net]
    return problems + [f"{pin} is on net {net!r}, which the design table does not list" for pin, net in found.items() if pin not in expected]


def check_parts_front_and_low(dump: models.BoardDump) -> list[str]:
    """Every footprint with a body is on the front, and every footprint has a known height of at most
    ``DRIVER_FRONT_HEIGHT_LIMIT``."""
    problems: list[str] = []
    for footprint in dump.footprints:
        package = footprint.lib_id.split(":", 1)[-1]
        if footprint.side != base_models.BoardSide.FRONT and design.BODY_HEIGHTS.get(package) is not None:
            problems.append(f"{footprint.reference} is not on the front")
        if package not in design.BODY_HEIGHTS:
            problems.append(f"{footprint.reference} ({package}) has no body height")
            continue
        height = design.BODY_HEIGHTS[package]
        if height is not None and height > constants.DRIVER_FRONT_HEIGHT_LIMIT:
            problems.append(f"{footprint.reference} is {height} mm tall (limit {constants.DRIVER_FRONT_HEIGHT_LIMIT})")
    return problems


def check_only_pin_header(dump: models.BoardDump) -> list[str]:
    """J2 is the only pin header or socket, and the only plated holes are those of J2, of J4 and of the mounting holes."""
    holes_allowed = (design.HEADER_REFERENCE, design.WIRE_HOLES_REFERENCE)
    problems: list[str] = []
    for footprint in dump.footprints:
        package = footprint.lib_id.split(":", 1)[-1]
        if footprint.reference != design.HEADER_REFERENCE and any(name in package for name in _PIN_CONNECTOR_NAMES):
            problems.append(f"{footprint.reference} ({package}) is a second pin header")
        plated = any(pad.drill is not None and pad.kind == models.PadKind.THROUGH_HOLE for pad in footprint.pads)
        if plated and footprint.reference not in holes_allowed and not mounting.is_hole(footprint):
            problems.append(f"{footprint.reference} has a plated hole")
    return problems


def check_part_orientation(dump: models.BoardDump) -> list[str]:
    """Each polarised or pin-critical part has pad 1 on its expected side, so that it is not turned."""
    problems: list[str] = []
    for reference, side in _PIN_ONE_SIDES.items():
        footprint = _find(dump, reference)
        pad = next(item for item in footprint.pads if item.name == "1")
        offsets = (pad.position.x - footprint.position.x, pad.position.y - footprint.position.y)
        found = tuple(0 if abs(offset) <= constants.PCB_GEOMETRY_TOLERANCE else (1 if offset > 0 else -1) for offset in offsets)
        if found != side:
            problems.append(f"{reference} is turned: pad 1 is on side {found} of its centre, expected {side}")
    return problems


def check_wire_holes(dump: models.BoardDump) -> list[str]:
    """The holes of J4 are on the places of the holes of J4 of the driver board and on the nets of the design."""
    pads = {pad.name: pad for pad in _find(dump, design.WIRE_HOLES_REFERENCE).pads}
    problems: list[str] = []
    places = zip(driver_parts.link_pad_centers(), design.WIRE_HOLE_NETS, strict=True)
    for number, (center, net) in enumerate(places, start=1):
        pad = pads.get(str(number))
        if pad is None:
            problems.append(f"J4 has no pad {number}")
            continue
        if not _same_place(pad.position, center):
            problems.append(f"J4 pad {number} is at {pad.position.x:.3f}, {pad.position.y:.3f}, not on the driver's J4")
        if pad.net != net:
            problems.append(f"J4 pad {number} is on net {pad.net!r}, expected {net!r}")
    return problems


def check_jig_contacts(dump: models.BoardDump) -> list[str]:
    """Every surface contact (test point or J5 pad) is on the back under the pogo pin of the same name of the driver
    board's test jig, and every pogo pin has a contact, apart from the pins that press on solder mask."""
    contacts = {_contact_name(row): row for row in contact_table.surface_rows(dump)}
    pins = {pin.contact: base_models.BoardPoint(x=pin.x, y=pin.y) for pin in jig_design.pogo_contacts()}
    bare = {place.reference for place in testpoints.bare_places()}
    problems = [f"no contact under the pogo pin for {name}" for name in pins if name not in contacts and name not in bare]
    problems += [f"{name} has a contact, but its pin is meant to press on solder mask" for name in bare & set(contacts)]
    for name, row in contacts.items():
        if name not in pins:
            problems.append(f"no pogo pin touches {name}")
            continue
        if not _same_place(geometry.dut_point(row.x, row.y), pins[name]):
            problems.append(f"{name} is at {row.x:.3f}, {row.y:.3f}, not under its pogo pin")
        if _find(dump, row.reference).side != base_models.BoardSide.BACK:
            problems.append(f"{name} is not on the back")
    return problems


def check_bare_pin_places(dump: models.BoardDump) -> list[str]:
    """Within ``CONTROLLER_BOARD_BARE_PIN_RADIUS`` of each jig pin that presses on solder mask, the back has no track of
    another net than ground, no via and no pad."""
    reach = constants.CONTROLLER_BOARD_BARE_PIN_RADIUS - constants.PCB_GEOMETRY_TOLERANCE
    problems: list[str] = []
    for place in testpoints.bare_places():
        center = shapely.geometry.Point(place.x, place.y)
        where = f"of the {place.reference} pin place"
        for track in dump.tracks:
            if track.layer != models.Layer.BACK_COPPER or track.net == rules.GROUND_NET:
                continue
            line = shapely.geometry.LineString([(track.start.x, track.start.y), (track.end.x, track.end.y)])
            if line.distance(center) - track.width / 2 < reach:
                problems.append(f"a back track of {track.net} is within reach {where}")
        for via in dump.vias:
            if center.distance(shapely.geometry.Point(via.position.x, via.position.y)) - via.diameter / 2 < reach:
                problems.append(f"a via of {via.net} is within reach {where}")
        for footprint in dump.footprints:
            for pad in footprint.pads:
                if models.Layer.BACK_COPPER in pad.layers and copper.pad_outline(pad).distance(center) < reach:
                    problems.append(f"pad {footprint.reference}.{pad.name} is within reach {where}")
    return problems


def check_nothing_past_left_edge(dump: models.BoardDump) -> list[str]:
    """The board has no J1, and no pad, body, courtyard or text reaches past x 0."""
    problems = [f"{item.reference} is on the board" for item in dump.footprints if item.reference == "J1"]
    for footprint in dump.footprints:
        if any(shape.bounds[0] < -constants.PCB_GEOMETRY_TOLERANCE for shape in _body_shapes(footprint)):
            problems.append(f"{footprint.reference} reaches past the left edge")
    problems += [f"text {item.text!r} reaches past the left edge" for item in dump.texts if item.bounds.min_x < 0.0]
    return problems


def check_header(dump: models.BoardDump) -> list[str]:
    """J2 is the header of the driver board: its footprint, place, rotation, pads and pad nets."""
    footprint = _find(dump, design.HEADER_REFERENCE)
    problems: list[str] = []
    if footprint.lib_id.split(":", 1)[-1] != design.HEADER_FOOTPRINT:
        problems.append(f"J2 uses {footprint.lib_id}, expected {design.HEADER_FOOTPRINT}")
    if abs(footprint.rotation) > constants.PCB_GEOMETRY_TOLERANCE:
        problems.append(f"J2 is rotated by {footprint.rotation}")
    pads = {pad.name: pad for pad in footprint.pads}
    for number, net in enumerate(constants.CHAIN_PIN_NETS, start=1):
        pad = pads.get(str(number))
        if pad is None:
            problems.append(f"J2 has no pad {number}")
            continue
        expected = (constants.CHAIN_HEADER_ROW_X, driver_placement.chain_pin_y(number))
        if max(abs(pad.position.x - expected[0]), abs(pad.position.y - expected[1])) > constants.PCB_GEOMETRY_TOLERANCE:
            problems.append(f"J2 pad {number} is at {pad.position.x:.3f}, {pad.position.y:.3f}, expected {expected}")
        if pad.net != net:
            problems.append(f"J2 pad {number} is on net {pad.net!r}, expected {net!r}")
    return problems


def check_jumper_labels(dump: models.BoardDump) -> list[str]:
    """Each count jumper has its value printed below it, nearer to it than to any other jumper, and the legend is
    printed once above the row."""
    problems: list[str] = []
    front = [item for item in dump.texts if item.layer == models.Layer.FRONT_SILK]
    jumpers = {reference: _find(dump, reference).position for reference, _, _ in design.COUNT_JUMPERS}
    for reference, _, value in design.COUNT_JUMPERS:
        position = jumpers[reference]
        labels = [item for item in front if item.text == str(value)]
        if len(labels) != 1:
            problems.append(f"the value {value} of {reference} is printed {len(labels)} times")
            continue
        center = labels[0].bounds.center
        nearest = min(jumpers, key=lambda other: abs(jumpers[other].x - center.x))
        if nearest != reference or center.y >= position.y:
            problems.append(f"the value {value} is not below {reference}")
    legend = [item for item in front if item.text == silkscreen.JUMPER_LEGEND]
    if len(legend) != 1:
        problems.append(f"the jumper legend is printed {len(legend)} times")
    elif legend[0].bounds.min_y <= max(position.y for position in jumpers.values()):
        problems.append("the jumper legend is not above the jumpers")
    return problems


def check_iron_clearance(dump: models.BoardDump) -> list[str]:
    """No part taller than ``CONTROLLER_BOARD_JUMPER_LOW_HEIGHT``, and no screw head, lies within
    ``CONTROLLER_BOARD_JUMPER_IRON_DISTANCE`` of a count jumper's pads."""
    references = {reference for reference, _, _ in design.COUNT_JUMPERS}
    reach = constants.CONTROLLER_BOARD_JUMPER_IRON_DISTANCE
    zone = shapely.union_all(
        [copper.pad_polygon(pad) for reference in references for pad in _find(dump, reference).pads]
    ).buffer(reach)
    heights = {
        footprint.reference: design.BODY_HEIGHTS.get(footprint.lib_id.split(":", 1)[-1]) for footprint in dump.footprints
    }
    problems = [
        f"{reference} ({heights[reference]} mm tall) is within {reach} mm of a count jumper"
        for reference in tall_parts_in_zone(zone, _shapes_by_reference(dump), heights)
    ]
    for hole in driver_layout.mount_holes():
        head = shapely.geometry.Point(hole.center.x, hole.center.y).buffer(constants.SCREW_HEAD_DIAMETER / 2)
        if head.intersects(zone):
            problems.append(f"the screw head at {hole.center.x}, {hole.center.y} is within {reach} mm of a count jumper")
    return problems


def tall_parts_in_zone(
    zone: shapely.geometry.base.BaseGeometry,
    shapes: typing.Mapping[str, typing.Sequence[shapely.geometry.Polygon]],
    heights: typing.Mapping[str, float | None],
) -> list[str]:
    """The references of the parts taller than ``CONTROLLER_BOARD_JUMPER_LOW_HEIGHT`` that have a shape in the zone."""
    result: list[str] = []
    for reference, outlines in shapes.items():
        height = heights.get(reference)
        if height is None or height <= constants.CONTROLLER_BOARD_JUMPER_LOW_HEIGHT:
            continue
        if any(shape.intersects(zone) for shape in outlines):
            result.append(reference)
    return result


def check_through_hole_joints(dump: models.BoardDump) -> list[str]:
    """Every through-hole pad lies wholly over the wire window or a solder relief of the compartment wall, so that its
    joint on the back of the board has room."""
    return [
        f"{footprint.reference}.{pad.name} is not over the wire window or a solder relief"
        for footprint in dump.footprints
        for pad in footprint.pads
        if pad.drill is not None
        and pad.kind == models.PadKind.THROUGH_HOLE
        and not joint_has_room(base_models.BoardPoint(x=pad.position.x, y=pad.position.y), pad.size.x, pad.size.y)
    ]


def joint_has_room(center: base_models.BoardPoint, size_x: float, size_y: float) -> bool:
    """Whether a pad of this size lies wholly over one opening of the compartment wall."""
    corners = [
        frames.driver_board_to_row(base_models.BoardPoint(x=center.x + dx, y=center.y + dy))
        for dx in (-size_x / 2, size_x / 2)
        for dy in (-size_y / 2, size_y / 2)
    ]
    openings = [compartment.wire_window(), *compartment.solder_reliefs()]
    return any(all(_inside(opening, corner) for corner in corners) for opening in openings)


def check_courtyards(dump: models.BoardDump) -> list[str]:
    """No two courtyards on the same side overlap; a part with drilled pads counts on both sides."""
    parts = [item for item in dump.footprints if item.courtyard is not None and not mounting.is_hole(item)]
    shapes = {item.reference: copper.box_polygon(item.courtyard) for item in parts if item.courtyard is not None}
    sides = {
        item.reference: list(base_models.BoardSide) if any(pad.drill is not None for pad in item.pads) else [item.side]
        for item in parts
    }
    return [f"courtyards of {first} and {second} overlap" for first, second in overlaps_by_side(shapes, sides)]


def overlaps_by_side(
    shapes: typing.Mapping[str, shapely.geometry.Polygon],
    sides: typing.Mapping[str, typing.Collection[base_models.BoardSide]],
) -> list[tuple[str, str]]:
    """The pairs of references whose shapes overlap on a side of the board that both take up."""
    found: set[tuple[str, str]] = set()
    for side in base_models.BoardSide:
        found.update(overlapping_pairs({name: shape for name, shape in shapes.items() if side in sides[name]}))
    return sorted(found)


def overlapping_pairs(shapes: typing.Mapping[str, shapely.geometry.Polygon]) -> list[tuple[str, str]]:
    """The pairs of references whose shapes overlap."""
    return [
        (first, second)
        for (first, first_shape), (second, second_shape) in itertools.combinations(shapes.items(), 2)
        if first_shape.intersection(second_shape).area > _TOLERANCE
    ]


def check_track_widths(dump: models.BoardDump) -> list[str]:
    """No track is narrower than the width of its net class."""
    return [
        f"track on {track.net} is {track.width} wide, class {rules.class_of(track.net)} needs {rules.track_width(track.net)}"
        for track in dump.tracks
        if track.width < rules.track_width(track.net) - _TOLERANCE
    ]


def check_pours(dump: models.BoardDump) -> list[str]:
    """Each copper layer has exactly one filled pour, on the net of ``rules.POUR_NETS``, with the expected outline."""
    outline = board.pour_outline()
    expected = (outline[0].x, outline[0].y, outline[2].x, outline[2].y)
    problems: list[str] = []
    for layer, net in rules.POUR_NETS.items():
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


def check_supply_pour_pieces(dump: models.BoardDump) -> list[str]:
    """On each layer the two supply pads of J2 of the pour's net are touched by one and the same piece of the pour."""
    problems: list[str] = []
    for layer, labels in _POUR_PADS.items():
        net = rules.POUR_NETS[layer]
        fills = [
            copper.fill_polygon(fill)
            for zone in dump.zones
            if zone.net == net and not zone.is_keepout
            for fill in zone.fill
            if fill.layer == layer
        ]
        touching: list[set[int]] = []
        for label in labels:
            reference, pad_name = label.split(".")
            pad = next(item for item in _find(dump, reference).pads if item.name == pad_name)
            outline = copper.pad_outline(pad)
            touching.append({index for index, fill in enumerate(fills) if fill.distance(outline) < _POUR_TOUCH_DISTANCE})
        if not set[int].intersection(*touching):
            problems.append(f"the {net} pads {', '.join(labels)} do not touch one pour piece on {layer.value}")
    return problems


def check_supply_resistance(results: list[controller_models.SupplyResult]) -> list[str]:
    """Each supply path has a resistance within its own limit, and the three kinds in series drop at most
    ``CONTROLLER_BOARD_COPPER_DROP_LIMIT`` at ``CONTROLLER_BOARD_SUPPLY_CURRENT``."""
    problems = [
        f"{result.path.description} ({result.path.net}): {supply.describe(result)}, limit {result.path.limit_milliohm:.1f} milliohm"
        for result in results
        if not result.within_limit
    ]
    drop = supply_drop(results)
    if drop > constants.CONTROLLER_BOARD_COPPER_DROP_LIMIT:
        problems.append(
            f"the supply copper drops {drop:.3f} V at {constants.CONTROLLER_BOARD_SUPPLY_CURRENT} A, "
            f"limit {constants.CONTROLLER_BOARD_COPPER_DROP_LIMIT} V"
        )
    return problems


def supply_drop(results: list[controller_models.SupplyResult]) -> float:
    """Voltage drop in volt over the worst path of each kind in series at ``CONTROLLER_BOARD_SUPPLY_CURRENT``; 0 without
    results."""
    worst: dict[controller_models.SupplyPathKind, float] = {}
    for result in results:
        worst[result.path.kind] = max(worst.get(result.path.kind, 0.0), result.milliohm)
    return sum(worst.values()) / _MILLIOHM_PER_OHM * constants.CONTROLLER_BOARD_SUPPLY_CURRENT


###### PRIVATE ######


def _shapes_by_reference(dump: models.BoardDump) -> dict[str, list[shapely.geometry.Polygon]]:
    return {footprint.reference: _body_shapes(footprint) for footprint in dump.footprints}


def _same_place(first: base_models.BoardPoint, second: base_models.BoardPoint) -> bool:
    return max(abs(first.x - second.x), abs(first.y - second.y)) <= constants.PCB_GEOMETRY_TOLERANCE


def _contact_name(row: driver_models.ContactRow) -> str:
    """The name the jig uses for a surface contact: the reference of a test point, ``J5.<pad>`` for a pogo pad."""
    return f"{row.reference}.{row.pad}" if row.reference == design.POGO_REFERENCE else row.reference


def _find(dump: models.BoardDump, reference: str) -> models.FootprintDump:
    return next(item for item in dump.footprints if item.reference == reference)


def _body_shapes(footprint: models.FootprintDump) -> list[shapely.geometry.Polygon]:
    boxes = [box for box in (footprint.fabrication, footprint.courtyard) if box is not None]
    return [copper.box_polygon(box) for box in boxes] + [copper.pad_polygon(pad) for pad in footprint.pads]


def _inside(opening: base_models.Box, point: base_models.CrossPoint) -> bool:
    return (
        opening.y_span.start - _TOLERANCE <= point.row_y <= opening.y_span.end + _TOLERANCE
        and opening.z_span.start - _TOLERANCE <= point.row_z <= opening.z_span.end + _TOLERANCE
    )
