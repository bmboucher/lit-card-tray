"""
Tests of the driver board. The netlist and the placement constraints are written out here by hand, not
imported from the generator. Tests that need KiCad are skipped when it is not installed.
"""

import itertools
import json
import math
import pathlib
import re
import shutil
import xml.etree.ElementTree as element_tree

import pytest
import shapely.geometry
import shapely.ops

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.layout import driver as driver_layout
from lit_card_tray.pcb import catalog, copper, kicad, library, marks, models, mounting, pipeline, sexpr, verification
from lit_card_tray.pcb.driver_board import board, build, checks, contact_table, design, fixed_tracks, junctions, parts, placement, router_input, routes, rules, silkscreen, supply, testpoints
from lit_card_tray.pcb.driver_board import models as driver_models
from lit_card_tray.pcb.router import models as router_models
from lit_card_tray.pcb.schematic import symbols

_NetNodes = dict[str, frozenset[str]]
_TOLERANCE: float = 1e-3
_FAB_LINE_TOLERANCE: float = 0.1
"""The bounds of a fabrication drawing include half the width of its lines."""
_UNCONNECTED = re.compile(r"^unconnected-\(")
_BODYLESS_FRONT_REFERENCES = {"J3", "R3", "R4", "H1", "H2", "H3", "H4"}
"""Front-side parts that are not populated (bare holes, or do-not-populate) and so have no body height."""
_HOLES = ((3.5, 3.5), (58.9, 3.5), (3.5, 36.5), (58.9, 36.5))
"""Board positions of the mounting holes (specification section 9)."""
_J4_NETS = ("L0", "P0", "L1", "P1", "L2", "P2", "L3", "P3")
"""Nets of the J4 pads 1 to 8, which lie at increasing board x."""
_MODEL_PATH = re.compile(r'\(model "([^"]+)"')
_MODEL_DIR_VARIABLE = "${KICAD10_3DMODEL_DIR}"
_BACK_UPDI_TEXT = "3V3 GND UPDI"
_BACK_REFERENCES = {"J4", "J5", "SJ1", "SJ2", "SJ3", "SJ4", *(f"TP{number}" for number in range(1, 30))}
"""The parts on the back: the link holes, the programming pads, the solder jumpers and the 29 test points."""
_TEST_POINTS = (
    # reference, net, x, y, back label (None where the address row names the pad), label style
    ("TP1", "PF3", 55.4, 28.0, "PF3", "left"),
    ("TP2", "PF4", 55.4, 31.5, "PF4", "left"),
    ("TP3", "VBUS", 12.6, 26.9, "5V", "right"),
    ("TP4", "GND", 12.6, 29.5, "GND", "right"),
    ("TP5", "SDA", 12.6, 24.3, "SDA", "right"),
    ("TP6", "SCL", 12.6, 21.7, "SCL", "right"),
    ("TP7", "STATUS", 44.6, 37.2, "STATUS", "below_rotated"),
    ("TP8", "NSLEEP", 21.05, 12.6, "NSLEEP", "above"),
    ("TP9", "NFAULT", 45.4, 12.6, "NFAULT", "above"),
    ("TP10", "VM", 31.05, 12.6, "VM", "above"),
    ("TP11", "ADDR0", 48.4, 22.0, None, ""),
    ("TP12", "ADDR1", 48.4, 25.0, None, ""),
    ("TP13", "ADDR2", 48.4, 28.0, None, ""),
    ("TP14", "VINT_U4", 14.3, 12.6, "VINT", "below_rotated"),
    ("TP15", "VCP_U4", 16.9, 12.6, "VCP", "below_rotated"),
    ("TP16", "VINT_U5", 25.2, 12.6, "VINT", "below_rotated"),
    ("TP17", "VCP_U5", 27.8, 12.6, "VCP", "below_rotated"),
    ("TP18", "VINT_U3", 37.1, 12.6, "VINT", "below_rotated"),
    ("TP19", "VCP_U3", 39.7, 12.6, "VCP", "below_rotated"),
    ("TP20", "VINT_U2", 51.1, 12.6, "VINT", "below_rotated"),
    ("TP21", "VCP_U2", 53.7, 12.6, "VCP", "below_rotated"),
    ("TP22", "L0", 10.9, 9.2, "L0", "below"),
    ("TP23", "P0", 19.3, 9.2, "P0", "below"),
    ("TP24", "L1", 22.8, 9.2, "L1", "below"),
    ("TP25", "P1", 30.2, 9.2, "P1", "below"),
    ("TP26", "L2", 34.7, 9.2, "L2", "below"),
    ("TP27", "P2", 42.6, 9.2, "P2", "below"),
    ("TP28", "L3", 48.2, 9.2, "L3", "below"),
    ("TP29", "P3", 57.0, 9.2, "P3", "below"),
)
"""The expected test points, written out independently of the module: the reference, net, centre as seen from the front (TP10 moved to x 31.05 from the first plan) and the back silkscreen label with its style."""
_POGO_NAMES = ("UPDI", "GND", "3V3")
_CHAIN_NETS = ("GND", "VBUS", "SDA", "SCL", "VBUS", "GND")
"""Nets of pins 1 to 6 of both chain connectors."""
_CHAIN_Y = (29.35, 26.81, 24.27, 21.73, 19.19, 16.65)
"""Board y of pins 1 to 6 of both chain connectors."""
_CHAIN_ROWS = {"J1": 6.25, "J2": 58.75}
"""Board x of the rows of holes of the socket (J1) and the pin header (J2)."""
_EXPECTED_FIXED_TRACKS: tuple[tuple[str, tuple[float, float], tuple[float, float]], ...] = (
    ("+3V3", (35.3625, 23.5), (37.125, 23.5)),
    ("+3V3", (37.125, 23.5), (37.5, 23.125)),
    ("GND", (35.3625, 24.3), (37.125, 24.3)),
    ("GND", (37.125, 24.3), (37.5, 24.675)),
    ("+3V3", (31.6, 29.6625), (31.6, 31.925)),
    ("+3V3", (31.6, 31.925), (31.975, 32.3)),
    ("GND", (30.8, 29.6625), (30.8, 31.925)),
    ("GND", (30.8, 31.925), (30.425, 32.3)),
)
"""The fixed decoupling tracks of U1, written out as (net, start, end)."""
_MAX_DECOUPLING_DISTANCE = 2.5
_PATH_TOLERANCE = 1e-3
_FRONT_STRIP_SPANS = ((1.5, 5.1), (59.9, 60.9))
"""The x spans of the two front strips that keep tracks and vias out between the pads of J1 and J2 and the edge strips: from the
1.5 mm edge keep-out to the first pad's edge less its 0.3 mm pour clearance (pad centre 6.25 and 58.75, pad size 1.7)."""
_CHAIN_PAD_RADIUS = 0.85
"""Radius of the round pads of J1 and J2 (size 1.7)."""
_POUR_GAP = 0.3
"""Gap between a pad and the pour around it (the thermal gap)."""
_RING_SEGMENTS = 32
"""Segments per quarter circle of the synthetic pour holes."""

# The intended netlist, as (net, pins) with pins written ``reference.pin``.
_DRIVERS = ("U2", "U3", "U4", "U5")
_LINES = (
    # line, driver, OUT1 pin, J4 pin, IN1 pin, MCU pin of IN1, IN2 pin, MCU pin of IN2
    ("L0", "U4", "2", "1", "16", "30", "15", "31"),
    ("P0", "U4", "7", "2", "9", "1", "10", "32"),
    ("L1", "U5", "2", "3", "16", "2", "15", "3"),
    ("P1", "U5", "7", "4", "9", "5", "10", "4"),
    ("L2", "U3", "2", "5", "16", "10", "15", "11"),
    ("P2", "U3", "7", "6", "9", "13", "10", "12"),
    ("L3", "U2", "2", "7", "16", "14", "15", "15"),
    ("P3", "U2", "7", "8", "9", "17", "10", "16"),
)
_NO_CONNECTS = {"U1.26", *(f"{driver}.{pin}" for driver in _DRIVERS for pin in ("4", "5"))}


def _expected_nets() -> _NetNodes:
    nets: dict[str, set[str]] = {}
    for line, driver, out_pin, link_pin, in1, mcu1, in2, mcu2 in _LINES:
        nets[line] = {f"{driver}.{out_pin}", f"J4.{link_pin}", f"TP{21 + int(link_pin)}.1"}
        nets[f"{line}_H"] = {f"{driver}.{in1}", f"U1.{mcu1}"}
        nets[f"{line}_L"] = {f"{driver}.{in2}", f"U1.{mcu2}"}
    nets["GND"] = {
        "J1.1", "J2.1", "J1.6", "J2.6", "U1.19", "U1.29", "U6.1", "D2.1", "SJ1.2", "SJ2.2", "SJ3.2", "J3.2", "J5.2", "TP4.1",
        *(f"{driver}.{pin}" for driver in _DRIVERS for pin in ("3", "6", "13", "17")),
        *(f"C{number}.2" for number in range(1, 16)),
    }
    nets["VBUS"] = {"J1.2", "J2.2", "J1.5", "J2.5", "C1.1", "D1.2", "SJ4.1", "U6.3", "C4.1", "TP3.1"}
    nets["VM"] = {
        "D1.1", "SJ4.2", "C2.1", "C3.1",
        *(f"{driver}.12" for driver in _DRIVERS),
        *(f"C{number}.1" for number in (8, 9, 10, 11, 16, 17, 18, 19)),
        "TP10.1",
    }
    nets["+3V3"] = {"U6.2", "C5.1", "U1.28", "U1.18", "C6.1", "C7.1", "R2.1", "R3.1", "R4.1", "J3.3", "J5.3"}
    nets["SDA"] = {"J1.3", "J2.3", "U1.8", "R3.2", "TP5.1"}
    nets["SCL"] = {"J1.4", "J2.4", "U1.9", "R4.2", "TP6.1"}
    nets["NSLEEP"] = {"U1.6", "TP8.1", *(f"{driver}.1" for driver in _DRIVERS)}
    nets["NFAULT"] = {"U1.7", "R2.2", "TP9.1", *(f"{driver}.8" for driver in _DRIVERS)}
    nets["UPDI"] = {"U1.27", "J3.1", "J5.1"}
    nets["ADDR0"] = {"U1.20", "SJ1.1", "TP11.1"}
    nets["ADDR1"] = {"U1.21", "SJ2.1", "TP12.1"}
    nets["ADDR2"] = {"U1.22", "SJ3.1", "TP13.1"}
    nets["PF3"] = {"U1.23", "TP1.1"}
    nets["PF4"] = {"U1.24", "TP2.1"}
    nets["STATUS"] = {"U1.25", "R1.1", "TP7.1"}
    nets["STATUS_LED"] = {"R1.2", "D2.2"}
    for driver, vint_cap, pump_cap, vint_point, pump_point in (
        ("U2", "C12", "C16", "TP20", "TP21"),
        ("U3", "C13", "C17", "TP18", "TP19"),
        ("U4", "C14", "C18", "TP14", "TP15"),
        ("U5", "C15", "C19", "TP16", "TP17"),
    ):
        nets[f"VINT_{driver}"] = {f"{driver}.14", f"{vint_cap}.1", f"{vint_point}.1"}
        nets[f"VCP_{driver}"] = {f"{driver}.11", f"{pump_cap}.2", f"{pump_point}.1"}
    return {name: frozenset(pins) for name, pins in nets.items()}


###### FIXTURES AND READERS ######


class _Driver:
    def __init__(self, root: pathlib.Path) -> None:
        self.root = root
        self.library_root = root / "pcb" / "lib"
        self.directory = root / "pcb" / design.BOARD_NAME
        self.schematic = self.directory / f"{design.BOARD_NAME}.kicad_sch"
        self.board = self.directory / f"{design.BOARD_NAME}.kicad_pcb"
        self.dump: models.BoardDump = build.inspect_board(self.board)
        self.stored = routes.load_current()


@pytest.fixture(scope="module")
def driver(tmp_path_factory: pytest.TempPathFactory) -> _Driver:
    """Run the complete driver board build once for this module."""
    if not kicad.is_available():
        pytest.skip("KiCad is not installed")
    root = tmp_path_factory.mktemp("driver_build")
    build.build(root)
    return _Driver(root)


def _schematic_nets(schematic: pathlib.Path, scratch: pathlib.Path) -> _NetNodes:
    xml_path = scratch / "check_netlist.xml"
    kicad.run_cli(["sch", "export", "netlist", "--format", "kicadxml", "--output", str(xml_path), str(schematic)])
    nets: dict[str, frozenset[str]] = {}
    for net in element_tree.parse(xml_path).getroot().iterfind("./nets/net"):
        nets[net.get("name", "")] = frozenset(f"{node.get('ref')}.{node.get('pin')}" for node in net.iterfind("node"))
    return nets


