# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false
# (matplotlib, pyvista and shapely ship incomplete type information; this file only calls them)
"""Matplotlib helpers for drawing section pieces, part labels and dimension arrows."""

import collections.abc
import contextlib
import math
import pathlib
import textwrap
import weakref

import matplotlib
import matplotlib.axes
import matplotlib.figure
import matplotlib.patches
import matplotlib.path
import matplotlib.pyplot as pyplot
import shapely.geometry
import shapely.ops

from lit_card_tray import constants, models
from lit_card_tray.layout import profile
from lit_card_tray.mechanical import models as mech_models
from lit_card_tray.mechanical import mesh_models, style

matplotlib.use("Agg")

SECTION_DPI: int = 200
"""Resolution of the section drawings."""

MAX_HINT_DISTANCE: float = 0.5
"""Largest distance from the hint of a part label to the cut face of the part; beyond it the label names the wrong feature."""

PRINT_TOLERANCE: float = 0.006
"""Largest difference between the number a dimension prints (two decimals at most) and the length of its arrow."""

TEXT_GAP: float = 1.5
"""Distance in mm between the edge of a drawn window and a column of texts beside it."""

_WINDOW_TOLERANCE: float = 1e-6
FILL_LIGHTEN: float = 0.55
"""Share by which the fill of a cut face is lighter than the colour of its part."""
_GRID_ALPHA: float = 0.5
_LEAN_ARC_STEPS: int = 16
_LEAN_ZORDER: int = 6
_LEAN_WIDTH: float = 1.0
_TEXT_CENTER: tuple[float, float] = (0.5, 0.5)
"""Point of a text box at which its leader ends by default: the middle."""
_TEXT_LEFT_EDGE: tuple[float, float] = (0.0, 0.5)
"""Point of a text box at which a leader ends when it ends at the left edge: the middle of the left side."""
_LEADER_END: dict[str, tuple[float, float]] = {"relpos": _TEXT_CENTER}
_PANELS: "weakref.WeakKeyDictionary[matplotlib.axes.Axes, mech_models.PanelRecord]" = weakref.WeakKeyDictionary()
_HATCH_BY_KIND: dict[mech_models.PartKind, str] = {
    mech_models.PartKind.BODY: "///",
    mech_models.PartKind.LIGHT_PIPE: "",
    mech_models.PartKind.LED_BOARD: "xxx",
    mech_models.PartKind.LED: "",
    mech_models.PartKind.RESISTOR: "",
    mech_models.PartKind.DRIVER_BOARD: "xxxx",
    mech_models.PartKind.DRIVER_COMPONENT: "....",
    mech_models.PartKind.CARD: "\\\\",
    mech_models.PartKind.INSERT: "",
    mech_models.PartKind.SCREW: "",
    mech_models.PartKind.WIRE: "",
    mech_models.PartKind.PAD: "",
    mech_models.PartKind.LINK: "",
    mech_models.PartKind.CHAIN_CONNECTOR: "",
    mech_models.PartKind.PROGRAM_SOCKET: "",
    mech_models.PartKind.BOX: "||",
    mech_models.PartKind.LID: "||",
}
TITLE_FONT_SIZE: float = 12.0
"""Font size of the title of a panel."""

BOTH_HEADS: str = "<|-|>"
"""Arrow style of a dimension with a head at each end."""

HEAD_AT_END: str = "-|>"
"""Arrow style with a head only at the end point (the start continues beyond the drawing)."""

HEAD_AT_START: str = "<|-"
"""Arrow style with a head only at the start point."""

DIMENSION_COLOR: str = "firebrick"
"""Colour of dimension arrows, guide lines and cut-line markers."""

_EDGE_COLOR: str = "black"
_EDGE_WIDTH: float = 0.6
_GRID_WIDTH: float = 0.3
_GUIDE_WIDTH: float = 0.6
_DIMENSION_ARROW_WIDTH: float = 0.9
_DIMENSION_FONT_SIZE: float = 10.0
_LABEL_FONT_SIZE: float = 10.0
_LABEL_ARROW_COLOR: str = "0.25"
_LABEL_ARROW_WIDTH: float = 0.7
_GUIDE_ZORDER: int = 4
_LABEL_ZORDER: int = 5
_DIMENSION_ARROW_ZORDER: int = 6
_DIMENSION_TEXT_ZORDER: int = 7
_TEXT_BOX: dict[str, object] = {"boxstyle": "round,pad=0.15", "facecolor": "white", "edgecolor": "none", "alpha": 0.85}


