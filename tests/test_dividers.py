"""Tests of the divider sheet drawings: the plan, the DXF writer and reader, the checks and the build."""

# pyright: reportUnknownMemberType=false
# (some ezdxf methods have parameters without complete types; this file only calls them)

import collections.abc
import io
import os
import pathlib
import subprocess
import sys

import ezdxf.document
import ezdxf.entities.lwpolyline
import ezdxf.filemanagement
import pytest

from lit_card_tray import constants
from lit_card_tray.dividers import build, checks, dxf, models, plan
from lit_card_tray.mechanical import paths

_NAMES = ["divider_bevel_blank.dxf", "divider_matt_band_6mm.dxf", "divider_matt_band_10mm.dxf"]
_HASH_SEEDS = ("1", "2", "3", "4", "5", "6")


@pytest.fixture(scope="module")
def dividers() -> models.DividerPlan:
    return plan.build_plan()


def test_plan_sizes(dividers: models.DividerPlan) -> None:
    assert [drawing.file_name for drawing in dividers.drawings] == _NAMES
    sizes = [(drawing.shapes[0].bounds.width, drawing.shapes[0].bounds.height) for drawing in dividers.drawings]
    assert sizes == [pytest.approx((63.0, 58.2)), pytest.approx((63.0, 57.2)), pytest.approx((63.0, 57.2))]
    assert [len(drawing.shapes) for drawing in dividers.drawings] == [1, 2, 2]


@pytest.mark.parametrize(("index", "lower"), [(1, 50.2), (2, 46.2)])
def test_plan_band(dividers: models.DividerPlan, index: int, lower: float) -> None:
    band = dividers.drawings[index].shapes[1]
    assert band.action == models.LaserAction.AREA_ENGRAVING
    assert band.bounds.corners[0] == pytest.approx((1.0, lower))
    assert band.bounds.corners[2] == pytest.approx((62.0, 56.2))
    assert band.bounds.height == pytest.approx(dividers.drawings[index].band_height)


def test_writer_is_deterministic(dividers: models.DividerPlan) -> None:
    for drawing in dividers.drawings:
        assert dxf.render(drawing) == dxf.render(drawing)
    text = dxf.render(dividers.drawings[1])
    assert "\r" not in text
    assert "LWPOLYLINE" in text


def test_writer_gives_the_same_bytes_in_another_process(dividers: models.DividerPlan, tmp_path: pathlib.Path) -> None:
    build.write_drawings(dividers, tmp_path / "here")
    script = (
        "import pathlib, sys; from lit_card_tray.dividers import build, plan; "
        "build.write_drawings(plan.build_plan(), pathlib.Path(sys.argv[1]))"
    )
    for seed in _HASH_SEEDS:
        there = tmp_path / seed
        command = [sys.executable, "-c", script, str(there)]
        subprocess.run(command, check=True, cwd=paths.PROJECT_ROOT, env={**os.environ, "PYTHONHASHSEED": seed})
        for name in _NAMES:
            assert (there / name).read_bytes() == (tmp_path / "here" / name).read_bytes()


def test_reader_returns_what_was_written(dividers: models.DividerPlan) -> None:
    drawing = dividers.drawings[2]
    document = dxf.read(dxf.render(drawing))
    assert (document.version, document.units, document.measurement) == ("AC1021", 4, 1)
    assert (document.layers["CUT"], document.layers["ENGRAVE_AREA"]) == (5, 8)
    assert set(document.layers) == {"CUT", "ENGRAVE_AREA", *dxf.STANDARD_LAYERS}
    assert [(polyline.layer, polyline.color, polyline.closed) for polyline in document.polylines] == [
        ("CUT", 5, True),
        ("ENGRAVE_AREA", 8, True),
    ]
    for polyline, shape in zip(document.polylines, drawing.shapes, strict=True):
        assert polyline.points == [pytest.approx(corner) for corner in shape.bounds.corners]
    assert document.other_entities == []


def test_bevel_blank_has_no_engraving_layer(dividers: models.DividerPlan) -> None:
    assert "ENGRAVE_AREA" not in dxf.read(dxf.render(dividers.drawings[0])).layers


@pytest.mark.parametrize("text", ["", "0\nSECTION\n2\n", "x\nSECTION\n0\nEOF\n"])
def test_reader_rejects_malformed_text(text: str) -> None:
    with pytest.raises(ValueError):
        dxf.read(text)


def _set_units(document: ezdxf.document.Drawing) -> None:
    document.header["$INSUNITS"] = 1


def _set_measurement(document: ezdxf.document.Drawing) -> None:
    document.header["$MEASUREMENT"] = 0


def _recolor_layer(document: ezdxf.document.Drawing) -> None:
    document.layers.get("ENGRAVE_AREA").color = 1


