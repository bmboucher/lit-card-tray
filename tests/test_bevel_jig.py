"""Tests of the bevel sanding jig: the plan, the checks, the generated OpenSCAD source and the exported meshes."""

# pyright: reportUnknownMemberType=false, reportUnknownArgumentType=false, reportUnknownVariableType=false
# (manifold3d and trimesh ship incomplete type information)

import math
import pathlib
import re
from collections.abc import Callable

import pytest
import trimesh

from lit_card_tray import constants
from lit_card_tray.bevel_jig import (
    angle_checks,
    assembly,
    build,
    checks,
    hole_checks,
    label_checks,
    mesh_checks,
    models,
    plan,
    reference,
    scad,
)
from lit_card_tray.mechanical import export, openscad, paths, scad_dimensions, solids

_ANGLES = (25.0, 30.0, 35.0, 40.0, 45.0)


@pytest.fixture(scope="module")
def jig() -> models.JigPlan:
    return plan.build_plan()


@pytest.fixture(scope="module")
def meshes(jig: models.JigPlan, tmp_path_factory: pytest.TempPathFactory) -> dict[models.Part, trimesh.Trimesh]:
    """The five parts and the two words as OpenSCAD exports them."""
    if not openscad.is_available():
        pytest.skip("OpenSCAD is not installed")
    root = tmp_path_factory.mktemp("bevel_jig")
    dirs = build.OutputDirs(cad=root / "cad", stl=root / "stl", renders=root / "renders", cache=root / "cache")
    return build.export_parts(build.write_scad(jig, dirs.cad), dirs)


@pytest.fixture(scope="module")
def shapes() -> reference.Shapes:
    """The plain references of the texts, against which the checks compare them."""
    if not openscad.is_available():
        pytest.skip("OpenSCAD is not installed")
    return reference.export_shapes()


###### Plan ######


def test_pivot_and_tip_heights(jig: models.JigPlan) -> None:
    assert jig.pivot == pytest.approx((52.611, -6.553), abs=1e-3)
    assert jig.pivot_height == pytest.approx(7.970, abs=1e-3)
    heights = [jig.to_base(angle, jig.finished_length, 0.0)[1] for angle in jig.angles]
    assert heights == pytest.approx([0.091, 0.0, -0.030, 0.0, 0.091], abs=1e-3)


def test_index_holes(jig: models.JigPlan) -> None:
    assert tuple(hole.angle for hole in jig.index_holes) == _ANGLES
    for hole in jig.index_holes:
        assert math.dist((hole.x, hole.z), (0.0, jig.pivot_hole_height)) == pytest.approx(58.03, abs=0.01)
        screw_x, screw_z = jig.to_base(hole.angle, *jig.index_insert)
        assert (hole.x, hole.z) == pytest.approx((screw_x, screw_z + 0.2))
    assert jig.hole_lift == pytest.approx(0.2)
    assert jig.pivot_hole_height == pytest.approx(jig.pivot_height + 0.2)
    pitches = [math.dist((first.x, first.z), (second.x, second.z))
               for first, second in zip(jig.index_holes, jig.index_holes[1:])]
    assert pitches == pytest.approx([5.06] * 4, abs=0.01)


def test_stop_bars_and_spring(jig: models.JigPlan) -> None:
    assert jig.stop_bar_fine.front_u == pytest.approx(0.0)
    assert jig.stop_bar_coarse.front_u == pytest.approx(-0.3)
    assert (jig.spring.beam_underside_v, jig.spring.bump_top_v) == pytest.approx((3.6, 2.4))
    assert jig.base.outer_width == pytest.approx(89.6)


def test_base_outline(jig: models.JigPlan) -> None:
    assert jig.base.top_z == pytest.approx(53.6)
    layers = jig.base.top_z / constants.PRINT_LAYER_HEIGHT
    assert layers == pytest.approx(round(layers))
    corners = [(-95.0, 1.5), (8.0, 1.5), (8.0, 12.0), (-26.0, 53.6), (-95.0, 53.6)]
    for actual, expected in zip(jig.base.cheek_corners, corners, strict=True):
        assert actual == pytest.approx(expected)
    assert jig.base.cross_bar.vertical == pytest.approx((45.6, 53.6))
    assert checks.base_overhang(jig) == pytest.approx(math.degrees(math.atan(34.0 / 41.6)), abs=1e-6)