def fmt(value: float) -> str:
    """Number with at most two decimals and no trailing zeros."""
    return f"{value:.2f}".rstrip("0").rstrip(".")


def fmt_decimal(value: float) -> str:
    """Like ``fmt`` but keeps one decimal on a whole number, so 1.0 gives "1.0" where ``fmt`` gives "1"."""
    text = fmt(value)
    return text if "." in text else f"{text}.0"


def draw_pieces(
    axes: "matplotlib.axes.Axes", pieces: list[mesh_models.SectionPiece], hatched: bool = True
) -> None:
    """Fill each cut face with its part colour and (unless ``hatched`` is false) hatch."""
    for piece in pieces:
        base = style.part_color(piece.spec.name, piece.spec.kind)
        face = tuple(channel + (1.0 - channel) * FILL_LIGHTEN for channel in base)
        for polygon in _polygons(piece):
            patch = matplotlib.patches.PathPatch(
                _polygon_path(polygon),
                facecolor=face,
                edgecolor=_EDGE_COLOR,
                linewidth=_EDGE_WIDTH,
                hatch=_HATCH_BY_KIND[piece.spec.kind] if hatched else "",
            )
            axes.add_patch(patch)


def setup_axes(
    axes: "matplotlib.axes.Axes",
    horizontal: tuple[float, float],
    vertical: tuple[float, float],
    horizontal_label: str,
    title: str,
    vertical_label: str = "Z (mm)",
    window: tuple[float, float, float, float] | None = None,
) -> None:
    """Equal-aspect axes with limits, labels and a light grid; registers the panel for the record of what it shows.

    ``window`` is the region (left, bottom, right, top) in which cut faces are drawn; it defaults to the axes limits. Leaders
    of part labels end inside it.
    """
    axes.set_xlim(*horizontal)
    axes.set_ylim(*vertical)
    axes.set_aspect("equal")
    axes.set_xlabel(horizontal_label)
    axes.set_ylabel(vertical_label)
    axes.set_title(title, fontsize=TITLE_FONT_SIZE)
    axes.grid(True, linewidth=_GRID_WIDTH, alpha=_GRID_ALPHA)
    drawn = window or (min(horizontal), min(vertical), max(horizontal), max(vertical))
    _PANELS[axes] = mech_models.PanelRecord(title=title, window=drawn)


def record_of(name: str, all_axes: "list[matplotlib.axes.Axes]") -> mech_models.SectionRecord:
    """What the labels and dimensions drawn on the given axes placed, for the checks of the drawing."""
    return mech_models.SectionRecord(name=name, panels=[_PANELS[axes] for axes in all_axes])


def back_deck_span() -> models.Span:
    """X extent of the flat deck at the back end of the tray body (0.3 to 20.98)."""
    end = max(point.x for point in profile.back_block_profile() if point.z == constants.WALL_TOP_Z)
    return models.Span(start=constants.TRAY_START_X, end=end)


def window_of(axes: "matplotlib.axes.Axes") -> tuple[float, float, float, float]:
    """The region (left, bottom, right, top) of the panel in which cut faces are drawn."""
    return _PANELS[axes].window


def right_text_x(axes: "matplotlib.axes.Axes") -> float:
    """X (data coordinates) where a column of texts beside the right edge of the drawn window starts."""
    left, _, right, _ = window_of(axes)
    return left - TEXT_GAP if axes.xaxis_inverted() else right + TEXT_GAP


def left_text_x(axes: "matplotlib.axes.Axes") -> float:
    """X (data coordinates) where a column of texts at the left edge of the axes starts."""
    return min(axes.get_xlim()) + TEXT_GAP


