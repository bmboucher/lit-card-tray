"""The downward-facing faces of a printed object that are not on the bed, grouped into patches.

Faces whose normal points down more steeply than about 46 degrees from vertical are collected; connected groups of them
are patches. A patch is horizontal when all its faces are. The span of a horizontal patch is twice the largest distance
from a point of the patch to the nearest anchored boundary edge: a boundary edge is an edge with one face in the patch, and
it is anchored when the face on its other side goes down from it (material below holds the edge) and free when that face
goes up (air in front of the edge). A strip held at its two ends only has the span of its length, whatever its width.

The measure assumes a bridge held on two opposite sides or all round. It is a straight-line distance, so it is wrong for
three shapes:

* A patch whose far part is joined to the held edge only through a long path inside the patch (a U-shaped plate whose second
  arm joins the held arm only through the base): the straight-line distance to the held edge is short and the path is long,
  so a 20 mm cantilever reads 8.9.
* An edge counts as anchored when the face across it goes down, even if that face hangs from nothing (a 45 degree lip under
  the long edge of a strip reads 2.2 for a 20 mm span).
* A patch held along one side only is a cantilever of length L and reads 2L, so one up to 6 mm deep passes the 12 mm limit.

None of these occurs in the exported pieces: every unsupported bridge of the design is held on two opposite sides or all
round. Any horizontal patch that is not a face of the layout fails the matching check in ``fit_overhang`` whatever its span,
so a shape of these kinds that is not in the design is found there.
"""

import collections

import numpy
import numpy.typing as npt
import trimesh

from lit_card_tray.mechanical import models as mech_models

_DOWN_LIMIT: float = -0.72
"""Faces with a normal Z below this are collected. A 45 degree face has -0.7071, so faces up to about 46 degrees from
vertical (a little steeper than the 45 degree notch roofs and compartment ceiling) are not collected: they print without
support."""

_HORIZONTAL_LIMIT: float = -0.995
"""Faces with a normal Z below this count as horizontal (a 48-sided hole has facets at -0.9979 at its top)."""

_BED_TOLERANCE: float = 0.01
"""Faces whose centre is within this of the bed are on the bed."""

_ANCHOR_TOLERANCE: float = 0.01
"""A face goes down from an edge when one of its vertices is lower than the edge by more than this."""

_GRID_STEP: float = 0.25
"""Spacing of the points at which the distance to the anchored edges is looked at."""

_MAX_SAMPLES: int = 40000
"""Largest number of grid points per patch (a larger patch gets a coarser grid)."""

_REFINE_CANDIDATES: int = 10
"""Number of best grid points around which the search is refined."""

_REFINE_ROUNDS: int = 4
"""Number of times the neighbourhood of a candidate is sampled ten times finer."""

_REFINE_HALF_POINTS: int = 5
"""Points on each side of a candidate in each direction in one refinement round."""

_PLAN_AXES: int = 2
"""Number of plan coordinates (X and Y)."""

_TRIANGLE_TOLERANCE: float = 1.0e-9
"""Tolerance of the test of whether a point lies in a triangle, and the smallest triangle area that is used."""

_SEGMENT_FLOOR: float = 1.0e-18
"""Smallest squared length of a boundary edge that is divided by."""

_CHUNK_ELEMENTS: float = 2.0e6
"""Largest number of point and segment pairs worked on at once."""

_Float2 = npt.NDArray[numpy.float64]


def patches(mesh: trimesh.Trimesh, bed_z: float = 0.0) -> list[mech_models.BridgePatch]:
    """Connected groups of the downward faces of ``mesh`` steeper than a 45 degree overhang, off the bed."""
    normals: npt.NDArray[numpy.float64] = numpy.asarray(mesh.face_normals, dtype=numpy.float64)
    centres: npt.NDArray[numpy.float64] = numpy.asarray(mesh.triangles_center, dtype=numpy.float64)
    chosen = numpy.where((normals[:, 2] < _DOWN_LIMIT) & (centres[:, 2] > bed_z + _BED_TOLERANCE))[0]
    groups = _connected(mesh, {int(index) for index in chosen})
    return [_patch(mesh, numpy.array(group, dtype=numpy.int64), normals) for group in groups]