def _graphic_layer(node: sexpr.SExpr) -> str | None:
    """Layer of a footprint graphic (an ``fp_*`` item), or None for any other item."""
    if not isinstance(node, list) or not node or not isinstance(node[0], str) or not node[0].startswith("fp_"):
        return None
    layer = sexpr.child(node, "layer")
    return sexpr.atom(layer, 1) if layer is not None else None


def _reference(footprint: list[sexpr.SExpr]) -> str:
    for prop in sexpr.children(footprint, "property"):
        if sexpr.atom(prop, 1) == "Reference":
            return sexpr.atom(prop, 2)
    raise AssertionError("footprint without reference")


def _board_nets(pcb: pathlib.Path) -> _NetNodes:
    root = sexpr.parse_file(pcb)
    nets: dict[str, set[str]] = {}
    for footprint in sexpr.children(root, "footprint"):
        reference = _reference(footprint)
        for pad in sexpr.children(footprint, "pad"):
            net = sexpr.child(pad, "net")
            if net is not None and sexpr.atom(pad, 1):
                nets.setdefault(sexpr.atom(net, 1), set()).add(f"{reference}.{sexpr.atom(pad, 1)}")
    return {name: frozenset(pins) for name, pins in nets.items()}


def _assert_matches_design(nets: _NetNodes) -> None:
    expected = _expected_nets()
    named = {name: pins for name, pins in nets.items() if not _UNCONNECTED.match(name) and not name.startswith("Net-")}
    assert named == expected
    unconnected = {next(iter(pins)) for name, pins in nets.items() if _UNCONNECTED.match(name)}
    assert unconnected == _NO_CONNECTS
    assert all(len(pins) == 1 for name, pins in nets.items() if _UNCONNECTED.match(name))


###### A. NETLIST AND LIBRARY ######


def test_schematic_netlist_matches_the_design(driver: _Driver, tmp_path: pathlib.Path) -> None:
    _assert_matches_design(_schematic_nets(driver.schematic, tmp_path))


def test_board_pad_nets_match_the_design(driver: _Driver) -> None:
    _assert_matches_design(_board_nets(driver.board))


def test_generator_netlist_matches_the_design() -> None:
    generated = {name: frozenset(pins) for name, pins in design.nets().items()}
    assert generated == _expected_nets()
    assert set(design.no_connects()) == _NO_CONNECTS


# The intended pin names; alternatives are spelling variants of one function.
_PIN_NAMES: dict[str, dict[str, tuple[str, ...]]] = {
    "ATmega4808-A": {
        "1": ("PA3",), "2": ("PA4",), "3": ("PA5",), "4": ("PA6",), "5": ("PA7",), "6": ("PC0",), "7": ("PC1",),
        "8": ("PC2",), "9": ("PC3",), "10": ("PD0",), "11": ("PD1",), "12": ("PD2",), "13": ("PD3",),
        "14": ("PD4",), "15": ("PD5",), "16": ("PD6",), "17": ("PD7",), "18": ("AVDD",), "19": ("GND",),
        "20": ("PF0",), "21": ("PF1",), "22": ("PF2",), "23": ("PF3",), "24": ("PF4",), "25": ("PF5",),
        "26": ("PF6",), "27": ("UPDI",), "28": ("VDD",), "29": ("GND",), "30": ("PA0",), "31": ("PA1",),
        "32": ("PA2",),
    },
    "DRV8833PWP": {
        "1": ("SLEEP", "NSLEEP"), "2": ("AOUT1",), "3": ("AISEN",), "4": ("AOUT2",), "5": ("BOUT2",),
        "6": ("BISEN",), "7": ("BOUT1",), "8": ("FAULT", "NFAULT"), "9": ("BIN1",), "10": ("BIN2",),
        "11": ("VCP",), "12": ("VM",), "13": ("GND",), "14": ("VINT",), "15": ("AIN2",), "16": ("AIN1",),
        "17": ("GND", "PAD"),
    },
    "XC6206PxxxMR": {"1": ("GND", "VSS"), "2": ("VO", "VOUT"), "3": ("VI", "VIN")},
}


def test_symbol_pin_names_match_the_design(driver: _Driver) -> None:
    for symbol, expected in _PIN_NAMES.items():
        pins = {pin.number: pin.name for pin in symbols.pins(library.library_symbol_text(driver.library_root, symbol))}
        assert set(pins) == set(expected), symbol
        for number, accepted in expected.items():
            parts = re.sub(r"[~{}]", "", pins[number]).split("/")
            assert any(part in accepted for part in parts), f"{symbol} pin {number} is {pins[number]!r}"


def test_every_footprint_has_a_pad_for_every_symbol_pin(driver: _Driver) -> None:
    catalogue = catalog.load_catalog(design.BOARD_NAME)
    for part in design.parts():
        if not part.footprint_library and part.footprint not in {design.LINK_HOLES_FOOTPRINT, design.POGO_PADS_FOOTPRINT}:
            continue
        pads = {pad.name for pad in catalogue.find(f"{constants.PCB_LIBRARY_NAME}:{part.footprint}").pads}
        pin_numbers = {
            pin.number
            for pin in symbols.pins(library.library_symbol_text(driver.library_root, part.symbol))
            if pin.number
        }
        assert pin_numbers <= pads, f"{part.reference}: pins without pad {sorted(pin_numbers - pads)}"


def test_catalog_is_current(driver: _Driver) -> None:
    stored = catalog.load_catalog(design.BOARD_NAME)
    fresh = catalog.describe_footprints(driver.library_root, parts.footprint_ids())
    assert stored.model_dump() == fresh.model_dump()


###### B. CHECKS RUN BY THE BUILD ######


def test_erc_is_clean(driver: _Driver, tmp_path: pathlib.Path) -> None:
    report = verification.run_erc(driver.schematic, tmp_path / "erc.json")
    assert report.total == 0


def test_drc_only_reports_unconnected_items_of_an_unrouted_board(driver: _Driver, tmp_path: pathlib.Path) -> None:
    report = verification.run_drc(driver.board, tmp_path / "drc.json")
    assert not report.violations
    assert not report.parity
    if driver.stored.complete:
        assert not report.unconnected


def test_stored_routes_are_current() -> None:
    assert routes.load_current().input_hash == routes.input_hash()


def _hash_with_catalog(monkeypatch: pytest.MonkeyPatch, changed: models.FootprintCatalog) -> str:
    def load_changed(_board_name: str) -> models.FootprintCatalog:
        return changed

    monkeypatch.setattr(catalog, "load_catalog", load_changed)
    return routes.input_hash()


def test_the_route_hash_covers_the_link_pad_positions(monkeypatch: pytest.MonkeyPatch) -> None:
    """Moving a J4 hole in the footprint catalog (where the layout's pad positions arrive) changes the hash."""
    before = routes.input_hash()
    changed = catalog.load_catalog(design.BOARD_NAME)
    pad = changed.find(f"{constants.PCB_LIBRARY_NAME}:{design.LINK_HOLES_FOOTPRINT}").pads[0]
    pad.position = pad.position.model_copy(update={"x": pad.position.x + 0.1})
    assert _hash_with_catalog(monkeypatch, changed) != before


def test_the_route_hash_covers_the_footprint_pad_geometry(monkeypatch: pytest.MonkeyPatch) -> None:
    """Changing the size of a pad of a library footprint changes the hash."""
    before = routes.input_hash()
    changed = catalog.load_catalog(design.BOARD_NAME)
    pad = changed.footprints[0].pads[0]
    pad.size = pad.size.model_copy(update={"x": pad.size.x + 0.1})
    assert _hash_with_catalog(monkeypatch, changed) != before


def test_the_route_hash_ignores_what_the_router_does_not_read(monkeypatch: pytest.MonkeyPatch) -> None:
    """A change of a fabrication-layer box of a footprint does not force a new routing."""
    before = routes.input_hash()
    changed = catalog.load_catalog(design.BOARD_NAME)
    first = changed.footprints[0]
    assert first.fabrication is not None
    first.fabrication = first.fabrication.model_copy(update={"max_x": first.fabrication.max_x + 1.0})
    assert _hash_with_catalog(monkeypatch, changed) == before


def test_the_route_hash_covers_the_router_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """A pour setting of the router request and a private setting of the request builder both change the hash."""
    before = routes.input_hash()
    monkeypatch.setattr(constants, "DRIVER_POUR_THERMAL_GAP", constants.DRIVER_POUR_THERMAL_GAP + 0.1)
    assert routes.input_hash() != before
    monkeypatch.undo()
    assert routes.input_hash() == before
    monkeypatch.setattr(router_input, "_TRUNK_BACK_WEIGHT", getattr(router_input, "_TRUNK_BACK_WEIGHT") + 1)
    assert routes.input_hash() != before


