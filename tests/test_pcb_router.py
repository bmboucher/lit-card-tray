"""Router unit tests on small boards, the pad helper against hand-computed geometry and the independent checker.

The routing of the whole driver board takes several minutes and lives in ``tests/test_pcb_router_board.py``.
"""

import collections.abc
import math
import pathlib

import pytest
import shapely.geometry

from lit_card_tray import models as base_models
from lit_card_tray.pcb import models as pcb_models
from lit_card_tray.pcb.router import checker, engine, pads, pour, session
from lit_card_tray.pcb.router import models as router_models

_DATA = pathlib.Path(__file__).parent / "data" / "router"
_HTSSOP = "Package_SO:HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.46x2.31mm"
_RESISTOR = "Resistor_SMD:R_0603_1608Metric"
_FRONT = pcb_models.Layer.FRONT_COPPER
_BACK = pcb_models.Layer.BACK_COPPER
_BOTH = [_FRONT, _BACK]
_PAD_SIZE = 0.8
_TOLERANCE = 1.0e-6
_ROUTED_NET = router_models.RouterNet(name="A", track_width=0.25, clearance=0.15)
_OTHER_NET = router_models.RouterNet(name="B", track_width=0.25, clearance=0.15)
_GROUND = router_models.RouterNet(name="GND", track_width=0.4, clearance=0.15, kind=router_models.NetKind.PLANE)


def _point(x_position: float, y_position: float) -> base_models.BoardPoint:
    return base_models.BoardPoint(x=x_position, y=y_position)


def _box(min_x: float, min_y: float, max_x: float, max_y: float) -> list[base_models.BoardPoint]:
    return [_point(min_x, min_y), _point(max_x, min_y), _point(max_x, max_y), _point(min_x, max_y)]


def _pad(
    reference: str, net: str, x_position: float, y_position: float, layer: pcb_models.Layer = _FRONT
) -> router_models.RouterPad:
    half = _PAD_SIZE / 2
    outline = _box(x_position - half, y_position - half, x_position + half, y_position + half)
    return router_models.RouterPad(
        reference=reference, name="1", net=net, layers=[layer], copper=outline, solderable=outline, connection=_point(x_position, y_position)
    )


def _request(
    pad_list: list[router_models.RouterPad],
    nets: list[router_models.RouterNet],
    *,
    keepouts: list[router_models.Keepout] | None = None,
    plane_area: pcb_models.BoundingBox | None = None,
    width: float = 30.0,
    height: float = 20.0,
) -> router_models.RouterRequest:
    return router_models.RouterRequest(
        board=pcb_models.BoundingBox(min_x=0.0, min_y=0.0, max_x=width, max_y=height),
        edge_clearance=0.3,
        pads=pad_list,
        nets=nets,
        plane_area=plane_area,
        keepouts=keepouts or [],
        via_drill=0.3,
        via_diameter=0.6,
    )


def _wall(layers: list[pcb_models.Layer], x_position: float = 15.0) -> router_models.Keepout:
    return router_models.Keepout(outline=_box(x_position - 0.5, -1.0, x_position + 0.5, 21.0), layers=layers)


def _problems(request: router_models.RouterRequest, result: router_models.RouterResult) -> list[router_models.ProblemKind]:
    return [problem.kind for problem in checker.check(request, result)]


def _length(result: router_models.RouterResult, net: str) -> float:
    return sum(entry.length for entry in result.statistics.lengths if entry.net == net)


def _catalog() -> pcb_models.FootprintCatalog:
    return pcb_models.FootprintCatalog.model_validate_json((_DATA / "footprints.json").read_text(encoding="utf-8"))


def _routed_pair() -> tuple[router_models.RouterRequest, router_models.RouterResult]:
    request = _request(
        [_pad("J1", "A", 5.0, 5.0), _pad("J2", "A", 25.0, 5.0), _pad("J3", "B", 5.0, 15.0), _pad("J4", "B", 25.0, 15.0)],
        [_ROUTED_NET, _OTHER_NET],
    )
    return request, engine.route(request)