def label(axes: "matplotlib.axes.Axes", text: str, target: tuple[float, float], text_at: tuple[float, float]) -> None:
    """Label with a leader line to a point that is drawn but not cut; the point must lie inside the drawn window."""
    _check_inside(axes, text, target)
    _panel(axes).labels.append(
        mech_models.LabelRecord(text=text, part_name=None, hint=None, leader_end=target, hint_distance=0.0)
    )
    _annotate(axes, text, target, text_at, False)


def part_target(
    axes: "matplotlib.axes.Axes", text: str, piece: mesh_models.SectionPiece, hint: tuple[float, float]
) -> tuple[float, float]:
    """Where the leader of a part label ends: the point of the drawn cut face nearest to ``hint``.

    Raises ``ValueError`` naming the label when the hint is more than ``MAX_HINT_DISTANCE`` from the cut face of the part
    (the label would point at another feature) or when the part has no cut face in the drawn window.
    """
    face = piece.geometry.intersection(shapely.geometry.box(*window_of(axes)))
    if face.is_empty:
        raise ValueError(f"label {text!r}: part {piece.spec.name} has no cut face in the drawn window")
    distance = float(face.distance(shapely.geometry.Point(hint)))
    if distance > MAX_HINT_DISTANCE:
        raise ValueError(
            f"label {text!r}: the hint {hint} is {distance:.2f} mm from the cut face of {piece.spec.name}, more than {MAX_HINT_DISTANCE}"
        )
    on_face, _ = shapely.ops.nearest_points(face, shapely.geometry.Point(hint))
    return (float(on_face.x), float(on_face.y))


def label_part(
    axes: "matplotlib.axes.Axes", text: str, piece: mesh_models.SectionPiece, hint: tuple[float, float],
    text_at: tuple[float, float], center: bool = False,
) -> None:
    """Label whose leader ends on the point of the part's cut face nearest to ``hint`` (see ``part_target``); ``center`` centres the text on ``text_at``."""
    target = part_target(axes, text, piece, hint)
    _check_inside(axes, text, target)
    _panel(axes).labels.append(
        mech_models.LabelRecord(
            text=text, part_name=piece.spec.name, hint=hint, leader_end=target,
            hint_distance=float(piece.geometry.distance(shapely.geometry.Point(hint))),
        )
    )
    _annotate(axes, text, target, text_at, center)


def guide_line(
    axes: "matplotlib.axes.Axes", start: tuple[float, float], end: tuple[float, float]
) -> None:
    """Thin dotted extension line between two points."""
    axes.plot(
        [start[0], end[0]], [start[1], end[1]], color=DIMENSION_COLOR, linewidth=_GUIDE_WIDTH, linestyle=":", zorder=_GUIDE_ZORDER
    )


def note(axes: "matplotlib.axes.Axes", text: str, position: tuple[float, float], align: str = "left") -> None:
    """Plain text note without a leader, in data coordinates."""
    axes.text(
        position[0], position[1], text, fontsize=_LABEL_FONT_SIZE, ha=align, va="center", bbox=_TEXT_BOX, zorder=_LABEL_ZORDER
    )


def wrapped(text: str, width: int) -> str:
    """The text broken into lines of at most ``width`` characters."""
    return textwrap.fill(text, width)


def lean_marker(
    axes: "matplotlib.axes.Axes", base: tuple[float, float], line_length: float, arc_radius: float, text: str,
    text_at: tuple[float, float], align: str,
) -> None:
    """Vertical dashed line, a line leaning by the slot angle, and the arc between them, with ``text`` beside it."""
    lean = math.radians(constants.LEAN_ANGLE)
    axes.plot(
        [base[0], base[0]], [base[1], base[1] + line_length], color=DIMENSION_COLOR, linewidth=_LEAN_WIDTH, linestyle="--",
        zorder=_LEAN_ZORDER,
    )
    axes.plot(
        [base[0], base[0] - line_length * math.sin(lean)], [base[1], base[1] + line_length * math.cos(lean)],
        color=DIMENSION_COLOR, linewidth=_LEAN_WIDTH, zorder=_LEAN_ZORDER,
    )
    angles = [lean * step / _LEAN_ARC_STEPS for step in range(_LEAN_ARC_STEPS + 1)]
    axes.plot(
        [base[0] - arc_radius * math.sin(angle) for angle in angles],
        [base[1] + arc_radius * math.cos(angle) for angle in angles],
        color=DIMENSION_COLOR, linewidth=_LEAN_WIDTH, zorder=_LEAN_ZORDER,
    )
    note(axes, text, text_at, align)


