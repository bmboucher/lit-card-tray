"""The split of the body (with its rails) and the light pipes into printed pieces, and the key joint of the body."""

import math

from lit_card_tray import constants, models
from lit_card_tray.layout import floor, profile, rim


def split_x() -> float:
    """X of the cut of the body at and below the card seat: the rear face of the split divider (164.464102)."""
    return profile.dividers()[constants.SPLIT_DIVIDER_INDEX].foot.start


def key_shoulder_width() -> float:
    """Width across the wall of the flat part of the cut on each side of a key (0.6).

    The key is centred in the side wall, so the shoulder is what remains of the wall beside the base of the key:
    half of what remains of the wall thickness after the tip and the two flanks (each as wide as the key is deep).
    """
    return (constants.SIDE_WALL_THICKNESS - constants.JOINT_KEY_TIP_WIDTH - 2 * constants.JOINT_KEY_DEPTH) / 2


def split_boundary(piece: models.PieceId, row_z: float) -> list[models.BoardPoint]:
    """Plan polyline (X, Y) of the cut of a body piece at height ``row_z``, from -Y to +Y, with a key in each side wall.

    Each wall contributes six points, from its outer face to its inner face: the shoulder, the flank, the tip, the flank
    and the shoulder (twelve points in all). Above the card seat the cut leans back like the dividers. The back piece's
    cut is moved JOINT_GAP toward -X; its keys (male) reach forward into the front piece.
    """
    base_x = split_x() - profile.lean_shift(max(row_z, constants.CARD_SEAT_Z))
    if piece == models.PieceId.BACK:
        base_x -= constants.JOINT_GAP
    return [*_wall_cut(base_x, -1.0), *reversed(_wall_cut(base_x, 1.0))]


def split_key_x_span() -> models.Span:
    """X extent of the keys and the gap at and below the card seat (the widest reach of the joint on the floor side)."""
    return models.Span(start=split_x() - constants.JOINT_GAP, end=split_x() + constants.JOINT_KEY_DEPTH)


def body_piece_at_underside(row_x: float) -> models.PieceId:
    """Which body piece owns the underside of the tray at ``row_x`` (away from the keys)."""
    if row_x <= split_x() - constants.JOINT_GAP:
        return models.PieceId.BACK
    return models.PieceId.FRONT


def smallest_piece_distance() -> float:
    """Smallest distance between the two body pieces, from the points of the cut (``split_boundary``).

    The back piece's cut is the front piece's moved ``JOINT_GAP`` toward -X, and above the card seat both lean back with
    the dividers. Across a segment of the cut with plan direction (dx, dy) the pieces are
    ``gap * |dy| / sqrt(dx^2 + dy^2 + (dy * tan(lean))^2)`` apart, which is less than the gap measured along X. A segment
    parallel to X is skipped: the pieces slide along it, so its end points decide. The smallest value is at the key flanks.
    """
    back = split_boundary(models.PieceId.BACK, constants.CARD_SEAT_Z)
    front = split_boundary(models.PieceId.FRONT, constants.CARD_SEAT_Z)
    distances = [
        _distance_across_segment(plan_dx=end.x - start.x, plan_dy=end.y - start.y, gap_along_x=start.x - back_start.x)
        for start, end, back_start in zip(front, front[1:], back, strict=False)
        if end.y != start.y
    ]
    return min(distances)


def printed_pieces() -> list[models.PrintedPiece]:
    """The four printed pieces with their extents: body and light pipes, each as a back and a front piece."""
    return [
        *_body_pieces(),
        *_light_pipe_pieces(),
    ]


###### PRIVATE ######


def _slots_of(piece: models.PieceId) -> list[int]:
    if piece == models.PieceId.BACK:
        return list(range(constants.SPLIT_DIVIDER_INDEX))
    return list(range(constants.SPLIT_DIVIDER_INDEX, constants.SLOTS_PER_ROW))


def _body_pieces() -> list[models.PrintedPiece]:
    z_span = models.Span(start=rim.rim_z_span().start, end=constants.WALL_TOP_Z)
    back_end = split_x() - constants.JOINT_GAP + constants.JOINT_KEY_DEPTH
    front_start = split_x() - profile.divider_top_shift()
    return [
        _piece("tray_back_body", models.PieceKind.BODY, models.PieceId.BACK, constants.TRAY_START_X, back_end, z_span),
        _piece("tray_front_body", models.PieceKind.BODY, models.PieceId.FRONT, front_start, constants.TRAY_END_X, z_span),
    ]


def _light_pipe_pieces() -> list[models.PrintedPiece]:
    z_span = models.Span(start=profile.rib_top_z(), end=profile.ramp_front_z())
    last_slot = constants.SLOTS_PER_ROW - 1
    split_slot = constants.SPLIT_DIVIDER_INDEX
    front_end = profile.slot_floor_start_x(last_slot) + profile.slot_floor_length()
    return [
        _piece(
            "tray_back_light_pipes",
            models.PieceKind.LIGHT_PIPES,
            models.PieceId.BACK,
            profile.slot_floor_start_x(0),
            split_x() - constants.JOINT_GAP,
            z_span,
        ),
        _piece(
            "tray_front_light_pipes",
            models.PieceKind.LIGHT_PIPES,
            models.PieceId.FRONT,
            profile.slot_floor_start_x(split_slot),
            front_end,
            z_span,
        ),
    ]


def _piece(
    name: str, kind: models.PieceKind, piece: models.PieceId, start: float, end: float, z_span: models.Span
) -> models.PrintedPiece:
    return models.PrintedPiece(
        name=name,
        kind=kind,
        piece=piece,
        x_span=models.Span(start=start, end=end),
        z_span=z_span,
        print_z_offset=rim.rim_z_span().start,
        slot_indices=_slots_of(piece),
    )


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


def _distance_across_segment(plan_dx: float, plan_dy: float, gap_along_x: float) -> float:
    """Distance between a leaning cut face with plan direction (``plan_dx``, ``plan_dy``) and the same face moved by
    ``gap_along_x`` along X: the gap times the X component of the face's unit normal."""
    lean = profile.lean_tan()
    return gap_along_x * abs(plan_dy) / math.hypot(plan_dx, plan_dy, plan_dy * lean)
