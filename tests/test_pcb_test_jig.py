"""
Tests of the test jig PCB. Most need no KiCad: the design table, the Pico pin map, the pogo mapping, the multiplexer
channel tables, the BOM and the placement are checked from the tables and the cached footprint catalog. The test that
builds the board is skipped when KiCad is not installed.
"""

import collections
import csv
import io
import json
import pathlib
import re
import shutil
import subprocess

import pytest
import shapely.geometry

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.jig import geometry
from lit_card_tray.jig import models as jig_models
from lit_card_tray.pcb import catalog, fabrication, kicad, library, mounting, renders, transforms
from lit_card_tray.pcb.driver_board import models as driver_models
from lit_card_tray.pcb.schematic import symbols
from lit_card_tray.pcb.test_jig import board, bom, build, checks, design, parts, pinout, pogo_model, placement, router_input, routes, rules

_EXPECTED_PICO_NETS = {
    "1": "UPDI_TX",
    "2": "UPDI_RX",
    "4": "PF3_IN",
    "5": "PF4_IN",
    "6": "DUT_SDA",
    "7": "DUT_SCL",
    "9": "MON_L0",
    "10": "MON_P0",
    "11": "MON_L1",
    "12": "MON_P1",
    "14": "MON_L2",
    "15": "MON_P2",
    "16": "MON_L3",
    "17": "MON_P3",
    "19": "BIAS",
    "20": "NFAULT_IO",
    "21": "PWR_EN",
    "22": "MUX_S0",
    "24": "MUX_S1",
    "25": "MUX_S2",
    "26": "START",
    "27": "LED_PASS",
    "29": "LED_FAIL",
    "31": "MUXA_COM",
    "32": "MUXB_COM",
    "34": "VBUS_SENSE",
    "36": "+3V3",
    "39": "+5V",
}
"""The Pico pin map of the specification, written out here (pins on ground are listed in ``_PICO_GROUND``)."""
_PICO_GROUND = {"3", "8", "13", "18", "23", "28", "33", "38"}
_PICO_UNCONNECTED = {"30", "35", "37", "40"}
_POGO_COUNT = 32
_MUX_CHANNEL_PINS = {0: "13", 1: "14", 2: "15", 3: "12", 4: "1", 5: "5", 6: "2", 7: "4"}
"""The 74HC4051 pin of each channel (datasheet)."""


def _pin_nets() -> dict[str, str]:
    return design.net_of_pin()


def _courtyards() -> dict[str, shapely.geometry.Polygon]:
    """Courtyard of every placed footprint in the board frame, from the cached catalog."""
    descriptions = catalog.load_catalog(design.BOARD_NAME)
    specs = {part.reference: part for part in design.parts()}
    result: dict[str, shapely.geometry.Polygon] = {}
    for item in placement.placements():
        box = descriptions.find(f"{constants.PCB_LIBRARY_NAME}:{specs[item.reference].footprint}").courtyard
        assert box is not None, item.reference
        corners = [
            transforms.to_board(
                base_models.BoardPoint(x=x_value, y=y_value),
                base_models.BoardPoint(x=item.x, y=item.y),
                item.rotation,
                item.side,
            )
            for x_value, y_value in ((box.min_x, box.min_y), (box.max_x, box.min_y), (box.max_x, box.max_y), (box.min_x, box.max_y))
        ]
        result[item.reference] = shapely.geometry.Polygon([(point.x, point.y) for point in corners])
    return result


def test_references_are_unique() -> None:
    references = [part.reference for part in design.parts()]
    assert len(references) == len(set(references))


def test_every_part_has_a_placement_and_the_other_way_round() -> None:
    placed = [item.reference for item in placement.placements()]
    assert sorted(placed) == sorted(part.reference for part in design.parts())
    assert len(placed) == len(set(placed))


