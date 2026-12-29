# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false
# (manifold3d, trimesh and shapely ship incomplete type information; this file only calls them)
"""
Checks of the holes of the exported parts: where the cheeks' holes are, and that every screw and insert has the room and
the material it needs with the jig assembled.
"""

import itertools
import math

import manifold3d
import numpy
import numpy.typing as npt
import shapely
import trimesh

from lit_card_tray import constants
from lit_card_tray.bevel_jig import assembly, models
from lit_card_tray.mechanical import solids

type _Vector = npt.NDArray[numpy.float64]

_INSERT_OPENING: float = 1.0
"""Distance past the mouth of an insert hole that must also be empty."""

_RING_LAYER: float = 0.02
"""Distance by which the ring under a screw head stops short of the two faces of the floor."""


def check_cheek_holes(plan: models.JigPlan, meshes: dict[models.Part, trimesh.Trimesh]) -> models.CheckResult:
    """The holes measured on the exported base: with the screws resting on the bottoms of their holes, the pivot is at
    its height and each index hole holds the insert at its setting; the recess stays below the flat top."""
    base = assembly.placed(plan, models.Part.BASE, meshes[models.Part.BASE], constants.BEVEL_JIG_MIDDLE_ANGLE)
    problems: list[str] = []
    offsets: list[float] = []
    pivot_offsets: list[float] = []
    top_margins: list[float] = []
    for side, name in ((1.0, "+y"), (-1.0, "-y")):
        holes = measure_cheek(plan, base, side)
        if holes is None:
            problems.append(f"the {name} cheek does not have one pivot hole, one hole per angle and a recess")
            continue
        pivot_offsets.append(math.dist(holes.pivot, (0.0, plan.pivot_height + plan.hole_lift)))
        for angle, (hole_x, hole_z) in zip(plan.angles, holes.index, strict=True):
            wanted = plan.to_base(angle, *plan.index_insert)
            offsets.append(math.dist((hole_x, hole_z - plan.hole_lift), wanted))
        top_margins.append(max(z for _, z in holes.outline) - max(z for _, z in holes.recess))

    limit = constants.BEVEL_JIG_INDEX_POSITION_TOLERANCE
    if offsets and max(offsets) > limit:
        problems.append(f"an index hole is {max(offsets):.3f} from the insert at its setting")
    if pivot_offsets and max(pivot_offsets) > limit:
        problems.append(f"a pivot hole is {max(pivot_offsets):.3f} from its place")
    if top_margins and min(top_margins) < constants.BEVEL_JIG_TOP_CLEARANCE:
        problems.append(f"only {min(top_margins):.3f} between the recess and the flat top edge")
    measured = (
        f"{len(offsets)} index and {len(pivot_offsets)} pivot holes measured on the base, {plan.hole_lift:g} above the "
        f"screw axes; largest offset from the insert {max(offsets):.4f} and of the pivot {max(pivot_offsets):.4f} (limit "
        f"{limit:g}); recess to the flat top {min(top_margins):.3f} (limit {constants.BEVEL_JIG_TOP_CLEARANCE:g})"
        if top_margins
        else "no cheek could be measured"
    )
    return models.CheckResult(name="15 holes of the cheeks", problems=problems, detail=measured)


def measure_cheek(plan: models.JigPlan, base: trimesh.Trimesh, side: float) -> models.CheekHoles | None:
    """The holes of the cheek on one side (+1 or -1 in y) of the base in the base frame, found by sectioning it: the
    round holes of clearance diameter in the floor under the screw heads, and the recess above that floor."""
    inner = side * plan.base.inner_width / 2
    floor = constants.BEVEL_JIG_SCREW_FLOOR
    round_holes = [
        loop
        for loop in _section(base, inner + side * floor / 2)
        if numpy.allclose(numpy.ptp(loop, axis=0), constants.BEVEL_JIG_CLEARANCE_HOLE_DIAMETER, atol=0.05)
    ]
    # The recess section: the largest loop is the outline of the cheek, the next largest the recess of the index holes.
    above = sorted(_section(base, inner + side * (floor + 1.0)), key=_area, reverse=True)
    if len(round_holes) != len(plan.angles) + 1 or len(above) < 2:
        return None

    centers = [(loop.min(axis=0) + loop.max(axis=0)) / 2 for loop in round_holes]
    pivot, *index = sorted(centers, key=lambda center: -float(center[0]))
    return models.CheekHoles(
        pivot=(float(pivot[0]), float(pivot[1])),
        index=[(float(center[0]), float(center[1])) for center in sorted(index, key=lambda center: float(center[1]))],
        recess=[(float(x), float(z)) for x, z in above[1]],
        outline=[(float(x), float(z)) for x, z in above[0]],
    )


