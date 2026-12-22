# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false
# (matplotlib, pyvista and shapely ship incomplete type information; this file only calls them)
"""Longitudinal section of the whole row at Y = 0 in two stacked strips, with its main dimensions."""

import pathlib

import matplotlib.axes
import matplotlib.pyplot as pyplot

from lit_card_tray import constants, models
from lit_card_tray.layout import cards
from lit_card_tray.layout import compartment as compartment_module
from lit_card_tray.layout import floor, frames, profile, rim, wiring
from lit_card_tray.mechanical import mesh_models, parts, section_draw, section_labels, section_slicing, style
from lit_card_tray.mechanical import models as mech_models

_PLANE = mech_models.SectionPlane.XZ
_STRIP_BACK: tuple[float, float] = (-32.0, 150.0)
_STRIP_FRONT: tuple[float, float] = (122.0, 304.0)
_Z_RANGE: tuple[float, float] = (-31.0, 125.0)
_FIGURE_SIZE: tuple[float, float] = (16.0, 25.0)
_PLOT_MARGINS: tuple[float, float, float, float] = (0.04, 0.99, 0.975, 0.03)
"""Left, right, top and bottom of the plot area as fractions of the figure."""
_PLOT_SPACE: float = 0.06
_TEXT_LIFT: float = 0.5
"""Distance between a dimension arrow and its text."""
_HEIGHT_COLUMNS_X: tuple[float, ...] = (-21.0, -17.0, -13.0, -9.0, -5.0)
"""X of the five height dimensions in the back strip, shortest (left) to tallest (right)."""
_HEIGHT_TEXT_DX: float = -0.8
_HEIGHT_TEXT_RISE: float = 1.4
_DIMENSION_ROWS_Z: tuple[float, ...] = (-5.0, -9.0, -13.0)
"""Z of the three rows of horizontal dimensions below the row."""
_ROW_TEXT_DY: float = -0.3
_PITCH_SLOT: int = 9
"""Row slot whose pitch the back strip dimensions."""
_CLEARANCE_ARROW_DX: float = 5.0
"""Distance from the top of the back card to the arrow that dimensions the gap between the pile top and the lid."""
_LEAN_BASE_X: float = 268.0
_LEAN_ARC_RADIUS: float = 18.0
_LEAN_LINE_LENGTH: float = 30.0
_LEAN_NOTE: tuple[float, float] = (238.0, 86.0)
_STRIP_TITLES: tuple[str, str] = (
    "Back end, X {low} to {high}: driver compartment, hollow, first slots",
    "Front end, X {low} to {high}: joint, last slots, front block, front deck",
)
_TOP_BAND_Z: tuple[float, ...] = (103.0, 109.0, 115.0)
"""Z of the three rows of label texts above the row."""
_CARD_WALL_LABEL: tuple[float, float] = (-13.0, 102.0)
_BOTTOM_LABEL_Z: float = -19.0
_BOTTOM_NOTE_Z: float = -27.0
_PIPE_HINT_DX: float = 3.0
"""Distance from the start of a slot floor to the hint of a light pipe label."""
_LID_HINT_DZ: float = 1.0
"""Height above the box inside of the hint of the lid label (the lid plate starts there)."""
_LAST_SLOTS_SHOWN: int = 3
_FRONT_PIPE_SLOT_FROM_END: int = 8
_JOINT_HINT_FRACTION: float = 0.25
"""Height of the hint of the body joint label above the card seat, as a fraction of the way to the wall top."""
_JOINT_LABEL_X: float = 150.0
_FRONT_PIPE_LABEL_X: float = 185.0
_FRONT_CARDS_LABEL_X: float = 220.0
_FRONT_LID_LABEL_X: float = 250.0
_FRONT_WALL_LABEL_X: float = 297.0
_FRONT_BOARD_LABEL_X: float = 200.0
_FRONT_FLOOR_X: float = 240.0
_WALL_HINT_Z: float = 60.0
"""Height of the hint of the far box wall label."""
_CARD_PROBE_SLOT: int = 6
_CARD_LABEL_SLOT: int = 5
_DRIVER_LABEL_X: float = 40.0
_ROOF_LABEL_X: float = 20.0
_BODY_LABEL_X: float = 100.0
_CARD_LABEL_X: float = 72.0
_PIPE_LABEL_X: float = 124.0
_LID_LABEL_X: float = 142.0
_WALL_LABEL_X: float = -17.0
_WALL_TARGET_Z: float = 5.0
_CARD_FRONT_SLOT: int = constants.SLOTS_PER_ROW - 2
_WIRE_NOTE_X: float = -30.0
_FLOOR_LABEL_X: float = 75.0
_BOARD_LABEL_X: float = 110.0
_RAIL_LABEL_INSET: float = 4.0
_FRONT_BLOCK_X: float = 280.0
"""X of the hint of the front block label."""
_FRONT_BLOCK_LABEL_X: float = 270.0
_INSIDE_EDGE: float = 0.3
"""How far inside the edge of a part the hint of a label that names a face of it lies."""
_ROOF_HINT_FRACTION: float = 0.5
"""Where along the roof of the hollow the hint of the roof label lies, as a fraction of its length."""
_ROW_NOTE_STEP: float = 3.4
"""Distance between two notes at the bottom of the front strip."""


