"""Tests of the author lines and the open source hardware logo, without KiCad."""

import pathlib

import pytest

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.pcb import marks, models
from lit_card_tray.pcb.driver_board import silkscreen

_MARKS_LAYERS: dict[str, str] = {"led_board": "B.SilkS", "driver_board": "F.SilkS", "test_jig": "B.SilkS"}
"""Silkscreen layer of the author lines and the logo of each saved board: the back, except on the driver board."""
_BOARD_NAMES: tuple[str, ...] = tuple(_MARKS_LAYERS)
_PCB_DIR: pathlib.Path = pathlib.Path(__file__).parents[1] / "pcb"
_NORMAL_HEIGHT: float = 1.0
_ROUNDING: float = 1e-4


def test_the_logo_outline_is_centred_with_height_one() -> None:
    artwork = models.Artwork.model_validate_json(marks.GEAR_PATH.read_text(encoding="utf-8"))
    x_values = [point.x for point in artwork.points]
    y_values = [point.y for point in artwork.points]
    assert max(y_values) - min(y_values) == pytest.approx(_NORMAL_HEIGHT, abs=_ROUNDING)
    assert max(x_values) + min(x_values) == pytest.approx(0.0, abs=_ROUNDING)
    assert max(y_values) + min(y_values) == pytest.approx(0.0, abs=_ROUNDING)


@pytest.mark.parametrize("board_name", _BOARD_NAMES)
def test_the_saved_board_carries_the_marks(board_name: str) -> None:
    """Each saved board file has the three author lines once and one filled polygon on the silkscreen layer of its marks."""
    text = (_PCB_DIR / board_name / f"{board_name}.kicad_pcb").read_text(encoding="utf-8")
    for line in (constants.AUTHOR_NAME, constants.AUTHOR_EMAIL, constants.BOARD_DATE):
        assert text.count(f'(gr_text "{line}"') == 1
    polygons = [item for item in text.split("(gr_poly")[1:] if f'(layer "{_MARKS_LAYERS[board_name]}")' in item.split("(uuid")[0]]
    assert len(polygons) == 1


def test_the_marks_are_mirrored_on_the_back_only() -> None:
    """A back placement (the default) mirrors the author lines on B.SilkS; a front placement does not mirror them. The logo
    follows the layer of the placement."""
    corner = base_models.BoardPoint(x=10.0, y=10.0)
    back = models.MarksPlacement(text_top=corner, logo_center=corner, logo_height=4.0)
    front = back.model_copy(update={"layer": models.Layer.FRONT_SILK})
    assert back.layer == models.Layer.BACK_SILK
    assert all(item.layer == models.Layer.BACK_SILK and item.mirrored for item in marks.author_texts(back))
    assert all(item.layer == models.Layer.FRONT_SILK and not item.mirrored for item in marks.author_texts(front))
    assert marks.logo_shape(back).layer == models.Layer.BACK_SILK
    assert marks.logo_shape(front).layer == models.Layer.FRONT_SILK


def test_a_placement_keeps_the_default_order_unless_it_gives_its_own() -> None:
    """Without its own order a placement prints name, email and date from the top. The driver board prints name, date and
    email, so that its long email line is the last one, in the strip below the lower left pins of U1."""
    corner = base_models.BoardPoint(x=10.0, y=10.0)
    default = models.MarksPlacement(text_top=corner, logo_center=corner, logo_height=4.0)
    assert [item.text for item in marks.author_texts(default)] == list(marks.AUTHOR_LINES)
    driver_lines = marks.author_texts(silkscreen.MARKS)
    assert [item.text for item in driver_lines] == [constants.AUTHOR_NAME, constants.BOARD_DATE, constants.AUTHOR_EMAIL]
    heights = [item.position.y for item in driver_lines]
    assert heights == sorted(heights, reverse=True)