def check_screws_and_inserts(plan: models.JigPlan, meshes: dict[models.Part, trimesh.Trimesh]) -> models.CheckResult:
    """At every setting and with either stop bar, for all screws: the shank, the head and the driver meet no part, the
    floor under the head is solid, the cheek screws rest on the bottoms of their holes, and each insert hole of the
    carrier is empty over the insert's length and open at its mouth."""
    problems: list[str] = []
    worst = models.ProbeDeviations()
    for angle, grit in itertools.product(plan.angles, models.Grit):
        where = f"{angle:g} degrees, {grit.value} bar"
        parts = assembly.assembled(plan, meshes, grit, angle)
        for screw in plan.screws:
            _check_path(plan, screw, angle, parts, f"{where}: {screw.name} at y {screw.bearing[2]:+g}", problems, worst)
            _check_floor(plan, screw, angle, grit, parts, f"{where}: {screw.name}", problems, worst)
        for hole in plan.insert_holes:
            probe = _insert_probe(plan, hole, angle)
            filled = solids.overlap_volume(probe, parts[models.Part.CARRIER])
            worst.insert = max(worst.insert, filled)
            if filled > constants.BEVEL_JIG_PROBE_TOLERANCE_MM3:
                problems.append(f"{where}: {hole.name} has {filled:.3f} mm3 of plastic in it or in front of it")

    detail = (
        f"{len(plan.screws)} screws and {len(plan.insert_holes)} insert holes in {len(plan.angles) * len(models.Grit)} "
        f"assemblies; largest plastic in a screw's path {worst.path:.4f} mm3, missing under a head {worst.floor:.4f} mm3, "
        f"in an insert hole {worst.insert:.4f} mm3; cheek shank lowered {constants.BEVEL_JIG_CONTACT_PROBE:g} overlaps "
        f"its hole's floor by the computed {_contact_volume(plan):.4f} mm3 within {worst.contact:.4f} (limit for each "
        f"{constants.BEVEL_JIG_PROBE_TOLERANCE_MM3:g})"
    )
    return models.CheckResult(name="16 screws and inserts", problems=problems, detail=detail)


###### PRIVATE ######


def _section(base: trimesh.Trimesh, plane_y: float) -> list[_Vector]:
    """The loops, (x, z), of the section of the base at y = ``plane_y``."""
    turned = base.copy()
    turned.apply_transform(numpy.array([[1.0, 0, 0, 0], [0, 0, 1.0, 0], [0, -1.0, 0, 0], [0, 0, 0, 1.0]]))
    loops = solids.from_mesh(turned).slice(-plane_y).to_polygons()
    return [numpy.asarray(loop, dtype=numpy.float64) for loop in loops]


def _area(loop: _Vector) -> float:
    return float(shapely.Polygon(loop).area)


def _in_base(
    plan: models.JigPlan, angle: float, point: models.Triple, direction: models.Triple
) -> tuple[_Vector, _Vector]:
    """A point and a direction of the carrier frame in the base frame."""
    matrix = assembly.carrier_to_base(plan, angle)
    return matrix[:3, :3] @ numpy.array(point) + matrix[:3, 3], matrix[:3, :3] @ numpy.array(direction)


def _is_cheek_screw(screw: models.Screw) -> bool:
    return screw.direction[2] != 0.0


def _cylinder(start: _Vector, direction: _Vector, length: float, diameter: float) -> solids.Solid:
    """A cylinder of ``ROUND_FACETS`` sides from ``start`` along ``direction``. Across the y axis its first corner points
    down, as in the exported holes, so that concentric and touching circles compare exactly."""
    first = numpy.array((0.0, 0.0, -1.0) if abs(direction[1]) > 0.5 else (0.0, 1.0, 0.0))
    second = numpy.cross(direction, first)
    matrix = numpy.column_stack([first, second, direction, start])
    cylinder = manifold3d.Manifold.cylinder(length, diameter / 2, diameter / 2, constants.ROUND_FACETS)
    return cylinder.transform(matrix)


