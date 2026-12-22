# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false
# (matplotlib, pyvista and shapely ship incomplete type information; this file only calls them)
"""Plan sections (planes Z = constant) of the keyed cut between the two tray halves, at the +Y side wall: above and below the card seat and through the rail."""

import pathlib

import matplotlib.axes
import matplotlib.pyplot as pyplot

from lit_card_tray import constants, models
from lit_card_tray.layout import floor, joints
from lit_card_tray.mechanical import mesh_models, section_draw, section_labels, section_slicing
from lit_card_tray.mechanical import models as mech_models

_PANELS: int = 3
_BACK_LABEL_HINT: tuple[float, float] = (1.5, 0.4)
"""Offset (X, Y) from the inner face of the wall at the start of the key of the point the back piece label ends at."""
_FRONT_LABEL_HINT: tuple[float, float] = (1.5, 0.2)
"""Offset (X, Y) from the key tip of the front piece of the point the front piece label ends at."""
_ARROW_LIFT: float = 0.15
"""Distance off the cut line of the arrows that dimension the key depth and the gap."""
_PLANE = mech_models.SectionPlane.XY
_BELOW_SEAT_Z: float = 7.0
_ABOVE_SEAT_Z: float = 22.0
_RAIL_Z: float = 1.4
"""Height of the plane that cuts the rail (inside the rail, Z 0 to 5.6)."""
_NOTE_ROWS: float = 0.5
"""Height of the baseline of the note, in rows above the bottom of the panel."""
_HALF_WINDOW_X: float = 4.0
_Y_MARGIN: float = 1.5
_LOW_Y_MARGIN: float = 2.5
_TIP_ARROW_INSET: float = 0.3
_ARROW_BACKSET: tuple[float, float, float] = (1.0, 2.5, 0.3)
"""How far behind the cut face (toward -X) the arrows of wall, shoulder and key base stand."""
_LOWEST_ROWS: int = 2
_LEFT_MARGIN: float = 15.0
_RIGHT_MARGIN: float = 17.0
_FIGURE_SIZE: tuple[float, float] = (12.0, 9.5)
_PLOT_MARGINS: tuple[float, float, float, float] = (0.06, 0.99, 0.96, 0.05)
_PLOT_SPACE: float = 0.3
_ROW_STEP: float = 1.0
_SIDE: float = 1.0
"""Sign of the side wall drawn (+Y)."""


def cut_planes() -> list[tuple[mech_models.SectionPlane, float]]:
    """The planes this drawing cuts the assembly with: Z below the seat, above the seat, and through the rail."""
    return [(_PLANE, _BELOW_SEAT_Z), (_PLANE, _ABOVE_SEAT_Z), (_PLANE, _RAIL_Z)]


def draw(items: list[mesh_models.PartMesh], path: pathlib.Path) -> mech_models.SectionRecord:
    """Three panels: the cut below the seat, above the seat, and through the rail."""
    figure, all_axes = pyplot.subplots(_PANELS, 1, figsize=_FIGURE_SIZE)
    left, right, top, bottom = _PLOT_MARGINS
    figure.subplots_adjust(left=left, right=right, top=top, bottom=bottom, hspace=_PLOT_SPACE)
    low, high = floor.inner_half_width() - _LOW_Y_MARGIN, floor.half_width() + _Y_MARGIN
    centres = [_base_x(_BELOW_SEAT_Z), _base_x(_ABOVE_SEAT_Z), _base_x(_RAIL_Z)]
    heights = [position for _, position in cut_planes()]
    titles = [
        f"Cut of the tray at Z = {section_draw.fmt_decimal(_BELOW_SEAT_Z)}, below the card seat (Z {section_draw.fmt_decimal(constants.CARD_SEAT_Z)})",
        f"Cut of the tray at Z = {section_draw.fmt_decimal(_ABOVE_SEAT_Z)}, above the seat: the cut leans back with the dividers",
        f"Cut of the tray at Z = {section_draw.fmt_decimal(_RAIL_Z)}, through the rail: same keys and gap as in the wall above",
    ]
    cuts: list[list[mesh_models.SectionPiece]] = []
    for axes, centre, height, title in zip(all_axes, centres, heights, titles, strict=True):
        pieces = section_slicing.slice_parts(items, _PLANE, height)
        cuts.append(pieces)
        window = (centre - _HALF_WINDOW_X, low, centre + _HALF_WINDOW_X, high)
        section_draw.draw_pieces(axes, section_draw.clipped(pieces, window), hatched=False)
        section_draw.setup_axes(
            axes, (window[0] - _LEFT_MARGIN, window[2] + _RIGHT_MARGIN), (low, high), "X (mm), row frame", title, "Y (mm), +Y side wall",
            window=window,
        )
    _body_panel(all_axes[0], cuts[0], _BELOW_SEAT_Z)
    _body_panel(all_axes[1], cuts[1], _ABOVE_SEAT_Z)
    _body_panel(all_axes[2], cuts[2], _RAIL_Z)
    record = section_draw.record_of("section_joint", list(all_axes))
    section_draw.save(figure, path)
    return record