def cut_planes() -> list[tuple[mech_models.SectionPlane, float]]:
    """The plane this drawing cuts the assembly with: the centreline."""
    return [(_PLANE, 0.0)]


def draw(items: list[mesh_models.PartMesh], path: pathlib.Path) -> mech_models.SectionRecord:
    """Cut the whole row at Y = 0 and draw it in two strips with heights, deck lengths, pitch and the lean."""
    pieces = section_slicing.slice_parts(items, _PLANE, 0.0)
    figure, (back_axes, front_axes) = pyplot.subplots(2, 1, figsize=_FIGURE_SIZE)
    left, right, top, bottom = _PLOT_MARGINS
    figure.subplots_adjust(left=left, right=right, top=top, bottom=bottom, hspace=_PLOT_SPACE)
    for axes, strip, title in zip((back_axes, front_axes), (_STRIP_BACK, _STRIP_FRONT), _STRIP_TITLES, strict=True):
        section_draw.draw_pieces(axes, pieces, hatched=False)
        heading = title.format(low=section_draw.fmt(strip[0]), high=section_draw.fmt(strip[1]))
        section_draw.setup_axes(axes, strip, _Z_RANGE, "X (mm), row frame", f"Longitudinal section at Y = 0 (seen from the -Y side): {heading}")
    _back_strip(back_axes, pieces)
    _front_strip(front_axes, pieces)
    record = section_draw.record_of("section_longitudinal", [back_axes, front_axes])
    section_draw.save(figure, path)
    return record


###### PRIVATE ######


def _piece(pieces: list[mesh_models.SectionPiece], name: str) -> mesh_models.SectionPiece:
    return section_slicing.find_piece(pieces, name)


def _part_label(
    axes: "matplotlib.axes.Axes", pieces: list[mesh_models.SectionPiece], name: str, text: str,
    hint: tuple[float, float], text_at: tuple[float, float],
) -> None:
    section_draw.label_part(axes, text, _piece(pieces, name), hint, text_at, center=True)


def _whole_part_label(
    axes: "matplotlib.axes.Axes", pieces: list[mesh_models.SectionPiece], name: str, text: str, text_at: tuple[float, float],
    horizontal: float | None = None, vertical: float | None = None, near: float = 0.0,
) -> None:
    """Label of a whole part: the leader ends on the part on the vertical line at ``horizontal`` or the horizontal one at ``vertical``."""
    hint = section_labels.point_on(axes, pieces, name, horizontal, vertical, near)
    _part_label(axes, pieces, name, text, hint, text_at)


def _tray_body(piece: models.PieceId) -> str:
    return section_labels.body_name(piece)


def _pile_top_z() -> float:
    return cards.stack_top_z(constants.PILE_CARD_COUNT)


def _card_middle(pieces: list[mesh_models.SectionPiece], slot: int) -> tuple[float, float]:
    bounds = _piece(pieces, parts.card_part_name(slot)).bounds
    return ((bounds.horizontal_min + bounds.horizontal_max) / 2, (bounds.vertical_min + bounds.vertical_max) / 2)


