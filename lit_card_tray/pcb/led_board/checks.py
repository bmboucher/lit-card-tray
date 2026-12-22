"""
Geometry checks of the LED board, computed from the worker's board dump with shapely.

Each check returns a list of problem descriptions; an empty list means it passed.
KiCad's own DRC is run separately by the build; these checks cover the project's
requirements that DRC does not know about (positions from ``layout``, nothing
printed or placed under the LED cavities, holes and their keep-outs, and so on).
"""

import math

import shapely.geometry

from lit_card_tray import constants
import lit_card_tray.layout.board as board_layout
from lit_card_tray import models as base_models
from lit_card_tray.pcb import copper as pcb_copper
from lit_card_tray.pcb import marks, models, mounting
from lit_card_tray.pcb.led_board import board, copper, names, parts, silkscreen

_POSITION_TOLERANCE: float = copper.POSITION_TOLERANCE
_FULL_TURN: float = 360.0
_SILK_LAYERS: frozenset[models.Layer] = frozenset({models.Layer.FRONT_SILK, models.Layer.BACK_SILK})
_ASSEMBLED_PREFIXES: tuple[str, ...] = (names.LED_PREFIX, names.RESISTOR_PREFIX)
_RAIL_DIGITS: int = 3
"""Decimals to which rail x positions are compared."""
_EXPECTED_VIA_COUNT: int = 2 * constants.SLOTS_PER_BOARD
_BACK_PAD_LAYERS: frozenset[models.Layer] = frozenset({models.Layer.BACK_COPPER, models.Layer.BACK_MASK})
_SILK_EDGE_MARGIN: float = 0.2
"""Smallest distance between silkscreen and the board edge."""


def run_all(dump: models.BoardDump) -> list[str]:
    """Every geometry check; returns all problems found."""
    return (
        check_outline(dump)
        + check_component_positions(dump)
        + mounting.check_all(dump, board_layout.mount_holes(), base_models.BoardSide.BACK)
        + check_edge_pads(dump)
        + check_vias(dump)
        + check_pass_through_steps(dump)
        + copper.check_connectivity(dump)
        + copper.check_copper_to_edge(dump)
        + check_cavity_region(dump)
        + check_silkscreen_clearance(dump)
        + check_pad_labels(dump)
        + check_reference_text_layers(dump)
        + marks.check_marks(dump, silkscreen.MARKS)
    )


def cavity_region() -> shapely.geometry.Polygon:
    """The area under the tray's LED cavities, where nothing may be printed or placed except the LEDs and resistors."""
    region = board_layout.led_board_cavity_region()
    return shapely.geometry.box(region.x_span.start, region.y_span.start, region.x_span.end, region.y_span.end)


def check_outline(dump: models.BoardDump) -> list[str]:
    """The outline is a 119.8 x 59.5 rectangle centred on y = 0 with its left edge at x = 0 (stroke excluded)."""
    if dump.outline is None:
        return ["board has no outline"]
    stroke = constants.PCB_OUTLINE_WIDTH
    problems: list[str] = []
    width = dump.outline.width - stroke
    height = dump.outline.height - stroke
    if not math.isclose(width, constants.LED_BOARD_LENGTH, abs_tol=_POSITION_TOLERANCE):
        problems.append(f"outline length {width}, expected {constants.LED_BOARD_LENGTH}")
    if not math.isclose(height, constants.LED_BOARD_WIDTH, abs_tol=_POSITION_TOLERANCE):
        problems.append(f"outline width {height}, expected {constants.LED_BOARD_WIDTH}")
    centre_y = (dump.outline.min_y + dump.outline.max_y) / 2
    if not math.isclose(dump.outline.min_x + stroke / 2, 0.0, abs_tol=_POSITION_TOLERANCE) or not math.isclose(
        centre_y, 0.0, abs_tol=_POSITION_TOLERANCE
    ):
        problems.append(f"outline is not at x = 0 and centred on y = 0: {dump.outline}")
    return problems


