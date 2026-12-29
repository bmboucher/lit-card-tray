"""
Pydantic models of the bevel sanding jig.

Two frames are used. The carrier frame (u, v, y) has u along the sheet from its square bottom edge toward the bevelled
tip, v normal to the sheet (0 on the carrier's reference face, positive into the sheet) and y across the width (0 on the
centre). The base frame (x, y, z) has z = 0 on the paper (the plane under the four feet), x forward with the pivot axis
at x = 0, and the same y. At the setting theta the u axis points forward and down at theta below the horizontal.
"""

import enum
import math

import pydantic

type PlanePoint = tuple[float, float]
"""A point of a side view: (u, v) in the carrier frame or (x, z) in the base frame."""

type Span = tuple[float, float]
"""A closed interval (low, high) along one axis."""

type Triple = tuple[float, float, float]
"""A point or a direction, (u, v, y) in the carrier frame."""


class Part(enum.StrEnum):
    """The five printed parts and the words of the two stop bars, printed in a second colour; the value is the OpenSCAD
    ``part`` selector."""

    BASE = "base"
    """The two cheeks, feet and cross bar; printed upside down, the flat tops and the cross bar on the bed."""
    CARRIER = "carrier"
    STOP_BAR_COARSE = "stop_bar_coarse"
    STOP_BAR_FINE = "stop_bar_fine"
    SPRING_BAR = "spring_bar"
    STOP_BAR_COARSE_TEXT = "stop_bar_coarse_text"
    """The raised word COARSE, in the print frame of its bar."""
    STOP_BAR_FINE_TEXT = "stop_bar_fine_text"
    """The raised word FINE, in the print frame of its bar."""

    @property
    def is_text(self) -> bool:
        """Whether this is the word of a stop bar."""
        return self in (Part.STOP_BAR_COARSE_TEXT, Part.STOP_BAR_FINE_TEXT)


class Grit(enum.StrEnum):
    """Which of the two stop bars is fitted."""

    COARSE = "coarse"
    FINE = "fine"

    @property
    def part(self) -> Part:
        """The stop bar of this pass."""
        return Part.STOP_BAR_COARSE if self == Grit.COARSE else Part.STOP_BAR_FINE

    @property
    def text_part(self) -> Part:
        """The word on the stop bar of this pass."""
        return Part.STOP_BAR_COARSE_TEXT if self == Grit.COARSE else Part.STOP_BAR_FINE_TEXT

    @property
    def label(self) -> str:
        """The word on the stop bar."""
        return self.value.upper()


class Rect(pydantic.BaseModel):
    """An axis-parallel rectangle of a side view."""

    horizontal: Span
    """Span in u or x."""
    vertical: Span
    """Span in v or z."""

    @property
    def corners(self) -> list[PlanePoint]:
        """The four corners, counter-clockwise."""
        (left, right), (low, high) = self.horizontal, self.vertical
        return [(left, low), (right, low), (right, high), (left, high)]


class Box(pydantic.BaseModel):
    """An axis-parallel box in a part's print frame."""

    low: Triple
    high: Triple


class StopBar(pydantic.BaseModel):
    """One of the two depth stops."""

    grit: Grit
    """The pass it is used for."""
    back_u: float
    """Face against the ledge."""
    width: float
    """Extent in u."""
    height: float
    """Extent in v from the reference face."""
    length: float
    """Extent in y."""
    screw_u: float
    """Position of the two screws in u."""
    screw_y: float
    """Distance of the two screws from the centre line."""
    text_height: float
    """Height of the raised word above the bar's exposed face."""

    @property
    def text_outline(self) -> Rect:
        """Side view of the space over the face that the raised word lies in."""
        return Rect(horizontal=(self.back_u, self.front_u), vertical=(self.height, self.height + self.text_height))

    @property
    def front_u(self) -> float:
        """Face that the sheet's bottom edge rests against."""
        return self.back_u + self.width

    @property
    def outline(self) -> Rect:
        """Side view of the bar."""
        return Rect(horizontal=(self.back_u, self.front_u), vertical=(0.0, self.height))


