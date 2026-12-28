"""
Fit checks of the lower screw joint of the back and the middle piece of the controller tray: the two screws from below
through the pads of the middle piece into the inserts in the lugs of the back piece, the plastic round them and the
straight ways of the insert iron and the screwdriver.
"""

from lit_card_tray import constants
from lit_card_tray.layout import controller_joint
from lit_card_tray.mechanical import controller_parts, fit_assembly, fit_results, fit_sweeps, solids
from lit_card_tray.mechanical import models as mech_models

_INSERT_TOOL_DIAMETER: float = 5.0
_SCREWDRIVER_DIAMETER: float = 4.0
_TOOL_REACH: float = 30.0
"""How far below the box floor a tool comes from."""

_HEAD_PROBE_OFFSET: float = 1.5
"""Distance from a screw axis, along Y, at which the pad under its head is probed."""

_LUG_PROBE_OFFSET: float = 2.0
"""Distance from a screw axis, along Y, at which the underside of its lug is probed."""

_MIN_ENGAGEMENT: float = 2.0
_MIN_HEAD_ABOVE_FLOOR: float = 0.1
_MIN_UNDER_HEAD: float = 1.2
_MIN_LUG_WALL: float = 1.2
_MIN_BEYOND_HOLE: float = 0.6


def measure(model: fit_assembly.Assembly) -> mech_models.Findings:
    """Every check of the lower screws, their inserts, the lugs and pads round them and the tools that reach them."""
    checks = [
        *_overlaps(model),
        *_seats(model),
        *_walls(model),
        *_iron_paths(model),
    ]
    return mech_models.Findings(checks=checks) + _screwdriver_sweeps(model)


###### PRIVATE ######


def _back(model: fit_assembly.Assembly) -> solids.Solid:
    return model.solid(controller_parts.PART_BACK_BODY)


def _middle(model: fit_assembly.Assembly) -> solids.Solid:
    return model.solid(controller_parts.PART_MIDDLE_BODY)


def _axes() -> list[tuple[float, float]]:
    """(X, Y) of the axes of the two lower screws, +Y first."""
    return [(hole.x_span.start, hole.y_span.start) for hole in controller_joint.lower_insert_holes()]