def test_screws_and_insert_holes(jig: models.JigPlan) -> None:
    assert len(jig.screws) == len(jig.insert_holes) == 8
    diameters = {hole.face: hole.diameter for hole in jig.insert_holes}
    assert diameters[models.HoleFace.REFERENCE] == constants.INSERT_HOLE_DIAMETER_VERTICAL
    assert diameters[models.HoleFace.POSITIVE_SIDE] == constants.INSERT_HOLE_DIAMETER_HORIZONTAL


###### Plan checks ######


def test_every_check_passes(jig: models.JigPlan) -> None:
    results = checks.check_all(jig)
    assert [result.line for result in results if not result.passed] == []
    assert len({result.name for result in results}) == 11
    assert all(result.line.startswith("[PASS] ") for result in results)


def test_a_moved_pivot_lifts_the_tip(jig: models.JigPlan) -> None:
    moved = jig.model_copy(update={"pivot": (jig.pivot[0], jig.pivot[1] + 1.0)})
    result = checks.check_tip(moved)
    assert not result.passed and result.line.startswith("[FAIL] ")


def test_swapped_bar_widths_reverse_the_fine_pass(jig: models.JigPlan) -> None:
    swapped = jig.model_copy(update={
        "stop_bar_coarse": jig.stop_bar_coarse.model_copy(update={"width": jig.stop_bar_fine.width}),
        "stop_bar_fine": jig.stop_bar_fine.model_copy(update={"width": jig.stop_bar_coarse.width}),
    })
    assert len(checks.check_fine_cut(swapped).problems) == len(_ANGLES)


def test_a_low_nose_meets_the_paper(jig: models.JigPlan) -> None:
    profile = [(58.0, 0.0) if point == (53.0, 0.0) else point for point in jig.carrier_profile]
    assert not checks.check_paper_clearance(jig.model_copy(update={"carrier_profile": profile})).passed


def test_a_cross_bar_moved_forward_meets_the_carrier(jig: models.JigPlan) -> None:
    bar = models.Rect(horizontal=(-45.0, -35.0), vertical=(20.0, 53.4))
    base = jig.base.model_copy(update={"cross_bar": bar})
    assert not checks.check_cross_bar(jig.model_copy(update={"base": base})).passed


def test_index_holes_too_close_are_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(constants, "BEVEL_JIG_ANGLES", (25.0, 28.0, 31.0, 34.0, 37.0))
    assert any("between neighbouring index holes" in problem
               for problem in checks.check_index_holes(plan.build_plan()).problems)


def test_index_holes_near_the_edge_are_reported(jig: models.JigPlan) -> None:
    near_edge = jig.base.model_copy(update={"top_corner_x": -44.0})
    assert any("cheek outline" in problem
               for problem in checks.check_index_holes(jig.model_copy(update={"base": near_edge})).problems)


@pytest.mark.parametrize(
    ("update", "wording"),
    [({"strip": models.Rect(horizontal=(-95.0, 8.0), vertical=(1.5, 8.0))}, "pivot counterbore")],
)
def test_cheek_margins(jig: models.JigPlan, update: dict[str, object], wording: str) -> None:
    spoiled = jig.model_copy(update={"base": jig.base.model_copy(update=update)})
    assert any(wording in problem for problem in checks.check_index_holes(spoiled).problems)


def test_a_flat_slope_overhangs_too_far(jig: models.JigPlan) -> None:
    base = jig.base.model_copy(update={"top_corner_x": -60.0})
    assert checks.base_overhang(jig.model_copy(update={"base": base})) > constants.BEVEL_JIG_OVERHANG_LIMIT


def test_the_report_gives_the_length_with_the_carrier_centred(jig: models.JigPlan) -> None:
    detail = checks.check_tip(jig).detail
    assert "with the carrier pressed down" in detail
    assert "no limit" in detail and "25: 57.889" in detail


