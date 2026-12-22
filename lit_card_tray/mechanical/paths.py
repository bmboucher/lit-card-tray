"""Locations of the project folders used by the mechanical build."""

import pathlib

from lit_card_tray import constants

PROJECT_ROOT: pathlib.Path = pathlib.Path(__file__).resolve().parents[2]
"""Directory that holds the cad, stl, renders, pcb and build folders."""

CAD_DIR: pathlib.Path = PROJECT_ROOT / "cad"
"""OpenSCAD sources, generated dimensions and the fit report."""

STL_DIR: pathlib.Path = PROJECT_ROOT / "stl"
"""Printable tray piece STLs."""

RENDER_DIR: pathlib.Path = PROJECT_ROOT / "renders"
"""PNG renders and section drawings."""

CACHE_DIR: pathlib.Path = PROJECT_ROOT / "build" / "mechanical"
"""Cache of exported part meshes."""

PCB_DIR: pathlib.Path = PROJECT_ROOT / constants.PCB_OUTPUT_ROOT
"""Generated PCB projects, one folder per board."""
