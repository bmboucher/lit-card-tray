# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false
# (shapely ships incomplete type information; this file only calls it)
"""
Pydantic models of the mechanical build that carry geometry objects.

These shapes hold triangle meshes (trimesh), solids (manifold3d) or planar geometry (shapely), so this
module imports those libraries. ``models`` stays free of them and holds the pure data; this module may
import ``models`` but no operational module.
"""

import manifold3d
import pydantic
import shapely.geometry.base
import trimesh

from lit_card_tray import models
from lit_card_tray.mechanical import models as mech_models


class PartMesh(pydantic.BaseModel, arbitrary_types_allowed=True):
    """An exported part together with its triangle mesh (row frame)."""

    spec: mech_models.PartSpec
    mesh: trimesh.Trimesh

    @property
    def name(self) -> str:
        """Part name, as used by the ``part`` selector of row_assembly.scad."""
        return self.spec.name

    @property
    def kind(self) -> mech_models.PartKind:
        """Role of the part."""
        return self.spec.kind


class ExportedMeshes(pydantic.BaseModel, arbitrary_types_allowed=True):
    """Everything the OpenSCAD export produced, loaded."""

    printed: dict[str, trimesh.Trimesh]
    """The four printed pieces in their print frames, by piece name (the stem of the STL file)."""
    assembly: list[PartMesh]
    """Every part of the row assembly in the row frame."""


class PrintedPieceMeshes(pydantic.BaseModel, arbitrary_types_allowed=True):
    """Body and light pipes of one tray piece, reloaded from the STL files (print frame)."""

    piece: models.PieceId
    body: trimesh.Trimesh
    light_pipes: trimesh.Trimesh


class DetailedBoards(pydantic.BaseModel, arbitrary_types_allowed=True):
    """The imported boards in the row frame: whole meshes and render-ready pieces."""

    whole: dict[str, trimesh.Trimesh]
    """Complete mesh of each board by part name."""
    pieces: list[PartMesh]
    """Plate, copper and component pieces of every board."""


class ControllerMeshes(pydantic.BaseModel, arbitrary_types_allowed=True):
    """Everything the OpenSCAD export produced for the controller tray, loaded."""

    printed: dict[str, trimesh.Trimesh]
    """The three printed pieces in their print frames (the back piece deck down), by piece name (the stem of the STL
    file)."""
    assembly: list[PartMesh]
    """The controller tray with its board and what is on it, in the row frame of the controller tray."""


class HeaderRow(pydantic.BaseModel, arbitrary_types_allowed=True):
    """A row of the chain as the owner of a pin header: its tray and its header, in the row's own frame."""

    body: manifold3d.Manifold
    header: manifold3d.Manifold


class SocketRow(pydantic.BaseModel, arbitrary_types_allowed=True):
    """A row of the chain as the owner of a socket: its tray, its socket and its board with parts, in the row's own frame."""

    body: manifold3d.Manifold
    socket: manifold3d.Manifold
    board: manifold3d.Manifold


class Shot(pydantic.BaseModel, arbitrary_types_allowed=True):
    """One picture of a 3D render: the parts in the scene, the camera and the window size in pixels."""

    items: list[PartMesh]
    view: mech_models.View
    window: tuple[int, int]


class SectionPiece(pydantic.BaseModel, arbitrary_types_allowed=True):
    """The cut face of one part: horizontal axis is X (XZ plane) or Y (YZ plane), vertical is Z."""

    spec: mech_models.PartSpec
    geometry: shapely.geometry.base.BaseGeometry

    @property
    def bounds(self) -> mech_models.PlaneBounds:
        """Extent of the cut face."""
        return _plane_bounds(self.geometry)

    def bounds_near(self, horizontal: float) -> mech_models.PlaneBounds:
        """Extent of the separate cut face whose centre is closest to the given horizontal coordinate."""
        parts_of_geometry = getattr(self.geometry, "geoms", None)
        faces = list(parts_of_geometry) if parts_of_geometry is not None else [self.geometry]
        nearest = min(faces, key=lambda face: abs(float(face.centroid.x) - horizontal))
        return _plane_bounds(nearest)


class SolidPair(mech_models.LabelledPair, arbitrary_types_allowed=True):
    """Two named solids whose overlap is measured."""

    first_solid: manifold3d.Manifold
    second_solid: manifold3d.Manifold


###### PRIVATE ######


def _plane_bounds(geometry: shapely.geometry.base.BaseGeometry) -> mech_models.PlaneBounds:
    horizontal_min, vertical_min, horizontal_max, vertical_max = geometry.bounds
    return mech_models.PlaneBounds(
        horizontal_min=float(horizontal_min),
        vertical_min=float(vertical_min),
        horizontal_max=float(horizontal_max),
        vertical_max=float(vertical_max),
    )