###### ROUTING ######


def test_straight_connection_is_one_straight_track() -> None:
    """Two pads in a row are joined by one track of about their distance."""
    request = _request([_pad("J1", "A", 5.0, 10.0), _pad("J2", "A", 25.0, 10.0)], [_ROUTED_NET])
    result = engine.route(request)
    assert result.failures == []
    assert len(result.tracks) == 1
    assert result.vias == []
    assert _length(result, "A") == pytest.approx(20.0, abs=_TOLERANCE)
    assert _problems(request, result) == []


def test_detour_around_a_foreign_pad() -> None:
    """A pad of another net in the way makes the track longer but legal."""
    request = _request(
        [_pad("J1", "A", 5.0, 10.0), _pad("J2", "A", 25.0, 10.0), _pad("J3", "B", 15.0, 10.0)], [_ROUTED_NET, _OTHER_NET]
    )
    result = engine.route(request)
    assert result.failures == []
    assert 20.0 < _length(result, "A") < 23.0
    assert result.vias == []
    assert _problems(request, result) == []


def test_layer_change_when_the_front_layer_is_blocked() -> None:
    """A front-layer keep-out across the board forces the net through two vias onto the back layer."""
    request = _request(
        [_pad("J1", "A", 5.0, 10.0), _pad("J2", "A", 25.0, 10.0)], [_ROUTED_NET], keepouts=[_wall([_FRONT])]
    )
    result = engine.route(request)
    assert result.failures == []
    assert len(result.vias) == 2
    assert {track.layer for track in result.tracks} == {_FRONT, _BACK}
    assert _problems(request, result) == []


def test_multi_pin_net_is_one_tree() -> None:
    """Four pads of one net end up connected, with less copper than a star of independent connections."""
    pad_list = [_pad("J1", "A", 5.0, 5.0), _pad("J2", "A", 5.0, 15.0), _pad("J3", "A", 25.0, 5.0), _pad("J4", "A", 25.0, 15.0)]
    request = _request(pad_list, [_ROUTED_NET])
    result = engine.route(request)
    assert result.failures == []
    assert _length(result, "A") < 3 * 20.0
    assert _problems(request, result) == []


def test_unroutable_net_is_reported_without_copper() -> None:
    """A wall on both layers makes the net unroutable; it is listed and leaves no copper behind."""
    request = _request(
        [_pad("J1", "A", 5.0, 10.0), _pad("J2", "A", 25.0, 10.0), _pad("J3", "B", 5.0, 5.0), _pad("J4", "B", 10.0, 5.0)],
        [_ROUTED_NET, _OTHER_NET],
        keepouts=[_wall(_BOTH)],
    )
    result = engine.route(request)
    assert [failure.net for failure in result.failures] == ["A"]
    assert all(track.net != "A" for track in result.tracks)
    assert all(via.net != "A" for via in result.vias)
    assert set(_problems(request, result)) == {router_models.ProblemKind.OPEN}


def test_result_is_deterministic() -> None:
    """The same request gives the same copper."""
    request, first = _routed_pair()
    second = engine.route(request)
    assert first.tracks == second.tracks
    assert first.vias == second.vias


###### PLANE NETS ######


def test_plane_net_fan_out_in_exposed_pad_land() -> None:
    """Front-only ground pins of an HTSSOP get vias in the plane; none lies on the solderable opening."""
    mapping = [pcb_models.PadNet(pad=name, net="GND") for name in ("3", "6", "13", "17")]
    pad_list = pads.router_pads(_catalog().find(_HTSSOP), "U1", _point(20.0, 15.0), 90.0, base_models.BoardSide.FRONT, mapping)
    plane = pcb_models.BoundingBox(min_x=1.5, min_y=2.0, max_x=28.0, max_y=18.0)
    request = _request(pad_list, [_GROUND], plane_area=plane, height=20.0)
    result = engine.route(request)
    assert result.failures == []
    assert 1 <= len(result.vias) <= 2
    land = next(pad for pad in pad_list if pad.name == "17")
    land_shape = shapely.geometry.Polygon([(point.x, point.y) for point in land.copper])
    opening = shapely.geometry.Polygon([(point.x, point.y) for point in land.solderable])
    for via in result.vias:
        centre = shapely.geometry.Point(via.position.x, via.position.y)
        assert land_shape.contains(centre)
        assert opening.distance(centre) > via.diameter / 2 - _TOLERANCE
    assert _problems(request, result) == []


