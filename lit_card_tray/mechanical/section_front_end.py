# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false
# (matplotlib, pyvista and shapely ship incomplete type information; this file only calls them)
"""The front end of the row, cut on the centreline: last slots, front block with its deck, front rail, end of LED board B."""

import pathlib

import matplotlib.axes
import matplotlib.pyplot as pyplot

from lit_card_tray import constants, models
from lit_card_tray.layout import floor, frames, profile, rim
from lit_card_tray.mechanical import mesh_models, parts, section_draw, section_labels, section_slicing, style
from lit_card_tray.mechanical import models as mech_models

_PLANE = mech_models.SectionPlane.XZ
_WINDOW_WIDTH: float = 58.0
_WINDOW_Z: tuple[float, float] = (-3.0, 62.0)
_LEFT_MARGIN: float = 24.0
_RIGHT_MARGIN: float = 36.0
_FIGURE_SIZE: tuple[float, float] = (13.0, 8.4)
_PLOT_MARGINS: tuple[float, float, float, float] = (0.05, 0.99, 0.93, 0.08)
_BOARD_HINT_DX: float = 1.0
"""Distance from the end of LED board B to the hint of its label."""
_FLOOR_HINT_DX: float = 4.0
"""Distance from the box wall to the hint of the box floor label."""
_WALL_HINT_Z: float = 30.0
"""Height of the hint of the box wall label."""
_PIPE_NEAR_DZ: float = 1.0
"""Height above the card seat that picks the light pipe stretch the label points at."""
_NOTE_WIDTH: int = 24
_NOTE_Z: float = 30.0
"""Height of the middle of the note about the empty slots, in the left text column."""
_HEIGHT_TEXT_DX: float = -0.8
_ROW_STEP: float = 3.4
_TEXT_GAP: float = 1.5
_HEIGHT_COLUMNS_DX: tuple[float, float] = (-3.0, -8.0)
_DECK_LEVEL_DZ: float = 4.0
_RAIL_LEVEL_Z: float = 1.4
"""Height of the arrow that dimensions the width of the front rail."""
_BOARD_LEVEL_Z: float = 4.4
"""Height of the arrow between the end of LED board B and the front rail."""
_GAP_LEVEL_Z: float = 30.0


def cut_planes() -> list[tuple[mech_models.SectionPlane, float]]:
    """The plane this drawing cuts the assembly with: the centreline."""
    return [(_PLANE, 0.0)]


def draw(items: list[mesh_models.PartMesh], path: pathlib.Path) -> mech_models.SectionRecord:
    """Cut the front end at Y = 0 and draw it with its labels and dimensions."""
    pieces = section_slicing.slice_parts(items, _PLANE, 0.0)
    wall = section_slicing.find_piece(pieces, parts.PART_BOX_WALL_FAR_END).bounds
    window_x = (wall.horizontal_max - _WINDOW_WIDTH, wall.horizontal_max + 1.0)
    figure, axes = pyplot.subplots(figsize=_FIGURE_SIZE)
    left, right, top, bottom = _PLOT_MARGINS
    figure.subplots_adjust(left=left, right=right, top=top, bottom=bottom)
    window = (window_x[0], _WINDOW_Z[0], window_x[1], _WINDOW_Z[1])
    section_draw.draw_pieces(axes, section_draw.clipped(pieces, window), hatched=False)
    section_draw.setup_axes(
        axes, (window_x[0] - _LEFT_MARGIN, window_x[1] + _RIGHT_MARGIN), _WINDOW_Z, "X (mm), row frame",
        "Front end on the centreline, Y = 0 (seen from the -Y side): last slots, front block, front rail, LED PCB B, box wall",
        window=window,
    )
    _labels(axes, pieces, wall.horizontal_min)
    _heights(axes, window_x[0])
    section_draw.note(axes, section_draw.wrapped(style.EMPTY_SLOTS_TEXT, _NOTE_WIDTH), (section_draw.left_text_x(axes), _NOTE_Z))
    record = section_draw.record_of("section_front_end", [axes])
    section_draw.save(figure, path)
    return record


###### PRIVATE ######