def bed_area(mesh: trimesh.Trimesh, bed_z: float = 0.0) -> float:
    """Area of the horizontal faces of ``mesh`` that face down and lie on the bed."""
    normals: npt.NDArray[numpy.float64] = numpy.asarray(mesh.face_normals, dtype=numpy.float64)
    centres: npt.NDArray[numpy.float64] = numpy.asarray(mesh.triangles_center, dtype=numpy.float64)
    areas: npt.NDArray[numpy.float64] = numpy.asarray(mesh.area_faces, dtype=numpy.float64)
    on_bed = (normals[:, 2] <= _HORIZONTAL_LIMIT) & (numpy.abs(centres[:, 2] - bed_z) <= _BED_TOLERANCE)
    return float(areas[on_bed].sum())


###### PRIVATE ######


def _connected(mesh: trimesh.Trimesh, chosen: set[int]) -> list[list[int]]:
    neighbours: dict[int, list[int]] = collections.defaultdict(list)
    for first, second in numpy.asarray(mesh.face_adjacency, dtype=numpy.int64):
        if int(first) in chosen and int(second) in chosen:
            neighbours[int(first)].append(int(second))
            neighbours[int(second)].append(int(first))
    seen: set[int] = set()
    groups: list[list[int]] = []
    for start in sorted(chosen):
        if start in seen:
            continue
        seen.add(start)
        stack = [start]
        group: list[int] = []
        while stack:
            current = stack.pop()
            group.append(current)
            for neighbour in neighbours[current]:
                if neighbour not in seen:
                    seen.add(neighbour)
                    stack.append(neighbour)
        groups.append(group)
    return groups


def _patch(mesh: trimesh.Trimesh, faces: npt.NDArray[numpy.int64], normals: npt.NDArray[numpy.float64]) -> mech_models.BridgePatch:
    triangles: npt.NDArray[numpy.float64] = numpy.asarray(mesh.triangles, dtype=numpy.float64)[faces]
    points = triangles.reshape(-1, 3)
    size = points.max(axis=0) - points.min(axis=0)
    height = float(points[:, 2].mean())
    horizontal = bool((normals[faces, 2] <= _HORIZONTAL_LIMIT).all())
    anchored_edges, free_edges = _boundary(mesh, faces, height)
    if horizontal:
        span = _anchored_span(triangles[:, :, :_PLAN_AXES], anchored_edges, free_edges)
    else:
        span = float(min(size[0], size[1]))
    return mech_models.BridgePatch(
        height=height,
        horizontal=horizontal,
        span=span,
        anchored=len(anchored_edges) > 0,
        width=float(min(size[0], size[1])),
        length=float(max(size[0], size[1])),
        x_start=float(points[:, 0].min()),
        y_start=float(points[:, 1].min()),
        x_end=float(points[:, 0].max()),
        y_end=float(points[:, 1].max()),
        area=float(numpy.asarray(mesh.area_faces, dtype=numpy.float64)[faces].sum()),
    )


def _boundary(
    mesh: trimesh.Trimesh, faces: npt.NDArray[numpy.int64], height: float
) -> tuple[list[_Float2], list[_Float2]]:
    """The boundary edges of a patch in plan, as (2, 2) arrays: those anchored below and those free."""
    inside = set(int(face) for face in faces)
    adjacency: npt.NDArray[numpy.int64] = numpy.asarray(mesh.face_adjacency, dtype=numpy.int64)
    edges: npt.NDArray[numpy.int64] = numpy.asarray(mesh.face_adjacency_edges, dtype=numpy.int64)
    vertices: npt.NDArray[numpy.float64] = numpy.asarray(mesh.vertices, dtype=numpy.float64)
    triangles: npt.NDArray[numpy.int64] = numpy.asarray(mesh.faces, dtype=numpy.int64)
    anchored: list[_Float2] = []
    free: list[_Float2] = []
    for (first, second), edge in zip(adjacency, edges, strict=True):
        if (int(first) in inside) == (int(second) in inside):
            continue
        other = int(second) if int(first) in inside else int(first)
        segment: _Float2 = vertices[edge][:, :_PLAN_AXES]
        goes_down = float(vertices[triangles[other]][:, 2].min()) < height - _ANCHOR_TOLERANCE
        (anchored if goes_down else free).append(segment)
    return anchored, free


