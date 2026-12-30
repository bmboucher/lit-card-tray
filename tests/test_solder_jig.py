"""Tests of the solder jig: the plan, the checks, the generated OpenSCAD source and the exported mesh."""

# pyright: reportUnknownMemberType=false, reportUnknownArgumentType=false
# (trimesh ships incomplete type information)

import pathlib

import pytest
import trimesh

from lit_card_tray import constants, models
from lit_card_tray.mechanical import export, openscad, paths, pcb_data, scad_dimensions
from lit_card_tray.mechanical import models as mech_models
from lit_card_tray.solder_jig import build, checks, mesh_checks, placement, plan, scad
from lit_card_tray.solder_jig import models as jig_models

_SIZE = (139.971, 50.0, 23.0)
_POSITION_X = ((63.9, 8.5), (131.4714, 76.0714))
_POST_Y = (8.5, 41.5)


@pytest.fixture(scope="module")
def jig() -> jig_models.SolderJigPlan:
    return plan.build_plan()


@pytest.fixture(scope="module")
def exported(jig: jig_models.SolderJigPlan, tmp_path_factory: pytest.TempPathFactory) -> trimesh.Trimesh:
    folder = tmp_path_factory.mktemp("solder_jig")
    return openscad.export_part(build.write_scad(jig, folder), folder / build.STL_NAME, folder / "cache")


def test_outline(jig: jig_models.SolderJigPlan) -> None:
    assert (jig.length, jig.width, jig.board_face_z) == pytest.approx(_SIZE, abs=1e-3)


def test_one_post_under_every_mounting_hole(jig: jig_models.SolderJigPlan) -> None:
    for position, columns in enumerate(_POSITION_X):
        posts = sorted((post.x, post.y) for post in jig.posts if post.position == position)
        expected = sorted((x, y) for x in columns for y in _POST_Y)
        assert posts == [pytest.approx(point, abs=1e-3) for point in expected]


def test_positions_are_one_row_pitch_apart(jig: jig_models.SolderJigPlan) -> None:
    first, second = jig.pedestals
    assert second.footprint.x_span.start - first.footprint.x_span.start == pytest.approx(constants.ROW_PITCH)
    assert constants.ROW_PITCH == pytest.approx(67.57, abs=5e-3)


def test_pedestals_carry_the_sockets(jig: jig_models.SolderJigPlan) -> None:
    for pedestal in jig.pedestals:
        assert pedestal.top_z - jig.base_thickness == pytest.approx(17.46)
        assert pedestal.footprint.x_span.length == pytest.approx(constants.CHAIN_SOCKET_BODY_DEPTH)
        assert pedestal.footprint.y_span.length == pytest.approx(15.24)


def test_header_of_one_board_enters_the_socket_of_the_other(jig: jig_models.SolderJigPlan) -> None:
    socket = placement.chain_body_box(0, models.ChainConnectorKind.SOCKET)
    for pin in placement.header_pin_boxes(1):
        assert socket.x_span.end - pin.x_span.start == pytest.approx(5.0, abs=5e-3)
        assert pin.z_span.center == pytest.approx(jig.board_face_z - constants.CHAIN_PIN_AXIS_HEIGHT)


def test_checks_pass(jig: jig_models.SolderJigPlan) -> None:
    assert checks.check_all(jig) == []


@pytest.mark.parametrize(
    ("name", "value", "wording"),
    [
        ("SOLDER_JIG_POST_TOP_DIAMETER", 4.5, "wall of a post round its insert hole"),
        ("SOLDER_JIG_INSERT_HOLE_DEPTH", 2.0, "depth of an insert hole for the insert"),
        ("SOLDER_JIG_INSERT_HOLE_DEPTH", 22.5, "between an insert hole and the print bed"),
        ("SOLDER_JIG_BASE_MARGIN", 1.0, "to the edge of the base"),
        ("SOLDER_JIG_POST_BASE_DIAMETER", 12.0, "distance of the pedestal of position 0 to the post"),
        ("SOLDER_JIG_PEDESTAL_CHAMFER", -0.5, "inside the socket body"),
        ("SOLDER_JIG_PEDESTAL_GAP", 3.0, "SOLDER_JIG_PEDESTAL_GAP is 3.0000"),
        ("SOLDER_JIG_PEDESTAL_GAP", -1.0, "SOLDER_JIG_PEDESTAL_GAP is -1.0000"),
        ("ROW_PITCH", 67.0, "to the pin header body of position 1"),
        ("CHAIN_HEADER_PIN_LENGTH", 10.0, "length of a header pin inside the socket"),
        ("SOLDER_JIG_POST_BASE_DIAMETER", 40.0, "clearance of the C1 of the controller board"),
        ("SOLDER_JIG_POST_HEIGHT", 10.0, "free height under the boards"),
        ("SOLDER_JIG_TEXT_SIZE", 20.0, "distance of label J1"),
    ],
)
def test_checks_report_a_bad_value(monkeypatch: pytest.MonkeyPatch, name: str, value: float, wording: str) -> None:
    monkeypatch.setattr(constants, name, value)
    problems = checks.check_all(plan.build_plan())
    assert any(wording in problem for problem in problems), problems


@pytest.mark.parametrize("gap", [constants.SOLDER_JIG_PEDESTAL_GAP_MIN, constants.SOLDER_JIG_PEDESTAL_GAP_MAX])
def test_checks_accept_the_ends_of_the_gap_range(monkeypatch: pytest.MonkeyPatch, gap: float) -> None:
    monkeypatch.setattr(constants, "SOLDER_JIG_PEDESTAL_GAP", gap)
    assert checks.check_all(plan.build_plan()) == []


