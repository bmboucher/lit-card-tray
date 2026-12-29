# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false
# (manifold3d and trimesh ship incomplete type information; this file only calls them)
"""Places the parts, each exported in its print frame, and the sheet in the base frame at a setting."""

import math

import manifold3d
import numpy
import numpy.typing as npt
import trimesh

from lit_card_tray.bevel_jig import models, scad
from lit_card_tray.mechanical import solids

type Matrix = npt.NDArray[numpy.float64]
"""A 4 x 4 transformation of homogeneous points."""


def carrier_to_base(plan: models.JigPlan, angle: float) -> Matrix:
    """Transformation of carrier points given as (u, v, y) to (x, y, z) of the base frame."""
    cosine, sine = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    origin_x, origin_z = plan.to_base(angle, 0.0, 0.0)
    return numpy.array(
        [
            [cosine, -sine, 0.0, origin_x],
            [0.0, 0.0, 1.0, 0.0],
            [-sine, -cosine, 0.0, origin_z],
            [0.0, 0.0, 0.0, 1.0],
        ]
    )


def print_to_carrier(plan: models.JigPlan, part: models.Part) -> Matrix:
    """Transformation of the print frame of a part that turns with the carrier to (u, v, y)."""
    if part == models.Part.SPRING_BAR:
        return _rows((1.0, 0.0, 0.0, 0.0), (0.0, 0.0, -1.0, plan.spring.height), (0.0, 1.0, 0.0, 0.0))
    offset = -scad.print_offset(plan) if part == models.Part.CARRIER else 0.0
    return _rows((1.0, 0.0, 0.0, 0.0), (0.0, 0.0, 1.0, offset), (0.0, -1.0, 0.0, 0.0))


def print_to_base(plan: models.JigPlan) -> Matrix:
    """Transformation of the base's print frame, upside down on the bed, to the base frame."""
    return _rows((1.0, 0.0, 0.0, 0.0), (0.0, -1.0, 0.0, 0.0), (0.0, 0.0, -1.0, plan.base.top_z))


def placed(plan: models.JigPlan, part: models.Part, mesh: trimesh.Trimesh, angle: float) -> trimesh.Trimesh:
    """A copy of the part's print mesh in the base frame."""
    result = mesh.copy()
    if part == models.Part.BASE:
        result.apply_transform(print_to_base(plan))
    else:
        result.apply_transform(carrier_to_base(plan, angle) @ print_to_carrier(plan, part))
    return result


def sheet_solid(plan: models.JigPlan, grit: models.Grit, angle: float) -> solids.Solid:
    """The blank as laser cut, its bottom edge against the stop bar, in the base frame."""
    front = plan.stop_bar(grit).front_u
    blank = manifold3d.Manifold.cube((plan.blank_length, plan.sheet_thickness, plan.sheet_width)).translate(
        (front, 0.0, -plan.sheet_width / 2)
    )
    return _transformed(blank, carrier_to_base(plan, angle))


def assembled(
    plan: models.JigPlan, meshes: dict[models.Part, trimesh.Trimesh], grit: models.Grit, angle: float
) -> dict[models.Part, solids.Solid]:
    """The base, the carrier, the stop bar of the pass with its word and the spring bar as solids in the base frame."""
    parts = (models.Part.BASE, models.Part.CARRIER, grit.part, grit.text_part, models.Part.SPRING_BAR)
    return {part: solids.from_mesh(placed(plan, part, meshes[part], angle)) for part in parts}


###### PRIVATE ######


def _rows(*rows: tuple[float, float, float, float]) -> Matrix:
    return numpy.array([*rows, (0.0, 0.0, 0.0, 1.0)], dtype=numpy.float64)


def _transformed(solid: solids.Solid, matrix: Matrix) -> solids.Solid:
    mesh = solids.to_mesh(solid)
    mesh.apply_transform(matrix)
    return solids.from_mesh(mesh)