def test_adjacent_plane_pads_share_one_via() -> None:
    """Two ground pads that touch are reached through one via."""
    catalog = _catalog().find(_RESISTOR)
    pad_list = pads.router_pads(catalog, "R0", _point(10.0, 10.0), 0.0, base_models.BoardSide.FRONT, [pcb_models.PadNet(pad="2", net="GND")])
    pad_list += pads.router_pads(catalog, "R1", _point(12.5, 10.0), 0.0, base_models.BoardSide.FRONT, [pcb_models.PadNet(pad="1", net="GND")])
    plane = pcb_models.BoundingBox(min_x=1.5, min_y=2.0, max_x=28.0, max_y=18.0)
    request = _request(pad_list, [_GROUND], plane_area=plane)
    result = engine.route(request)
    assert result.failures == []
    assert len(result.vias) == 1
    assert _problems(request, result) == []


def test_pour_island_is_joined_to_the_main_pour() -> None:
    """A ground pad whose front pour piece is cut off by a track, and that has no via, gets a path to the main pour."""
    plane = pcb_models.BoundingBox(min_x=1.5, min_y=2.0, max_x=28.0, max_y=18.0)
    request = _request([_pad("G1", "GND", 5.0, 10.0), _pad("G2", "GND", 25.0, 10.0)], [_GROUND, _OTHER_NET], plane_area=plane)
    request = request.model_copy(update={"plane_clearance": 0.3, "plane_min_width": 0.25, "plane_thermal_gap": 0.3})
    work = session.Session(request)
    work.add_via(pcb_models.ViaSpec(net="GND", position=_point(5.0, 10.0), drill=0.3, diameter=0.6))
    work.add_track(pcb_models.TrackSpec(net="B", layer=_FRONT, start=_point(15.0, 1.0), end=_point(15.0, 19.0), width=0.25))
    assert pour.join_islands(work, "GND") is None
    assert len(work.tracks("GND")) > 0
    assert pour.join_islands(work, "GND") is None
    assert len(work.vias("GND")) == 2


def _supply(pour_layer: pcb_models.Layer) -> router_models.RouterNet:
    return router_models.RouterNet(
        name="VCC", track_width=0.4, clearance=0.15, kind=router_models.NetKind.PLANE, pour_layer=pour_layer
    )


def _poured_request(
    pad_list: list[router_models.RouterPad], nets: list[router_models.RouterNet]
) -> router_models.RouterRequest:
    plane = pcb_models.BoundingBox(min_x=1.5, min_y=2.0, max_x=28.0, max_y=18.0)
    request = _request(pad_list, nets, plane_area=plane)
    return request.model_copy(update={"plane_clearance": 0.3, "plane_min_width": 0.25, "plane_thermal_gap": 0.3})


def test_a_plane_net_has_a_pour_layer_and_a_routed_net_has_none() -> None:
    """The back layer is the default of a plane net; a routed net with a pour layer and two pours on one layer are
    rejected."""
    assert _GROUND.effective_pour_layer == _BACK
    assert _ROUTED_NET.effective_pour_layer is None
    with pytest.raises(ValueError, match="pour layer"):
        router_models.RouterNet(name="A", track_width=0.25, clearance=0.15, pour_layer=_FRONT)
    with pytest.raises(ValueError, match="same layer"):
        _request([], [_GROUND, _supply(_BACK)])


