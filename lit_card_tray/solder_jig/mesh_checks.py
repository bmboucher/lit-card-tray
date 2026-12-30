# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false
# (manifold3d and trimesh ship incomplete type information; this file only calls them)
"""Checks of the solder jig's exported mesh, as a list of problem strings like the plan checks."""

import manifold3d
import trimesh

from lit_card_tray import constants
from lit_card_tray.mechanical import solids
from lit_card_tray.solder_jig import models, placement

_RAY_START_ABOVE: float = 1.0
"""Height above the board face from which the ray that measures a pedestal starts."""


def check_mesh(mesh: trimesh.Trimesh, plan: models.SolderJigPlan) -> list[str]:
    """The exported mesh is watertight, one solid with the designed bounds, has a blind insert hole in a post wall at
    every post, a pedestal of the planned height under every socket and nothing else under the boards' middles."""
    if not mesh.is_watertight:
        return ["the mesh is not watertight"]
    solid = solids.from_mesh(mesh)
    problems = _bound_problems(mesh, plan)
    body_count = len(solids.pieces(solid))
    if body_count != 1:
        problems.append(f"the mesh has {body_count} bodies, not one")
    return [*problems, *_post_problems(solid, plan), *_pedestal_problems(solid, plan), *_room_problems(solid, plan)]


###### PRIVATE ######


def _post_problems(solid: solids.Solid, plan: models.SolderJigPlan) -> list[str]:
    probe = constants.SOLDER_JIG_PROBE_SIZE
    hole_bottom = plan.board_face_z - plan.hole_depth
    wall_offset = (plan.hole_diameter + plan.post_top_diameter) / 4
    problems: list[str] = []
    for post in plan.posts:
        if _filled(solid, (post.x, post.y, plan.board_face_z - plan.hole_depth / 2)):
            problems.append(f"the insert hole of the {post.name} is missing")
        if _filled(solid, (post.x, post.y, hole_bottom + probe)):
            problems.append(f"the insert hole of the {post.name} is too shallow")
        if not _filled(solid, (post.x, post.y, hole_bottom - probe)):
            problems.append(f"the insert hole of the {post.name} is not blind")
        if not _filled(solid, (post.x + wall_offset, post.y, plan.board_face_z - probe)):
            problems.append(f"the wall of the {post.name} is missing")
    return problems


def _pedestal_problems(solid: solids.Solid, plan: models.SolderJigPlan) -> list[str]:
    """The height of each pedestal, measured by a ray that goes down on the centre of its flat top."""
    tolerance = constants.SOLDER_JIG_MESH_TOLERANCE
    problems: list[str] = []
    for pedestal in plan.pedestals:
        center_x, center_y = pedestal.footprint.x_span.center, pedestal.footprint.y_span.center
        found = solids.top_hit(solid, center_x, center_y, plan.board_face_z + _RAY_START_ABOVE, 0.0)
        name = f"the pedestal of position {pedestal.position}"
        if found is None or found < pedestal.top_z - tolerance:
            problems.append(f"{name} is too low or missing")
        elif found > pedestal.top_z + tolerance:
            problems.append(f"{name} is too high")
    return problems


def _room_problems(solid: solids.Solid, plan: models.SolderJigPlan) -> list[str]:
    """Empty space halfway up under the middle of every board."""
    problems: list[str] = []
    for position in range(constants.SOLDER_JIG_BOARD_COUNT):
        middle_x = placement.board_origin_x(position) + constants.DRIVER_BOARD_WIDTH / 2
        if _filled(solid, (middle_x, plan.width / 2, plan.base_thickness + plan.post_height / 2)):
            problems.append(f"the room under the board in position {position} is filled")
    return problems


def _bound_problems(mesh: trimesh.Trimesh, plan: models.SolderJigPlan) -> list[str]:
    problems: list[str] = []
    expected = ((0.0, 0.0, 0.0), (plan.length, plan.width, plan.board_face_z))
    for label, actual_corner, expected_corner in zip(("lower", "upper"), mesh.bounds, expected, strict=True):
        for axis, actual, wanted in zip("xyz", actual_corner, expected_corner, strict=True):
            if abs(float(actual) - wanted) > constants.SOLDER_JIG_MESH_TOLERANCE:
                problems.append(f"{label} bound {axis} is {float(actual):.3f}, expected {wanted:.3f}")
    return problems


def _filled(solid: solids.Solid, point: tuple[float, float, float]) -> bool:
    size = constants.SOLDER_JIG_PROBE_SIZE
    probe = manifold3d.Manifold.cube((size, size, size), center=True).translate(point)
    return not solids.intersection(solid, probe).is_empty()