class Spring(pydantic.BaseModel):
    """The spring bar: two end blocks on the reference face, a beam between them and a bump under the beam."""

    center_u: float
    width: float
    """Extent in u."""
    span: float
    """Distance between the inner faces of the end blocks."""
    outer_width: float
    """Extent in y over the end blocks."""
    height: float
    """Extent in v from the reference face."""
    beam_thickness: float
    bump_length: float
    """Extent of the bump in y."""
    bump_height: float
    bump_width: float
    """Extent in u of the bump's top; its flanks are at 45 degrees."""
    screw_y: float

    @property
    def beam_underside_v(self) -> float:
        """The face of the beam toward the sheet."""
        return self.height - self.beam_thickness

    @property
    def bump_top_v(self) -> float:
        """The face of the unloaded bump that touches the sheet."""
        return self.beam_underside_v - self.bump_height

    @property
    def span_u(self) -> Span:
        """Extent in u."""
        return (self.center_u - self.width / 2, self.center_u + self.width / 2)

    @property
    def outline(self) -> Rect:
        """Side view of an end block, which also holds the beam."""
        return Rect(horizontal=self.span_u, vertical=(0.0, self.height))

    @property
    def beam_outline(self) -> Rect:
        """Section of the beam."""
        return Rect(horizontal=self.span_u, vertical=(self.beam_underside_v, self.height))

    @property
    def bump_outline(self) -> list[PlanePoint]:
        """Section of the bump, (u, v)."""
        top, base = self.bump_width / 2, self.bump_width / 2 + self.bump_height
        return [
            (self.center_u - base, self.beam_underside_v),
            (self.center_u - top, self.bump_top_v),
            (self.center_u + top, self.bump_top_v),
            (self.center_u + base, self.beam_underside_v),
        ]


class Base(pydantic.BaseModel):
    """The two cheeks, their feet and the rear cross bar, in the base frame."""

    inner_width: float
    """Distance between the inner faces of the cheeks."""
    cheek_thickness: float
    strip: Rect
    """Bottom strip of a cheek outline, from the belly to the top of the vertical front edge."""
    top_z: float
    """Height of the flat top edge of a cheek and of the cross bar."""
    top_corner_x: float
    """Front end of the flat top edge."""
    front_foot: Rect
    rear_foot: Rect
    cross_bar: Rect

    @property
    def outer_width(self) -> float:
        """Width over the cheeks and the feet."""
        return self.inner_width + 2 * self.cheek_thickness

    @property
    def cheek_corners(self) -> list[PlanePoint]:
        """The five corners of a cheek above the feet, (x, z), counter-clockwise from the lower rear."""
        (rear, front), (belly, front_top) = self.strip.horizontal, self.strip.vertical
        return [(rear, belly), (front, belly), (front, front_top), (self.top_corner_x, self.top_z), (rear, self.top_z)]


class IndexHole(pydantic.BaseModel):
    """One of the five holes of a cheek that set the angle."""

    angle: float
    x: float
    z: float
    """Centre of the clearance hole: the radial play above the screw's axis with the carrier pressed down."""


class AngleLabel(pydantic.BaseModel):
    """The engraving for one setting on the outer face of each cheek, (x, z): the number and the line to its hole."""

    angle: float
    number: PlanePoint
    """Centre of the number."""
    start: PlanePoint
    """End of the leader line beside the number."""
    end: PlanePoint
    """End of the leader line on the edge of the recess at the angle's hole."""


class CheekHoles(pydantic.BaseModel):
    """The holes of one cheek as measured on the exported base, (x, z)."""

    pivot: PlanePoint
    index: list[PlanePoint]
    """In the order of the angles."""
    recess: list[PlanePoint]
    """Edge of the arc-shaped recess of the index holes."""
    outline: list[PlanePoint]
    """Edge of the cheek."""


class HoleFace(enum.StrEnum):
    """The carrier face in which an insert hole opens."""

    REFERENCE = "reference face"
    POSITIVE_SIDE = "side face +y"
    NEGATIVE_SIDE = "side face -y"


class InsertHole(pydantic.BaseModel):
    """A blind hole of the carrier for a heat-set insert."""

    name: str
    face: HoleFace
    u: float
    v: float
    """Height of the axis for a side face hole; 0 (the mouth) for a reference face hole."""
    y: float
    """Position of the axis for a reference face hole; the mouth's face for a side face hole."""
    diameter: float
    depth: float

    @property
    def bounds(self) -> tuple[Span, Span, Span]:
        """Lowest and highest u, v and y of the box round the hole."""
        radius = self.diameter / 2
        u_span = (self.u - radius, self.u + radius)
        if self.face == HoleFace.REFERENCE:
            return (u_span, (-self.depth, 0.0), (self.y - radius, self.y + radius))
        inner = self.y - math.copysign(self.depth, self.y)
        return (u_span, (self.v - radius, self.v + radius), (min(self.y, inner), max(self.y, inner)))