@pytest.mark.parametrize(("pour_layer", "pad_layer"), [(_FRONT, _BACK), (_BACK, _FRONT)])
def test_a_pad_off_the_pour_layer_gets_a_via(pour_layer: pcb_models.Layer, pad_layer: pcb_models.Layer) -> None:
    """A surface mount pad on the other side of the board from its pour is brought to it through a via."""
    request = _poured_request([_pad("J1", "VCC", 10.0, 10.0, pad_layer)], [_supply(pour_layer)])
    result = engine.route(request)
    assert result.failures == []
    assert len(result.vias) == 1
    assert {track.layer for track in result.tracks} == {pad_layer}
    assert _problems(request, result) == []
    without_copper = result.model_copy(update={"vias": [], "tracks": []})
    assert _problems(request, without_copper) == [router_models.ProblemKind.PLANE_VIA]


def test_a_pad_on_the_pour_layer_is_left_to_the_pour() -> None:
    """A pad on the front needs no copper of its own when the pour is on the front."""
    request = _poured_request([_pad("J1", "VCC", 10.0, 10.0, _FRONT)], [_supply(_FRONT)])
    result = engine.route(request)
    assert result.failures == []
    assert result.tracks == [] and result.vias == []
    assert _problems(request, result) == []


def test_a_through_hole_pad_on_the_pour_layer_needs_no_via() -> None:
    """It meets the pour by itself, also where no via could be placed."""
    pad = _pad("J1", "GND", 10.0, 10.0).model_copy(update={"layers": _BOTH, "drill": 0.4})
    no_vias = router_models.Keepout(outline=_box(0.0, 0.0, 30.0, 20.0), layers=_BOTH, no_tracks=False)
    plane = pcb_models.BoundingBox(min_x=1.5, min_y=2.0, max_x=28.0, max_y=18.0)
    request = _request([pad], [_GROUND], keepouts=[no_vias], plane_area=plane)
    result = engine.route(request)
    assert result.failures == []
    assert result.tracks == [] and result.vias == []
    assert _problems(request, result) == []


def test_two_plane_nets_with_pours_on_opposite_layers() -> None:
    """With ground on the back and the supply on the front, each net's pads on the far side get a via of their own net."""
    pad_list = [
        _pad("G1", "GND", 5.0, 5.0, _FRONT),
        _pad("G2", "GND", 25.0, 5.0, _BACK),
        _pad("V1", "VCC", 5.0, 15.0, _FRONT),
        _pad("V2", "VCC", 25.0, 15.0, _BACK),
    ]
    request = _poured_request(pad_list, [_GROUND, _supply(_FRONT)])
    result = engine.route(request)
    assert result.failures == []
    assert sorted(via.net for via in result.vias) == ["GND", "VCC"]
    assert _problems(request, result) == []


def test_pour_island_of_a_front_pour_is_joined() -> None:
    """A front pour cut in two by a front track is joined through the back layer."""
    pad_list = [_pad("V1", "VCC", 5.0, 10.0), _pad("V2", "VCC", 25.0, 10.0)]
    request = _poured_request(pad_list, [_supply(_FRONT), _OTHER_NET])
    work = session.Session(request)
    work.add_track(pcb_models.TrackSpec(net="B", layer=_FRONT, start=_point(15.0, 1.0), end=_point(15.0, 19.0), width=0.25))
    assert pour.join_islands(work, "VCC") is None
    assert {track.layer for track in work.tracks("VCC")} == {_FRONT, _BACK}
    assert len(work.vias("VCC")) == 2


def _join_that_adds_a_via(
    calls: list[str], adding_rounds: int
) -> collections.abc.Callable[..., str | None]:
    """A stand-in for ``pour.join_islands`` that adds copper for the net VCC in its first ``adding_rounds`` calls."""

    def join(work: session.Session, net: str, *, relaxed: bool = False) -> str | None:
        calls.append(net)
        if net == "VCC" and calls.count(net) <= adding_rounds:
            position = _point(5.0 + calls.count(net), 10.0)
            work.add_via(pcb_models.ViaSpec(net=net, position=position, drill=0.3, diameter=0.6))
        return None

    return join


