"""
Pydantic models for the mechanical build: part registry, export jobs, views, checks and reports.

Pure data: this module imports only pydantic, the standard library and other pure data modules.
Models that hold triangle meshes or other geometry objects are in ``mesh_models``.
"""

import collections.abc
import enum
import math
import pathlib
import re
import typing

import pydantic

from lit_card_tray import constants, models
from lit_card_tray.pcb import models as pcb_models

type ScadValue = bool | int | float | str | collections.abc.Sequence[ScadValue]
"""A value that can be written to OpenSCAD: a flag, a number, text or a nested list of those."""


class PartKind(enum.StrEnum):
    """Role of a part in the assembly; selects its colour and render treatment."""

    BODY = "body"
    LIGHT_PIPE = "light_pipe"
    LED_BOARD = "led_board"
    LED = "led"
    RESISTOR = "resistor"
    DRIVER_BOARD = "driver_board"
    DRIVER_COMPONENT = "driver_component"
    CARD = "card"
    INSERT = "insert"
    SCREW = "screw"
    PAD = "pad"
    LINK = "link"
    WIRE = "wire"
    CHAIN_CONNECTOR = "chain_connector"
    PROGRAM_SOCKET = "program_socket"
    CONTROLLER_BOARD = "controller_board"
    CONTROLLER_COMPONENT = "controller_component"
    BUTTON = "button"
    SENSOR = "sensor"
    BATTERY = "battery"
    MODULE_BOARD = "module_board"
    MODULE_COMPONENT = "module_component"
    BOX = "box"
    LID = "lid"


class TraySelector(enum.StrEnum):
    """Which printed part of a tray piece: the opaque body or the translucent light pipes.

    The values are the ``part`` selector of tray_piece.scad and appear in the STL file names.
    """

    BODY = "body"
    LIGHT_PIPES = "light_pipes"


class SectionPlane(enum.StrEnum):
    """Which plane a section is taken in (the plan plane XY has X horizontal and Y vertical)."""

    XZ = "xz"
    YZ = "yz"
    XY = "xy"


class PartSpec(pydantic.BaseModel):
    """A named part that row_assembly.scad can export on its own."""

    name: str
    kind: PartKind
    board: models.LedBoardId | None = None
    """LED board the part belongs to or sits on; None for parts shared by the row."""
    piece: models.PieceId | models.ControllerPieceId | None = None
    """Printed tray piece the part belongs to or stands in; None for parts that belong to neither."""


class ExportJob(pydantic.BaseModel):
    """One OpenSCAD invocation: render ``scad_file`` with ``defines`` into ``output``."""

    scad_file: pathlib.Path
    output: pathlib.Path
    defines: dict[str, str] = pydantic.Field(default_factory=lambda: {})
    """Values for ``-D name=value``; string values must include their quotes."""
    input_files: list[pathlib.Path] = pydantic.Field(default_factory=lambda: [])
    """Files the SCAD imports (e.g. board STLs); a change in their content makes the cached output stale."""


class View(pydantic.BaseModel):
    """A camera: look at ``focal`` from along ``direction`` at ``distance``."""

    focal: tuple[float, float, float]
    direction: tuple[float, float, float]
    distance: float
    up: tuple[float, float, float] = (0.0, 0.0, 1.0)
    parallel_scale: float | None = None


class PartPicture(pydantic.BaseModel):
    """One titled picture of a single printed part."""

    suffix: str
    """Ending of the file name, after the part's name."""
    direction: tuple[float, float, float]
    """Direction from the centre of the part towards the camera."""
    up: tuple[float, float, float]
    """Direction that points up in the picture."""
    title: str
    """Title written above the picture."""


class DriverComponent(pydantic.BaseModel):
    """A component box on the driver board's component face (driver board frame)."""

    name: str
    center_x: float
    center_y: float
    size_x: float
    size_y: float
    height: float


class Bounds(pydantic.BaseModel):
    """An axis-aligned box: minimum and maximum corner."""

    low: tuple[float, float, float]
    high: tuple[float, float, float]

    @property
    def size(self) -> tuple[float, float, float]:
        """Extent along X, Y and Z."""
        return (self.high[0] - self.low[0], self.high[1] - self.low[1], self.high[2] - self.low[2])


