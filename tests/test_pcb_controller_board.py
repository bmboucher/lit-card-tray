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
from lit_card_tray.jig import geometry
from lit_card_tray.layout import compartment, controller_tray
from lit_card_tray.layout import driver as driver_layout
from lit_card_tray.pcb import catalog, kicad, library, models, mounting, transforms
from lit_card_tray.pcb.controller_board import build, checks, design, jig_map, notes, parts, placement, router_input, routes, rules
from lit_card_tray.pcb.controller_board import silkscreen, supply, testpoints
from lit_card_tray.pcb.driver_board import contact_table
from lit_card_tray.pcb.driver_board import design as driver_design
from lit_card_tray.pcb.driver_board import models as driver_models
from lit_card_tray.pcb.driver_board import parts as driver_parts
from lit_card_tray.pcb.driver_board import placement as driver_placement
from lit_card_tray.pcb.driver_board import testpoints as driver_testpoints
from lit_card_tray.pcb.schematic import symbols
from lit_card_tray.pcb.test_jig import design as jig_design

_EXPECTED_MCU_NETS = {
    "8": "SDA", "9": "SCL", "10": "VSENSE", "11": "SW_EN", "12": "USB_SENSE", "13": "BAT_SENSE", "14": "LIGHT",
    "15": "LIGHT_PWR", "16": "BTN1", "20": "DBG_TX", "23": "I2C_PULLUP", "24": "STATUS", "27": "UPDI",
    "28": "+3V3", "18": "+3V3", "19": "GND", "29": "GND",
}
"""The pin table of the specification, written out here."""
_MCU_UNCONNECTED = {"30", "31", "32", "1", "2", "3", "4", "5", "6", "7", "17", "21", "22", "25", "26"}

_EXPECTED_PIN_NETS = {
    "Q1.1": "GATE", "Q1.2": "+5V", "Q1.3": "VBUS", "Q2.1": "SW_EN", "Q2.2": "GND",
    "Q2.3": "GATE_DRV", "U2.1": "GND", "U2.2": "+3V3", "U2.3": "VIN_LDO", "R3.1": "+5V", "R3.2": "GATE",
    "C10.1": "+5V", "C10.2": "GATE", "C5.1": "GATE", "C5.2": "VBUS", "R4.1": "GATE", "R4.2": "GATE_DRV",
    "R5.1": "SW_EN", "R5.2": "GND", "R6.1": "VBUS", "R1.1": "+5V", "R1.2": "VIN_LDO", "R10.1": "LIGHT_PWR",
    "R10.2": "LIGHT_RAW", "R15.1": "LIGHT_RAW", "R15.2": "LIGHT", "R13.1": "BTN1_RAW", "R13.2": "BTN1",
    "R7.1": "I2C_PULLUP", "R7.2": "SDA", "R8.2": "SCL", "D1.1": "GND", "D1.2": "LED_A", "C1.1": "+5V",
    "C9.1": "VBUS", "J4.3": "USB_RAW", "J4.4": "BAT_RAW", "R14.1": "USB_RAW", "R14.2": "USB_SENSE",
    "R16.1": "USB_SENSE", "R16.2": "GND", "C12.1": "USB_SENSE", "C12.2": "GND", "R17.1": "BAT_RAW",
    "R17.2": "BAT_SENSE", "R18.1": "BAT_SENSE", "R18.2": "GND", "C14.1": "BAT_SENSE", "C14.2": "GND", "J5.1": "UPDI", "J5.2": "GND", "J5.3": "+3V3",
    "J3.1": "UPDI", "J3.2": "GND", "J3.3": "+3V3",
}
"""Polarity and pin order of the parts where a swap would damage the board or stop it working."""