def _back_strip(axes: "matplotlib.axes.Axes", pieces: list[mesh_models.SectionPiece]) -> None:
    _height_dimensions(axes)
    _clearance_dimensions(axes)
    _back_row_dimensions(axes)
    top = _TOP_BAND_Z
    card_x, card_z = _card_middle(pieces, _CARD_LABEL_SLOT)
    pipes = parts.tray_part_name(models.PieceId.BACK, mech_models.TraySelector.LIGHT_PIPES)
    roof = compartment_module.hollow_roof_z()
    roof_span = models.Span(
        start=compartment_module.compartment_wall_span().end, end=profile.divider_back_x(0, roof)
    )
    board_x = (frames.driver_face_x(models.BoardSide.FRONT) + frames.driver_face_x(models.BoardSide.BACK)) / 2
    divider_zone = (constants.CARD_SEAT_Z + constants.WALL_TOP_Z) / 2
    _whole_part_label(axes, pieces, parts.PART_DRIVER_BOARD, "driver PCB with parts", (_DRIVER_LABEL_X, top[2]), horizontal=board_x)
    _part_label(
        axes, pieces, _tray_body(models.PieceId.BACK), "hollow roof",
        (roof_span.start + _ROOF_HINT_FRACTION * roof_span.length, (roof + constants.WALL_TOP_Z) / 2), (_ROOF_LABEL_X, top[1]),
    )
    _whole_part_label(
        axes, pieces, _tray_body(models.PieceId.BACK), "tray body (back piece)", (_BODY_LABEL_X, top[0]),
        horizontal=_BODY_LABEL_X, near=divider_zone,
    )
    _whole_part_label(
        axes, pieces, parts.card_part_name(_CARD_LABEL_SLOT), "cards, 10-card piles", (_CARD_LABEL_X, top[1]),
        horizontal=card_x, near=card_z,
    )
    _whole_part_label(
        axes, pieces, pipes, "light pipe", (_PIPE_LABEL_X, top[0]),
        horizontal=profile.slot_floor_start_x(_CARD_PROBE_SLOT) + _PIPE_HINT_DX, near=constants.CARD_SEAT_Z,
    )
    _whole_part_label(axes, pieces, parts.PART_BOX_LID, "lid", (_LID_LABEL_X, top[1]), horizontal=_LID_LABEL_X)
    _bottom_labels_back(axes, pieces)


def _height_dimensions(axes: "matplotlib.axes.Axes") -> None:
    heights = [
        (rim.rim_z_span().end, "rail"),
        (constants.CARD_SEAT_Z, "seat"),
        (constants.WALL_TOP_Z, "wall top"),
        (_pile_top_z(), "pile top"),
        (constants.BOX_INNER_HEIGHT, "lid"),
    ]
    for column, (height, name) in zip(_HEIGHT_COLUMNS_X, heights, strict=True):
        section_draw.dimension_vertical(
            axes, 0.0, height, column, f"{name} {section_draw.fmt_decimal(height)}", _HEIGHT_TEXT_DX,
            text_at=height + _HEIGHT_TEXT_RISE,
        )


def _clearance_dimensions(axes: "matplotlib.axes.Axes") -> None:
    pile_top = _pile_top_z()
    back_card = cards.card_placement(0, 0)
    arrow_x = back_card.top_x + _CLEARANCE_ARROW_DX
    lid_gap = cards.stack_lid_clearance(constants.PILE_CARD_COUNT)
    section_draw.dimension_vertical(
        axes, pile_top, constants.BOX_INNER_HEIGHT, arrow_x, f"lid gap {section_draw.fmt(lid_gap)}", _TEXT_LIFT
    )
    section_draw.dimension_remote(
        axes, (0.0, back_card.top_z), (cards.back_card_wall_clearance(), back_card.top_z),
        f"back card to wall {section_draw.fmt(cards.back_card_wall_clearance())}", _CARD_WALL_LABEL,
    )


def _row_dimension(
    axes: "matplotlib.axes.Axes", row: int, start: float, end: float, text: str, guide_top: float,
    arrow_style: str = section_draw.BOTH_HEADS,
) -> None:
    level = _DIMENSION_ROWS_Z[row]
    for guide_x in (start, end):
        section_draw.guide_line(axes, (guide_x, guide_top), (guide_x, level))
    section_draw.dimension_horizontal(axes, start, end, level, text, _ROW_TEXT_DY, arrow_style)


