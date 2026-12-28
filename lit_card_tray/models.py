"""
Pydantic data models for the geometry derived from the design constants.

Pure data: this module imports only pydantic, the standard library and math.
The row frame (X, Y, Z), the LED board frame (x, y), the driver board frame and
the others are described in ``constants``.
"""

import enum
import math

import pydantic


class LedBoardId(enum.StrEnum):
    """Which LED board of a row: A is at the driver end, B at the far end (the two are identical, placed by translation)."""

    A = "A"
    B = "B"


class PieceId(enum.StrEnum):
    """Which end of the row a printed piece belongs to: BACK is at the driver end, FRONT at the far end."""

    BACK = "back"
    FRONT = "front"


class ControllerPieceId(enum.StrEnum):
    """The three printed pieces of the controller tray, from the controller board's end."""

    BACK = "back"
    MIDDLE = "middle"
    FRONT = "front"


class PieceKind(enum.StrEnum):
    """What a printed piece is: the opaque tray body (with its rails) or its translucent light pipes."""

    BODY = "body"
    LIGHT_PIPES = "light_pipes"


class PadEdge(enum.StrEnum):
    """Short edge of the LED board that carries solder pads: BACK is toward the driver end, FRONT toward the next board."""

    BACK = "back"
    FRONT = "front"


class BoardSide(enum.StrEnum):
    """Face of a PCB: FRONT is the LED side of an LED board and the component side of the driver board."""

    FRONT = "front"
    BACK = "back"


class Axis(enum.StrEnum):
    """Axis of a cylinder: along the row (X) or vertical (Z)."""

    ALONG_ROW = "along_row"
    VERTICAL = "vertical"


class FastenerPurpose(enum.StrEnum):
    """What a screw and its heat-set insert hold."""

    LED_BOARD = "led_board"
    DRIVER_BOARD = "driver_board"
    POWERBOOST = "powerboost"
    CONTROLLER_JOINT = "controller_joint"


class ChainConnectorKind(enum.StrEnum):
    """The two connectors that join the driver boards of neighbouring rows: the socket (J1) at the board's left edge and the
    pin header (J2) at its right edge, as seen from the component side."""

    SOCKET = "socket"
    HEADER = "header"


class ChipKind(enum.StrEnum):
    """Kind of part placed on the LED board."""

    LED = "led"
    RESISTOR = "resistor"


class Span(pydantic.BaseModel):
    """A closed interval along one axis."""

    start: float
    end: float

    @property
    def length(self) -> float:
        """Distance from start to end."""
        return self.end - self.start

    @property
    def center(self) -> float:
        """Midpoint of the interval."""
        return (self.start + self.end) / 2

    def overlaps(self, other: "Span") -> bool:
        """Whether the two intervals share more than a single point."""
        return self.start < other.end and other.start < self.end

    def contains_span(self, other: "Span", margin: float = 0.0) -> bool:
        """Whether ``other`` lies inside this interval with at least ``margin`` to spare on each side."""
        return other.start - self.start >= margin and self.end - other.end >= margin


class BoardPoint(pydantic.BaseModel):
    """A point in a plan frame (row frame X, Y or board frame x, y)."""

    x: float
    y: float


class ProfilePoint(pydantic.BaseModel):
    """A point in the longitudinal section: row-frame X along the row and Z up."""

    x: float
    z: float


class Rect(pydantic.BaseModel):
    """An axis-aligned rectangle in a plan frame."""

    x_span: Span
    y_span: Span

    @property
    def center(self) -> BoardPoint:
        """Centre of the rectangle."""
        return BoardPoint(x=self.x_span.center, y=self.y_span.center)

    def overlaps(self, other: "Rect") -> bool:
        """Whether the two rectangles share area."""
        return self.x_span.overlaps(other.x_span) and self.y_span.overlaps(other.y_span)

    def contains_rect(self, other: "Rect", margin: float = 0.0) -> bool:
        """Whether ``other`` lies inside this rectangle with at least ``margin`` to spare on every side."""
        return self.x_span.contains_span(other.x_span, margin) and self.y_span.contains_span(other.y_span, margin)

    def margin_around(self, inner: "Rect") -> float:
        """Smallest distance from the edges of ``inner``, which lies inside this rectangle, to the edges of this one."""
        return min(
            inner.x_span.start - self.x_span.start,
            self.x_span.end - inner.x_span.end,
            inner.y_span.start - self.y_span.start,
            self.y_span.end - inner.y_span.end,
        )


