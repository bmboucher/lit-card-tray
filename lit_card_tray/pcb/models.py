"""
Pydantic models for the KiCad board generator.

The main package never imports ``pcbnew``. Instead it describes what to build
with the request models in this module, writes them as JSON, and a worker
script running under KiCad's bundled Python (``pcb/worker.py``) executes them
and answers with the result models.

Board frame: x and y are the design frames of the project (y up, angles
counter-clockwise positive as seen from the component side). The worker maps a
board frame point (x, y) to the KiCad page (origin_x + x, origin_y - y).
Footprint-local coordinates in this module are also y up, with the footprint
unrotated and on the front side.

This module depends only on pydantic, shapely (only ``CopperItem``, a result model of the checks), the standard
library and the sibling ``lit_card_tray.models`` data module.
"""

import enum
import typing

import pydantic
import shapely.geometry.base

from lit_card_tray import models as base_models

###### ENUMERATIONS ######


class Layer(enum.StrEnum):
    """KiCad canonical layer names used by the generator."""

    FRONT_COPPER = "F.Cu"
    BACK_COPPER = "B.Cu"
    FRONT_MASK = "F.Mask"
    BACK_MASK = "B.Mask"
    FRONT_PASTE = "F.Paste"
    BACK_PASTE = "B.Paste"
    FRONT_SILK = "F.SilkS"
    BACK_SILK = "B.SilkS"
    FRONT_FAB = "F.Fab"
    BACK_FAB = "B.Fab"
    FRONT_COURTYARD = "F.CrtYd"
    BACK_COURTYARD = "B.CrtYd"
    EDGE_CUTS = "Edge.Cuts"
    USER_DRAWINGS = "Dwgs.User"
    USER_COMMENTS = "Cmts.User"
    ALL_COPPER = "*.Cu"
    ALL_MASK = "*.Mask"


class PadKind(enum.StrEnum):
    """Electrical and mechanical type of a pad."""

    SMD = "smd"
    THROUGH_HOLE = "through_hole"
    NON_PLATED_HOLE = "non_plated_hole"


class PadShape(enum.StrEnum):
    """Copper shape of a pad."""

    RECT = "rect"
    ROUNDRECT = "roundrect"
    CIRCLE = "circle"
    OVAL = "oval"


class FootprintKind(enum.StrEnum):
    """Mounting type recorded in a footprint's attributes."""

    SMD = "smd"
    THROUGH_HOLE = "through_hole"
    OTHER = "other"


class Justify(enum.StrEnum):
    """Horizontal text justification."""

    LEFT = "left"
    CENTER = "center"
    RIGHT = "right"


class VerticalJustify(enum.StrEnum):
    """Vertical text justification."""

    TOP = "top"
    CENTER = "center"
    BOTTOM = "bottom"


class ZoneConnection(enum.StrEnum):
    """How a copper zone connects to pads of its own net."""

    THERMAL = "thermal"
    SOLID = "solid"
    NONE = "none"


class WorkerCommand(enum.StrEnum):
    """Operations the KiCad worker script supports."""

    DESCRIBE = "describe"
    WRITE_FOOTPRINTS = "write_footprints"
    BUILD_BOARD = "build_board"
    INSPECT = "inspect"


###### DRAWING PRIMITIVES ######


class TextSpec(pydantic.BaseModel):
    """A text item on a board or inside a custom footprint."""

    text: str
    position: base_models.BoardPoint
    layer: Layer
    height: float
    thickness: float
    rotation: float = 0.0
    horizontal: Justify = Justify.CENTER
    vertical: VerticalJustify = VerticalJustify.CENTER
    mirrored: bool = False


class ShapeBase(pydantic.BaseModel):
    """Properties shared by all graphic shapes."""

    layer: Layer
    width: float


class LineShape(ShapeBase):
    """A straight segment."""

    kind: typing.Literal["line"] = "line"
    start: base_models.BoardPoint
    end: base_models.BoardPoint


class ArcShape(ShapeBase):
    """A circular arc through three points."""

    kind: typing.Literal["arc"] = "arc"
    start: base_models.BoardPoint
    mid: base_models.BoardPoint
    end: base_models.BoardPoint


class CircleShape(ShapeBase):
    """A circle."""

    kind: typing.Literal["circle"] = "circle"
    center: base_models.BoardPoint
    radius: float
    filled: bool = False


