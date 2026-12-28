# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false
# (manifold3d, shapely and trimesh ship incomplete type information; this file only calls them)
"""
Checks of the insert fit coupon. Every check returns a list of problem strings; an empty list means the check passed.
"""

import itertools
import math

import manifold3d
import shapely
import trimesh

from lit_card_tray import constants
from lit_card_tray.coupon import models
from lit_card_tray.mechanical import fit_screws, solids

_RAY_LENGTH: float = 1000.0


def check_all(plan: models.CouponPlan) -> list[str]:
    """Every check that needs only the plan."""
    return [
        *check_depths(plan),
        *check_walls(plan),
        *check_skins(plan),
        *check_diameters(plan),
        *check_labels(plan),
    ]


def check_depths(plan: models.CouponPlan) -> list[str]:
    """Every hole is at least as deep as the insert."""
    return [
        f"{hole.name} is {hole.depth} mm deep, shallower than the insert ({constants.INSERT_LENGTH})"
        for hole in plan.holes
        if hole.depth < constants.INSERT_LENGTH
    ]


def check_walls(plan: models.CouponPlan) -> list[str]:
    """Every wall between two holes, and between a hole and an outer face other than the one it opens in, is at least
    ``fit_screws.MIN_HOLE_WALL``. A hole is taken as the box round it, so no wall is overestimated."""
    walls = [
        (f"{first.name} and {second.name}", _box_distance(first, second))
        for first, second in itertools.combinations(plan.holes, 2)
    ]
    walls += [(f"{hole.name} and an outer face", _face_distance(plan, hole)) for hole in plan.holes]
    return [
        f"wall of {thickness:.3f} mm between {names} (minimum {fit_screws.MIN_HOLE_WALL})"
        for names, thickness in walls
        if thickness < fit_screws.MIN_HOLE_WALL - constants.PCB_GEOMETRY_TOLERANCE
    ]


def check_skins(plan: models.CouponPlan) -> list[str]:
    """Beyond the blind end of every hole there is at least ``fit_screws.MIN_HOLE_WALL`` of material along its axis."""
    skins = [(hole, _skin(plan, hole)) for hole in plan.holes]
    return [
        f"{hole.name} has {skin:.3f} mm beyond its blind end (minimum {fit_screws.MIN_HOLE_WALL})"
        for hole, skin in skins
        if skin < fit_screws.MIN_HOLE_WALL - constants.PCB_GEOMETRY_TOLERANCE
    ]


def check_diameters(plan: models.CouponPlan) -> list[str]:
    """The diameters increase along the coupon and span the insert, from its pilot to its knurls."""
    diameters = [column.diameter for column in plan.columns]
    problems: list[str] = []
    if any(first >= second for first, second in itertools.pairwise(diameters)):
        problems.append(f"the candidate diameters {diameters} are not strictly increasing")
    if min(diameters) > constants.INSERT_PILOT_DIAMETER:
        problems.append(f"the smallest diameter {min(diameters)} is above the insert's pilot {constants.INSERT_PILOT_DIAMETER}")
    if max(diameters) < constants.INSERT_OUTER_DIAMETER:
        problems.append(f"the largest diameter {max(diameters)} is below the insert's outer {constants.INSERT_OUTER_DIAMETER}")
    return problems


def check_labels(plan: models.CouponPlan) -> list[str]:
    """Every engraved diameter is, by estimate, narrower than the column pitch."""
    problems: list[str] = []
    for column in plan.columns:
        width = len(column.label) * constants.INSERT_COUPON_TEXT_SIZE * constants.INSERT_COUPON_TEXT_WIDTH_PER_SIZE
        if width >= constants.INSERT_COUPON_PITCH:
            problems.append(
                f"label {column.label} is about {width:.1f} mm wide, not narrower than the pitch "
                f"{constants.INSERT_COUPON_PITCH}"
            )
    return problems


def check_mesh(mesh: trimesh.Trimesh, plan: models.CouponPlan) -> list[str]:
    """The exported mesh is watertight, has the designed bounds, is empty inside every hole and under the shelf, and is
    solid just beyond every blind end."""
    if not mesh.is_watertight:
        return ["the mesh is not watertight"]
    problems = _bound_problems(mesh, plan)
    solid = solids.from_mesh(mesh)
    for hole in plan.holes:
        if _filled(solid, hole.along(hole.depth / 2)):
            problems.append(f"{hole.name} is missing")
        if not _filled(solid, hole.along(hole.depth + constants.INSERT_COUPON_PROBE_SIZE)):
            problems.append(f"{hole.name} is not blind")
    tunnel_y = plan.block_width + plan.shelf_width / 2
    for column in plan.columns:
        if _filled(solid, (column.x, tunnel_y, plan.shelf_underside_z / 2)):
            problems.append(f"the tunnel under the shelf is filled at x {column.x}")
    return problems


###### PRIVATE ######


def _box_distance(first: models.CouponHole, second: models.CouponHole) -> float:
    gaps = [
        max(first_low - second_high, second_low - first_high, 0.0)
        for (first_low, first_high), (second_low, second_high) in zip(first.bounds, second.bounds, strict=True)
    ]
    return math.hypot(*gaps)


def _face_distance(plan: models.CouponPlan, hole: models.CouponHole) -> float:
    """Distance from the hole to the nearest outer face, leaving out the faces in the plane of its mouth."""
    (x_low, x_high), (y_low, y_high), (z_low, z_high) = hole.bounds
    mouth_axis = 0 if hole.orientation == models.HoleOrientation.HORIZONTAL else 1
    mouth_value = hole.mouth[mouth_axis + 1]
    corners = plan.cross_section
    outline = shapely.box(y_low, z_low, y_high, z_high)
    edges = [
        shapely.LineString([start, end])
        for start, end in zip(corners, [*corners[1:], corners[0]], strict=True)
        if not start[mouth_axis] == end[mouth_axis] == mouth_value
    ]
    return min(x_low, plan.length - x_high, *(float(outline.distance(edge)) for edge in edges))


def _skin(plan: models.CouponPlan, hole: models.CouponHole) -> float:
    """Material along the axis from the blind end to the first face; zero if the hole breaks out."""
    section = shapely.Polygon(plan.cross_section)
    blind_end = hole.along(hole.depth)[1:]
    start = shapely.Point(blind_end)
    if not section.contains(start):
        return 0.0
    ray = shapely.LineString([blind_end, hole.along(_RAY_LENGTH)[1:]])
    return float(start.distance(section.exterior.intersection(ray)))


def _bound_problems(mesh: trimesh.Trimesh, plan: models.CouponPlan) -> list[str]:
    problems: list[str] = []
    expected = ((0.0, 0.0, 0.0), (plan.length, plan.width, plan.height))
    for label, actual_corner, expected_corner in zip(("lower", "upper"), mesh.bounds, expected, strict=True):
        for axis, actual, wanted in zip("xyz", actual_corner, expected_corner, strict=True):
            if abs(float(actual) - wanted) > constants.INSERT_COUPON_MESH_TOLERANCE:
                problems.append(f"{label} bound {axis} is {float(actual):.3f}, expected {wanted:.3f}")
    return problems


def _filled(solid: solids.Solid, point: tuple[float, float, float]) -> bool:
    size = constants.INSERT_COUPON_PROBE_SIZE
    probe = manifold3d.Manifold.cube((size, size, size), center=True).translate(point)
    return not solids.intersection(solid, probe).is_empty()
