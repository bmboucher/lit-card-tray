"""Cross-checks of the built PCB files against the tray and the layout.

The KiCad board files, the placement files and the board STLs come from the PCB build, so these checks compare what
the boards really contain with what the tray was designed for: sizes, holes, pads, the position of every LED and
resistor, and the imported board meshes placed in the row.
"""

import pathlib

import numpy
import numpy.typing

from lit_card_tray import constants, models
from lit_card_tray.layout import board, driver, floor, frames, profile
from lit_card_tray.mechanical import fit_assembly, fit_chain, fit_results, mesh_models, parts, pcb_data, solids
from lit_card_tray.mechanical import models as mech_models
from lit_card_tray.pcb import models as pcb_models

MAX_POSITION_ERROR: float = 0.01
"""Largest distance between a position in a board file and the layout's position (the files have two decimals)."""

_LED_FOOTPRINT_PREFIX: str = "LED_"
_RESISTOR_FOOTPRINT_PREFIX: str = "R_"
_BACK_LAYERS: tuple[str, ...] = ("B.Cu", "B.Mask")
"""Layers of a solder pad on the back face of a board."""

MAX_CONNECTOR_MODEL_ERROR: float = 0.2
"""Largest difference between an extent of a chain connector in the imported driver board model and the layout's box."""

_THROUGH_HOLE: str = "thru_hole"
_ALL_COPPER: str = "*.Cu"
_BOTH_COPPER: tuple[str, str] = ("F.Cu", "B.Cu")

_NEAR_REACH: float = 5.0
"""Distance around the LED bodies within which the tray is looked for."""


def measure(
    assembly: fit_assembly.Assembly, boards: mesh_models.DetailedBoards, pcb_dir: pathlib.Path
) -> mech_models.Findings:
    """All PCB cross-checks: outlines, holes, pads, LED and resistor positions, STL contents, imported meshes."""
    led = pcb_data.load_placement(pcb_data.LED_BOARD, pcb_dir)
    driver_placement = pcb_data.load_placement(pcb_data.DRIVER_BOARD, pcb_dir)
    result = mech_models.Findings(checks=_outline_checks(led, driver_placement))
    result += mech_models.Findings(checks=_hole_checks(pcb_dir) + _pad_checks(pcb_dir))
    for led_board in parts.boards():
        result += _bodies_in_cavities(assembly, led, led_board)
    result += _stl_matches_placement(led, driver_placement, pcb_dir)
    return result + _imported_fit(assembly, boards, led)


def led_row_point(led_board: models.LedBoardId, placement_x: float, placement_y: float) -> models.BoardPoint:
    """A point of the LED placement file (origin at the lower-left corner, y up) in the row frame."""
    return frames.board_to_row(led_board, models.BoardPoint(x=placement_x, y=placement_y - constants.LED_BOARD_WIDTH / 2))


def site_findings(led: pcb_models.PlacementFile, led_board: models.LedBoardId) -> mech_models.Findings:
    """Every LED and resistor site of the layout has one part of the right kind at its position (checks the y direction
    as well: the resistor of a site lies on the +y side of its LED)."""
    leds = [part for part in _body_parts(led) if part.footprint.startswith(_LED_FOOTPRINT_PREFIX)]
    resistors = [part for part in _body_parts(led) if part.footprint.startswith(_RESISTOR_FOOTPRINT_PREFIX)]
    led_errors: list[mech_models.Labelled] = []
    resistor_errors: list[mech_models.Labelled] = []
    for site in board.led_sites():
        label = f"slot {site.slot_index} led {site.led_index}"
        led_errors.append(mech_models.Labelled(label=label, value=_nearest_error(leds, site.led_center)))
        resistor_errors.append(mech_models.Labelled(label=label, value=_nearest_error(resistors, site.resistor_center)))
    name = f"LED board {led_board.value}"
    expected_count = constants.SLOTS_PER_BOARD * constants.LEDS_PER_SLOT
    return mech_models.Findings(
        checks=[
            fit_results.check(
                f"PCB {name}: {expected_count} LEDs and {expected_count} resistors in the placement file",
                len(leds) == expected_count and len(resistors) == expected_count,
                f"{len(leds)} LEDs, {len(resistors)} resistors",
            ),
            fit_results.all_at_most(f"PCB {name}: each LED is at its layout position", led_errors, MAX_POSITION_ERROR),
            fit_results.all_at_most(f"PCB {name}: each resistor is at its layout position (on the +y side of its LED)", resistor_errors, MAX_POSITION_ERROR),
        ]
    )