class RectShape(ShapeBase):
    """An axis-aligned rectangle given by two opposite corners."""

    kind: typing.Literal["rect"] = "rect"
    corner_a: base_models.BoardPoint
    corner_b: base_models.BoardPoint
    filled: bool = False


class PolygonShape(ShapeBase):
    """A closed polygon."""

    kind: typing.Literal["polygon"] = "polygon"
    points: list[base_models.BoardPoint]
    filled: bool = False


class Artwork(pydantic.BaseModel):
    """The outline of a logo, centred on the origin, y up, with height 1."""

    source: str
    points: list[base_models.BoardPoint]


class MarksPlacement(pydantic.BaseModel):
    """Where a board carries the author lines and the open source hardware logo."""

    text_top: base_models.BoardPoint
    """Centre of the first author line."""

    logo_center: base_models.BoardPoint
    logo_height: float

    layer: Layer = Layer.BACK_SILK
    """Silkscreen layer of the marks: the back (mirrored texts) by default, or the front."""

    author_lines: tuple[str, ...] | None = None
    """The author lines from top to bottom, when a board needs another order than ``marks.AUTHOR_LINES`` (name, email,
    date); None keeps that order. The lines must be the same three."""


type Shape = typing.Annotated[
    LineShape | ArcShape | CircleShape | RectShape | PolygonShape,
    pydantic.Field(discriminator="kind"),
]
"""Any graphic shape; the ``kind`` field selects the variant."""


class BoundingBox(pydantic.BaseModel):
    """An axis-aligned bounding box."""

    min_x: float
    min_y: float
    max_x: float
    max_y: float

    @property
    def width(self) -> float:
        """Extent along x."""
        return self.max_x - self.min_x

    @property
    def height(self) -> float:
        """Extent along y."""
        return self.max_y - self.min_y

    @property
    def center(self) -> base_models.BoardPoint:
        """Centre of the box."""
        return base_models.BoardPoint(x=(self.min_x + self.max_x) / 2, y=(self.min_y + self.max_y) / 2)


###### CUSTOM FOOTPRINTS ######


class PadSpec(pydantic.BaseModel):
    """A pad of a custom footprint, in footprint-local y-up coordinates."""

    name: str
    kind: PadKind
    shape: PadShape
    position: base_models.BoardPoint
    size: base_models.BoardPoint
    layers: list[Layer]
    drill: float | None = None
    corner_ratio: float = 0.25
    rotation: float = 0.0


class FootprintSpec(pydantic.BaseModel):
    """A custom footprint to write into a project library."""

    name: str
    description: str
    tags: str
    kind: FootprintKind
    pads: list[PadSpec]
    shapes: list[Shape] = []
    texts: list[TextSpec] = []
    reference_position: base_models.BoardPoint
    reference_layer: Layer = Layer.FRONT_SILK
    value_position: base_models.BoardPoint
    value_layer: Layer = Layer.FRONT_FAB
    text_height: float
    text_thickness: float
    exclude_from_bom: bool = False
    exclude_from_pos_files: bool = False
    board_only: bool = False
    model_path: str | None = None


###### DESCRIPTIONS OF EXISTING FOOTPRINTS ######


class PadDescription(pydantic.BaseModel):
    """Geometry of one pad in footprint-local y-up coordinates."""

    name: str
    kind: PadKind
    shape: PadShape
    position: base_models.BoardPoint
    size: base_models.BoardPoint
    rotation: float
    layers: list[Layer]
    drill: float | None


class FootprintDescription(pydantic.BaseModel):
    """Pads and layer bounding boxes of a library footprint, unrotated on the front side."""

    lib_id: str
    pads: list[PadDescription]
    courtyard: BoundingBox | None
    fabrication: BoundingBox | None
    silkscreen: BoundingBox | None
    exclude_from_bom: bool
    exclude_from_pos_files: bool
    board_only: bool

    def pad(self, name: str) -> PadDescription:
        """The pad with the given name."""
        for pad in self.pads:
            if pad.name == name:
                return pad
        raise KeyError(f"footprint {self.lib_id} has no pad {name!r}")


class FootprintCatalog(pydantic.BaseModel):
    """Descriptions of every library footprint a design uses, cached as a data file."""

    footprints: list[FootprintDescription]

    def find(self, lib_id: str) -> FootprintDescription:
        """The description of one footprint by library id."""
        for footprint in self.footprints:
            if footprint.lib_id == lib_id:
                return footprint
        raise KeyError(f"footprint {lib_id} is not in the catalog")