class Region(Bounds):
    """A plan region (the Z values of the bounds are not used)."""


class OpeningProbe(pydantic.BaseModel):
    """Where the edges of an opening through the tray are measured: a label, and the X positions and the heights at
    which rays along Y are cast from inside it."""

    label: str
    x_values: list[float]
    z_values: list[float]


class ConstantEntry(pydantic.BaseModel):
    """One constant of constants.py as written to dimensions.scad."""

    name: str
    value: ScadValue
    doc: str


class SectionHeader(pydantic.BaseModel):
    """A section header line of constants.py: its line number and title."""

    line: int
    title: str


class ConstantSection(pydantic.BaseModel):
    """A titled group of constants."""

    title: str
    entries: list[ConstantEntry]


class DerivedValue(pydantic.BaseModel):
    """One value derived from the layout, as written to dimensions.scad."""

    comment: str
    name: str
    value: ScadValue


class Measurement(pydantic.BaseModel):
    """A measured distance or length in millimetres, with the value the design expects (if any)."""

    name: str
    value_mm: float
    expected_mm: float | None = None

    @property
    def matches_expectation(self) -> bool:
        """Whether the value agrees with the expectation (always true when none is given)."""
        return self.expected_mm is None or abs(self.value_mm - self.expected_mm) <= constants.EXPECTATION_TOLERANCE_MM


class CheckResult(pydantic.BaseModel):
    """Outcome of one pass/fail fit check."""

    name: str
    passed: bool
    detail: str
    heading: str = ""
    """Report heading the check is listed under."""


class Labelled(pydantic.BaseModel):
    """A measured value together with the name of the thing it was measured on."""

    label: str
    value: float


class Expected(pydantic.BaseModel):
    """A measured value together with the value the layout gives for it and the name of the thing measured."""

    label: str
    measured: float
    expected: float

    @property
    def error(self) -> float:
        """Measured minus expected."""
        return self.measured - self.expected


class BoardPad(pydantic.BaseModel):
    """A pad read from a KiCad board file: footprint reference, pad name, net, layers and centre (placement frame)."""

    reference: str
    name: str
    net: str
    layers: list[str]
    center_x: float
    center_y: float
    size_x: float
    size_y: float
    kind: str = ""
    """Pad type in the board file (``thru_hole``, ``smd``, ``np_thru_hole``)."""
    drill: float = 0.0
    """Drill diameter of a through-hole pad (0 for a surface pad)."""


class BoardHole(pydantic.BaseModel):
    """An unplated hole read from a KiCad board file (placement frame: origin at the lower-left corner)."""

    reference: str
    center_x: float
    center_y: float
    diameter: float


class ExpectedBridge(pydantic.BaseModel):
    """A horizontal downward face the design contains: its kind, print-frame height and plan rectangle."""

    kind: str
    """Kind of face (cavity ceiling, insert hole end, ...); the number of patches of each kind is compared with the layout's."""
    height: float
    x_start: float
    x_end: float
    y_start: float
    y_end: float
    supported: bool = False
    """Whether the face is printed on support (the floor underside and the top of the wire window of the regular tray, the
    foot block faces of the controller tray's back piece)."""
    area: float | None = None
    """Area of a face printed on support, from the layout."""
    support_base: float = 0.0
    """Print Z of the face the support stands on (0: the bed)."""


class FastenerParts(pydantic.BaseModel):
    """Names of the assembly parts that make up one group of fasteners, and what the head of the screws is measured to."""

    board: str
    screws: str
    inserts: str
    head_target: list[str] = pydantic.Field(default_factory=lambda: [])
    """Parts the head clearance is measured to (empty: not measured here)."""
    head_target_label: str = ""
    head_clearance: float = 0.0


class BridgePatch(pydantic.BaseModel):
    """A connected group of downward-facing faces of a printed piece, in the print frame."""

    height: float
    """Mean Z of the faces."""
    horizontal: bool
    """Whether every face of the patch is horizontal (a bridge) and not sloped."""
    span: float
    """Of a horizontal patch: twice the largest distance from a point of the patch to the nearest anchored boundary edge
    (an edge whose neighbouring face goes down from it); infinite when no edge is anchored. Of a sloped patch: the smaller
    plan dimension."""
    anchored: bool
    """Whether at least one boundary edge of the patch is anchored."""
    width: float
    """Smaller of the two plan dimensions of the patch."""
    length: float
    """Larger of the two plan dimensions of the patch."""
    x_start: float
    y_start: float
    x_end: float
    y_end: float
    area: float
    """Sum of the areas of the faces of the patch, seen from below."""