def test_a_pedestal_top_away_from_the_socket_is_reported(jig: jig_models.SolderJigPlan) -> None:
    moved = jig.pedestals[0].model_copy(update={"top_z": jig.pedestals[0].top_z + 0.1})
    problems = checks.check_socket_support(jig.model_copy(update={"pedestals": [moved, jig.pedestals[1]]}))
    assert any("top of the pedestal of position 0" in problem for problem in problems), problems


def test_the_programming_header_is_checked(jig: jig_models.SolderJigPlan, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(constants, "UPDI_HEADER_PIN_1", (3.5, 35.0))
    problems = checks.check_components(jig)
    assert any("programming header J3 of the controller board" in problem for problem in problems), problems


def test_a_part_over_a_pedestal_is_reported(jig: jig_models.SolderJigPlan, monkeypatch: pytest.MonkeyPatch) -> None:
    part = mech_models.DriverComponent(name="X1", center_x=2.0, center_y=23.0, size_x=1.0, size_y=1.0, height=3.0)

    def one_tall_part(pcb_dir: pathlib.Path) -> list[mech_models.DriverComponent]:
        return [part]

    monkeypatch.setattr(pcb_data, "driver_components", one_tall_part)
    problems = checks.check_components(jig)
    assert any("between the X1 of the driver board in position 1 and the pedestal" in problem for problem in problems)


def test_source_has_parameters_and_lists(jig: jig_models.SolderJigPlan) -> None:
    source = scad.render_source(jig, build.BUILD_COMMAND)
    assert "GENERATED FILE" in source
    assert build.BUILD_COMMAND in source
    assert "post_height = 20;" in source
    assert "hole_depth = 8;" in source
    assert f"circle_segments = {constants.ROUND_FACETS};" in source
    for post in jig.posts:
        assert f"[{scad.number(post.x)}, {scad.number(post.y)}]," in source
    assert source.count('"J1"],') == 2
    assert source.count('"J2"],') == 2


def test_mesh_check_reports_a_plain_block(jig: jig_models.SolderJigPlan) -> None:
    size = (jig.length, jig.width, jig.board_face_z)
    block = trimesh.creation.box(
        extents=size, transform=trimesh.transformations.translation_matrix(tuple(side / 2 for side in size))
    )
    problems = mesh_checks.check_mesh(block, jig)
    assert sum("insert hole" in problem and problem.endswith("is missing") for problem in problems) == len(jig.posts)
    assert sum(problem.endswith("is too high") for problem in problems) == len(jig.pedestals)
    assert any("room under the board" in problem for problem in problems)


@pytest.mark.skipif(not openscad.is_available(), reason="OpenSCAD is not installed")
def test_export_passes_the_mesh_check(jig: jig_models.SolderJigPlan, exported: trimesh.Trimesh) -> None:
    assert mesh_checks.check_mesh(exported, jig) == []


@pytest.mark.skipif(not openscad.is_available(), reason="OpenSCAD is not installed")
@pytest.mark.parametrize(("shift", "wording"), [(0.1, "is too low or missing"), (-0.1, "is too high")])
def test_mesh_check_reports_a_pedestal_of_another_height(
    jig: jig_models.SolderJigPlan, exported: trimesh.Trimesh, shift: float, wording: str
) -> None:
    pedestals = [pedestal.model_copy(update={"top_z": pedestal.top_z + shift}) for pedestal in jig.pedestals]
    problems = mesh_checks.check_mesh(exported, jig.model_copy(update={"pedestals": pedestals}))
    assert problems == [f"the pedestal of position {position} {wording}" for position in (0, 1)]


@pytest.mark.skipif(not openscad.is_available(), reason="OpenSCAD is not installed")
def test_mesh_check_reports_shallow_holes(jig: jig_models.SolderJigPlan, exported: trimesh.Trimesh) -> None:
    deeper = jig.model_copy(update={"hole_depth": jig.hole_depth + 0.3})
    problems = mesh_checks.check_mesh(exported, deeper)
    assert sum(problem.endswith("is too shallow") for problem in problems) == len(jig.posts)


def test_tray_export_keeps_the_jig_stl(tmp_path: pathlib.Path) -> None:
    stl_dir = tmp_path / "stl"
    cache_dir = tmp_path / "cache"
    stl_dir.mkdir()
    cache_dir.mkdir()
    jig_stl = stl_dir / build.STL_NAME
    former_piece = stl_dir / "former_piece.stl"
    jig_stl.write_bytes(b"")
    former_piece.write_bytes(b"")
    assert export.remove_stale_files(stl_dir, cache_dir) == [former_piece]
    assert jig_stl.is_file()


def test_constants_stay_out_of_the_dimensions_file(tmp_path: pathlib.Path) -> None:
    path = tmp_path / scad_dimensions.DIMENSIONS_FILE_NAME
    scad_dimensions.write_dimensions(path, paths.PCB_DIR)
    assert "SOLDER_JIG" not in path.read_text(encoding="utf-8").upper()


def test_outputs_lie_beside_the_other_parts() -> None:
    dirs = build.OutputDirs()
    assert (dirs.cad, dirs.stl, dirs.renders) == (paths.CAD_DIR, paths.STL_DIR, paths.RENDER_DIR)