def test_every_pour_is_joined_again_after_copper_was_added(monkeypatch: pytest.MonkeyPatch) -> None:
    """Copper added for one net can cut the other's pour, so all are visited until a round adds nothing."""
    calls: list[str] = []
    monkeypatch.setattr(pour, "join_islands", _join_that_adds_a_via(calls, 1))
    result = engine.route(_poured_request([], [_GROUND, _supply(_FRONT)]))
    assert calls == ["GND", "VCC", "GND", "VCC"]
    assert result.failures == []


def test_pours_that_never_settle_are_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    """The rounds are bounded."""
    monkeypatch.setattr(pour, "join_islands", _join_that_adds_a_via([], 1000))
    result = engine.route(_poured_request([], [_GROUND, _supply(_FRONT)]))
    assert [failure.net for failure in result.failures] == ["GND", "VCC"]


def test_a_track_is_not_added_twice() -> None:
    """The same stretch in either direction on the same layer is one track."""
    work = session.Session(_request([], [_OTHER_NET]))
    track = pcb_models.TrackSpec(net="B", layer=_FRONT, start=_point(5.0, 5.0), end=_point(9.0, 5.0), width=0.25)
    work.add_track(track)
    work.add_track(track.model_copy(update={"start": track.end, "end": track.start}))
    assert work.tracks("B") == [track]
    work.add_track(track.model_copy(update={"layer": _BACK}))
    assert len(work.tracks("B")) == 2


def test_a_request_without_the_optional_fields_dumps_without_them() -> None:
    """Boards that hash the dump of their request keep their hash: unused fields do not appear, used ones do."""
    plain = _request([], [_GROUND, _ROUTED_NET], keepouts=[_wall([_FRONT])]).model_dump(mode="json")
    assert not {"pour_areas", "plane_travel_cost"} & set(plain)
    assert all("pour_layer" not in net for net in plain["nets"])
    assert "no_pour" not in plain["keepouts"][0]
    area = pcb_models.BoundingBox(min_x=1.0, min_y=1.0, max_x=2.0, max_y=2.0)
    used = _request([], [_supply(_FRONT)], keepouts=[_wall([_FRONT]).model_copy(update={"no_pour": True})])
    used = used.model_copy(update={"pour_areas": {_FRONT: area}, "plane_travel_cost": {_FRONT: 1}})
    dumped = used.model_dump(mode="json")
    assert {"pour_areas", "plane_travel_cost"} <= set(dumped)
    assert dumped["nets"][0]["pour_layer"] == "F.Cu" and dumped["keepouts"][0]["no_pour"] is True


def _strip_session(keepouts: list[router_models.Keepout]) -> session.Session:
    """Two pads of a front pour with a foreign track between them that leaves only the strip below ``plane_area``."""
    plane = pcb_models.BoundingBox(min_x=1.5, min_y=5.0, max_x=28.0, max_y=18.0)
    strip = pcb_models.BoundingBox(min_x=1.5, min_y=1.0, max_x=28.0, max_y=18.0)
    request = _request([_pad("V1", "VCC", 5.0, 10.0), _pad("V2", "VCC", 25.0, 10.0)], [_supply(_FRONT), _OTHER_NET], keepouts=keepouts, plane_area=plane)
    request = request.model_copy(
        update={"plane_clearance": 0.3, "plane_min_width": 0.25, "plane_thermal_gap": 0.3, "pour_areas": {_FRONT: strip}}
    )
    work = session.Session(request)
    work.add_track(pcb_models.TrackSpec(net="B", layer=_FRONT, start=_point(15.0, 4.0), end=_point(15.0, 19.0), width=0.25))
    return work


def test_a_pour_joined_through_its_strip_outside_the_plane_area_gets_no_track() -> None:
    """The pour reaches further than the rectangle of the vias; its pieces are joined there."""
    work = _strip_session([])
    assert pour.join_islands(work, "VCC") is None
    assert work.tracks("VCC") == []