def test_every_symbol_pin_is_connected_or_marked_no_connect() -> None:
    pin_nets = _pin_nets()
    no_connects = set(design.no_connects())
    root = pathlib.Path(__file__).resolve().parents[1] / constants.PCB_OUTPUT_ROOT / "lib"
    if not (root / "lit_card_tray.kicad_sym").is_file():
        pytest.skip("the project symbol library has not been built")
    for part in design.parts():
        pins = [pin.number for pin in symbols.pins(library.library_symbol_text(root, part.symbol))]
        assert pins, part.reference
        for number in pins:
            key = f"{part.reference}.{number}"
            assert (key in pin_nets) != (key in no_connects), key


def test_the_pico_nets_are_the_specified_pin_map() -> None:
    pin_nets = _pin_nets()
    found = {key.split(".")[1]: net for key, net in pin_nets.items() if key.startswith("U1.")}
    assert {pin: net for pin, net in found.items() if net != "GND"} == _EXPECTED_PICO_NETS
    assert {pin for pin, net in found.items() if net == "GND"} == _PICO_GROUND
    unconnected = {key.split(".")[1] for key in design.no_connects() if key.startswith("U1.")}
    assert unconnected == _PICO_UNCONNECTED


def test_the_pogo_pins_cover_every_contact_once() -> None:
    contacts = design.pogo_contacts()
    assert len(contacts) == _POGO_COUNT
    assert [contact.reference for contact in contacts] == [f"P{number}" for number in range(1, _POGO_COUNT + 1)]
    assert len({contact.contact for contact in contacts}) == _POGO_COUNT
    positions = {pin.name: pin.position for pin in geometry.pogo_pins()}
    for contact in contacts:
        assert (contact.x, contact.y) == (positions[contact.contact].x, positions[contact.contact].y)
        expected = "GND" if contact.dut_net == "GND" else "DUT_" + contact.dut_net.removeprefix("+")
        assert contact.net == expected


def test_each_pogo_net_has_its_circuit_pin() -> None:
    """Every DUT net of a pogo pin that is not ground connects the pogo pin to at least one other pin of the jig."""
    nets = design.nets()
    for contact in design.pogo_contacts():
        if contact.net == "GND":
            continue
        assert len(nets[contact.net]) >= 2, contact.net


def test_nets_use_each_pin_once() -> None:
    count = collections.Counter(pin for pins in design.nets().values() for pin in pins)
    assert [pin for pin, times in count.items() if times > 1] == []


def test_multiplexer_tables_are_consistent() -> None:
    channels = design.mux_channels()
    assert len(channels) == 16
    nets = _pin_nets()
    for channel in channels:
        assert channel.pin == _MUX_CHANNEL_PINS[channel.channel]
        assert nets[f"{channel.mux}.{channel.pin}"] == channel.measured.node_net
    for mux in (design.MUX_A, design.MUX_B):
        signals = [channel.measured.signal for channel in channels if channel.mux == mux]
        assert len(set(signals)) == 8
    for channel in channels:
        measured = channel.measured
        if measured.bottom is None:
            assert measured.ratio == 1.0
        else:
            assert 0.0 < measured.ratio < 1.0


def test_the_divider_resistors_are_on_the_node_and_source_nets() -> None:
    nets = _pin_nets()
    for channel in design.mux_channels():
        measured = channel.measured
        assert nets[f"{measured.top}.2"] == measured.node_net
        if measured.signal != "VSW_SENSE":
            assert nets[f"{measured.top}.1"] == measured.source_net
        if measured.bottom is not None:
            assert nets[f"{measured.bottom}.1"] == measured.node_net
            assert nets[f"{measured.bottom}.2"] == "GND"


def test_the_pinout_document_lists_every_channel() -> None:
    text = pinout.pinout_markdown()
    for channel in design.mux_channels():
        assert channel.measured.signal in text
    assert text.count("| Pico pin |") == 1
    assert text.count("S2 S1 S0") >= 2
    assert "## Rules for the test software" in text
    assert "## Current measurement" in text
    assert "I = (V_SW - VBUS) / 22 ohm" in text


