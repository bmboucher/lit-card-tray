"""
Pydantic models describing a KiCad schematic to generate.

Sheet coordinates are millimetres with y pointing down (KiCad's convention),
on the 1.27 mm grid. Library symbol coordinates are y up, which is why pin
positions are converted when symbols are placed (see ``symbols``).
"""

import enum

import pydantic

from lit_card_tray import models as base_models
from lit_card_tray.pcb import models as pcb_models


class LabelShape(enum.StrEnum):
    """Flag shape of a global label."""

    INPUT = "input"
    OUTPUT = "output"
    BIDIRECTIONAL = "bidirectional"
    TRI_STATE = "tri_state"
    PASSIVE = "passive"


class PinGeometry(pydantic.BaseModel):
    """A pin of a library symbol; coordinates are y up, relative to the symbol origin."""

    number: str
    name: str
    x: float
    y: float
    angle: float
    length: float


class SymbolInstance(pydantic.BaseModel):
    """A placed symbol."""

    reference: str
    library_symbol: str
    """Name of the symbol in the project library (without the library nickname)."""
    value: str
    position: base_models.BoardPoint
    rotation: int = 0
    """Counter-clockwise rotation in degrees as seen on screen: 0, 90, 180 or 270."""
    footprint: str
    fields: list[pcb_models.FieldSpec] = []
    reference_position: base_models.BoardPoint
    value_position: base_models.BoardPoint
    in_bom: bool = True
    on_board: bool = True
    dnp: bool = False


class Wire(pydantic.BaseModel):
    """A wire segment."""

    start: base_models.BoardPoint
    end: base_models.BoardPoint


class GlobalLabel(pydantic.BaseModel):
    """A global label; every label with the same text is the same net, with no sheet prefix."""

    text: str
    position: base_models.BoardPoint
    rotation: int = 0
    shape: LabelShape = LabelShape.PASSIVE


class NoConnect(pydantic.BaseModel):
    """A no-connect flag on an unused pin."""

    position: base_models.BoardPoint


class TextNote(pydantic.BaseModel):
    """Free text on the sheet."""

    text: str
    position: base_models.BoardPoint


class TitleBlock(pydantic.BaseModel):
    """Title block fields."""

    title: str
    revision: str
    company: str
    date: str
    comments: list[str] = []


class SchematicSpec(pydantic.BaseModel):
    """A complete single-sheet schematic."""

    project_name: str
    paper: str
    title_block: TitleBlock
    symbols: list[SymbolInstance]
    wires: list[Wire]
    junctions: list[base_models.BoardPoint] = []
    labels: list[GlobalLabel] = []
    no_connects: list[NoConnect] = []
    notes: list[TextNote] = []
