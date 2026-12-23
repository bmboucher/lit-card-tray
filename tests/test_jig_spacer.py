"""Tests of the test jig spacer: the geometry, the plan, the checks, the generated OpenSCAD source and the exported mesh."""

# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false
# (manifold3d and trimesh ship incomplete type information; the export test only calls them)

import itertools
import math
import pathlib
import re

import manifold3d
import numpy
import pytest
import trimesh

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.jig import build, checks, features, geometry, models, scad, spacer
from lit_card_tray.mechanical import mesh_io, openscad
from lit_card_tray.pcb.driver_board import testpoints

_PIN_COUNT = 32
_TEST_POINT_COUNT = 29
_PIN_PITCH_TOLERANCE = 0.01
_MINIMUM_PIN_PITCH = 2.54
_POSITION_TOLERANCE = 1e-6
_EXPECTED_VOLUME = 17144.3
"""Volume in mm3 of the part as designed; an STL without its cuts measures about 21660."""
_VOLUME_BAND = 5.0
_PROBE_SIZE = 0.2
_UNDERSIDE_INSERT_NAMES = ("S1", "S2", "S3", "S4", "M1", "M2")
_POCKET_FLOOR_INSERT_NAMES = ("H1", "H2", "H3", "H4")
_PIN_AXIS_Z = 4.0
_UNDERSIDE_HOLE_Z = 2.0
"""Height at which an underside hole is empty and, above its end at 3.5, the floor is solid at _ABOVE_UNDERSIDE_HOLE_Z."""
_ABOVE_UNDERSIDE_HOLE_Z = 5.0
_POCKET_FLOOR_HOLE_Z = 4.5
_BELOW_POCKET_FLOOR_HOLE_Z = 1.0
_SOLID_POINTS = ((2.0, 22.0, 4.0), (2.0, 22.0, 6.5), (68.0, 22.0, 4.0), (35.0, 20.0, 4.0), (35.0, 42.0, 6.5))
"""Points inside the left rim, the right rim, the floor and the back rim."""
_TP1 = testpoints.test_points()[0]
"""Test pad TP1 of the driver board, from the single table of test points; its pin stands at the board origin plus its place."""
_RELIEF_SIDE_PROBE_X = 0.5
"""Distance from the J1 tail relief at which the wall beside it must still be solid. A fixed point cannot do this: J1 moved
1.65 mm left in revision B, and the old probe at x 10 now lies inside the relief (x 8.75 to 11.75)."""
_RELIEF_PROBE_Y = 20.0
_RELIEF_PROBE_Z = 5.5
_SLOT_PROBE_Y = 1.0
_SLOT_PROBE_Z = (3.0, 6.5)
_THIN_GAP = 0.3
_SKIN_GAP = 0.5


@pytest.fixture(scope="module")
def plan() -> models.SpacerPlan:
    return spacer.build_plan()


def test_pins_cover_test_points_and_j5() -> None:
    pins = geometry.pogo_pins()
    assert len(pins) == _PIN_COUNT
    assert [pin.name for pin in pins[:_TEST_POINT_COUNT]] == [f"TP{number}" for number in range(1, _TEST_POINT_COUNT + 1)]
    assert [pin.name for pin in pins[_TEST_POINT_COUNT:]] == ["J5.1", "J5.2", "J5.3"]


def test_closest_pins_keep_the_pitch() -> None:
    pins = geometry.pogo_pins()
    closest = min(
        math.hypot(first.position.x - second.position.x, first.position.y - second.position.y)
        for first, second in itertools.combinations(pins, 2)
    )
    assert closest >= _MINIMUM_PIN_PITCH - _PIN_PITCH_TOLERANCE


def test_reliefs_and_inserts_as_listed() -> None:
    assert [relief.name for relief in geometry.reliefs()] == ["J1", "J2", "J3", "SJ1+SJ2+SJ3", "SJ4", "J4"]
    assert {relief.name: relief.kind for relief in geometry.reliefs()}["J4"] == models.ReliefKind.WIRES
    inserts = geometry.insert_holes()
    assert [hole.name for hole in inserts] == ["H1", "H2", "H3", "H4", "S1", "S2", "S3", "S4", "M1", "M2"]
    assert [hole.face for hole in inserts] == [models.InsertFace.POCKET_FLOOR] * 4 + [models.InsertFace.UNDERSIDE] * 6


