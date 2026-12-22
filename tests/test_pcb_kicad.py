"""
Tests of the generated LED board that need KiCad (skipped when it is not installed).

The netlist and geometry checks read the generated files with their own small
parsers, independent of the code that wrote them.
"""

import csv
import json
import math
import pathlib
import re
import shutil
import xml.etree.ElementTree as element_tree
import zipfile

import pytest
import trimesh

from lit_card_tray import constants
import lit_card_tray.layout.board as board_layout
from lit_card_tray import models as base_models
from lit_card_tray.pcb import catalog, fabrication, kicad, marks, models, mounting, sexpr, verification
from lit_card_tray.pcb.led_board import build, checks, copper, names, silkscreen
from tests import conftest

_TOLERANCE: float = 1e-3
_MAX_MODEL_HEIGHT_ABOVE_BOARD: float = 1.5
"""Upper bound for the 3D models standing on the board (the STL includes the LED and resistor models)."""
_NetNodes = dict[str, frozenset[tuple[str, str]]]


###### INDEPENDENT READERS ######


def _schematic_nets(schematic: pathlib.Path, scratch: pathlib.Path) -> _NetNodes:
    """Nets of a schematic from ``kicad-cli sch export netlist`` (XML read directly)."""
    xml_path = scratch / "check_netlist.xml"
    kicad.run_cli(["sch", "export", "netlist", "--format", "kicadxml", "--output", str(xml_path), str(schematic)])
    nets: _NetNodes = {}
    for net in element_tree.parse(xml_path).getroot().iterfind("./nets/net"):
        nets[net.get("name", "")] = frozenset((node.get("ref", ""), node.get("pin", "")) for node in net.iterfind("node"))
    return nets


def _board_nets(pcb: pathlib.Path) -> _NetNodes:
    """Pad nets read straight from the ``.kicad_pcb`` text."""
    root = sexpr.parse_file(pcb)
    nets: dict[str, set[tuple[str, str]]] = {}
    for footprint in sexpr.children(root, "footprint"):
        reference = _reference(footprint)
        for pad in sexpr.children(footprint, "pad"):
            net = sexpr.child(pad, "net")
            if net is not None and sexpr.atom(pad, 1):
                nets.setdefault(sexpr.atom(net, 1), set()).add((reference, sexpr.atom(pad, 1)))
    return {name: frozenset(nodes) for name, nodes in nets.items()}


def _reference(footprint: list[sexpr.SExpr]) -> str:
    for prop in sexpr.children(footprint, "property"):
        if sexpr.atom(prop, 1) == "Reference":
            return sexpr.atom(prop, 2)
    raise AssertionError("footprint without reference")


def _pad_centers(dump: models.BoardDump) -> dict[tuple[str, str], base_models.BoardPoint]:
    """Pad centres in the board frame as computed by KiCad, keyed by (reference, pad name)."""
    return {(item.reference, pad.name): pad.position for item in dump.footprints for pad in item.pads}


def _footprint_center(dump: models.BoardDump, reference: str) -> base_models.BoardPoint:
    return next(item.position for item in dump.footprints if item.reference == reference)


def _expected_nets() -> _NetNodes:
    """The netlist the design calls for, derived only from ``layout`` and ``constants``."""
    nets: dict[str, set[tuple[str, str]]] = {name: set() for name in constants.BACK_END_PAD_NAMES}
    groups = {group.slot_index: group for group in board_layout.charlieplex_groups()}
    for site in board_layout.led_sites():
        group = groups[site.slot_index]
        number = site.slot_index * constants.LEDS_PER_SLOT + site.led_index + 1
        nets[group.anode_line].add((f"D{number}", "2"))
        nets[group.cathode_line].add((f"R{number}", "2"))
        nets[f"link{number}"] = {(f"D{number}", "1"), (f"R{number}", "1")}
    for index, name in enumerate(constants.BACK_END_PAD_NAMES, start=1):
        nets[name].add(("J1", str(index)))
    for index, name in enumerate(constants.FRONT_END_PAD_NAMES, start=1):
        nets[name].add(("J2", str(index)))
    return {name: frozenset(nodes) for name, nodes in nets.items()}


def _unnamed_to_link(nets: _NetNodes) -> set[frozenset[tuple[str, str]]]:
    return {nodes for name, nodes in nets.items() if name not in constants.BACK_END_PAD_NAMES}


def _assert_matches_design(nets: _NetNodes) -> None:
    expected = _expected_nets()
    for name in constants.BACK_END_PAD_NAMES:
        assert nets[name] == expected[name], name
    assert _unnamed_to_link(nets) == _unnamed_to_link(expected)
    assert len(nets) == len(expected)


###### A. NETLIST TRUTH ######


def test_schematic_netlist_is_the_charlieplex_design(built_board: conftest.BuiltBoard, tmp_path: pathlib.Path) -> None:
    """Chains, polarity pins, line membership and P-line pass-through all follow ``board_layout.charlieplex_groups()``."""
    _assert_matches_design(_schematic_nets(built_board.schematic, tmp_path))


def test_board_netlist_is_the_charlieplex_design(built_board: conftest.BuiltBoard) -> None:
    """The same, from the pad nets stored in the board file."""
    _assert_matches_design(_board_nets(built_board.board))