def test_a_no_pour_area_in_the_strip_cuts_the_pour() -> None:
    """With the strip closed to pours (tracks and vias still allowed) the two pads need a track."""
    closed = router_models.Keepout(
        outline=_box(14.0, 0.0, 16.0, 6.0), layers=[_FRONT], no_tracks=False, no_vias=False, no_pour=True
    )
    work = _strip_session([closed])
    assert pour.join_islands(work, "VCC") is None
    assert work.tracks("VCC")


###### PAD GEOMETRY ######


def _bounds(pad: router_models.RouterPad) -> tuple[float, float, float, float]:
    xs = [point.x for point in pad.copper]
    ys = [point.y for point in pad.copper]
    return (min(xs), min(ys), max(xs), max(ys))


def test_rotated_pad_geometry() -> None:
    """R_0603 pad 1 is 0.8 x 0.95 at local (-0.825, 0); turned by 90 degrees it is 0.95 wide and 0.8 tall below the centre."""
    mapping = [pcb_models.PadNet(pad="1", net="A")]
    result = pads.router_pads(_catalog().find(_RESISTOR), "R1", _point(10.0, 20.0), 90.0, base_models.BoardSide.FRONT, mapping)
    pad = next(entry for entry in result if entry.name == "1")
    assert (pad.connection.x, pad.connection.y) == pytest.approx((10.0, 19.175))
    assert _bounds(pad) == pytest.approx((9.525, 18.775, 10.475, 19.575))
    assert pad.layers == [_FRONT]
    assert pad.net == "A"


def test_back_side_pad_geometry() -> None:
    """On the back side the footprint is mirrored in y, as the KiCad build does, and the copper is on B.Cu."""
    mapping = [pcb_models.PadNet(pad="1", net="A")]
    result = pads.router_pads(_catalog().find(_RESISTOR), "R1", _point(10.0, 20.0), 0.0, base_models.BoardSide.BACK, mapping)
    pad = next(entry for entry in result if entry.name == "1")
    assert (pad.connection.x, pad.connection.y) == pytest.approx((9.175, 20.0))
    assert _bounds(pad) == pytest.approx((8.775, 19.525, 9.575, 20.475))
    assert pad.layers == [_BACK]

def test_back_side_pad_position_follows_kicad() -> None:
    """HTSSOP pad 1 is at (-2.862, 2.275) from the centre; KiCad puts it at (-2.862, -2.275) when the part is flipped."""
    mapping = [pcb_models.PadNet(pad="1", net="A")]
    result = pads.router_pads(_catalog().find(_HTSSOP), "U1", _point(20.0, 15.0), 0.0, base_models.BoardSide.BACK, mapping)
    pad = next(entry for entry in result if entry.name == "1")
    assert (pad.connection.x, pad.connection.y) == pytest.approx((20.0 - 2.862, 15.0 - 2.275), abs=0.01)


def test_exposed_pad_solderable_area_is_the_unnamed_mask_pad() -> None:
    """The HTSSOP land (pad 17, copper only) is solderable where the footprint's unnamed mask pad lies."""
    mapping = [pcb_models.PadNet(pad="17", net="GND")]
    result = pads.router_pads(_catalog().find(_HTSSOP), "U1", _point(20.0, 15.0), 0.0, base_models.BoardSide.FRONT, mapping)
    land = next(entry for entry in result if entry.name == "17")
    opening = shapely.geometry.Polygon([(point.x, point.y) for point in land.solderable])
    copper = shapely.geometry.Polygon([(point.x, point.y) for point in land.copper])
    assert copper.area == pytest.approx(3.4 * 5.0)
    assert opening.area == pytest.approx(2.46 * 2.31)
    assert opening.bounds == pytest.approx((20.0 - 1.23, 15.0 - 1.155, 20.0 + 1.23, 15.0 + 1.155))
    assert [entry.name for entry in result].count("") == 0


###### CHECKER ######


def test_checker_accepts_a_clean_result() -> None:
    """The reference result of the injection tests below has no problem."""
    request, result = _routed_pair()
    assert _problems(request, result) == []