def _back_row_dimensions(axes: "matplotlib.axes.Axes") -> None:
    compartment = compartment_module.compartment_x_span()
    hollow_start = compartment_module.compartment_wall_span().end
    hollow_end = floor.floor_zone_span().start
    _row_dimension(axes, 0, compartment.start, compartment.end, f"compartment {section_draw.fmt(compartment.length)}", 0.0)
    _row_dimension(axes, 0, hollow_start, hollow_end, f"hollow {section_draw.fmt_decimal(hollow_end - hollow_start)}", 0.0)
    deck = section_draw.back_deck_span()
    _row_dimension(axes, 1, deck.start, deck.end, f"back deck {section_draw.fmt(deck.length)}", constants.WALL_TOP_Z)
    pitch_start = profile.slot_floor_start_x(_PITCH_SLOT)
    _row_dimension(
        axes, 0, pitch_start, pitch_start + constants.SLOT_PITCH, f"pitch {section_draw.fmt_decimal(constants.SLOT_PITCH)}",
        constants.CARD_SEAT_Z,
    )
    _row_dimension(
        axes, 2, 0.0, _STRIP_BACK[1], f"box inside length {section_draw.fmt_decimal(constants.BOX_INNER_LENGTH)} (continued in the next strip)",
        0.0, section_draw.HEAD_AT_START,
    )


def _bottom_labels_back(axes: "matplotlib.axes.Axes", pieces: list[mesh_models.SectionPiece]) -> None:
    board_a = parts.board_part_name(mech_models.PartKind.LED_BOARD, models.LedBoardId.A)
    _whole_part_label(axes, pieces, parts.PART_BOX_FLOOR, "box floor", (_FLOOR_LABEL_X, _BOTTOM_LABEL_Z), horizontal=_FLOOR_LABEL_X)
    _whole_part_label(
        axes, pieces, parts.PART_BOX_WALL_DRIVER_END, "box wall", (_WALL_LABEL_X, _BOTTOM_LABEL_Z), vertical=_WALL_TARGET_Z
    )
    nearest = min(abs(wire.row_y) for wire in wiring.driver_wires())
    section_draw.note(
        axes, f"the driver wires and their pads lie at |Y| >= {section_draw.fmt(nearest)}: not on this cut, see the back-end drawing",
        (_WIRE_NOTE_X, _BOTTOM_NOTE_Z), "left",
    )
    _whole_part_label(axes, pieces, board_a, "LED PCB A", (_BOARD_LABEL_X, _BOTTOM_LABEL_Z), horizontal=_BOARD_LABEL_X)


def _front_strip(axes: "matplotlib.axes.Axes", pieces: list[mesh_models.SectionPiece]) -> None:
    deck = profile.front_block_deck_span()
    far_wall = _piece(pieces, parts.PART_BOX_WALL_FAR_END).bounds
    board_b = frames.led_board_x_span(models.LedBoardId.B)
    pitch_start = profile.slot_floor_start_x(constants.SLOTS_PER_ROW - _LAST_SLOTS_SHOWN)
    _row_dimension(
        axes, 0, pitch_start, pitch_start + constants.SLOT_PITCH, f"pitch {section_draw.fmt_decimal(constants.SLOT_PITCH)}",
        constants.CARD_SEAT_Z,
    )
    end_gap = far_wall.horizontal_min - board_b.end
    _row_dimension(axes, 0, board_b.end, far_wall.horizontal_min, f"{section_draw.fmt(end_gap)}", 0.0)
    _row_dimension(
        axes, 1, deck.start, constants.TRAY_END_X, f"front deck {section_draw.fmt(deck.length)}", constants.WALL_TOP_Z
    )
    _row_dimension(
        axes, 2, _STRIP_FRONT[0], far_wall.horizontal_min,
        f"box inside length {section_draw.fmt_decimal(constants.BOX_INNER_LENGTH)} (from the back wall, in the strip above)",
        0.0, section_draw.HEAD_AT_END,
    )
    section_draw.lean_marker(
        axes, (_LEAN_BASE_X, constants.WALL_TOP_Z), _LEAN_LINE_LENGTH, _LEAN_ARC_RADIUS,
        f"lean {section_draw.fmt(constants.LEAN_ANGLE)} deg\nfrom vertical", _LEAN_NOTE, "left",
    )
    note = (
        f"slot {constants.SLOT_THICKNESS:g} thick across the cards ({profile.slot_floor_length():.2f} along X); "
        f"divider {profile.divider_thickness():.2f} thick; {section_draw.fmt(end_gap)} = LED PCB B end to box wall"
    )
    section_draw.note(axes, note, (_STRIP_FRONT[1], _BOTTOM_NOTE_Z), "right")
    section_draw.note(axes, style.EMPTY_SLOTS_TEXT, (_STRIP_FRONT[1], _BOTTOM_NOTE_Z + _ROW_NOTE_STEP), "right")
    _front_labels(axes, pieces)


