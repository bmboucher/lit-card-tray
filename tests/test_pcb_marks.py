"""Tests of the author lines and the open source hardware logo, without KiCad."""

import pathlib

import pytest

from lit_card_tray import constants
from lit_card_tray.pcb import marks, models

_BOARD_NAMES: tuple[str, ...] = ("led_board", "driver_board", "test_jig")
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
    """Each saved board file has the three author lines once and one filled polygon on the back silkscreen."""
    text = (_PCB_DIR / board_name / f"{board_name}.kicad_pcb").read_text(encoding="utf-8")
    for line in (constants.AUTHOR_NAME, constants.AUTHOR_EMAIL, constants.BOARD_DATE):
        assert text.count(f'(gr_text "{line}"') == 1
    polygons = [item for item in text.split("(gr_poly")[1:] if '(layer "B.SilkS")' in item.split("(uuid")[0]]
    assert len(polygons) == 1
