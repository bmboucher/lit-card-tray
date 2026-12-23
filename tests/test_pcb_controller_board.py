"""
Tests of the controller board. Most need no KiCad: the design table, the microcontroller pin table, the placement and the
stored routes are checked from the tables and the cached footprint catalog. The tests that build the board are skipped
when KiCad is not installed.
"""

import collections
import json
import pathlib

import pytest
import shapely.geometry

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.layout import driver as driver_layout
from lit_card_tray.pcb import catalog, kicad, library, models, mounting, transforms
from lit_card_tray.pcb.controller_board import build, checks, design, parts, placement, router_input, routes, rules, silkscreen, supply
from lit_card_tray.pcb.driver_board import design as driver_design
from lit_card_tray.pcb.driver_board import models as driver_models
from lit_card_tray.pcb.driver_board import placement as driver_placement
from lit_card_tray.pcb.schematic import symbols

_EXPECTED_MCU_NETS = {
    "30": "COUNT0", "31": "COUNT1", "32": "COUNT2", "1": "COUNT3", "2": "COUNT4", "3": "COUNT5", "4": "COUNT6",
    "5": "COUNT7", "6": "DBG_TX", "7": "DBG_RX", "8": "SDA", "9": "SCL", "10": "VSENSE", "12": "BTN1", "14": "LIGHT",
    "15": "LIGHT_PWR", "16": "BTN2", "22": "SW_EN", "23": "I2C_PULLUP", "24": "STATUS", "27": "UPDI", "28": "+3V3",
    "18": "+3V3", "19": "GND", "29": "GND",
}
"""The pin table of the specification, written out here."""
_MCU_UNCONNECTED = {"11", "13", "17", "20", "21", "25", "26"}

_EXPECTED_PIN_NETS = {
    "J5.1": "+5V", "J5.2": "GND", "Q1.1": "GATE", "Q1.2": "+5V", "Q1.3": "VBUS", "Q2.1": "SW_EN", "Q2.2": "GND",
    "Q2.3": "GATE_DRV", "U2.1": "GND", "U2.2": "+3V3", "U2.3": "VIN_LDO", "R3.1": "+5V", "R3.2": "GATE",
    "C10.1": "+5V", "C10.2": "GATE", "C5.1": "GATE", "C5.2": "VBUS", "R4.1": "GATE", "R4.2": "GATE_DRV",
    "R5.1": "SW_EN", "R5.2": "GND", "R6.1": "VBUS", "R1.1": "+5V", "R1.2": "VIN_LDO", "R10.1": "LIGHT_PWR",
    "R10.2": "LIGHT_RAW", "R15.1": "LIGHT_RAW", "R15.2": "LIGHT", "R13.1": "BTN1_RAW", "R13.2": "BTN1",
    "R7.1": "I2C_PULLUP", "R7.2": "SDA", "R8.2": "SCL", "D1.1": "GND", "D1.2": "LED_A", "C1.1": "+5V",
    "C9.1": "VBUS", "J3.1": "UPDI", "J3.2": "GND", "J3.3": "+3V3",
}
"""Polarity and pin order of the parts where a swap would damage the board or stop it working."""

_EXPECTED_VALUES = {
    "R3": "100k", "R4": "47k", "R5": "10k", "R6": "1k", "R7": "1.5k", "R8": "1.5k", "R10": "1M", "C5": "100nF",
    "C10": "1uF 50V",
}
"""Values that set the switch-on and switch-off of the 5 V rail, the rise time of the bus and the light sensor."""

_FARAD_UNITS = {"nF": 1e-9, "uF": 1e-6}


def _farads(value: str) -> float:
    number = value.split()[0]
    return float(number[:-2]) * _FARAD_UNITS[number[-2:]]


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


def _through_hole_pads() -> list[tuple[str, base_models.BoardPoint, float]]:
    descriptions = catalog.load_catalog(design.BOARD_NAME)
    specs = {part.reference: part for part in design.parts()}
    result: list[tuple[str, base_models.BoardPoint, float]] = []
    for item in placement.placements():
        for pad in descriptions.find(f"{constants.PCB_LIBRARY_NAME}:{specs[item.reference].footprint}").pads:
            if pad.drill is not None:
                center = transforms.pad_center(pad, base_models.BoardPoint(x=item.x, y=item.y), item.rotation)
                result.append((f"{item.reference}.{pad.name}", center, max(pad.size.x, pad.size.y)))
    return result