###### NETLIST ######


class FieldSpec(pydantic.BaseModel):
    """A named text property of a symbol or footprint (for example ``LCSC``)."""

    name: str
    value: str


class NetlistNode(pydantic.BaseModel):
    """One pin of one component on a net."""

    reference: str
    pin: str


class NetlistNet(pydantic.BaseModel):
    """A net as KiCad derives it from the schematic."""

    name: str
    nodes: list[NetlistNode]


class NetlistComponent(pydantic.BaseModel):
    """A schematic symbol as listed in the netlist."""

    reference: str
    value: str
    footprint: str
    symbol_uuid: str
    fields: list[FieldSpec]


class Netlist(pydantic.BaseModel):
    """Components and nets exported from a schematic."""

    components: list[NetlistComponent]
    nets: list[NetlistNet]

    def net_of(self, reference: str, pin: str) -> str:
        """Name of the net that the given component pin is on."""
        for net in self.nets:
            if any(node.reference == reference and node.pin == pin for node in net.nodes):
                return net.name
        raise KeyError(f"{reference} pin {pin} is not on any net")

    def component(self, reference: str) -> NetlistComponent:
        """The component with the given reference."""
        for component in self.components:
            if component.reference == reference:
                return component
        raise KeyError(reference)


###### PROJECT LIBRARY ######


class PartSource(pydantic.BaseModel):
    """A part (symbol or footprint) to copy from a KiCad standard library into the project library."""

    library: str
    name: str
    passive_pins: tuple[str, ...] = ()
    """Numbers of symbol pins whose electrical type is changed to passive in the project library copy."""
    drop_silkscreen: bool = False
    """Remove the front silkscreen graphics of a footprint from the project library copy (for a footprint whose
    graphics reach beyond the board edge)."""
    alias: str | None = None
    """Name under which the footprint is written to the project library, for a copy that differs from the standard
    footprint only in its 3D model."""
    model_path: str | None = None
    """3D model of the project library copy; replaces the model of the standard footprint (and ``library.MODEL_OVERRIDES``)."""

    @property
    def lib_id(self) -> str:
        """The ``Library:Name`` id of the part in the standard library."""
        return f"{self.library}:{self.name}"


class LibraryParts(pydantic.BaseModel):
    """The parts a board design needs in the project library."""

    symbols: list[PartSource]
    footprints: list[PartSource]
    custom_footprints: list[FootprintSpec]


###### PROJECT FILE (.kicad_pro) ######
# Field names equal KiCad's JSON keys.

DEFAULT_NET_CLASS_PRIORITY: int = 2147483647
SCHEMATIC_WIRE_WIDTH_MILS: int = 6
SCHEMATIC_BUS_WIDTH_MILS: int = 12
NO_COLOR: str = "rgba(0, 0, 0, 0.000)"


class DesignRules(pydantic.BaseModel):
    """Board design rules stored in the project file; all lengths in millimetres."""

    min_clearance: float
    min_track_width: float
    min_copper_edge_clearance: float
    min_through_hole_diameter: float
    min_via_diameter: float
    min_via_annular_width: float
    min_hole_to_hole: float
    min_hole_clearance: float
    min_silk_clearance: float
    min_text_height: float
    min_text_thickness: float


class NetClass(pydantic.BaseModel):
    """A net class: routing dimensions of its nets plus the schematic and board drawing attributes KiCad stores with it."""

    name: str
    clearance: float
    track_width: float
    via_diameter: float
    via_drill: float
    priority: int = DEFAULT_NET_CLASS_PRIORITY
    wire_width: int = SCHEMATIC_WIRE_WIDTH_MILS
    """Schematic wire width in mils; zero makes wires invisible in plots."""
    bus_width: int = SCHEMATIC_BUS_WIDTH_MILS
    line_style: int = 0
    schematic_color: str = NO_COLOR
    pcb_color: str = NO_COLOR
    diff_pair_gap: float = 0.25
    diff_pair_via_gap: float = 0.25
    diff_pair_width: float = 0.2
    microvia_diameter: float = 0.3
    microvia_drill: float = 0.1
    tuning_profile: str = ""