def check_component_positions(dump: models.BoardDump) -> list[str]:
    """LEDs and resistors sit exactly at the positions of ``board_layout.led_sites()``, long axis along y."""
    by_reference = {footprint.reference: footprint for footprint in dump.footprints}
    problems: list[str] = []
    for site in board_layout.led_sites():
        for reference, center, rotation in (
            (names.led_reference(site.slot_index, site.led_index), site.led_center, board.LED_ROTATION),
            (names.resistor_reference(site.slot_index, site.led_index), site.resistor_center, board.RESISTOR_ROTATION),
        ):
            footprint = by_reference.get(reference)
            if footprint is None:
                problems.append(f"{reference} is missing")
            elif not _same_point(footprint.position, center):
                problems.append(f"{reference} is at {footprint.position}, expected {center}")
            elif not math.isclose(footprint.rotation % _FULL_TURN, rotation, abs_tol=_POSITION_TOLERANCE):
                problems.append(f"{reference} is rotated {footprint.rotation}, expected {rotation}")
            elif footprint.side != base_models.BoardSide.FRONT:
                problems.append(f"{reference} is not on the front")
    return problems


def check_edge_pads(dump: models.BoardDump) -> list[str]:
    """Every pad is a back-copper rectangle (back mask opening, nothing else) at the expected position and size,
    with the expected net; the front-end pad of P_k is at the y of the back-end pad of L_k."""
    problems: list[str] = []
    ys_by_edge: dict[base_models.PadEdge, dict[str, float]] = {}
    for reference, edge in (
        (names.BACK_END_CONNECTOR, base_models.PadEdge.BACK),
        (names.FRONT_END_CONNECTOR, base_models.PadEdge.FRONT),
    ):
        footprint = next((item for item in dump.footprints if item.reference == reference), None)
        if footprint is None:
            problems.append(f"{reference} is missing")
            continue
        if footprint.side != base_models.BoardSide.BACK:
            problems.append(f"{reference} is not on the back")
        span = board_layout.edge_pad_x_span(edge)
        pads = {pad.name: pad for pad in footprint.pads}
        ys_by_edge[edge] = {pad.net: pad.position.y for pad in footprint.pads}
        for number, expected_pad in enumerate(parts.edge_pads_of(edge), start=1):
            problems += _pad_problems(reference, pads.get(str(number)), number, expected_pad, span)
    problems += _front_pad_alignment(ys_by_edge)
    return problems


def check_vias(dump: models.BoardDump) -> list[str]:
    """24 tented vias of the right size, one on each rail at the y of its line's lane."""
    problems: list[str] = []
    if len(dump.vias) != _EXPECTED_VIA_COUNT:
        problems.append(f"{len(dump.vias)} vias, expected {_EXPECTED_VIA_COUNT}")
    expected_x = {
        (group.anode_line, round(board_layout.anode_rail_x(group.slot_index), _RAIL_DIGITS)) for group in board_layout.charlieplex_groups()
    } | {
        (group.cathode_line, round(board_layout.cathode_rail_x(group.slot_index), _RAIL_DIGITS))
        for group in board_layout.charlieplex_groups()
    }
    for via in dump.vias:
        if not (via.front_tented and via.back_tented):
            problems.append(f"via at {via.position} is not tented")
        if not (
            math.isclose(via.drill, constants.VIA_DRILL, abs_tol=_POSITION_TOLERANCE)
            and math.isclose(via.diameter, constants.VIA_DIAMETER, abs_tol=_POSITION_TOLERANCE)
        ):
            problems.append(f"via at {via.position} is {via.drill}/{via.diameter}")
        if via.net not in constants.BACK_END_PAD_NAMES or not via.net.startswith(constants.LINE_NET_PREFIX):
            problems.append(f"via at {via.position} is on {via.net}, not on a charlieplex line")
            continue
        if not math.isclose(via.position.y, board.lane_y(via.net), abs_tol=_POSITION_TOLERANCE):
            problems.append(f"via on {via.net} at y={via.position.y}, expected {board.lane_y(via.net)}")
        if (via.net, round(via.position.x, _RAIL_DIGITS)) not in expected_x:
            problems.append(f"via on {via.net} at x={via.position.x} is not on a rail of that line")
    return problems