def test_bom_rows_add_up() -> None:
    rows = bom.rows()
    by_mpn = {row.mpn: row for row in rows}
    assert len(by_mpn) == len(rows)
    for row in rows:
        assert row.quantity > 0
        assert row.digikey
    assert "RP2350" not in " ".join(row.description for row in rows)
    extra_references = {item.references for item in design.BOM_ONLY_ITEMS}
    board_rows = [row for row in rows if row.references not in extra_references]
    for row in board_rows:
        assert row.quantity == len(row.references.split(","))
    listed = [reference.strip() for row in board_rows for reference in row.references.split(",")]
    assert len(listed) == len(set(listed))
    pogo = {contact.reference for contact in design.pogo_contacts()}
    ordered = {part.reference for part in design.parts() if part.reference != design.PICO} - pogo
    assert set(listed) == ordered, "a part of the design is missing from the BOM, or the BOM lists a part that is not in the design"


def test_the_bom_csv_is_written_with_the_digikey_columns(tmp_path: pathlib.Path) -> None:
    path = tmp_path / bom.BOM_NAME
    bom.write_digikey_csv(path)
    reader = csv.DictReader(io.StringIO(path.read_text(encoding="utf-8")))
    assert reader.fieldnames == list(bom.COLUMNS)
    assert sum(1 for _ in reader) == len(bom.rows())


def test_the_pogo_pins_lie_at_the_spacer_contacts() -> None:
    pogo = {item.reference: (item.x, item.y) for item in placement.placements() if item.reference.startswith("P") and item.reference[1:].isdigit()}
    for contact in design.pogo_contacts():
        assert pogo[contact.reference] == (contact.x, contact.y)


def test_only_pogo_pins_and_holes_are_in_the_spacer_area() -> None:
    outline = geometry.spacer_outline()
    zone = shapely.geometry.box(
        outline.x_span.start - constants.TEST_JIG_SPACER_PART_MARGIN,
        outline.y_span.start - constants.TEST_JIG_SPACER_PART_MARGIN,
        outline.x_span.end + constants.TEST_JIG_SPACER_PART_MARGIN,
        outline.y_span.end + constants.TEST_JIG_SPACER_PART_MARGIN,
    )
    for reference, courtyard in _courtyards().items():
        if reference.startswith("P") and reference[1:].isdigit():
            continue
        assert not courtyard.intersects(zone), reference


def test_courtyards_do_not_overlap() -> None:
    courtyards = _courtyards()
    items = list(courtyards.items())
    for index, (first, first_shape) in enumerate(items):
        for second, second_shape in items[index + 1 :]:
            if first.startswith("P") and first[1:].isdigit() or second.startswith("P") and second[1:].isdigit():
                continue
            assert not first_shape.intersects(second_shape) or first_shape.intersection(second_shape).area < 1e-6, (first, second)


def test_the_pico_is_inside_the_board_and_its_pads_keep_the_edge_margin() -> None:
    pico = next(item for item in placement.placements() if item.reference == "U1")
    descriptions = catalog.load_catalog(design.BOARD_NAME)
    pads = descriptions.find(f"{constants.PCB_LIBRARY_NAME}:RaspberryPi_Pico_Common_THT").pads
    assert len(pads) == 40
    for pad in pads:
        point = transforms.pad_center(pad, base_models.BoardPoint(x=pico.x, y=pico.y), pico.rotation)
        assert 0.5 <= point.x <= constants.TEST_JIG_BOARD_WIDTH - 0.5
        assert 0.5 <= point.y <= constants.TEST_JIG_BOARD_HEIGHT - 0.5
    first = transforms.pad_center(descriptions.find(f"{constants.PCB_LIBRARY_NAME}:RaspberryPi_Pico_Common_THT").pad("1"), base_models.BoardPoint(x=pico.x, y=pico.y), pico.rotation)
    last = transforms.pad_center(descriptions.find(f"{constants.PCB_LIBRARY_NAME}:RaspberryPi_Pico_Common_THT").pad("20"), base_models.BoardPoint(x=pico.x, y=pico.y), pico.rotation)
    assert first.y == pico.y and last.y == pico.y
    assert last.x - first.x == pytest.approx(19 * constants.TEST_JIG_PICO_PIN_PITCH)
    upper = transforms.pad_center(descriptions.find(f"{constants.PCB_LIBRARY_NAME}:RaspberryPi_Pico_Common_THT").pad("40"), base_models.BoardPoint(x=pico.x, y=pico.y), pico.rotation)
    assert upper.x == pytest.approx(first.x)
    assert upper.y - first.y == pytest.approx(constants.TEST_JIG_PICO_ROW_SPACING)