class NetClassPattern(pydantic.BaseModel):
    """Assignment of a net class to every net whose name matches a pattern."""

    netclass: str
    pattern: str

class ProjectMeta(pydantic.BaseModel):
    """File name and format version recorded in a project file."""

    filename: str
    version: int = 3


class DesignSettings(pydantic.BaseModel):
    """Design settings section of the board settings."""

    rules: DesignRules


class BoardSettings(pydantic.BaseModel):
    """Board section of a project file."""

    design_settings: DesignSettings


class NetSettingsMeta(pydantic.BaseModel):
    """Version of the net settings format."""

    version: int = 5


class NetSettings(pydantic.BaseModel):
    """Net classes of a project and the patterns that assign them to nets."""

    classes: list[NetClass]
    netclass_patterns: list[NetClassPattern] = []
    meta: NetSettingsMeta = NetSettingsMeta()


class SchematicDrawing(pydantic.BaseModel):
    """Schematic drawing defaults (mils for widths and sizes, as KiCad stores them)."""

    default_bus_thickness: float = 12.0
    default_junction_size: float = 40.0
    default_line_thickness: float = 6.0
    default_text_size: float = 50.0
    default_wire_thickness: float = 6.0
    junction_size_choice: int = 2
    label_size_ratio: float = 0.3
    overbar_offset_ratio: float = 1.23
    pin_symbol_size: float = 25.0
    text_offset_ratio: float = 0.0
    dashed_lines_dash_length_ratio: float = 12.0
    dashed_lines_gap_length_ratio: float = 3.0
    intersheets_ref_show: bool = False


class SchematicSettings(pydantic.BaseModel):
    """Schematic section of a project file."""

    drawing: SchematicDrawing = SchematicDrawing()


class ProjectFile(pydantic.BaseModel):
    """The parts of a ``.kicad_pro`` file the generator sets; KiCad fills in defaults for the rest."""

    board: BoardSettings
    meta: ProjectMeta
    net_settings: NetSettings
    schematic: SchematicSettings = SchematicSettings()
    sheets: list[list[str]]
    """Pairs of sheet UUID and sheet name."""


###### FABRICATION AND MECHANICAL OUTPUTS ######


class PlacedPart(pydantic.BaseModel):
    """One footprint in ``placement.json``; the origin is the board's lower-left corner."""

    reference: str
    footprint: str
    x: float
    y: float
    rotation: float
    side: base_models.BoardSide
    fabrication: BoundingBox | None
    body_height: float | None


class PlacementFile(pydantic.BaseModel):
    """Contents of ``placement.json``, consumed by the mechanical model."""

    board_length: float
    board_width: float
    board_thickness: float
    parts: list[PlacedPart]


class BomRow(pydantic.BaseModel):
    """One line of the JLCPCB bill of materials."""

    comment: str
    designators: list[str]
    footprint: str
    lcsc: str


class CplRow(pydantic.BaseModel):
    """One line of the JLCPCB component placement list (millimetres, drill/place origin)."""

    designator: str
    x: float
    y: float
    layer: str
    rotation: float


###### ERC AND DRC REPORTS ######


class Violation(pydantic.BaseModel):
    """One ERC or DRC finding."""

    type: str = ""
    severity: str = ""
    description: str = ""


class DrcFile(pydantic.BaseModel):
    """The parts of KiCad's DRC JSON report that are used."""

    violations: list[Violation] = []
    unconnected_items: list[Violation] = []
    schematic_parity: list[Violation] = []


class ErcSheet(pydantic.BaseModel):
    """One sheet of KiCad's ERC JSON report."""

    violations: list[Violation] = []


class ErcFile(pydantic.BaseModel):
    """The parts of KiCad's ERC JSON report that are used."""

    sheets: list[ErcSheet] = []


class RuleReport(pydantic.BaseModel):
    """All findings of one ERC or DRC run, by category."""

    violations: list[Violation]
    unconnected: list[Violation]
    parity: list[Violation]

    @property
    def total(self) -> int:
        """Number of findings of every kind."""
        return len(self.violations) + len(self.unconnected) + len(self.parity)


###### BOARD SPECIFICATION ######


class LibraryRef(pydantic.BaseModel):
    """A footprint library directory and its nickname."""

    nickname: str
    path: str


class PadNet(pydantic.BaseModel):
    """Assignment of a pad to a net."""

    pad: str
    net: str


