"""
Thin wrapper over manifold3d for the fit checks: exact booleans, volumes, minimum gaps and vertical rays.

Every function takes and returns ``manifold3d.Manifold`` solids built from the meshes
that OpenSCAD exported.
"""

import pathlib
import typing

import manifold3d
import numpy
import numpy.typing as npt
import trimesh

from lit_card_tray import constants
from lit_card_tray.mechanical import models as mech_models

Solid = manifold3d.Manifold
"""A closed, manifold solid."""

UNBOUNDED: float = 1.0e4
"""Stand-in for an unbounded side of a clipping box."""

type Range = tuple[float, float]
"""A closed interval (low, high) along one axis."""


_CYLINDER_SEGMENTS: int = 48
"""Number of sides of the cylinders used as access paths."""

QUARTER_TURN: float = 90.0
"""Angle in degrees of a quarter turn (turns the Z axis onto the X axis)."""

type Vector = tuple[float, float, float]
"""A point or a direction in the row frame."""

PLUS_X: Vector = (1.0, 0.0, 0.0)
MINUS_X: Vector = (-1.0, 0.0, 0.0)
PLUS_Y: Vector = (0.0, 1.0, 0.0)
MINUS_Y: Vector = (0.0, -1.0, 0.0)
PLUS_Z: Vector = (0.0, 0.0, 1.0)
MINUS_Z: Vector = (0.0, 0.0, -1.0)
"""Unit directions of the rays."""

RAY_LENGTH: float = 400.0
"""Length of the rays cast to measure a wall or an opening (longer than any part); a hit reports its distance as a
fraction of it."""

HIT_MERGE: float = 1.0e-3
"""Ray hits closer than this are one hit (a ray through the edge shared by two triangles reports both)."""

CONTACT_PROBE: float = 0.01
"""Distance a solid is moved to measure the area on which it touches another."""

MIN_CONTACT_FRACTION: float = 0.999
"""Smallest share of an area that must be in contact for the faces to count as resting on each other."""


class SearchLimitError(ValueError):
    """Raised when a distance search reaches its limit: the true distance is unknown, so it must not pass."""


def from_mesh(mesh: trimesh.Trimesh) -> Solid:
    """Convert a closed triangle mesh to a solid; raises if the mesh is not manifold."""
    vertices: npt.NDArray[numpy.float64] = numpy.ascontiguousarray(mesh.vertices, dtype=numpy.float64)
    faces: npt.NDArray[numpy.uint64] = numpy.ascontiguousarray(mesh.faces, dtype=numpy.uint64)
    return manifold3d.Manifold(manifold3d.Mesh64(vertices, faces))


def to_mesh(solid: Solid) -> trimesh.Trimesh:
    """The triangle mesh of a solid."""
    data = solid.to_mesh64()
    vertices: npt.NDArray[numpy.float64] = numpy.asarray(data.vert_properties, dtype=numpy.float64)[:, :3]
    faces: npt.NDArray[numpy.int64] = numpy.asarray(data.tri_verts, dtype=numpy.int64)
    return trimesh.Trimesh(vertices=vertices, faces=faces, process=False)


def union(solids: list[Solid]) -> Solid:
    """Union of the solids (empty list gives an empty solid)."""
    if not solids:
        return manifold3d.Manifold()
    return manifold3d.Manifold.batch_boolean(solids, manifold3d.OpType.Add)


def intersection(first: Solid, second: Solid) -> Solid:
    """Common part of two solids."""
    return manifold3d.Manifold.batch_boolean([first, second], manifold3d.OpType.Intersect)


def difference(first: Solid, second: Solid) -> Solid:
    """The part of ``first`` that is not in ``second``."""
    return manifold3d.Manifold.batch_boolean([first, second], manifold3d.OpType.Subtract)


def overlap_volume(first: Solid, second: Solid) -> float:
    """Volume shared by two solids in mm^3."""
    return max(float(intersection(first, second).volume()), 0.0)


def volume(solid: Solid) -> float:
    """Volume in mm^3."""
    return float(solid.volume())


def is_empty(solid: Solid) -> bool:
    """Whether the solid has no volume."""
    return bool(solid.is_empty())