class BridgeMatches(pydantic.BaseModel):
    """Which patch of a printed piece is which face of the layout."""

    matched: list[tuple[BridgePatch, ExpectedBridge]] = pydantic.Field(default_factory=lambda: [])
    unexpected: list[BridgePatch] = pydantic.Field(default_factory=lambda: [])
    """Patches that fit no face of the layout."""
    missing: list[ExpectedBridge] = pydantic.Field(default_factory=lambda: [])
    """Faces of the layout that no patch fits."""


class LabelledPair(pydantic.BaseModel):
    """Two named things whose overlap is looked at: the labels of the first and of the second."""

    first_label: str
    second_label: str


class ExpectedOverlap(LabelledPair):
    """A labelled pair together with the overlap the design expects."""

    expected_mm3: float = 0.0
    """Overlap volume the design expects (zero unless parts are meant to overlap in the model)."""
    advisory: bool = False
    """Reported but not a build failure (used for findings in data owned by the PCB build)."""


class Interference(ExpectedOverlap):
    """Overlap volume between two groups of parts."""

    volume_mm3: float
    tolerance_mm3: float = constants.INTERFERENCE_TOLERANCE_MM3
    """Largest difference between the overlap volume and the expected one that is still treated as equal."""

    @property
    def as_expected(self) -> bool:
        """Whether the measured overlap equals the expected one within the tolerance."""
        return abs(self.volume_mm3 - self.expected_mm3) <= self.tolerance_mm3


class InterferencePair(ExpectedOverlap):
    """Two named groups of assembly parts whose overlap volume is measured."""

    first_names: list[str]
    second_names: list[str]


class PrintDesign(pydantic.BaseModel):
    """What the layout says one printed piece has on its downward faces and on the bed."""

    bridges: list[ExpectedBridge]
    """The horizontal downward faces."""
    standing_area: float
    """Plan area on which the piece stands."""
    hole_tops: list[models.Cylinder]
    """The round horizontal holes, whose tops are sloped overhangs."""
    standing_on: str = "the rails, the foot blocks and the feet of the lower lugs"
    """What of the piece stands on the bed, as the report names it."""


class Findings(pydantic.BaseModel):
    """What one group of fit checks found: pass/fail checks, overlap volumes and measured distances, each in report order."""

    checks: list[CheckResult] = pydantic.Field(default_factory=lambda: [])
    interferences: list[Interference] = pydantic.Field(default_factory=lambda: [])
    measurements: list[Measurement] = pydantic.Field(default_factory=lambda: [])
    notes: list[str] = pydantic.Field(default_factory=lambda: [])

    def under(self, heading: str) -> typing.Self:
        """The same findings with every check listed under ``heading``."""
        checks = [check.model_copy(update={"heading": heading}) for check in self.checks]
        return self.model_copy(update={"checks": checks})

    def __add__(self, other: typing.Self) -> typing.Self:
        """The findings of both groups, this group's entries first in each list."""
        return type(self)(
            checks=[*self.checks, *other.checks],
            interferences=[*self.interferences, *other.interferences],
            measurements=[*self.measurements, *other.measurements],
            notes=[*self.notes, *other.notes],
        )


class BodyFit(pydantic.BaseModel):
    """How the LED and resistor bodies of one LED board (as built) sit in the LED cavities of the tray."""

    bodies: int
    """Number of bodies read from the placement file."""
    outside_cavities: int
    """Bodies that do not lie inside the rectangle of any cavity."""
    unclassified: list[str]
    """References of bodies that are neither an LED nor a resistor by their footprint name."""
    wrong_slots: list[int]
    """Row slots whose cavity holds other than the expected number of LEDs and resistors."""
    smallest_side_clearance: float
    """Smallest distance in plan from a body to the wall of its cavity."""
    smallest_tile_clearance: float
    """Smallest distance from the top of a body to the light tile above it."""


class BodyBox(pydantic.BaseModel):
    """A part of a placement file together with the box of its body (board frame of the placement file)."""

    part: pcb_models.PlacedPart
    box: pcb_models.BoundingBox


