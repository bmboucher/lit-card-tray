"""
Library parts of the controller board: copies of KiCad standard parts, the wire holes and pogo pads of the driver board
and the shared mounting hole.
"""

import pathlib

from lit_card_tray import constants
from lit_card_tray.pcb import catalog, library, models, mounting
from lit_card_tray.pcb.controller_board import design
from lit_card_tray.pcb.driver_board import parts as driver_parts

POWER_FLAG_LIBRARY: str = "power"
POWER_FLAG_SYMBOL: str = "PWR_FLAG"
"""Symbol that marks a net as driven, so that ERC accepts power input pins on it."""


def footprint_ids() -> list[str]:
    """Library ids of every footprint the controller board uses (the contents of its footprint catalog)."""
    names = {part.footprint for part in design.parts()} | {mounting.FOOTPRINT_NAME}
    return sorted(f"{constants.PCB_LIBRARY_NAME}:{name}" for name in names)


def refresh_catalog(library_root: pathlib.Path) -> None:
    """Build the project library and the cached footprint catalog from the current sources. The router request, and so
    the hash of the stored routes, reads the catalog: call this before either is made."""
    library.build_library(library_root, library_parts())
    catalog.rebuild_catalog(design.BOARD_NAME, library_root, footprint_ids())


def library_parts() -> models.LibraryParts:
    """Everything the controller board needs in the project library. The pin headers keep no silkscreen graphics, as on
    the driver board, which shares the library footprint of J2."""
    parts = design.parts()
    headers = (design.HEADER_FOOTPRINT, design.PROGRAM_HEADER_FOOTPRINT)
    symbols = {(part.symbol_library, part.symbol) for part in parts} | {(POWER_FLAG_LIBRARY, POWER_FLAG_SYMBOL)}
    footprints = {(part.footprint_library, part.footprint) for part in parts if part.footprint_library}
    return models.LibraryParts(
        symbols=[models.PartSource(library=library_name, name=name) for library_name, name in sorted(symbols)],
        footprints=[
            models.PartSource(library=library_name, name=name, drop_silkscreen=name in headers)
            for library_name, name in sorted(footprints)
        ],
        custom_footprints=[driver_parts.link_holes(), driver_parts.pogo_pads(), mounting.footprint()],
    )
