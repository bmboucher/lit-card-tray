"""
Cached geometry of the library footprints, so planning and tests do not need KiCad.

``catalogs/<board>.json`` (next to this module) holds the output of the
worker's ``describe`` command for one board's footprints. ``rebuild_catalog``
regenerates it from the project library; a KiCad-dependent test checks that
each cache is current.
"""

import pathlib

from lit_card_tray import constants
from lit_card_tray.pcb import kicad, library, models

CATALOG_DIR: pathlib.Path = pathlib.Path(__file__).with_name("catalogs")
"""Directory of the cached catalogs, one JSON file per board."""


def catalog_path(board_name: str) -> pathlib.Path:
    """Location of the cached catalog of a board."""
    return CATALOG_DIR / f"{board_name}.json"


def load_catalog(board_name: str) -> models.FootprintCatalog:
    """Read the cached catalog of a board."""
    return models.FootprintCatalog.model_validate_json(catalog_path(board_name).read_text(encoding="utf-8"))


def describe_footprints(library_root: pathlib.Path, lib_ids: list[str]) -> models.FootprintCatalog:
    """Ask KiCad for the geometry of the given project library footprints."""
    request = models.DescribeRequest(
        output_path="",
        libraries=[
            models.LibraryRef(
                nickname=constants.PCB_LIBRARY_NAME, path=str(library.footprint_library_dir(library_root))
            )
        ],
        lib_ids=lib_ids,
    )
    return kicad.run_worker(request, models.FootprintCatalog)


def rebuild_catalog(board_name: str, library_root: pathlib.Path, lib_ids: list[str]) -> models.FootprintCatalog:
    """Describe the footprints of a board and write its cache file."""
    catalog = describe_footprints(library_root, sorted(lib_ids))
    catalog_path(board_name).write_text(catalog.model_dump_json(indent=1) + "\n", encoding="utf-8")
    return catalog