def test_the_feet_are_clear_of_every_pad_hole_and_screw_head() -> None:
    descriptions = catalog.load_catalog(design.BOARD_NAME)
    specs = {part.reference: part for part in design.parts()}
    points: list[shapely.geometry.base.BaseGeometry] = []
    for item in placement.placements():
        for pad in descriptions.find(f"{constants.PCB_LIBRARY_NAME}:{specs[item.reference].footprint}").pads:
            center = transforms.pad_center(pad, base_models.BoardPoint(x=item.x, y=item.y), item.rotation)
            points.append(shapely.geometry.Point(center.x, center.y).buffer(max(pad.size.x, pad.size.y) / 2))
    for hole in geometry.mounting_holes():
        points.append(shapely.geometry.Point(hole.center.x, hole.center.y).buffer(constants.SCREW_HEAD_DIAMETER / 2))
    for center_x, center_y in constants.TEST_JIG_FOOT_CENTERS:
        disc = shapely.geometry.Point(center_x, center_y).buffer(constants.TEST_JIG_FOOT_DIAMETER / 2 + constants.TEST_JIG_FOOT_CLEARANCE)
        assert not any(disc.intersects(item) for item in points), (center_x, center_y)


def test_net_classes_and_widths() -> None:
    assert rules.class_of("GND") == rules.POWER_CLASS
    assert rules.class_of("+3V3") == rules.RAIL_CLASS
    assert rules.class_of("MUX_S0") == rules.DEFAULT_CLASS
    assert rules.track_width("+5V") == constants.TEST_JIG_POWER_TRACK_WIDTH
    assert rules.track_width("DUT_3V3") == constants.TEST_JIG_RAIL_3V3_TRACK_WIDTH
    assert rules.track_width("BIAS") == constants.SIGNAL_TRACE_WIDTH


def test_ground_is_the_only_plane_net_and_the_antenna_is_a_keepout() -> None:
    request = router_input.router_request()
    planes = [net.name for net in request.nets if net.kind.value == "plane"]
    assert planes == ["GND"]
    region = board.antenna_region()
    assert region.max_x == constants.TEST_JIG_BOARD_WIDTH
    assert constants.TEST_JIG_BOARD_WIDTH - region.min_x == constants.TEST_JIG_ANTENNA_KEEPOUT_LENGTH
    zone = board.antenna_keepout()
    assert zone.keepout is not None and zone.keepout.no_tracks and zone.keepout.no_vias and zone.keepout.no_pour


def test_the_mounting_holes_are_at_the_underside_insert_holes_of_the_spacer() -> None:
    holes = geometry.mounting_holes()
    inserts = [hole for hole in geometry.insert_holes() if hole.face == jig_models.InsertFace.UNDERSIDE]
    assert len(holes) == len(inserts) == 6
    assert [mounting.reference(number) for number in range(1, 7)] == ["H1", "H2", "H3", "H4", "H5", "H6"]
    for hole, insert in zip(holes, inserts, strict=True):
        assert (hole.center.x, hole.center.y) == (insert.center.x, insert.center.y)
    assert [(hole.center.x, hole.center.y) for hole in holes[:4]] == [(2.8, 3.5), (67.6, 3.5), (2.8, 40.5), (67.6, 40.5)]