def chain_components_left_out(pcb_dir: pathlib.Path) -> mech_models.CheckResult:
    """The driver components of the mechanical model are every front part with a body except J1 and J2 (which are drawn
    from the layout)."""
    placement = pcb_data.load_placement(pcb_data.DRIVER_BOARD, pcb_dir)
    with_body = {part.reference for part in _body_parts(placement) if part.fabrication is not None}
    used = {part.name for part in pcb_data.driver_components(pcb_dir)}
    left_out = with_body - used
    return fit_results.check(
        "driver components of the mechanical model: every front part with a body except the chain connectors J1 and J2",
        left_out == set(pcb_data.DRIVER_CHAIN_REFERENCES) and used <= with_body,
        f"{len(used)} components used, left out: {', '.join(sorted(left_out)) or 'none'} "
        f"(expected {', '.join(pcb_data.DRIVER_CHAIN_REFERENCES)})",
    )


def chain_pads(found: list[mech_models.BoardPad]) -> mech_models.CheckResult:
    """The pads of J1 (socket) and J2 (pin header) in the board file are the layout's holes: position, net, and a plated
    through-hole on all copper layers."""
    problems: list[str] = []
    worst = 0.0
    for kind, reference in pcb_data.DRIVER_CHAIN_REFERENCE_OF.items():
        pads = [pad for pad in found if pad.reference == reference]
        layout = driver.chain_pins(kind)
        if len(pads) != len(layout):
            problems.append(f"{reference}: {len(pads)} pads (layout {len(layout)})")
            continue
        for pin in layout:
            match = [pad for pad in pads if pad.name == str(pin.number)]
            if len(match) != 1:
                problems.append(f"{reference} pad {pin.number}: {len(match)} pads of that name")
                continue
            pad = match[0]
            worst = max(worst, _distance(pad.center_x, pad.center_y, pin.center.x, pin.center.y))
            if pad.net != pin.net:
                problems.append(f"{reference} pad {pin.number}: net {pad.net} (layout {pin.net})")
            if pad.kind != _THROUGH_HOLE or pad.drill <= 0.0 or not _on_both_coppers(pad.layers):
                problems.append(f"{reference} pad {pin.number}: {pad.kind}, drill {pad.drill}, layers {pad.layers}")
    return fit_results.check(
        "driver board chain connector pads (J1 socket, J2 pin header) in the board file match the layout: position, net, plated through-hole on both copper layers",
        not problems and worst <= MAX_POSITION_ERROR,
        f"{len(found)} pads, largest position error {worst:.4f} (at most {MAX_POSITION_ERROR}), problems: {'; '.join(problems) or 'none'}",
    )


###### PRIVATE ######


def _outline_checks(led: pcb_models.PlacementFile, driver_file: pcb_models.PlacementFile) -> list[mech_models.CheckResult]:
    pairs = [
        ("LED board length", led.board_length, constants.LED_BOARD_LENGTH),
        ("LED board width", led.board_width, constants.LED_BOARD_WIDTH),
        ("LED board thickness", led.board_thickness, constants.LED_BOARD_THICKNESS),
        ("driver board width (across the row)", driver_file.board_length, constants.DRIVER_BOARD_WIDTH),
        ("driver board height", driver_file.board_width, constants.DRIVER_BOARD_HEIGHT),
        ("driver board thickness", driver_file.board_thickness, constants.DRIVER_BOARD_THICKNESS),
    ]
    return [
        fit_results.equals(f"PCB {name} matches the layout", actual, wanted, constants.EXPECTATION_TOLERANCE_MM)
        for name, actual, wanted in pairs
    ]


#### Holes ####


def _hole_checks(pcb_dir: pathlib.Path) -> list[mech_models.CheckResult]:
    led_layout = [
        mech_models.BoardHole(
            reference="", center_x=hole.center.x, center_y=hole.center.y + constants.LED_BOARD_WIDTH / 2, diameter=hole.diameter
        )
        for hole in board.mount_holes()
    ]
    driver_layout = [
        mech_models.BoardHole(reference="", center_x=hole.center.x, center_y=hole.center.y, diameter=hole.diameter)
        for hole in driver.mount_holes()
    ]
    return [
        _match_holes("LED board", pcb_data.read_holes(pcb_data.LED_BOARD, pcb_dir), led_layout),
        _match_holes("driver board", pcb_data.read_holes(pcb_data.DRIVER_BOARD, pcb_dir), driver_layout),
    ]


