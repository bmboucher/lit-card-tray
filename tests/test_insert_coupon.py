"""Tests of the insert fit coupon: the plan, the checks, the generated OpenSCAD source and the exported mesh."""

# pyright: reportUnknownMemberType=false, reportUnknownArgumentType=false
# (trimesh ships incomplete type information)

import pathlib

import pytest
import trimesh

from lit_card_tray import constants
from lit_card_tray.coupon import build, checks, models, plan, scad
from lit_card_tray.mechanical import export, openscad, paths

_DIAMETERS = (2.6, 2.7, 2.8, 2.9, 3.0, 3.1)
_COLUMN_X = (4.0, 12.0, 20.0, 28.0, 36.0, 44.0)
_SIZE = (48.0, 22.0, 10.0)


@pytest.fixture(scope="module")
def coupon() -> models.CouponPlan:
    return plan.build_plan()


def test_outline_and_columns(coupon: models.CouponPlan) -> None:
    assert (coupon.length, coupon.width, coupon.height) == pytest.approx(_SIZE)
    assert coupon.shelf_underside_z == pytest.approx(5.6)
    assert [column.x for column in coupon.columns] == pytest.approx(_COLUMN_X)
    assert tuple(column.diameter for column in coupon.columns) == _DIAMETERS


def test_every_column_has_one_hole_per_orientation(coupon: models.CouponPlan) -> None:
    assert len(coupon.holes) == len(_DIAMETERS) * len(models.HoleOrientation)
    expected_mouths = {
        models.HoleOrientation.HORIZONTAL: (0.0, 5.0),
        models.HoleOrientation.UPWARD: (8.0, 10.0),
        models.HoleOrientation.ON_BED: (8.0, 0.0),
        models.HoleOrientation.OVER_SUPPORT: (16.0, 5.6),
    }
    for column in coupon.columns:
        holes = [hole for hole in coupon.holes if hole.mouth[0] == column.x]
        assert [hole.orientation for hole in holes] == list(models.HoleOrientation)
        for hole in holes:
            assert hole.diameter == column.diameter
            assert hole.depth == constants.LED_INSERT_HOLE_DEPTH
            assert hole.mouth[1:] == pytest.approx(expected_mouths[hole.orientation])


def test_checks_pass(coupon: models.CouponPlan) -> None:
    assert checks.check_all(coupon) == []


def test_depth_check_reports_shallow_holes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(constants, "LED_INSERT_HOLE_DEPTH", 2.0)
    shallow = plan.build_plan()
    assert len(checks.check_depths(shallow)) == len(shallow.holes)


def test_wall_check_reports_columns_too_close(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(constants, "INSERT_COUPON_PITCH", 3.5)
    assert any("between 2.6 mm hole horizontal and 2.7 mm hole horizontal" in problem
               for problem in checks.check_walls(plan.build_plan()))


def test_wall_check_reports_a_hole_near_an_outer_face(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(constants, "INSERT_COUPON_END_MARGIN", 2.0)
    assert any("2.6 mm hole horizontal and an outer face" in problem for problem in checks.check_walls(plan.build_plan()))


def test_skin_check_reports_a_thin_shelf(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(constants, "INSERT_COUPON_SKIN", 0.2)
    problems = checks.check_skins(plan.build_plan())
    assert len(problems) == len(_DIAMETERS)
    assert all("over support has 0.200 mm" in problem for problem in problems)


@pytest.mark.parametrize(
    ("diameters", "wording"),
    [
        ((2.6, 2.8, 2.7, 3.0), "not strictly increasing"),
        ((2.8, 2.9, 3.0), "above the insert's pilot"),
        ((2.6, 2.7, 2.9), "below the insert's outer"),
    ],
)
def test_diameter_check(monkeypatch: pytest.MonkeyPatch, diameters: tuple[float, ...], wording: str) -> None:
    monkeypatch.setattr(constants, "INSERT_COUPON_DIAMETERS", diameters)
    problems = checks.check_diameters(plan.build_plan())
    assert len(problems) == 1 and wording in problems[0]


def test_label_check_reports_wide_text(coupon: models.CouponPlan, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(constants, "INSERT_COUPON_TEXT_SIZE", 4.0)
    assert len(checks.check_labels(coupon)) == len(_DIAMETERS)


def test_source_has_parameters_columns_and_labels(coupon: models.CouponPlan) -> None:
    source = scad.render_source(coupon, build.BUILD_COMMAND)
    assert "GENERATED FILE" in source
    assert build.BUILD_COMMAND in source
    assert "hole_depth = 3.2;" in source
    assert f"circle_segments = {constants.ROUND_FACETS};" in source
    for column in coupon.columns:
        assert f'[{scad.number(column.x)}, {scad.number(column.diameter)}, "{column.label}"],' in source


def test_mesh_check_reports_a_block_without_holes(coupon: models.CouponPlan) -> None:
    block = trimesh.creation.box(
        extents=_SIZE, transform=trimesh.transformations.translation_matrix(tuple(side / 2 for side in _SIZE))
    )
    problems = checks.check_mesh(block, coupon)
    assert sum(problem.endswith("is missing") for problem in problems) == len(coupon.holes)
    assert any("tunnel under the shelf" in problem for problem in problems)


@pytest.mark.skipif(not openscad.is_available(), reason="OpenSCAD is not installed")
def test_export_passes_the_mesh_check(coupon: models.CouponPlan, tmp_path: pathlib.Path) -> None:
    scad_path = build.write_scad(coupon, tmp_path)
    mesh = openscad.export_part(scad_path, tmp_path / build.STL_NAME, tmp_path / "cache")
    assert checks.check_mesh(mesh, coupon) == []
    assert (tmp_path / build.STL_NAME).is_file()


def test_tray_export_keeps_the_coupon_stl(tmp_path: pathlib.Path) -> None:
    stl_dir = tmp_path / "stl"
    cache_dir = tmp_path / "cache"
    stl_dir.mkdir()
    cache_dir.mkdir()
    coupon_stl = stl_dir / build.STL_NAME
    former_piece = stl_dir / "former_piece.stl"
    coupon_stl.write_bytes(b"")
    former_piece.write_bytes(b"")
    assert export.remove_stale_files(stl_dir, cache_dir) == [former_piece]
    assert coupon_stl.is_file()


def test_outputs_lie_beside_the_other_parts() -> None:
    dirs = build.OutputDirs()
    assert (dirs.cad, dirs.stl, dirs.renders) == (paths.CAD_DIR, paths.STL_DIR, paths.RENDER_DIR)
