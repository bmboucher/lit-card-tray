"""
Pydantic models of the router: the request, the result and the checker's findings.

Coordinates are millimetres in the board frame (x right, y up, origin at the
lower-left corner, seen from the front side). Back-layer geometry is given as
seen from the front. This module depends only on pydantic and sibling data
modules.
"""

import enum
import typing

import pydantic

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.pcb import models as pcb_models

def _is_unset(value: object) -> bool:
    """Whether an optional field is left out of the dump (a request that does not use it dumps as if it did not exist)."""
    return value is None


###### ENUMERATIONS ######


class NetKind(enum.StrEnum):
    """How a net is connected."""

    ROUTED = "routed"
    """Connected pad to pad with tracks and vias."""
    PLANE = "plane"
    """Carried by a copper pour on its ``effective_pour_layer``; pads that lie only on the other layer get a via."""


class ProblemKind(enum.StrEnum):
    """Categories of rule violations found by the checker."""

    OPEN = "open"
    SHORT = "short"
    CLEARANCE = "clearance"
    EDGE = "edge"
    KEEPOUT = "keepout"
    VIA_ON_SOLDERABLE_AREA = "via_on_solderable_area"
    DRILL_SPACING = "drill_spacing"
    PLANE_VIA = "plane_via"
    ANGLE = "angle"
    DEGENERATE_TRACK = "degenerate_track"
    TRACK_WIDTH = "track_width"
    UNKNOWN_NET = "unknown_net"


###### REQUEST ######


class RouterPad(pydantic.BaseModel):
    """A copper pad of a placed footprint."""

    reference: str
    name: str
    net: str | None
    layers: list[pcb_models.Layer]
    """Copper layers the pad occupies (``F.Cu``, ``B.Cu`` or both)."""
    copper: list[base_models.BoardPoint]
    """Outline of the copper."""
    solderable: list[base_models.BoardPoint]
    """Outline of the solderable area (mask opening); empty if the copper is covered by mask."""
    connection: base_models.BoardPoint
    """Point a track ends at, normally the pad centre."""
    drill: float | None = None


class RouterNet(pydantic.BaseModel):
    """Routing rules of one net."""

    name: str
    track_width: float
    clearance: float
    kind: NetKind = NetKind.ROUTED
    pour_layer: pcb_models.Layer | None = pydantic.Field(default=None, exclude_if=_is_unset)
    """Copper layer of the pour that carries a plane net (None: the back layer); always None for a routed net."""
    priority: int = 0
    """Routed nets are routed in order of decreasing priority (then by decreasing extent)."""
    back_penalty: bool = True
    """Whether travel inside the plane rectangle costs extra (``RouterRequest.plane_travel_cost``; it splits a pour)."""
    back_weight: int = 1
    """Multiplier of the extra cost on the back layer, for nets that should stay on the front layer."""

    @property
    def effective_pour_layer(self) -> pcb_models.Layer | None:
        """The layer of the pour that carries the net, None for a routed net."""
        if self.kind == NetKind.ROUTED:
            return None
        return self.pour_layer or pcb_models.Layer.BACK_COPPER

    @pydantic.model_validator(mode="after")
    def _pour_layer_fits_the_kind(self) -> "RouterNet":
        if self.pour_layer is None:
            return self
        if self.kind == NetKind.ROUTED:
            raise ValueError(f"routed net {self.name!r} has a pour layer")
        if self.pour_layer not in (pcb_models.Layer.FRONT_COPPER, pcb_models.Layer.BACK_COPPER):
            raise ValueError(f"plane net {self.name!r} needs a single copper layer, not {self.pour_layer}")
        return self


class Keepout(pydantic.BaseModel):
    """A region where copper is not allowed. Copper that touches the region violates it."""

    outline: list[base_models.BoardPoint]
    layers: list[pcb_models.Layer]
    no_tracks: bool = True
    no_vias: bool = True
    exempt_nets: list[str] = []
    """Nets that may ignore this keep-out."""
    no_pour: bool | None = pydantic.Field(default=None, exclude_if=_is_unset)
    """Whether the pours of plane nets are absent in the region (None: they are, for the nets that are not exempt, where
    both tracks and vias are forbidden)."""

    def forbids_pour(self, net: str) -> bool:
        """Whether the pour of a plane net is absent in the region."""
        if self.no_pour is not None:
            return self.no_pour
        return self.no_tracks and self.no_vias and net not in self.exempt_nets