def test_a_stale_route_hash_is_rejected(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    stale = routes.unrouted().model_copy(update={"input_hash": "0" * constants.DRIVER_ROUTE_HASH_LENGTH})
    path = tmp_path / "routes.json"
    path.write_text(stale.model_dump_json(), encoding="utf-8")
    monkeypatch.setattr(routes, "ROUTES_PATH", path)
    with pytest.raises(routes.StaleRoutesError, match="--reroute"):
        routes.load_current()


def test_geometry_checks_pass(driver: _Driver) -> None:
    assert checks.run_all(driver.dump, driver.stored, supply.measure(driver.dump)) == []


def test_build_is_deterministic(driver: _Driver, tmp_path: pathlib.Path) -> None:
    second = tmp_path / "second"
    build.build(second)
    for name in (f"{design.BOARD_NAME}.kicad_pcb", f"{design.BOARD_NAME}.kicad_sch", "placement.json", "netlist.txt"):
        assert (second / "pcb" / design.BOARD_NAME / name).read_bytes() == (driver.directory / name).read_bytes(), name


###### C. PLACEMENT CONSTRAINTS ######


def _footprint(driver: _Driver, reference: str) -> models.FootprintDump:
    return next(item for item in driver.dump.footprints if item.reference == reference)


def test_outline_and_stackup(driver: _Driver) -> None:
    outline = driver.dump.outline
    assert outline is not None
    assert outline.max_x - outline.min_x == pytest.approx(62.4 + 0.1, abs=_TOLERANCE)
    assert outline.max_y - outline.min_y == pytest.approx(40.0 + 0.1, abs=_TOLERANCE)
    assert driver.dump.thickness == pytest.approx(1.6)


def test_side_edge_keepout(driver: _Driver) -> None:
    """Nothing but the chain connectors lies within 1.5 mm of a side edge."""
    for item in driver.dump.footprints:
        if item.reference in _CHAIN_ROWS:
            continue
        for box in (item.courtyard, item.fabrication, item.silkscreen):
            if box is not None:
                assert box.min_x >= 1.5 - _TOLERANCE and box.max_x <= 60.9 + _TOLERANCE, item.reference
        for pad in item.pads:
            assert pad.position.x - pad.size.x / 2 >= 1.5 - _TOLERANCE, item.reference
            assert pad.position.x + pad.size.x / 2 <= 60.9 + _TOLERANCE, item.reference


def test_link_strip_holds_only_the_link_pads(driver: _Driver) -> None:
    for item in driver.dump.footprints:
        if item.reference == "J4" or item.reference.startswith("H"):
            continue
        for box in (item.courtyard, item.fabrication):
            if box is not None:
                assert box.min_y >= 4.5 - _TOLERANCE, item.reference
    back_pour = next(zone for zone in driver.dump.zones if zone.layers == [models.Layer.BACK_COPPER] and not zone.is_keepout)
    front_pour = next(zone for zone in driver.dump.zones if zone.layers == [models.Layer.FRONT_COPPER] and not zone.is_keepout)
    assert back_pour.bounds.min_y == pytest.approx(4.5, abs=_TOLERANCE)
    assert front_pour.bounds.min_y == pytest.approx(0.3, abs=_TOLERANCE)
    assert checks.check_link_strip(driver.dump) == []


def test_the_link_strip_check_flags_a_back_pour_a_via_and_a_foreign_track(driver: _Driver) -> None:
    """Non-vacuity: the back pour reaching down, a via and a non-link track in the strip are reported; the front pour is not."""
    dump = driver.dump.model_copy(deep=True)
    back_pour = next(zone for zone in dump.zones if zone.layers == [models.Layer.BACK_COPPER] and not zone.is_keepout)
    back_pour.bounds.min_y = 0.3
    assert any("reaches y" in problem for problem in checks.check_link_strip(dump))
    dump.vias.append(models.ViaDump(net="GND", position=base_models.BoardPoint(x=10.0, y=3.0), drill=0.3, diameter=0.6, front_tented=True, back_tented=True))
    dump.tracks.append(models.TrackDump(net="VM", layer=models.Layer.FRONT_COPPER, start=base_models.BoardPoint(x=10.0, y=3.0), end=base_models.BoardPoint(x=12.0, y=3.0), width=0.25))
    problems = checks.check_link_strip(dump)
    assert any("via" in problem for problem in problems) and any("enters the LED link strip" in problem for problem in problems)


def test_connector_positions(driver: _Driver) -> None:
    for reference, row_x in _CHAIN_ROWS.items():
        footprint = _footprint(driver, reference)
        assert footprint.side == base_models.BoardSide.FRONT and footprint.rotation == 0
        assert sorted(pad.name for pad in footprint.pads) == ["1", "2", "3", "4", "5", "6"]
        for pad in footprint.pads:
            number = int(pad.name)
            assert pad.position.x == pytest.approx(row_x, abs=_TOLERANCE)
            assert pad.position.y == pytest.approx(_CHAIN_Y[number - 1], abs=_TOLERANCE)
            assert pad.net == _CHAIN_NETS[number - 1]


def test_connectors_are_hand_fitted_and_not_in_the_bom_or_placement(driver: _Driver) -> None:
    for reference in _CHAIN_ROWS:
        footprint = _footprint(driver, reference)
        assert footprint.exclude_from_bom and footprint.exclude_from_pos_files
    bom = (driver.directory / pipeline.BOM_NAME).read_text(encoding="utf-8")
    cpl = (driver.directory / pipeline.CPL_NAME).read_text(encoding="utf-8")
    assert not re.search(r"\bJ[12]\b", bom) and not re.search(r"^J[12],", cpl, re.MULTILINE)


def test_connector_bodies_reach_past_the_edges_as_the_stock_footprints_do(driver: _Driver) -> None:
    socket = _footprint(driver, "J1")
    header = _footprint(driver, "J2")
    assert socket.fabrication is not None and header.fabrication is not None
    assert socket.fabrication.min_x == pytest.approx(6.25 - 10.03, abs=_FAB_LINE_TOLERANCE)
    assert header.fabrication.min_x == pytest.approx(58.75 - 0.37, abs=_FAB_LINE_TOLERANCE)
    assert header.fabrication.max_x == pytest.approx(58.75 + 10.04, abs=_FAB_LINE_TOLERANCE)


def test_the_chain_connector_check_flags_a_wrong_pad_position(driver: _Driver) -> None:
    dump = driver.dump.model_copy(deep=True)
    pad = next(pad for pad in next(item for item in dump.footprints if item.reference == "J2").pads if pad.name == "3")
    pad.position = pad.position.model_copy(update={"y": pad.position.y + 0.2})
    problems = checks.check_connectors(dump)
    assert any("J2 pad 3" in problem for problem in problems)
    assert any("pad 3 of J1 and J2" in problem for problem in problems)


def test_the_chain_connector_check_flags_swapped_nets(driver: _Driver) -> None:
    dump = driver.dump.model_copy(deep=True)
    pads = {pad.name: pad for pad in next(item for item in dump.footprints if item.reference == "J1").pads}
    pads["3"].net, pads["4"].net = pads["4"].net, pads["3"].net
    problems = checks.check_connectors(dump)
    assert any("J1 pad 3 is on net 'SCL'" in problem for problem in problems)
    assert any("J1 pad 4 is on net 'SDA'" in problem for problem in problems)


def test_the_chain_connector_check_flags_the_wrong_side_and_rotation(driver: _Driver) -> None:
    dump = driver.dump.model_copy(deep=True)
    footprint = next(item for item in dump.footprints if item.reference == "J1")
    footprint.side = base_models.BoardSide.BACK
    footprint.rotation = 90.0
    problems = checks.check_connectors(dump)
    assert "J1 is not on the front" in problems and "J1 is rotated by 90.0" in problems


def test_the_chain_connector_check_flags_swapped_footprints(driver: _Driver) -> None:
    dump = driver.dump.model_copy(deep=True)
    socket = next(item for item in dump.footprints if item.reference == "J1")
    header = next(item for item in dump.footprints if item.reference == "J2")
    socket.lib_id, header.lib_id = header.lib_id, socket.lib_id
    problems = checks.check_connectors(dump)
    assert any("J1 uses PinHeader_1x06_P2.54mm_Horizontal" in problem for problem in problems)
    assert any("J2 uses PinSocket_1x06_P2.54mm_Horizontal" in problem for problem in problems)


def test_the_chain_connector_check_flags_a_wrong_drill_and_pad_size(driver: _Driver) -> None:
    dump = driver.dump.model_copy(deep=True)
    pads = {pad.name: pad for pad in next(item for item in dump.footprints if item.reference == "J1").pads}
    pads["2"].drill = 0.8
    pads["3"].size = pads["3"].size.model_copy(update={"x": 2.2})
    problems = checks.check_connectors(dump)
    assert any("J1 pad 2 has drill 0.8" in problem for problem in problems)
    assert any("J1 pad 3 is 2.200 x 1.700" in problem for problem in problems)


def test_the_chain_footprints_carry_no_silkscreen_of_their_own(driver: _Driver) -> None:
    for reference in _CHAIN_ROWS:
        assert _footprint(driver, reference).silkscreen is None
    dump = driver.dump.model_copy(deep=True)
    footprint = next(item for item in dump.footprints if item.reference == "J2")
    footprint.silkscreen = models.BoundingBox(min_x=60.0, min_y=15.0, max_x=65.0, max_y=31.0)
    assert "J2 has silkscreen graphics of its own" in checks.check_connectors(dump)


def test_the_library_copies_of_the_chain_footprints_differ_from_the_stock_ones_only_by_their_silkscreen(driver: _Driver) -> None:
    for name, stock_library in (
        (design.CHAIN_SOCKET_FOOTPRINT, "Connector_PinSocket_2.54mm"),
        (design.CHAIN_HEADER_FOOTPRINT, "Connector_PinHeader_2.54mm"),
    ):
        stock = sexpr.parse_file(kicad.share_dir() / "footprints" / f"{stock_library}.pretty" / f"{name}{library.FOOTPRINT_FILE_SUFFIX}")
        copy = sexpr.parse_file(library.footprint_library_dir(driver.library_root) / f"{name}{library.FOOTPRINT_FILE_SUFFIX}")
        removed = [item for item in stock if item not in copy]
        assert [item for item in copy if item not in stock] == [], name
        assert removed and all(_graphic_layer(item) == "F.SilkS" for item in removed), name
        assert not [item for item in copy if _graphic_layer(item) == "F.SilkS"], name
        for tag in ("pad", "model", "attr", "property"):
            assert sexpr.children(copy, tag) == sexpr.children(stock, tag), (name, tag)
        kept_layers = {"F.CrtYd", "F.Fab"}
        assert [item for item in stock if _graphic_layer(item) in kept_layers] == [item for item in copy if _graphic_layer(item) in kept_layers], name


def test_the_rows_of_holes_are_marked_with_the_part_to_fit(driver: _Driver) -> None:
    labels = {item.text: item for item in driver.dump.texts if item.layer == models.Layer.FRONT_SILK}
    assert silkscreen.SOCKET_LABEL == "J1 SOCKET" and silkscreen.HEADER_LABEL == "J2 PIN HEADER"
    assert checks.check_connector_labels(driver.dump) == []
    socket = labels["J1 SOCKET"].bounds
    header = labels["J2 PIN HEADER"].bounds
    assert socket.max_x < _CHAIN_ROWS["J1"] + 5.0 and header.min_x > _CHAIN_ROWS["J2"] - 15.0
    dump = driver.dump.model_copy(deep=True)
    body = next(item for item in dump.footprints if item.reference == "J1").fabrication
    assert body is not None
    text = next(item for item in dump.texts if item.text == "J1 SOCKET")
    text.bounds = body
    assert "text 'J1 SOCKET' is under the body of J1" in checks.check_connector_labels(dump)
    dump.texts = [item for item in dump.texts if item.text != "J2 PIN HEADER"]
    assert any("J2 PIN HEADER" in problem for problem in checks.check_connector_labels(dump))


def _moved(dump: models.BoardDump, text: str, dx: float, dy: float) -> models.BoardDump:
    """A copy of the dump with the front silkscreen text ``text`` moved by (dx, dy)."""
    moved = dump.model_copy(deep=True)
    item = next(item for item in moved.texts if item.text == text and item.layer == models.Layer.FRONT_SILK)
    item.bounds = models.BoundingBox(
        min_x=item.bounds.min_x + dx, min_y=item.bounds.min_y + dy, max_x=item.bounds.max_x + dx, max_y=item.bounds.max_y + dy
    )
    return moved


def test_a_label_beside_the_other_connector_or_far_away_is_flagged(driver: _Driver) -> None:
    assert checks.check_connector_labels(driver.dump) == []
    for text, dx, dy in (("J1 SOCKET", 40.0, 17.0), ("J2 PIN HEADER", -40.0, 0.0)):
        dump = _moved(driver.dump, text, dx, dy)
        assert any(f"text {text!r} is not beside" in problem for problem in checks.check_connector_labels(dump)), text
        assert any(f"text {text!r} is not beside" in problem for problem in checks.run_all(dump, driver.stored, supply.measure(dump))), text


def _dump_with_via_at(dump: models.BoardDump, x_position: float, y_position: float) -> models.BoardDump:
    changed = dump.model_copy(deep=True)
    changed.vias.append(changed.vias[0].model_copy(update={"position": base_models.BoardPoint(x=x_position, y=y_position)}))
    return changed


def test_a_via_under_a_pin_name_or_a_part_label_is_flagged(driver: _Driver) -> None:
    assert checks.check_vias_clear_of_labels(driver.dump) == []
    for text in ("SDA", "J1 SOCKET", "J2 PIN HEADER"):
        item = next(
            item
            for item in driver.dump.texts
            if item.text == text and item.layer == models.Layer.FRONT_SILK and (text != "SDA" or item.bounds.min_x > _CHAIN_ROWS["J2"] - 10.0)
        )
        bounds = item.bounds
        dump = _dump_with_via_at(driver.dump, (bounds.min_x + bounds.max_x) / 2, (bounds.min_y + bounds.max_y) / 2)
        assert any(f"under the text {text!r}" in problem for problem in checks.check_vias_clear_of_labels(dump)), text
        assert any(f"under the text {text!r}" in problem for problem in checks.run_all(dump, driver.stored, supply.measure(dump))), text


def test_a_part_under_a_connector_body_is_flagged(driver: _Driver) -> None:
    assert checks.check_connector_bodies(driver.dump) == []
    dump = driver.dump.model_copy(deep=True)
    connector = next(item for item in dump.footprints if item.reference == "J1")
    assert connector.courtyard is not None
    capacitor = next(item for item in dump.footprints if item.reference == "C5")
    assert capacitor.courtyard is not None and capacitor.fabrication is not None
    shift = connector.courtyard.min_x - capacitor.courtyard.min_x
    capacitor.courtyard = capacitor.courtyard.model_copy(update={"min_x": capacitor.courtyard.min_x + shift, "max_x": capacitor.courtyard.max_x + shift, "min_y": connector.courtyard.min_y + 1.0, "max_y": connector.courtyard.min_y + 2.0})
    assert "C5 is under or against the body of J1" in checks.check_connector_bodies(dump)


def test_the_edge_keepout_exempts_only_the_connector_parts(driver: _Driver) -> None:
    assert checks.check_edge_keepout(driver.dump) == []
    dump = driver.dump.model_copy(deep=True)
    dump.vias.append(dump.vias[0].model_copy(update={"position": base_models.BoardPoint(x=1.0, y=20.0)}))
    assert any("via" in problem for problem in checks.check_edge_keepout(dump))
    dump = driver.dump.model_copy(deep=True)
    capacitor = next(item for item in dump.footprints if item.reference == "C5")
    assert capacitor.pads
    capacitor.pads[0].position = capacitor.pads[0].position.model_copy(update={"x": 1.0})
    assert any("C5.1" in problem for problem in checks.check_edge_keepout(dump))


def test_the_chain_pin_names_are_printed_beside_both_connectors(driver: _Driver) -> None:
    """J1's names are right of its row and J2's left of its row, except the name of J2 pin 6, which is centred on the row
    beyond the end of the pins."""
    names = ("GND", "5V", "SDA", "SCL", "5V", "GND")
    for reference, row_x, beside, expected in (("J1", 6.25, 1, names), ("J2", 58.75, -1, names[:-1])):
        texts = sorted(
            (item for item in driver.dump.texts if item.layer == models.Layer.FRONT_SILK and item.text in names and 0 < ((item.bounds.min_x + item.bounds.max_x) / 2 - row_x) * beside < 6.0),
            key=lambda item: -(item.bounds.min_y + item.bounds.max_y),
        )
        assert [item.text for item in texts][: len(expected)] == list(expected), reference
    moved = [
        item
        for item in driver.dump.texts
        if item.layer == models.Layer.FRONT_SILK and item.text == names[-1] and abs((item.bounds.min_x + item.bounds.max_x) / 2 - 58.75) < 0.1
    ]
    assert len(moved) == 1
    assert (moved[0].bounds.min_y + moved[0].bounds.max_y) / 2 == pytest.approx(14.6, abs=0.3)


def test_link_holes_are_on_the_back_where_the_design_puts_them(driver: _Driver) -> None:
    footprint = _footprint(driver, "J4")
    assert footprint.side == base_models.BoardSide.BACK
    for number, pad in enumerate(sorted(footprint.pads, key=lambda item: int(item.name)), start=1):
        assert pad.position.x == pytest.approx(22.31 + (number - 1) * 2.54, abs=_TOLERANCE)
        assert pad.position.y == pytest.approx(1.55, abs=_TOLERANCE)
        assert pad.position.y - pad.size.y / 2 == pytest.approx(0.7, abs=_TOLERANCE)
        assert pad.position.y + pad.size.y / 2 == pytest.approx(2.4, abs=_TOLERANCE)
        assert pad.size.x == pytest.approx(1.7) and pad.size.y == pytest.approx(1.7)
        assert pad.kind == models.PadKind.THROUGH_HOLE and pad.drill == pytest.approx(1.0)
        assert pad.net == _J4_NETS[number - 1]
        assert set(pad.layers) == {models.Layer.FRONT_COPPER, models.Layer.BACK_COPPER, models.Layer.FRONT_MASK, models.Layer.BACK_MASK}


def test_link_holes_agree_with_the_layout(driver: _Driver) -> None:
    """Each J4 pad is at the board x and carries the net that ``layout.driver.link_pads()`` gives."""
    from lit_card_tray.layout import driver as driver_layout

    pads = {pad.name: pad for pad in _footprint(driver, "J4").pads}
    expected = driver_layout.link_pads()
    assert [link.net for link in expected] == list(_J4_NETS)
    for number, link in enumerate(expected, start=1):
        assert pads[str(number)].position.x == pytest.approx(link.board_x, abs=_TOLERANCE)
        assert pads[str(number)].net == link.net


def test_link_holes_in_the_catalog_equal_the_layout_to_the_nanometre(driver: _Driver) -> None:
    """KiCad truncates a coordinate to the nanometre, so the generated footprint must hold rounded offsets: the J4 pads of
    the catalog (read back from the footprint file) lie exactly where the layout puts them."""
    footprint = catalog.load_catalog(design.BOARD_NAME).find(f"{constants.PCB_LIBRARY_NAME}:{design.LINK_HOLES_FOOTPRINT}")
    origin_x = constants.DRIVER_BOARD_WIDTH / 2
    for pad, link in zip(sorted(footprint.pads, key=lambda item: int(item.name)), driver_layout.link_pads(), strict=True):
        assert origin_x + pad.position.x == pytest.approx(link.board_x, abs=1e-9)


def test_mounting_holes(driver: _Driver) -> None:
    """Four board-only non-plated 2.6 holes at the specified positions, each with keep-outs of 2.5 (front) and 1.8 (back)."""
    holes = sorted((item for item in driver.dump.footprints if item.reference.startswith("H")), key=lambda item: item.reference)
    assert [(round(item.position.x, 3), round(item.position.y, 3)) for item in holes] == sorted(_HOLES, key=lambda point: (point[1], point[0]))
    for item in holes:
        assert item.board_only and item.exclude_from_bom and item.exclude_from_pos_files
        assert item.pads[0].kind == models.PadKind.NON_PLATED_HOLE
        assert item.pads[0].size.x == pytest.approx(2.6)
    keepouts = [zone for zone in driver.dump.zones if zone.is_keepout]
    assert len(keepouts) == 8
    for zone in keepouts:
        radius = (zone.bounds.max_x - zone.bounds.min_x) / 2
        expected = 2.5 if zone.layers == [models.Layer.FRONT_COPPER] else 1.8
        assert expected - _TOLERANCE <= radius <= expected + 0.05


def test_hole_keepouts_forbid_pours_tracks_and_vias(driver: _Driver) -> None:
    """Every hole keep-out of the board forbids all three; non-vacuity: a keep-out that allows pours is reported."""
    holes = driver_layout.mount_holes()
    keepouts = [zone for zone in driver.dump.zones if zone.is_keepout]
    assert len(keepouts) == 8 and all(zone.no_tracks and zone.no_vias and zone.no_pour for zone in keepouts)
    assert mounting.check_holes(driver.dump, holes) == []
    for flag in ("no_pour", "no_tracks", "no_vias"):
        dump = driver.dump.model_copy(deep=True)
        setattr(next(zone for zone in dump.zones if zone.is_keepout), flag, False)
        assert len(mounting.check_holes(dump, holes)) == 1, flag


def test_no_copper_in_the_screw_head_areas(driver: _Driver) -> None:
    """Pads, tracks, vias and the filled pours stay out of the hole keep-outs, text off the holes."""
    holes = driver_layout.mount_holes()
    assert mounting.check_copper_clear(driver.dump, holes) == []
    assert mounting.check_fill_clear(driver.dump, holes) == []
    assert mounting.check_text_clear(driver.dump, holes) == []


def test_pour_fill_is_dumped_and_checked(driver: _Driver) -> None:
    """Both pours have filled polygons in the dump, none reaches a hole; non-vacuity: a fill over a hole is reported."""
    holes = driver_layout.mount_holes()
    pours = [zone for zone in driver.dump.zones if not zone.is_keepout]
    assert len(pours) == 2 and all(zone.fill for zone in pours)
    dump = driver.dump.model_copy(deep=True)
    centre = holes[0].center
    square = [
        base_models.BoardPoint(x=centre.x + dx, y=centre.y + dy) for dx, dy in ((-3.0, -3.0), (3.0, -3.0), (3.0, 3.0), (-3.0, 3.0))
    ]
    front_pour = next(zone for zone in dump.zones if zone.layers == [models.Layer.FRONT_COPPER] and not zone.is_keepout)
    front_pour.fill.append(models.FillPolygon(layer=models.Layer.FRONT_COPPER, outline=square, holes=[]))
    assert len(mounting.check_fill_clear(dump, holes)) == 1
    # Each layer's fill is tested against its own face only: a back fill 2.0 from the centre is outside the 1.8 back
    # keep-out (though inside the 2.5 front keep-out), a front fill at the same place is not.
    ring = [base_models.BoardPoint(x=centre.x + dx, y=centre.y + dy) for dx, dy in ((2.0, -0.5), (3.0, -0.5), (3.0, 0.5), (2.0, 0.5))]
    for layer, expected in ((models.Layer.BACK_COPPER, 0), (models.Layer.FRONT_COPPER, 1)):
        probe = driver.dump.model_copy(deep=True)
        pour = next(zone for zone in probe.zones if zone.layers == [layer] and not zone.is_keepout)
        pour.fill = [models.FillPolygon(layer=layer, outline=ring, holes=[])]
        assert len(mounting.check_fill_clear(probe, holes)) == expected, layer


def test_parts_clear_of_the_screw_heads(driver: _Driver) -> None:
    """The heads sit on the component side; no part is within the head disc plus the margin. Non-vacuity: a part body on a
    hole is reported."""
    holes = driver_layout.mount_holes()
    assert mounting.check_parts_clear_of_heads(driver.dump, holes, base_models.BoardSide.FRONT) == []
    dump = driver.dump.model_copy(deep=True)
    centre = holes[0].center
    part = next(item for item in dump.footprints if item.reference == "U1")
    part.fabrication = models.BoundingBox(min_x=centre.x + 1.0, min_y=centre.y - 1.0, max_x=centre.x + 5.0, max_y=centre.y + 1.0)
    assert any("U1" in problem for problem in mounting.check_parts_clear_of_heads(dump, holes, base_models.BoardSide.FRONT))


def test_schematic_title_block_carries_the_revision(driver: _Driver) -> None:
    """The title block of the schematic and the silkscreen name the revision of ``design.BOARD_REVISION``."""
    assert design.BOARD_REVISION == "B"
    assert f'(rev "{design.BOARD_REVISION}")' in driver.schematic.read_text(encoding="utf-8")
    assert (models.Layer.FRONT_SILK, f"rev {design.BOARD_REVISION}") in {(item.layer, item.text) for item in driver.dump.texts}
    first_line = (driver.directory / pipeline.NOTES_NAME).read_text(encoding="utf-8").splitlines()[0]
    assert first_line.endswith(f"revision {design.BOARD_REVISION}")


def test_drc_reports_copper_in_a_hole_keepout(driver: _Driver, tmp_path: pathlib.Path) -> None:
    """Non-vacuity: a front-layer track 1.8 from a hole centre is a keep-out violation (the keep-out is 2.5)."""
    track = models.TrackSpec(
        net="GND",
        layer=models.Layer.FRONT_COPPER,
        start=base_models.BoardPoint(x=5.3, y=3.0),
        end=base_models.BoardPoint(x=5.3, y=4.0),
        width=0.4,
    )
    report = _scratch_with_tracks(driver, tmp_path, [track])
    assert any(item.type == "items_not_allowed" for item in report.violations), report


def test_link_pads_clear_the_hole_keepouts(driver: _Driver) -> None:
    """The J4 pads stay outside the 1.8 mm back keep-out of the holes."""
    j4 = _footprint(driver, "J4")
    for pad in j4.pads:
        for hole_x, hole_y in _HOLES:
            nearest_x = min(max(hole_x, pad.position.x - pad.size.x / 2), pad.position.x + pad.size.x / 2)
            nearest_y = min(max(hole_y, pad.position.y - pad.size.y / 2), pad.position.y + pad.size.y / 2)
            assert ((nearest_x - hole_x) ** 2 + (nearest_y - hole_y) ** 2) ** 0.5 >= 1.8


def test_back_side_holds_only_bodyless_parts(driver: _Driver) -> None:
    back = {item.reference for item in driver.dump.footprints if item.side == base_models.BoardSide.BACK}
    assert back == _BACK_REFERENCES
    assert set(checks.BACK_SIDE_REFERENCES) == _BACK_REFERENCES


def test_front_parts_are_within_the_height_limit() -> None:
    packages = {part.footprint for part in design.parts() if part.reference not in _BACK_REFERENCES}
    assert packages <= set(design.BODY_HEIGHTS)
    assert max(height for name in packages if (height := design.BODY_HEIGHTS[name]) is not None) <= constants.DRIVER_FRONT_HEIGHT_LIMIT


def test_placement_file_has_heights_and_boxes(driver: _Driver) -> None:
    data = json.loads((driver.directory / pipeline.PLACEMENT_NAME).read_text(encoding="utf-8"))
    assert data["board_length"] == 62.4 and data["board_width"] == 40.0
    for item in data["parts"]:
        assert item["fabrication"] is not None, item["reference"]
        if item["side"] == "front" and item["reference"] not in _BODYLESS_FRONT_REFERENCES:
            assert item["body_height"] is not None, item["reference"]
            assert item["body_height"] <= constants.DRIVER_FRONT_HEIGHT_LIMIT
        else:
            assert item["body_height"] is None, item["reference"]


def test_courtyards_do_not_overlap_front_or_back(driver: _Driver) -> None:
    assert checks.check_courtyards(driver.dump) == []


def test_silkscreen_is_legible(driver: _Driver) -> None:
    texts = [item for item in driver.dump.texts if item.layer in (models.Layer.FRONT_SILK, models.Layer.BACK_SILK)]
    assert texts
    assert all(item.height >= 1.0 - _TOLERANCE and item.thickness >= 0.15 - _TOLERANCE for item in texts)
    assert all(item.bounds.min_x >= 1.5 and item.bounds.max_x <= 60.9 for item in texts)


###### D. ROUTING AND NET CLASSES ######


def test_net_classes_and_widths() -> None:
    assert rules.class_of("GND") == "Power" and rules.track_width("GND") == pytest.approx(0.4)
    assert rules.class_of("VM") == "Power" and rules.class_of("+3V3") == "Power" and rules.class_of("VBUS") == "Power"
    assert rules.track_width("VBUS") == pytest.approx(0.4)
    for net in ("P0", "P3", "L0", "L3"):
        assert rules.class_of(net) == "Drive" and rules.track_width(net) == pytest.approx(0.3)
    assert rules.class_of("SDA") == "Default" and rules.track_width("SDA") == pytest.approx(0.25)


def test_project_file_carries_the_classes_and_patterns(driver: _Driver) -> None:
    project = json.loads((driver.directory / f"{design.BOARD_NAME}.kicad_pro").read_text(encoding="utf-8"))
    classes = {item["name"]: item for item in project["net_settings"]["classes"]}
    assert classes["Power"]["track_width"] == pytest.approx(0.4)
    assert classes["Drive"]["track_width"] == pytest.approx(0.3)
    assert classes["Default"]["clearance"] == pytest.approx(0.15)
    assert all(item["wire_width"] > 0 for item in classes.values())
    patterns = {item["pattern"]: item["netclass"] for item in project["net_settings"]["netclass_patterns"]}
    assert patterns["GND"] == "Power" and patterns["L2"] == "Drive"


def _scratch_with_tracks(driver: _Driver, scratch: pathlib.Path, tracks: list[models.TrackSpec]) -> models.RuleReport:
    project_dir = scratch / "project" / design.BOARD_NAME
    shutil.copytree(driver.directory, project_dir, ignore=shutil.ignore_patterns("gerbers", "renders", "*.step", "*.stl"))
    shutil.copytree(driver.library_root, scratch / "project" / "lib")
    stored = driver.stored.model_copy(update={"tracks": [*driver.stored.tracks, *tracks]})
    spec = build.make_board_spec(
        project_dir.parent / "lib", project_dir / f"{design.BOARD_NAME}.kicad_sch", project_dir / "x.kicad_pcb", stored
    )
    spec.pcb_path = str(project_dir / f"{design.BOARD_NAME}.kicad_pcb")
    build.write_board(spec)
    return verification.run_drc(pathlib.Path(spec.pcb_path), project_dir / "drc_negative.json")


def _track(net: str, layer: models.Layer, y_position: float, width: float) -> models.TrackSpec:
    return models.TrackSpec(
        net=net,
        layer=layer,
        start=base_models.BoardPoint(x=3.0, y=y_position),
        end=base_models.BoardPoint(x=8.0, y=y_position),
        width=width,
    )


def test_class_track_width_rule_is_enforced(driver: _Driver, tmp_path: pathlib.Path) -> None:
    """A track on a Power net narrower than the class width is reported; one of the class width is not."""
    narrow = _scratch_with_tracks(driver, tmp_path / "narrow", [_track("+3V3", models.Layer.BACK_COPPER, 12.0, 0.25)])
    assert any("Track width Power" in item.description or item.type == "track_width" for item in narrow.violations)
    wide = _scratch_with_tracks(driver, tmp_path / "wide", [_track("+3V3", models.Layer.BACK_COPPER, 12.0, 0.4)])
    assert not [item for item in wide.violations if item.type == "track_width"]


def test_class_clearance_is_enforced(driver: _Driver, tmp_path: pathlib.Path) -> None:
    """Two tracks of different nets 0.1 mm apart (class clearance 0.15) are reported."""
    close = _scratch_with_tracks(
        driver,
        tmp_path / "close",
        [
            _track("L0", models.Layer.FRONT_COPPER, 12.0, 0.3),
            _track("L1", models.Layer.FRONT_COPPER, 12.4, 0.3),
        ],
    )
    assert any(item.type == "clearance" for item in close.violations)


def test_each_layer_has_one_pour_on_its_net(driver: _Driver) -> None:
    """Ground and 5 V each have a filled pour, on different layers; non-vacuity: a pour on the wrong net is reported."""
    pours = {zone.layers[0]: zone for zone in driver.dump.zones if not zone.is_keepout}
    assert {layer: zone.net for layer, zone in pours.items()} == rules.POUR_NETS
    assert sorted(rules.POUR_NETS.values()) == ["GND", "VBUS"]
    assert all(zone.filled for zone in pours.values())
    assert checks.check_pours(driver.dump) == []
    wrong = driver.dump.model_copy(deep=True)
    next(zone for zone in wrong.zones if not zone.is_keepout).net = "VM"
    assert len(checks.check_pours(wrong)) == 1


def test_the_chain_supply_pads_share_one_pour_piece_on_each_layer(driver: _Driver) -> None:
    """The four 5 V pads of J1 and J2 lie on one front fill polygon and the four ground pads on one back fill polygon."""
    assert checks.check_chain_supply_pour_pieces(driver.dump) == []


def test_the_chain_supply_check_flags_a_pad_cut_off_from_the_pour_piece(driver: _Driver) -> None:
    """Non-vacuity: with the fill polygon that touches J2 pin 2 removed, the front 5 V pads no longer share a piece."""
    dump = driver.dump.model_copy(deep=True)
    j2 = next(item for item in dump.footprints if item.reference == "J2")
    pad = copper.pad_outline(next(item for item in j2.pads if item.name == "2"))
    for zone in dump.zones:
        if zone.net == "VBUS" and not zone.is_keepout:
            zone.fill = [fill for fill in zone.fill if copper.fill_polygon(fill).distance(pad) > 1e-3]
    problems = checks.check_chain_supply_pour_pieces(dump)
    assert len(problems) == 1
    assert "VBUS" in problems[0]
    assert "F.Cu" in problems[0]
    assert any("pour piece" in problem for problem in checks.run_all(dump, driver.stored, supply.measure(dump)))


def _fill_of(shape: shapely.geometry.Polygon) -> models.FillPolygon:
    """A front pour fill polygon of the given shapely polygon."""
    return models.FillPolygon(
        layer=models.Layer.FRONT_COPPER,
        outline=[base_models.BoardPoint(x=x, y=y) for x, y in list(shape.exterior.coords)[:-1]],
        holes=[[base_models.BoardPoint(x=x, y=y) for x, y in list(ring.coords)[:-1]] for ring in shape.interiors],
    )


def _chain_pad_centres(dump: models.BoardDump, labels: tuple[str, ...]) -> dict[str, shapely.geometry.Point]:
    """Centres of the named chain connector pads."""
    centres: dict[str, shapely.geometry.Point] = {}
    for label in labels:
        reference, pad_name = label.split(".")
        footprint = next(item for item in dump.footprints if item.reference == reference)
        pad = next(item for item in footprint.pads if item.name == pad_name)
        centres[label] = shapely.geometry.Point(pad.position.x, pad.position.y)
    return centres


def _with_front_fill(dump: models.BoardDump, polygons: list[shapely.geometry.Polygon]) -> models.BoardDump:
    """A copy of the dump whose front 5 V pour is filled with exactly the given polygons."""
    result = dump.model_copy(deep=True)
    zone = next(item for item in result.zones if item.net == "VBUS" and not item.is_keepout)
    zone.fill = [_fill_of(polygon) for polygon in polygons]
    return result


def test_a_pour_ring_around_a_round_pad_without_spokes_does_not_touch_it(driver: _Driver) -> None:
    """One front piece with a round hole of pad radius plus the thermal gap around each 5 V pad of J1 and J2 and no spoke
    does not touch the pads (the corner of the pad's bounding box would reach it); the same piece with holes of exactly the
    pad radius touches all four."""
    centres = _chain_pad_centres(driver.dump, checks.SUPPLY_POUR_PADS[models.Layer.FRONT_COPPER])
    assert len(centres) == 4
    board_piece = shapely.geometry.box(constants.CHAIN_SOCKET_ROW_X - 2.0, 18.0, constants.CHAIN_HEADER_ROW_X + 2.0, 28.0)

    def piece_with_holes(hole_radius: float) -> shapely.geometry.Polygon:
        holes = [centre.buffer(hole_radius, quad_segs=_RING_SEGMENTS) for centre in centres.values()]
        return shapely.difference(board_piece, shapely.union_all(holes))  # pyright: ignore[reportReturnType]

    ringed = _with_front_fill(driver.dump, [piece_with_holes(_CHAIN_PAD_RADIUS + _POUR_GAP)])
    problems = checks.check_chain_supply_pour_pieces(ringed)
    assert len(problems) == 1 and "do not touch one pour piece" in problems[0]
    touching = _with_front_fill(driver.dump, [piece_with_holes(_CHAIN_PAD_RADIUS)])
    assert checks.check_chain_supply_pour_pieces(touching) == []


def test_the_pads_of_one_connector_on_different_pour_pieces_fail_the_check(driver: _Driver) -> None:
    """Non-vacuity of the 'one and the same piece' rule: the fill is cut so that J2 pin 2 and J2 pin 5 lie on different
    pieces while every 5 V pad still touches some piece, and the check fails; one piece over all four passes."""
    centres = _chain_pad_centres(driver.dump, checks.SUPPLY_POUR_PADS[models.Layer.FRONT_COPPER])
    margin = 1.2
    left, right = constants.CHAIN_SOCKET_ROW_X, constants.CHAIN_HEADER_ROW_X
    upper = centres["J1.2"].y + margin
    lower = centres["J1.5"].y - margin
    first_piece = shapely.union_all(
        [
            shapely.geometry.box(left - margin, lower, left + margin, upper),
            shapely.geometry.box(left - margin, centres["J1.2"].y - margin, right + margin, upper),
        ]
    )
    second_piece = shapely.geometry.box(right - margin, centres["J2.5"].y - margin, right + margin, centres["J2.5"].y + margin)
    cut = _with_front_fill(driver.dump, [first_piece, second_piece])  # pyright: ignore[reportArgumentType]
    problems = checks.check_chain_supply_pour_pieces(cut)
    assert len(problems) == 1 and "do not touch one pour piece" in problems[0]
    whole = _with_front_fill(driver.dump, [shapely.geometry.box(left - margin, lower, right + margin, upper)])
    assert checks.check_chain_supply_pour_pieces(whole) == []


def test_a_capacitor_pad_missing_from_a_path_is_reported_not_raised(driver: _Driver) -> None:
    """With the VM pad removed from the VM capacitor of U4, the paths that end there are reported as having no pad."""
    dump = driver.dump.model_copy(deep=True)
    vm_capacitor = design.DECOUPLING["U4"][0]
    footprint = next(item for item in dump.footprints if item.reference == vm_capacitor)
    footprint.pads = [pad for pad in footprint.pads if pad.net != "VM"]
    results = supply.measure(dump)
    problems = checks.check_supply_resistance(results)
    assert len(problems) == 1
    assert problems[0].startswith(f"U4 VM pin to {vm_capacitor}") and "no pad" in problems[0]
    assert "no pad" in supply.report_text(results)


def test_pad_outlines_follow_the_pad_shape() -> None:
    """A circle fills pi r squared of its box, an oval of 2 x 1 a stadium, a rectangle its box, and a rounded rectangle less than its box."""
    position = base_models.BoardPoint(x=10.0, y=20.0)
    size = base_models.BoardPoint(x=2.0, y=1.0)

    def area(shape: models.PadShape, pad_size: base_models.BoardPoint) -> float:
        pad = models.PadDump(name="1", net="", position=position, size=pad_size, layers=[], kind=models.PadKind.SMD, shape=shape)
        outline = copper.pad_outline(pad)
        assert outline.centroid.x == pytest.approx(position.x) and outline.centroid.y == pytest.approx(position.y)
        return outline.area

    round_size = base_models.BoardPoint(x=1.7, y=1.7)
    assert area(models.PadShape.CIRCLE, round_size) == pytest.approx(math.pi * 0.85**2, rel=0.01)
    assert area(models.PadShape.RECT, size) == pytest.approx(2.0)
    assert area(models.PadShape.OVAL, size) == pytest.approx(math.pi * 0.5**2 + 1.0 * 1.0, rel=0.01)
    assert 1.8 < area(models.PadShape.ROUNDRECT, size) < 2.0


def test_every_supply_path_is_within_its_limit(driver: _Driver) -> None:
    """The decoupling loops and the rails of the built board have a resistance within their limits."""
    assert checks.check_supply_resistance(supply.measure(driver.dump)) == []


def test_the_supply_path_table_covers_every_driver_and_capacitor(driver: _Driver) -> None:
    """Each driver has six paths; each capacitor of ``design.DECOUPLING`` ends two of them (a capacitor pad per net)."""
    paths = supply.supply_paths(driver.dump)
    assert len(paths) == 2 + 6 * len(design.DECOUPLING)
    for driver_reference, capacitors in design.DECOUPLING.items():
        driver_paths = [path for path in paths if path.sources[0].startswith(f"{driver_reference}.")]
        assert len(driver_paths) == 6
        for capacitor in capacitors:
            ending = [path for path in driver_paths if all(sink.startswith(f"{capacitor}.") for sink in path.sinks)]
            assert len(ending) == 2
    assert {path.kind for path in paths} == set(driver_models.SupplyPathKind)
    assert set(supply.SUPPLY_LIMITS_MILLIOHM) == set(driver_models.SupplyPathKind)


def test_the_supply_check_reports_the_driver_whose_ground_vias_are_removed(driver: _Driver) -> None:
    """Non-vacuity: without the ground vias around U5 its ground pins no longer reach the capacitors, and only they are reported."""
    dump = driver.dump.model_copy(deep=True)
    center = next(item for item in dump.footprints if item.reference == "U5").position
    dump.vias = [
        via
        for via in dump.vias
        if not (via.net == "GND" and abs(via.position.x - center.x) < 4.0 and abs(via.position.y - center.y) < 6.0)
    ]
    problems = checks.check_supply_resistance(supply.measure(dump))
    assert len(problems) == 2
    assert all(problem.startswith("U5 ground pins to") and "not connected" in problem for problem in problems)
    assert any("supply" in problem or "ground pins" in problem for problem in checks.run_all(dump, driver.stored, supply.measure(dump)))


def test_the_supply_report_lists_every_path(driver: _Driver) -> None:
    """The build wrote the report with one line per path, each with its value and limit."""
    text = (driver.directory / pipeline.REPORT_DIR_NAME / supply.REPORT_NAME).read_text(encoding="utf-8")
    for path in supply.supply_paths(driver.dump):
        line = next(line for line in text.splitlines() if line.startswith(f"{path.description}:"))
        assert f"limit {path.limit_milliohm:.1f} milliohm" in line


def test_the_front_pour_passes_between_the_chain_pads_and_the_edge_strips() -> None:
    """The router keeps tracks and vias out of the strip between each row of pads and the edge strip but allows the pour."""
    strips = [
        item
        for item in router_input.router_request().keepouts
        if item.layers == [models.Layer.FRONT_COPPER] and item.no_tracks and item.no_vias and item.no_pour is False
    ]
    spans = sorted((min(point.x for point in item.outline), max(point.x for point in item.outline)) for item in strips)
    assert spans == [pytest.approx(span) for span in _FRONT_STRIP_SPANS]
    assert all(item.forbids_pour("VBUS") is False for item in strips)


def test_each_driver_has_its_capacitors_at_the_offsets_from_its_x() -> None:
    """The VM, VINT and charge pump capacitors of every driver are at the driver's x plus 0, -2.1 and +2.1 mm."""
    items = {item.reference: item for item in placement.placements()}
    for driver, x_position in zip(constants.DRIVER_BOARD_DRIVER_REFERENCES, constants.DRIVER_BOARD_DRIVER_X, strict=True):
        assert items[driver].x == x_position
        xs = [items[capacitor].x for capacitor in design.DECOUPLING[driver]]
        assert xs == pytest.approx([x_position, x_position - 2.1, x_position + 2.1])


def test_the_name_of_j2_pin_6_is_clear_of_c16_and_the_pad(driver: _Driver) -> None:
    """The moved name "GND" lies beyond the end of the row, outside the courtyard of C16 and clear of the pad of pin 6."""
    name = silkscreen.CHAIN_PIN_NAMES[-1]
    texts = [
        item
        for item in driver.dump.texts
        if item.layer == models.Layer.FRONT_SILK and item.text == name and abs((item.bounds.min_y + item.bounds.max_y) / 2 - 14.6) < 0.5
    ]
    assert len(texts) == 1
    bounds = texts[0].bounds
    courtyard = _footprint(driver, "C16").courtyard
    assert courtyard is not None
    assert bounds.max_x <= courtyard.min_x or bounds.min_x >= courtyard.max_x or bounds.max_y <= courtyard.min_y or bounds.min_y >= courtyard.max_y
    pad = next(item for item in _footprint(driver, "J2").pads if item.name == str(constants.CHAIN_PIN_COUNT))
    assert bounds.max_y <= pad.position.y - pad.size.y / 2 - 0.1


@pytest.mark.parametrize("layer", [models.Layer.FRONT_COPPER, models.Layer.BACK_COPPER])
def test_a_net_depends_on_its_pour(driver: _Driver, tmp_path: pathlib.Path, layer: models.Layer) -> None:
    """Without the pour of a layer the DRC reports unconnected items of that net: the pour carries the net, and the
    clean DRC of the complete board therefore says something about the pour."""
    if not driver.stored.complete:
        pytest.skip("the board is not routed")
    project_dir = tmp_path / "project" / design.BOARD_NAME
    shutil.copytree(driver.directory, project_dir, ignore=shutil.ignore_patterns("gerbers", "renders", "*.step", "*.stl"))
    shutil.copytree(driver.library_root, tmp_path / "project" / "lib")
    spec = build.make_board_spec(
        project_dir.parent / "lib", project_dir / f"{design.BOARD_NAME}.kicad_sch", project_dir / "x.kicad_pcb", driver.stored
    )
    spec.pcb_path = str(project_dir / f"{design.BOARD_NAME}.kicad_pcb")
    spec.zones = [zone for zone in spec.zones if not (zone.net is not None and zone.layers == [layer])]
    build.write_board(spec)
    report_path = project_dir / "drc_no_pour.json"
    assert verification.run_drc(pathlib.Path(spec.pcb_path), report_path).unconnected
    findings = json.loads(report_path.read_text(encoding="utf-8"))["unconnected_items"]
    described = [item["description"] for finding in findings for item in finding["items"]]
    assert described and all(f"[{rules.POUR_NETS[layer]}]" in description for description in described)


def test_unrouted_board_reports_only_unconnected_items(driver: _Driver, tmp_path: pathlib.Path) -> None:
    if driver.stored.complete:
        pytest.skip("the board is routed")
    report = verification.run_drc(driver.board, tmp_path / "drc.json")
    assert report.unconnected
    assert not report.violations and not report.parity


###### E. OUTPUTS ######


def test_frozen_request_is_current() -> None:
    """``tests/data/router/request.json`` equals the router request of the current design."""
    frozen = pathlib.Path(__file__).parent / "data" / "router" / "request.json"
    stored = router_models.RouterRequest.model_validate_json(frozen.read_text(encoding="utf-8"))
    assert stored == router_input.router_request()


def test_netlist_text_lists_every_net_with_its_class(driver: _Driver) -> None:
    lines = (driver.directory / build.NETLIST_NAME).read_text(encoding="utf-8").splitlines()
    by_net = {line.split()[0]: line.split()[1:] for line in lines}
    assert by_net["GND"][0] == "Power" and by_net["L0"][0] == "Drive" and by_net["SDA"][0] == "Default"
    assert set(by_net["L0"][1:]) == {"J4.1", "U4.2", "TP22.1"}
    assert set(by_net["P3"][1:]) == {"J4.8", "U2.7", "TP29.1"}


def test_bom_excludes_do_not_populate_and_back_parts(driver: _Driver) -> None:
    text = (driver.directory / pipeline.BOM_NAME).read_text(encoding="utf-8")
    designators = " ".join(text.split("\n"))
    for reference in ("R3", "R4", "J3", "J4", "J5", "SJ1", "TP1", "TP29"):
        assert not re.search(rf"\b{reference}\b", designators), reference
    cpl = (driver.directory / pipeline.CPL_NAME).read_text(encoding="utf-8")
    assert "R3" not in cpl.replace("R3x", "") or not re.search(r"^R[34],", cpl, re.MULTILINE)


def test_silkscreen_says_rev_b_and_that_the_back_faces_the_tray(driver: _Driver) -> None:
    texts = {(item.layer, item.text) for item in driver.dump.texts}
    assert (models.Layer.FRONT_SILK, "rev B") in texts
    assert (models.Layer.BACK_SILK, "BACK - FACES TRAY") in texts
    assert not [text for _, text in texts if "BOX WALL" in text or (text.startswith("rev ") and text != "rev B")]
    link_labels = [item for item in driver.dump.texts if item.layer == models.Layer.BACK_SILK and item.text in _J4_NETS and item.bounds.max_y < 5.0]
    assert sorted(item.text for item in link_labels) == sorted(_J4_NETS)
    by_x = [item.text for item in sorted(link_labels, key=lambda item: item.bounds.min_x)]
    assert by_x == list(_J4_NETS)


def test_fabrication_notes_describe_mounting_wires_and_jumpers(driver: _Driver) -> None:
    text = (driver.directory / pipeline.NOTES_NAME).read_text(encoding="utf-8")
    assert "eight wires (run 41 mm, cut to about 47 mm)" in text
    for phrase in ("right-angle 1x6 pin header, 2.54 mm pitch, 6 mm mating pins", "right-angle 1x6 socket, 2.54 mm pitch", "pin header can be left off", "1 GND, 2 VBUS, 3 SDA, 4 SCL, 5 VBUS, 6 GND", "the back faces the tray", "(3.5, 3.5), (58.9, 3.5), (3.5, 36.5), (58.9, 36.5)", "M2", "L0, P0, L1, P1, L2, P2, L3, P3", "SJ1-SJ3", "before the board is mounted", "TP1-TP29", "J5 is three bare round copper pads", "on the back for the pogo pins of a programming jig", "test_points.csv"):
        assert phrase in text, phrase


def test_fabrication_notes_list_the_plated_holes_and_the_marking(driver: _Driver) -> None:
    text = (driver.directory / pipeline.NOTES_NAME).read_text(encoding="utf-8")
    assert "Plated component holes: 23 x 1 mm drill (J1 6, J2 6, J3 3, J4 8)" in text
    assert "'J1 SOCKET' beside J1's and 'J2 PIN HEADER' beside J2's" in text


def test_fabrication_notes_flag_unverified_rotations(driver: _Driver) -> None:
    text = (driver.directory / pipeline.NOTES_NAME).read_text(encoding="utf-8")
    assert "UNVERIFIED" in text and "placement preview" in text


def test_schematic_wires_are_stroked_in_the_svg(driver: _Driver, tmp_path: pathlib.Path) -> None:
    from tests import test_pcb_kicad

    wire_count = len(sexpr.children(sexpr.parse_file(driver.schematic), "wire"))
    assert wire_count > 0
    assert test_pcb_kicad.stroked_wire_paths(driver.schematic, tmp_path) == wire_count


def test_placement_table_is_complete() -> None:
    assert {item.reference for item in placement.placements()} == {part.reference for part in design.parts()}


def test_back_updi_label_reads_in_back_pin_order(driver: _Driver) -> None:
    header = next(item for item in driver.dump.footprints if item.reference == "J3")
    middle = next(pad for pad in header.pads if pad.name == "2")
    back = [item for item in driver.dump.texts if item.layer == models.Layer.BACK_SILK and item.text == _BACK_UPDI_TEXT]
    assert len(back) == 1
    assert (back[0].bounds.min_x + back[0].bounds.max_x) / 2 == pytest.approx(middle.position.x, abs=_TOLERANCE)


def test_pogo_pads_are_three_round_back_pads_on_the_programming_nets(driver: _Driver) -> None:
    """J5: three 2.0 mm round pads on the back copper and mask only, 2.54 mm apart in one row from (47.2, 37.2), UPDI, GND, +3V3."""
    footprint = _footprint(driver, "J5")
    assert footprint.side == base_models.BoardSide.BACK
    pads = sorted(footprint.pads, key=lambda item: int(item.name))
    assert [pad.net for pad in pads] == ["UPDI", "GND", "+3V3"]
    assert (pads[0].position.x, pads[0].position.y) == pytest.approx((47.2, 37.2), abs=_TOLERANCE)
    for first, second in itertools.pairwise(pads):
        assert second.position.x - first.position.x == pytest.approx(2.54, abs=_TOLERANCE)
        assert second.position.y == pytest.approx(first.position.y, abs=_TOLERANCE)
    for pad in pads:
        assert pad.size.x == pytest.approx(2.0) and pad.size.y == pytest.approx(2.0)
        assert pad.kind == models.PadKind.SMD and pad.drill is None
        assert set(pad.layers) == {models.Layer.BACK_COPPER, models.Layer.BACK_MASK}
    assert footprint.exclude_from_bom and footprint.exclude_from_pos_files
    assert checks.check_pogo_pads(driver.dump) == []


def test_pogo_pad_names_are_printed_on_the_back_below_their_pads(driver: _Driver) -> None:
    """Each J5 name is centred on its own pad, reads from the pad downward, starts below the pad and is clear of every pad
    of J5, and the three names are side by side."""
    footprint = _footprint(driver, "J5")
    boxes: list[models.BoundingBox] = []
    for pad, name in zip(sorted(footprint.pads, key=lambda item: int(item.name)), _POGO_NAMES, strict=True):
        found = [item for item in driver.dump.texts if item.layer == models.Layer.BACK_SILK and item.text == name and abs((item.bounds.min_x + item.bounds.max_x) / 2 - pad.position.x) < 0.2]
        assert len(found) == 1, name
        assert found[0].bounds.max_y <= pad.position.y - pad.size.y / 2 + _FAB_LINE_TOLERANCE, name
        boxes.append(found[0].bounds)
    assert all(first.max_x <= second.min_x for first, second in itertools.pairwise(boxes))
    assert not [item for item in driver.dump.texts if item.layer == models.Layer.FRONT_SILK and item.text in _POGO_NAMES and item.text != "GND"]


def test_pogo_pads_keep_off_the_edges_and_the_chain_connectors(driver: _Driver) -> None:
    """The jig presses on J5: the pads stay at least 1.5 mm from every board edge and 5 mm from the chain connectors' courtyards."""
    footprint = _footprint(driver, "J5")
    for pad in footprint.pads:
        assert min(pad.position.x, 62.4 - pad.position.x, pad.position.y, 40.0 - pad.position.y) - pad.size.x / 2 >= 1.5
    for reference in ("J1", "J2"):
        courtyard = _footprint(driver, reference).courtyard
        assert courtyard is not None
        for pad in footprint.pads:
            across_x = max(courtyard.min_x - pad.position.x, 0.0, pad.position.x - courtyard.max_x)
            across_y = max(courtyard.min_y - pad.position.y, 0.0, pad.position.y - courtyard.max_y)
            assert (across_x**2 + across_y**2) ** 0.5 - pad.size.x / 2 >= 5.0


###### F. TEST POINTS AND THE JIG TABLE ######


def test_test_points_are_round_back_pads_at_their_places_on_their_nets(driver: _Driver) -> None:
    """TP1 to TP29: one 1.5 mm pad on the back copper and mask each, not assembled, at the coordinates of ``_TEST_POINTS``."""
    assert [row[0] for row in _TEST_POINTS] == [f"TP{number}" for number in range(1, 30)]
    for reference, net, x_position, y_position, _, _ in _TEST_POINTS:
        footprint = _footprint(driver, reference)
        assert footprint.side == base_models.BoardSide.BACK and footprint.value == net
        assert footprint.exclude_from_bom and footprint.exclude_from_pos_files
        (pad,) = footprint.pads
        assert pad.net == net and pad.size.x == pytest.approx(1.5) and pad.size.y == pytest.approx(1.5)
        assert (pad.position.x, pad.position.y) == pytest.approx((x_position, y_position), abs=_TOLERANCE)
        assert pad.kind == models.PadKind.SMD and pad.drill is None
        assert set(pad.layers) == {models.Layer.BACK_COPPER, models.Layer.BACK_MASK}
    assert checks.check_test_pads(driver.dump) == []


def test_test_point_labels_are_on_the_back_beside_above_or_below_their_pads(driver: _Driver) -> None:
    """Side labels are centred 3.0 mm to the left (TP1, TP2) or right (TP3 to TP6) of the pad; the others are centred on the
    pad's x, below the ring (rotated for VINT, VCP and STATUS, horizontal for the outputs) or above it (TP8 to TP10);
    TP11 to TP13 have none."""
    back_texts = [item for item in driver.dump.texts if item.layer == models.Layer.BACK_SILK]
    ring = 1.01
    for reference, _, x_position, y_position, label, style in _TEST_POINTS:
        if label is None:
            continue
        near = [item for item in back_texts if item.text == label and abs((item.bounds.min_x + item.bounds.max_x) / 2 - x_position) < 3.2 and abs((item.bounds.min_y + item.bounds.max_y) / 2 - y_position) < 8.0]
        assert near, reference
        box = min(near, key=lambda item: abs((item.bounds.min_x + item.bounds.max_x) / 2 - x_position) + abs((item.bounds.min_y + item.bounds.max_y) / 2 - y_position)).bounds
        center_x = (box.min_x + box.max_x) / 2
        expected_x = {"left": x_position - 3.0, "right": x_position + 3.0}.get(style, x_position)
        assert center_x == pytest.approx(expected_x, abs=_TOLERANCE), reference
        if style in ("below", "below_rotated"):
            assert box.max_y <= y_position - ring + _FAB_LINE_TOLERANCE + _TOLERANCE, reference
        if style == "above":
            assert box.min_y >= y_position + ring - _FAB_LINE_TOLERANCE - _TOLERANCE, reference
        if style == "below_rotated":
            assert box.max_y - box.min_y > box.max_x - box.min_x, reference
    assert not [item for item in back_texts if item.text in {"ADDR0", "ADDR1", "ADDR2"}]


def test_the_title_is_driver_over_rev_b_at_the_top_left(driver: _Driver) -> None:
    """The title is "DRIVER" in the large size at (7.2, 38.4) and "rev B" in the small size at (7.2, 36.3), both left-aligned and
    not mirrored; the four lines of revision A are gone."""
    front = [item for item in driver.dump.texts if item.layer == models.Layer.FRONT_SILK]
    title = [item for item in front if item.text == "DRIVER"]
    revision = [item for item in front if item.text == f"rev {design.BOARD_REVISION}"]
    assert len(title) == 1 and len(revision) == 1
    assert title[0].height == pytest.approx(constants.PCB_SILK_TEXT_HEIGHT, abs=_TOLERANCE)
    assert revision[0].height == pytest.approx(constants.PCB_SILK_MIN_TEXT_HEIGHT, abs=_TOLERANCE)
    assert title[0].bounds.min_x == pytest.approx(7.2, abs=_TOLERANCE) and revision[0].bounds.min_x == pytest.approx(7.2, abs=_TOLERANCE)
    assert (title[0].bounds.min_y + title[0].bounds.max_y) / 2 == pytest.approx(38.4, abs=_TOLERANCE)
    assert (revision[0].bounds.min_y + revision[0].bounds.max_y) / 2 == pytest.approx(36.3, abs=_TOLERANCE)
    assert not [item for item in driver.dump.texts if item.text in ("LIT CARD", "ROW DRIVER", "3V3 LOGIC")]
    assert not any(item.mirrored for item in front)


def test_the_author_lines_and_the_logo_are_on_the_front_and_clear(driver: _Driver) -> None:
    """Each author line is on the front silkscreen once, not mirrored and not on the back; the logo is a single graphic on the
    front silkscreen and none on the back; all lie at least 0.5 mm inside the board edge."""
    for line in marks.AUTHOR_LINES:
        on_front = [item for item in driver.dump.texts if item.text == line and item.layer == models.Layer.FRONT_SILK]
        assert len(on_front) == 1 and not on_front[0].mirrored, line
        assert not [item for item in driver.dump.texts if item.text == line and item.layer == models.Layer.BACK_SILK], line
        box = on_front[0].bounds
        assert min(box.min_x, box.min_y, constants.DRIVER_BOARD_WIDTH - box.max_x, constants.DRIVER_BOARD_HEIGHT - box.max_y) >= 0.5
    logos = [shape for shape in driver.dump.shapes if shape.layer == models.Layer.FRONT_SILK and shape.bounds.height > 1.0]
    assert len(logos) == 1 and logos[0].bounds.height == pytest.approx(silkscreen.MARKS.logo_height, abs=_TOLERANCE)
    box = logos[0].bounds
    assert min(box.min_x, box.min_y, constants.DRIVER_BOARD_WIDTH - box.max_x, constants.DRIVER_BOARD_HEIGHT - box.max_y) >= 0.5
    assert not [shape for shape in driver.dump.shapes if shape.layer == models.Layer.BACK_SILK]
    assert silkscreen.MARKS.layer == models.Layer.FRONT_SILK
    assert marks.check_marks(driver.dump, silkscreen.MARKS) == []


def test_the_repository_address_is_on_the_back_once_and_mirrored(driver: _Driver) -> None:
    """The back carries "github.com/bmboucher/lit-card-tray" in the minimum size, mirrored, and the front does not."""
    assert silkscreen.REPOSITORY_TEXT == "github.com/bmboucher/lit-card-tray"
    found = [item for item in driver.dump.texts if item.text == silkscreen.REPOSITORY_TEXT]
    assert [item.layer for item in found] == [models.Layer.BACK_SILK]
    assert found[0].mirrored
    assert found[0].height == pytest.approx(constants.PCB_SILK_MIN_TEXT_HEIGHT, abs=_TOLERANCE)
    assert found[0].thickness == pytest.approx(constants.PCB_SILK_MIN_STROKE, abs=_TOLERANCE)
    assert checks.check_repository_text(driver.dump) == []


def test_repository_text_check_finds_a_missing_unmirrored_and_misplaced_text(driver: _Driver) -> None:
    """Non-vacuity: a missing text, an unmirrored text and a text moved onto the pad SJ4.1 are reported."""
    missing = driver.dump.model_copy(deep=True)
    missing.texts = [item for item in missing.texts if item.text != silkscreen.REPOSITORY_TEXT]
    assert any("0 times" in problem for problem in checks.check_repository_text(missing))
    doubled = driver.dump.model_copy(deep=True)
    doubled.texts.append(next(item for item in doubled.texts if item.text == silkscreen.REPOSITORY_TEXT).model_copy(deep=True))
    assert any("2 times" in problem for problem in checks.check_repository_text(doubled))
    unmirrored = driver.dump.model_copy(deep=True)
    next(item for item in unmirrored.texts if item.text == silkscreen.REPOSITORY_TEXT).mirrored = False
    assert any("not mirrored" in problem for problem in checks.check_repository_text(unmirrored))
    moved = driver.dump.model_copy(deep=True)
    pad = next(pad for footprint in moved.footprints if footprint.reference == "SJ4" for pad in footprint.pads)
    text = next(item for item in moved.texts if item.text == silkscreen.REPOSITORY_TEXT)
    text.bounds = models.BoundingBox(
        min_x=pad.position.x - 1.0, min_y=pad.position.y - 0.5, max_x=pad.position.x + 1.0, max_y=pad.position.y + 0.5
    )
    assert any("closer than" in problem for problem in checks.check_repository_text(moved))


def test_the_back_title_is_at_the_top_left_clear_of_the_driver_row_labels(driver: _Driver) -> None:
    """The back title is centred at (15.0, 38.0)."""
    title = next(item for item in driver.dump.texts if item.text == silkscreen.BACK_TITLE)
    assert (title.bounds.min_x + title.bounds.max_x) / 2 == pytest.approx(15.0, abs=_TOLERANCE)
    assert (title.bounds.min_y + title.bounds.max_y) / 2 == pytest.approx(38.0, abs=_TOLERANCE)


def test_test_point_pairs_sit_behind_their_drivers() -> None:
    """VINT and VCP of each driver are 1.3 mm to the left and right of the driver's x, 2.6 mm apart (the courtyards are 2.55 mm)."""
    by_net = {point.net: point for point in testpoints.test_points()}
    for driver_name, driver_x in zip(constants.DRIVER_BOARD_DRIVER_REFERENCES, constants.DRIVER_BOARD_DRIVER_X, strict=True):
        vint, vcp = by_net[f"VINT_{driver_name}"], by_net[f"VCP_{driver_name}"]
        assert vint.x == pytest.approx(driver_x - 1.3) and vcp.x == pytest.approx(driver_x + 1.3)
        assert vint.y == vcp.y == pytest.approx(12.6)
    assert [point.net for point in testpoints.test_points()[13:21:2]] == ["VINT_U4", "VINT_U5", "VINT_U3", "VINT_U2"]


def test_test_contacts_keep_their_pitch_and_their_distance_from_the_holes(driver: _Driver) -> None:
    """The 32 pads a jig touches are 2.54 mm or more apart, and 3.5 mm or more from every J1 to J4 hole and mounting hole."""
    contacts = contact_table.surface_rows(driver.dump)
    assert len(contacts) == 32
    for first, second in itertools.combinations(contacts, 2):
        assert ((first.x - second.x) ** 2 + (first.y - second.y) ** 2) ** 0.5 >= constants.DRIVER_TEST_PAD_MIN_PITCH - _TOLERANCE
    holes = [row for row in contact_table.rows(driver.dump) if row.kind not in contact_table.SURFACE_KINDS]
    assert len(holes) == 27
    for contact, hole in itertools.product(contacts, holes):
        assert ((contact.x - hole.x) ** 2 + (contact.y - hole.y) ** 2) ** 0.5 >= constants.DRIVER_TEST_PAD_HOLE_CLEARANCE - _TOLERANCE
    assert constants.DRIVER_TEST_PAD_DIAMETER == 1.5 and constants.DRIVER_TEST_PAD_MIN_PITCH == 2.54 and constants.DRIVER_TEST_PAD_HOLE_CLEARANCE == 3.5


def test_the_test_pad_check_flags_a_moved_pad_a_close_pair_and_a_pad_near_a_hole(driver: _Driver) -> None:
    """Non-vacuity of ``check_test_pads``: a wrong net, a front pad, two pads 2.0 apart, and a pad near a mounting hole or a J4 hole."""
    dump = driver.dump.model_copy(deep=True)
    point = next(item for item in dump.footprints if item.reference == "TP3")
    point.pads[0].net = "GND"
    assert any("TP3 is on net" in problem for problem in checks.check_test_pads(dump))
    point.pads[0].net = "VBUS"
    point.pads[0].layers = [models.Layer.FRONT_COPPER, models.Layer.FRONT_MASK]
    assert any("TP3" in problem for problem in checks.check_test_pads(dump))
    other = next(item for item in dump.footprints if item.reference == "TP4")
    point.pads[0].layers = list(other.pads[0].layers)
    point.pads[0].position = base_models.BoardPoint(x=other.pads[0].position.x, y=other.pads[0].position.y - 2.0)
    assert any("TP3.1 and TP4.1 are 2.000 apart" in problem for problem in checks.check_test_pads(dump))
    point.pads[0].position = base_models.BoardPoint(x=5.0, y=5.0)
    assert any("from the centre of H1" in problem for problem in checks.check_test_pads(dump))
    point.pads[0].position = base_models.BoardPoint(x=22.31 + 1.0, y=4.0)
    assert any("from the centre of J4 1" in problem for problem in checks.check_test_pads(dump))


def test_the_test_pad_check_reports_missing_and_extra_test_points_without_failing(driver: _Driver) -> None:
    """A test point footprint missing from the dump, or one that is not in the table, is a problem and not an exception."""
    dump = driver.dump.model_copy(deep=True)
    extra = next(item for item in dump.footprints if item.reference == "TP29").model_copy(deep=True)
    extra.reference = "TP30"
    dump.footprints = [item for item in dump.footprints if item.reference != "TP5"] + [extra]
    problems = checks.check_test_pads(dump)
    assert "TP5 is missing" in problems and "TP30 is not in the test point table" in problems


def test_the_pogo_check_flags_a_front_pad(driver: _Driver) -> None:
    """``check_pogo_pads`` reports J5 when it is on the front side with front copper."""
    dump = driver.dump.model_copy(deep=True)
    footprint = next(item for item in dump.footprints if item.reference == "J5")
    footprint.side = base_models.BoardSide.FRONT
    footprint.pads[0].layers = [models.Layer.FRONT_COPPER, models.Layer.FRONT_MASK]
    problems = checks.check_pogo_pads(dump)
    assert any("not on the back" in problem for problem in problems) and any("J5 pad 1" in problem for problem in problems)


def test_the_front_pour_reaches_the_bottom_margin_and_the_back_pour_does_not() -> None:
    """The front pour starts at y 0.3, the back pour and the router's plane area at y 4.5."""
    front, back = board.front_pour_outline(), board.back_pour_outline()
    assert (front[0].y, back[0].y) == (0.3, 4.5)
    assert (front[0].x, front[2].x, front[2].y) == (back[0].x, back[2].x, back[2].y) == (1.5, 60.9, 39.7)
    assert (front[1].y, back[1].y) == (0.3, 4.5)
    request = router_input.router_request()
    assert request.plane_area is not None and request.plane_area.min_y == 4.5


def test_thermal_spokes_of_pour_pads_are_kept_free() -> None:
    """Keep-outs for thermal spokes lie on a pour's layer and let only that pour's net in."""
    request = router_input.router_request()
    spokes = [item for item in request.keepouts if len(item.outline) == 4 and item.exempt_nets in (["GND"], ["VBUS"])]
    assert spokes
    for item in spokes:
        assert item.layers == [rules.pour_layer_of(item.exempt_nets[0])]


def _segment(net: str, layer: models.Layer, start: tuple[float, float], end: tuple[float, float]) -> models.TrackSpec:
    return models.TrackSpec(net=net, layer=layer, start=base_models.BoardPoint(x=start[0], y=start[1]), end=base_models.BoardPoint(x=end[0], y=end[1]), width=0.25)


def test_a_track_ending_on_the_middle_of_another_splits_it_there() -> None:
    """The junction becomes a meeting of ends; other nets, other layers and ends at the ends are left alone."""
    front = models.Layer.FRONT_COPPER
    long_track = _segment("SCL", front, (0.0, 0.0), (4.0, 4.0))
    stub = _segment("SCL", front, (2.0, 2.0), (2.0, 5.0))
    result = junctions.split_at_junctions([long_track, stub])
    assert [(item.start.x, item.start.y, item.end.x, item.end.y) for item in result] == [(0.0, 0.0, 2.0, 2.0), (2.0, 2.0, 4.0, 4.0), (2.0, 2.0, 2.0, 5.0)]
    other_net = _segment("SDA", front, (2.0, 2.0), (2.0, 5.0))
    other_layer = _segment("SCL", models.Layer.BACK_COPPER, (2.0, 2.0), (2.0, 5.0))
    at_the_end = _segment("SCL", front, (4.0, 4.0), (4.0, 8.0))
    assert len(junctions.split_at_junctions([long_track, other_net, other_layer, at_the_end])) == 4


def _ends(tracks: list[models.TrackSpec]) -> list[tuple[float, float, float, float]]:
    return [(item.start.x, item.start.y, item.end.x, item.end.y) for item in tracks]


def test_several_tracks_touching_one_track_split_it_once_at_each_point() -> None:
    """Three stubs on one long track give four pieces in order along it, each stub kept."""
    front = models.Layer.FRONT_COPPER
    long_track = _segment("SCL", front, (0.0, 0.0), (10.0, 0.0))
    stubs = [_segment("SCL", front, (7.0, 0.0), (7.0, 3.0)), _segment("SCL", front, (2.0, 0.0), (2.0, 3.0)), _segment("SCL", front, (5.0, 0.0), (5.0, -3.0))]
    result = junctions.split_at_junctions([long_track, *stubs])
    assert len(result) == 7
    along = sorted(ends for ends in _ends(result) if ends[1] == ends[3] == 0.0)
    assert along == [(0.0, 0.0, 2.0, 0.0), (2.0, 0.0, 5.0, 0.0), (5.0, 0.0, 7.0, 0.0), (7.0, 0.0, 10.0, 0.0)]


def test_collinear_overlapping_tracks_are_not_duplicated() -> None:
    """A track inside another, or sharing its start, or overlapping its end, leaves one piece per stretch (either direction)."""
    front = models.Layer.FRONT_COPPER
    inside = junctions.split_at_junctions([_segment("GND", front, (0.0, 0.0), (10.0, 0.0)), _segment("GND", front, (7.0, 0.0), (3.0, 0.0))])
    assert sorted(_ends(inside)) == [(0.0, 0.0, 3.0, 0.0), (3.0, 0.0, 7.0, 0.0), (7.0, 0.0, 10.0, 0.0)]
    shared = junctions.split_at_junctions([_segment("GND", front, (0.0, 0.0), (10.0, 0.0)), _segment("GND", front, (0.0, 0.0), (4.0, 0.0))])
    assert len(shared) == 2
    overlapping = junctions.split_at_junctions([_segment("GND", front, (0.0, 0.0), (10.0, 0.0)), _segment("GND", front, (5.0, 0.0), (15.0, 0.0))])
    assert len(overlapping) == 3
    keys = {(min(item[:2], item[2:]), max(item[:2], item[2:])) for item in _ends(overlapping)}
    assert len(keys) == 3


def test_a_touch_is_a_junction_within_the_tolerance_and_not_beyond_it() -> None:
    """An end 0.0005 mm from the middle of a track splits it; an end 0.002 mm away does not."""
    front = models.Layer.FRONT_COPPER
    long_track = _segment("SCL", front, (0.0, 0.0), (10.0, 0.0))
    assert len(junctions.split_at_junctions([long_track, _segment("SCL", front, (5.0, 0.0005), (5.0, 3.0))])) == 3
    assert len(junctions.split_at_junctions([long_track, _segment("SCL", front, (5.0, 0.002), (5.0, 3.0))])) == 2


def test_the_router_keeps_the_back_strip_above_the_middle_updi_pad_free() -> None:
    """With the ground pour on the back, the strip that keeps the pour around J3 pad 2 joined to the rest of it is in the
    router request; with the ground pour on the front it is not."""
    request = router_input.router_request()
    strips = [item for item in request.keepouts if item.layers == [models.Layer.BACK_COPPER] and item.exempt_nets == ["GND"] and len(item.outline) == 4 and item.outline[0].y == pytest.approx(35.0)]
    if rules.POUR_NETS[models.Layer.BACK_COPPER] != rules.GROUND_NET:
        assert not strips
        return
    assert len(strips) == 1
    assert strips[0].outline[0].x == pytest.approx(37.54 - 0.8) and strips[0].outline[2].x == pytest.approx(37.54 + 0.8)


def test_the_test_point_table_is_computed_from_the_built_board(driver: _Driver) -> None:
    """``test_points.csv``: the header, one row per contact in kind order, three decimals, x from the back, empty drill for pads."""
    lines = (driver.directory / contact_table.CONTACT_TABLE_NAME).read_text(encoding="utf-8").splitlines()
    assert lines[0] == "reference,pad,net,kind,x,y,x_from_back,pad_diameter,drill"
    table = [line.split(",") for line in lines[1:]]
    kinds = [row[3] for row in table]
    expected_counts = {"test pad": 29, "programming pad": 3, "link hole": 8, "UPDI header hole": 3, "chain connector hole": 12, "mounting hole": 4}
    assert {kind: kinds.count(kind) for kind in expected_counts} == expected_counts and len(table) == sum(expected_counts.values())
    assert kinds == sorted(kinds, key=list(expected_counts).index)
    by_key = {(row[0], row[1]): row for row in table}
    assert by_key[("TP3", "1")] == ["TP3", "1", "VBUS", "test pad", "12.600", "26.900", "49.800", "1.500", ""]
    assert by_key[("J5", "2")][4:] == ["49.740", "37.200", "12.660", "2.000", ""]
    assert by_key[("J4", "1")][3:] == ["link hole", "22.310", "1.550", "40.090", "1.700", "1.000"]
    assert by_key[("H1", "")][3:] == ["mounting hole", "3.500", "3.500", "58.900", "2.600", "2.600"]
    for row in table:
        assert abs(float(row[4]) + float(row[6]) - 62.4) < _TOLERANCE


def test_the_contact_table_rows_are_read_from_the_dump(driver: _Driver, tmp_path: pathlib.Path) -> None:
    """Moving a pad in the dump moves its row, so the table follows the board and not the plan."""
    dump = driver.dump.model_copy(deep=True)
    point = next(item for item in dump.footprints if item.reference == "TP10")
    point.pads[0].position = base_models.BoardPoint(x=30.0, y=13.0)
    row = next(item for item in contact_table.rows(dump) if item.reference == "TP10")
    assert (row.x, row.y, row.x_from_back, row.kind) == (30.0, 13.0, 32.4, driver_models.ContactKind.TEST_PAD)
    path = tmp_path / "points.csv"
    contact_table.write_csv(contact_table.rows(dump), path)
    assert "TP10,1,VM,test pad,30.000,13.000,32.400,1.500," in path.read_text(encoding="utf-8")


def test_unpopulated_header_has_no_3d_model(driver: _Driver) -> None:
    footprints = library.footprint_library_dir(driver.library_root)
    header = footprints / "PinHeader_1x03_P2.54mm_Vertical.kicad_mod"
    assert _MODEL_PATH.search(header.read_text(encoding="utf-8")) is None


def test_every_3d_model_of_the_project_library_exists(driver: _Driver) -> None:
    model_dir = kicad.share_dir() / "3dmodels"
    missing: list[str] = []
    for footprint in sorted(library.footprint_library_dir(driver.library_root).glob(f"*{library.FOOTPRINT_FILE_SUFFIX}")):
        for reference in _MODEL_PATH.findall(footprint.read_text(encoding="utf-8")):
            if not (model_dir / reference.removeprefix(f"{_MODEL_DIR_VARIABLE}/")).is_file():
                missing.append(f"{footprint.name}: {reference}")
    assert missing == []


def _track_key(track: models.TrackSpec | models.TrackDump) -> tuple[str, tuple[float, float], tuple[float, float]]:
    return (track.net, (round(track.start.x, 4), round(track.start.y, 4)), (round(track.end.x, 4), round(track.end.y, 4)))


def test_fixed_tracks_are_the_decoupling_paths() -> None:
    """Each MCU decoupling capacitor is joined to its U1 pins by a straight run outward and one 45-degree segment, on the
    front layer, at the power width."""
    request = router_input.router_request()
    tracks = fixed_tracks.fixed_tracks(request.pads)
    assert sorted(_track_key(track) for track in tracks) == sorted(_EXPECTED_FIXED_TRACKS)
    assert request.kept_tracks == tracks
    assert {track.layer for track in tracks} == {models.Layer.FRONT_COPPER}
    assert {track.width for track in tracks} == {constants.POWER_TRACE_WIDTH}


def test_c7_sits_beside_u1_pins_18_and_19() -> None:
    """C7 decouples AVDD (pin 18, ground pin 19): each of its pads is within 2.5 mm of its pin."""
    pads = {(pad.reference, pad.name): pad for pad in router_input.router_request().pads}
    assert ("C7", "18", "19") in design.MCU_DECOUPLING
    for pin, pad_name in (("18", "1"), ("19", "2")):
        pin_point = pads[("U1", pin)].connection
        pad_point = pads[("C7", pad_name)].connection
        assert math.hypot(pin_point.x - pad_point.x, pin_point.y - pad_point.y) < _MAX_DECOUPLING_DISTANCE
        assert pads[("U1", pin)].net == pads[("C7", pad_name)].net


def test_a_decoupling_path_needs_room_for_the_diagonal() -> None:
    """A capacitor pad closer sideways than it is outward cannot be reached by one 45-degree segment."""
    with pytest.raises(ValueError):
        fixed_tracks._path(  # pyright: ignore[reportPrivateUsage]
            base_models.BoardPoint(x=0.0, y=0.0), base_models.BoardPoint(x=1.0, y=2.0), (1.0, 0.0)
        )


def test_built_board_carries_the_fixed_tracks_on_the_front(driver: _Driver) -> None:
    """Every fixed path lies on front copper of its net (junction splitting may cut a fixed track into pieces)."""
    for net, start, end in _EXPECTED_FIXED_TRACKS:
        track_copper = shapely.ops.unary_union(
            [
                shapely.geometry.LineString([(track.start.x, track.start.y), (track.end.x, track.end.y)])
                for track in driver.dump.tracks
                if track.layer == models.Layer.FRONT_COPPER and track.net == net
            ]
        )
        assert track_copper.buffer(_PATH_TOLERANCE).contains(shapely.geometry.LineString([start, end])), (net, start, end)