class Screw(pydantic.BaseModel):
    """One screw, placed in the carrier frame."""

    name: str
    bearing: Triple
    """Centre of the underside of the head."""
    direction: Triple
    """Unit direction of the thread."""
    floor: float
    """Material under the head."""
    gap: float
    """Gap between that material and the face in which the insert lies."""


def carrier_point_in_base(pivot: PlanePoint, pivot_height: float, angle: float, u: float, v: float) -> PlanePoint:
    """(x, z) in the base frame of the carrier point (u, v) at a setting, for a pivot at (u, v) and at a height."""
    along, normal = u - pivot[0], v - pivot[1]
    cosine, sine = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    return (along * cosine - normal * sine, pivot_height - along * sine - normal * cosine)


class JigPlan(pydantic.BaseModel):
    """Every dimension of the jig and of the sheet in it."""

    angles: tuple[float, ...]
    """The settings."""
    pivot: PlanePoint
    """(u, v) of the pivot axis."""
    pivot_height: float
    """z of the pivot axis; its x is 0."""
    hole_lift: float
    """Height of every clearance hole of the cheeks above its screw's axis: the radial play."""
    finished_length: float
    """Wanted distance from the sheet's bottom edge to the finished tip."""
    blank_length: float
    sheet_width: float
    sheet_thickness: float
    carrier_profile: list[PlanePoint]
    carrier_width: float
    ledge: Rect
    stop_bar_coarse: StopBar
    stop_bar_fine: StopBar
    spring: Spring
    base: Base
    index_insert: PlanePoint
    index_holes: list[IndexHole]
    angle_labels: list[AngleLabel]
    insert_holes: list[InsertHole]
    screws: list[Screw]

    @property
    def pivot_hole_height(self) -> float:
        """z of the centre of the cheeks' pivot holes."""
        return self.pivot_height + self.hole_lift

    def to_base(self, angle: float, u: float, v: float) -> PlanePoint:
        """(x, z) in the base frame of the carrier point (u, v) at a setting."""
        return carrier_point_in_base(self.pivot, self.pivot_height, angle, u, v)

    def stop_bar(self, grit: Grit) -> StopBar:
        """The stop bar of a pass."""
        return self.stop_bar_coarse if grit == Grit.COARSE else self.stop_bar_fine


class ProbeDeviations(pydantic.BaseModel):
    """The largest deviation of each kind of screw and insert probe, in mm3."""

    path: float = 0.0
    """Plastic in the path of a screw."""
    floor: float = 0.0
    """Plastic missing under a head."""
    insert: float = 0.0
    """Plastic in or in front of an insert hole."""
    contact: float = 0.0
    """Difference of a lowered cheek shank's overlap from the computed one."""


class LabelMeasure(pydantic.BaseModel):
    """A stop bar's word as measured on the exported meshes, in the bar's print frame."""

    letters: int
    """Number of separate solids."""
    cap_height: float
    edge_margin: float
    """Smallest distance to a long edge of the bar."""
    screw_margin: float
    """Smallest distance to a counterbore."""
    bottom: float
    top: float
    face: float
    """Height of the bar's exposed face."""
    overlap: float
    """Volume shared with the bar, mm3."""
    gap: float
    """Largest distance of a letter from the bar."""
    mismatch: float
    """Difference from the word's reference, as a fraction of the reference's area."""
    off_along: float
    """Offset of the word's centre from the middle between the counterbores, along the bar."""
    off_across: float
    """Offset of the word's centre from the bar's centre line."""


class EngravingMeasure(pydantic.BaseModel):
    """The engraved angles of one cheek as measured on the exported base; lengths in mm."""

    wrong: list[str]
    """Numbers that are not joined to their own holes."""
    mismatch: float
    """Largest difference of a number from its reference, as a fraction of the reference's area."""
    narrowest_leader: float
    widest_leader: float
    nearer: float
    """Smallest amount by which a leader's start is nearer to its own number than to any other."""
    digit_height: float
    outline: float
    belly: float
    between_numbers: float
    between_leaders: float
    leader_to_number: float
    leader_to_hole: float
    number_to_recess: float
    reach: float
    """Largest distance from a leader's start to the nearest engraved line of its number."""


class CheckResult(pydantic.BaseModel):
    """One line of the check report."""

    name: str
    problems: list[str]
    """Empty when the check passed."""
    detail: str
    """The measured values."""

    @property
    def passed(self) -> bool:
        """Whether the check found no problem."""
        return not self.problems

    @property
    def line(self) -> str:
        """The report line."""
        text = f"[{'PASS' if self.passed else 'FAIL'}] {self.name}: {self.detail}"
        return "\n".join([text, *(f"       {problem}" for problem in self.problems)])
