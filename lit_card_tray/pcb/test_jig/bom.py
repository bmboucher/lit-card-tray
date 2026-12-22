"""The Digi-Key bill of materials of the jig, generated from the parts table."""

import csv
import pathlib

from lit_card_tray.pcb.test_jig import design, models

BOM_NAME: str = "bom_digikey.csv"
COLUMNS: tuple[str, ...] = (
    "Quantity",
    "Manufacturer Part Number",
    "Manufacturer",
    "Digi-Key Part Number",
    "Description",
    "References",
    "Customer Reference",
)
CUSTOMER_REFERENCE: str = "card tray test jig"
"""Customer reference column of every row, so that the order is recognisable in the Digi-Key cart."""


def rows() -> list[models.BomRow]:
    """One row per distinct part: the parts of the PCB (one per manufacturer part number, the Pico excluded), then the
    items that have no footprint (sockets, feet)."""
    grouped: dict[str, list[models.PartSpec]] = {}
    for part in design.parts():
        if part.purchased and part.assembled:
            grouped.setdefault(part.mpn, []).append(part)
    result = [_part_row(group) for group in grouped.values()]
    result.sort(key=lambda row: _first_reference_key(row.references))
    result += [_item_row(item) for item in design.BOM_ONLY_ITEMS]
    return result


def write_digikey_csv(path: pathlib.Path) -> None:
    """Write the BOM as CSV."""
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(COLUMNS)
        for row in rows():
            writer.writerow(
                [row.quantity, row.mpn, row.manufacturer, row.digikey, row.description, row.references, row.customer_reference]
            )


###### PRIVATE ######


def _first_reference_key(references: str) -> tuple[str, int]:
    return design.reference_sort_key(references.split(",")[0].strip())


def _part_row(group: list[models.PartSpec]) -> models.BomRow:
    first = group[0]
    ordered = sorted(group, key=lambda part: design.reference_sort_key(part.reference))
    return models.BomRow(
        quantity=first.quantity_to_buy if first.quantity_to_buy is not None else len(group),
        mpn=first.mpn,
        manufacturer=first.manufacturer,
        digikey=first.digikey,
        description=first.description,
        references=", ".join(part.reference for part in ordered),
        customer_reference=CUSTOMER_REFERENCE,
    )


def _item_row(item: models.BomOnlyItem) -> models.BomRow:
    return models.BomRow(
        quantity=item.quantity,
        mpn=item.mpn,
        manufacturer=item.manufacturer,
        digikey=item.digikey,
        description=item.description,
        references=item.references,
        customer_reference=CUSTOMER_REFERENCE,
    )