def test_checker_finds_a_short() -> None:
    """A track of net B across the track of net A is a short."""
    request, result = _routed_pair()
    track = pcb_models.TrackSpec(net="B", layer=_FRONT, start=_point(15.0, 2.0), end=_point(15.0, 8.0), width=0.25)
    broken = result.model_copy(update={"tracks": [*result.tracks, track]})
    assert router_models.ProblemKind.SHORT in _problems(request, broken)


def test_checker_finds_an_open() -> None:
    """Removing the copper of net A leaves its pads unconnected."""
    request, result = _routed_pair()
    broken = result.model_copy(update={"tracks": [track for track in result.tracks if track.net != "A"]})
    assert router_models.ProblemKind.OPEN in _problems(request, broken)


def test_checker_finds_a_clearance_violation() -> None:
    """A track of net B 0.05 mm beside the track of net A is too close."""
    request, result = _routed_pair()
    track = pcb_models.TrackSpec(net="B", layer=_FRONT, start=_point(10.0, 5.3), end=_point(14.0, 5.3), width=0.25)
    broken = result.model_copy(update={"tracks": [*result.tracks, track]})
    assert router_models.ProblemKind.CLEARANCE in _problems(request, broken)


def test_checker_finds_a_via_on_a_solderable_area() -> None:
    """A via inside a pad's mask opening is rejected."""
    request, result = _routed_pair()
    via = pcb_models.ViaSpec(net="A", position=_point(5.0, 5.0), drill=0.3, diameter=0.6)
    broken = result.model_copy(update={"vias": [*result.vias, via]})
    assert router_models.ProblemKind.VIA_ON_SOLDERABLE_AREA in _problems(request, broken)


def test_checker_finds_a_track_outside_the_board_rules() -> None:
    """A track closer to the edge than the edge clearance is reported."""
    request, result = _routed_pair()
    track = pcb_models.TrackSpec(net="B", layer=_FRONT, start=_point(10.0, 0.2), end=_point(12.0, 0.2), width=0.25)
    broken = result.model_copy(update={"tracks": [*result.tracks, track]})
    assert router_models.ProblemKind.EDGE in _problems(request, broken)


def test_checker_finds_an_acute_angle() -> None:
    """Two tracks of one net meeting at 45 degrees (a turn of 135 degrees) are an acute angle."""
    request = _request([_pad("J1", "A", 5.0, 10.0), _pad("J2", "A", 5.0, 14.0)], [_ROUTED_NET])
    angle = math.radians(45.0)
    corner = _point(10.0, 10.0)
    tracks = [
        pcb_models.TrackSpec(net="A", layer=_FRONT, start=_point(5.0, 10.0), end=corner, width=0.25),
        pcb_models.TrackSpec(
            net="A",
            layer=_FRONT,
            start=corner,
            end=_point(10.0 - 5.0 * math.cos(angle), 10.0 + 5.0 * math.sin(angle)),
            width=0.25,
        ),
    ]
    result = router_models.RouterResult(
        tracks=tracks,
        vias=[],
        failures=[],
        statistics=router_models.RouterStatistics(lengths=[], via_count=0, runtime_seconds=0.0),
    )
    assert router_models.ProblemKind.ANGLE in _problems(request, result)


def test_a_full_keepout_forbids_the_pour_unless_it_says_otherwise() -> None:
    """A region without tracks and vias has no pour of the nets that are not exempt; ``no_pour`` overrides that, and an
    explicit False is kept in the dump."""
    full = _wall([_FRONT])
    assert full.forbids_pour("GND")
    assert not full.model_copy(update={"exempt_nets": ["GND"]}).forbids_pour("GND")
    assert not full.model_copy(update={"no_tracks": False}).forbids_pour("GND")
    allowed = full.model_copy(update={"no_pour": False})
    assert not allowed.forbids_pour("GND")
    assert allowed.model_dump(mode="json")["no_pour"] is False