#### Design table ####


def test_every_part_has_a_placement_and_the_other_way_round() -> None:
    placed = [item.reference for item in placement.placements()]
    assert len(placed) == len(set(placed))
    assert sorted(placed) == sorted(part.reference for part in design.parts())


def test_every_symbol_pin_is_connected_or_marked_no_connect() -> None:
    pin_nets = design.net_of_pin()
    no_connects = set(design.no_connects())
    root = pathlib.Path(__file__).resolve().parents[1] / constants.PCB_OUTPUT_ROOT / "lib"
    for part in design.parts():
        pins = [pin.number for pin in symbols.pins(library.library_symbol_text(root, part.symbol))]
        assert pins, part.reference
        for number in pins:
            key = f"{part.reference}.{number}"
            assert (key in pin_nets) != (key in no_connects), key


@pytest.mark.parametrize(
    ("symbol", "names"),
    [("AO3401A", ["G", "S", "D"]), ("2N7002", ["G", "S", "D"]), ("XC6206PxxxMR", ["GND", "VO", "VI"])],
)
def test_the_three_pin_symbols_have_the_expected_pin_order(symbol: str, names: list[str]) -> None:
    root = pathlib.Path(__file__).resolve().parents[1] / constants.PCB_OUTPUT_ROOT / "lib"
    pins = symbols.pins(library.library_symbol_text(root, symbol))
    assert [pin.name for pin in sorted(pins, key=lambda pin: int(pin.number))] == names


def test_the_microcontroller_nets_are_the_pin_table() -> None:
    found = {key.split(".")[1]: net for key, net in design.net_of_pin().items() if key.startswith("U1.")}
    assert found == _EXPECTED_MCU_NETS
    assert {key.split(".")[1] for key in design.no_connects()} == _MCU_UNCONNECTED


def test_the_critical_pins_are_on_their_nets() -> None:
    pin_nets = design.net_of_pin()
    assert {pin: pin_nets[pin] for pin in _EXPECTED_PIN_NETS} == _EXPECTED_PIN_NETS


def test_nets_use_each_pin_once_and_join_at_least_two() -> None:
    count = collections.Counter(pin for pins in design.nets().values() for pin in pins)
    assert [pin for pin, times in count.items() if times > 1] == []
    assert [net for net, pins in design.nets().items() if len(pins) < 2] == []


def test_only_the_second_button_parts_are_not_populated() -> None:
    assert {part.reference for part in design.parts() if part.dnp} == {"R14", "C12"}


def test_every_assembled_part_has_a_part_number() -> None:
    assert [part.reference for part in design.parts() if part.assembled and not part.lcsc] == []


def test_the_values_of_the_switch_gate_the_bus_and_the_sensor_parts() -> None:
    values = {part.reference: part.value for part in design.parts()}
    assert {reference: values[reference] for reference in _EXPECTED_VALUES} == _EXPECTED_VALUES


def test_the_gate_capacitors_have_a_ratio_of_ten() -> None:
    values = {part.reference: part.value for part in design.parts()}
    assert _farads(values["C10"]) / _farads(values["C5"]) == pytest.approx(10.0)


def test_every_footprint_has_a_body_height_within_the_limit() -> None:
    assert {part.footprint for part in design.parts()} <= set(design.BODY_HEIGHTS)
    assert design.BODY_HEIGHTS[design.CAN_FOOTPRINT] == pytest.approx(5.7)
    assert all(height <= constants.DRIVER_FRONT_HEIGHT_LIMIT for height in design.BODY_HEIGHTS.values() if height)


#### Placement ####


def test_the_header_is_the_driver_boards_header() -> None:
    mine = next(item for item in placement.placements() if item.reference == "J2")
    theirs = next(item for item in driver_placement.placements() if item.reference == "J2")
    assert (mine.x, mine.y, mine.rotation, mine.side) == (theirs.x, theirs.y, theirs.rotation, theirs.side)
    my_part = next(part for part in design.parts() if part.reference == "J2")
    assert my_part.footprint == driver_design.CHAIN_HEADER_FOOTPRINT
    pin_nets = design.net_of_pin()
    assert [pin_nets[f"J2.{number}"] for number in range(1, 7)] == list(constants.CHAIN_PIN_NETS)