class FootprintInstance(pydantic.BaseModel):
    """A footprint to place on the board."""

    reference: str
    value: str
    lib_id: str
    position: base_models.BoardPoint
    rotation: float = 0.0
    side: base_models.BoardSide = base_models.BoardSide.FRONT
    symbol_uuid: str | None = None
    """UUID of the schematic symbol; becomes the footprint path used by schematic parity checks."""
    fields: list[FieldSpec] = []
    pad_nets: list[PadNet] = []
    reference_layer: Layer = Layer.FRONT_FAB
    reference_visible: bool = False
    value_visible: bool = False
    board_only: bool | None = None
    exclude_from_bom: bool | None = None
    exclude_from_pos_files: bool | None = None
    dnp: bool | None = None


class TrackSpec(pydantic.BaseModel):
    """A straight copper track."""

    net: str
    layer: Layer
    start: base_models.BoardPoint
    end: base_models.BoardPoint
    width: float


class ViaSpec(pydantic.BaseModel):
    """A through via."""

    net: str
    position: base_models.BoardPoint
    drill: float
    diameter: float
    tented: bool = True


class KeepoutSpec(pydantic.BaseModel):
    """Rule-area restrictions; a zone with these set is a keep-out instead of a pour."""

    no_tracks: bool = True
    no_vias: bool = True
    no_pour: bool = True
    no_pads: bool = False
    no_footprints: bool = False


class ZoneSpec(pydantic.BaseModel):
    """A copper pour (net set) or a keep-out area (keepout set)."""

    net: str | None = None
    layers: list[Layer]
    outline: list[base_models.BoardPoint]
    clearance: float
    min_width: float
    connection: ZoneConnection = ZoneConnection.THERMAL
    thermal_gap: float = 0.5
    thermal_spoke_width: float = 0.5
    priority: int = 0
    name: str = ""
    keepout: KeepoutSpec | None = None


class StackupSpec(pydantic.BaseModel):
    """Layer stack of the board."""

    thickness: float
    copper_layers: int
    copper_thickness: float
    mask_color: str
    silk_color: str


class BoardSpec(pydantic.BaseModel):
    """Everything the worker needs to create one ``.kicad_pcb`` file."""

    pcb_path: str
    libraries: list[LibraryRef]
    origin: base_models.BoardPoint
    """KiCad page position of the board frame origin."""
    drill_origin: base_models.BoardPoint
    """Board frame position of the drill/place origin."""
    stackup: StackupSpec
    nets: list[str]
    footprints: list[FootprintInstance]
    tracks: list[TrackSpec] = []
    vias: list[ViaSpec] = []
    zones: list[ZoneSpec] = []
    shapes: list[Shape] = []
    texts: list[TextSpec] = []
    fill_zones: bool = True


###### WORKER REQUESTS ######


class WorkerRequest(pydantic.BaseModel):
    """Common part of every worker request."""

    command: WorkerCommand
    output_path: str
    """File the worker writes its JSON answer to."""


class DescribeRequest(WorkerRequest):
    """Ask for the geometry of library footprints."""

    command: WorkerCommand = WorkerCommand.DESCRIBE
    libraries: list[LibraryRef]
    lib_ids: list[str]


class WriteFootprintsRequest(WorkerRequest):
    """Write custom footprints into a ``.pretty`` directory."""

    command: WorkerCommand = WorkerCommand.WRITE_FOOTPRINTS
    library_dir: str
    footprints: list[FootprintSpec]


class BuildBoardRequest(WorkerRequest):
    """Build and save a board."""

    command: WorkerCommand = WorkerCommand.BUILD_BOARD
    board: BoardSpec


class InspectRequest(WorkerRequest):
    """Dump the contents of an existing board."""

    command: WorkerCommand = WorkerCommand.INSPECT
    pcb_path: str
    origin: base_models.BoardPoint


###### WORKER ANSWERS ######


class WorkerReceipt(pydantic.BaseModel):
    """Answer of the commands that write files: the names or paths written."""

    items: list[str]



class PadDump(pydantic.BaseModel):
    """A pad of a placed footprint, in board frame coordinates."""

    name: str
    net: str
    position: base_models.BoardPoint
    size: base_models.BoardPoint
    layers: list[Layer]
    kind: PadKind
    drill: float | None = None
    """Diameter of the hole of the pad, or None for a pad without one."""
    shape: PadShape = PadShape.RECT
    """Copper shape of the pad; a custom shape is dumped as its bounding rectangle."""