def check_pass_through_steps(dump: models.BoardDump) -> list[str]:
    """Each P line has exactly one 45 degree segment on the back layer, and the segment keeps ``board.STEP_VIA_DISTANCE``
    (centre line to via centre) from every via."""
    problems: list[str] = []
    for net in constants.FRONT_END_PAD_NAMES:
        steps = [
            track
            for track in dump.tracks
            if track.net == net and track.layer == models.Layer.BACK_COPPER and _is_diagonal(track)
        ]
        if len(steps) != 1:
            problems.append(f"{net} has {len(steps)} diagonal segments on the back layer, expected 1")
            continue
        segment = shapely.geometry.LineString([(steps[0].start.x, steps[0].start.y), (steps[0].end.x, steps[0].end.y)])
        for via in dump.vias:
            distance = segment.distance(shapely.geometry.Point(via.position.x, via.position.y))
            if distance < board.STEP_VIA_DISTANCE - _POSITION_TOLERANCE:
                problems.append(
                    f"the step of {net} is {distance:.3f} from the via of {via.net} at x={via.position.x:.2f} "
                    f"(minimum {board.STEP_VIA_DISTANCE})"
                )
    return problems


def check_cavity_region(dump: models.BoardDump) -> list[str]:
    """Under the LED cavities of the front face: no silkscreen except footprint graphics of LEDs and resistors,
    and no other parts. The back face is against the box floor and is not restricted. The mounting holes lie in the
    ribs between the cavities and have no copper."""
    region = cavity_region()
    problems: list[str] = []
    for text in dump.texts:
        if text.layer == models.Layer.FRONT_SILK and region.intersects(pcb_copper.box_polygon(text.bounds)):
            problems.append(f"silkscreen text {text.text!r} is in the LED cavity region")
    for shape in dump.shapes:
        if shape.layer == models.Layer.FRONT_SILK and region.intersects(pcb_copper.box_polygon(shape.bounds)):
            problems.append("a silkscreen graphic is in the LED cavity region")
    for footprint in dump.footprints:
        if footprint.reference.startswith(_ASSEMBLED_PREFIXES):
            continue
        for pad in footprint.pads:
            if pad.kind != models.PadKind.NON_PLATED_HOLE and models.Layer.FRONT_COPPER in pad.layers and region.intersects(pcb_copper.pad_polygon(pad)):
                problems.append(f"{footprint.reference} pad {pad.name} is in the LED cavity region")
        if footprint.silkscreen is not None and footprint.side == base_models.BoardSide.FRONT and region.intersects(pcb_copper.box_polygon(footprint.silkscreen)):
            problems.append(f"{footprint.reference} has silkscreen in the LED cavity region")
    for via in dump.vias:
        if region.contains(shapely.geometry.Point(via.position.x, via.position.y)) and not (
            via.front_tented and via.back_tented
        ):
            problems.append(f"untented via at {via.position} in the LED cavity region")
    return problems


def check_silkscreen_clearance(dump: models.BoardDump) -> list[str]:
    """Silkscreen text meets the minimum size, keeps ``PCB_SILK_PAD_CLEARANCE`` from the pads of its own face, stays on
    the board; the clearance to the mounting holes is ``mounting.check_text_clear``."""
    problems: list[str] = []
    face_copper = {
        models.Layer.FRONT_SILK: models.Layer.FRONT_COPPER,
        models.Layer.BACK_SILK: models.Layer.BACK_COPPER,
    }
    board_area = shapely.geometry.box(
        _SILK_EDGE_MARGIN,
        -constants.LED_BOARD_WIDTH / 2 + _SILK_EDGE_MARGIN,
        constants.LED_BOARD_LENGTH - _SILK_EDGE_MARGIN,
        constants.LED_BOARD_WIDTH / 2 - _SILK_EDGE_MARGIN,
    )
    for text in dump.texts:
        if text.layer not in _SILK_LAYERS:
            continue
        if text.height < constants.PCB_SILK_MIN_TEXT_HEIGHT or text.thickness < constants.PCB_SILK_MIN_STROKE:
            problems.append(f"silkscreen text {text.text!r} is {text.height} high, {text.thickness} thick")
        outline = pcb_copper.box_polygon(text.bounds)
        if not board_area.contains(outline):
            problems.append(f"silkscreen text {text.text!r} is closer than {_SILK_EDGE_MARGIN} to the board edge")
        pads = [
            pcb_copper.pad_polygon(pad)
            for footprint in dump.footprints
            for pad in footprint.pads
            if face_copper[text.layer] in pad.layers
        ]
        if any(outline.distance(pad) < constants.PCB_SILK_PAD_CLEARANCE for pad in pads):
            problems.append(f"silkscreen text {text.text!r} is closer than {constants.PCB_SILK_PAD_CLEARANCE} to a pad")
    return problems