def _anchored_span(triangles: npt.NDArray[numpy.float64], anchored: list[_Float2], free: list[_Float2]) -> float:
    """Twice the largest distance from a point of the patch to the nearest anchored edge; infinite without anchored edges."""
    if not anchored:
        return float("inf")
    segments: npt.NDArray[numpy.float64] = numpy.stack(anchored)
    corners = triangles.reshape(-1, _PLAN_AXES)
    outline = numpy.stack([*anchored, *free]) if free else segments
    seeds = numpy.concatenate([corners, outline.reshape(-1, _PLAN_AXES), outline.mean(axis=1)])
    grid = _grid(triangles, corners)
    points = numpy.concatenate([seeds, grid]) if len(grid) else seeds
    distances = _nearest(points, segments)
    best = points[numpy.argsort(-distances)[:_REFINE_CANDIDATES]]
    top = float(distances.max())
    step = _grid_step(corners)
    for candidate in best:
        top = max(top, _refine(candidate, step, triangles, segments))
    return 2 * top


def _grid_step(corners: npt.NDArray[numpy.float64]) -> float:
    size = corners.max(axis=0) - corners.min(axis=0)
    return max(_GRID_STEP, float(numpy.sqrt(size[0] * size[1] / _MAX_SAMPLES)))


def _grid(triangles: npt.NDArray[numpy.float64], corners: npt.NDArray[numpy.float64]) -> npt.NDArray[numpy.float64]:
    """Points of a regular grid that lie in the patch."""
    step = _grid_step(corners)
    low = corners.min(axis=0)
    high = corners.max(axis=0)
    xs = numpy.arange(low[0], high[0] + step, step)
    ys = numpy.arange(low[1], high[1] + step, step)
    mesh_x, mesh_y = numpy.meshgrid(xs, ys)
    points = numpy.stack([mesh_x.ravel(), mesh_y.ravel()], axis=1)
    return points[_inside(points, triangles)]


def _inside(points: npt.NDArray[numpy.float64], triangles: npt.NDArray[numpy.float64]) -> npt.NDArray[numpy.bool_]:
    """Whether each point lies in at least one triangle (edges included)."""
    found = numpy.zeros(len(points), dtype=numpy.bool_)
    tolerance = _TRIANGLE_TOLERANCE
    for triangle in triangles:
        origin = triangle[0]
        first = triangle[1] - origin
        second = triangle[2] - origin
        determinant = first[0] * second[1] - first[1] * second[0]
        if abs(determinant) < tolerance:
            continue
        relative = points - origin
        along_first = (relative[:, 0] * second[1] - relative[:, 1] * second[0]) / determinant
        along_second = (first[0] * relative[:, 1] - first[1] * relative[:, 0]) / determinant
        found |= (along_first >= -tolerance) & (along_second >= -tolerance) & (along_first + along_second <= 1 + tolerance)
    return found


def _nearest(points: npt.NDArray[numpy.float64], segments: npt.NDArray[numpy.float64]) -> npt.NDArray[numpy.float64]:
    """Distance from each point to the nearest of the segments."""
    start = segments[:, 0, :]
    direction = segments[:, 1, :] - start
    length_squared = numpy.maximum((direction**2).sum(axis=1), _SEGMENT_FLOOR)
    best = numpy.full(len(points), numpy.inf)
    chunk = max(1, int(_CHUNK_ELEMENTS // max(1, len(segments))))
    for first in range(0, len(points), chunk):
        block = points[first : first + chunk]
        relative = block[:, None, :] - start[None, :, :]
        along = numpy.clip((relative * direction[None, :, :]).sum(axis=2) / length_squared[None, :], 0.0, 1.0)
        closest = start[None, :, :] + along[:, :, None] * direction[None, :, :]
        best[first : first + chunk] = numpy.sqrt(((block[:, None, :] - closest) ** 2).sum(axis=2)).min(axis=1)
    return best


def _refine(
    candidate: npt.NDArray[numpy.float64],
    step: float,
    triangles: npt.NDArray[numpy.float64],
    segments: npt.NDArray[numpy.float64],
) -> float:
    """The largest distance found by sampling around a candidate point ever more finely."""
    centre = candidate
    spacing = step / _REFINE_HALF_POINTS
    top = 0.0
    for _ in range(_REFINE_ROUNDS):
        offsets = numpy.arange(-_REFINE_HALF_POINTS, _REFINE_HALF_POINTS + 1) * spacing
        mesh_x, mesh_y = numpy.meshgrid(offsets, offsets)
        points = centre + numpy.stack([mesh_x.ravel(), mesh_y.ravel()], axis=1)
        points = points[_inside(points, triangles)]
        if not len(points):
            break
        distances = _nearest(points, segments)
        top = max(top, float(distances.max()))
        centre = points[int(distances.argmax())]
        spacing /= _REFINE_HALF_POINTS
    return top