def _check_path(
    plan: models.JigPlan,
    screw: models.Screw,
    angle: float,
    parts: dict[models.Part, solids.Solid],
    where: str,
    problems: list[str],
    worst: models.ProbeDeviations,
) -> None:
    """The shank beyond the seat, and the head and driver outward from it, meet nothing."""
    bearing, direction = _in_base(plan, angle, screw.bearing, screw.direction)
    reach = constants.SCREW_HEAD_HEIGHT + constants.BEVEL_JIG_DRIVER_LENGTH
    paths = {
        "shank": _cylinder(bearing, direction, constants.SCREW_LENGTH, constants.SCREW_DIAMETER),
        "head and driver": _cylinder(bearing - direction * reach, direction, reach, constants.SCREW_HEAD_DIAMETER),
    }
    for (what, probe), (part, solid) in itertools.product(paths.items(), parts.items()):
        overlap = solids.overlap_volume(probe, solid)
        worst.path = max(worst.path, overlap)
        if overlap > constants.BEVEL_JIG_PROBE_TOLERANCE_MM3:
            problems.append(f"{where}: the {what} meets the {part.value} ({overlap:.3f} mm3)")

    # A cheek screw touches the bottom of its hole: lowered a little, it overlaps the hole's floor by a known volume.
    if _is_cheek_screw(screw):
        lowered = bearing - numpy.array((0.0, 0.0, constants.BEVEL_JIG_CONTACT_PROBE))
        probe = _cylinder(lowered, direction, constants.SCREW_LENGTH, constants.SCREW_DIAMETER)
        error = abs(solids.overlap_volume(probe, parts[models.Part.BASE]) - _contact_volume(plan))
        worst.contact = max(worst.contact, error)
        if error > constants.BEVEL_JIG_PROBE_TOLERANCE_MM3:
            problems.append(f"{where}: the shank does not rest on the bottom of its hole ({error:.3f} mm3 off)")


def _contact_volume(plan: models.JigPlan) -> float:
    """What a cheek shank lowered by the contact probe shares with the floor around its hole, from the two polygons."""
    corners = [index * math.tau / constants.ROUND_FACETS - math.pi / 2 for index in range(constants.ROUND_FACETS)]

    def polygon(height: float, diameter: float) -> shapely.Polygon:
        return shapely.Polygon(
            [(diameter / 2 * math.cos(turn), height + diameter / 2 * math.sin(turn)) for turn in corners]
        )

    shank = polygon(-constants.BEVEL_JIG_CONTACT_PROBE, constants.SCREW_DIAMETER)
    hole = polygon(plan.hole_lift, constants.BEVEL_JIG_CLEARANCE_HOLE_DIAMETER)
    return float(shank.difference(hole).area) * constants.BEVEL_JIG_SCREW_FLOOR


def _check_floor(
    plan: models.JigPlan,
    screw: models.Screw,
    angle: float,
    grit: models.Grit,
    parts: dict[models.Part, solids.Solid],
    where: str,
    problems: list[str],
    worst: models.ProbeDeviations,
) -> None:
    """A thin ring under the head, round the clearance hole, is solid through the whole floor."""
    bearing, direction = _in_base(plan, angle, screw.bearing, screw.direction)
    part = models.Part.SPRING_BAR if screw.name.startswith("spring") else grit.part
    if _is_cheek_screw(screw):
        part = models.Part.BASE
        bearing = bearing + numpy.array((0.0, 0.0, plan.hole_lift))  # the hole is above the screw's axis
    start = bearing + direction * _RING_LAYER
    length = screw.floor - 2 * _RING_LAYER
    inner = constants.BEVEL_JIG_CLEARANCE_HOLE_DIAMETER + 2 * constants.BEVEL_JIG_PROBE_INSET
    outer = constants.SCREW_HEAD_DIAMETER - 2 * plan.hole_lift
    ring = solids.difference(_cylinder(start, direction, length, outer), _cylinder(start, direction, length, inner))
    missing = solids.volume(ring) - solids.overlap_volume(ring, parts[part])
    worst.floor = max(worst.floor, missing)
    if missing > constants.BEVEL_JIG_PROBE_TOLERANCE_MM3:
        problems.append(f"{where}: {missing:.3f} mm3 is missing under the head in the {part.value}")


def _insert_probe(plan: models.JigPlan, hole: models.InsertHole, angle: float) -> solids.Solid:
    """A cylinder a little thinner than the hole, over the insert's length and on past the mouth, in the base frame."""
    on_reference = hole.face == models.HoleFace.REFERENCE
    outward = (0.0, 1.0, 0.0) if on_reference else (0.0, 0.0, math.copysign(1.0, hole.y))
    bottom = (
        hole.u,
        hole.v - constants.INSERT_LENGTH * outward[1],
        hole.y - constants.INSERT_LENGTH * outward[2],
    )
    start, direction = _in_base(plan, angle, bottom, outward)
    diameter = hole.diameter - 2 * constants.BEVEL_JIG_PROBE_INSET
    return _cylinder(start, direction, constants.INSERT_LENGTH + _INSERT_OPENING, diameter)