def test_schematic_and_board_netlists_are_equal(built_board: conftest.BuiltBoard, tmp_path: pathlib.Path) -> None:
    """Every net has the same name and the same pins in both files."""
    assert _schematic_nets(built_board.schematic, tmp_path) == _board_nets(built_board.board)


def test_led_anode_pad_is_toward_negative_y(built_board: conftest.BuiltBoard) -> None:
    """The anode pad of every LED lies toward -y from the LED centre, its cathode pad toward +y, on the same x."""
    pads = _pad_centers(built_board.dump)
    for site in board_layout.led_sites():
        reference = names.led_reference(site.slot_index, site.led_index)
        center = _footprint_center(built_board.dump, reference)
        anode = pads[(reference, names.LED_ANODE_PIN)]
        cathode = pads[(reference, names.LED_CATHODE_PIN)]
        assert anode.y < center.y - _TOLERANCE < center.y + _TOLERANCE < cathode.y, reference
        assert anode.x == pytest.approx(center.x, abs=_TOLERANCE)


###### B. KICAD'S OWN CHECKS ######


def test_erc_is_clean(built_board: conftest.BuiltBoard, tmp_path: pathlib.Path) -> None:
    """ERC with all severities finds nothing."""
    report = verification.run_erc(built_board.schematic, tmp_path / "erc.json")
    assert report.total == 0, report


def test_drc_with_parity_is_clean(built_board: conftest.BuiltBoard, tmp_path: pathlib.Path) -> None:
    """DRC with all severities, unconnected items and schematic parity finds nothing."""
    report = verification.run_drc(built_board.board, tmp_path / "drc.json")
    assert report.total == 0, report


def _scratch_project(built_board: conftest.BuiltBoard, scratch: pathlib.Path) -> pathlib.Path:
    project_dir = scratch / "project" / names.BOARD_NAME
    shutil.copytree(built_board.directory, project_dir, ignore=shutil.ignore_patterns("gerbers", "renders", "*.step", "*.stl"))
    shutil.copytree(built_board.library_root, scratch / "project" / "lib")
    return project_dir


def _rebuild_with(built_board: conftest.BuiltBoard, project_dir: pathlib.Path, spec: models.BoardSpec) -> models.RuleReport:
    spec.pcb_path = str(project_dir / f"{names.BOARD_NAME}.kicad_pcb")
    build.write_board(spec)
    return verification.run_drc(pathlib.Path(spec.pcb_path), project_dir / "drc_negative.json")


def _good_spec(built_board: conftest.BuiltBoard, project_dir: pathlib.Path) -> models.BoardSpec:
    return build.make_board_spec(
        project_dir.parent / "lib", project_dir / f"{names.BOARD_NAME}.kicad_sch", project_dir / "x.kicad_pcb"
    )


def test_drc_reports_a_clearance_violation(built_board: conftest.BuiltBoard, tmp_path: pathlib.Path) -> None:
    """Non-vacuity (a): a foreign-net track 0.1 mm from a rail is reported as a clearance violation."""
    project_dir = _scratch_project(built_board, tmp_path)
    spec = _good_spec(built_board, project_dir)
    rail_edge = board_layout.anode_rail_x(0) + constants.RAIL_WIDTH / 2
    track_width = constants.MIN_TRACE_WIDTH
    x_position = rail_edge + 0.1 + track_width / 2
    spec.tracks.append(
        models.TrackSpec(
            net="P0",
            layer=models.Layer.FRONT_COPPER,
            start=base_models.BoardPoint(x=x_position, y=2.0),
            end=base_models.BoardPoint(x=x_position, y=6.0),
            width=track_width,
        )
    )
    report = _rebuild_with(built_board, project_dir, spec)
    assert any(item.type == "clearance" for item in report.violations), report


def test_drc_reports_a_missing_track(built_board: conftest.BuiltBoard, tmp_path: pathlib.Path) -> None:
    """Non-vacuity (b): removing a rail track leaves unconnected items."""
    project_dir = _scratch_project(built_board, tmp_path)
    spec = _good_spec(built_board, project_dir)
    del spec.tracks[0]
    report = _rebuild_with(built_board, project_dir, spec)
    assert report.unconnected, report


def test_drc_reports_a_schematic_mismatch(built_board: conftest.BuiltBoard, tmp_path: pathlib.Path) -> None:
    """Non-vacuity (c): a pad on the wrong net and a footprint missing from the schematic are parity issues."""
    project_dir = _scratch_project(built_board, tmp_path)
    spec = _good_spec(built_board, project_dir)
    first_led = next(item for item in spec.footprints if item.reference == "D1")
    for pad_net in first_led.pad_nets:
        if pad_net.pad == names.LED_ANODE_PIN:
            pad_net.net = "L3"
    extra = first_led.model_copy(deep=True)
    extra.reference = "D99"
    extra.symbol_uuid = None
    extra.pad_nets = []
    extra.position = base_models.BoardPoint(x=60.0, y=60.0)
    spec.footprints.append(extra)
    report = _rebuild_with(built_board, project_dir, spec)
    assert len(report.parity) >= 2, report