def dimension_remote(
    axes: "matplotlib.axes.Axes", start: tuple[float, float], end: tuple[float, float], text: str,
    text_at: tuple[float, float], align: str = "left",
) -> None:
    """Dimension arrow between two points (any direction) whose text stands apart, joined to the arrow middle by a thin leader."""
    _record_dimension(axes, text, start, end, True)
    axes.annotate(
        "", xy=end, xytext=start, arrowprops=_dimension_arrow(), zorder=_DIMENSION_ARROW_ZORDER
    )
    middle = ((start[0] + end[0]) / 2, (start[1] + end[1]) / 2)
    axes.annotate(
        text, xy=middle, xytext=text_at, fontsize=_DIMENSION_FONT_SIZE, color=DIMENSION_COLOR, bbox=_TEXT_BOX,
        arrowprops={
            "arrowstyle": "-", "color": DIMENSION_COLOR, "linewidth": _GUIDE_WIDTH, "shrinkA": 0, "shrinkB": 0, "relpos": _LEADER_END["relpos"],
        },
        ha=align, va="center", annotation_clip=False, zorder=_DIMENSION_TEXT_ZORDER,
    )


def clipped(
    pieces: list[mesh_models.SectionPiece], window: tuple[float, float, float, float]
) -> list[mesh_models.SectionPiece]:
    """The pieces cut to a window ``(left, bottom, right, top)``; pieces entirely outside it are dropped."""
    box = shapely.geometry.box(*window)
    result: list[mesh_models.SectionPiece] = []
    for piece in pieces:
        geometry = piece.geometry.intersection(box)
        if not geometry.is_empty and geometry.area > 0:
            result.append(mesh_models.SectionPiece(spec=piece.spec, geometry=geometry))
    return result


def dimension_horizontal(
    axes: "matplotlib.axes.Axes", start: float, end: float, at_vertical: float, text: str, text_dy: float = 0.0,
    arrow_style: str = BOTH_HEADS,
) -> None:
    """Horizontal dimension arrow between two horizontal coordinates (``arrow_style`` may leave one end open)."""
    _record_dimension(axes, text, (start, at_vertical), (end, at_vertical), arrow_style == BOTH_HEADS)
    axes.annotate(
        "",
        xy=(end, at_vertical),
        xytext=(start, at_vertical),
        arrowprops=_dimension_arrow(arrow_style),
        zorder=_DIMENSION_ARROW_ZORDER,
    )
    axes.text(
        (start + end) / 2,
        at_vertical + text_dy,
        text,
        color=DIMENSION_COLOR,
        fontsize=_DIMENSION_FONT_SIZE,
        ha="center",
        va="bottom" if text_dy >= 0 else "top",
        bbox=_TEXT_BOX,
        zorder=_DIMENSION_TEXT_ZORDER,
    )


def dimension_vertical(
    axes: "matplotlib.axes.Axes", start: float, end: float, at_horizontal: float, text: str, text_dx: float = 0.0,
    text_at: float | None = None,
) -> None:
    """Vertical dimension arrow between two Z coordinates; the text is at the middle unless ``text_at`` gives its Z."""
    _record_dimension(axes, text, (at_horizontal, start), (at_horizontal, end), True)
    axes.annotate(
        "",
        xy=(at_horizontal, end),
        xytext=(at_horizontal, start),
        arrowprops=_dimension_arrow(),
        zorder=_DIMENSION_ARROW_ZORDER,
    )
    axes.text(
        at_horizontal + text_dx,
        (start + end) / 2 if text_at is None else text_at,
        text,
        color=DIMENSION_COLOR,
        fontsize=_DIMENSION_FONT_SIZE,
        ha="left" if text_dx >= 0 else "right",
        va="center",
        bbox=_TEXT_BOX,
        zorder=_DIMENSION_TEXT_ZORDER,
    )


