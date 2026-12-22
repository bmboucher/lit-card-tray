"""The openings of the tray that the chain connectors use: the two connector notches through the side walls and the two
solder reliefs through the compartment wall, measured on the meshes with rays.

The probe positions come from the layout; what the rays meet comes from the meshes, so a notch or relief that has
shrunk, been filled or moved fails the line.
"""

from lit_card_tray import constants, models
from lit_card_tray.layout import compartment, driver, floor
from lit_card_tray.mechanical import fit_assembly, fit_results, solids
from lit_card_tray.mechanical import models as mech_models

_RAY_START_X: float = -1.0
"""Row X at which the rays through the notches start: outside the tray's back plane, on the box wall side."""

_INSET: float = 0.05
"""Distance from the faces of a notch or relief at which it is probed."""

_HEIGHT_SAMPLES: int = 5
"""Number of heights at which a notch or relief is probed."""

_ALONG_SAMPLES: int = 5
"""Number of X positions along a notch, or Y positions across a relief, at which it is probed."""

_WALL_FRACTIONS: tuple[float, ...] = (0.1, 0.5, 0.9)
"""Positions across the thickness of a side wall (fractions of it) at which a notch is probed."""

_COMPARTMENT_MARGIN: float = 0.5
"""How far inside the compartment the rays through the side walls start."""

_RELIEF_MARGIN: float = 0.5
"""How far in front of the compartment wall the rays through the solder reliefs start."""

_HOLLOW_MARGIN: float = 1.0
"""How much farther than the back face of the compartment wall a ray into the hollow must run."""

_RELIEF_KINDS: tuple[models.ChainConnectorKind, ...] = (models.ChainConnectorKind.SOCKET, models.ChainConnectorKind.HEADER)
"""The connectors whose solder joints the reliefs hold, in the order the report names them."""


def measure(assembly: fit_assembly.Assembly) -> mech_models.Findings:
    """The connector notches and the solder reliefs."""
    body = assembly.whole_body()
    return mech_models.Findings(checks=[*notch_checks(body), *relief_checks(body)])


def notch_checks(body: solids.Solid) -> list[mech_models.CheckResult]:
    """Open to the back, flat bottom, 45 degree roof and through the wall, for both notches."""
    return [
        _open_to_the_back(body),
        _bottoms(body),
        _roofs(body),
        _through_the_wall(body),
    ]


def relief_checks(body: solids.Solid) -> list[mech_models.CheckResult]:
    """Each solder relief is open through the compartment wall over its whole section, and has its layout's top and bottom.

    Where a relief lies inside the width of the hollow, rays along X run free into the hollow; where it lies beside the
    hollow (a pocket in the compartment wall) they end at the back face of the wall.
    """
    reliefs = compartment.solder_reliefs()
    into_hollow: list[mech_models.Labelled] = []
    into_pocket: list[mech_models.Labelled] = []
    tops: list[mech_models.Labelled] = []
    bottoms: list[mech_models.Labelled] = []
    start_x = reliefs[0].x_span.start - _RELIEF_MARGIN
    for kind, relief in zip(_RELIEF_KINDS, _reliefs_by_kind(reliefs), strict=True):
        name = kind.value
        for position_y in _across(relief.y_span.start, relief.y_span.end):
            target = into_hollow if abs(position_y) <= floor.inner_half_width() else into_pocket
            for position_z in _across(relief.z_span.start, relief.z_span.end):
                distance = solids.first_distance(body, (start_x, position_y, position_z), solids.PLUS_X)
                label = f"{name} relief at Y {position_y:+.2f}, Z {position_z:.2f}"
                target.append(mech_models.Labelled(label=label, value=solids.distance_or_unbounded(distance)))
        middle = (relief.x_span.center, relief.y_span.center, relief.z_span.center)
        up = solids.first_distance(body, middle, solids.PLUS_Z)
        down = solids.first_distance(body, middle, solids.MINUS_Z)
        tops.append(mech_models.Labelled(label=f"{name} relief", value=relief.z_span.center + solids.distance_or_unbounded(up)))
        bottoms.append(mech_models.Labelled(label=f"{name} relief", value=relief.z_span.center - solids.distance_or_unbounded(down)))
    wall = reliefs[0].x_span.end - reliefs[0].x_span.start
    run = reliefs[0].x_span.end - start_x
    return [
        fit_results.smallest_at_least(
            f"solder reliefs inside the width of the hollow: free run along X from {_RELIEF_MARGIN} in front of the compartment "
            f"wall (the wall is {wall:.2f} thick; the run must be longer than the wall by {_HOLLOW_MARGIN})",
            into_hollow,
            run + _HOLLOW_MARGIN,
        ),
        _pocket_check(into_pocket, run),
        _levels("top", tops, [relief.z_span.end for relief in _reliefs_by_kind(reliefs)]),
        _levels("bottom", bottoms, [relief.z_span.start for relief in _reliefs_by_kind(reliefs)]),
    ]


