"""Pydantic models of the test jig geometry: pogo pins, insert holes and the reliefs cut into the spacer."""

import enum

import pydantic

from lit_card_tray import models as base_models


class PogoPin(pydantic.BaseModel):
    """One pogo pin of the jig and the contact of the board under test that it touches."""

    reference: str
    """Reference of the contact on the board under test (``TP3``, ``J5``)."""
    pad: str
    """Pad name of the contact within its part (``1`` for a test point, ``1`` to ``3`` for J5)."""
    net: str
    """Net of the contact on the board under test; the jig PCB gives the pin's pad the same net name."""
    position: base_models.BoardPoint
    """Centre of the pin in the jig frame."""

    @property
    def name(self) -> str:
        """Unique name of the contact: the reference for a test point, reference and pad for a multi-pad part."""
        return self.reference if self.reference.startswith("TP") else f"{self.reference}.{self.pad}"


class InsertFace(enum.StrEnum):
    """The face of the spacer that a heat-set insert hole opens to, and from which its insert is pressed in."""

    POCKET_FLOOR = "pocket floor"
    """For the screws that hold the board under test."""
    UNDERSIDE = "underside"
    """For the screws that come up through the jig PCB."""


class InsertHole(pydantic.BaseModel):
    """A blind heat-set insert hole of the spacer. It opens to one face only."""

    name: str
    """Reference of the mounting hole of the board under test (``H1`` to ``H4``) for a hole in the pocket floor; ``S1`` to
    ``S4`` (corners) and ``M1``, ``M2`` (central) for the holes in the underside."""
    center: base_models.BoardPoint
    """Centre in the jig frame."""
    face: InsertFace
    """Face that the hole opens to."""


class ReliefKind(enum.StrEnum):
    """What a relief in the spacer makes room for."""

    TAILS = "tails"
    """Pin tails and solder joints of a through-hole connector of the board under test (J1, J2, J3)."""
    JUMPER = "jumper"
    """Solder blob of a closed solder jumper on the back of the board under test (SJ1 to SJ4)."""
    WIRES = "wires"
    """The wires in J4: a slot through the whole spacer, open to its front face."""


class Relief(pydantic.BaseModel):
    """A cut down from the pocket floor of the spacer, under something that stands out of the back face of the board
    under test."""

    name: str
    """Reference of the part of the board under test that needs the relief."""
    kind: ReliefKind
    """What the relief makes room for; it decides how far down the cut goes and whether it opens through the front face."""
    area: base_models.Rect
    """Plan of the cut in the jig frame."""
    depth: float
    """Depth below the pocket floor; a WIRES relief goes through the whole spacer whatever this says."""


class CounterboreSlot(pydantic.BaseModel):
    """One recess in the underside of the spacer: a round counterbore around one pin, or a slot around a group of pins:
    the union of the hulls of the joined pairs of circles. Pins whose counterbores would leave a wall thinner than the
    thinnest printable wall are joined."""

    pins: list[str]
    """Names of the pins in the recess."""
    centers: list[base_models.BoardPoint]
    """Centres of the circles, in the order of ``pins``."""
    joins: list[tuple[int, int]]
    """Pairs of indices into ``centers`` that are joined by a hull (empty for a single pin)."""


class SpacerPlan(pydantic.BaseModel):
    """Everything cut into the spacer, in the jig frame (z = 0 is the underside of the spacer)."""

    body: base_models.Rect
    """Plan of the whole spacer."""
    pocket: base_models.Rect
    """Plan of the pocket that locates the board under test."""
    height: float
    """Height of the spacer: the pocket floor plus the rim."""
    floor_height: float
    """Height of the pocket floor above the underside, where the back of the board under test rests."""
    pins: list[PogoPin]
    """The pogo pins, each with its guide hole."""
    counterbores: list[CounterboreSlot]
    """The recesses in the underside around the pins."""
    inserts: list[InsertHole]
    """The heat-set insert holes."""
    reliefs: list[Relief]
    """The cuts down from the pocket floor, bridges between close ones included."""


class Wall(pydantic.BaseModel):
    """The thickness of material between two cavities, or between a cavity and a face of the spacer."""

    first: str
    """Name of the cavity."""
    second: str
    """Name of the other cavity or face."""
    thickness: float
    """Distance between the two, in millimetres."""


class SpacerView(pydantic.BaseModel):
    """One picture of the spacer."""

    suffix: str
    """Ending of the file name, after the spacer's name."""
    direction: tuple[float, float, float]
    """Direction from the centre of the spacer towards the camera."""
    title: str
    """Title written above the picture."""
