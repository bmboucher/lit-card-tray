"""Library parts of the driver board: copies of KiCad standard parts and the custom footprints of the LED link holes
(J4) and of the pogo-pin programming pads (J5)."""

import pathlib

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.layout import driver as driver_layout
from lit_card_tray.pcb import catalog, library, models, mounting, transforms
from lit_card_tray.pcb.driver_board import design

LINK_HOLES_DESCRIPTION: str = (
    "Row of 8 plated through holes (1.0 mm drill, 1.7 mm round pads on both layers, 2.54 mm pitch) for the "
    "hand-soldered wires to the pads of the LED board. Designed for the back side: pad 1 is at the right as seen "
    "from the back."
)
POGO_PADS_DESCRIPTION: str = (
    "Row of 3 round bare copper pads (copper and mask opening, no paste) for the pogo pins of a programming jig: "
    "UPDI, GND, 3V3. Designed for the back side (drawn on the front layers; KiCad mirrors them when the part is "
    "placed on the back). Pad 1 is at the origin."
)
POGO_PADS_COUNT: int = 3
"""Number of pads of J5, the pogo-pin programming pads."""
POWER_FLAG_LIBRARY: str = "power"
POWER_FLAG_SYMBOL: str = "PWR_FLAG"
"""Symbol that marks a net as driven, so that ERC accepts power input pins on it."""

DRIVER_SYMBOL: str = "DRV8833PWP"
GROUNDED_SENSE_PINS: tuple[str, ...] = (design.DRIVER_PIN_AISEN, design.DRIVER_PIN_BISEN)
"""Current sense pins of the driver, tied to ground here; they are bidirectional in KiCad's symbol, which ERC
would flag against the ground power flag, so the project copy of the symbol makes them passive."""

_COURTYARD_WIDTH: float = 0.05
_COURTYARD_MARGIN: float = 0.25
_FAB_TEXT_HEIGHT: float = 1.0
_FAB_TEXT_THICKNESS: float = 0.15
_TEXT_OFFSET: float = 2.0
_POGO_PAD_LAYERS: list[models.Layer] = [models.Layer.FRONT_COPPER, models.Layer.FRONT_MASK]
_HOLE_PAD_LAYERS: list[models.Layer] = [models.Layer.ALL_COPPER, models.Layer.ALL_MASK]


def footprint_ids() -> list[str]:
    """Library ids of every footprint the driver board uses (the contents of its footprint catalog)."""
    names = {part.footprint for part in design.parts()} | {mounting.FOOTPRINT_NAME}
    return sorted(f"{constants.PCB_LIBRARY_NAME}:{name}" for name in names)


def refresh_catalog(library_root: pathlib.Path) -> None:
    """Build the project library and the cached footprint catalog from the current sources. The router request, and so
    the hash of the stored routes, reads the catalog: call this before either is made."""
    library.build_library(library_root, library_parts())
    catalog.rebuild_catalog(design.BOARD_NAME, library_root, footprint_ids())


def library_parts() -> models.LibraryParts:
    """Everything the driver board needs in the project library."""
    parts = design.parts()
    symbols = {(part.symbol_library, part.symbol) for part in parts} | {(POWER_FLAG_LIBRARY, POWER_FLAG_SYMBOL)}
    footprints = {(part.footprint_library, part.footprint) for part in parts if part.footprint_library}
    return models.LibraryParts(
        symbols=[
            models.PartSource(
                library=library, name=name, passive_pins=GROUNDED_SENSE_PINS if name == DRIVER_SYMBOL else ()
            )
            for library, name in sorted(symbols)
        ],
        footprints=[
            models.PartSource(library=library, name=name, drop_silkscreen=name in design.CHAIN_FOOTPRINTS)
            for library, name in sorted(footprints)
        ],
        custom_footprints=[link_holes(), pogo_pads(), mounting.footprint()],
    )


def link_pad_centers() -> list[base_models.BoardPoint]:
    """Centres of the eight link pads in the board frame as seen from the front, in pad order (increasing x)."""
    center_y = link_pad_center_y()
    return [base_models.BoardPoint(x=pad.board_x, y=center_y) for pad in driver_layout.link_pads()]


def link_pad_center_y() -> float:
    """Height of the link pad centres above the board's bottom edge."""
    return constants.DRIVER_LINK_HOLE_HEIGHT


