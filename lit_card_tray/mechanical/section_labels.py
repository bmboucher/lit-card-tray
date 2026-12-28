# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false
# (matplotlib, pyvista and shapely ship incomplete type information; this file only calls them)
"""Columns of labels and dimension texts that stand beside a drawing and are joined to their targets by leaders."""

import collections.abc

import matplotlib.axes
import matplotlib.figure
import matplotlib.lines
import shapely.geometry

from lit_card_tray import models
from lit_card_tray.mechanical import mesh_models, parts, section_draw, section_slicing, style
from lit_card_tray.mechanical import models as mech_models

Entry = tuple[tuple[float, float], collections.abc.Callable[[tuple[float, float]], None]]
"""A label or dimension of a text column: the point its leader ends at, and a function drawing it for a given text position."""

_TIE_QUANTUM: float = 1.0
"""Targets whose heights differ by less than this are ordered by their distance from the column, so that leaders do not cross."""


def part_entry(
    axes: "matplotlib.axes.Axes", pieces: list[mesh_models.SectionPiece], name: str, text: str, hint: tuple[float, float]
) -> Entry:
    """Label of the named part; the leader ends at the point of its cut face nearest to ``hint``."""
    piece = section_slicing.find_piece(pieces, name)
    target = section_draw.part_target(axes, text, piece, hint)
    return (target, lambda text_at: section_draw.label_part(axes, text, piece, hint, text_at))


def dimension_entry(
    axes: "matplotlib.axes.Axes", start: tuple[float, float], end: tuple[float, float], text: str
) -> Entry:
    """Dimension arrow between two points whose text stands in the column."""
    middle = ((start[0] + end[0]) / 2, (start[1] + end[1]) / 2)
    return (middle, lambda text_at: section_draw.dimension_remote(axes, start, end, text, text_at))


def point_on(
    axes: "matplotlib.axes.Axes", pieces: list[mesh_models.SectionPiece], name: str, horizontal: float | None = None,
    vertical: float | None = None, near: float = 0.0,
) -> tuple[float, float]:
    """A point inside the drawn cut face of a part, on the vertical line at ``horizontal`` or the horizontal line at ``vertical``.

    For labels of a whole part (box floor, lid, a board, a card) whose leader may end anywhere on it; the point is the middle of
    the longest stretch of the line inside the part (when the part is cut into several, the one nearest to ``near`` along the
    line). Labels of a feature of a part take their hint from the layout instead.
    """
    face = section_slicing.find_piece(pieces, name).geometry.intersection(shapely.geometry.box(*section_draw.window_of(axes)))
    if (horizontal is None) == (vertical is None):
        raise ValueError("give exactly one of horizontal and vertical")
    left, bottom, right, top = section_draw.window_of(axes)
    if horizontal is not None:
        line = shapely.geometry.LineString([(horizontal, bottom), (horizontal, top)])
    else:
        line = shapely.geometry.LineString([(left, float(vertical or 0.0)), (right, float(vertical or 0.0))])
    crossing = face.intersection(line)
    stretches = [part for part in getattr(crossing, "geoms", [crossing]) if not part.is_empty and part.length > 0]
    if not stretches:
        raise ValueError(f"part {name} has no cut face on the line {horizontal if horizontal is not None else vertical}")
    middles = [part.interpolate(0.5, normalized=True) for part in stretches]
    index = 1 if horizontal is not None else 0
    middle = min(middles, key=lambda point: abs(float(point.coords[0][index]) - near))
    return (float(middle.x), float(middle.y))


def body_name(piece: models.PieceId) -> str:
    """Part name of the tray body of a piece."""
    return parts.tray_part_name(piece, mech_models.TraySelector.BODY)


def column(entries: list[Entry], text_x: float, top_z: float, step: float) -> None:
    """Draw the entries in one column, highest target first, so that leaders do not cross."""
    for row, (_, draw_entry) in enumerate(sorted(entries, key=lambda entry: entry[0][1], reverse=True)):
        draw_entry((text_x, top_z - row * step))


def point_entry(axes: "matplotlib.axes.Axes", text: str, target: tuple[float, float]) -> Entry:
    """Label whose leader ends at a given point (for something that is drawn, not cut)."""
    return (target, lambda text_at: section_draw.label(axes, text, target, text_at))


def add_legend(
    figure: "matplotlib.figure.Figure", pieces: list[mesh_models.SectionPiece], columns: int,
    drawn_kinds: tuple[mech_models.PartKind, ...] = (),
) -> tuple[mech_models.PartKind, ...]:
    """The legend below a section figure: the kinds of the cut parts and ``drawn_kinds`` (drawn, not cut), then the parts
    with a colour of their own. Returns the kinds shown."""
    names = {piece.spec.name for piece in pieces}
    plain = {piece.spec.kind for piece in pieces if piece.spec.name not in style.PART_COLORS}
    present = {piece.spec.kind for piece in pieces} | set(drawn_kinds)
    kinds = tuple(kind for kind in style.KIND_COLORS if kind in present)
    entries = [(_fill(style.KIND_COLORS[kind]), style.KIND_LABELS[kind]) for kind in kinds if kind in plain]
    entries += [(style.KIND_COLORS[kind], style.KIND_LABELS[kind]) for kind in drawn_kinds]
    entries += [(_fill(color), style.PART_LABELS[name]) for name, color in style.PART_COLORS.items() if name in names]
    handles = [
        matplotlib.lines.Line2D(
            [0], [0], marker="s", linestyle="", markersize=10, markerfacecolor=color, markeredgecolor="black", label=label
        )
        for color, label in entries
    ]
    figure.legend(handles=handles, loc="lower center", ncol=columns, fontsize=9)
    return kinds


def column_at_targets(entries: list[Entry], text_x: float, step: float, lowest_z: float, on_left: bool = False) -> None:
    """Draw the entries in one column with each text as near the height of its target as ``step`` allows.

    Entries are placed from the highest target down; a text is lowered when it would come closer than ``step`` to the one
    above it. Texts that would fall below ``lowest_z`` are stacked upward from it. Targets at about the same height are ordered
    so that the farther one gets the higher text, which keeps leaders from crossing (``on_left``: the column is left of the
    drawing, otherwise right of it).
    """
    sign = -1.0 if on_left else 1.0
    ordered = sorted(entries, key=lambda entry: (-round(entry[0][1] / _TIE_QUANTUM), sign * entry[0][0]))
    heights: list[float] = []
    for (_, target_z), _ in ordered:
        heights.append(target_z if not heights else min(target_z, heights[-1] - step))
    if heights:
        heights[-1] = max(heights[-1], lowest_z)
        for index in range(len(heights) - 2, -1, -1):
            heights[index] = max(heights[index], heights[index + 1] + step)
    for (_, draw_entry), height in zip(ordered, heights, strict=True):
        draw_entry((text_x, height))


###### PRIVATE ######


def _fill(color: tuple[float, float, float]) -> tuple[float, float, float]:
    """The lightened colour in which a cut face of this colour is filled."""
    return tuple(channel + (1.0 - channel) * section_draw.FILL_LIGHTEN for channel in color)  # pyright: ignore[reportReturnType]