def test_the_former_stop_bars_have_thin_walls(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(constants, "BEVEL_JIG_LEDGE_U", (-12.0, -6.0))
    monkeypatch.setattr(constants, "BEVEL_JIG_FINE_BAR_WIDTH", 6.0)
    monkeypatch.setattr(constants, "BEVEL_JIG_COARSE_BAR_WIDTH", 5.7)
    monkeypatch.setattr(constants, "BEVEL_JIG_STOP_SCREW_U", -3.0)
    problems = checks.check_counterbore_walls(plan.build_plan()).problems
    assert any("0.400 beside a counterbore of the coarse stop bar" in problem for problem in problems)


def test_the_former_carrier_width_leaves_thin_spring_blocks(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(constants, "BEVEL_JIG_CARRIER_WIDTH", 76.0)
    monkeypatch.setattr(constants, "BEVEL_JIG_SPRING_SCREW_Y", 35.0)
    problems = checks.check_counterbore_walls(plan.build_plan()).problems
    assert problems == ["wall of 0.700 beside a counterbore of the spring bar"]


def test_a_thick_floor_leaves_too_little_thread(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(constants, "BEVEL_JIG_SCREW_FLOOR", 1.9)
    problems = checks.check_screws(plan.build_plan()).problems
    assert len(problems) == 2 and all(problem.startswith(("pivot", "index")) for problem in problems)


def test_an_insert_hole_near_a_face_or_another_hole_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(constants, "BEVEL_JIG_SPRING_SCREW_Y", 36.6)
    assert any("outer face" in problem for problem in checks.check_insert_walls(plan.build_plan()).problems)
    monkeypatch.setattr(constants, "BEVEL_JIG_SPRING_SCREW_Y", 35.3)
    monkeypatch.setattr(constants, "BEVEL_JIG_SPRING_U", -4.15)
    monkeypatch.setattr(constants, "BEVEL_JIG_STOP_SCREW_Y", 34.0)
    assert any("stop bar insert" in problem and "spring bar insert" in problem
               for problem in checks.check_insert_walls(plan.build_plan()).problems)


@pytest.mark.parametrize(
    ("update", "wording"),
    [
        ({"bump_height": 0.8}, "deflected only"),
        ({"height": 5.8, "bump_height": 1.0}, "clears the thickest"),
        ({"span": 40.0}, "bending stress"),
    ],
)
def test_spring_check(jig: models.JigPlan, update: dict[str, float], wording: str) -> None:
    spoiled = jig.model_copy(update={"spring": jig.spring.model_copy(update=update)})
    assert any(wording in problem for problem in checks.check_spring(spoiled).problems)


@pytest.mark.parametrize(
    ("update", "wording"),
    [({"sheet_width": 63.8}, "play"), ({"blank_length": 56.0}, "not past the nose")],
)
def test_blank_fit_check(jig: models.JigPlan, update: dict[str, float], wording: str) -> None:
    assert any(wording in problem for problem in checks.check_blank_fit(jig.model_copy(update=update)).problems)


def test_narrow_cheeks_are_reported(jig: models.JigPlan) -> None:
    base = jig.base.model_copy(update={"cheek_thickness": 3.0})
    assert not checks.check_footprint(jig.model_copy(update={"base": base})).passed


###### Source and files ######


def test_source_has_parameters_parts_and_labels(jig: models.JigPlan) -> None:
    source = scad.render_source(jig, build.BUILD_COMMAND)
    assert "GENERATED FILE" in source
    assert build.BUILD_COMMAND in source
    assert "face_hole_diameter = 2.8;" in source
    assert "side_hole_diameter = 2.9;" in source
    for part in models.Part:
        assert f'if (part == "{part.value}")' in source
    for angle in _ANGLES:
        assert f'"{angle:g}", [' in source


def test_outputs_lie_beside_the_other_parts() -> None:
    dirs = build.OutputDirs()
    assert (dirs.cad, dirs.stl, dirs.renders) == (paths.CAD_DIR, paths.STL_DIR, paths.RENDER_DIR)


def test_committed_source_is_up_to_date(jig: models.JigPlan) -> None:
    on_disk = (paths.CAD_DIR / build.SCAD_NAME).read_bytes().decode("utf-8")
    assert on_disk.replace("\r\n", "\n") == scad.render_source(jig, build.BUILD_COMMAND)


def test_the_jig_constants_stay_out_of_the_tray_dimensions() -> None:
    assert "BEVEL_JIG" not in scad_dimensions.render_dimensions(paths.PCB_DIR)


def test_tray_export_keeps_the_jig_stls(tmp_path: pathlib.Path) -> None:
    stl_dir = tmp_path / "stl"
    cache_dir = tmp_path / "cache"
    stl_dir.mkdir()
    cache_dir.mkdir()
    kept = [stl_dir / build.stl_name(part) for part in models.Part]
    former_piece = stl_dir / "bevel_jig_former_part.stl"
    for path in (*kept, former_piece):
        path.write_bytes(b"")
    assert export.remove_stale_files(stl_dir, cache_dir) == [former_piece]
    assert all(path.is_file() for path in kept)


###### Meshes ######


def test_the_base_is_exported_upside_down(jig: models.JigPlan, meshes: dict[models.Part, trimesh.Trimesh]) -> None:
    on_bed = meshes[models.Part.BASE].vertices[meshes[models.Part.BASE].vertices[:, 2] < 1e-4]
    assert on_bed[:, 0].max() == pytest.approx(jig.base.top_corner_x)
    assembled = assembly.placed(jig, models.Part.BASE, meshes[models.Part.BASE], 30.0)
    assert assembled.bounds[:, 2] == pytest.approx((0.0, jig.base.top_z))


def test_mesh_checks_pass(
    jig: models.JigPlan, meshes: dict[models.Part, trimesh.Trimesh], shapes: reference.Shapes
) -> None:
    assert [result.line for result in mesh_checks.check_all(jig, meshes, shapes) if not result.passed] == []


def test_part_check_reports_a_wrong_or_split_part(
    jig: models.JigPlan, meshes: dict[models.Part, trimesh.Trimesh]
) -> None:
    far = meshes[models.Part.STOP_BAR_FINE].copy()
    far.apply_translation((0.0, 0.0, 20.0))
    split = trimesh.util.concatenate([meshes[models.Part.STOP_BAR_FINE], far])
    assert isinstance(split, trimesh.Trimesh)
    problems = mesh_checks.check_parts(jig, {**meshes, models.Part.STOP_BAR_FINE: split}).problems
    assert any("2 separate solids" in problem for problem in problems)
    assert any("bound z" in problem for problem in problems)


def test_assembly_check_reports_interference(
    jig: models.JigPlan, meshes: dict[models.Part, trimesh.Trimesh]
) -> None:
    raised = meshes[models.Part.CARRIER].copy()
    raised.apply_translation((0.0, 0.5, 0.0))
    problems = mesh_checks.check_assembly(jig, {**meshes, models.Part.CARRIER: raised}).problems
    assert any("base and carrier overlap" in problem for problem in problems)


def test_assembly_check_reports_a_part_below_the_paper(
    jig: models.JigPlan, meshes: dict[models.Part, trimesh.Trimesh]
) -> None:
    moved = jig.model_copy(update={"pivot_height": jig.pivot_height - 2.0})
    problems = mesh_checks.check_assembly(moved, meshes).problems
    assert any("below the paper" in problem for problem in problems)


def test_the_stop_bar_touches_the_sheet(jig: models.JigPlan, meshes: dict[models.Part, trimesh.Trimesh]) -> None:
    for grit in models.Grit:
        parts = assembly.assembled(jig, meshes, grit, 30.0)
        assert solids.min_gap(parts[grit.part], assembly.sheet_solid(jig, grit, 30.0)) == pytest.approx(0.0, abs=1e-3)


###### Holes of the exported parts ######


def test_the_holes_are_where_the_plan_needs_them(
    jig: models.JigPlan, meshes: dict[models.Part, trimesh.Trimesh]
) -> None:
    base = assembly.placed(jig, models.Part.BASE, meshes[models.Part.BASE], 35.0)
    for side in (1.0, -1.0):
        holes = hole_checks.measure_cheek(jig, base, side)
        assert holes is not None
        assert holes.pivot == pytest.approx((0.0, jig.pivot_height + 0.2), abs=1e-3)
        for angle, center in zip(_ANGLES, holes.index, strict=True):
            screw_x, screw_z = jig.to_base(angle, *jig.index_insert)
            assert center == pytest.approx((screw_x, screw_z + 0.2), abs=1e-3)


def test_each_leader_joins_its_number_to_its_hole(
    jig: models.JigPlan, meshes: dict[models.Part, trimesh.Trimesh], shapes: reference.Shapes) -> None:
    base = assembly.placed(jig, models.Part.BASE, meshes[models.Part.BASE], 35.0)
    for side in (1.0, -1.0):
        holes = hole_checks.measure_cheek(jig, base, side)
        assert holes is not None
        depth = angle_checks.engraving_depth(base, side)
        assert depth is not None and depth == pytest.approx(0.4, abs=0.001)
        found = angle_checks.measure_engraving(jig, base, side, holes, depth, shapes)
        assert not isinstance(found, str), found
        assert found.wrong == []
        assert found.mismatch < 0.01
        assert found.narrowest_leader == pytest.approx(0.8, abs=0.1) and found.nearer > 0.0
        assert found.digit_height >= 7.0
        assert found.outline >= 2.5 and found.belly >= 2.5
        assert found.between_numbers >= 1.5 and found.between_leaders >= 1.0
        assert found.leader_to_number >= 1.0 and found.leader_to_hole >= 1.0
        assert found.reach <= 1.5


def test_swapped_angle_labels_are_reported(
    jig: models.JigPlan,
    tmp_path: pathlib.Path,
    meshes: dict[models.Part, trimesh.Trimesh],
    shapes: reference.Shapes,
) -> None:
    labels = list(jig.angle_labels)
    labels[0], labels[4] = (
        labels[0].model_copy(update={"angle": labels[4].angle}),
        labels[4].model_copy(update={"angle": labels[0].angle}),
    )
    problems = _angle_problems(jig.model_copy(update={"angle_labels": labels}), tmp_path, meshes, shapes)
    assert any("25 is joined to the hole of 45" in problem for problem in problems)


@pytest.mark.parametrize(
    ("old", "new", "wording"),
    [
        ('"45", [', '"25", [', "the number at the place of 45 does not read as 45"),
        ("text(label[2],", "scale([side > 0 ? -1 : 1, 1, 1]) text(label[2],", "+y cheek: the number at the place of"),
        ("side * text_depth;", "side * (text_depth + 0.2);", "not at the planned depth: 0.600"),
        ("leader_width = 0.8;", "leader_width = 0.2;", "leaders 0.20 to 0.20 wide"),
    ],
)
def test_a_wrong_engraving_is_reported(
    jig: models.JigPlan,
    tmp_path: pathlib.Path,
    old: str,
    new: str,
    wording: str,
    meshes: dict[models.Part, trimesh.Trimesh],
    shapes: reference.Shapes,
) -> None:
    broken = _broken(jig, lambda source: source.replace(old, new), tmp_path, meshes, models.Part.BASE)
    problems = angle_checks.check_angle_labels(jig, broken, shapes).problems
    assert any(wording in problem for problem in problems), problems
    if old == "text(label[2],":
        assert not any(problem.startswith("-y") for problem in problems), problems


@pytest.mark.parametrize(
    ("old", "new", "wording"),
    [
        ("text(label, size", "mirror([1, 0, 0]) text(label, size", "does not read as"),
        ('stop_bar_text(coarse_front_u, "COARSE")', 'stop_bar_text(coarse_front_u, "SCARCE")', "does not read as"),
        ("front_u) / 2, 0, bar_height]) rotate", "front_u) / 2, 2.2, bar_height]) rotate", "off centre by"),
    ],
)
def test_a_word_read_or_placed_wrongly_is_reported(
    jig: models.JigPlan,
    tmp_path: pathlib.Path,
    old: str,
    new: str,
    wording: str,
    meshes: dict[models.Part, trimesh.Trimesh],
    shapes: reference.Shapes,
) -> None:
    words = (models.Part.STOP_BAR_COARSE_TEXT, models.Part.STOP_BAR_FINE_TEXT)
    broken = _broken(jig, lambda source: source.replace(old, new), tmp_path, meshes, *words)
    problems = label_checks.check_labels(jig, broken, shapes).problems
    assert any(problem.startswith("COARSE") and wording in problem for problem in problems), problems


def test_crossing_leaders_are_reported(
    jig: models.JigPlan,
    tmp_path: pathlib.Path,
    meshes: dict[models.Part, trimesh.Trimesh],
    shapes: reference.Shapes,
) -> None:
    labels = list(jig.angle_labels)
    labels[1], labels[2] = (
        labels[1].model_copy(update={"start": labels[2].start}),
        labels[2].model_copy(update={"start": labels[1].start}),
    )
    problems = _angle_problems(jig.model_copy(update={"angle_labels": labels}), tmp_path, meshes, shapes)
    assert any("4 separate leaders" in problem and "cross" in problem for problem in problems)


def test_a_number_near_the_outline_is_reported(
    jig: models.JigPlan,
    tmp_path: pathlib.Path,
    meshes: dict[models.Part, trimesh.Trimesh],
    shapes: reference.Shapes,
) -> None:
    labels = list(jig.angle_labels)
    labels[2] = labels[2].model_copy(update={"number": (-87.6, labels[2].number[1])})
    problems = _angle_problems(jig.model_copy(update={"angle_labels": labels}), tmp_path, meshes, shapes)
    assert any("margin to the cheek outline only" in problem for problem in problems)


def test_a_base_without_cheek_openings_is_reported(
    jig: models.JigPlan, tmp_path: pathlib.Path, meshes: dict[models.Part, trimesh.Trimesh]
) -> None:
    def no_openings(source: str) -> str:
        return source.replace("            cheek_openings(side);\n", "")

    broken = _broken(jig, no_openings, tmp_path, meshes, models.Part.BASE)
    problems = hole_checks.check_screws_and_inserts(jig, broken).problems
    for screw in ("pivot screw", "index screw"):
        assert any(screw in problem and "shank meets the base" in problem for problem in problems)
        assert any(screw in problem and "head and driver meets the base" in problem for problem in problems)
    assert not any("stop bar screw" in problem or "spring bar screw" in problem for problem in problems)
    assert any("does not have one pivot hole" in problem for problem in
               hole_checks.check_cheek_holes(jig, broken).problems)


def test_counterbores_cut_from_the_inner_face_are_reported(
    jig: models.JigPlan, tmp_path: pathlib.Path, meshes: dict[models.Part, trimesh.Trimesh]
) -> None:
    def from_inside(source: str) -> str:
        source = source.replace("floor_y = cheek_inner(side) + side * screw_floor;",
                                "floor_y = cheek_outer(side) - side * screw_floor;")
        return source.replace("floor_y, open_y, counterbore_diameter", "floor_y, through_y, counterbore_diameter")

    broken = _broken(jig, from_inside, tmp_path, meshes, models.Part.BASE)
    problems = hole_checks.check_screws_and_inserts(jig, broken).problems
    for screw in ("pivot screw", "index screw"):
        assert any(screw in problem and "head and driver meets the base" in problem for problem in problems)
        assert any(screw in problem and "missing under the head" in problem for problem in problems)
    assert not any("stop bar screw" in problem or "spring bar screw" in problem for problem in problems)


def test_a_carrier_without_insert_holes_is_reported(
    jig: models.JigPlan, tmp_path: pathlib.Path, meshes: dict[models.Part, trimesh.Trimesh]
) -> None:
    def no_inserts(source: str) -> str:
        return re.sub(r"(side_inserts|face_inserts) = \[.*\];", r"\1 = [];", source)

    broken = _broken(jig, no_inserts, tmp_path, meshes, models.Part.CARRIER)
    problems = hole_checks.check_screws_and_inserts(jig, broken).problems
    for hole in jig.insert_holes:
        assert any(hole.name in problem and "of plastic in it" in problem for problem in problems)
    assert any("shank meets the carrier" in problem for problem in problems)


def test_holes_not_raised_by_the_play_are_reported(
    jig: models.JigPlan, tmp_path: pathlib.Path, meshes: dict[models.Part, trimesh.Trimesh]
) -> None:
    lowered = [hole.model_copy(update={"z": hole.z - 0.2}) for hole in jig.index_holes]
    centred = jig.model_copy(update={"hole_lift": 0.0, "index_holes": lowered})
    broken = _export(scad.render_source(centred, build.BUILD_COMMAND), tmp_path, meshes, models.Part.BASE)
    problems = hole_checks.check_screws_and_inserts(jig, broken).problems
    assert any("does not rest on the bottom of its hole" in problem for problem in problems)
    measured = hole_checks.check_cheek_holes(jig, broken).problems
    assert any("from the insert" in problem for problem in measured)
    assert any("pivot hole" in problem for problem in measured)


def test_a_low_top_and_a_raised_cross_bar_are_reported(
    jig: models.JigPlan, tmp_path: pathlib.Path, meshes: dict[models.Part, trimesh.Trimesh]
) -> None:
    low = jig.model_copy(update={"base": jig.base.model_copy(update={"top_z": 53.0})})
    broken = _export(scad.render_source(low, build.BUILD_COMMAND), tmp_path / "low", meshes, models.Part.BASE)
    assert any("flat top edge" in problem for problem in hole_checks.check_cheek_holes(low, broken).problems)

    bar = models.Rect(horizontal=jig.base.cross_bar.horizontal, vertical=(1.5, 9.5))
    moved = jig.model_copy(update={"base": jig.base.model_copy(update={"cross_bar": bar})})
    broken = _export(scad.render_source(moved, build.BUILD_COMMAND), tmp_path / "bar", meshes, models.Part.BASE)
    problems = mesh_checks.check_print_orientation(moved, broken).problems
    assert any("cross bar is not on the bed" in problem for problem in problems)


###### Words of the stop bars ######


def test_the_bars_are_flat_and_the_words_stand_on_them(
    meshes: dict[models.Part, trimesh.Trimesh], shapes: reference.Shapes
) -> None:
    for grit in models.Grit:
        bar, words = meshes[grit.part], meshes[grit.text_part]
        assert bar.bounds[:, 2] == pytest.approx((0.0, 5.0))
        assert words.bounds[:, 2] == pytest.approx((5.0, 5.6))
        measured = label_checks.measure_label(bar, words, shapes[grit.label])
        assert measured is not None
        assert measured.letters == len(grit.label)
        assert measured.mismatch < 0.01 and max(measured.off_along, measured.off_across) <= 0.5
        assert measured.cap_height == pytest.approx(5.5, abs=0.3)
        assert measured.edge_margin >= 0.8 and measured.screw_margin >= 1.0


@pytest.mark.parametrize(
    ("old", "new", "wording"),
    [
        ("bar_text_size = 5.756;", "bar_text_size = 8.5;", "from a long edge"),
        ("front_u) / 2, 0, bar_height]) rotate", "front_u) / 2, 0, bar_height - 0.3]) rotate", "sunk into the bar"),
        ("front_u) / 2, 0, bar_height]) rotate", "front_u) / 2, 0, bar_height + 0.3]) rotate", "floats 0.300"),
    ],
)
def test_a_wrong_word_is_reported(
    jig: models.JigPlan,
    tmp_path: pathlib.Path,
    old: str,
    new: str,
    wording: str,
    meshes: dict[models.Part, trimesh.Trimesh], shapes: reference.Shapes) -> None:
    broken = _broken(jig, lambda source: source.replace(old, new), tmp_path, meshes, models.Part.STOP_BAR_COARSE_TEXT,
                     models.Part.STOP_BAR_FINE_TEXT)
    problems = label_checks.check_labels(jig, broken, shapes).problems
    for grit in models.Grit:
        assert any(problem.startswith(grit.label) and wording in problem for problem in problems)


###### Helpers ######


def _export(
    source: str, folder: pathlib.Path, good: dict[models.Part, trimesh.Trimesh], *changed: models.Part
) -> dict[models.Part, trimesh.Trimesh]:
    """The good meshes with the ``changed`` parts replaced by those of a source text, as OpenSCAD exports them."""
    dirs = build.OutputDirs(cad=folder, stl=folder / "stl", renders=folder / "renders", cache=folder / "cache")
    (folder / "stl").mkdir(parents=True)
    scad_path = folder / build.SCAD_NAME
    scad_path.write_text(source, encoding="utf-8")
    return {**good, **build.export_parts(scad_path, dirs, changed)}


def _broken(
    jig: models.JigPlan,
    spoil: Callable[[str], str],
    folder: pathlib.Path,
    good: dict[models.Part, trimesh.Trimesh],
    *changed: models.Part,
) -> dict[models.Part, trimesh.Trimesh]:
    source = scad.render_source(jig, build.BUILD_COMMAND)
    spoiled = spoil(source)
    assert spoiled != source
    return _export(spoiled, folder, good, *changed)


def _angle_problems(
    spoiled: models.JigPlan, folder: pathlib.Path, good: dict[models.Part, trimesh.Trimesh], shapes: reference.Shapes
) -> list[str]:
    """What the check of the engraved angles reports for the base of a spoiled plan."""
    broken = _export(scad.render_source(spoiled, build.BUILD_COMMAND), folder, good, models.Part.BASE)
    return angle_checks.check_angle_labels(spoiled, broken, shapes).problems
