# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false
# (matplotlib, pyvista and shapely ship incomplete type information; this file only calls them)
"""True planar slices of the tessellated parts, as shapely geometry in plane coordinates."""

import functools

import numpy
import numpy.typing as npt
import shapely
import shapely.geometry
import shapely.ops
import trimesh

from lit_card_tray.mechanical import mesh_models
from lit_card_tray.mechanical import models as mech_models

_PLANE_OFFSET_NUDGE: float = 1e-4
"""Shift applied to a cutting plane so it never passes exactly through mesh vertices."""


_SNAP_GRID: float = 1e-6
_NORMALS: dict[mech_models.SectionPlane, tuple[float, float, float]] = {
    mech_models.SectionPlane.XZ: (0.0, 1.0, 0.0),
    mech_models.SectionPlane.YZ: (1.0, 0.0, 0.0),
    mech_models.SectionPlane.XY: (0.0, 0.0, 1.0),
}
_COLUMNS: dict[mech_models.SectionPlane, tuple[int, int]] = {
    mech_models.SectionPlane.XZ: (0, 2),
    mech_models.SectionPlane.YZ: (1, 2),
    mech_models.SectionPlane.XY: (0, 1),
}


def slice_parts(
    items: list[mesh_models.PartMesh], plane: mech_models.SectionPlane, position: float
) -> list[mesh_models.SectionPiece]:
    """Cut every part with the plane (Y = position for XZ, X = position for YZ, Z = position for XY)."""
    normal = numpy.array(_NORMALS[plane])
    origin = normal * (position + _PLANE_OFFSET_NUDGE)
    columns = _COLUMNS[plane]
    pieces: list[mesh_models.SectionPiece] = []
    for item in items:
        geometry = _slice_mesh(item.mesh, origin, normal, columns)
        if geometry is not None and not geometry.is_empty:
            pieces.append(mesh_models.SectionPiece(spec=item.spec, geometry=geometry))
    return pieces


def find_piece(pieces: list[mesh_models.SectionPiece], name: str) -> mesh_models.SectionPiece:
    """The cut face of the named part."""
    for piece in pieces:
        if piece.spec.name == name:
            return piece
    raise KeyError(f"part {name} is not cut by the plane")


###### PRIVATE ######


def _slice_mesh(
    mesh: trimesh.Trimesh,
    origin: npt.NDArray[numpy.float64],
    normal: npt.NDArray[numpy.float64],
    columns: tuple[int, int],
) -> shapely.geometry.base.BaseGeometry | None:
    segments = trimesh.intersections.mesh_plane(mesh, normal, origin)
    if len(segments) == 0:
        return None
    lines = shapely.geometry.MultiLineString(
        [[tuple(start[list(columns)]), tuple(end[list(columns)])] for start, end in segments]
    )
    snapped = shapely.set_precision(lines, _SNAP_GRID)
    faces = list(shapely.ops.polygonize(shapely.ops.unary_union(snapped)))
    if not faces:
        return None
    # Each face's exterior is a closed loop; material is the even-odd union of those loops.
    loops = [shapely.geometry.Polygon(face.exterior) for face in faces]
    return functools.reduce(lambda first, second: first.symmetric_difference(second), loops)