_WIRE_HOLES = (
    (22.31, "+5V", "5V"), (24.85, "GND", "GND"), (27.39, "USB_RAW", "USB"), (29.93, "BAT_RAW", "BAT"),
    (32.47, "LIGHT_RAW", "LDR"), (35.01, "GND", "GND"), (37.55, "BTN1_RAW", "B1"), (40.09, "GND", "GND"),
)
"""x, net and printed name of holes 1 to 8 of J4."""

_TEST_POINT_SIGNALS = {
    1: "USB_SENSE", 2: "DBG_TX", 3: "+5V", 4: "GND", 5: "SDA", 6: "SCL", 7: "STATUS", 8: "SW_EN", 9: "BTN1_RAW",
    10: "VBUS", 15: "VIN_LDO", 18: "LIGHT_RAW",
}
"""Net of each test point of the board."""

_EXPECTED_VALUES = {
    "R3": "100k", "R4": "47k", "R5": "10k", "R6": "1k", "R7": "1.5k", "R8": "1.5k", "R10": "1M", "C5": "100nF",
    "C10": "1uF 50V", "R14": "100k", "R16": "100k", "R17": "100k", "R18": "100k", "C12": "100nF", "C14": "100nF",
}
"""Values that set the switch-on and switch-off of the 5 V rail, the rise time of the bus, the light sensor and the
charger and battery sense."""

_DIVIDERS = (("R14", "R16", "USB_RAW", "USB_SENSE"), ("R17", "R18", "BAT_RAW", "BAT_SENSE"))
"""Top resistor, bottom resistor, input net and sense net of each sense divider."""

_JIG_IDENTIFICATION_NETS = {1: "USB_SENSE", 9: "BTN1_RAW", 10: "VBUS", 15: "VIN_LDO"}
"""Net of each test point the test jig identifies the board by."""

_BARE_PIN_NUMBERS = (11, 12, 13, 14, 16, 17, *range(19, 30))
"""The jig's pins that press on solder mask, by the number of the driver board's test point at their place."""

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


def test_every_part_is_populated_and_the_input_filters_are_assembled() -> None:
    assert [part.reference for part in design.parts() if part.dnp] == []
    assembled = {part.reference for part in design.parts() if part.assembled}
    assert {"R13", "C11", "R14", "R16", "C12", "R17", "R18", "C14"} <= assembled


def test_every_assembled_part_has_a_part_number() -> None:
    assert [part.reference for part in design.parts() if part.assembled and not part.lcsc] == []


def test_the_values_of_the_switch_gate_the_bus_and_the_sensor_parts() -> None:
    values = {part.reference: part.value for part in design.parts()}
    assert {reference: values[reference] for reference in _EXPECTED_VALUES} == _EXPECTED_VALUES


@pytest.mark.parametrize(("top", "bottom", "raw_net", "sense_net"), _DIVIDERS)
def test_each_sense_divider_has_two_equal_resistors(top: str, bottom: str, raw_net: str, sense_net: str) -> None:
    values = {part.reference: part.value for part in design.parts()}
    assert values[top] == values[bottom]
    pin_nets = design.net_of_pin()
    assert [pin_nets[pin] for pin in (f"{top}.1", f"{top}.2", f"{bottom}.1", f"{bottom}.2")] == [
        raw_net, sense_net, sense_net, "GND",
    ]


def test_the_charger_test_point_is_not_on_the_raw_input() -> None:
    assert design.net_of_pin()["TP1.1"] == "USB_SENSE"


def test_the_pads_the_jig_identifies_the_board_by_keep_their_nets() -> None:
    pin_nets = design.net_of_pin()
    assert {number: pin_nets[f"TP{number}.1"] for number in _JIG_IDENTIFICATION_NETS} == _JIG_IDENTIFICATION_NETS


def test_the_gate_capacitors_have_a_ratio_of_ten() -> None:
    values = {part.reference: part.value for part in design.parts()}
    assert _farads(values["C10"]) / _farads(values["C5"]) == pytest.approx(10.0)