class FootprintDump(pydantic.BaseModel):
    """A placed footprint as stored in a board file."""

    reference: str
    value: str
    lib_id: str
    position: base_models.BoardPoint
    rotation: float
    side: base_models.BoardSide
    path: str
    fields: list[FieldSpec]
    pads: list[PadDump]
    fabrication: BoundingBox | None
    courtyard: BoundingBox | None
    silkscreen: BoundingBox | None
    reference_layer: Layer
    value_layer: Layer
    board_only: bool
    exclude_from_bom: bool
    exclude_from_pos_files: bool
    dnp: bool


class TrackDump(pydantic.BaseModel):
    """A track as stored in a board file."""

    net: str
    layer: Layer
    start: base_models.BoardPoint
    end: base_models.BoardPoint
    width: float


class ViaDump(pydantic.BaseModel):
    """A via as stored in a board file."""

    net: str
    position: base_models.BoardPoint
    drill: float
    diameter: float
    front_tented: bool
    back_tented: bool


class FillPolygon(pydantic.BaseModel):
    """One filled region of a pour on one copper layer: the outer ring and the rings of its holes (board frame)."""

    layer: Layer
    outline: list[base_models.BoardPoint]
    holes: list[list[base_models.BoardPoint]]


class ZoneDump(pydantic.BaseModel):
    """A zone as stored in a board file. The ``no_*`` flags are those of a keep-out (rule area) and are false for a pour;
    ``fill`` is the filled copper of a pour, each region with its layer (empty for a keep-out)."""

    net: str
    layers: list[Layer]
    bounds: BoundingBox
    filled: bool
    is_keepout: bool
    no_tracks: bool = False
    no_vias: bool = False
    no_pour: bool = False
    fill: list[FillPolygon] = []


class CopperItem(pydantic.BaseModel):
    """A track, via or pad of a board dump as a shapely shape, with the copper layers it is on."""

    model_config = pydantic.ConfigDict(arbitrary_types_allowed=True)

    label: str
    net: str
    layers: list[Layer]
    shape: shapely.geometry.base.BaseGeometry


class Terminal(pydantic.BaseModel):
    """A pad that a resistance path starts or ends at: all copper cells under its shape on its layers are one potential."""

    model_config = pydantic.ConfigDict(arbitrary_types_allowed=True)

    name: str
    layers: frozenset[Layer]
    shape: shapely.geometry.base.BaseGeometry


class Barrel(pydantic.BaseModel):
    """A plated hole that joins the front and back copper over the area of its shape."""

    model_config = pydantic.ConfigDict(arbitrary_types_allowed=True)

    x: float
    y: float
    resistance: float
    """Resistance of the whole plated wall, in ohm."""
    shape: shapely.geometry.base.BaseGeometry | None = None
    """Area in which the front and back cell pairs are joined, shared equally between them; None joins only the cell
    nearest to (x, y)."""


class NetCopper(pydantic.BaseModel):
    """All copper of one net: shapes per layer, the barrels between the layers, and the pads by name."""

    model_config = pydantic.ConfigDict(arbitrary_types_allowed=True)

    layers: dict[Layer, shapely.geometry.base.BaseGeometry]
    barrels: list[Barrel]
    terminals: dict[str, Terminal]


class Face(pydantic.BaseModel):
    """One face of a board: its copper layer and the matching side of the layout's per-face values."""

    model_config = pydantic.ConfigDict(frozen=True)

    layer: Layer
    side: base_models.BoardSide


class TextDump(pydantic.BaseModel):
    """A board-level text item with its rendered bounding box."""

    text: str
    layer: Layer
    bounds: BoundingBox
    height: float
    thickness: float
    mirrored: bool = False


class ShapeDump(pydantic.BaseModel):
    """A board-level graphic item with its bounding box."""

    layer: Layer
    bounds: BoundingBox
    width: float


class BoardDump(pydantic.BaseModel):
    """Contents of a board file in board frame coordinates."""

    thickness: float
    drill_origin: base_models.BoardPoint
    outline: BoundingBox | None
    footprints: list[FootprintDump]
    tracks: list[TrackDump]
    vias: list[ViaDump]
    zones: list[ZoneDump]
    texts: list[TextDump]
    shapes: list[ShapeDump]