def test_spacer_size_matches_specification() -> None:
    outline = geometry.spacer_outline()
    assert (outline.x_span.length, outline.y_span.length, geometry.spacer_height()) == pytest.approx((70.4, 44.0, 7.0))


def test_plan_has_a_guide_hole_and_counterbore_for_every_pin(plan: models.SpacerPlan) -> None:
    assert len(plan.pins) == _PIN_COUNT
    covered = sorted(name for slot in plan.counterbores for name in slot.pins)
    assert covered == sorted(pin.name for pin in plan.pins)


def test_close_counterbores_are_joined(plan: models.SpacerPlan) -> None:
    separate = [slot for slot in plan.counterbores if not slot.joins]
    for first, second in itertools.combinations(separate, 2):
        distance = math.hypot(first.centers[0].x - second.centers[0].x, first.centers[0].y - second.centers[0].y)
        assert distance >= spacer.JOIN_DISTANCE


def test_checks_pass(plan: models.SpacerPlan) -> None:
    assert checks.check_all(plan) == []
    assert checks.smallest_wall(plan).thickness >= constants.TEST_JIG_MIN_WALL


_NARROW_GUIDE_DIAMETER = 1.4


def test_pin_fit_passes_with_the_datasheet_values() -> None:
    assert checks.check_pin_fit() == []