def _match_holes(
    name: str, found: list[mech_models.BoardHole], layout: list[mech_models.BoardHole]
) -> mech_models.CheckResult:
    """Every hole of the layout has one hole in the board file at its position, with its diameter."""
    errors: list[float] = []
    diameters: list[float] = []
    used: set[int] = set()
    for wanted in layout:
        position_x, position_y, diameter = wanted.center_x, wanted.center_y, wanted.diameter
        index = min(range(len(found)), key=lambda each: _distance(found[each].center_x, found[each].center_y, position_x, position_y), default=None)
        if index is None or index in used:
            errors.append(float("inf"))
            continue
        used.add(index)
        errors.append(_distance(found[index].center_x, found[index].center_y, position_x, position_y))
        diameters.append(abs(found[index].diameter - diameter))
    return fit_results.check(
        f"{name} mounting holes in the board file match the layout (position, diameter)",
        len(found) == len(layout) and max(errors) <= MAX_POSITION_ERROR and max(diameters, default=0.0) <= MAX_POSITION_ERROR,
        f"{len(found)} holes (layout {len(layout)}), largest position error {max(errors):.4f}, largest diameter error "
        f"{max(diameters, default=0.0):.4f} (at most {MAX_POSITION_ERROR})",
    )


def _distance(first_x: float, first_y: float, second_x: float, second_y: float) -> float:
    return float(numpy.hypot(first_x - second_x, first_y - second_y))


#### Pads ####


def _pad_checks(pcb_dir: pathlib.Path) -> list[mech_models.CheckResult]:
    return [
        _led_pads(pcb_dir),
        _j4_pads(pcb_dir),
        chain_pads(pcb_data.read_pads(pcb_data.DRIVER_BOARD, pcb_dir, pcb_data.DRIVER_CHAIN_REFERENCES)),
        chain_components_left_out(pcb_dir),
    ]


def _led_pads(pcb_dir: pathlib.Path) -> mech_models.CheckResult:
    found = pcb_data.read_pads(pcb_data.LED_BOARD, pcb_dir, (pcb_data.LED_BACK_LINK_REFERENCE, pcb_data.LED_FRONT_LINK_REFERENCE))
    problems: list[str] = []
    worst = 0.0
    for layout in board.edge_pads():
        centre_x = layout.x_span.center
        centre_y = layout.y + constants.LED_BOARD_WIDTH / 2
        match = [
            pad
            for pad in found
            if pad.net == layout.net and (pad.reference == pcb_data.LED_BACK_LINK_REFERENCE) == (layout.edge == models.PadEdge.BACK)
        ]
        if len(match) != 1:
            problems.append(f"{layout.net} {layout.edge.value}: {len(match)} pads in the file")
            continue
        error = max(_distance(match[0].center_x, match[0].center_y, centre_x, centre_y), abs(match[0].size_x - layout.x_span.length))
        worst = max(worst, error)
        if tuple(match[0].layers) != _BACK_LAYERS or abs(match[0].size_y - constants.EDGE_PAD_WIDTH) > MAX_POSITION_ERROR:
            problems.append(f"{layout.net} {layout.edge.value}: layers {match[0].layers}, size_y {match[0].size_y}")
    return fit_results.check(
        "LED board pads (J1, J2) in the board file match the layout: net, layers, position, size",
        not problems and worst <= MAX_POSITION_ERROR and len(found) == len(board.edge_pads()),
        f"{len(found)} pads (layout {len(board.edge_pads())}), largest position or length error {worst:.4f} "
        f"(at most {MAX_POSITION_ERROR}), problems: {'; '.join(problems) or 'none'}",
    )


def _on_both_coppers(layers: list[str]) -> bool:
    return _ALL_COPPER in layers or all(layer in layers for layer in _BOTH_COPPER)