class RouterRequest(pydantic.BaseModel):
    """Everything the router needs."""

    board: pcb_models.BoundingBox
    edge_clearance: float
    """Smallest distance between track or via copper and the board edge."""
    pads: list[RouterPad]
    nets: list[RouterNet]
    plane_area: pcb_models.BoundingBox | None = None
    """Rectangle in which plane-net vias must lie and travel costs ``plane_travel_cost``; also the extent of the pours
    that ``pour_areas`` does not give."""
    pour_areas: dict[pcb_models.Layer, pcb_models.BoundingBox] | None = pydantic.Field(default=None, exclude_if=_is_unset)
    """Outline of the pour of each layer where it differs from ``plane_area``."""
    plane_travel_cost: dict[pcb_models.Layer, typing.Annotated[int, pydantic.Field(ge=0)]] | None = pydantic.Field(
        default=None, exclude_if=_is_unset
    )
    """Extra search cost per step of travelling on a layer inside ``plane_area`` (layers not listed cost nothing);
    None: ``constants.ROUTER_BACK_PLANE_COST`` on the back layer."""
    plane_clearance: float = 0.0
    """Distance the pour keeps from the copper of other nets."""
    plane_min_width: float = 0.0
    """Narrowest copper the pour leaves."""
    pour_goal_margin: float | None = pydantic.Field(default=None, exclude_if=_is_unset)
    """How far inside a pour piece a joining track should end (None: ``constants.ROUTER_POUR_GOAL_MARGIN``)."""
    plane_thermal_gap: float = 0.0
    """Gap between a pad and the pour around it (the pad is joined to the pour by spokes across it)."""
    keepouts: list[Keepout] = []
    via_drill: float
    via_diameter: float
    kept_tracks: list[pcb_models.TrackSpec] = []
    """Copper that is already routed and stays; it is not part of the result."""
    kept_vias: list[pcb_models.ViaSpec] = []

    @property
    def travel_costs(self) -> dict[pcb_models.Layer, int]:
        """The travel cost of each layer that has one."""
        if self.plane_travel_cost is None:
            return {pcb_models.Layer.BACK_COPPER: constants.ROUTER_BACK_PLANE_COST}
        return self.plane_travel_cost

    def pour_area(self, layer: pcb_models.Layer) -> pcb_models.BoundingBox | None:
        """Outline of the pour on a layer (None when the request has no plane)."""
        return (self.pour_areas or {}).get(layer, self.plane_area)

    @pydantic.model_validator(mode="after")
    def _one_pour_per_layer(self) -> "RouterRequest":
        layers = [net.effective_pour_layer for net in self.nets if net.effective_pour_layer is not None]
        if len(layers) != len(set(layers)):
            raise ValueError("two plane nets have their pour on the same layer")
        return self

    def net_rules(self, name: str) -> RouterNet:
        """The rules of the net with the given name."""
        for net in self.nets:
            if net.name == name:
                return net
        raise KeyError(f"net {name!r} is not declared in the request")

    @pydantic.model_validator(mode="after")
    def _nets_are_declared(self) -> "RouterRequest":
        declared = {net.name for net in self.nets}
        used = {pad.net for pad in self.pads if pad.net is not None}
        used |= {track.net for track in self.kept_tracks} | {via.net for via in self.kept_vias}
        missing = sorted(used - declared)
        if missing:
            raise ValueError(f"nets used but not declared: {missing}")
        return self


###### RESULT ######


class FailedNet(pydantic.BaseModel):
    """A net that could not be completed. No copper of it is returned."""

    net: str
    reason: str


class NetLength(pydantic.BaseModel):
    """Track length of one net."""

    net: str
    length: float


class RouterStatistics(pydantic.BaseModel):
    """Summary figures of a run."""

    lengths: list[NetLength]
    via_count: int
    runtime_seconds: float

    @property
    def total_length(self) -> float:
        """Track length of all nets."""
        return sum(entry.length for entry in self.lengths)


class RouterResult(pydantic.BaseModel):
    """New copper and the nets that are not complete."""

    tracks: list[pcb_models.TrackSpec]
    vias: list[pcb_models.ViaSpec]
    failures: list[FailedNet]
    statistics: RouterStatistics


class Problem(pydantic.BaseModel):
    """One rule violation found by the checker."""

    kind: ProblemKind
    nets: list[str]
    message: str
