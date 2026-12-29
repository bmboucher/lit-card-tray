# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false
# (shapely and trimesh ship incomplete type information; this file only calls them)
"""
Check of the angles engraved on the cheeks, measured on the exported base: the numbers, seen from outside, against their
references; the leader lines that join each to its hole; the depth of the engraving; and the margins. Where each number
is expected is the plan's label list.
"""

import itertools
import math

import numpy
import shapely
import shapely.affinity
import trimesh

from lit_card_tray import constants
from lit_card_tray.bevel_jig import assembly, hole_checks, models, reference

_PLANE_TOLERANCE: float = 0.001
"""Distance from a plane within which a face of the base belongs to it."""

_FACING: float = 0.999
"""Component of a unit normal along y above which a face of a cheek counts as parallel to its sides."""

_JOIN: float = 0.001
"""Growth that joins the triangles of one engraved piece."""

_AT_RECESS: float = 0.1
"""Distance within which an engraved piece counts as ending on the recess, which makes it a leader."""


def check_angle_labels(
    plan: models.JigPlan, meshes: dict[models.Part, trimesh.Trimesh], shapes: reference.Shapes
) -> models.CheckResult:
    """On both cheeks every number reads as its reference from outside and is joined by its own line to its own hole,
    and everything keeps its depth and margins."""
    base = assembly.placed(plan, models.Part.BASE, meshes[models.Part.BASE], constants.BEVEL_JIG_MIDDLE_ANGLE)
    problems: list[str] = []
    measures: list[models.EngravingMeasure] = []
    depths: list[tuple[float, float]] = []
    for side, name in ((1.0, "+y"), (-1.0, "-y")):
        holes = hole_checks.measure_cheek(plan, base, side)
        depth = engraving_depth(base, side)
        if holes is None or depth is None:
            problems.append(f"the {name} cheek's holes or engraving could not be measured")
            continue
        thickness = _thickness(base, side)
        depths.append((depth, thickness - depth))
        if abs(depth - constants.BEVEL_JIG_TEXT_DEPTH) > constants.BEVEL_JIG_ENGRAVING_DEPTH_TOLERANCE:
            problems.append(
                f"{name} cheek: the engraving is not at the planned depth: {depth:.3f} instead of "
                f"{constants.BEVEL_JIG_TEXT_DEPTH:g}"
            )
        found = measure_engraving(plan, base, side, holes, depth, shapes)
        if isinstance(found, str):
            problems.append(f"{name} cheek: {found}")
            continue
        measures.append(found)
        problems += [f"{name} cheek: {problem}" for problem in [*found.wrong, *_margin_problems(found)]]
    return models.CheckResult(name="18 engraved angles", problems=problems, detail=_detail(measures, depths))


def engraving_depth(base: trimesh.Trimesh, side: float) -> float | None:
    """Depth of the engraving below the outer face of one cheek: of the faces parallel to the sides that lie less than
    half way into the cheek, the level with the most area. None if there is no such face."""
    outer = float((side * base.vertices[:, 1]).max())
    levels = _levels(base, side, 1.0)
    shallow = {
        level: area for level, area in levels.items()
        if _PLANE_TOLERANCE < outer - level < constants.BEVEL_JIG_CHEEK_THICKNESS / 2
    }
    return outer - max(shallow, key=lambda level: shallow[level]) if shallow else None