def test_the_wire_holes_are_the_drivers_holes_on_their_nets() -> None:
    pin_nets = design.net_of_pin()
    assert [pin_nets[f"J4.{number}"] for number in range(1, 9)] == [net for _, net, _ in _WIRE_HOLES]
    centers = driver_parts.link_pad_centers()
    assert [center.x for center in centers] == pytest.approx([x_position for x_position, _, _ in _WIRE_HOLES])
    mine = next(item for item in placement.placements() if item.reference == "J4")
    theirs = next(item for item in driver_placement.placements() if item.reference == "J4")
    assert (mine.x, mine.y, mine.rotation, mine.side) == (theirs.x, theirs.y, theirs.rotation, theirs.side)


def test_the_pogo_pads_are_at_the_drivers_place_with_updi_ground_and_supply() -> None:
    pin_nets = design.net_of_pin()
    assert [pin_nets[f"J5.{number}"] for number in (1, 2, 3)] == ["UPDI", "GND", "+3V3"]
    mine = next(item for item in placement.placements() if item.reference == "J5")
    theirs = next(item for item in driver_placement.placements() if item.reference == "J5")
    assert (mine.x, mine.y, mine.rotation, mine.side) == (theirs.x, theirs.y, theirs.rotation, theirs.side)


def test_the_test_points_are_at_the_drivers_places() -> None:
    points = testpoints.test_points()
    theirs = driver_testpoints.test_points()
    assert [(point.reference, point.x, point.y) for point in points] == [
        (theirs[number - 1].reference, theirs[number - 1].x, theirs[number - 1].y) for number in _TEST_POINT_SIGNALS
    ]
    assert [point.net for point in points] == list(_TEST_POINT_SIGNALS.values())
    assert len(points) == 12 and len(theirs) == 29
    placed = {item.reference: item for item in placement.placements()}
    assert all(placed[point.reference].side == base_models.BoardSide.BACK for point in points)


def test_every_pogo_pin_of_the_jig_has_a_pad_or_a_bare_place() -> None:
    pads = [point.reference for point in testpoints.test_points()] + [f"J5.{number}" for number in (1, 2, 3)]
    bare = [point.reference for point in testpoints.bare_places()]
    assert bare == [f"TP{number}" for number in _BARE_PIN_NUMBERS]
    assert sorted(pin.contact for pin in jig_design.pogo_contacts()) == sorted(pads + bare)
    assert not set(bare) & {part.reference for part in design.parts()}


def test_the_stored_routes_keep_clear_of_the_bare_pin_places() -> None:
    """Without KiCad: only the ground pour, or nothing, lies on the back under a pin that presses on solder mask."""
    stored = routes.load_current()
    reach = constants.CONTROLLER_BOARD_BARE_PIN_RADIUS - constants.PCB_GEOMETRY_TOLERANCE
    for place in testpoints.bare_places():
        center = shapely.geometry.Point(place.x, place.y)
        for track in stored.tracks:
            if track.layer == models.Layer.BACK_COPPER and track.net != "GND":
                line = shapely.geometry.LineString([(track.start.x, track.start.y), (track.end.x, track.end.y)])
                assert line.distance(center) - track.width / 2 >= reach, (place.reference, track.net)
        for via in stored.vias:
            distance = center.distance(shapely.geometry.Point(via.position.x, via.position.y))
            assert distance - via.diameter / 2 >= reach, (place.reference, via.net)


def test_the_router_is_told_about_the_bare_pin_places() -> None:
    request = router_input.router_request()
    for place in testpoints.bare_places():
        outline = mounting.keepout_outline(
            base_models.BoardPoint(x=place.x, y=place.y), constants.CONTROLLER_BOARD_BARE_PIN_RADIUS)
        here = [keepout for keepout in request.keepouts if keepout.outline == outline]
        assert [(keepout.no_tracks, keepout.no_vias, keepout.exempt_nets) for keepout in here] == [
            (True, False, ["GND"]), (False, True, [])]
        assert all(not keepout.forbids_pour("GND") for keepout in here)


