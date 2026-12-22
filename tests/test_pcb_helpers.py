"""Tests of the KiCad-independent PCB helpers."""

import pathlib

import pytest

from lit_card_tray import models as base_models
from lit_card_tray.pcb import kicad, sexpr, transforms


def test_sexpr_round_trip_with_quotes_and_newlines() -> None:
    """Quoted strings keep escaped quotes, backslashes and newlines."""
    text = sexpr.quote('a "b" \\ c\nd')
    assert text == '"a \\"b\\" \\\\ c\\nd"'
    parsed = sexpr.parse(f"(text {text} (at 1 2))")
    assert sexpr.atom(parsed, 1) == 'a "b" \\ c\nd'
    at = sexpr.child(parsed, "at")
    assert at is not None and sexpr.atom(at, 2) == "2"


def test_sexpr_extract_block_balances_parentheses() -> None:
    """A block is cut at its matching parenthesis even with nested lists and strings holding parentheses."""
    text = '(a (symbol "x)(" (b c)) (symbol "y"))'
    assert sexpr.extract_block(text, '(symbol "x)("') == '(symbol "x)(" (b c))'


def test_to_board_rotation_and_translation() -> None:
    """A quarter turn counter-clockwise sends local +x to board +y."""
    point = transforms.to_board(base_models.BoardPoint(x=1.0, y=0.0), base_models.BoardPoint(x=10.0, y=5.0), 90.0)
    assert (point.x, point.y) == pytest.approx((10.0, 6.0))


def test_to_board_back_side_mirrors_local_y() -> None:
    """On the back side local y is mirrored before the rotation, as KiCad does for the built boards."""
    point = transforms.to_board(
        base_models.BoardPoint(x=1.0, y=2.0), base_models.BoardPoint(x=0.0, y=0.0), 0.0, base_models.BoardSide.BACK
    )
    assert (point.x, point.y) == pytest.approx((1.0, -2.0))


def test_project_lock_guard_removes_new_locks_and_keeps_existing_ones(tmp_path: pathlib.Path) -> None:
    """Lock files created inside the guarded block are removed; one that was there before is kept."""
    existing = tmp_path / "~project.kicad_pcb.lck"
    existing.write_text("", encoding="utf-8")
    created = tmp_path / "~project.kicad_sch.lck"
    with kicad.project_lock_guard(tmp_path):
        created.write_text("", encoding="utf-8")
    assert existing.exists()
    assert not created.exists()
