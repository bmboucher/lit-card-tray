# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false
# (manifold3d and shapely ship incomplete type information; this file only calls them)
"""
Flat references of every text on the jig, against which the checks compare the shapes measured on the exported parts.

The source written here is a plain OpenSCAD ``text`` call per string. It does not go through the jig's source or the
plan's labels, so a wrong, mirrored or turned text there does not reach the reference.
"""

import functools
import pathlib
import tempfile

import numpy
import shapely
import shapely.affinity
import shapely.geometry.base

from lit_card_tray import constants
from lit_card_tray.bevel_jig import models
from lit_card_tray.mechanical import mesh_io, openscad, solids
from lit_card_tray.mechanical import models as mech_models

type Shape = shapely.geometry.base.BaseGeometry
"""An area of the plane."""

type Shapes = dict[str, Shape]
"""The reference of each string, upright and reading left to right, placed about the origin as OpenSCAD centres it."""

_SPACING: float = 100.0
"""Distance in x between neighbouring strings in the reference file."""


def export_shapes() -> Shapes:
    """The references of the angle numbers and the stop bar words, exported by OpenSCAD from a temporary folder."""
    texts = _texts()
    with tempfile.TemporaryDirectory() as name:
        folder = pathlib.Path(name)
        scad_path = folder / f"{constants.BEVEL_JIG_NAME}_reference.scad"
        scad_path.write_text(_source(texts), encoding="utf-8")
        job = mech_models.ExportJob(scad_file=scad_path, output=folder / "reference.3mf")
        openscad.run_jobs([job], folder)
        mesh = mesh_io.read_3mf(job.output)
    mesh.merge_vertices()
    loops = [numpy.asarray(loop) for loop in solids.from_mesh(mesh).slice(0.5).to_polygons()]

    shapes: Shapes = {}
    for index, (text, _) in enumerate(texts):
        own = [loop for loop in loops if round(float(loop[:, 0].mean()) / _SPACING) == index]
        shapes[text] = shapely.affinity.translate(area_of(own), xoff=-index * _SPACING)
    return shapes


def area_of(loops: list[numpy.ndarray]) -> Shape:
    """The area that closed loops bound, a loop inside another cutting a hole."""
    polygons: list[Shape] = [shapely.Polygon(loop) for loop in loops]
    return functools.reduce(shapely.symmetric_difference, polygons, shapely.Polygon())


def mismatch(shape: Shape, wanted: Shape) -> float:
    """Area in which two shapes differ, as a fraction of the wanted one's, their bounding boxes' centres together."""
    centred = [_centred(shape), _centred(wanted)]
    return float(centred[0].symmetric_difference(centred[1]).area / wanted.area)


###### PRIVATE ######


def _texts() -> list[tuple[str, float]]:
    """Every string on the jig with its OpenSCAD size."""
    numbers = [(f"{angle:g}", constants.BEVEL_JIG_ANGLE_TEXT_SIZE) for angle in constants.BEVEL_JIG_ANGLES]
    words = [(grit.label, constants.BEVEL_JIG_BAR_TEXT_SIZE) for grit in models.Grit]
    return [*numbers, *words]


def _source(texts: list[tuple[str, float]]) -> str:
    """OpenSCAD source of the reference file: each string extruded, ``_SPACING`` from the one before."""
    lines = [
        f"translate([{index * _SPACING:g}, 0, 0]) linear_extrude(height = 1) "
        f'text("{text}", size = {size:g}, font = "{constants.BEVEL_JIG_TEXT_FONT}", halign = "center", '
        f'valign = "center", $fn = {constants.ROUND_FACETS});'
        for index, (text, size) in enumerate(texts)
    ]
    return "\n".join(lines) + "\n"


def _centred(shape: Shape) -> Shape:
    """The shape moved so that the centre of its bounding box is at the origin."""
    left, bottom, right, top = shape.bounds
    return shapely.affinity.translate(shape, -(left + right) / 2, -(bottom + top) / 2)