def test_the_bare_pin_check_reports_copper_under_a_pin(dump: models.BoardDump) -> None:
    assert checks.check_bare_pin_places(dump) == []
    place = testpoints.bare_places()[0]
    spot = base_models.BoardPoint(x=place.x + 1.0, y=place.y)

    changed = dump.model_copy(deep=True)
    changed.vias.append(changed.vias[0].model_copy(update={"position": spot, "net": "GND"}))
    assert any("a via of GND" in problem for problem in checks.check_bare_pin_places(changed))
    changed = dump.model_copy(deep=True)
    track = next(item for item in changed.tracks if item.layer == models.Layer.BACK_COPPER)
    changed.tracks.append(track.model_copy(update={"start": spot, "end": spot, "net": "SDA"}))
    assert any("back track of SDA" in problem for problem in checks.check_bare_pin_places(changed))
    changed = _moved(dump, "TP9", place.x - 45.4)
    pad = next(item for item in changed.footprints if item.reference == "TP9").pads[0]
    pad.position.y = place.y
    assert any("pad TP9" in problem for problem in checks.check_bare_pin_places(changed))


def test_the_only_pin_headers_are_j2_and_j3() -> None:
    headers = [part.reference for part in design.parts() if "PinHeader" in part.footprint or "PinSocket" in part.footprint]
    assert headers == ["J2", "J3"]


def test_the_programming_header_is_at_the_drivers_holes_and_fitted_by_hand() -> None:
    mine = next(item for item in placement.placements() if item.reference == "J3")
    theirs = next(item for item in driver_placement.placements() if item.reference == "J3")
    assert (mine.x, mine.y, mine.side) == (theirs.x, theirs.y, theirs.side)
    holes = [(name, center.x, center.y) for name, center, _ in _through_hole_pads() if name.startswith("J3.")]
    assert holes == [
        (f"J3.{number}", pytest.approx(x_position), pytest.approx(35.0))
        for number, x_position in enumerate((35.0, 37.54, 40.08), start=1)
    ]
    part = next(part for part in design.parts() if part.reference == "J3")
    assert not part.assembled
    # The pins point past the top edge.
    assert _courtyards()["J3"].bounds[3] > constants.DRIVER_BOARD_HEIGHT


def test_the_programming_headers_pocket_takes_its_joints() -> None:
    pocket = controller_tray.program_header_relief()
    face = compartment.compartment_wall_span().start
    assert (pocket.x_span.start, pocket.x_span.end) == pytest.approx((face, face + 1.0))
    assert (pocket.y_span.start, pocket.y_span.end) == pytest.approx((-10.38, -2.3))
    assert (pocket.z_span.start, pocket.z_span.end) == pytest.approx((38.6, 41.6))
    assert pocket.x_span.end - constants.DRIVER_BOARD_BACK_X >= constants.CHAIN_JOINT_LENGTH
    assert compartment.compartment_wall_span().end - pocket.x_span.end == pytest.approx(0.6)


def test_the_supply_is_checked_above_its_design_current() -> None:
    assert constants.CONTROLLER_BOARD_SUPPLY_DESIGN_CURRENT == pytest.approx(1.5)
    assert constants.CONTROLLER_BOARD_SUPPLY_CURRENT == pytest.approx(1.2 * constants.CONTROLLER_BOARD_SUPPLY_DESIGN_CURRENT)
    limits = (
        constants.CONTROLLER_BOARD_INPUT_LIMIT_MILLIOHM,
        max(constants.CONTROLLER_BOARD_RAIL_LIMITS_MILLIOHM.values()),
        constants.CONTROLLER_BOARD_GROUND_LIMIT_MILLIOHM,
    )
    drop = sum(limits) / 1000 * constants.CONTROLLER_BOARD_SUPPLY_CURRENT
    assert drop <= constants.CONTROLLER_BOARD_COPPER_DROP_LIMIT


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
    drilled = {name.split(".")[0] for name, _, _ in _through_hole_pads()}
    sides = {
        item.reference: list(base_models.BoardSide) if item.reference in drilled else [item.side]
        for item in placement.placements()
    }
    assert checks.overlaps_by_side(courtyards, sides) == []