class Box(pydantic.BaseModel):
    """An axis-aligned block in the row frame."""

    x_span: Span
    y_span: Span
    z_span: Span

    def mirrored_y(self) -> "Box":
        """The block reflected across the centreline plane Y = 0."""
        return Box(
            x_span=self.x_span,
            y_span=Span(start=-self.y_span.end, end=-self.y_span.start),
            z_span=self.z_span,
        )

    def overlaps(self, other: "Box") -> bool:
        """Whether the two blocks share volume."""
        return (
            self.x_span.overlaps(other.x_span) and self.y_span.overlaps(other.y_span) and self.z_span.overlaps(other.z_span)
        )

    def contains_box(self, other: "Box", margin: float = 0.0) -> bool:
        """Whether ``other`` lies inside this block with at least ``margin`` to spare on every side."""
        return (
            self.x_span.contains_span(other.x_span, margin)
            and self.y_span.contains_span(other.y_span, margin)
            and self.z_span.contains_span(other.z_span, margin)
        )


class Cylinder(pydantic.BaseModel):
    """A round hole, insert or screw part in the row frame, given by its bounding extents.

    The span along ``axis`` is the length of the cylinder; each of the other two spans has zero length and gives the
    coordinate of the axis line.
    """

    axis: Axis
    diameter: float
    x_span: Span
    y_span: Span
    z_span: Span

    @property
    def radius(self) -> float:
        """Half the diameter."""
        return self.diameter / 2

    @property
    def axis_span(self) -> Span:
        """Extent of the cylinder along its axis."""
        return self.x_span if self.axis == Axis.ALONG_ROW else self.z_span


class CrossPoint(pydantic.BaseModel):
    """A point in a plane of constant X of the row frame, given by row Y and row Z."""

    row_y: float
    row_z: float


class Slot(pydantic.BaseModel):
    """One card slot of the row (row frame)."""

    index: int = pydantic.Field(ge=0)
    center_x: float
    """X of the slot centre at the slot floor."""
    floor: Span
    """Extent along X of the flat slot floor (the light tile)."""


class Divider(pydantic.BaseModel):
    """One divider between slots. D_0 is the leaning face of the back block and D_24 the rear face of the front block."""

    index: int = pydantic.Field(ge=0)
    foot: Span
    """Extent along X of the divider at the height of the card seat (its ``foot``); its end is where the slot floor begins."""


class LedSite(pydantic.BaseModel):
    """Placement of one LED and its series resistor under a slot, in the LED board frame."""

    slot_index: int = pydantic.Field(ge=0)
    led_index: int = pydantic.Field(ge=0)
    led_center: BoardPoint
    resistor_center: BoardPoint


class RowLedSite(LedSite):
    """An LED site of one LED board with its centres mapped to the row frame."""

    board: LedBoardId
    row_slot_index: int = pydantic.Field(ge=0)


class ComponentBox(pydantic.BaseModel):
    """Footprint of a placed LED or resistor in the row frame."""

    board: LedBoardId
    row_slot_index: int = pydantic.Field(ge=0)
    kind: ChipKind
    body: Rect
    pads: list[Rect]
    height: float
    """Height of the body above the LED board surface."""


class CharlieplexGroup(pydantic.BaseModel):
    """The ordered pair of charlieplex lines that lights one slot."""

    slot_index: int = pydantic.Field(ge=0)
    anode_line: str
    cathode_line: str


class EdgePad(pydantic.BaseModel):
    """A solder pad on a short edge of the LED board, in the board frame (the board y is the row Y)."""

    net: str
    y: float
    edge: PadEdge
    side: BoardSide
    x_span: Span
    """Extent along the board x."""


class MountingHole(pydantic.BaseModel):
    """An unplated screw hole of a PCB in the frame of that board, with the copper keep-out radius on each face."""

    center: BoardPoint
    diameter: float
    front_keepout_radius: float
    back_keepout_radius: float

    def keepout_radius(self, side: BoardSide) -> float:
        """Radius around the centre kept free of copper on the given face."""
        return self.front_keepout_radius if side == BoardSide.FRONT else self.back_keepout_radius


