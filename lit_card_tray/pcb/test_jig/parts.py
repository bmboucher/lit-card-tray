"""Library parts of the test jig PCB: copies of KiCad standard parts and the custom footprint of the pogo pin."""

import pathlib

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.pcb import catalog, library, models, mounting, transforms
from lit_card_tray.pcb.test_jig import design, pogo_model

POWER_FLAG_LIBRARY: str = "power"
POWER_FLAG_SYMBOL: str = "PWR_FLAG"
"""Symbol that marks a net as driven, so that ERC accepts power input pins on it."""

RESISTOR_DESCRIPTION: str = (
    "Axial resistor, 10.16 mm pitch, body 6.3 x 2.5 mm on the fabrication layer only: the board prints the reference and "
    "value between the pads."
)

RESISTOR_MODEL_PATH: str = (
    f"{library.MODEL_DIR_VARIABLE}/Resistor_THT.3dshapes/R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal.step"
)
"""Standard 3D model of the 0207 axial resistor: origin at pad 1, pad 2 at +10.16 mm in x."""

_GREEN_LED_COPY: str = "LED_D5.0mm_Green"
_GREEN_LED_MODEL: str = f"{library.MODEL_DIR_VARIABLE}/LED_THT.3dshapes/LED_D5.0mm_Green.step"

POGO_DESCRIPTION: str = (
    f"Generic spring-loaded pin, 9.0 mm long with a 1.5 mm barrel: one plated hole of {constants.POGO_HOLE_DRILL:g} mm for the "
    f"{constants.POGO_TAIL_DIAMETER:g} mm tail, round pad of {constants.POGO_PAD_DIAMETER:g} mm on both copper layers. The flange "
    "covers the front pad, so the tail is soldered from the back. The fabrication circle is the flange; the courtyard circle "
    "is the counterbore of the spacer. Not in the position files."
)

_COURTYARD_WIDTH: float = 0.05
_FAB_WIDTH: float = 0.1
_FAB_TEXT_HEIGHT: float = 1.0
_FAB_TEXT_THICKNESS: float = 0.15
_TEXT_OFFSET: float = 2.0
_PAD_LAYERS: list[models.Layer] = [models.Layer.ALL_COPPER, models.Layer.ALL_MASK]
_RESISTOR_PITCH: float = 10.16
_RESISTOR_PAD_DIAMETER: float = 1.6
_RESISTOR_DRILL: float = 0.8
_RESISTOR_BODY_LENGTH: float = 6.3
_RESISTOR_BODY_DIAMETER: float = 2.5
_RESISTOR_COURTYARD_X: float = 1.075
_RESISTOR_COURTYARD_Y: float = 1.525
_RESISTOR_COURTYARD_GROWTH: float = 0.01
"""The right edge of the resistor courtyard lies this far beyond the symmetric position, (the symmetric position gives a width that does not round to the catalog grid)."""
_SYMBOL_PASSIVE_PINS: dict[str, tuple[str, ...]] = {"RaspberryPi_Pico": design.PICO_PASSIVE_PINS}


def footprint_ids() -> list[str]:
    """Library ids of every footprint the jig PCB uses (the contents of its footprint catalog)."""
    names = {part.footprint for part in design.parts()} | {mounting.FOOTPRINT_NAME}
    return sorted(f"{constants.PCB_LIBRARY_NAME}:{name}" for name in names)


def refresh_catalog(library_root: pathlib.Path) -> None:
    """Build the project library and the cached footprint catalog from the current sources. The router request, and so
    the hash of the stored routes, reads the catalog: call this before either is made."""
    library.build_library(library_root, library_parts())
    pogo_model.write(library_root)
    catalog.rebuild_catalog(design.BOARD_NAME, library_root, footprint_ids())


def _footprint_source(library_name: str, name: str) -> models.PartSource:
    """Where a footprint of the design comes from: the standard library, or a copy of one with another 3D model."""
    if name == design.GREEN_LED_FOOTPRINT:
        return models.PartSource(
            library=library_name, name=design.LED_FOOTPRINT, alias=design.GREEN_LED_FOOTPRINT, model_path=_GREEN_LED_MODEL
        )
    return models.PartSource(library=library_name, name=name)


def library_parts() -> models.LibraryParts:
    """Everything the jig PCB needs in the project library."""
    parts = design.parts()
    symbols = {(part.symbol_library, part.symbol) for part in parts} | {(POWER_FLAG_LIBRARY, POWER_FLAG_SYMBOL)}
    footprints = {(part.footprint_library, part.footprint) for part in parts if part.footprint_library}
    return models.LibraryParts(
        symbols=[
            models.PartSource(library=library_name, name=name, passive_pins=_SYMBOL_PASSIVE_PINS.get(name, ()))
            for library_name, name in sorted(symbols)
        ],
        footprints=[_footprint_source(library_name, name) for library_name, name in sorted(footprints)],
        custom_footprints=[pogo_pin(), resistor(), mounting.footprint()],
    )


