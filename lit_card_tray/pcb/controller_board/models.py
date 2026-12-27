"""
Pydantic models of the controller board design: the signals of its test points, the rows of the jig's pin table, supply
paths and their measured resistance.
"""

import enum

import pydantic

from lit_card_tray.pcb.driver_board import models as driver_models


class TestSignal(pydantic.BaseModel):
    """What one test point of the controller board carries, and the name printed beside its pad."""

    net: str
    label: str
    label_style: driver_models.LabelStyle


class JigRow(pydantic.BaseModel):
    """One pogo pin of the driver board's test jig as the controller board uses it."""

    pin: str
    """Reference of the pogo pin on the jig PCB (``P1`` to ``P32``)."""
    jig_x: float
    jig_y: float
    board_x: float
    board_y: float
    contact: str
    """Contact of the controller board the pin touches (``TP3`` or ``J5.1``), or the words for none."""
    net: str
    """Net of the contact on the controller board."""
    jig_net: str
    """Net of the pin's pad on the jig PCB (named for the driver board's signal at this place)."""
    circuit: str
    """What the jig connects to the pin."""
    ratio: float | None
    """Voltage at the jig's ADC divided by the voltage at the pad; None when no ADC reads the pin."""
    expected: str
    """What the Pico software finds at the pin of a good board that it is not driving."""


class SupplyPathKind(enum.StrEnum):
    """Kind of a supply path whose DC resistance the board is checked for. The drop budget takes the worst of each kind."""

    INPUT = "5 V input, J4 to Q1"
    SWITCHED_RAIL = "switched 5 V rail, Q1 to J2"
    GROUND_RETURN = "ground return, J2 to J4"


class SupplyPath(pydantic.BaseModel):
    """One path of copper whose resistance is computed: pads at one end, pads at the other, on one net."""

    kind: SupplyPathKind
    description: str
    net: str
    sources: list[str]
    """Pad names (``REF.PAD``) held at the higher potential."""
    sinks: list[str]
    """Pad names (``REF.PAD``) held at the lower potential."""
    limit_milliohm: float


class SupplyResult(pydantic.BaseModel):
    """A supply path with its computed resistance."""

    path: SupplyPath
    milliohm: float
    """Resistance in milliohm; ``math.inf`` when no copper joins the two ends."""

    @property
    def within_limit(self) -> bool:
        """Whether the resistance does not exceed the path's limit."""
        return self.milliohm <= self.path.limit_milliohm