def test_courtyards_do_not_overlap_and_stay_right_of_the_left_edge() -> None:
    courtyards = _courtyards()
    assert [reference for reference, shape in courtyards.items() if shape.bounds[0] < 0.0] == []
    assert checks.overlapping_pairs(courtyards) == []


def test_no_part_is_under_a_screw_head() -> None:
    for hole in driver_layout.mount_holes():
        center = shapely.geometry.Point(hole.center.x, hole.center.y)
        for reference, courtyard in _courtyards().items():
            assert courtyard.distance(center) >= mounting.head_clearance(), reference


def test_the_plug_areas_are_free() -> None:
    assert checks.plug_zone_intruders({reference: [shape] for reference, shape in _courtyards().items()}) == []


def test_through_hole_joints_are_over_the_openings_of_the_compartment_wall() -> None:
    pads = _through_hole_pads()
    assert len(pads) == 6 + 6 + 3 + 2
    assert [name for name, center, size in pads if not checks.joint_has_room(center, size, size)] == []


def test_the_count_jumpers_run_from_128_at_the_left_to_1_at_the_right() -> None:
    positions = {item.reference: item for item in placement.placements()}
    ordered = sorted(design.COUNT_JUMPERS, key=lambda jumper: positions[jumper[0]].x)
    assert [value for _, _, value in ordered] == [128, 64, 32, 16, 8, 4, 2, 1]
    assert len({positions[reference].y for reference, _, _ in design.COUNT_JUMPERS}) == 1
    assert [text.text for text in silkscreen.jumper_value_texts()] == ["1", "2", "4", "8", "16", "32", "64", "128"]


def test_no_tall_part_is_near_a_count_jumper() -> None:
    courtyards = _courtyards()
    specs = {part.reference: part for part in design.parts()}
    jumpers = shapely.union_all([courtyards[reference] for reference, _, _ in design.COUNT_JUMPERS])
    # The courtyard of a jumper reaches 0.5 mm beyond its pads.
    zone = jumpers.buffer(constants.CONTROLLER_BOARD_JUMPER_IRON_DISTANCE - 0.5)
    heights = {reference: design.BODY_HEIGHTS[part.footprint] for reference, part in specs.items()}
    assert checks.tall_parts_in_zone(zone, {reference: [shape] for reference, shape in courtyards.items()}, heights) == []


#### Rules and routes ####


def test_net_classes_and_pours() -> None:
    assert rules.class_of("+5V") == rules.INPUT_CLASS
    assert rules.track_width("+5V") == constants.CONTROLLER_BOARD_INPUT_TRACK_WIDTH
    assert rules.class_of("+3V3") == rules.POWER_CLASS
    assert rules.class_of("SDA") == rules.DEFAULT_CLASS
    request = router_input.router_request()
    assert {net.name for net in request.nets if net.kind.value == "plane"} == {"GND", "VBUS"}


def test_stored_routes_are_current_and_complete() -> None:
    stored = routes.load_current()
    assert stored.input_hash == routes.input_hash()
    assert stored.complete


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
        return [item.model_copy(update={"x": item.x + 0.5}) if item.reference == "R1" else item for item in original()]

    monkeypatch.setattr(placement, "placements", shifted)
    assert routes.input_hash() != before


#### The built board ####


@pytest.fixture(scope="module")
def controller(tmp_path_factory: pytest.TempPathFactory) -> pathlib.Path:
    """Run the complete controller board build once for this module."""
    if not kicad.is_available():
        pytest.skip("KiCad is not installed")
    root = tmp_path_factory.mktemp("controller_build")
    build.build(root)
    return root / constants.PCB_OUTPUT_ROOT / design.BOARD_NAME


@pytest.fixture(scope="module")
def dump(controller: pathlib.Path) -> models.BoardDump:
    """The dump of the built board."""
    return build.inspect_board(controller / f"{design.BOARD_NAME}.kicad_pcb")