class DriverLinkPad(pydantic.BaseModel):
    """A plated wire hole of connector J4 on the driver board (round pad on both faces)."""

    net: str
    board_x: float
    """Centre x in the driver board frame."""
    row_y: float
    """Row-frame Y of the pad centre."""
    row_z_span: Span
    """Row-frame Z extent of the pad."""


class ChainPin(pydantic.BaseModel):
    """One hole of a chain connector on the driver board."""

    kind: ChainConnectorKind
    number: int = pydantic.Field(ge=1)
    """Pin number, counted from the top pin (1) down."""
    net: str
    center: BoardPoint
    """Centre of the hole in the driver board frame."""
    row_y: float
    """Row-frame Y of the hole."""
    row_z: float
    """Row-frame Z of the hole."""


class DriverWire(pydantic.BaseModel):
    """One hand-made wire from a J4 pad to the back-end pad of the same net on LED board A."""

    net: str
    row_y: float
    """Row-frame Y of the plane the whole wire lies in."""
    diameter: float
    points: list[ProfilePoint]
    """The four points of the centre line in the (X, Z) plane, from the driver board to the LED board."""


class PlanPoint(pydantic.BaseModel):
    """A point of the row frame seen from above."""

    x: float
    row_y: float


class PlanZone(pydantic.BaseModel):
    """A named area seen from above, as closed outlines that may overlap."""

    name: str
    outlines: list[list[PlanPoint]]


class Prism(pydantic.BaseModel):
    """A solid of constant (X, Z) section between two values of Y."""

    profile: list[ProfilePoint]
    y_span: Span


class CrossPrism(pydantic.BaseModel):
    """A solid of constant (Y, Z) section between two values of X."""

    profile: list[CrossPoint]
    x_span: Span


class Lug(pydantic.BaseModel):
    """A seat or boss on the compartment wall: a block, with or without a 45 degree gusset under or on top of it."""

    block: Box
    gusset: list[ProfilePoint]
    """(X, Z) triangle of the 45 degree face, extruded over the Y span of ``block``; empty where the block stands on the
    floor or hangs from the deck."""


class Fastener(pydantic.BaseModel):
    """One M2 screw with its heat-set insert and the insert hole in the tray."""

    purpose: FastenerPurpose
    board: LedBoardId | None
    hole: Cylinder
    """Hole in the printed tray."""
    insert: Cylinder
    """The installed heat-set insert."""
    shaft: Cylinder
    """Threaded part of the screw."""
    head: Cylinder
    """Head of the screw."""


class CardPlacement(pydantic.BaseModel):
    """A card in a slot, described by the back-bottom corner of its back face and its lean from vertical."""

    slot_index: int = pydantic.Field(ge=0)
    card_index: int = pydantic.Field(ge=0)
    back_bottom: ProfilePoint
    lean: float
    """Degrees from vertical; the top leans toward -X."""
    height: float
    thickness: float

    @property
    def top_x(self) -> float:
        """X of the top corner of the back face."""
        return self.back_bottom.x - self.height * math.sin(math.radians(self.lean))

    @property
    def top_z(self) -> float:
        """Z of the top corner of the back face."""
        return self.back_bottom.z + self.height * math.cos(math.radians(self.lean))


class PrintedPiece(pydantic.BaseModel):
    """One printed piece: of the regular tray (body with its rails, or light pipes, back or front) or of the controller
    tray (back, middle or front)."""

    name: str
    """Name of the exported STL file, without extension."""
    kind: PieceKind
    piece: PieceId | ControllerPieceId
    x_span: Span
    """Extent along X over the whole piece, including keys and the slanted cut."""
    z_span: Span
    """Row-frame Z extent."""
    print_z_offset: float
    """Row-frame Z that is Z = 0 on the print bed (0: every piece stands on the bed on its rails)."""
    slot_indices: list[int]
    """Slots whose divider region, tile and light pipe belong to the piece."""
    deck_down: bool = False
    """Printed turned half a turn about X, its top on the bed."""

    @property
    def print_height(self) -> float:
        """Height of the piece standing on the bed."""
        if self.deck_down:
            return self.print_z_offset - self.z_span.start
        return self.z_span.end - self.print_z_offset