def test_no_part_is_under_a_screw_head() -> None:
    for hole in driver_layout.mount_holes():
        center = shapely.geometry.Point(hole.center.x, hole.center.y)
        for reference, courtyard in _courtyards().items():
            assert courtyard.distance(center) >= mounting.head_clearance(), reference


def test_through_hole_joints_are_over_the_openings_of_the_compartment_wall() -> None:
    pads = _through_hole_pads()
    assert len(pads) == 6 + 3 + 8
    assert [name for name, center, size in pads if not checks.joint_has_room(center, size, size)] == []


def test_the_silkscreen_names_the_programming_header_and_the_holes() -> None:
    texts = silkscreen.texts()
    front = [text for text in texts if text.layer == models.Layer.FRONT_SILK]
    back = [text for text in texts if text.layer == models.Layer.BACK_SILK]
    header = [text for text in front if 33.0 <= text.position.x + 0.1 <= 41.0 and 30.0 < text.position.y < 35.0]
    assert [(text.text, text.position.x) for text in header] == [
        ("UPDI", pytest.approx(35.0)), ("GND", pytest.approx(37.54)), ("3V3", pytest.approx(40.08))
    ]
    assert "J3 PROGRAM" in {text.text for text in front}
    for side in (front, back):
        names = [text for text in side if text.position.y == pytest.approx(3.0)]
        assert [(text.text, text.position.x) for text in names] == [
            (name, pytest.approx(x_position)) for x_position, _, name in _WIRE_HOLES
        ]
        assert all(text.rotation == 90.0 for text in names)
    assert all(text.mirrored for text in back)
    pad = testpoints.test_points()[0]
    assert [text.text for text in back if text.position.y == pytest.approx(pad.y) and text.position.x < pad.x] == ["USB"]
    assert {"BACK - FACES TRAY", "UPDI", "3V3", "USB", "BAT", "TX", "VIN", "VOUT", "B1", "LDR"} <= {text.text for text in back}


def test_no_text_or_note_names_a_removed_connector() -> None:
    printed = " ".join(text.text for text in silkscreen.texts())
    assert not any(word in printed for word in ("J4", "DECK", "SLOTS"))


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
        return [item.model_copy(update={"x": item.x + 0.5}) if item.reference == "R9" else item for item in original()]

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
        "test_points.csv",
        "jig_pinout.md",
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
    header_limits = {result.path.sinks[0]: result.path.limit_milliohm for result in results}
    assert (header_limits["J2.2"], header_limits["J2.5"]) == (8.5, 4.0)
    assert checks.check_supply_resistance(results) == []
    assert 0.0 < checks.supply_drop(results) <= constants.CONTROLLER_BOARD_COPPER_DROP_LIMIT
    long_way = [result.model_copy(update={"milliohm": result.milliohm * 4}) for result in results]
    assert any("drops" in problem for problem in checks.check_supply_resistance(long_way))
    cut = dump.model_copy(update={"zones": [zone for zone in dump.zones if zone.net != "VBUS"]})
    assert checks.check_supply_resistance(supply.measure(cut))


def test_the_checks_report_moved_parts(dump: models.BoardDump) -> None:
    assert any("J2 pad" in problem for problem in checks.check_header(_moved(dump, "J2", -0.5)))
    assert any("J4 pad" in problem for problem in checks.check_wire_holes(_moved(dump, "J4", 0.5)))
    assert any("TP9" in problem for problem in checks.check_jig_contacts(_moved(dump, "TP9", 0.5)))
    assert any("J4.1" in problem for problem in checks.check_through_hole_joints(_moved(dump, "J4", -10.0)))
    assert any("J4" in problem for problem in checks.check_nothing_past_left_edge(_moved(dump, "J4", -23.0)))
    assert any("J3 pad" in problem for problem in checks.check_program_header(_moved(dump, "J3", 0.5)))
    assert any("top edge" in problem for problem in checks.check_program_header(_moved(dump, "J3", 0.0, -8.0)))
    assert any("J3.1" in problem for problem in checks.check_through_hole_joints(_moved(dump, "J3", 0.0, -8.0)))


