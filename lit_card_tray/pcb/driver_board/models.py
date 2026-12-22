"""Pydantic models of the driver board design: parts, line drivers, placement and stored routes."""

import enum
import typing

import pydantic

from lit_card_tray import models as base_models
from lit_card_tray.pcb import models as pcb_models


class PartSpec(pydantic.BaseModel):
    """One part of the bill of materials, with the library parts it uses."""

    reference: str
    value: str
    symbol_library: str
    """KiCad standard library the symbol is copied from."""
    symbol: str
    footprint_library: str
    """KiCad standard library the footprint is copied from (``""`` for a custom footprint)."""
    footprint: str
    lcsc: str = ""
    dnp: bool = False
    assembled: bool = True
    """Whether the part is in the BOM and the placement list (False for pads, jumpers and test points)."""
    side: base_models.BoardSide = base_models.BoardSide.FRONT


class LineDriver(pydantic.BaseModel):
    """One LED line and the driver half-bridge and MCU pins that control it."""

    line: str
    driver: str
    channel: str
    out_pin: str
    in1_pin: str
    in1_mcu_pin: str
    in2_pin: str
    in2_mcu_pin: str


class Placement(pydantic.BaseModel):
    """Position of a footprint on the board; the frame has its origin at the lower-left corner, y up."""

    reference: str
    x: float
    y: float
    rotation: float = 0.0
    side: base_models.BoardSide = base_models.BoardSide.FRONT


class LabelStyle(enum.StrEnum):
    """Where the back silkscreen name of a test contact lies relative to its pad (text as seen from the back)."""

    LEFT = "left"
    """Horizontal, centred a fixed distance toward -x from the pad centre, at the pad's y."""
    RIGHT = "right"
    """Horizontal, centred a fixed distance toward +x from the pad centre, at the pad's y."""
    BELOW_ROTATED = "below_rotated"
    """Rotated 90 degrees, centred on the pad's x, starting a little below the pad and reading downward from there."""
    ABOVE_HORIZONTAL = "above_horizontal"
    """Horizontal, centred on the pad's x, its bottom a little above the pad."""
    BELOW_HORIZONTAL = "below_horizontal"
    """Horizontal, centred on the pad's x, its top a little below the pad."""


class TestPoint(pydantic.BaseModel):
    """One test point (TP1 to TP29): a pad on the back with its net, its place and the back silkscreen name printed beside it.
    This is the only description of a test point: the parts list, the netlist, the placement, the silkscreen, the checks and
    the jig table all derive from it."""

    reference: str
    net: str
    label: str | None = None
    """Name printed on the back silkscreen; None where another label names the pad (the address row names TP11 to TP13)."""
    label_style: LabelStyle | None = None
    """Where the name lies relative to the pad; None exactly when there is no label."""
    x: float
    y: float
    """Centre of the pad on the back, in the board frame as seen from the front."""

    @pydantic.model_validator(mode="after")
    def _label_and_style_go_together(self) -> typing.Self:
        if (self.label is None) != (self.label_style is None):
            raise ValueError(f"{self.reference}: a label needs a style and a style needs a label")
        return self


class ContactKind(enum.StrEnum):
    """What a contact of the test-contact table is for."""

    TEST_PAD = "test pad"
    PROGRAMMING_PAD = "programming pad"
    LINK_HOLE = "link hole"
    UPDI_HEADER_HOLE = "UPDI header hole"
    CHAIN_CONNECTOR_HOLE = "chain connector hole"
    MOUNTING_HOLE = "mounting hole"


class ContactRow(pydantic.BaseModel):
    """One row of the test-contact table of the jig: a pad or hole with its position in the board frame (as seen from the
    front, origin at the lower-left corner)."""

    reference: str
    pad: str
    net: str
    kind: ContactKind
    x: float
    y: float
    x_from_back: float
    """x of the same point seen from the back with the board turned over about its vertical axis (board width minus x)."""
    pad_diameter: float
    drill: float | None = None
    """Drill diameter; None for a surface pad."""


class StoredRoutes(pydantic.BaseModel):
    """Routed copper stored in the package together with a hash of everything it depends on."""

    input_hash: str
    complete: bool
    """False for an unrouted board: the DRC may then report unconnected items (and nothing else)."""
    tracks: list[pcb_models.TrackSpec]
    vias: list[pcb_models.ViaSpec]