def stroked_wire_paths(schematic: pathlib.Path, scratch: pathlib.Path) -> int:
    """Number of wire paths drawn with a visible stroke in the SVG export of a schematic."""
    kicad.run_cli(["sch", "export", "svg", "--output", str(scratch), str(schematic)])
    text = next(scratch.glob("*.svg")).read_text(encoding="utf-8")
    match = re.search(
        r"<g style=\"[^\"]*stroke:#009600; stroke-width:(?P<width>[\d.]+)[^\"]*\">(?P<body>.*?)</g>", text, re.DOTALL
    )
    assert match is not None, "no stroked wire group in the schematic SVG"
    assert float(match.group("width")) > 0
    return match.group("body").count("<path")


def test_schematic_wires_are_stroked_in_the_svg(built_board: conftest.BuiltBoard, tmp_path: pathlib.Path) -> None:
    """Every wire is plotted with a visible stroke (a net class without a wire width plots wires invisibly)."""
    wire_count = len(sexpr.children(sexpr.parse_file(built_board.schematic), "wire"))
    assert wire_count > 0
    assert stroked_wire_paths(built_board.schematic, tmp_path) == wire_count


###### C. GEOMETRY ######


def test_geometry_checks_pass(built_board: conftest.BuiltBoard) -> None:
    """The project's own geometry checks find no problem."""
    assert checks.run_all(built_board.dump) == []


def test_part_counts(built_board: conftest.BuiltBoard) -> None:
    """36 LEDs, 36 resistors, 2 pad rows, 6 holes; 144 tracks (24 rails, 72 rail stubs, 36 links, 4 L lanes, 8 P lane
    segments); 24 vias."""
    dump = built_board.dump
    references = [item.reference for item in dump.footprints]
    assert sum(ref.startswith("D") for ref in references) == 36
    assert sum(ref.startswith("R") for ref in references) == 36
    assert sorted(ref for ref in references if ref.startswith(("J", "H"))) == ["H1", "H2", "H3", "H4", "H5", "H6", "J1", "J2"]
    assert len(dump.vias) == 24
    assert len(dump.tracks) == 24 + 72 + 36 + 4 + 8


def test_component_positions_and_orientation(built_board: conftest.BuiltBoard) -> None:
    """LEDs and resistors are at ``board_layout.led_sites()``, long axis along y: LED rotated 270, resistor 90."""
    by_reference = {item.reference: item for item in built_board.dump.footprints}
    for site in board_layout.led_sites():
        number = site.slot_index * constants.LEDS_PER_SLOT + site.led_index + 1
        led = by_reference[f"D{number}"]
        resistor = by_reference[f"R{number}"]
        for part, center in ((led, site.led_center), (resistor, site.resistor_center)):
            assert part.position.x == pytest.approx(center.x, abs=_TOLERANCE)
            assert part.position.y == pytest.approx(center.y, abs=_TOLERANCE)
            assert part.side == base_models.BoardSide.FRONT
        assert led.rotation % 360.0 == pytest.approx(270.0)
        assert resistor.rotation % 360.0 == pytest.approx(90.0)


def _front_tracks(dump: models.BoardDump) -> list[models.TrackDump]:
    return [track for track in dump.tracks if track.layer == models.Layer.FRONT_COPPER]


def test_rails_and_stubs_join_the_pads(built_board: conftest.BuiltBoard) -> None:
    """Each slot has a straight anode rail and cathode rail along y; a stub along x joins each pad to its rail."""
    dump = built_board.dump
    pads = _pad_centers(dump)
    front = _front_tracks(dump)
    for slot_index in range(constants.SLOTS_PER_BOARD):
        numbers = [slot_index * constants.LEDS_PER_SLOT + led_index + 1 for led_index in range(constants.LEDS_PER_SLOT)]
        for rail_x, pad_keys in (
            (board_layout.anode_rail_x(slot_index), [(f"D{number}", "2") for number in numbers]),
            (board_layout.cathode_rail_x(slot_index), [(f"R{number}", "2") for number in numbers]),
        ):
            centres = [pads[key] for key in pad_keys]
            rails = [
                track
                for track in front
                if track.start.x == pytest.approx(rail_x, abs=_TOLERANCE)
                and track.end.x == pytest.approx(rail_x, abs=_TOLERANCE)
                and abs(track.start.y - track.end.y) > 1.0
            ]
            assert len(rails) == 1
            low, high = sorted((rails[0].start.y, rails[0].end.y))
            assert low == pytest.approx(min(centre.y for centre in centres), abs=_TOLERANCE)
            assert high == pytest.approx(max(centre.y for centre in centres), abs=_TOLERANCE)
            assert rails[0].width == pytest.approx(constants.RAIL_WIDTH)
            for centre in centres:
                stubs = [
                    track
                    for track in front
                    if track.start.y == pytest.approx(centre.y, abs=_TOLERANCE)
                    and track.end.y == pytest.approx(centre.y, abs=_TOLERANCE)
                    and {round(track.start.x, 3), round(track.end.x, 3)} == {round(centre.x, 3), round(rail_x, 3)}
                ]
                assert len(stubs) == 1