###### PRIVATE ######


def _base_x(row_z: float) -> float:
    """X of the cut of the front piece at the outer face of the wall (the first point of the +Y wall's cut)."""
    return joints.split_boundary(models.PieceId.FRONT, row_z)[-1].x


def _wall_points(piece: models.PieceId, row_z: float) -> list[models.BoardPoint]:
    """The six points of the cut in the +Y wall, from the inner face to the outer face."""
    return joints.split_boundary(piece, row_z)[len(joints.split_boundary(piece, row_z)) // 2 :]


def _body_panel(axes: "matplotlib.axes.Axes", pieces: list[mesh_models.SectionPiece], row_z: float) -> None:
    wall_in, shoulder_in, tip_in, tip_out, shoulder_out, wall_out = _wall_points(models.PieceId.BACK, row_z)
    front_start = _wall_points(models.PieceId.FRONT, row_z)[0].x
    depth = constants.JOINT_KEY_DEPTH
    label = section_labels.point_entry
    dimension = section_labels.dimension_entry
    base = wall_in.x
    tip_x = base + depth - _TIP_ARROW_INSET
    right: list[section_labels.Entry] = [
        label(axes, "back piece, with the keys (male)", (base - _BACK_LABEL_HINT[0], wall_in.y + _BACK_LABEL_HINT[1])),
        label(axes, "front piece, with the recesses", (front_start + depth + _FRONT_LABEL_HINT[0], tip_in.y + _FRONT_LABEL_HINT[1])),
        dimension(axes, (tip_x, tip_in.y), (tip_x, tip_out.y), f"key tip {section_draw.fmt_decimal(tip_out.y - tip_in.y)}"),
        dimension(
            axes, (base, tip_in.y + _ARROW_LIFT), (base + depth, tip_in.y + _ARROW_LIFT), f"key depth {section_draw.fmt_decimal(depth)}"
        ),
        dimension(
            axes, (wall_in.x, shoulder_out.y + _ARROW_LIFT), (front_start, shoulder_out.y + _ARROW_LIFT),
            f"gap {section_draw.fmt_decimal(constants.JOINT_GAP)} along X",
        ),
    ]
    left: list[section_labels.Entry] = [
        dimension(axes, (base - _ARROW_BACKSET[0], wall_in.y), (base - _ARROW_BACKSET[0], wall_out.y), f"side wall {section_draw.fmt_decimal(constants.SIDE_WALL_THICKNESS)}"),
        dimension(axes, (base - _ARROW_BACKSET[1], wall_in.y), (base - _ARROW_BACKSET[1], shoulder_in.y), f"shoulder {section_draw.fmt_decimal(shoulder_in.y - wall_in.y)}"),
        dimension(axes, (base - _ARROW_BACKSET[2], shoulder_in.y), (base - _ARROW_BACKSET[2], shoulder_out.y), f"key base {section_draw.fmt_decimal(shoulder_out.y - shoulder_in.y)}"),
    ]
    lowest = axes.get_ylim()[0] + _LOWEST_ROWS * _ROW_STEP
    section_labels.column_at_targets(right, section_draw.right_text_x(axes), _ROW_STEP, lowest)
    section_labels.column_at_targets(left, section_draw.left_text_x(axes), _ROW_STEP, lowest)
    if row_z > constants.CARD_SEAT_Z:
        section_draw.note(
            axes, f"smallest piece distance across a key flank: {joints.smallest_piece_distance():.3f}",
            (section_draw.right_text_x(axes), axes.get_ylim()[0] + _NOTE_ROWS * _ROW_STEP),
        )