def _overlaps(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    screws = model.solid(controller_parts.PART_LOWER_JOINT_SCREWS)
    others = {
        "the back piece": _back(model),
        "the middle piece": _middle(model),
        "the PowerBoost": model.union(list(controller_parts.POWERBOOST_NAMES)),
        "the battery": model.solid(controller_parts.PART_BATTERY),
        "the battery lead": model.solid(controller_parts.PART_BATTERY_LEAD),
    }
    return [
        fit_results.zero_volume(f"lower joint screws do not overlap {label}", solids.overlap_volume(screws, other))
        for label, other in others.items()
    ]


def _seats(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    """The inserts are flush in the lugs, the screw heads sit in their recesses above the box floor and the screws reach
    into the inserts."""
    screws = model.pieces_of(controller_parts.PART_LOWER_JOINT_SCREWS)
    inserts = model.pieces_of(controller_parts.PART_LOWER_JOINT_INSERTS)
    screws = sorted(screws, key=lambda item: -solids.center(item)[1])
    inserts = sorted(inserts, key=lambda item: -solids.center(item)[1])
    undersides: list[mech_models.Expected] = []
    seats: list[mech_models.Expected] = []
    engagements: list[mech_models.Labelled] = []
    under: list[mech_models.Labelled] = []
    start_z = constants.BOX_FLOOR_Z - _TOOL_REACH
    for index, ((axis_x, axis_y), screw, insert) in enumerate(zip(_axes(), screws, inserts, strict=True)):
        label = f"screw {index + 1}"
        lug = solids.ray_distances(_back(model), (axis_x, axis_y + _LUG_PROBE_OFFSET, start_z), solids.PLUS_Z)
        undersides.append(
            mech_models.Expected(label=label, measured=solids.bounds(insert).low[2], expected=start_z + lug[0])
        )
        pad = solids.ray_distances(_middle(model), (axis_x, axis_y + _HEAD_PROBE_OFFSET, start_z), solids.PLUS_Z)
        head_top = _head_top(screw)
        seats.append(mech_models.Expected(label=label, measured=head_top, expected=start_z + pad[0]))
        under.append(mech_models.Labelled(label=label, value=pad[1] - pad[0] if len(pad) > 1 else 0.0))
        extent, held = solids.bounds(screw), solids.bounds(insert)
        engagements.append(mech_models.Labelled(label=label, value=min(extent.high[2], held.high[2]) - held.low[2]))
    lowest = solids.bounds(model.solid(controller_parts.PART_LOWER_JOINT_SCREWS)).low[2]
    inserted = solids.overlap_volume(model.solid(controller_parts.PART_LOWER_JOINT_INSERTS), _back(model))
    return [
        fit_results.zero_volume("lower joint inserts are in the holes of the lugs of the back piece", inserted),
        fit_results.all_match("lower joint inserts are in the lugs of the back piece, flush with their underside", undersides),
        fit_results.all_match("lower joint screws: head on the ceiling of its recess", seats),
        fit_results.at_least(
            "lower joint screws: head above the box floor", lowest - constants.BOX_FLOOR_Z, _MIN_HEAD_ABOVE_FLOOR
        ),
        fit_results.smallest_at_least("lower joint screws: length in their inserts", engagements, _MIN_ENGAGEMENT),
        fit_results.smallest_at_least("pad under each lower joint screw head", under, _MIN_UNDER_HEAD),
    ]


def _head_top(screw: solids.Solid) -> float:
    """Z of the underside of the head of a screw where it bears: the top of what is wider than the shaft."""
    axis_x, axis_y, _ = solids.center(screw)
    shaft = solids.cylinder(
        2, (-_TOOL_REACH, _TOOL_REACH), (axis_x, axis_y), constants.SCREW_DIAMETER + solids.CONTACT_PROBE
    )
    return solids.bounds(solids.difference(screw, shaft)).high[2]


def _walls(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    """Plastic round each insert hole of the lower joint and beyond its end."""
    back = _back(model)
    around: list[mech_models.Labelled] = []
    beyond: list[mech_models.Labelled] = []
    for index, hole in enumerate(controller_joint.lower_insert_holes()):
        axis_x, axis_y, middle_z = hole.x_span.start, hole.y_span.start, hole.z_span.center
        for label, direction in (("+X", solids.PLUS_X), ("-X", solids.MINUS_X), ("+Y", solids.PLUS_Y), ("-Y", solids.MINUS_Y)):
            hits = solids.ray_distances(back, (axis_x, axis_y, middle_z), direction)
            wall = hits[1] - hits[0] if len(hits) > 1 else 0.0
            around.append(mech_models.Labelled(label=f"hole {index + 1} {label}", value=wall))
        start = (axis_x + hole.radius - solids.CONTACT_PROBE, axis_y, middle_z)
        hits = solids.ray_distances(back, start, solids.PLUS_Z)
        over = hits[1] - hits[0] if len(hits) > 1 else 0.0
        beyond.append(mech_models.Labelled(label=f"hole {index + 1}", value=over))
    return [
        fit_results.smallest_at_least("walls of the lugs round the insert holes of the lower joint", around, _MIN_LUG_WALL),
        fit_results.smallest_at_least("lug beyond the end of each insert hole of the lower joint", beyond, _MIN_BEYOND_HOLE),
    ]


def _iron_paths(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    """The insert iron reaches each lower insert straight from below, with the back piece alone."""
    checks: list[mech_models.CheckResult] = []
    for index, hole in enumerate(controller_joint.lower_insert_holes()):
        path = solids.cylinder(
            2, (-_TOOL_REACH, hole.z_span.start - solids.CONTACT_PROBE), (hole.x_span.start, hole.y_span.start),
            _INSERT_TOOL_DIAMETER,
        )
        checks.append(
            fit_results.zero_volume(
                f"{_INSERT_TOOL_DIAMETER:g} mm iron reaches lower joint insert {index + 1} from below",
                solids.overlap_volume(path, _back(model)),
            )
        )
    return checks


def _screwdriver_sweeps(model: fit_assembly.Assembly) -> mech_models.Findings:
    obstacles = {"the back piece": _back(model), "the middle piece": _middle(model)}
    result = mech_models.Findings()
    for index, head in enumerate(controller_joint.lower_screw_heads()):
        path = solids.cylinder(
            2, (-_TOOL_REACH, head.z_span.start - solids.CONTACT_PROBE), (head.x_span.start, head.y_span.start),
            _SCREWDRIVER_DIAMETER,
        )
        result = result + fit_sweeps.sweep_check(
            f"screwdriver reaches lower joint screw {index + 1} from below", path, obstacles
        )
    return result