def test_pin_fit_reports_a_guide_hole_narrower_than_the_pin(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(constants, "TEST_JIG_GUIDE_HOLE_DIAMETER", _NARROW_GUIDE_DIAMETER)
    problems = checks.check_pin_fit()
    assert len(problems) == 1
    assert "body" in problems[0]


def test_wall_check_reports_a_thin_wall(plan: models.SpacerPlan) -> None:
    pins = [pin.model_copy(deep=True) for pin in plan.pins]
    pins[0].position = pins[1].position.model_copy(update={"x": pins[1].position.x - 2.0})
    thin = plan.model_copy(update={"pins": pins, "counterbores": spacer.join_counterbores(pins)})
    reported = [(wall.first, wall.second) for wall in checks.walls(thin) if wall.thickness < constants.TEST_JIG_MIN_WALL]
    assert reported == [("guide TP1", "guide TP2")]
    assert len(checks.check_walls(thin)) == 1


def test_wall_check_reports_a_thin_wall_between_cavities_that_differ_in_z(plan: models.SpacerPlan) -> None:
    center = plan.inserts[-2].center  # M1, a blind hole
    relief_bottom = constants.TEST_JIG_INSERT_HOLE_DEPTH + _SKIN_GAP
    area = base_models.Rect(
        x_span=base_models.Span(start=center.x - 1.0, end=center.x + 1.0),
        y_span=base_models.Span(start=center.y - 1.0, end=center.y + 1.0),
    )
    relief = models.Relief(name="T", kind=models.ReliefKind.TAILS, area=area, depth=plan.floor_height - relief_bottom)
    thin = plan.model_copy(update={"reliefs": [*plan.reliefs, relief]})
    walls = {(wall.first, wall.second): wall.thickness for wall in checks.walls(thin)}
    assert walls[("insert M1", "relief T")] == pytest.approx(_SKIN_GAP)
    assert any("insert M1 and relief T" in problem for problem in checks.check_walls(thin))


def test_wall_check_reports_a_thin_skin_over_a_blind_hole(plan: models.SpacerPlan, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(constants, "TEST_JIG_INSERT_HOLE_DEPTH", plan.floor_height - 0.1)
    reported = {(wall.first, wall.second) for wall in checks.walls(plan) if wall.thickness < constants.TEST_JIG_MIN_WALL}
    expected = {(f"insert {name}", checks.POCKET_FLOOR_NAME) for name in _UNDERSIDE_INSERT_NAMES}
    expected |= {(f"insert {name}", checks.UNDERSIDE_NAME) for name in _POCKET_FLOOR_INSERT_NAMES}
    assert expected <= reported
    assert len(checks.check_walls(plan)) == len(reported)


def test_wall_check_reports_a_thin_skin_over_a_counterbore(plan: models.SpacerPlan, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(constants, "TEST_JIG_COUNTERBORE_DEPTH", plan.floor_height - 0.2)
    assert any(checks.POCKET_FLOOR_NAME in problem for problem in checks.check_walls(plan))


def test_wall_check_reports_a_thin_skin_under_a_relief(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(constants, "TEST_JIG_TAIL_RELIEF_DEPTH", constants.TEST_JIG_FLOOR_HEIGHT - 0.2)
    deep = spacer.build_plan()
    reported = {(wall.first, wall.second) for wall in checks.walls(deep) if wall.thickness < constants.TEST_JIG_MIN_WALL}
    assert {("relief J1", checks.UNDERSIDE_NAME), ("relief J2", checks.UNDERSIDE_NAME), ("relief J3", checks.UNDERSIDE_NAME)} <= reported
    assert not any(second == checks.UNDERSIDE_NAME and first == "relief J4" for first, second in reported)


def test_wall_check_does_not_exempt_a_front_relief_that_is_not_the_wire_slot(plan: models.SpacerPlan) -> None:
    area = base_models.Rect(
        x_span=base_models.Span(start=30.0, end=32.0), y_span=base_models.Span(start=plan.body.y_span.start + 0.1, end=10.0)
    )
    relief = models.Relief(name="T", kind=models.ReliefKind.TAILS, area=area, depth=plan.floor_height)
    cut = plan.model_copy(update={"reliefs": [*plan.reliefs, relief]})
    assert any("relief T and outer face" in problem for problem in checks.check_walls(cut))


def test_relief_check_reports_a_relief_outside_the_pocket(plan: models.SpacerPlan) -> None:
    assert checks.check_reliefs_in_pocket(plan) == []
    reliefs = [relief.model_copy(deep=True) for relief in plan.reliefs]
    reliefs[1].area.x_span.end = plan.pocket.x_span.end + 0.8
    notched = plan.model_copy(update={"reliefs": reliefs})
    assert checks.check_reliefs_in_pocket(notched) == [f"relief {reliefs[1].name} reaches beyond the pocket"]


def test_pins_are_at_the_absolute_positions_of_the_contacts(plan: models.SpacerPlan) -> None:
    positions = {pin.name: (pin.position.x, pin.position.y) for pin in plan.pins}
    assert positions["TP1"] == pytest.approx((constants.TEST_JIG_DUT_X + _TP1.x, _TP1.y), abs=_POSITION_TOLERANCE)
    assert positions["TP29"] == pytest.approx((61.0, 9.2), abs=_POSITION_TOLERANCE)
    assert positions["J5.3"] == pytest.approx((56.28, 37.2), abs=_POSITION_TOLERANCE)
    centers = {hole.name: (hole.center.x, hole.center.y) for hole in plan.inserts}
    assert centers["H1"] == pytest.approx((7.5, 3.5), abs=_POSITION_TOLERANCE)
    assert centers["H4"] == pytest.approx((62.9, 36.5), abs=_POSITION_TOLERANCE)
    assert [centers[f"S{number}"] for number in range(1, 5)] == [(2.8, 3.5), (67.6, 3.5), (2.8, 40.5), (67.6, 40.5)]
    assert centers["M2"] == pytest.approx((42.0, 26.0), abs=_POSITION_TOLERANCE)
    slot = next(relief for relief in plan.reliefs if relief.kind == models.ReliefKind.WIRES)
    assert (slot.area.x_span.start, slot.area.x_span.end) == pytest.approx((24.31, 46.09), abs=_POSITION_TOLERANCE)


def test_pin_check_reports_a_moved_missing_and_extra_pin(plan: models.SpacerPlan) -> None:
    assert checks.check_pin_positions(plan) == []
    pins = [pin.model_copy(deep=True) for pin in plan.pins]
    pins[0].position = pins[0].position.model_copy(update={"x": pins[0].position.x + 1.0})
    moved = checks.check_pin_positions(plan.model_copy(update={"pins": pins}))
    assert len(moved) == 1 and moved[0].startswith("pin TP1 is at")
    assert checks.check_pin_positions(plan.model_copy(update={"pins": plan.pins[1:]})) == ["contact TP1.1 has 0 pins, expected one"]
    extra = plan.pins[0].model_copy(update={"reference": "TP99"})
    assert checks.check_pin_positions(plan.model_copy(update={"pins": [*plan.pins, extra]})) == ["pin TP99 touches no surface contact"]


def test_pin_check_catches_a_mirrored_frame_in_the_geometry(monkeypatch: pytest.MonkeyPatch) -> None:
    def mirrored(x_front: float, y_front: float) -> base_models.BoardPoint:
        return base_models.BoardPoint(x=constants.TEST_JIG_DUT_X + constants.DRIVER_BOARD_WIDTH - x_front, y=constants.TEST_JIG_DUT_Y + y_front)

    monkeypatch.setattr(geometry, "dut_point", mirrored)
    assert any("pin TP1 is at" in problem for problem in checks.check_pin_positions(spacer.build_plan()))


def test_bridge_needs_a_positive_overlap() -> None:
    def relief(name: str, x_start: float, x_end: float, y_start: float, y_end: float) -> models.Relief:
        area = base_models.Rect(
            x_span=base_models.Span(start=x_start, end=x_end), y_span=base_models.Span(start=y_start, end=y_end)
        )
        return models.Relief(name=name, kind=models.ReliefKind.TAILS, area=area, depth=1.0)

    first = relief("A", 0.0, 2.0, 0.0, 2.0)
    touching = relief("B", 2.0, 4.0, 2.0 + _THIN_GAP, 4.0)
    assert spacer.join_reliefs([first, touching]) == [first, touching]
    beside = relief("C", 1.0, 3.0, 2.0 + _THIN_GAP, 4.0)
    assert [item.name for item in spacer.join_reliefs([first, beside])] == ["A", "C", "A+C"]


def test_thin_wall_between_corner_touching_reliefs_is_reported(plan: models.SpacerPlan) -> None:
    def relief(name: str, x_start: float, y_start: float) -> models.Relief:
        area = base_models.Rect(
            x_span=base_models.Span(start=x_start, end=x_start + 2.0), y_span=base_models.Span(start=y_start, end=y_start + 2.0)
        )
        return models.Relief(name=name, kind=models.ReliefKind.TAILS, area=area, depth=1.0)

    reliefs = spacer.join_reliefs([relief("A", 20.0, 20.0), relief("B", 22.0, 22.0 + _THIN_GAP)])
    thin = plan.model_copy(update={"reliefs": reliefs})
    walls = {(wall.first, wall.second): wall.thickness for wall in checks.walls(thin)}
    assert walls[("relief A", "relief B")] == pytest.approx(_THIN_GAP)


def test_counterbore_groups_are_ordered_by_first_member() -> None:
    def pin(number: int, x: float) -> models.PogoPin:
        point = base_models.BoardPoint(x=x, y=0.0)
        return models.PogoPin(reference=f"TP{number}", pad="1", net="N", position=point)

    far = 100.0
    close = spacer.JOIN_DISTANCE - 0.5
    # pins 0 and 3 are both close to pin 5, so they form one group that starts before the groups of pins 1 and 2
    pins = [pin(0, 0.0), pin(1, far), pin(2, 2 * far), pin(3, 2 * close), pin(4, 3 * far), pin(5, close)]
    firsts = [slot.pins[0] for slot in spacer.join_counterbores(pins)]
    assert firsts == ["TP0", "TP1", "TP2", "TP4"]
    assert spacer.join_counterbores(pins)[0].pins == ["TP0", "TP3", "TP5"]


def test_screw_check_passes_on_the_plan(plan: models.SpacerPlan) -> None:
    assert checks.check_screws(plan) == []


def test_screw_check_reports_a_short_blind_hole(plan: models.SpacerPlan, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(constants, "TEST_JIG_INSERT_HOLE_DEPTH", 2.0)
    problems = checks.check_screws(plan)
    for hole in plan.inserts:
        assert any(f"{hole.name} is not deeper than the screw's reach" in problem for problem in problems)
        assert any(f"{hole.name} is shallower than the insert" in problem for problem in problems)


def test_screw_check_reports_a_hole_that_opens_to_both_faces(plan: models.SpacerPlan, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(constants, "TEST_JIG_INSERT_HOLE_DEPTH", plan.floor_height)
    problems = checks.check_screws(plan)
    for hole in plan.inserts:
        assert f"insert hole {hole.name} opens to both faces" in problems


def test_screw_check_reports_a_thin_closed_end(plan: models.SpacerPlan, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(constants, "TEST_JIG_INSERT_HOLE_DEPTH", plan.floor_height - 0.2)
    problems = checks.check_screws(plan)
    assert len(problems) == len(plan.inserts)
    assert all("at its closed end" in problem for problem in problems)


def test_each_insert_hole_opens_to_one_face_only(plan: models.SpacerPlan) -> None:
    for feature in features.of_plan(plan):
        if feature.kind == features.FeatureKind.INSERT:
            assert feature.opens_top != feature.opens_bottom, feature.name
            assert (feature.z_start == 0.0) == feature.opens_bottom
            assert (feature.z_end == plan.floor_height) == feature.opens_top


def test_wall_check_reports_opposite_holes_that_meet(plan: models.SpacerPlan) -> None:
    inserts = [hole.model_copy(deep=True) for hole in plan.inserts]
    inserts[4].center = inserts[0].center  # S1 under H1: 3.5 + 3.5 mm in a 6 mm floor would make one through hole
    merged = plan.model_copy(update={"inserts": inserts})
    assert any("insert H1 and insert S1" in problem for problem in checks.check_walls(merged))


def test_scad_lists_every_pin_position_in_order(plan: models.SpacerPlan) -> None:
    source = scad.render_source(plan, build.BUILD_COMMAND)
    listed = _listed_points(source, "pins")
    assert list(itertools.chain(*listed)) == pytest.approx(list(itertools.chain(*((pin.position.x, pin.position.y) for pin in plan.pins))))
    assert "GENERATED FILE" in source
    assert build.BUILD_COMMAND in source


def test_scad_without_its_pins_list_is_detected(plan: models.SpacerPlan) -> None:
    source = scad.render_source(plan, build.BUILD_COMMAND)
    start = source.index("pins = [")
    end = source.index("];", start) + 2
    stripped = source[:start] + "pins = [];" + source[end:]
    assert _listed_points(stripped, "pins") == []
    assert _listed_points(stripped, "pins") != [(pin.position.x, pin.position.y) for pin in plan.pins]


def test_engraved_text_fits_on_the_rim(plan: models.SpacerPlan) -> None:
    assert scad.has_text(plan)
    assert constants.TEST_JIG_ENGRAVED_TEXT in scad.render_source(plan, build.BUILD_COMMAND)


def test_mesh_check_reports_wrong_bounds(plan: models.SpacerPlan) -> None:
    box = trimesh.creation.box(extents=(10.0, 10.0, 10.0))  # pyright: ignore[reportUnknownMemberType]
    problems = checks.check_mesh(box, plan)
    assert any("bound" in problem for problem in problems)


@pytest.mark.skipif(not openscad.is_available(), reason="OpenSCAD is not installed")
def test_export_is_watertight_with_the_planned_bounds(plan: models.SpacerPlan, tmp_path: pathlib.Path) -> None:
    scad_path = build.write_scad(plan, tmp_path)
    mesh = build.export_stl(scad_path, tmp_path / build.STL_NAME, tmp_path / "cache")
    assert checks.check_mesh(mesh, plan) == []
    assert mesh.is_watertight
    stored = mesh_io.read_3mf(tmp_path / "cache" / build.MESH_NAME)
    assert stored.volume > 0.0
    assert mesh.volume == pytest.approx(float(stored.volume))
    _assert_cuts_are_present(plan, tmp_path / build.STL_NAME)


def test_probe_cube_sees_a_missing_cut(plan: models.SpacerPlan) -> None:
    """A solid block with the planned size has none of the cuts, and the probes must say so."""
    block = trimesh.creation.box(
        extents=(plan.body.x_span.length, plan.body.y_span.length, plan.height),
        transform=trimesh.transformations.translation_matrix(
            (plan.body.x_span.center, plan.body.y_span.center, plan.height / 2)
        ),
    )
    solid = _manifold(block)
    assert _filled(solid, (plan.pins[0].position.x, plan.pins[0].position.y, _PIN_AXIS_Z))
    assert abs(float(solid.volume()) - _EXPECTED_VOLUME) > _VOLUME_BAND


###### PRIVATE ######


def _listed_points(source: str, name: str) -> list[tuple[float, float]]:
    """The entries of the ``name = [ ... ];`` position list of the OpenSCAD source, in order."""
    block = re.search(rf"^{name} = \[(.*?)\];", source, re.MULTILINE | re.DOTALL)
    assert block is not None
    entries = re.findall(r"^\s*\[([^\[\]]+)\],", block.group(1), re.MULTILINE)
    return [(float(entry.split(",")[0]), float(entry.split(",")[1])) for entry in entries]


def _manifold(mesh: trimesh.Trimesh) -> manifold3d.Manifold:
    vertices = numpy.asarray(mesh.vertices, dtype=numpy.float32)
    faces = numpy.asarray(mesh.faces, dtype=numpy.uint32)
    return manifold3d.Manifold(manifold3d.Mesh(vert_properties=vertices, tri_verts=faces))


def _filled(solid: manifold3d.Manifold, point: tuple[float, float, float]) -> bool:
    """Whether the solid has material in a small cube centred on the point."""
    probe = manifold3d.Manifold.cube((_PROBE_SIZE, _PROBE_SIZE, _PROBE_SIZE), center=True).translate(point)
    return not (solid ^ probe).is_empty()


def _assert_cuts_are_present(plan: models.SpacerPlan, stl_path: pathlib.Path) -> None:
    loaded = trimesh.load(stl_path)
    assert isinstance(loaded, trimesh.Trimesh)
    solid = _manifold(loaded)
    assert abs(float(solid.volume()) - _EXPECTED_VOLUME) < _VOLUME_BAND
    for pin in plan.pins:
        assert not _filled(solid, (pin.position.x, pin.position.y, _PIN_AXIS_Z)), f"guide hole of {pin.name} is missing"
    centers = {hole.name: hole.center for hole in plan.inserts}
    for name in _POCKET_FLOOR_INSERT_NAMES:
        x, y = centers[name].x, centers[name].y
        assert not _filled(solid, (x, y, _POCKET_FLOOR_HOLE_Z)), f"insert hole {name} is missing"
        assert _filled(solid, (x, y, _BELOW_POCKET_FLOOR_HOLE_Z)), f"insert hole {name} is not blind"
    for name in _UNDERSIDE_INSERT_NAMES:
        x, y = centers[name].x, centers[name].y
        assert not _filled(solid, (x, y, _UNDERSIDE_HOLE_Z)), f"insert hole {name} is missing"
        assert _filled(solid, (x, y, _ABOVE_UNDERSIDE_HOLE_Z)), f"insert hole {name} is not blind"
    slot = next(relief for relief in plan.reliefs if relief.kind == models.ReliefKind.WIRES)
    for z in _SLOT_PROBE_Z:
        assert not _filled(solid, (slot.area.x_span.center, _SLOT_PROBE_Y, z)), "the J4 wire slot is missing"
    for point in _SOLID_POINTS:
        assert _filled(solid, point), f"no material at {point}"
    tails = next(relief for relief in plan.reliefs if relief.kind == models.ReliefKind.TAILS).area
    beside = (tails.x_span.start - _RELIEF_SIDE_PROBE_X, _RELIEF_PROBE_Y, _RELIEF_PROBE_Z)
    assert _filled(solid, beside), f"no material beside the J1 tail relief at {beside}"
    inside = (tails.x_span.center, _RELIEF_PROBE_Y, _RELIEF_PROBE_Z)
    assert not _filled(solid, inside), f"the J1 tail relief is missing at {inside}"