###### PRIVATE ######


def _reliefs_by_kind(reliefs: list[models.Box]) -> list[models.Box]:
    """The reliefs in the order of ``_RELIEF_KINDS``: each on the side of the driver board its connector is on."""
    return [
        min(reliefs, key=lambda relief: abs(relief.y_span.center - driver.chain_body(kind).y_span.center))
        for kind in _RELIEF_KINDS
    ]


def _pocket_check(into_pocket: list[mech_models.Labelled], run: float) -> mech_models.CheckResult:
    """Rays in the strip of a relief beside the hollow end at the back face of the compartment wall."""
    if not into_pocket:
        return fit_results.check("solder reliefs beside the hollow (a pocket in the compartment wall)", True, "no relief lies beside the hollow")
    return fit_results.all_equal(
        "solder reliefs beside the hollow (a pocket in the compartment wall): free run along X ends at the back face of the wall",
        into_pocket,
        run,
        fit_results.ROUND_TOLERANCE_MM,
    )


def _levels(edge: str, found: list[mech_models.Labelled], expected: list[float]) -> mech_models.CheckResult:
    return fit_results.check(
        f"solder reliefs: {edge} Z of each against the layout",
        all(abs(item.value - wanted) <= fit_results.ROUND_TOLERANCE_MM for item, wanted in zip(found, expected, strict=True)),
        ", ".join(f"{item.label} {item.value:.3f} (expected {wanted:.3f})" for item, wanted in zip(found, expected, strict=True)),
    )


def _across(start: float, end: float) -> list[float]:
    """``_ALONG_SAMPLES`` positions from ``_INSET`` inside the start to ``_INSET`` inside the end of an interval."""
    last = _ALONG_SAMPLES - 1
    return [start + _INSET + index / last * (end - start - 2 * _INSET) for index in range(_ALONG_SAMPLES)]


def _wall_ys(sign: float) -> list[float]:
    """Row Y at several positions across the thickness of the side wall on one side."""
    inner = constants.DRIVER_COMPARTMENT_HALF_WIDTH
    outer = floor.half_width()
    return [sign * (inner + fraction * (outer - inner)) for fraction in _WALL_FRACTIONS]


def _open_to_the_back(body: solids.Solid) -> mech_models.CheckResult:
    """Rays along X from outside the back plane, at several heights between the notch bottom and its top at the end wall
    and at several positions across each side wall, first meet the body at the end of the notch."""
    bottom = constants.CHAIN_NOTCH_BOTTOM_Z + _INSET
    top = constants.CHAIN_NOTCH_TOP_Z - _INSET
    ends: list[mech_models.Labelled] = []
    for sign in (-1.0, 1.0):
        for position_y in _wall_ys(sign):
            for position_z in _across_heights(bottom, top):
                distance = solids.first_distance(body, (_RAY_START_X, position_y, position_z), solids.PLUS_X)
                value = _RAY_START_X + distance if distance is not None else solids.UNBOUNDED
                ends.append(mech_models.Labelled(label=f"Y {position_y:+.2f}, Z {position_z:.2f}", value=value))
    return fit_results.all_equal(
        "connector notches: open to the back over the whole height (X of the end wall met by rays along X from "
        f"X={_RAY_START_X}, at {_HEIGHT_SAMPLES} heights and {len(_WALL_FRACTIONS)} positions across each side wall)",
        ends,
        constants.CHAIN_NOTCH_END_X,
        fit_results.ROUND_TOLERANCE_MM,
    )