class OutlineExpectation(pydantic.BaseModel):
    """A board dimension read from a placement file next to the value the tray was designed for."""

    name: str
    actual: float
    wanted: float


class PlaneBounds(pydantic.BaseModel):
    """Extent of a cut face in the coordinates of its drawing: horizontal and vertical minimum and maximum."""

    horizontal_min: float
    vertical_min: float
    horizontal_max: float
    vertical_max: float

    @property
    def width(self) -> float:
        """Extent along the horizontal axis."""
        return self.horizontal_max - self.horizontal_min

    @property
    def height(self) -> float:
        """Extent along the vertical axis."""
        return self.vertical_max - self.vertical_min


class LabelRecord(pydantic.BaseModel):
    """A label that was drawn: its text, the part it names, the hint it was given and where its leader ends (data coordinates)."""

    text: str
    part_name: str | None
    """Name of the part whose cut face the leader ends on; ``None`` for a label pointing at something drawn but not cut."""
    hint: tuple[float, float] | None
    leader_end: tuple[float, float]
    hint_distance: float
    """Distance from the hint to the cut face of the named part (zero for a label without a part)."""


class DimensionRecord(pydantic.BaseModel):
    """A dimension that was drawn: its text and the two ends of its arrow (data coordinates)."""

    text: str
    start: tuple[float, float]
    end: tuple[float, float]
    closed: bool
    """Whether the arrow has a head at both ends, so that its length is the value the text states."""

    @property
    def length(self) -> float:
        """Distance between the two arrow ends."""
        return math.hypot(self.end[0] - self.start[0], self.end[1] - self.start[1])

    @property
    def value(self) -> float:
        """The first number in the text."""
        match = re.search(r"-?\d+(?:\.\d+)?", self.text)
        if match is None:
            raise ValueError(f"dimension {self.text!r} states no number")
        return float(match.group())


class PanelRecord(pydantic.BaseModel):
    """What one panel of a section drawing shows: its title, the window the cut faces are drawn in, its labels and dimensions."""

    title: str
    window: tuple[float, float, float, float]
    """Left, bottom, right and top of the region in which the cut faces are drawn (data coordinates)."""
    labels: list[LabelRecord] = pydantic.Field(default_factory=lambda: [])
    dimensions: list[DimensionRecord] = pydantic.Field(default_factory=lambda: [])


class SectionRecord(pydantic.BaseModel):
    """Everything one section drawing placed, panel by panel."""

    name: str
    panels: list[PanelRecord]

    @property
    def labels(self) -> list[LabelRecord]:
        """Every label of every panel."""
        return [label for panel in self.panels for label in panel.labels]

    @property
    def dimensions(self) -> list[DimensionRecord]:
        """Every dimension of every panel."""
        return [dimension for panel in self.panels for dimension in panel.dimensions]


class RenderRecord(pydantic.BaseModel):
    """What one 3D render shows: the part kinds in its legend and the part kinds that can be seen in its pictures."""

    name: str
    legend_kinds: tuple[PartKind, ...]
    visible_kinds: tuple[PartKind, ...]


class MeshStats(pydantic.BaseModel):
    """Printed-part statistics of one exported mesh."""

    name: str
    watertight: bool
    volume_cm3: float
    mass_g: float


class FitReport(pydantic.BaseModel):
    """Everything the fit checks computed."""

    checks: list[CheckResult]
    interferences: list[Interference]
    measurements: list[Measurement]
    meshes: list[MeshStats]
    notes: list[str] = pydantic.Field(default_factory=lambda: [])
    """Findings that are reported but are neither a pass nor a failure."""

    @property
    def failures(self) -> list[str]:
        """Name and detail of every violated check, interference or expectation."""
        failed = [check.name + ": " + check.detail for check in self.checks if not check.passed]
        failed += [
            f"{item.first_label} vs {item.second_label}: overlap {item.volume_mm3:.4f} mm^3, expected {item.expected_mm3:.4f}"
            for item in self.interferences
            if not item.as_expected and not item.advisory
        ]
        failed += [
            f"{item.name}: {item.value_mm:.3f} mm, expected {item.expected_mm}"
            for item in self.measurements
            if not item.matches_expectation
        ]
        return failed