@pytest.mark.parametrize("reference", ["C1", "C9", "D1", "Q1", "Q2", "U1", "U2"])
def test_the_orientation_check_reports_a_turned_part(dump: models.BoardDump, reference: str) -> None:
    assert checks.check_part_orientation(dump) == []
    changed = dump.model_copy(deep=True)
    footprint = next(item for item in changed.footprints if item.reference == reference)
    for pad in footprint.pads:
        pad.position.x = 2 * footprint.position.x - pad.position.x
        pad.position.y = 2 * footprint.position.y - pad.position.y
    assert any(problem.startswith(f"{reference} is turned") for problem in checks.check_part_orientation(changed))


def test_the_pin_header_check_reports_a_second_header(dump: models.BoardDump) -> None:
    changed = dump.model_copy(deep=True)
    holes = next(item for item in changed.footprints if item.reference == "J4")
    holes.lib_id = "lit_card_tray:PinHeader_1x08_P2.54mm_Horizontal"
    assert any("J4" in problem for problem in checks.check_only_pin_header(changed))


def test_the_jig_table_has_one_row_per_pogo_pin(dump: models.BoardDump) -> None:
    table = jig_map.rows(dump)
    assert [row.pin for row in table] == [f"P{number}" for number in range(1, 33)]
    assert [row.contact for row in table if row.pin not in {f"P{number}" for number in _BARE_PIN_NUMBERS}] == [
        pin.contact for pin in jig_design.pogo_contacts() if pin.reference not in
        {f"P{number}" for number in _BARE_PIN_NUMBERS}
    ]
    pin_nets = design.net_of_pin()
    bare = {f"P{number}" for number in _BARE_PIN_NUMBERS}
    assert {row.pin for row in table if row.contact == "no contact (solder mask)"} == bare
    for row in table:
        if row.pin in bare:
            assert row.net == "-"
        else:
            assert row.net == pin_nets[row.contact if "." in row.contact else f"{row.contact}.1"]
    for row in table:
        position = geometry.dut_point(row.board_x, row.board_y)
        assert (row.jig_x, row.jig_y) == pytest.approx((position.x, position.y)), row.pin
    by_pin = {row.pin: row for row in table}
    assert by_pin["P1"].circuit == "GP2 through R3 1k"
    assert by_pin["P4"].ratio is None
    assert by_pin["P10"].ratio == pytest.approx(0.5)
    assert by_pin["P18"].ratio == pytest.approx(100 / 490)
    assert by_pin["P32"].circuit.startswith("mux A channel 1")


def test_the_generated_jig_files_match_the_board(controller: pathlib.Path, dump: models.BoardDump) -> None:
    assert (controller / jig_map.PINOUT_NAME).read_text(encoding="utf-8") == jig_map.pinout_markdown(dump)
    lines = (controller / contact_table.CONTACT_TABLE_NAME).read_text(encoding="utf-8").splitlines()
    assert lines[0] == ",".join(contact_table.HEADER)
    assert len(lines) == 1 + len(contact_table.rows(dump))
    assert len(contact_table.surface_rows(dump)) == jig_design.POGO_COUNT - len(_BARE_PIN_NUMBERS)


def test_the_notes_state_the_supply_current(dump: models.BoardDump) -> None:
    text = notes.fabrication_notes(dump)
    assert "1.5 A continuous" in text
    assert "FULL SLOTS" not in text and "jumper" not in text
    assert "J3 (right-angle 1x3 pin header" in text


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