def _front_labels(axes: "matplotlib.axes.Axes", pieces: list[mesh_models.SectionPiece]) -> None:
    top = _TOP_BAND_Z
    front_body = _tray_body(models.PieceId.FRONT)
    front_pipes = parts.tray_part_name(models.PieceId.FRONT, mech_models.TraySelector.LIGHT_PIPES)
    split_z = constants.CARD_SEAT_Z + _JOINT_HINT_FRACTION * (constants.WALL_TOP_Z - constants.CARD_SEAT_Z)
    joint_x = profile.divider_back_x(constants.SPLIT_DIVIDER_INDEX, split_z) + _INSIDE_EDGE
    card_x, card_z = _card_middle(pieces, _CARD_FRONT_SLOT)
    _part_label(
        axes, pieces, front_body, f"body joint: the cut follows the rear face of divider {constants.SPLIT_DIVIDER_INDEX}",
        (joint_x, split_z), (_JOINT_LABEL_X, top[0]),
    )
    pipe_x = profile.slot_floor_start_x(constants.SLOTS_PER_ROW - _FRONT_PIPE_SLOT_FROM_END) + _PIPE_HINT_DX
    _whole_part_label(axes, pieces, front_pipes, "light pipe", (_FRONT_PIPE_LABEL_X, top[1]), horizontal=pipe_x, near=constants.CARD_SEAT_Z)
    _whole_part_label(axes, pieces, parts.card_part_name(_CARD_FRONT_SLOT), "cards", (_FRONT_CARDS_LABEL_X, top[0]), horizontal=card_x, near=card_z)
    _whole_part_label(axes, pieces, parts.PART_BOX_LID, "lid", (_FRONT_LID_LABEL_X, top[2]), horizontal=_FRONT_LID_LABEL_X)
    _whole_part_label(
        axes, pieces, front_body, "front block (solid) with flat deck", (_FRONT_BLOCK_LABEL_X, top[1]),
        horizontal=_FRONT_BLOCK_X, near=constants.WALL_TOP_Z / 2,
    )
    _whole_part_label(axes, pieces, parts.PART_BOX_WALL_FAR_END, "box wall", (_FRONT_WALL_LABEL_X, top[2]), vertical=_WALL_HINT_Z)
    board_b = parts.board_part_name(mech_models.PartKind.LED_BOARD, models.LedBoardId.B)
    front_rail = rim.front_rail()
    _whole_part_label(axes, pieces, board_b, "LED PCB B", (_FRONT_BOARD_LABEL_X, _BOTTOM_LABEL_Z), horizontal=_FRONT_BOARD_LABEL_X)
    _part_label(
        axes, pieces, parts.tray_part_name(models.PieceId.FRONT, mech_models.TraySelector.BODY), "rail of the tray", (front_rail.x_span.center, front_rail.z_span.center),
        (_STRIP_FRONT[1] - _RAIL_LABEL_INSET, _BOTTOM_LABEL_Z),
    )
    _whole_part_label(axes, pieces, parts.PART_BOX_FLOOR, "box floor", (_FRONT_FLOOR_X, _BOTTOM_LABEL_Z), horizontal=_FRONT_FLOOR_X)