def _j4_pads(pcb_dir: pathlib.Path) -> mech_models.CheckResult:
    found = pcb_data.read_pads(pcb_data.DRIVER_BOARD, pcb_dir, (pcb_data.DRIVER_LINK_REFERENCE,))
    problems: list[str] = []
    worst = 0.0
    for layout in driver.link_pads():
        centre_y = layout.row_z_span.center - constants.DRIVER_BOARD_BOTTOM_Z
        match = [pad for pad in found if pad.net == layout.net]
        if len(match) != 1:
            problems.append(f"{layout.net}: {len(match)} pads in the file")
            continue
        error = _distance(match[0].center_x, match[0].center_y, layout.board_x, centre_y)
        worst = max(
            worst,
            error,
            abs(match[0].size_x - constants.DRIVER_LINK_PAD_DIAMETER),
            abs(match[0].size_y - layout.row_z_span.length),
            abs(match[0].drill - constants.DRIVER_LINK_HOLE_DRILL),
        )
        if match[0].kind != _THROUGH_HOLE or not _on_both_coppers(match[0].layers):
            problems.append(f"{layout.net}: {match[0].kind} pad with layers {match[0].layers}")
    return fit_results.check(
        "driver board plated holes (J4) in the board file match the layout: net, through-hole on both coppers, position, size, drill",
        not problems and worst <= MAX_POSITION_ERROR and len(found) == len(driver.link_pads()),
        f"{len(found)} pads (layout {len(driver.link_pads())}), largest error {worst:.4f} (at most {MAX_POSITION_ERROR}), "
        f"problems: {'; '.join(problems) or 'none'}",
    )


#### LED and resistor bodies ####


def _body_parts(placement: pcb_models.PlacementFile) -> list[pcb_models.PlacedPart]:
    return [
        part
        for part in placement.parts
        if part.side == models.BoardSide.FRONT
        and part.fabrication is not None
        and part.body_height is not None
        and part.body_height > 0.0
    ]


def _nearest_error(found: list[pcb_models.PlacedPart], centre: models.BoardPoint) -> float:
    """Distance from a layout position (board frame, y from the centreline) to the nearest part of the placement file."""
    target_y = centre.y + constants.LED_BOARD_WIDTH / 2
    return min((_distance(part.x, part.y, centre.x, target_y) for part in found), default=float("inf"))


def _row_box(led_board: models.LedBoardId, part: pcb_models.PlacedPart, board_top: float) -> solids.Solid:
    box = part.fabrication
    if box is None or part.body_height is None:
        raise ValueError(f"{part.reference} has no body")
    first = led_row_point(led_board, box.min_x, box.min_y)
    second = led_row_point(led_board, box.max_x, box.max_y)
    return solids.block(
        (min(first.x, second.x), max(first.x, second.x)),
        (min(first.y, second.y), max(first.y, second.y)),
        (board_top, board_top + part.body_height),
    )


def _bodies_in_cavities(
    assembly: fit_assembly.Assembly, led: pcb_models.PlacementFile, led_board: models.LedBoardId
) -> mech_models.Findings:
    result = site_findings(led, led_board)
    cavities = floor.cavities()
    top = constants.LED_BOARD_BOTTOM_Z + led.board_thickness
    inside = 0
    side = float("inf")
    roof = float("inf")
    for part in _body_parts(led):
        box = part.fabrication
        if box is None or part.body_height is None:
            continue
        first = led_row_point(led_board, box.min_x, box.min_y)
        second = led_row_point(led_board, box.max_x, box.max_y)
        rect = models.Rect(
            x_span=models.Span(start=min(first.x, second.x), end=max(first.x, second.x)),
            y_span=models.Span(start=min(first.y, second.y), end=max(first.y, second.y)),
        )
        cavity = next((each for each in cavities if each.contains_rect(rect)), None)
        if cavity is not None:
            inside += 1
            side = min(side, cavity.margin_around(rect))
        roof = min(roof, profile.cavity_top_z() - (top + part.body_height))
    bodies = solids.union([_row_box(led_board, part, top) for part in _body_parts(led)])
    overlap = solids.overlap_volume(bodies, solids.union([assembly.whole_body(), assembly.sheets()]))
    wall = solids.near_gap(bodies, assembly.whole_body(), _NEAR_REACH)
    name = f"LED board {led_board.value}"
    count = len(_body_parts(led))
    checks = [
        fit_results.check(
            f"PCB {name}: every LED and resistor body of the placement file lies inside an LED cavity",
            inside == count and min(side, roof) >= constants.MIN_COMPONENT_MARGIN,
            f"{inside} of {count} bodies inside a cavity, smallest margin to the wall {side:.3f} "
            f"(at least {constants.MIN_COMPONENT_MARGIN}), smallest distance to the cavity roof {roof:.3f} (at least the same)",
        ),
        fit_results.zero_volume(f"PCB {name}: bodies of the placement file against the exported tray: overlap", overlap),
        fit_results.at_least(f"PCB {name}: bodies of the placement file to the exported tray body", wall, constants.MIN_COMPONENT_MARGIN),
    ]
    return result + mech_models.Findings(checks=checks)


#### Board STL against placement.json ####


