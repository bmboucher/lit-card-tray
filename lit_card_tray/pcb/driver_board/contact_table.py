"""
The test-contact table of the driver board: every pad and hole a test and programming jig touches or must clear, read
from the dump of the built board (not from the plan), and the CSV file that lists them.

In the table x and y are in the board frame as seen from the front. A plate under a board that lies back-down on the pins
has its pins at (x, y) as seen from above; a plate above a board that lies back-up has its pins at (``x_from_back``, y) as
seen from above (``x_from_back`` is also the x of the back renders).
"""

import csv
import pathlib

from lit_card_tray import constants
from lit_card_tray.pcb import models, mounting
from lit_card_tray.pcb.driver_board import design, testpoints
from lit_card_tray.pcb.driver_board import models as driver_models

CONTACT_TABLE_NAME: str = "test_points.csv"
"""File name of the table, written next to ``placement.json``."""

HEADER: tuple[str, ...] = tuple(driver_models.ContactRow.model_fields)
"""Column names of the CSV: the fields of ``ContactRow``."""

KIND_OF_PREFIX: dict[str, driver_models.ContactKind] = {
    testpoints.REFERENCE_PREFIX: driver_models.ContactKind.TEST_PAD,
    design.POGO_REFERENCE: driver_models.ContactKind.PROGRAMMING_PAD,
    design.LINK_REFERENCE: driver_models.ContactKind.LINK_HOLE,
    design.UPDI_HEADER_REFERENCE: driver_models.ContactKind.UPDI_HEADER_HOLE,
    **{reference: driver_models.ContactKind.CHAIN_CONNECTOR_HOLE for reference in design.CHAIN_REFERENCES},
    mounting.REFERENCE_PREFIX: driver_models.ContactKind.MOUNTING_HOLE,
}
"""Kind of the contacts of each part, keyed by reference (J3, J4, J5, J1, J2) or by prefix (``TP``, ``H``)."""

SURFACE_KINDS: tuple[driver_models.ContactKind, ...] = (
    driver_models.ContactKind.TEST_PAD,
    driver_models.ContactKind.PROGRAMMING_PAD,
)
"""The kinds of contact a jig touches with a pogo pin (the others are holes it must clear or align to)."""

_COORDINATE_DECIMALS: int = 3


def rows(dump: models.BoardDump) -> list[driver_models.ContactRow]:
    """One row per contact of the dump: test pads, programming pads, then the holes, each in reference order."""
    result: list[driver_models.ContactRow] = []
    for footprint in dump.footprints:
        kind = _kind(footprint.reference)
        if kind is None:
            continue
        for pad in footprint.pads:
            result.append(
                driver_models.ContactRow(
                    reference=footprint.reference,
                    pad=pad.name,
                    net=pad.net,
                    kind=kind,
                    x=pad.position.x,
                    y=pad.position.y,
                    x_from_back=constants.DRIVER_BOARD_WIDTH - pad.position.x,
                    pad_diameter=pad.size.x,
                    drill=pad.drill,
                )
            )
    return sorted(result, key=_sort_key)


def surface_rows(dump: models.BoardDump) -> list[driver_models.ContactRow]:
    """The contacts a jig touches with a pogo pin: the test pads and the pads of J5."""
    return [row for row in rows(dump) if row.kind in SURFACE_KINDS]


def write_csv(contacts: list[driver_models.ContactRow], path: pathlib.Path) -> None:
    """Write the table: the columns of ``HEADER``, millimetres with three decimals, an empty drill for surface pads."""
    with path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.writer(csv_file)
        writer.writerow(HEADER)
        for row in contacts:
            writer.writerow([_cell(value) for value in row.model_dump(mode="json").values()])


###### PRIVATE ######


def _kind(reference: str) -> driver_models.ContactKind | None:
    prefix = design.reference_sort_key(reference)[0]
    return KIND_OF_PREFIX.get(reference) or KIND_OF_PREFIX.get(prefix)


def _cell(value: str | float | None) -> str:
    """A CSV cell: a float in millimetres with three decimals, None as an empty cell, anything else as it is."""
    if value is None:
        return ""
    if isinstance(value, float):
        return f"{value:.{_COORDINATE_DECIMALS}f}"
    return str(value)


def _sort_key(row: driver_models.ContactRow) -> tuple[int, tuple[str, int], tuple[int, str]]:
    rank = list(driver_models.ContactKind).index(row.kind)
    return rank, design.reference_sort_key(row.reference), (len(row.pad), row.pad)