def test_the_jig_board_has_no_hole_under_a_screw_of_the_board_under_test() -> None:
    top = [hole for hole in geometry.insert_holes() if hole.face == jig_models.InsertFace.POCKET_FLOOR]
    corners = {(row.x, row.y) for row in geometry.contact_rows() if row.kind == driver_models.ContactKind.MOUNTING_HOLE}
    assert {(insert.center.x, insert.center.y) for insert in top} == {
        (geometry.dut_point(x_front, y_front).x, geometry.dut_point(x_front, y_front).y) for x_front, y_front in corners
    }
    screws = {(hole.center.x, hole.center.y) for hole in geometry.mounting_holes()}
    assert not screws & {(insert.center.x, insert.center.y) for insert in top}


def test_nothing_under_the_j2_pins_of_the_board_under_test_reaches_them() -> None:
    zone = checks.header_overhang()
    limit = checks.header_underside_height() - constants.TEST_JIG_OVERHANG_HEIGHT_CLEARANCE
    specs = {part.reference: part for part in design.parts()}
    for reference, courtyard in _courtyards().items():
        height = design.BODY_HEIGHTS[specs[reference].footprint]
        if specs[reference].footprint != design.POGO_FOOTPRINT and height is not None and height > limit:
            assert not courtyard.intersects(zone), reference


def test_the_j2_overhang_is_beyond_the_spacer_and_below_the_dip_height() -> None:
    zone = checks.header_overhang()
    assert zone.bounds[2] - constants.TEST_JIG_OVERHANG_PLAN_MARGIN - geometry.dut_outline().x_span.end == pytest.approx(6.39)
    assert zone.bounds[2] > geometry.spacer_outline().x_span.end
    assert checks.header_underside_height() == pytest.approx(8.55)
    dip_height = design.BODY_HEIGHTS["DIP-20_W7.62mm"]
    assert dip_height is not None and dip_height > checks.header_underside_height()


def test_no_pad_lies_inside_the_front_keepout_of_a_hole() -> None:
    descriptions = catalog.load_catalog(design.BOARD_NAME)
    specs = {part.reference: part for part in design.parts()}
    for hole in geometry.mounting_holes():
        keepout = shapely.geometry.Point(hole.center.x, hole.center.y).buffer(hole.front_keepout_radius)
        for item in placement.placements():
            for pad in descriptions.find(f"{constants.PCB_LIBRARY_NAME}:{specs[item.reference].footprint}").pads:
                center = transforms.pad_center(pad, base_models.BoardPoint(x=item.x, y=item.y), item.rotation)
                pad_shape = shapely.geometry.Point(center.x, center.y).buffer(max(pad.size.x, pad.size.y) / 2)
                assert not pad_shape.intersects(keepout), (item.reference, pad.name, hole.center)


def test_the_feet_support_the_board_under_test_and_the_insert_h4() -> None:
    hull = shapely.geometry.MultiPoint(list(constants.TEST_JIG_FOOT_CENTERS)).convex_hull
    dut = geometry.dut_outline()
    assert hull.contains(shapely.geometry.Point((dut.x_span.start + dut.x_span.end) / 2, (dut.y_span.start + dut.y_span.end) / 2))
    h4 = next(hole.center for hole in geometry.insert_holes() if hole.name == "H4")
    assert hull.contains(shapely.geometry.Point(h4.x, h4.y))


def test_nothing_taller_than_the_limit_is_in_the_usb_zone() -> None:
    zone = checks.usb_zone()
    heights = design.BODY_HEIGHTS
    specs = {part.reference: part for part in design.parts()}
    for reference, courtyard in _courtyards().items():
        height = heights[specs[reference].footprint]
        if reference != design.PICO and height is not None and height > constants.TEST_JIG_TALL_PART_HEIGHT:
            assert not courtyard.intersects(zone), reference


def test_every_footprint_has_a_body_height() -> None:
    assert {part.footprint for part in design.parts()} <= set(design.BODY_HEIGHTS)


def test_stored_routes_are_current() -> None:
    assert routes.load_current().input_hash == routes.input_hash()