def check_pad_labels(dump: models.BoardDump) -> list[str]:
    """Each of the twelve pad names on the back silkscreen overlaps no back copper of another net and is nearer to copper
    of its own net (its pad or lane) than to copper of any other net."""
    names_on_pads = set(constants.BACK_END_PAD_NAMES)
    labels = [item for item in dump.texts if item.layer == models.Layer.BACK_SILK and item.text in names_on_pads]
    expected = len(constants.BACK_END_PAD_NAMES) + len(constants.FRONT_END_PAD_NAMES)
    problems = [] if len(labels) == expected else [f"{len(labels)} pad names on the back silkscreen, expected {expected}"]
    back_copper = [item for item in pcb_copper.copper_items(dump) if models.Layer.BACK_COPPER in item.layers]
    for label in labels:
        area = pcb_copper.box_polygon(label.bounds)
        own = [item.shape.distance(area) for item in back_copper if item.net == label.text]
        others = [(item.shape.distance(area), item.label) for item in back_copper if item.net != label.text]
        nearest_other, nearest_name = min(others)
        if nearest_other <= _POSITION_TOLERANCE:
            problems.append(f"pad name {label.text!r} at x={label.bounds.min_x:.1f} lies on {nearest_name}")
        elif not own or min(own) >= nearest_other:
            problems.append(f"pad name {label.text!r} at x={label.bounds.min_x:.1f} is nearer to {nearest_name} than to its own line")
    return problems


def check_reference_text_layers(dump: models.BoardDump) -> list[str]:
    """Reference and value texts of every footprint are off the silkscreen layers."""
    return [
        f"{footprint.reference} has reference or value text on the silkscreen"
        for footprint in dump.footprints
        if footprint.reference_layer in _SILK_LAYERS or footprint.value_layer in _SILK_LAYERS
    ]


###### PRIVATE ######


def _is_diagonal(track: models.TrackDump) -> bool:
    return math.isclose(abs(track.end.x - track.start.x), abs(track.end.y - track.start.y), abs_tol=_POSITION_TOLERANCE) and not (
        math.isclose(track.end.x, track.start.x, abs_tol=_POSITION_TOLERANCE)
    )


def _same_point(actual: base_models.BoardPoint, expected: base_models.BoardPoint) -> bool:
    return math.isclose(actual.x, expected.x, abs_tol=_POSITION_TOLERANCE) and math.isclose(
        actual.y, expected.y, abs_tol=_POSITION_TOLERANCE
    )


def _pad_problems(
    reference: str, pad: models.PadDump | None, number: int, expected: base_models.EdgePad, span: base_models.Span
) -> list[str]:
    if pad is None:
        return [f"{reference} pad {number} is missing"]
    problems: list[str] = []
    expected_center = base_models.BoardPoint(x=span.center, y=expected.y)
    if not _same_point(pad.position, expected_center):
        problems.append(f"{reference} pad {number} at {pad.position}, expected {expected_center}")
    if not (
        math.isclose(pad.size.x, span.length, abs_tol=_POSITION_TOLERANCE)
        and math.isclose(pad.size.y, constants.EDGE_PAD_WIDTH, abs_tol=_POSITION_TOLERANCE)
    ):
        problems.append(f"{reference} pad {number} has size {pad.size}")
    if pad.net != expected.net:
        problems.append(f"{reference} pad {number} is on {pad.net}, expected {expected.net}")
    if frozenset(pad.layers) != _BACK_PAD_LAYERS:
        problems.append(f"{reference} pad {number} is on layers {[layer.value for layer in pad.layers]}")
    return problems


def _front_pad_alignment(ys_by_edge: dict[base_models.PadEdge, dict[str, float]]) -> list[str]:
    """The front-end pad of P_k is at the y of the back-end pad of L_k."""
    back = ys_by_edge.get(base_models.PadEdge.BACK, {})
    front = ys_by_edge.get(base_models.PadEdge.FRONT, {})
    problems: list[str] = []
    for net, front_y in front.items():
        own_line = board_layout.own_line_of(net)
        if own_line not in back or not math.isclose(front_y, back[own_line], abs_tol=_POSITION_TOLERANCE):
            problems.append(f"front-end pad {net} is at y={front_y}, back-end pad {own_line} at {back.get(own_line)}")
    return problems