def save(figure: "matplotlib.figure.Figure", path: pathlib.Path) -> None:
    """Write the figure to disk at section resolution and close it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=SECTION_DPI, facecolor="white")
    pyplot.close(figure)


###### PRIVATE ######


def _panel(axes: "matplotlib.axes.Axes") -> mech_models.PanelRecord:
    if axes not in _PANELS:
        raise ValueError("the axes were not set up with section_draw.setup_axes")
    return _PANELS[axes]


def _check_inside(axes: "matplotlib.axes.Axes", text: str, point: tuple[float, float]) -> None:
    left, bottom, right, top = window_of(axes)
    inside = (
        left - _WINDOW_TOLERANCE <= point[0] <= right + _WINDOW_TOLERANCE
        and bottom - _WINDOW_TOLERANCE <= point[1] <= top + _WINDOW_TOLERANCE
    )
    if not inside:
        raise ValueError(f"label {text!r}: the leader ends at {point}, outside the drawn window {(left, bottom, right, top)}")


@contextlib.contextmanager
def leaders_at_text_edge() -> collections.abc.Generator[None]:
    """Within the block, leaders of labels and dimension texts end at the left edge of the (left-aligned) text instead of its middle,
    so that a leader coming from a distance does not run through the texts above or below its own."""
    _LEADER_END["relpos"] = _TEXT_LEFT_EDGE
    try:
        yield
    finally:
        _LEADER_END["relpos"] = _TEXT_CENTER


def _annotate(
    axes: "matplotlib.axes.Axes", text: str, target: tuple[float, float], text_at: tuple[float, float], center: bool
) -> None:
    axes.annotate(
        text, xy=target, xytext=text_at, fontsize=_LABEL_FONT_SIZE, bbox=_TEXT_BOX,
        arrowprops={
            "arrowstyle": "-", "color": _LABEL_ARROW_COLOR, "linewidth": _LABEL_ARROW_WIDTH, "relpos": _LEADER_END["relpos"] if not center else _TEXT_CENTER,
        },
        ha="center" if center else "left", va="center", annotation_clip=False, zorder=_LABEL_ZORDER,
    )


def _record_dimension(
    axes: "matplotlib.axes.Axes", text: str, start: tuple[float, float], end: tuple[float, float], closed: bool
) -> None:
    record = mech_models.DimensionRecord(text=text, start=start, end=end, closed=closed)
    if closed and abs(record.value - record.length) > PRINT_TOLERANCE:
        raise ValueError(f"dimension {text!r} states {record.value} but its arrow is {record.length:.3f} long")
    _panel(axes).dimensions.append(record)


def _dimension_arrow(arrow_style: str = BOTH_HEADS) -> dict[str, object]:
    return {"arrowstyle": arrow_style, "color": DIMENSION_COLOR, "linewidth": _DIMENSION_ARROW_WIDTH, "shrinkA": 0, "shrinkB": 0}


def _polygons(piece: mesh_models.SectionPiece) -> list[shapely.geometry.Polygon]:
    geometry = piece.geometry
    if isinstance(geometry, shapely.geometry.Polygon):
        return [geometry]
    if isinstance(geometry, (shapely.geometry.MultiPolygon, shapely.geometry.GeometryCollection)):
        return [part for part in geometry.geoms if isinstance(part, shapely.geometry.Polygon)]
    return []


def _polygon_path(polygon: shapely.geometry.Polygon) -> matplotlib.path.Path:
    rings = [polygon.exterior, *polygon.interiors]
    vertices: list[tuple[float, float]] = []
    codes: list[int] = []
    for ring in rings:
        points = [(float(coordinate[0]), float(coordinate[1])) for coordinate in ring.coords]
        vertices.extend(points)
        codes.extend(
            [int(matplotlib.path.Path.MOVETO)]
            + [int(matplotlib.path.Path.LINETO)] * (len(points) - 2)
            + [int(matplotlib.path.Path.CLOSEPOLY)]
        )
    return matplotlib.path.Path(vertices, codes)
