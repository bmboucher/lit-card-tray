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


class NameAnchor(pydantic.BaseModel):
    """Where a silkscreen name is anchored and how the text is justified about that point."""

    x: float
    y: float
    justify: pcb_models.Justify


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


class SupplyPathKind(enum.StrEnum):
    """Kind of a supply path whose DC resistance the board is checked for; a limit applies to each kind."""

    VBUS_RAIL = "5 V rail, J1 to J2"
    GND_RAIL = "ground rail, J1 to J2"
    VM_TO_VM_CAPACITOR = "driver VM pin to VM capacitor"
    GND_TO_VM_CAPACITOR = "driver ground pins to VM capacitor ground"
    VINT_TO_VINT_CAPACITOR = "driver VINT pin to VINT capacitor"
    GND_TO_VINT_CAPACITOR = "driver ground pins to VINT capacitor ground"
    VCP_TO_VCP_CAPACITOR = "driver VCP pin to charge pump capacitor"
    VM_TO_VCP_CAPACITOR = "driver VM pin to charge pump capacitor VM pad"


class SupplyPath(pydantic.BaseModel):
    """One path of copper whose resistance is computed: pads at one end, pads at the other, on one net."""

    kind: SupplyPathKind
    description: str
    net: str
    sources: list[str]
    """Pad names (``REF.PAD``) held at the higher potential."""
    sinks: list[str]
    """Pad names (``REF.PAD``) held at the lower potential; empty if the board has no pad of the expected net there, for
    example when a capacitor pad is missing from the board."""
    limit_milliohm: float


class SupplyResult(pydantic.BaseModel):
    """A supply path with its computed resistance."""

    path: SupplyPath
    milliohm: float
    """Resistance in milliohm; ``math.inf`` when no copper joins the two ends or a path has no pad at one end."""

    @property
    def has_pads_at_both_ends(self) -> bool:
        """Whether the path has at least one pad at each end; a path without cannot be measured."""
        return bool(self.path.sources) and bool(self.path.sinks)

    @property
    def within_limit(self) -> bool:
        """Whether the resistance does not exceed the path's limit."""
        return self.milliohm <= self.path.limit_milliohm