def box(extent: mech_models.Bounds) -> Solid:
    """A solid box covering the given bounds."""
    size = (
        extent.high[0] - extent.low[0],
        extent.high[1] - extent.low[1],
        extent.high[2] - extent.low[2],
    )
    return manifold3d.Manifold.cube(size).translate(extent.low)


def block(x_range: Range, y_range: Range, z_range: Range) -> Solid:
    """A solid box given by one interval per axis."""
    return box(mech_models.Bounds(low=(x_range[0], y_range[0], z_range[0]), high=(x_range[1], y_range[1], z_range[1])))


def clip(
    solid: Solid,
    x_range: Range | None = None,
    y_range: Range | None = None,
    z_range: Range | None = None,
) -> Solid:
    """The part of the solid inside the given ranges (None means unbounded on that axis)."""
    unbounded = (-UNBOUNDED, UNBOUNDED)
    return intersection(solid, block(x_range or unbounded, y_range or unbounded, z_range or unbounded))


def translated(solid: Solid, offset: tuple[float, float, float]) -> Solid:
    """The solid moved by ``offset``."""
    return solid.translate(offset)


def bounds(solid: Solid) -> mech_models.Bounds:
    """Bounding box of a non-empty solid; raises ``ValueError`` for an empty one (whose bounds would be infinite)."""
    if is_empty(solid):
        raise ValueError("bounds needs a non-empty solid")
    values = typing.cast(tuple[float, float, float, float, float, float], solid.bounding_box())  # pyright: ignore[reportUnknownMemberType]
    return mech_models.Bounds(low=values[:3], high=values[3:])


def min_gap(first: Solid, second: Solid) -> float:
    """Smallest distance between two solids.

    Raises ``ValueError`` when either solid is empty, and ``SearchLimitError`` when the result reaches
    ``constants.MAX_GAP_SEARCH_LENGTH`` (the search limit is then not a distance).
    """
    if is_empty(first) or is_empty(second):
        raise ValueError("min_gap needs two non-empty solids")
    gap = float(first.min_gap(second, constants.MAX_GAP_SEARCH_LENGTH))
    if gap >= constants.MAX_GAP_SEARCH_LENGTH:
        raise SearchLimitError(f"the solids are at least {constants.MAX_GAP_SEARCH_LENGTH} mm apart, the search limit")
    return gap


def near_gap(first: Solid, second: Solid, reach: float) -> float:
    """Smallest distance between two solids when it is less than ``reach``, found quickly by cutting ``second`` down to
    the neighbourhood of ``first``.

    Raises ``SearchLimitError`` when nothing of ``second`` lies within ``reach`` of the bounding box of ``first``.
    """
    extent = bounds(first)
    near = clip(
        second,
        x_range=(extent.low[0] - reach, extent.high[0] + reach),
        y_range=(extent.low[1] - reach, extent.high[1] + reach),
        z_range=(extent.low[2] - reach, extent.high[2] + reach),
    )
    if is_empty(near):
        raise SearchLimitError(f"nothing is within {reach} mm of the solid")
    gap = min_gap(first, near)
    if gap >= reach:
        raise SearchLimitError(f"the solids are at least {reach} mm apart")
    return gap


def pieces(solid: Solid) -> list[Solid]:
    """The disconnected pieces of a solid."""
    return list(solid.decompose())


def pieces_by_x(solid: Solid) -> list[Solid]:
    """The disconnected pieces of a solid ordered by increasing X (then Y)."""
    return sorted(pieces(solid), key=lambda piece: (bounds(piece).low[0], bounds(piece).low[1]))


def hull(solid: Solid) -> Solid:
    """The convex hull of a solid (a tube becomes a full cylinder)."""
    return solid.hull()


def center(solid: Solid) -> tuple[float, float, float]:
    """Centre of the bounding box."""
    extent = bounds(solid)
    return (
        (extent.low[0] + extent.high[0]) / 2,
        (extent.low[1] + extent.high[1]) / 2,
        (extent.low[2] + extent.high[2]) / 2,
    )