def measure_engraving(
    plan: models.JigPlan,
    base: trimesh.Trimesh,
    side: float,
    holes: models.CheekHoles,
    depth: float,
    shapes: reference.Shapes,
) -> models.EngravingMeasure | str:
    """The numbers and leaders of one cheek of the base in the base frame, or what keeps them from being told apart."""
    recess = shapely.Polygon(holes.recess)
    pieces = _engraved_pieces(base, side, depth)
    leaders = [piece for piece in pieces if piece.distance(recess) < _AT_RECESS]
    digits = [piece for piece in pieces if piece.distance(recess) >= _AT_RECESS]
    wanted = sum(len(f"{angle:g}") for angle in plan.angles)
    if len(leaders) != len(plan.angles) or len(digits) != wanted:
        return (
            f"{len(leaders)} separate leaders and {len(digits)} separate digits instead of {len(plan.angles)} and "
            f"{wanted}: leaders cross or run into a number"
        )

    # Each digit belongs to the number whose listed place is nearest; its shape is then compared with the reference.
    places = {label.angle: label.number for label in plan.angle_labels}
    groups: dict[float, list[shapely.Polygon]] = {angle: [] for angle in places}
    for digit in digits:
        groups[min(places, key=lambda angle: digit.centroid.distance(shapely.Point(places[angle])))].append(digit)
    if any(len(found) != len(f"{angle:g}") for angle, found in groups.items()):
        return "the digits are not two at each number's place"
    numbers = {angle: shapely.union_all(found) for angle, found in groups.items()}
    return _measure(plan, holes, numbers, leaders, digits, _mismatches(side, numbers, shapes))


###### PRIVATE ######


def _levels(base: trimesh.Trimesh, side: float, facing: float) -> dict[float, float]:
    """The area of the faces parallel to the sides of one cheek at each distance from the centre plane, for faces that
    look outward (``facing`` 1) or inward (-1)."""
    chosen = (side * facing * base.face_normals[:, 1] > _FACING) & (side * base.triangles[:, :, 1].mean(axis=1) > 0)
    levels: dict[float, float] = {}
    for level, area in zip(side * base.triangles[chosen, 0, 1], base.area_faces[chosen], strict=True):
        key = round(float(level), 3)
        levels[key] = levels.get(key, 0.0) + float(area)
    return levels


def _thickness(base: trimesh.Trimesh, side: float) -> float:
    """Distance from the outer face of one cheek to its inner face, the largest inward face."""
    inward = _levels(base, side, -1.0)
    return float((side * base.vertices[:, 1]).max()) - max(inward, key=lambda level: inward[level])


def _engraved_pieces(base: trimesh.Trimesh, side: float, depth: float) -> list[shapely.Polygon]:
    """The separate areas, (x, z), of the faces at the bottom of the engraving of one cheek."""
    bottom_y = side * (float((side * base.vertices[:, 1]).max()) - depth)
    triangles = base.triangles[numpy.all(numpy.abs(base.triangles[:, :, 1] - bottom_y) < _PLANE_TOLERANCE, axis=1)]
    shapes = [shapely.Polygon(triangle[:, [0, 2]]).buffer(_JOIN, join_style="mitre") for triangle in triangles]
    joined = shapely.union_all(shapes)
    parts = shapely.get_parts(joined)
    return [part for part in parts if isinstance(part, shapely.Polygon)]


def _mismatches(side: float, numbers: dict[float, reference.Shape], shapes: reference.Shapes) -> dict[float, float]:
    """How far each number, seen from outside its cheek, differs from its reference."""
    # From outside the +y cheek, x runs to the left; from outside the -y cheek, to the right.
    return {
        angle: reference.mismatch(shapely.affinity.scale(shape, -side, 1.0, origin=(0.0, 0.0)), shapes[f"{angle:g}"])
        for angle, shape in numbers.items()
    }


def _leader_width(leader: shapely.Polygon) -> float:
    """Width of a straight leader: the length of the section across its middle."""
    corners = shapely.get_coordinates(leader.minimum_rotated_rectangle)
    edges = [corners[1] - corners[0], corners[2] - corners[1]]
    long_edge = max(edges, key=lambda edge: float(numpy.linalg.norm(edge)))
    along = long_edge / numpy.linalg.norm(long_edge)
    across = numpy.array([-along[1], along[0]])
    middle = numpy.array(leader.centroid.coords[0])
    section = shapely.LineString([middle - across * leader.length, middle + across * leader.length])
    return float(leader.intersection(section).length)


