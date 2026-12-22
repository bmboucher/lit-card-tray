"""Shared fixtures: a full LED board build in a temporary directory (skipped when KiCad is not installed)."""

import pathlib

import pytest

from lit_card_tray.pcb import kicad, models
from lit_card_tray.pcb.led_board import build, names


class BuiltBoard:
    """Locations and contents of a freshly built LED board."""

    def __init__(self, root: pathlib.Path) -> None:
        self.root = root
        self.library_root = root / "pcb" / "lib"
        self.directory = root / "pcb" / names.BOARD_NAME
        self.schematic = self.directory / f"{names.BOARD_NAME}.kicad_sch"
        self.board = self.directory / f"{names.BOARD_NAME}.kicad_pcb"
        self.dump: models.BoardDump = build.inspect_board(self.board)


@pytest.fixture(scope="session")
def built_board(tmp_path_factory: pytest.TempPathFactory) -> BuiltBoard:
    """Run the complete LED board build once per test session."""
    if not kicad.is_available():
        pytest.skip("KiCad is not installed")
    root = tmp_path_factory.mktemp("pcb_build")
    build.build(root)
    return BuiltBoard(root)