def test_a_stale_route_hash_is_rejected(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    stale = routes.unrouted().model_copy(update={"input_hash": "0" * constants.DRIVER_ROUTE_HASH_LENGTH})
    path = tmp_path / "routes.json"
    path.write_text(stale.model_dump_json(), encoding="utf-8")
    monkeypatch.setattr(routes, "ROUTES_PATH", path)
    with pytest.raises(routes.StaleRoutesError, match="--reroute"):
        routes.load_current()


def test_the_input_hash_follows_the_placement(monkeypatch: pytest.MonkeyPatch) -> None:
    before = routes.input_hash()
    original = placement.placements

    def shifted() -> list[driver_models.Placement]:
        items = original()
        return [item.model_copy(update={"x": item.x + 0.5}) if item.reference == "R1" else item for item in items]

    monkeypatch.setattr(placement, "placements", shifted)
    assert routes.input_hash() != before


def _fake_cli(monkeypatch: pytest.MonkeyPatch, returncode: int, stderr: str, written: bool) -> None:
    """Replace ``kicad.run_cli`` by a call that exits with ``returncode`` and writes the file of ``--output`` if asked; only the STEP export gets the code and message."""

    def run_cli(arguments: list[str], *, allowed_return_codes: tuple[int, ...] = (0,)) -> subprocess.CompletedProcess[str]:
        is_step = "step" in arguments
        code = returncode if is_step else 0
        if code not in allowed_return_codes:
            raise kicad.KicadError(f"exited with {code}")
        if written:
            pathlib.Path(arguments[arguments.index("--output") + 1]).write_bytes(b"x")
        return subprocess.CompletedProcess(arguments, code, "", stderr if is_step else "")

    monkeypatch.setattr(kicad, "run_cli", run_cli)


def test_a_render_that_writes_no_file_raises_and_removes_the_old_image(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    old = tmp_path / "render_3d_top.png"
    old.write_bytes(b"old")
    _fake_cli(monkeypatch, 0, "", written=False)
    with pytest.raises(kicad.KicadError):
        renders.render_3d(tmp_path / "board.kicad_pcb", tmp_path)
    assert not old.exists()


def test_the_3d_export_fails_on_an_unexpected_message_with_exit_code_2(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    _fake_cli(monkeypatch, 2, f"{fabrication.VRML_WARNING}\nFailed to load a model", written=True)
    with pytest.raises(kicad.KicadError, match="Failed to load a model"):
        fabrication.export_3d(tmp_path / "b.kicad_pcb", tmp_path / "b.step", tmp_path / "b.stl", allow_vrml_models=True)


def test_the_3d_export_accepts_exit_code_2_with_only_the_vrml_warning(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    _fake_cli(monkeypatch, 2, f"{fabrication.VRML_WARNING}\n{fabrication.VRML_WARNING}\n", written=True)
    fabrication.export_3d(tmp_path / "b.kicad_pcb", tmp_path / "b.step", tmp_path / "b.stl", allow_vrml_models=True)
    assert (tmp_path / "b.step").is_file() and (tmp_path / "b.stl").is_file()


def test_the_3d_export_rejects_exit_code_2_without_the_flag(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    _fake_cli(monkeypatch, 2, fabrication.VRML_WARNING, written=True)
    with pytest.raises(kicad.KicadError):
        fabrication.export_3d(tmp_path / "b.kicad_pcb", tmp_path / "b.step", tmp_path / "b.stl")


def test_the_3d_export_raises_when_a_file_is_missing(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    _fake_cli(monkeypatch, 0, "", written=False)
    with pytest.raises(kicad.KicadError):
        fabrication.export_3d(tmp_path / "b.kicad_pcb", tmp_path / "b.step", tmp_path / "b.stl")


@pytest.fixture(scope="module")
def jig(tmp_path_factory: pytest.TempPathFactory) -> pathlib.Path:
    """Run the complete jig build once for this module."""
    if not kicad.is_available():
        pytest.skip("KiCad is not installed")
    root = tmp_path_factory.mktemp("jig_build")
    build.build(root)
    return root / constants.PCB_OUTPUT_ROOT / design.BOARD_NAME


def test_the_pogo_model_is_vrml_in_tenths_of_an_inch_and_as_tall_as_the_pin() -> None:
    text = pogo_model.vrml()
    assert text.startswith("#VRML V2.0 utf8")
    heights = [float(match) for match in re.findall(r"-?\d+\.\d+ -?\d+\.\d+ (-?\d+\.\d+)", text)]
    assert max(heights) * pogo_model.MM_PER_UNIT == pytest.approx(constants.POGO_FREE_HEIGHT, abs=1e-3)
    assert min(heights) * pogo_model.MM_PER_UNIT == pytest.approx(-constants.POGO_TAIL_LENGTH, abs=1e-3)


def test_every_footprint_has_an_existing_3d_model(jig: pathlib.Path) -> None:
    dump = build.inspect_board(jig / "test_jig.kicad_pcb")
    assert checks.check_3d_models(dump, jig.parent) == []
    assert (jig.parent / "lib" / pogo_model.MODEL_DIR_NAME / pogo_model.MODEL_NAME).is_file()


def test_the_3d_model_check_reports_a_missing_model(jig: pathlib.Path, tmp_path: pathlib.Path) -> None:
    dump = build.inspect_board(jig / "test_jig.kicad_pcb")
    broken = tmp_path / "lib"
    shutil.copytree(jig.parent / "lib", broken)
    footprint = library.footprint_library_dir(broken) / f"{design.RESISTOR_FOOTPRINT}.kicad_mod"
    text = re.sub(r'\(model "[^"]*"', '(model "${KICAD10_3DMODEL_DIR}/missing.step"', footprint.read_text(encoding="utf-8"))
    footprint.write_text(text, encoding="utf-8")
    problems = checks.check_3d_models(dump, tmp_path)
    assert problems and all("does not exist" in problem for problem in problems)


def test_the_overhang_check_passes_and_reports_a_tall_part_under_the_j2_pins(
    jig: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dump = build.inspect_board(jig / "test_jig.kicad_pcb")
    assert checks.check_overhang_clearance(dump) == []
    monkeypatch.setattr(constants, "TEST_JIG_OVERHANG_PLAN_MARGIN", 6.0)
    problems = checks.check_overhang_clearance(dump)
    assert any(problem.startswith("U4 (9.2 mm tall)") for problem in problems)


def test_the_led_footprints_differ_only_in_the_model(jig: pathlib.Path) -> None:
    footprint_dir = library.footprint_library_dir(jig.parent / "lib")
    red = (footprint_dir / f"{design.LED_FOOTPRINT}.kicad_mod").read_text(encoding="utf-8")
    green = (footprint_dir / f"{design.GREEN_LED_FOOTPRINT}.kicad_mod").read_text(encoding="utf-8")
    assert "LED_D5.0mm_Green.step" in green and "LED_D5.0mm.step" in red
    assert green.replace(design.GREEN_LED_FOOTPRINT, design.LED_FOOTPRINT).replace("_Green.step", ".step") == red


def test_the_build_writes_every_output(jig: pathlib.Path) -> None:
    for name in (
        "test_jig.kicad_pcb",
        "test_jig.kicad_sch",
        bom.BOM_NAME,
        "netlist.txt",
        "placement.json",
        "fabrication_notes.md",
        pinout.PINOUT_NAME,
        "test_jig_gerbers.zip",
    ):
        assert (jig / name).is_file(), name


def test_the_built_board_has_no_unconnected_items_or_violations(jig: pathlib.Path) -> None:
    report = json.loads((jig / "reports" / "drc.json").read_text(encoding="utf-8"))
    assert report["violations"] == []
    assert report["unconnected_items"] == []


def test_the_catalog_is_current(tmp_path: pathlib.Path) -> None:
    if not kicad.is_available():
        pytest.skip("KiCad is not installed")
    library_root = tmp_path / "lib"
    library.build_library(library_root, parts.library_parts())
    fresh = catalog.describe_footprints(library_root, parts.footprint_ids())
    cached = catalog.load_catalog(design.BOARD_NAME)
    assert sorted(fresh.footprints, key=lambda item: item.lib_id) == sorted(cached.footprints, key=lambda item: item.lib_id)