def test_via_positions(built_board: conftest.BuiltBoard) -> None:
    """24 rail vias, one on each rail, at the y of the line's lane (the y of its back-end pad)."""
    found = {(round(via.position.x, 2), round(via.position.y, 2), via.net) for via in built_board.dump.vias}
    expected: set[tuple[float, float, str]] = set()
    for group in board_layout.charlieplex_groups():
        for line, rail_x in (
            (group.anode_line, board_layout.anode_rail_x(group.slot_index)),
            (group.cathode_line, board_layout.cathode_rail_x(group.slot_index)),
        ):
            lane_y = constants.EDGE_PAD_Y_POSITIONS[constants.BACK_END_PAD_NAMES.index(line)]
            expected.add((round(rail_x, 2), round(lane_y, 2), line))
    assert found == expected
    assert len(built_board.dump.vias) == 24


def _back_tracks(dump: models.BoardDump, net: str) -> list[models.TrackDump]:
    return [track for track in dump.tracks if track.net == net and track.layer == models.Layer.BACK_COPPER]


def test_line_lanes_end_at_their_last_via(built_board: conftest.BuiltBoard) -> None:
    """An L lane is one straight back-layer track from its back-end pad to its last via and has no front-end pad."""
    dump = built_board.dump
    for line in ("L0", "L1", "L2", "L3"):
        lane_y = constants.EDGE_PAD_Y_POSITIONS[constants.BACK_END_PAD_NAMES.index(line)]
        (lane,) = _back_tracks(dump, line)
        assert lane.start.y == pytest.approx(lane_y) and lane.end.y == pytest.approx(lane_y)
        assert lane.start.x == pytest.approx(board_layout.edge_pad_x_span(base_models.PadEdge.BACK).center)
        assert lane.end.x == pytest.approx(max(via.position.x for via in dump.vias if via.net == line))
        pads = [(item.reference, pad.name) for item in dump.footprints for pad in item.pads if pad.net == line]
        assert [pad for pad in pads if pad[0].startswith("J")] == [("J1", str(constants.BACK_END_PAD_NAMES.index(line) + 1))]


def test_pass_through_lanes_step_over_one_pad_pitch(built_board: conftest.BuiltBoard) -> None:
    """Each P net has exactly two pads (back end and front end), no via and no front-layer copper; its lane is a straight
    track along its own y and one 45 degree track that ends in the front-end pad at the y of the L pad of the same number."""
    dump = built_board.dump
    for index, net in enumerate(constants.FRONT_END_PAD_NAMES):
        pads = [(item.reference, pad.name) for item in dump.footprints for pad in item.pads if pad.net == net]
        assert sorted(pads) == [("J1", str(constants.BACK_END_PAD_NAMES.index(net) + 1)), ("J2", str(index + 1))]
        assert not [via for via in dump.vias if via.net == net]
        tracks = [track for track in dump.tracks if track.net == net]
        assert [track.layer for track in tracks] == [models.Layer.BACK_COPPER] * 2
        straight, diagonal = sorted(tracks, key=lambda track: abs(track.start.y - track.end.y))
        own_y = constants.EDGE_PAD_Y_POSITIONS[constants.BACK_END_PAD_NAMES.index(net)]
        line_y = constants.EDGE_PAD_Y_POSITIONS[constants.BACK_END_PAD_NAMES.index(f"L{index}")]
        assert straight.start.y == pytest.approx(own_y) and straight.end.y == pytest.approx(own_y)
        assert diagonal.start.x == pytest.approx(straight.end.x) and diagonal.start.y == pytest.approx(own_y)
        assert diagonal.end.y == pytest.approx(line_y)
        assert abs(diagonal.end.x - diagonal.start.x) == pytest.approx(abs(diagonal.end.y - diagonal.start.y))
        front_span = board_layout.edge_pad_x_span(base_models.PadEdge.FRONT)
        assert front_span.start < diagonal.end.x < front_span.end
        nearest = min(
            _distance_to_segment(diagonal, via.position) for via in dump.vias
        )
        assert nearest >= 1.0, f"the step of {net} is {nearest:.2f} from a via"
    assert checks.check_pass_through_steps(dump) == []


def _distance_to_segment(track: models.TrackDump, point: base_models.BoardPoint) -> float:
    """Distance from a point to the centre line of a track."""
    delta_x, delta_y = track.end.x - track.start.x, track.end.y - track.start.y
    along = ((point.x - track.start.x) * delta_x + (point.y - track.start.y) * delta_y) / (delta_x**2 + delta_y**2)
    along = min(1.0, max(0.0, along))
    return math.hypot(point.x - (track.start.x + along * delta_x), point.y - (track.start.y + along * delta_y))


def test_step_check_finds_a_via_next_to_a_step(built_board: conftest.BuiltBoard) -> None:
    """Non-vacuity: a via 0.5 from the step of P2 is reported."""
    dump = built_board.dump.model_copy(deep=True)
    step = next(track for track in dump.tracks if track.net == "P2" and track.start.y != track.end.y)
    via = dump.vias[0].model_copy(update={"position": base_models.BoardPoint(x=step.start.x + 0.5, y=step.start.y + 0.9)})
    dump.vias.append(via)
    assert any("step of P2" in problem for problem in checks.check_pass_through_steps(dump))