def _start_cap(leader: shapely.Polygon, recess: shapely.Polygon) -> tuple[shapely.Point, float]:
    """Centre and radius of the rounded end at which a leader starts: the end of its long axis away from the recess."""
    corners = shapely.get_coordinates(leader.minimum_rotated_rectangle)
    edges = sorted((corners[1] - corners[0], corners[2] - corners[1]), key=lambda edge: float(numpy.linalg.norm(edge)))
    short, length = (float(numpy.linalg.norm(edge)) for edge in edges)
    middle = corners[:4].mean(axis=0)
    offset = edges[1] / length * (length - short) / 2
    ends = (shapely.Point(middle + offset), shapely.Point(middle - offset))
    return max(ends, key=recess.distance), short / 2


def _follow_leaders(
    leaders: list[shapely.Polygon],
    recess: shapely.Polygon,
    centers: dict[float, models.PlanePoint],
    numbers: dict[float, reference.Shape],
) -> tuple[dict[float, shapely.Polygon], list[str], list[float], list[float]]:
    """The leader of each hole, what is joined wrongly, and for each leader the gap from its start to the number of its
    hole and by how much that number is nearer than any other."""
    owners: dict[float, shapely.Polygon] = {}
    wrong: list[str] = []
    reaches: list[float] = []
    nearer: list[float] = []
    for leader in leaders:
        # A leader reaches the hole nearest its end on the recess, and must start at that hole's number.
        start, radius = _start_cap(leader, recess)
        end = min((shapely.Point(corner) for corner in shapely.get_coordinates(leader)), key=recess.distance)
        hole = min(centers, key=lambda candidate: end.distance(shapely.Point(centers[candidate])))
        # The gap between the rounded end of the line and the nearest engraved line of each number.
        away = {angle: float(shape.distance(start)) - radius for angle, shape in numbers.items()}
        closest = min(away, key=lambda angle: away[angle])
        if closest != hole:
            wrong.append(f"{closest:g} is joined to the hole of {hole:g}")
        reaches.append(away[hole])
        nearer.append(min(value for angle, value in away.items() if angle != hole) - away[hole])
        owners[hole] = leader
    if len(owners) != len(leaders):
        wrong.append("two leaders reach one hole")
    return owners, wrong, reaches, nearer


def _measure(
    plan: models.JigPlan,
    holes: models.CheekHoles,
    numbers: dict[float, reference.Shape],
    leaders: list[shapely.Polygon],
    digits: list[shapely.Polygon],
    mismatches: dict[float, float],
) -> models.EngravingMeasure:
    recess, outline = shapely.Polygon(holes.recess), shapely.Polygon(holes.outline)
    centers = dict(zip(plan.angles, holes.index, strict=True))
    wrong = [
        f"the number at the place of {angle:g} does not read as {angle:g} from outside: {value:.3f} of its area differs"
        for angle, value in mismatches.items() if value > constants.BEVEL_JIG_SHAPE_MISMATCH_LIMIT
    ]

    owners, problems, reaches, nearer = _follow_leaders(leaders, recess, centers, numbers)

    radius = constants.BEVEL_JIG_COUNTERBORE_DIAMETER / 2
    discs = {angle: shapely.Point(center).buffer(radius) for angle, center in centers.items()}
    engraved = [*digits, *leaders]
    widths = [_leader_width(leader) for leader in leaders]
    return models.EngravingMeasure(
        wrong=[*wrong, *problems],
        mismatch=max(mismatches.values()),
        narrowest_leader=min(widths),
        widest_leader=max(widths),
        nearer=min(nearer),
        digit_height=min(digit.bounds[3] - digit.bounds[1] for digit in digits),
        outline=min(float(outline.exterior.distance(shape)) for shape in engraved),
        belly=min(shape.bounds[1] for shape in engraved) - plan.base.strip.vertical[0],
        between_numbers=min(
            float(first.distance(second)) for first, second in itertools.combinations(numbers.values(), 2)
        ),
        between_leaders=min(float(first.distance(second)) for first, second in itertools.combinations(leaders, 2)),
        leader_to_number=min(
            float(leader.distance(numbers[other]))
            for angle, leader in owners.items() for other in numbers if other != angle
        ),
        leader_to_hole=min(
            float(leader.distance(discs[other]))
            for angle, leader in owners.items() for other in discs if other != angle
        ),
        number_to_recess=min(float(recess.distance(shape)) for shape in numbers.values()),
        reach=max(reaches, default=math.inf),
    )


