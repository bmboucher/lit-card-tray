"""The split of the body (with its rails) into printed pieces and its key joint, which the controller tray also uses
for its card bin."""

import math

from lit_card_tray import constants, models
from lit_card_tray.layout import floor, profile, rim


def regular_cut() -> models.SplitCut:
    """The cut of the regular tray: parallel to the sheets, midway between the front wall of the groove before
    ``SPLIT_DIVIDER_INDEX`` and the rear wall of the groove of that sheet, and vertical below the point where it meets the
    seat plane (165.593168, 7.840336)."""
    before = constants.SPLIT_DIVIDER_INDEX - 1
    point = profile.seat_point(before, (constants.DIVIDER_GROOVE_WIDTH + profile.perpendicular_pitch()) / 2)
    return models.SplitCut(x=point.x, z=point.z, lean=constants.LEAN_ANGLE)


def controller_cut() -> models.SplitCut:
    """The cut between the middle and the front piece of the controller tray (164.464102, vertical up to Z 10)."""
    return models.SplitCut(x=constants.CONTROLLER_SPLIT_X, z=constants.CONTROLLER_CARD_SEAT_Z, lean=constants.CONTROLLER_LEAN_ANGLE)


def split_x() -> float:
    """X of the cut of the regular tray at and below the height where it starts to lean (165.593168)."""
    return regular_cut().x


def cut_x(cut: models.SplitCut, row_z: float) -> float:
    """X of the face of a cut at height ``row_z``."""
    return cut.x - (max(row_z, cut.z) - cut.z) * math.tan(math.radians(cut.lean))


def key_shoulder_width() -> float:
    """Width across the wall of the flat part of the cut on each side of a key (0.6).

    The key is centred in the side wall, so the shoulder is what remains of the wall beside the base of the key:
    half of what remains of the wall thickness after the tip and the two flanks (each as wide as the key is deep).
    """
    return (constants.SIDE_WALL_THICKNESS - constants.JOINT_KEY_TIP_WIDTH - 2 * constants.JOINT_KEY_DEPTH) / 2


def split_boundary(piece: models.PieceId, row_z: float, cut: models.SplitCut | None = None) -> list[models.BoardPoint]:
    """Plan polyline (X, Y) of the cut of a body piece at height ``row_z``, from -Y to +Y, with a key in each side wall.

    Each wall contributes six points, from its outer face to its inner face: the shoulder, the flank, the tip, the flank
    and the shoulder (twelve points in all). The back piece's cut is moved JOINT_GAP toward -X; its keys (male) reach
    forward into the front piece. ``cut`` is that of the regular tray when not given.
    """
    base_x = cut_x(cut or regular_cut(), row_z)
    if piece == models.PieceId.BACK:
        base_x -= constants.JOINT_GAP
    return [*_wall_cut(base_x, -1.0), *reversed(_wall_cut(base_x, 1.0))]


def split_key_x_span(cut: models.SplitCut | None = None) -> models.Span:
    """X extent of the keys and the gap at and below the height where the cut starts to lean (the widest reach of the
    joint on the floor side). ``cut`` is that of the regular tray when not given."""
    base_x = (cut or regular_cut()).x
    return models.Span(start=base_x - constants.JOINT_GAP, end=base_x + constants.JOINT_KEY_DEPTH)


def cut_levels(underside_z: float, cut: models.SplitCut) -> list[float]:
    """Z levels of the cut regions that define the pieces split by ``cut``: far below the underside, where the cut starts
    to lean, the wall top and just above it."""
    return [underside_z - constants.CUT_REGION_MARGIN, cut.z, constants.WALL_TOP_Z, constants.WALL_TOP_Z + constants.CUTTER_EPSILON]


def back_region_outline(row_z: float, cut: models.SplitCut) -> list[models.BoardPoint]:
    """Plan outline, at height ``row_z``, of the region behind ``cut``: the back piece's side of it, ``JOINT_GAP`` behind
    the front piece's."""
    boundary = split_boundary(models.PieceId.BACK, row_z, cut)
    far_y = floor.half_width() + constants.CUT_REGION_MARGIN
    behind = constants.TRAY_START_X - constants.CUT_REGION_MARGIN
    return [
        models.BoardPoint(x=behind, y=-far_y),
        models.BoardPoint(x=boundary[0].x, y=-far_y),
        *boundary,
        models.BoardPoint(x=boundary[-1].x, y=far_y),
        models.BoardPoint(x=behind, y=far_y),
    ]