def test_author_lines_and_logo_are_on_the_back(built_board: conftest.BuiltBoard) -> None:
    """The name, the email address, the date and the open source hardware logo are on the back, clear of everything.
    Non-vacuity: a missing line, a missing logo and a logo that lies on the title are reported."""
    assert marks.check_marks(built_board.dump, silkscreen.MARKS) == []
    dump = built_board.dump.model_copy(deep=True)
    dump.texts = [item for item in dump.texts if item.text != constants.AUTHOR_EMAIL]
    assert any(constants.AUTHOR_EMAIL in problem for problem in marks.check_marks(dump, silkscreen.MARKS))
    dump = built_board.dump.model_copy(deep=True)
    dump.shapes = [shape for shape in dump.shapes if shape.layer != models.Layer.BACK_SILK]
    assert any("logo" in problem for problem in marks.check_marks(dump, silkscreen.MARKS))
    dump = built_board.dump.model_copy(deep=True)
    logo = next(shape for shape in dump.shapes if shape.layer == models.Layer.BACK_SILK)
    title = next(item for item in dump.texts if item.text.startswith(silkscreen.BOARD_TITLE))
    title.bounds = logo.bounds
    assert any("closer than" in problem for problem in marks.check_marks(dump, silkscreen.MARKS))


def test_pad_labels_are_on_their_own_line(built_board: conftest.BuiltBoard) -> None:
    """All twelve pad names are clear of the copper of other nets and nearest to their own. Non-vacuity: P2 printed on the
    lane of L2 is reported."""
    assert checks.check_pad_labels(built_board.dump) == []
    dump = built_board.dump.model_copy(deep=True)
    label = next(item for item in dump.texts if item.text == "P2" and item.bounds.min_x > constants.LED_BOARD_LENGTH / 2)
    lane_y = constants.EDGE_PAD_Y_POSITIONS[constants.BACK_END_PAD_NAMES.index("L2")]
    label.bounds = models.BoundingBox(min_x=113.4, min_y=lane_y - 0.85, max_x=115.6, max_y=lane_y + 0.85)
    assert any("'P2'" in problem for problem in checks.check_pad_labels(dump))


def test_stackup_and_finish(built_board: conftest.BuiltBoard) -> None:
    """1.6 mm board, white mask and black silkscreen recorded in the stack-up."""
    text = built_board.board.read_text(encoding="utf-8")
    assert built_board.dump.thickness == pytest.approx(constants.LED_BOARD_THICKNESS)
    assert re.search(r'\(layer "F.Mask"\s+\(type "Top Solder Mask"\)\s+\(color "White"\)', text)
    assert re.search(r'\(layer "F.SilkS"\s+\(type "Top Silk Screen"\)\s+\(color "Black"\)', text)
    assert "(thickness 1.6)" in text


def test_mounting_holes(built_board: conftest.BuiltBoard) -> None:
    """Six board-only non-plated 2.6 mm holes at x = 9.9, 59.9, 109.9 and y = -20, +20, excluded from BOM and position files."""
    holes = [item for item in built_board.dump.footprints if item.reference.startswith("H")]
    expected = {(x_position, y_position) for x_position in (9.9, 59.9, 109.9) for y_position in (-20.0, 20.0)}
    assert len(holes) == 6
    assert {(round(item.position.x, 3), round(item.position.y, 3)) for item in holes} == expected
    for item in holes:
        assert item.board_only and item.exclude_from_bom and item.exclude_from_pos_files
        assert item.pads[0].kind == models.PadKind.NON_PLATED_HOLE
        assert item.pads[0].size.x == pytest.approx(2.6) and item.pads[0].size.y == pytest.approx(2.6)


def test_hole_keepouts_are_rule_areas_of_the_right_radius(built_board: conftest.BuiltBoard) -> None:
    """Each hole has a front keep-out of radius 1.6 and a back keep-out of radius 2.5 (the screw head)."""
    keepouts = [zone for zone in built_board.dump.zones if zone.is_keepout]
    assert len(keepouts) == 12
    for zone in keepouts:
        radius = (zone.bounds.max_x - zone.bounds.min_x) / 2
        expected = 1.6 if zone.layers == [models.Layer.FRONT_COPPER] else 2.5
        assert expected - _TOLERANCE <= radius <= expected + 0.05
        assert zone.no_tracks and zone.no_vias and zone.no_pour


def test_hole_check_finds_a_keepout_that_allows_pours(built_board: conftest.BuiltBoard) -> None:
    """Non-vacuity: a keep-out that does not forbid pours (or tracks, or vias) is reported."""
    holes = board_layout.mount_holes()
    assert mounting.check_holes(built_board.dump, holes) == []
    for flag in ("no_pour", "no_tracks", "no_vias"):
        dump = built_board.dump.model_copy(deep=True)
        setattr(next(zone for zone in dump.zones if zone.is_keepout), flag, False)
        assert len(mounting.check_holes(dump, holes)) == 1, flag


def test_parts_clear_of_the_screw_heads(built_board: conftest.BuiltBoard) -> None:
    """The heads sit on the back; no part of the back (J1, J2) is within the head disc plus the margin. Non-vacuity: a part
    body on a hole is reported on the back and ignored on the front."""
    holes = board_layout.mount_holes()
    assert mounting.check_parts_clear_of_heads(built_board.dump, holes, base_models.BoardSide.BACK) == []
    centre = holes[0].center
    body = models.BoundingBox(min_x=centre.x + 1.0, min_y=centre.y - 1.0, max_x=centre.x + 5.0, max_y=centre.y + 1.0)
    dump = built_board.dump.model_copy(deep=True)
    part = next(item for item in dump.footprints if item.reference == "J1")
    part.reference, part.pads, part.fabrication = "X1", [], body
    assert len(mounting.check_parts_clear_of_heads(dump, holes, base_models.BoardSide.BACK)) == 1
    assert mounting.check_parts_clear_of_heads(dump, holes, base_models.BoardSide.FRONT) == []
    part.side = base_models.BoardSide.FRONT
    assert mounting.check_parts_clear_of_heads(dump, holes, base_models.BoardSide.BACK) == []


