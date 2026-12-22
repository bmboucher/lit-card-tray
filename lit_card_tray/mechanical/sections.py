"""Writes every 2D section drawing."""

import pathlib
import types

from lit_card_tray.mechanical import mesh_models, models
from lit_card_tray.mechanical import section_back_end, section_chain, section_cross, section_front_end, section_joint, section_longitudinal, section_slot

SECTION_NAMES: tuple[str, ...] = (
    "section_longitudinal",
    "section_slot",
    "section_back_end",
    "section_front_end",
    "section_cross",
    "section_joint",
    "section_chain",
)
"""File stems (without .png) of the seven section drawings, in drawing order."""


_MODULES: tuple[types.ModuleType, ...] = (
    section_longitudinal,
    section_slot,
    section_back_end,
    section_front_end,
    section_cross,
    section_joint,
    section_chain,
)
"""The drawing modules, in the order of ``SECTION_NAMES``; each has ``draw(items, path)`` and ``cut_planes()``."""


def draw_all(items: list[mesh_models.PartMesh], render_dir: pathlib.Path) -> dict[str, models.SectionRecord]:
    """Write the seven section PNGs to ``render_dir``; return what each drew, by file stem."""
    return {name: module.draw(items, render_dir / f"{name}.png") for module, name in zip(_MODULES, SECTION_NAMES, strict=True)}


def cut_planes() -> dict[str, list[tuple[models.SectionPlane, float]]]:
    """The planes each drawing cuts the assembly with, by file stem."""
    return {name: module.cut_planes() for module, name in zip(_MODULES, SECTION_NAMES, strict=True)}
