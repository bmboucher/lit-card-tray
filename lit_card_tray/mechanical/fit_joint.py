"""Checks on the glued joint between the two body pieces, over the whole height of the tray including the rails."""

from lit_card_tray import constants, models
from lit_card_tray.layout import floor, joints, rim
from lit_card_tray.mechanical import fit_assembly, fit_results, solids
from lit_card_tray.mechanical import models as mech_models

_STRIP_HALF_WIDTH: float = 10.0
"""Half width of the centre strip used to find the gap on the flat part of the body cut."""

_FLAT_CUT_HEIGHTS: tuple[float, float] = (5.5, 8.5)
"""Row Z range in which the body cut is a plane across the whole width (inside the ribs, below the card seat)."""

_CUT_PROBE: float = 1.0
"""Distance either side of the cut, along X, that is searched for the two faces."""

_MOVE_MARGIN: float = 0.05
"""How far inside or beyond the joint gap the moved piece is tried."""

_RAIL_INSET: float = 0.5
"""How far inside the rail's height (above its foot, below the floor underside) the gap in the rails is probed."""


def measure(assembly: fit_assembly.Assembly) -> mech_models.Findings:
    """The joint between the body pieces: on the floor, in the side rails, and the keys."""
    return _body_joint(assembly)


def keys_engage(back: solids.Solid, front: solids.Solid) -> mech_models.CheckResult:
    """The keys, not the flat faces, hold the pieces in line across the tray: the front piece moved sideways (along Y) by
    less than the flank clearance does not touch the back piece, and moved by more it does, to either side."""
    free = constants.JOINT_GAP - _MOVE_MARGIN
    held = constants.JOINT_GAP + _MOVE_MARGIN
    inside = [solids.overlap_volume(back, front.translate((0.0, sign * free, 0.0))) for sign in (-1.0, 1.0)]
    beyond = [solids.overlap_volume(back, front.translate((0.0, sign * held, 0.0))) for sign in (-1.0, 1.0)]
    return fit_results.check(
        "body pieces: the keys engage (sideways move of the front piece)",
        max(inside) <= constants.INTERFERENCE_TOLERANCE_MM3 and min(beyond) > constants.INTERFERENCE_TOLERANCE_MM3,
        f"front piece moved sideways by {free:.2f} (flank clearance {constants.JOINT_GAP}) overlaps {max(inside):.6f} mm^3 "
        f"(expected 0); moved by {held:.2f} it overlaps {min(beyond):.3f} mm^3 at the least, over both directions (expected more than 0)",
    )


###### PRIVATE ######

#### Body pieces ####


def _body_joint(assembly: fit_assembly.Assembly) -> mech_models.Findings:
    back = assembly.body(models.PieceId.BACK)
    front = assembly.body(models.PieceId.FRONT)
    cut = joints.split_x()
    strip = solids.clip(
        solids.union([back, front]),
        x_range=(cut - _CUT_PROBE, cut + _CUT_PROBE),
        y_range=(-_STRIP_HALF_WIDTH, _STRIP_HALF_WIDTH),
        z_range=_FLAT_CUT_HEIGHTS,
    )
    ordered = solids.pieces_by_x(strip)
    gap = solids.bounds(ordered[1]).low[0] - solids.bounds(ordered[0]).high[0] if len(ordered) == 2 else float("nan")
    inside = solids.overlap_volume(back, front.translate((-(constants.JOINT_GAP - _MOVE_MARGIN), 0.0, 0.0)))
    beyond = solids.overlap_volume(back, front.translate((-(constants.JOINT_GAP + _MOVE_MARGIN), 0.0, 0.0)))
    reach = solids.bounds(back).high[0] - solids.bounds(solids.clip(front, z_range=_FLAT_CUT_HEIGHTS, y_range=(-_STRIP_HALF_WIDTH, _STRIP_HALF_WIDTH))).low[0]
    checks = [
        fit_results.equals("body pieces: gap along X on the cut", gap, constants.JOINT_GAP),
        fit_results.all_equal("body pieces: gap along X on the cut in the two side rails", _rail_gaps(back, front), constants.JOINT_GAP),
        fit_results.check(
            "body pieces: moved along X by more than the gap they overlap",
            inside <= constants.INTERFERENCE_TOLERANCE_MM3 and beyond > constants.INTERFERENCE_TOLERANCE_MM3,
            f"front piece moved {constants.JOINT_GAP - _MOVE_MARGIN:.2f} toward the back overlaps {inside:.6f} mm^3 (expected 0); "
            f"moved {constants.JOINT_GAP + _MOVE_MARGIN:.2f} it overlaps {beyond:.3f} mm^3 (expected more than 0)",
        ),
        keys_engage(back, front),
        fit_results.equals(
            "body pieces: the key of the back piece reaches past the cut of the front piece",
            reach,
            constants.JOINT_KEY_DEPTH - constants.JOINT_GAP,
        ),
        fit_results.equals(
            "body pieces: smallest distance between them",
            solids.min_gap(back, front),
            joints.smallest_piece_distance(),
            fit_results.ROUND_TOLERANCE_MM,
        ),
    ]
    return mech_models.Findings(checks=checks)


def _rail_gaps(back: solids.Solid, front: solids.Solid) -> list[mech_models.Labelled]:
    """The gap along X between the pieces in each side rail, probed on the flat shoulder of the cut at the rail's mid height."""
    outer = floor.half_width()
    shoulder = joints.key_shoulder_width()
    cut = joints.split_x()
    rail_z = (rim.rim_z_span().start + _RAIL_INSET, rim.rim_z_span().end - _RAIL_INSET)
    result: list[mech_models.Labelled] = []
    for label, y_range in (("+Y rail", (outer - shoulder, outer)), ("-Y rail", (-outer, -outer + shoulder))):
        strip = solids.clip(
            solids.union([back, front]), x_range=(cut - _CUT_PROBE, cut + _CUT_PROBE), y_range=y_range, z_range=rail_z
        )
        ordered = solids.pieces_by_x(strip)
        gap = solids.bounds(ordered[1]).low[0] - solids.bounds(ordered[0]).high[0] if len(ordered) == 2 else float("nan")
        result.append(mech_models.Labelled(label=label, value=gap))
    return result