def test_schematic_title_block_carries_the_revision(built_board: conftest.BuiltBoard) -> None:
    """The title block of the schematic, the silkscreen and the board name the same revision."""
    assert f'(rev "{names.BOARD_REVISION}")' in built_board.schematic.read_text(encoding="utf-8")
    assert names.BOARD_REVISION == "A"
    assert f"rev {names.BOARD_REVISION}" in {item.text for item in built_board.dump.texts}
    first_line = (built_board.directory / "fabrication_notes.txt").read_text(encoding="utf-8").splitlines()[0]
    assert first_line.endswith(f"revision {names.BOARD_REVISION}")


def test_edge_pads_are_on_the_back_copper(built_board: conftest.BuiltBoard) -> None:
    """J1: eight 2.0 x 1.9 pads at x 0.3 .. 2.3, from y = +8.89 to -8.89 named L0 P0 L1 P1 L2 P2 L3 P3; J2: four pads at x 117.5 ..
    119.5 named P0 .. P3 at the y of L0 .. L3. All on B.Cu and B.Mask only, on a footprint placed on the back."""
    dump = built_board.dump
    back = next(item for item in dump.footprints if item.reference == "J1")
    front = next(item for item in dump.footprints if item.reference == "J2")
    assert back.side == front.side == base_models.BoardSide.BACK
    expected_back = list(zip(("L0", "P0", "L1", "P1", "L2", "P2", "L3", "P3"), (8.89, 6.35, 3.81, 1.27, -1.27, -3.81, -6.35, -8.89), strict=True))
    for pad, (net, y_position) in zip(sorted(back.pads, key=lambda item: int(item.name)), expected_back, strict=True):
        assert pad.net == net
        assert (pad.position.x, pad.position.y) == pytest.approx((1.3, y_position), abs=_TOLERANCE)
        assert (pad.size.x, pad.size.y) == pytest.approx((2.0, 1.9), abs=_TOLERANCE)
        assert set(pad.layers) == {models.Layer.BACK_COPPER, models.Layer.BACK_MASK}
    for pad, (net, y_position) in zip(
        sorted(front.pads, key=lambda item: int(item.name)),
        zip(("P0", "P1", "P2", "P3"), (8.89, 3.81, -1.27, -6.35), strict=True),
        strict=True,
    ):
        assert pad.net == net
        assert (pad.position.x, pad.position.y) == pytest.approx((118.5, y_position), abs=_TOLERANCE)
        assert set(pad.layers) == {models.Layer.BACK_COPPER, models.Layer.BACK_MASK}
    assert not [pad for item in dump.footprints for pad in item.pads if item.reference.startswith("J") and models.Layer.FRONT_COPPER in pad.layers]


def test_connectivity_check_finds_a_cut_lane(built_board: conftest.BuiltBoard) -> None:
    """Non-vacuity: with the lane of L1 removed from the dump, the LEDs of L1 are no longer reachable."""
    dump = built_board.dump.model_copy(deep=True)
    dump.tracks = [track for track in dump.tracks if not (track.net == "L1" and track.layer == models.Layer.BACK_COPPER)]
    problems = copper.check_connectivity(dump)
    assert problems and all("L1" in problem or "J1.3" in problem for problem in problems)


def test_hole_clearance_check_finds_copper_in_a_screw_head(built_board: conftest.BuiltBoard) -> None:
    """Non-vacuity: a back-layer track 2.0 from a hole centre is reported, the build's board is not."""
    holes = board_layout.mount_holes()
    assert mounting.check_copper_clear(built_board.dump, holes) == []
    dump = built_board.dump.model_copy(deep=True)
    hole = board_layout.mount_holes()[0].center
    dump.tracks.append(
        models.TrackDump(
            net="L0",
            layer=models.Layer.BACK_COPPER,
            start=base_models.BoardPoint(x=hole.x + 2.0, y=hole.y - 1.0),
            end=base_models.BoardPoint(x=hole.x + 2.0, y=hole.y + 1.0),
            width=0.2,
        )
    )
    assert len(mounting.check_copper_clear(dump, holes)) == 1


def test_drc_reports_copper_in_a_hole_keepout(built_board: conftest.BuiltBoard, tmp_path: pathlib.Path) -> None:
    """Non-vacuity: a back-layer track within the screw head radius of a hole is a keep-out violation in KiCad's DRC."""
    project_dir = _scratch_project(built_board, tmp_path)
    spec = _good_spec(built_board, project_dir)
    hole = board_layout.mount_holes()[0].center
    spec.tracks.append(
        models.TrackSpec(
            net="L0",
            layer=models.Layer.BACK_COPPER,
            start=base_models.BoardPoint(x=hole.x + 2.0, y=hole.y - 1.0),
            end=base_models.BoardPoint(x=hole.x + 2.0, y=hole.y + 1.0),
            width=constants.MIN_TRACE_WIDTH,
        )
    )
    report = _rebuild_with(built_board, project_dir, spec)
    assert any(item.type == "items_not_allowed" for item in report.violations), report