def _stl_matches_placement(
    led: pcb_models.PlacementFile, driver_file: pcb_models.PlacementFile, pcb_dir: pathlib.Path
) -> mech_models.Findings:
    checks: list[mech_models.CheckResult] = []
    measurements: list[mech_models.Measurement] = []
    for name, placement in ((pcb_data.LED_BOARD, led), (pcb_data.DRIVER_BOARD, driver_file)):
        mesh = solids.load_stl(pcb_data.stl_path(name, pcb_dir))
        vertices = numpy.asarray(mesh.vertices, dtype=numpy.float64)
        boxes = _body_parts(placement)
        found = [part.reference for part in boxes if _body_in_stl(vertices, part, placement.board_thickness)]
        missing = sorted(part.reference for part in boxes if part.reference not in found)
        checks.append(
            fit_results.check(
                f"{name} STL contains the bodies listed in placement.json",
                not missing,
                f"{len(found)} of {len(boxes)} found (all are required)" + (f"; not found: {', '.join(missing)}" if missing else ""),
            )
        )
        top = float(vertices[:, 2].max()) - placement.board_thickness
        measurements.append(fit_results.measurement(f"{name} STL: tallest feature above the board top face", top))
    return mech_models.Findings(checks=checks, measurements=measurements)


def _body_in_stl(vertices: numpy.typing.NDArray[numpy.float64], part: pcb_models.PlacedPart, board_top: float) -> bool:
    box = part.fabrication
    if box is None:
        return False
    margin = constants.PCB_BODY_MATCH_MARGIN
    inside = (
        (vertices[:, 0] >= box.min_x - margin)
        & (vertices[:, 0] <= box.max_x + margin)
        & (vertices[:, 1] >= box.min_y - margin)
        & (vertices[:, 1] <= box.max_y + margin)
    )
    if not inside.any():
        return False
    needed = board_top + (part.body_height or 0.0) * constants.PCB_BODY_MATCH_HEIGHT_FRACTION
    return bool(vertices[inside, 2].max() >= needed)


#### Imported board meshes in the row ####


def _imported_distances(assembly: fit_assembly.Assembly, imported: dict[str, solids.Solid]) -> list[mech_models.CheckResult]:
    """The clearances of the stand-in boxes again, on the imported board meshes: back plane, box wall and cavity roof."""
    driver_extent = solids.bounds(imported["imported driver board"])
    wall = assembly.part_bounds(parts.PART_BOX_WALL_DRIVER_END)
    checks = [
        fit_results.at_least(
            "imported driver board: its tallest part is no higher than the layout's envelope (distance to the tray's back "
            "plane at least the layout's margin; the overlap line with the space behind the back plane shows that nothing sticks out)",
            driver_extent.low[0] - constants.TRAY_START_X,
            constants.DRIVER_COMPONENT_MARGIN,
        ),
        fit_results.at_least(
            "imported driver board: tallest part to the box wall", driver_extent.low[0] - wall.high[0], constants.ROW_END_CLEARANCE
        ),
    ]
    body = assembly.whole_body()
    board_top = constants.LED_BOARD_BOTTOM_Z + constants.LED_BOARD_THICKNESS
    for name, imported_solid in imported.items():
        if "LED board" in name:
            checks.append(
                fit_results.at_least(
                    f"{name}: smallest distance of any part above the board to the tray",
                    solids.near_gap(solids.clip(imported_solid, z_range=(board_top + solids.CONTACT_PROBE, solids.UNBOUNDED)), body, _NEAR_REACH),
                    constants.MIN_COMPONENT_MARGIN,
                )
            )
    return checks