def _across_heights(low: float, high: float) -> list[float]:
    last = _HEIGHT_SAMPLES - 1
    return [low + index / last * (high - low) for index in range(_HEIGHT_SAMPLES)]


def _bottoms(body: solids.Solid) -> mech_models.CheckResult:
    start_z = constants.CHAIN_NOTCH_BOTTOM_Z + (constants.CHAIN_NOTCH_TOP_Z - constants.CHAIN_NOTCH_BOTTOM_Z) / 2
    bottoms: list[mech_models.Labelled] = []
    for sign in (-1.0, 1.0):
        for position_y in _wall_ys(sign):
            for position_x in _across(constants.TRAY_START_X, constants.CHAIN_NOTCH_END_X):
                distance = solids.first_distance(body, (position_x, position_y, start_z), solids.MINUS_Z)
                bottoms.append(
                    mech_models.Labelled(
                        label=f"X {position_x:.2f}, Y {position_y:+.2f}", value=start_z - solids.distance_or_unbounded(distance)
                    )
                )
    return fit_results.all_equal(
        "connector notches: flat bottom Z (rays down from the middle of the notch height)",
        bottoms,
        constants.CHAIN_NOTCH_BOTTOM_Z,
        fit_results.ROUND_TOLERANCE_MM,
    )


def _roofs(body: solids.Solid) -> mech_models.CheckResult:
    """The roof of each notch is at the layout's height over every probed X (rays up from just above the bottom): the
    difference between the measured and the layout's roof height is zero, so it is a 45 degree rise toward the back."""
    start_z = constants.CHAIN_NOTCH_BOTTOM_Z + _INSET
    differences: list[mech_models.Labelled] = []
    for sign in (-1.0, 1.0):
        for position_y in _wall_ys(sign):
            for position_x in _across(constants.TRAY_START_X, constants.CHAIN_NOTCH_END_X):
                distance = solids.first_distance(body, (position_x, position_y, start_z), solids.PLUS_Z)
                roof = start_z + solids.distance_or_unbounded(distance)
                differences.append(
                    mech_models.Labelled(
                        label=f"X {position_x:.2f}, Y {position_y:+.2f}",
                        value=roof - compartment.connector_notch_roof_z(position_x),
                    )
                )
    return fit_results.all_equal(
        "connector notches: roof against the layout's line (measured minus layout, rays up at several X)",
        differences,
        0.0,
        fit_results.ROUND_TOLERANCE_MM,
    )


def _through_the_wall(body: solids.Solid) -> mech_models.CheckResult:
    """Rays along Y from inside the compartment outward, over the section of the notch, meet nothing."""
    blocked: list[str] = []
    count = 0
    for sign in (-1.0, 1.0):
        start_y = sign * (constants.DRIVER_COMPARTMENT_HALF_WIDTH - _COMPARTMENT_MARGIN)
        for position_x in _across(constants.TRAY_START_X, constants.CHAIN_NOTCH_END_X):
            roof = compartment.connector_notch_roof_z(position_x)
            for position_z in _across(constants.CHAIN_NOTCH_BOTTOM_Z, roof):
                count += 1
                if solids.first_distance(body, (position_x, start_y, position_z), (0.0, sign, 0.0)) is not None:
                    blocked.append(f"X {position_x:.2f}, Y {start_y:+.2f}, Z {position_z:.2f}")
    return fit_results.check(
        "connector notches: open through the side wall over the whole section (rays along Y from inside the compartment)",
        not blocked,
        f"{len(blocked)} of {count} rays meet the body" + (f", first at {blocked[0]}" if blocked else ""),
    )