def pogo_pad_offsets() -> list[float]:
    """x of each J5 pad from pad 1 (the footprint origin), in pad order."""
    return [transforms.round_coordinate(index * constants.DRIVER_POGO_PAD_PITCH) for index in range(POGO_PADS_COUNT)]


def link_holes() -> models.FootprintSpec:
    """The J4 footprint, origin at the centre of the hole row, pads on the front layers (it is placed flipped to the back)."""
    offsets = [transforms.round_coordinate(center.x - constants.DRIVER_BOARD_WIDTH / 2) for center in link_pad_centers()]
    pads = [
        models.PadSpec(
            name=str(number),
            kind=models.PadKind.THROUGH_HOLE,
            shape=models.PadShape.CIRCLE,
            position=transforms.rounded_point(offset, 0.0),
            size=base_models.BoardPoint(x=constants.DRIVER_LINK_PAD_DIAMETER, y=constants.DRIVER_LINK_PAD_DIAMETER),
            layers=_HOLE_PAD_LAYERS,
            drill=constants.DRIVER_LINK_HOLE_DRILL,
        )
        for number, offset in enumerate(offsets, start=1)
    ]
    return _row_footprint(
        name=design.LINK_HOLES_FOOTPRINT,
        description=LINK_HOLES_DESCRIPTION,
        tags="solder wire link through hole",
        kind=models.FootprintKind.THROUGH_HOLE,
        pads=pads,
        diameter=constants.DRIVER_LINK_PAD_DIAMETER,
    )


def pogo_pads() -> models.FootprintSpec:
    """The J5 footprint, origin at pad 1, three round pads in a row to the right of it drawn on the front layers (no holes,
    no paste); it is placed flipped to the back."""
    pads = [
        models.PadSpec(
            name=str(number),
            kind=models.PadKind.SMD,
            shape=models.PadShape.CIRCLE,
            position=transforms.rounded_point(offset, 0.0),
            size=base_models.BoardPoint(x=constants.DRIVER_POGO_PAD_DIAMETER, y=constants.DRIVER_POGO_PAD_DIAMETER),
            layers=_POGO_PAD_LAYERS,
        )
        for number, offset in enumerate(pogo_pad_offsets(), start=1)
    ]
    return _row_footprint(
        name=design.POGO_PADS_FOOTPRINT,
        description=POGO_PADS_DESCRIPTION,
        tags="pogo pads programming UPDI",
        kind=models.FootprintKind.SMD,
        pads=pads,
        diameter=constants.DRIVER_POGO_PAD_DIAMETER,
    )


###### PRIVATE ######


def _row_footprint(
    name: str,
    description: str,
    tags: str,
    kind: models.FootprintKind,
    pads: list[models.PadSpec],
    diameter: float,
) -> models.FootprintSpec:
    """A footprint of a row of round pads of the given diameter along x: a courtyard around the row, a body outline
    that bounds the pads, and the reference and value texts above and below. Not in the BOM or the position files."""
    low = min(pad.position.x for pad in pads) - diameter / 2
    high = max(pad.position.x for pad in pads) + diameter / 2
    half_height = diameter / 2 + _COURTYARD_MARGIN
    middle = transforms.round_coordinate((low + high) / 2)
    courtyard = models.RectShape(
        layer=models.Layer.FRONT_COURTYARD,
        width=_COURTYARD_WIDTH,
        corner_a=transforms.rounded_point(low - _COURTYARD_MARGIN, -half_height),
        corner_b=transforms.rounded_point(high + _COURTYARD_MARGIN, half_height),
    )
    body = models.RectShape(
        layer=models.Layer.FRONT_FAB,
        width=_COURTYARD_WIDTH,
        corner_a=transforms.rounded_point(low, -half_height + _COURTYARD_MARGIN),
        corner_b=transforms.rounded_point(high, half_height - _COURTYARD_MARGIN),
    )
    return models.FootprintSpec(
        name=name,
        description=description,
        tags=tags,
        kind=kind,
        pads=pads,
        shapes=[courtyard, body],
        reference_position=transforms.rounded_point(middle, half_height + _TEXT_OFFSET),
        reference_layer=models.Layer.FRONT_FAB,
        value_position=transforms.rounded_point(middle, -half_height - _TEXT_OFFSET),
        text_height=_FAB_TEXT_HEIGHT,
        text_thickness=_FAB_TEXT_THICKNESS,
        exclude_from_bom=True,
        exclude_from_pos_files=True,
    )