def _recolor_outline(document: ezdxf.document.Drawing) -> None:
    _outline(document, 0).dxf.color = 1


def _open_outline(document: ezdxf.document.Drawing) -> None:
    _outline(document, 0).close(False)


def _skew_outline(document: ezdxf.document.Drawing) -> None:
    _outline(document, 0).set_points([(0, 0), (63, 1), (63, 57.2), (0, 57.2)], format="xy")


def _narrow_sheet(document: ezdxf.document.Drawing) -> None:
    _outline(document, 0).set_points([(0, 0), (62, 0), (62, 57.2), (0, 57.2)], format="xy")


def _widen_band(document: ezdxf.document.Drawing) -> None:
    _outline(document, 1).set_points([(1, 50.2), (63.5, 50.2), (63.5, 56.2), (1, 56.2)], format="xy")


def _short_band(document: ezdxf.document.Drawing) -> None:
    _outline(document, 1).set_points([(1, 51.2), (62, 51.2), (62, 56.2), (1, 56.2)], format="xy")


def _band_to_the_top_edge(document: ezdxf.document.Drawing) -> None:
    _outline(document, 1).set_points([(1, 51.2), (62, 51.2), (62, 57.2), (1, 57.2)], format="xy")


def _add_line(document: ezdxf.document.Drawing) -> None:
    document.modelspace().add_line((0, 0), (1, 1))


def _outline(document: ezdxf.document.Drawing, index: int) -> ezdxf.entities.lwpolyline.LWPolyline:
    entity = list(document.modelspace())[index]
    assert isinstance(entity, ezdxf.entities.lwpolyline.LWPolyline)
    return entity


@pytest.mark.parametrize(
    ("change", "wording"),
    [
        (_set_units, "$INSUNITS"),
        (_set_measurement, "$MEASUREMENT"),
        (_recolor_layer, "the layers are"),
        (_recolor_outline, "has colour 1"),
        (_open_outline, "is not closed"),
        (_skew_outline, "is not a rectangle"),
        (_narrow_sheet, "sheet x_max is 62.0000"),
        (_widen_band, "band right margin is -0.5000"),
        (_short_band, "band height is 5.0000"),
        (_band_to_the_top_edge, "band margin below the top edge is 0.0000"),
        (_add_line, "unexpected entities"),
    ],
)
def test_checks_report_a_changed_file(
    dividers: models.DividerPlan,
    tmp_path: pathlib.Path,
    change: collections.abc.Callable[[ezdxf.document.Drawing], None],
    wording: str,
) -> None:
    build.write_drawings(dividers, tmp_path)
    path = tmp_path / _NAMES[1]
    document = ezdxf.filemanagement.readfile(path)
    change(document)
    stream = io.StringIO()
    document.write(stream)
    path.write_bytes(stream.getvalue().encode("utf-8"))
    problems = checks.check_all(dividers, tmp_path)
    assert any(wording in problem for problem in problems)
    assert all(problem.startswith(_NAMES[1]) for problem in problems)


def test_checks_report_crlf_and_missing_files(dividers: models.DividerPlan, tmp_path: pathlib.Path) -> None:
    build.write_drawings(dividers, tmp_path)
    path = tmp_path / _NAMES[0]
    path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
    (tmp_path / _NAMES[2]).unlink()
    problems = checks.check_all(dividers, tmp_path)
    assert len(problems) == 2
    assert "line ends" in problems[0]
    assert "cannot be read" in problems[1]


def test_build_writes_the_drawings_and_the_picture(tmp_path: pathlib.Path) -> None:
    dirs = build.OutputDirs(dxf=tmp_path / "dxf", renders=tmp_path / "renders")
    build.build_all(dirs)
    assert sorted(path.name for path in dirs.dxf.iterdir()) == sorted(_NAMES)
    assert (dirs.renders / constants.DIVIDER_PICTURE_NAME).is_file()


def test_build_raises_after_writing(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def report_problem(dividers: models.DividerPlan, dxf_dir: pathlib.Path) -> list[str]:
        return ["a problem"]

    monkeypatch.setattr(checks, "check_all", report_problem)
    dirs = build.OutputDirs(dxf=tmp_path / "dxf", renders=tmp_path / "renders")
    with pytest.raises(build.BuildProblemError, match="a problem"):
        build.build_all(dirs)
    assert len(list(dirs.dxf.iterdir())) == len(_NAMES)


def test_outputs_lie_in_the_mechanical_folder() -> None:
    dirs = build.OutputDirs()
    assert (dirs.dxf, dirs.renders) == (paths.MECHANICAL_DIR / "dxf", paths.RENDER_DIR)
