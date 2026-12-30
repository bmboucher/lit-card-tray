"""Pydantic models of the solder jig: its posts, pedestals, labels and outline."""

import enum

import pydantic

from lit_card_tray import models as base_models


class ScenePartName(enum.StrEnum):
    """Names of the parts of the jig's pictures that have their own colour and legend entry."""

    JIG = "solder jig"
    """The jig itself."""
    SOCKET = "solder jig socket"
    """The sockets J1."""
    HEADER = "solder jig header"
    """The pin headers J2."""


class UnderPart(pydantic.BaseModel):
    """One thing that stands on the component face of a board and so hangs under it in the jig."""

    name: str
    """Name as used in check reports."""
    box: base_models.Box
    """Its block, jig frame."""
    is_socket: bool = False
    """Whether it is the socket J1, which its own pedestal carries."""


class JigPost(pydantic.BaseModel):
    """One post, under one mounting hole of one board."""

    position: int
    """Board position the post carries (0 at low x)."""
    x: float
    """Jig x of the axis."""
    y: float
    """Jig y of the axis."""

    @property
    def name(self) -> str:
        """Board position and axis, as used in check reports."""
        return f"post of position {self.position} at ({self.x:.2f}, {self.y:.2f})"


class JigPedestal(pydantic.BaseModel):
    """The block on which the socket J1 of one board position rests."""

    position: int
    """Board position whose socket it carries."""
    footprint: base_models.Rect
    """Outline in plan, jig frame."""
    top_z: float
    """Height of its flat top above the print bed."""


class JigLabel(pydantic.BaseModel):
    """One engraved name in the top face of the base plate."""

    text: str
    """What is engraved."""
    x: float
    """Jig x of the centre."""
    y: float
    """Jig y of the centre."""


class SolderJigPlan(pydantic.BaseModel):
    """The whole jig in its own frame: x along the two boards, y across, z = 0 on the print bed."""

    length: float
    """Extent of the base plate in x."""
    width: float
    """Extent of the base plate in y."""
    base_thickness: float
    """Thickness of the base plate."""
    corner_radius: float
    """Radius of the corners of the base plate."""
    post_height: float
    """Height of the posts above the base plate."""
    post_top_diameter: float
    """Diameter of a post at its top."""
    post_base_diameter: float
    """Diameter of a post on the base plate."""
    hole_diameter: float
    """Diameter of the insert holes."""
    hole_depth: float
    """Depth of the insert holes below the post tops."""
    pedestal_chamfer: float
    """Size of the chamfer round the top of a pedestal."""
    posts: list[JigPost]
    """Four posts per board position."""
    pedestals: list[JigPedestal]
    """One pedestal per board position."""
    labels: list[JigLabel]
    """The engraved names."""

    @property
    def board_face_z(self) -> float:
        """Height of the post tops, where the component face of a board lies."""
        return self.base_thickness + self.post_height

    def post_radius_at(self, depth: float) -> float:
        """Radius of a post at a distance below its top; the base radius from the base plate down."""
        share = min(depth, self.post_height) / self.post_height
        return (self.post_top_diameter + (self.post_base_diameter - self.post_top_diameter) * share) / 2
