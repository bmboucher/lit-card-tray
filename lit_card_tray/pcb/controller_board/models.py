"""Pydantic models of the controller board design: supply paths and their measured resistance."""

import enum

import pydantic


class SupplyPathKind(enum.StrEnum):
    """Kind of a supply path whose DC resistance the board is checked for; a limit applies to each kind."""

    INPUT = "5 V input, J5 to Q1"
    SWITCHED_RAIL = "switched 5 V rail, Q1 to J2"
    GROUND_RETURN = "ground return, J2 to J5"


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