def pogo_pin() -> models.FootprintSpec:
    """The pogo pin footprint: origin at the pad, one plated hole, fabrication circle of the flange, courtyard circle of
    the spacer's counterbore."""
    pad = models.PadSpec(
        name="1",
        kind=models.PadKind.THROUGH_HOLE,
        shape=models.PadShape.CIRCLE,
        position=base_models.BoardPoint(x=0.0, y=0.0),
        size=base_models.BoardPoint(x=constants.POGO_PAD_DIAMETER, y=constants.POGO_PAD_DIAMETER),
        layers=_PAD_LAYERS,
        drill=constants.POGO_HOLE_DRILL,
    )
    origin = base_models.BoardPoint(x=0.0, y=0.0)
    courtyard_radius = transforms.round_coordinate(constants.TEST_JIG_POGO_COURTYARD_DIAMETER / 2)
    flange_radius = transforms.round_coordinate(constants.POGO_FLANGE_DIAMETER / 2)
    return models.FootprintSpec(
        name=design.POGO_FOOTPRINT,
        description=POGO_DESCRIPTION,
        tags="pogo pin test jig through hole",
        kind=models.FootprintKind.THROUGH_HOLE,
        pads=[pad],
        shapes=[
            models.CircleShape(layer=models.Layer.FRONT_COURTYARD, width=_COURTYARD_WIDTH, center=origin, radius=courtyard_radius),
            models.CircleShape(layer=models.Layer.FRONT_FAB, width=_FAB_WIDTH, center=origin, radius=flange_radius),
        ],
        reference_position=transforms.rounded_point(0.0, courtyard_radius + _TEXT_OFFSET),
        reference_layer=models.Layer.FRONT_FAB,
        value_position=transforms.rounded_point(0.0, -(courtyard_radius + _TEXT_OFFSET)),
        text_height=_FAB_TEXT_HEIGHT,
        text_thickness=_FAB_TEXT_THICKNESS,
        exclude_from_pos_files=True,
        model_path=pogo_model.MODEL_PATH_IN_FOOTPRINT,
    )


def resistor() -> models.FootprintSpec:
    """The axial resistor footprint of 10.16 mm pitch without a silkscreen body, so that the board prints the reference and
    the value in the free space between the pads (the standard footprint's outline would cross the text)."""
    pads = [
        models.PadSpec(
            name=name,
            kind=models.PadKind.THROUGH_HOLE,
            shape=models.PadShape.CIRCLE,
            position=transforms.rounded_point(offset, 0.0),
            size=base_models.BoardPoint(x=_RESISTOR_PAD_DIAMETER, y=_RESISTOR_PAD_DIAMETER),
            layers=_PAD_LAYERS,
            drill=_RESISTOR_DRILL,
        )
        for name, offset in (("1", 0.0), ("2", _RESISTOR_PITCH))
    ]
    middle = _RESISTOR_PITCH / 2
    courtyard = models.RectShape(
        layer=models.Layer.FRONT_COURTYARD,
        width=_COURTYARD_WIDTH,
        corner_a=transforms.rounded_point(-_RESISTOR_COURTYARD_X, -_RESISTOR_COURTYARD_Y),
        corner_b=transforms.rounded_point(_RESISTOR_PITCH + _RESISTOR_COURTYARD_X + _RESISTOR_COURTYARD_GROWTH, _RESISTOR_COURTYARD_Y),
    )
    body = models.RectShape(
        layer=models.Layer.FRONT_FAB,
        width=_FAB_WIDTH,
        corner_a=transforms.rounded_point(middle - _RESISTOR_BODY_LENGTH / 2, -_RESISTOR_BODY_DIAMETER / 2),
        corner_b=transforms.rounded_point(middle + _RESISTOR_BODY_LENGTH / 2, _RESISTOR_BODY_DIAMETER / 2),
    )
    return models.FootprintSpec(
        name=design.RESISTOR_FOOTPRINT,
        description=RESISTOR_DESCRIPTION,
        tags="resistor axial through hole",
        kind=models.FootprintKind.THROUGH_HOLE,
        pads=pads,
        shapes=[courtyard, body],
        reference_position=transforms.rounded_point(middle, _RESISTOR_COURTYARD_Y + _TEXT_OFFSET),
        reference_layer=models.Layer.FRONT_FAB,
        value_position=transforms.rounded_point(middle, -(_RESISTOR_COURTYARD_Y + _TEXT_OFFSET)),
        text_height=_FAB_TEXT_HEIGHT,
        text_thickness=_FAB_TEXT_THICKNESS,
        model_path=RESISTOR_MODEL_PATH,
    )