def test_silkscreen_texts(built_board: conftest.BuiltBoard) -> None:
    """The required labels exist on the right face, with at least the minimum height and stroke, and no reference text is
    on silkscreen; no text is on a hole or on a pad."""
    dump = built_board.dump
    front = {item.text for item in dump.texts if item.layer == models.Layer.FRONT_SILK}
    back = {item.text for item in dump.texts if item.layer == models.Layer.BACK_SILK}
    assert {"rev A", "TO DRIVER", "TO FRONT"} <= front
    assert {"LIT CARD LED ROW rev A", "TO DRIVER", "TO FRONT", *constants.BACK_END_PAD_NAMES, *(str(number) for number in range(1, 13))} <= back
    assert checks.check_silkscreen_clearance(dump) == []
    assert not [item for item in dump.texts if item.layer == models.Layer.USER_DRAWINGS]


###### D. FABRICATION OUTPUTS ######


def _gerber_extent(path: pathlib.Path) -> tuple[float, float, float, float]:
    text = path.read_text(encoding="utf-8")
    assert "%FSLAX46Y46*%" in text
    points = [(int(x_text) / 1e6, int(y_text) / 1e6) for x_text, y_text in re.findall(r"^X(-?\d+)Y(-?\d+)", text, flags=re.MULTILINE)]
    return min(point[0] for point in points), min(point[1] for point in points), max(point[0] for point in points), max(point[1] for point in points)


def _excellon_hits(path: pathlib.Path) -> dict[float, list[tuple[float, float]]]:
    diameters: dict[str, float] = {}
    hits: dict[float, list[tuple[float, float]]] = {}
    tool = ""
    for line in path.read_text(encoding="utf-8").splitlines():
        definition = re.match(r"T(\d+)C([\d.]+)", line)
        if definition:
            diameters[definition.group(1)] = float(definition.group(2))
        elif re.fullmatch(r"T\d+", line):
            tool = line[1:]
        else:
            hit = re.match(r"X(-?[\d.]+)Y(-?[\d.]+)", line)
            if hit:
                hits.setdefault(diameters[tool], []).append((float(hit.group(1)), float(hit.group(2))))
    return hits


def test_gerber_outline_and_drills(built_board: conftest.BuiltBoard) -> None:
    """Parsed Gerber and drill files: 119.8 x 59.5 outline at the lower-left origin; 24 plated 0.3 and 6 non-plated 2.6 holes."""
    gerbers = built_board.directory / "gerbers"
    min_x, min_y, max_x, max_y = _gerber_extent(gerbers / "led_board-Edge_Cuts.gm1")
    assert (min_x, min_y) == pytest.approx((0.0, 0.0), abs=_TOLERANCE)
    assert (max_x - min_x, max_y - min_y) == pytest.approx((119.8, 59.5), abs=_TOLERANCE)
    plated = _excellon_hits(gerbers / "led_board-PTH.drl")
    non_plated = _excellon_hits(gerbers / "led_board-NPTH.drl")
    assert {size: len(points) for size, points in plated.items()} == {0.3: 24}
    assert {size: len(points) for size, points in non_plated.items()} == {2.6: 6}
    expected = {
        (round(hole.center.x, 3), round(hole.center.y + constants.LED_BOARD_WIDTH / 2, 3)) for hole in board_layout.mount_holes()
    }
    assert {(round(hole_x, 3), round(hole_y, 3)) for hole_x, hole_y in non_plated[2.6]} == expected
    names_present = {path.name for path in gerbers.iterdir()}
    for layer in ("F_Cu.gtl", "B_Cu.gbl", "F_Mask.gts", "B_Mask.gbs", "F_Paste.gtp", "F_Silkscreen.gto", "Edge_Cuts.gm1"):
        assert f"led_board-{layer}" in names_present
    with zipfile.ZipFile(built_board.directory / "led_board_gerbers.zip") as archive:
        assert "led_board-F_Cu.gtl" in archive.namelist() and "led_board-PTH.drl" in archive.namelist()


def test_bom_and_cpl(built_board: conftest.BuiltBoard) -> None:
    """72 assembled parts, JLCPCB column names, positions in the lower-left origin."""
    with (built_board.directory / "bom_jlcpcb.csv").open(encoding="utf-8") as bom_file:
        bom = list(csv.DictReader(bom_file))
    assert list(bom[0].keys()) == ["Comment", "Designator", "Footprint", "LCSC Part #"]
    assert {row["LCSC Part #"] for row in bom} == {constants.LED_BOARD_LED_LCSC, constants.LED_BOARD_RESISTOR_LCSC}
    designators = [item for row in bom for item in row["Designator"].split(",")]
    assert len(designators) == 72 and not any(item.startswith(("J", "H")) for item in designators)
    with (built_board.directory / "cpl_jlcpcb.csv").open(encoding="utf-8") as cpl_file:
        cpl = list(csv.DictReader(cpl_file))
    assert list(cpl[0].keys()) == ["Designator", "Mid X", "Mid Y", "Layer", "Rotation"]
    assert len(cpl) == 72
    first = next(row for row in cpl if row["Designator"] == "D1")
    assert float(first["Mid X"]) == pytest.approx(board_layout.led_site_x(0), abs=_TOLERANCE)
    assert float(first["Mid Y"]) == pytest.approx(9.25, abs=_TOLERANCE)
    assert first["Layer"] == "top"
    assert float(first["Rotation"]) == pytest.approx(270.0)