def _moved(dump: models.BoardDump, reference: str, dx: float, dy: float = 0.0) -> models.BoardDump:
    """A copy of the dump with one footprint moved (pads and boxes with it)."""
    changed = dump.model_copy(deep=True)
    footprint = next(item for item in changed.footprints if item.reference == reference)
    for point in [footprint.position, *(pad.position for pad in footprint.pads)]:
        point.x += dx
        point.y += dy
    for box in (footprint.courtyard, footprint.fabrication):
        if box is not None:
            box.min_x, box.max_x, box.min_y, box.max_y = box.min_x + dx, box.max_x + dx, box.min_y + dy, box.max_y + dy
    return changed


def test_the_build_writes_every_output(controller: pathlib.Path) -> None:
    for name in (
        "controller_board.kicad_pcb",
        "controller_board.kicad_sch",
        "bom_jlcpcb.csv",
        "cpl_jlcpcb.csv",
        "netlist.txt",
        "placement.json",
        "fabrication_notes.txt",
        "controller_board_gerbers.zip",
        "controller_board.stl",
        "reports/supply_resistance.txt",
    ):
        assert (controller / name).is_file(), name


@pytest.mark.parametrize("report_name", ["erc.json", "drc.json"])
def test_the_rule_reports_are_clean(controller: pathlib.Path, report_name: str) -> None:
    report = json.loads((controller / "reports" / report_name).read_text(encoding="utf-8"))
    if report_name == "erc.json":
        assert [item for sheet in report["sheets"] for item in sheet["violations"]] == []
    else:
        assert (report["violations"], report["unconnected_items"], report["schematic_parity"]) == ([], [], [])


def test_the_mounting_holes_and_marks_pass(dump: models.BoardDump) -> None:
    assert mounting.check_all(dump, driver_layout.mount_holes(), base_models.BoardSide.FRONT) == []


def test_the_supply_paths_are_within_their_limits(dump: models.BoardDump) -> None:
    results = supply.measure(dump)
    assert len(results) == 5
    assert checks.check_supply_resistance(results) == []
    assert 0.0 < checks.supply_drop(results) <= constants.CONTROLLER_BOARD_COPPER_DROP_LIMIT
    long_way = [result.model_copy(update={"milliohm": result.milliohm * 4}) for result in results]
    assert any("drops" in problem for problem in checks.check_supply_resistance(long_way))
    cut = dump.model_copy(update={"zones": [zone for zone in dump.zones if zone.net != "VBUS"]})
    assert checks.check_supply_resistance(supply.measure(cut))


def test_the_checks_report_moved_parts(dump: models.BoardDump) -> None:
    assert any("J2 pad" in problem for problem in checks.check_header(_moved(dump, "J2", -0.5)))
    assert any("R1 is in the plug area of J4" in problem for problem in checks.check_plug_zones(_moved(dump, "R1", -25.0, 15.0)))
    assert any("J3.1" in problem for problem in checks.check_through_hole_joints(_moved(dump, "J3", -10.0)))
    assert any("J4" in problem for problem in checks.check_nothing_past_left_edge(_moved(dump, "J4", -8.0)))
    assert any("C9" in problem for problem in checks.check_iron_clearance(_moved(dump, "C9", -25.0, 16.0)))
    assert any("value 1 is not below JP1" in problem for problem in checks.check_jumper_labels(_moved(dump, "JP1", 0.0, -5.0)))


def test_the_netlist_check_reports_a_default_off_resistor_on_the_wrong_net(dump: models.BoardDump) -> None:
    changed = dump.model_copy(deep=True)
    resistor = next(item for item in changed.footprints if item.reference == "R5")
    resistor.pads[1].net = "+3V3"
    assert any("R5." in problem for problem in checks.check_netlist(changed))


def test_the_catalog_is_current(tmp_path: pathlib.Path) -> None:
    if not kicad.is_available():
        pytest.skip("KiCad is not installed")
    library_root = tmp_path / "lib"
    library.build_library(library_root, parts.library_parts())
    fresh = catalog.describe_footprints(library_root, parts.footprint_ids())
    cached = catalog.load_catalog(design.BOARD_NAME)
    assert sorted(fresh.footprints, key=lambda item: item.lib_id) == sorted(cached.footprints, key=lambda item: item.lib_id)