def _imported_connectors(board_solid: solids.Solid) -> list[mech_models.Expected] | None:
    """Extents of the two connector models in the imported driver board against the layout's boxes: the part of the mesh
    beyond the board edge at the height of the pin rows holds only the connector. None when the body of the pin header
    does not reach beyond the board edge (the board is far from where the layout puts it), so that nothing is measured."""
    edge = constants.DRIVER_BOARD_WIDTH / 2
    socket_box = driver.chain_body(models.ChainConnectorKind.SOCKET)
    header_box = driver.chain_body(models.ChainConnectorKind.HEADER)
    pins = driver.chain_pins(models.ChainConnectorKind.HEADER)
    rows = (min(pin.row_z for pin in pins) - fit_chain.BODY_SLICE, max(pin.row_z for pin in pins) + fit_chain.BODY_SLICE)
    socket = solids.clip(board_solid, y_range=(edge, solids.UNBOUNDED), z_range=rows)
    header = solids.clip(board_solid, y_range=(-solids.UNBOUNDED, -edge), z_range=rows)
    middle = (pins[0].row_z + pins[1].row_z) / 2
    header_body = solids.clip(header, z_range=(middle - fit_chain.BODY_SLICE / 2, middle + fit_chain.BODY_SLICE / 2))
    if solids.is_empty(socket) or solids.is_empty(header) or solids.is_empty(header_body):
        return None
    face_x = frames.driver_face_x(models.BoardSide.FRONT)
    return [
        mech_models.Expected(label="socket entry face Y", measured=solids.bounds(socket).high[1], expected=socket_box.y_span.end),
        mech_models.Expected(label="socket height above the board face", measured=face_x - solids.bounds(socket).low[0], expected=socket_box.x_span.length),
        mech_models.Expected(label="pin header pin tip Y", measured=solids.bounds(header).low[1], expected=header_box.y_span.start - constants.CHAIN_HEADER_PIN_LENGTH),
        mech_models.Expected(label="pin header body face Y", measured=solids.bounds(header_body).low[1], expected=header_box.y_span.start),
        mech_models.Expected(label="pin header height above the board face", measured=face_x - solids.bounds(header).low[0], expected=header_box.x_span.length),
    ]


def _imported_fit(
    assembly: fit_assembly.Assembly,
    boards: mesh_models.DetailedBoards,
    led: pcb_models.PlacementFile,
) -> mech_models.Findings:
    led_a = boards.whole[parts.board_part_name(mech_models.PartKind.LED_BOARD, models.LedBoardId.A)]
    led_b = boards.whole[parts.board_part_name(mech_models.PartKind.LED_BOARD, models.LedBoardId.B)]
    imported = {
        "imported LED board A": solids.from_mesh(led_a),
        "imported LED board B": solids.from_mesh(led_b),
        "imported driver board": solids.from_mesh(boards.whole[parts.PART_DRIVER_BOARD]),
    }
    screws = assembly.union(
        [name for name in assembly.names_of_kind(mech_models.PartKind.SCREW, mech_models.PartKind.INSERT)]
    )
    behind_back_plane = solids.block(
        (-constants.ROW_END_CLEARANCE, constants.TRAY_START_X),
        (-floor.half_width(), floor.half_width()),
        (0.0, constants.BOX_INNER_HEIGHT),
    )
    obstacles = {
        "the tray and the divider sheets": solids.union([assembly.whole_body(), assembly.sheets()]),
        "the screws and inserts": screws,
        "the box wall at the driver end": assembly.solid(parts.PART_BOX_WALL_DRIVER_END),
        "the space behind the tray's back plane": behind_back_plane,
    }
    checks: list[mech_models.CheckResult] = []
    for name, imported_solid in imported.items():
        for label, obstacle in obstacles.items():
            checks.append(fit_results.zero_volume(f"{name} against {label}: overlap", solids.overlap_volume(imported_solid, obstacle)))
    checks += _imported_distances(assembly, imported)
    connectors = _imported_connectors(imported["imported driver board"])
    connector_check = "imported driver board: the chain connector models against the layout's boxes"
    if connectors is None:
        checks.append(
            fit_results.check(
                connector_check, False, "no connector model beyond the board edge at the height of the pin rows (board moved?)"
            )
        )
        connectors = []
    else:
        checks.append(
            fit_results.all_match(
                f"{connector_check} (socket entry face, header pin tip and body face, height above the board; extents of the 3D models)",
                connectors,
                MAX_CONNECTOR_MODEL_ERROR,
            )
        )
    names = list(imported)
    for index, first in enumerate(names):
        for second in names[index + 1 :]:
            checks.append(fit_results.zero_volume(f"{first} against {second}: overlap", solids.overlap_volume(imported[first], imported[second])))
    measurements = [
        fit_results.measurement(f"imported driver board: {item.label} (layout {item.expected:.3f})", item.measured)
        for item in connectors
    ]
    measurements += [
        fit_results.measurement(
            "imported LED board A: tallest feature above the board top face", float(led_a.bounds[1][2]) - (constants.LED_BOARD_BOTTOM_Z + led.board_thickness)
        ),
        fit_results.measurement(
            "imported driver board: tallest feature above the component face",
            frames.driver_face_x(models.BoardSide.FRONT) - float(boards.whole[parts.PART_DRIVER_BOARD].bounds[0][0]),
        ),
    ]
    return mech_models.Findings(checks=checks, measurements=measurements)