def front_region_outline(row_z: float, cut: models.SplitCut) -> list[models.BoardPoint]:
    """Plan outline, at height ``row_z``, of the region in front of ``cut``."""
    boundary = split_boundary(models.PieceId.FRONT, row_z, cut)
    far_y = floor.half_width() + constants.CUT_REGION_MARGIN
    beyond = constants.TRAY_END_X + constants.CUT_REGION_MARGIN
    return [
        models.BoardPoint(x=boundary[0].x, y=-far_y),
        models.BoardPoint(x=beyond, y=-far_y),
        models.BoardPoint(x=beyond, y=far_y),
        models.BoardPoint(x=boundary[-1].x, y=far_y),
        *reversed(boundary),
    ]


def body_piece_at_underside(row_x: float) -> models.PieceId:
    """Which body piece of the regular tray owns its underside at ``row_x`` (away from the keys)."""
    if row_x <= split_x() - constants.JOINT_GAP:
        return models.PieceId.BACK
    return models.PieceId.FRONT


def smallest_piece_distance(cut: models.SplitCut | None = None) -> float:
    """Smallest distance between the two body pieces, from the points of the cut (``split_boundary``).

    The back piece's cut is the front piece's moved ``JOINT_GAP`` toward -X, and above the height where the cut starts to
    lean both lean back. Across a segment of the cut with plan direction (dx, dy) the pieces are
    ``gap * |dy| / sqrt(dx^2 + dy^2 + (dy * tan(lean))^2)`` apart, which is less than the gap measured along X. A segment
    parallel to X is skipped: the pieces slide along it, so its end points decide. The smallest value is at the key
    flanks. ``cut`` is that of the regular tray when not given.
    """
    used = cut or regular_cut()
    back = split_boundary(models.PieceId.BACK, used.z, used)
    front = split_boundary(models.PieceId.FRONT, used.z, used)
    lean = math.tan(math.radians(used.lean))
    distances = [
        _distance_across_segment(plan_dx=end.x - start.x, plan_dy=end.y - start.y, gap_along_x=start.x - back_start.x, lean=lean)
        for start, end, back_start in zip(front, front[1:], back, strict=False)
        if end.y != start.y
    ]
    return min(distances)


def body_spans(cut: models.SplitCut) -> dict[models.PieceId, models.Span]:
    """Extent along X of the back and the front piece of a body split by ``cut``, keys and leaning face included."""
    return {
        models.PieceId.BACK: models.Span(start=constants.TRAY_START_X, end=cut.x - constants.JOINT_GAP + constants.JOINT_KEY_DEPTH),
        models.PieceId.FRONT: models.Span(start=cut_x(cut, constants.WALL_TOP_Z), end=constants.TRAY_END_X),
    }


def printed_pieces() -> list[models.PrintedPiece]:
    """The two printed pieces of the regular tray with their extents: the back and the front of the body."""
    z_span = models.Span(start=rim.rim_z_span().start, end=constants.WALL_TOP_Z)
    return [
        models.PrintedPiece(
            name=f"tray_{piece.value}_body",
            piece=piece,
            x_span=x_span,
            z_span=z_span,
            print_z_offset=rim.rim_z_span().start,
            slot_indices=_slots_of(piece),
        )
        for piece, x_span in body_spans(regular_cut()).items()
    ]


###### PRIVATE ######


def _slots_of(piece: models.PieceId) -> list[int]:
    if piece == models.PieceId.BACK:
        return list(range(constants.SPLIT_DIVIDER_INDEX))
    return list(range(constants.SPLIT_DIVIDER_INDEX, constants.SLOTS_PER_ROW))


def _wall_cut(base_x: float, side: float) -> list[models.BoardPoint]:
    """The cut through the side wall on the ``side`` (-1 or +1) of the centreline, from the outer face to the inner face."""
    shoulder = key_shoulder_width()
    depth = constants.JOINT_KEY_DEPTH
    outer = floor.half_width()
    inner = floor.inner_half_width()
    return [
        models.BoardPoint(x=base_x, y=side * outer),
        models.BoardPoint(x=base_x, y=side * (outer - shoulder)),
        models.BoardPoint(x=base_x + depth, y=side * (outer - shoulder - depth)),
        models.BoardPoint(x=base_x + depth, y=side * (inner + shoulder + depth)),
        models.BoardPoint(x=base_x, y=side * (inner + shoulder)),
        models.BoardPoint(x=base_x, y=side * inner),
    ]


def _distance_across_segment(plan_dx: float, plan_dy: float, gap_along_x: float, lean: float) -> float:
    """Distance between a leaning cut face with plan direction (``plan_dx``, ``plan_dy``) and the same face moved by
    ``gap_along_x`` along X: the gap times the X component of the face's unit normal. ``lean`` is the tangent of the lean."""
    return gap_along_x * abs(plan_dy) / math.hypot(plan_dx, plan_dy, plan_dy * lean)
