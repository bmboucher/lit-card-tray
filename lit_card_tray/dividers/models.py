"""Pydantic models of the divider sheet drawings, and of a drawing as read back from a DXF file."""

import enum

import pydantic


class LaserAction(enum.StrEnum):
    """What the laser does with a shape."""

    CUT = "cut"
    """Cut through along the outline."""
    AREA_ENGRAVING = "area engraving"
    """Engrave the whole area inside the outline."""


class Bounds(pydantic.BaseModel):
    """An axis-parallel rectangle in the drawing frame: x across the sheet, y from the bottom edge to the top edge."""

    x_min: float
    """Left side."""
    y_min: float
    """Lower side."""
    x_max: float
    """Right side."""
    y_max: float
    """Upper side."""

    @property
    def width(self) -> float:
        """Extent in x."""
        return self.x_max - self.x_min

    @property
    def height(self) -> float:
        """Extent in y."""
        return self.y_max - self.y_min

    @property
    def corners(self) -> list[tuple[float, float]]:
        """The four corners, counter-clockwise from the lower left."""
        return [(self.x_min, self.y_min), (self.x_max, self.y_min), (self.x_max, self.y_max), (self.x_min, self.y_max)]


class Shape(pydantic.BaseModel):
    """One closed rectangle of a drawing and what the laser does with it."""

    action: LaserAction
    """Cutting or area engraving."""
    bounds: Bounds
    """The rectangle."""


class SheetDrawing(pydantic.BaseModel):
    """The drawing of one divider sheet, written to one DXF file."""

    stem: str
    """File name without extension."""
    title: str
    """Heading of the drawing in the picture."""
    length: float
    """Length of the laser-cut part, from the bottom edge to the top edge."""
    band_height: float | None = None
    """Engraved height of the matt band, which starts ``DIVIDER_MATT_BAND_INSET`` below the top edge; None for the blank
    that gets the sanded bevel."""
    shapes: list[Shape]
    """The cutting outline, followed by the matt band if there is one."""

    @property
    def file_name(self) -> str:
        """Name of the DXF file."""
        return f"{self.stem}.dxf"


class DividerPlan(pydantic.BaseModel):
    """Every drawing of the divider sheets."""

    drawings: list[SheetDrawing]
    """The bevel blank, then one drawing per matt band height."""


class DxfPolyline(pydantic.BaseModel):
    """A polyline as read from a DXF file."""

    layer: str
    """Layer name."""
    color: int
    """AutoCAD colour index given on the entity (256 means by layer)."""
    closed: bool
    """Whether the closed flag is set."""
    points: list[tuple[float, float]]
    """Vertices in file order."""


class DxfDocument(pydantic.BaseModel):
    """What the reader takes from a DXF file."""

    version: str | None
    """Header variable $ACADVER."""
    units: int | None
    """Header variable $INSUNITS."""
    measurement: int | None
    """Header variable $MEASUREMENT."""
    layers: dict[str, int]
    """AutoCAD colour index of every layer of the layer table, by name."""
    polylines: list[DxfPolyline]
    """Every lightweight polyline of the model space."""
    other_entities: list[str]
    """Types of the other entities of the model space."""