def test_notes_and_rotation_table(built_board: conftest.BuiltBoard) -> None:
    """The notes state the order parameters; a rotation offset is applied by the CPL writer."""
    notes = (built_board.directory / "fabrication_notes.txt").read_text(encoding="utf-8")
    for phrase in (
        "2 (front copper", "1.6 mm FR4", "1 oz", "white", "black", "lead-free HASL", "top side only", "paste-free",
        "placement preview", "119.8 x 59.5", "M2", "soldered to the J1 pads on the back", "seam links", "not rotated",
        "run 45 mm, cut to about 51 mm",
        "Both boards of a row lie the same way round: the end marked TO DRIVER (J1, eight pads) points toward the driver "
        "board and the end marked TO FRONT (J2, four pads) toward the front of the row.",
    ):
        assert phrase in notes
    assert notes.splitlines()[0] == f"Fabrication notes: {names.BOARD_NAME}, revision {names.BOARD_REVISION}"
    assert "about 50 mm long" not in notes and "Length about 50" not in notes
    original = fabrication.JLCPCB_ROTATION_OFFSETS
    fabrication.JLCPCB_ROTATION_OFFSETS = (("R_0603_1608Metric", 90.0),)
    try:
        rows = {row.designator: row for row in fabrication.cpl_rows(built_board.dump)}
    finally:
        fabrication.JLCPCB_ROTATION_OFFSETS = original
    assert rows["R1"].rotation == pytest.approx(180.0)
    assert rows["D1"].rotation == pytest.approx(270.0)


###### E. MECHANICAL MODEL ######


def test_placement_json(built_board: conftest.BuiltBoard) -> None:
    """placement.json lists every footprint in the lower-left origin with heights for LEDs and resistors."""
    data = models.PlacementFile.model_validate(json.loads((built_board.directory / "placement.json").read_text(encoding="utf-8")))
    assert len(data.parts) == 80
    by_reference = {part.reference: part for part in data.parts}
    assert by_reference["D1"].body_height == pytest.approx(0.6)
    assert by_reference["R1"].body_height == pytest.approx(0.45)
    assert by_reference["D1"].x == pytest.approx(board_layout.led_site_x(0), abs=_TOLERANCE)
    assert by_reference["D1"].y == pytest.approx(9.25, abs=_TOLERANCE)
    assert by_reference["D1"].fabrication is not None


def test_stl_extents(built_board: conftest.BuiltBoard) -> None:
    """The STL spans the board in the drill/place origin and is the board plus the 3D models of its parts."""
    mesh = trimesh.load(built_board.directory / "led_board.stl", force="mesh")  # pyright: ignore[reportUnknownMemberType]  # pyright: ignore[reportUnknownMemberType]
    low, high = mesh.bounds  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]
    assert float(low[0]) == pytest.approx(0.0, abs=0.05) and float(high[0]) == pytest.approx(119.8, abs=0.05)
    assert float(low[1]) == pytest.approx(0.0, abs=0.05) and float(high[1]) == pytest.approx(59.5, abs=0.05)
    assert float(high[2]) - float(low[2]) < constants.LED_BOARD_THICKNESS + _MAX_MODEL_HEIGHT_ABOVE_BOARD
    assert float(low[2]) == pytest.approx(0.0, abs=0.05)
    assert float(low[2]) == pytest.approx(0.0, abs=0.05)
    assert (built_board.directory / "led_board.step").stat().st_size > 0


###### F. IMAGES AND DETERMINISM ######


def test_images_exist(built_board: conftest.BuiltBoard) -> None:
    """All review images were produced."""
    for name in (
        "render_3d_top.png", "render_3d_bottom.png", "front_copper_silk.png", "back_copper.png",
        "schematic.png", "crop_back_end_pads.png", "crop_front_end_pads.png",
    ):
        assert (built_board.directory / "renders" / name).stat().st_size > 1000, name


def test_regeneration_is_byte_identical(built_board: conftest.BuiltBoard, tmp_path: pathlib.Path) -> None:
    """Building the sources again gives identical schematic, board, project and library files."""
    second = tmp_path / "pcb"
    build.build_sources(second / "lib", second / names.BOARD_NAME)
    for relative in (
        f"{names.BOARD_NAME}/{names.BOARD_NAME}.kicad_sch",
        f"{names.BOARD_NAME}/{names.BOARD_NAME}.kicad_pcb",
        f"{names.BOARD_NAME}/{names.BOARD_NAME}.kicad_pro",
        "lib/lit_card_tray.kicad_sym",
    ):
        assert (second / relative).read_bytes() == (built_board.root / "pcb" / relative).read_bytes(), relative


def test_catalog_cache_is_current(built_board: conftest.BuiltBoard) -> None:
    """The cached footprint catalog equals what KiCad reports for the library."""
    fresh = catalog.describe_footprints(built_board.library_root, build.footprint_ids())
    cached = catalog.load_catalog(names.BOARD_NAME)
    assert {item.lib_id: item for item in fresh.footprints} == {item.lib_id: item for item in cached.footprints}