def _labels(axes: "matplotlib.axes.Axes", pieces: list[mesh_models.SectionPiece], wall_x: float) -> None:
    last = constants.SLOTS_PER_ROW - 1
    board = frames.led_board_x_span(models.LedBoardId.B)
    deck = profile.front_block_deck_span()
    rail_start = floor.board_compartment_span().end
    front_rail = rim.front_rail()
    label = section_labels.part_entry
    dimension = section_labels.dimension_entry
    on_part = section_labels.point_on
    front_body = section_labels.body_name(models.PieceId.FRONT)
    front_pipes = parts.tray_part_name(models.PieceId.FRONT, mech_models.TraySelector.LIGHT_PIPES)
    board_b = parts.board_part_name(mech_models.PartKind.LED_BOARD, models.LedBoardId.B)
    card = parts.card_part_name(last)
    card_bounds = section_slicing.find_piece(pieces, card).bounds
    deck_level = constants.WALL_TOP_Z + _DECK_LEVEL_DZ
    entries: list[section_labels.Entry] = [
        label(axes, pieces, front_body, "front block (solid) with flat deck", on_part(axes, pieces, front_body, horizontal=deck.center, near=constants.WALL_TOP_Z / 2)),
        label(axes, pieces, parts.PART_BOX_WALL_FAR_END, "box wall", on_part(axes, pieces, parts.PART_BOX_WALL_FAR_END, vertical=_WALL_HINT_Z)),
        label(
            axes, pieces, card, "card of the last slot",
            on_part(axes, pieces, card, horizontal=(card_bounds.horizontal_min + card_bounds.horizontal_max) / 2, near=(card_bounds.vertical_min + card_bounds.vertical_max) / 2),
        ),
        label(
            axes, pieces, front_pipes, "light pipe",
            on_part(axes, pieces, front_pipes, horizontal=profile.slot_center_x(last), near=constants.CARD_SEAT_Z + _PIPE_NEAR_DZ),
        ),
        label(axes, pieces, board_b, "LED PCB B", on_part(axes, pieces, board_b, horizontal=board.end - _BOARD_HINT_DX)),
        label(axes, pieces, parts.tray_part_name(models.PieceId.FRONT, mech_models.TraySelector.BODY), "rail of the tray", (front_rail.x_span.center, front_rail.z_span.center)),
        label(axes, pieces, parts.PART_BOX_FLOOR, "box floor", on_part(axes, pieces, parts.PART_BOX_FLOOR, horizontal=wall_x - _FLOOR_HINT_DX)),
        dimension(axes, (deck.start, deck_level), (deck.end, deck_level), f"front deck {section_draw.fmt_decimal(deck.length)} long"),
        dimension(
            axes, (rail_start, _RAIL_LEVEL_Z), (constants.TRAY_END_X, _RAIL_LEVEL_Z),
            f"front rail {section_draw.fmt_decimal(constants.TRAY_END_X - rail_start)} wide",
        ),
        dimension(
            axes, (board.end, _BOARD_LEVEL_Z), (rail_start, _BOARD_LEVEL_Z),
            f"LED PCB B to rail {section_draw.fmt_decimal(rail_start - board.end)}",
        ),
        dimension(
            axes, (constants.TRAY_END_X, _GAP_LEVEL_Z), (wall_x, _GAP_LEVEL_Z),
            f"tray to box wall {section_draw.fmt_decimal(wall_x - constants.TRAY_END_X)}",
        ),
    ]
    section_labels.column_at_targets(entries, section_draw.right_text_x(axes), _ROW_STEP, _WINDOW_Z[0] + _ROW_STEP)


def _heights(axes: "matplotlib.axes.Axes", window_left: float) -> None:
    section_draw.dimension_vertical(
        axes, 0.0, constants.WALL_TOP_Z, window_left + _HEIGHT_COLUMNS_DX[0],
        f"wall top {section_draw.fmt_decimal(constants.WALL_TOP_Z)}", _HEIGHT_TEXT_DX, text_at=constants.WALL_TOP_Z - 2.0,
    )
    section_draw.dimension_vertical(
        axes, 0.0, constants.CARD_SEAT_Z, window_left + _HEIGHT_COLUMNS_DX[1],
        f"card seat {section_draw.fmt_decimal(constants.CARD_SEAT_Z)}", _HEIGHT_TEXT_DX, text_at=constants.CARD_SEAT_Z + 1.0,
    )