def contact_area(first: Solid, second: Solid, probe: float, axis: int = 2) -> float:
    """Area of the faces on which two solids touch, for faces perpendicular to ``axis`` (0, 1 or 2).

    ``second`` is moved by ``probe`` along the axis in both directions; the larger of the two overlap volumes, divided
    by ``probe``, is the contact area of coincident faces.
    """
    down = [0.0, 0.0, 0.0]
    down[axis] = -probe
    up = [0.0, 0.0, 0.0]
    up[axis] = probe
    below = overlap_volume(first, second.translate((down[0], down[1], down[2])))
    above = overlap_volume(first, second.translate((up[0], up[1], up[2])))
    return max(below, above) / probe


def plan_area(solid: Solid) -> float:
    """Area of the plan outline (projection onto the XY plane) of a solid."""
    return float(solid.project().area())


def plan_overlap_area(first: Solid, second: Solid) -> float:
    """Area of the common part of the plan outlines (projection onto the XY plane) of two solids."""
    shared = manifold3d.CrossSection.batch_boolean([first.project(), second.project()], manifold3d.OpType.Intersect)
    return float(shared.area())


def is_within(first: Solid, second: Solid, distance: float) -> bool:
    """Whether two non-empty solids are closer than ``distance`` (never raises at the search limit)."""
    if is_empty(first) or is_empty(second):
        return False
    return float(first.min_gap(second, distance)) < distance


def cylinder(axis: int, span: Range, center: tuple[float, float], diameter: float) -> Solid:
    """A solid cylinder along ``axis`` (0 for X, 2 for Z) over ``span``; ``center`` is the position of its axis along the
    other two axes, in increasing axis order (Y and Z for X; X and Y for Z)."""
    rod = manifold3d.Manifold.cylinder(span[1] - span[0], diameter / 2, diameter / 2, _CYLINDER_SEGMENTS)
    if axis == 0:
        return rod.rotate((0.0, QUARTER_TURN, 0.0)).translate((span[0], center[0], center[1]))
    return rod.translate((center[0], center[1], span[0]))


def profile_prism(points: list[tuple[float, float]], y_range: Range, grow: float = 0.0) -> Solid:
    """The prism of an (X, Z) outline (either winding) over ``y_range``, the outline grown by ``grow`` with sharp corners
    (shrunk when negative)."""
    section = manifold3d.CrossSection([points])
    if section.area() <= 0.0:
        section = manifold3d.CrossSection([points[::-1]])
    if grow != 0.0:
        section = section.offset(grow, manifold3d.JoinType.Miter)
    extruded = section.extrude(y_range[1] - y_range[0])
    return extruded.rotate((QUARTER_TURN, 0.0, 0.0)).translate((0.0, y_range[1], 0.0))


def ray_distances(solid: Solid, start: Vector, direction: Vector) -> list[float]:
    """Sorted distances from ``start`` along the unit ``direction`` to each surface the ray meets, with the repeated
    hits of a ray through a shared edge merged."""
    end = (
        start[0] + direction[0] * RAY_LENGTH,
        start[1] + direction[1] * RAY_LENGTH,
        start[2] + direction[2] * RAY_LENGTH,
    )
    merged: list[float] = []
    for distance in sorted(float(hit.distance) * RAY_LENGTH for hit in solid.ray_cast(start, end)):
        if not merged or distance - merged[-1] > HIT_MERGE:
            merged.append(distance)
    return merged


def first_distance(solid: Solid, start: Vector, direction: Vector) -> float | None:
    """Distance from ``start`` to the first surface along ``direction``, or None when the ray meets nothing."""
    distances = ray_distances(solid, start, direction)
    return distances[0] if distances else None


def distance_or_unbounded(distance: float | None) -> float:
    """``distance`` from ``first_distance``, or ``UNBOUNDED`` when the ray met nothing."""
    return distance if distance is not None else UNBOUNDED


def load_stl(path: pathlib.Path) -> trimesh.Trimesh:
    """Read an STL file as a triangle mesh."""
    return trimesh.load_mesh(str(path))  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]


def top_hit(solid: Solid, position_x: float, position_y: float, start_z: float, end_z: float) -> float | None:
    """Z of the highest surface of the solid that a vertical ray at (X, Y) meets going down from ``start_z`` to
    ``end_z``, or None when it meets nothing."""
    hits = solid.ray_cast((position_x, position_y, start_z), (position_x, position_y, end_z))
    if not hits:
        return None
    return float(hits[0].position[2])