def _margin_problems(found: models.EngravingMeasure) -> list[str]:
    at_least = (
        ("digit height", found.digit_height, constants.BEVEL_JIG_DIGIT_HEIGHT),
        ("margin to the cheek outline", found.outline, constants.BEVEL_JIG_LABEL_OUTLINE_MARGIN),
        ("margin to the belly", found.belly, constants.BEVEL_JIG_LABEL_OUTLINE_MARGIN),
        ("gap between numbers", found.between_numbers, constants.BEVEL_JIG_NUMBER_GAP),
        ("gap between leaders", found.between_leaders, constants.BEVEL_JIG_LEADER_CLEARANCE),
        ("gap from a leader to another number", found.leader_to_number, constants.BEVEL_JIG_LEADER_CLEARANCE),
        ("gap from a leader to another hole", found.leader_to_hole, constants.BEVEL_JIG_LEADER_CLEARANCE),
        ("gap from a number to the recess", found.number_to_recess, constants.BEVEL_JIG_LEADER_CLEARANCE),
    )
    problems = [f"{what} only {value:.2f} (needs {limit:g})" for what, value, limit in at_least if value < limit]
    if found.reach > constants.BEVEL_JIG_LEADER_REACH:
        problems.append(f"a leader starts {found.reach:.2f} from its number")
    if found.nearer <= 0.0:
        problems.append("a leader starts no nearer to its own number than to another")
    width, tolerance = constants.BEVEL_JIG_LEADER_WIDTH, constants.BEVEL_JIG_LEADER_WIDTH_TOLERANCE
    if found.narrowest_leader < width - tolerance or found.widest_leader > width + tolerance:
        problems.append(f"leaders {found.narrowest_leader:.2f} to {found.widest_leader:.2f} wide (needs {width:g})")
    return problems


def _detail(measures: list[models.EngravingMeasure], depths: list[tuple[float, float]]) -> str:
    if not measures:
        return "no cheek could be measured"
    clearance = constants.BEVEL_JIG_LEADER_CLEARANCE

    def smallest(field: str) -> float:
        return min(float(getattr(found, field)) for found in measures)

    return (
        "both cheeks: each number, seen from outside, compared with a plain reference of it, largest differing area "
        f"{max(found.mismatch for found in measures):.4f} of the reference (at most "
        f"{constants.BEVEL_JIG_SHAPE_MISMATCH_LIMIT:g}), and joined to its own hole; leaders "
        f"{smallest('narrowest_leader'):.2f} to {max(found.widest_leader for found in measures):.2f} wide "
        f"({constants.BEVEL_JIG_LEADER_WIDTH:g} +/-{constants.BEVEL_JIG_LEADER_WIDTH_TOLERANCE:g}); smallest digit "
        f"height {smallest('digit_height'):.2f} (at least {constants.BEVEL_JIG_DIGIT_HEIGHT:g}), to the outline "
        f"{smallest('outline'):.2f} and above the belly {smallest('belly'):.2f} (at least "
        f"{constants.BEVEL_JIG_LABEL_OUTLINE_MARGIN:g}), between numbers {smallest('between_numbers'):.2f} (at least "
        f"{constants.BEVEL_JIG_NUMBER_GAP:g}), between leaders {smallest('between_leaders'):.2f}, leader to another "
        f"number {smallest('leader_to_number'):.2f}, to another hole {smallest('leader_to_hole'):.2f} and number to "
        f"the recess {smallest('number_to_recess'):.2f} (at least {clearance:g}); leader start to the nearest line of "
        f"its number at most {max(found.reach for found in measures):.2f} "
        f"(limit {constants.BEVEL_JIG_LEADER_REACH:g}), nearer to it than to any other number by at least "
        f"{smallest('nearer'):.2f}; engraved {max(depth for depth, _ in depths):.3f} deep, "
        f"{min(left for _, left in depths):.3f} of cheek left (measured)"
    )
