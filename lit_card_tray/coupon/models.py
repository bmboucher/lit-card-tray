"""Pydantic models of the insert fit coupon: its holes, its columns and its outline."""

import enum

import pydantic


class HoleOrientation(enum.StrEnum):
    """How an insert hole lies while the coupon is printed."""

    HORIZONTAL = "horizontal"
    """Axis along y, opening in the front face."""
    UPWARD = "opening upward"
    """Vertical, opening in the top face."""
    ON_BED = "opening downward on the bed"
    """Vertical, opening in the face that lies on the print bed."""
    OVER_SUPPORT = "opening downward over support"
    """Vertical, opening in the underside of the raised shelf."""


class CouponHole(pydantic.BaseModel):
    """One blind hole of the coupon."""

    orientation: HoleOrientation
    """How the hole lies."""
    diameter: float
    """Diameter of the hole."""
    depth: float
    """Depth from the mouth to the blind end."""
    mouth: tuple[float, float, float]
    """Centre of the opening, (x, y, z)."""

    @property
    def direction(self) -> tuple[float, float, float]:
        """Unit direction from the mouth into the material."""
        if self.orientation == HoleOrientation.HORIZONTAL:
            return (0.0, 1.0, 0.0)
        if self.orientation == HoleOrientation.UPWARD:
            return (0.0, 0.0, -1.0)
        return (0.0, 0.0, 1.0)

    def along(self, distance: float) -> tuple[float, float, float]:
        """The point on the axis at a distance from the mouth."""
        x, y, z = (start + distance * step for start, step in zip(self.mouth, self.direction, strict=True))
        return (x, y, z)

    @property
    def bounds(self) -> tuple[tuple[float, float], tuple[float, float], tuple[float, float]]:
        """Lowest and highest x, y and z of the box round the hole."""
        radius = self.diameter / 2
        x, y, z = (
            (min(start, end), max(start, end)) if step else (start - radius, start + radius)
            for start, end, step in zip(self.mouth, self.along(self.depth), self.direction, strict=True)
        )
        return (x, y, z)

    @property
    def name(self) -> str:
        """Diameter and orientation, as used in check reports."""
        return f"{self.diameter:.1f} mm hole {self.orientation.value}"


class CouponColumn(pydantic.BaseModel):
    """The holes of one diameter, which share their x."""

    x: float
    """Position along the coupon."""
    diameter: float
    """Candidate diameter."""

    @property
    def label(self) -> str:
        """Text engraved for the column."""
        return f"{self.diameter:.1f}"


class CouponPlan(pydantic.BaseModel):
    """The whole coupon: a block on the bed, a raised shelf beside it and a rail under the shelf's far edge."""

    length: float
    """Extent in x."""
    block_width: float
    """Extent in y of the block."""
    shelf_width: float
    """Extent in y of the shelf."""
    rail_width: float
    """Extent in y of the rail."""
    height: float
    """Extent in z of the block, the shelf's top and the rail."""
    shelf_underside_z: float
    """Height of the underside of the shelf above the bed."""
    columns: list[CouponColumn]
    """One column per candidate diameter."""
    holes: list[CouponHole]
    """Every hole of every column."""

    @property
    def width(self) -> float:
        """Extent in y of the whole coupon."""
        return self.block_width + self.shelf_width + self.rail_width

    @property
    def cross_section(self) -> list[tuple[float, float]]:
        """Corners (y, z) of the outline, which is the same at every x."""
        rail_start = self.block_width + self.shelf_width
        return [
            (0.0, 0.0),
            (self.block_width, 0.0),
            (self.block_width, self.shelf_underside_z),
            (rail_start, self.shelf_underside_z),
            (rail_start, 0.0),
            (self.width, 0.0),
            (self.width, self.height),
            (0.0, self.height),
        ]
