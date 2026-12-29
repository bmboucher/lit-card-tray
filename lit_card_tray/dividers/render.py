# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false
# (matplotlib ships incomplete type information; this file only calls it)
"""
One picture of the divider drawings side by side with their dimensions, and a side view of the top edge of the bevelled
sheet. The sheets are seen from their front face, the face that is engraved and that the next pile of cards leans on.
"""

import math
import pathlib

import matplotlib
import matplotlib.axes
import matplotlib.patches
import matplotlib.pyplot as pyplot

from lit_card_tray import constants
from lit_card_tray.dividers import models

matplotlib.use("Agg")

_DPI: int = 160
_FIGURE_SIZE: tuple[float, float] = (19.0, 7.5)
_PANEL_WIDTHS: tuple[float, float] = (1.0, 0.75)
"""Relative widths of a sheet panel and of the side view."""
_SHEET_X_LIMITS: tuple[float, float] = (-17.0, 75.0)
_SHEET_Y_LIMITS: tuple[float, float] = (-13.0, 68.0)
_SIDE_X_LIMITS: tuple[float, float] = (-13.0, 16.0)
_SIDE_Y_BOTTOM: float = 44.0
_DIMENSION_OFFSET: float = 4.0
_TEXT_GAP: float = 1.0
_CUT_COLOR: str = "blue"
_BAND_COLOR: str = "0.65"
_DIMENSION_COLOR: str = "firebrick"
_ALLOWANCE_COLOR: str = "orange"
_SHEET_COLOR: str = "#dcecf7"
_FONT_SIZE: float = 9.5
_TITLE_FONT_SIZE: float = 12.0
_OUTLINE_WIDTH: float = 1.6
_NOTE: str = (
    "Sheets are seen from the front face: the engraved face, which the next pile of cards leans on. "
    "Blue line: cut. Gray fill: area engraving.\n"
    "Sizes are those drawn, in mm, with no kerf compensation: the cut parts come out about 0.2 mm smaller."
)


def render_all(plan: models.DividerPlan, render_dir: pathlib.Path) -> pathlib.Path:
    """Write ``divider_sheets.png`` and return its path."""
    render_dir.mkdir(parents=True, exist_ok=True)
    path = render_dir / constants.DIVIDER_PICTURE_NAME
    widths = [_PANEL_WIDTHS[0]] * len(plan.drawings) + [_PANEL_WIDTHS[1]]
    figure, all_axes = pyplot.subplots(1, len(widths), figsize=_FIGURE_SIZE, width_ratios=widths)
    *sheet_axes, side_axes = all_axes
    for axes, drawing in zip(sheet_axes, plan.drawings, strict=True):
        _draw_sheet(axes, drawing)
    _draw_side_view(side_axes)
    figure.suptitle(f"Acrylic divider sheets, {constants.DIVIDER_SHEET_THICKNESS:g} mm clear", fontsize=14)
    figure.text(0.5, 0.02, _NOTE, ha="center", va="bottom", fontsize=_FONT_SIZE + 1)
    figure.tight_layout(rect=(0.0, 0.08, 1.0, 0.95))
    figure.savefig(path, dpi=_DPI)
    pyplot.close(figure)
    return path


###### PRIVATE ######


#### Sheets ####


def _draw_sheet(axes: matplotlib.axes.Axes, drawing: models.SheetDrawing) -> None:
    _setup(axes, _SHEET_X_LIMITS, _SHEET_Y_LIMITS, f"{drawing.title}\n{drawing.file_name}")
    for shape in drawing.shapes:
        cut = shape.action == models.LaserAction.CUT
        _rectangle(
            axes,
            shape.bounds,
            face=_SHEET_COLOR if cut else _BAND_COLOR,
            edge=_CUT_COLOR if cut else "0.35",
            width=_OUTLINE_WIDTH if cut else 0.8,
        )
    sheet = drawing.shapes[0].bounds
    _dimension(axes, (sheet.x_min, -_DIMENSION_OFFSET), (sheet.x_max, -_DIMENSION_OFFSET), f"{sheet.width:.1f}")
    _dimension(axes, (-_DIMENSION_OFFSET, sheet.y_min), (-_DIMENSION_OFFSET, sheet.y_max), f"{sheet.height:.1f}")
    _text(axes, (sheet.width / 2, _TEXT_GAP), "bottom edge: stands over the LEDs", vertical="bottom")
    if drawing.band_height is None:
        _draw_allowance(axes, sheet)
    else:
        _draw_band_dimension(axes, sheet, drawing.shapes[1].bounds)


def _draw_allowance(axes: matplotlib.axes.Axes, sheet: models.Bounds) -> None:
    finished = constants.DIVIDER_SHEET_LENGTH
    strip = models.Bounds(x_min=sheet.x_min, y_min=finished, x_max=sheet.x_max, y_max=sheet.y_max)
    _rectangle(axes, strip, face=_ALLOWANCE_COLOR, edge=_CUT_COLOR, width=_OUTLINE_WIDTH)
    _dimension(axes, (sheet.x_max + _DIMENSION_OFFSET, 0.0), (sheet.x_max + _DIMENSION_OFFSET, finished),
               f"{finished:.1f} finished")
    _text(
        axes,
        (sheet.width / 2, sheet.y_max + _TEXT_GAP),
        f"top edge: sand the {constants.DIVIDER_BEVEL_ANGLE:g} degree bevel here\n"
        f"orange: {constants.DIVIDER_SANDING_ALLOWANCE:.1f} mm extra length, sanded away",
        vertical="bottom",
    )


def _draw_band_dimension(axes: matplotlib.axes.Axes, sheet: models.Bounds, band: models.Bounds) -> None:
    """The engraved height of the band, and above it the margin to the top edge of the sheet."""
    x = sheet.x_max + _DIMENSION_OFFSET
    _dimension(axes, (x, band.y_min), (x, band.y_max), "")
    _dimension(axes, (x, band.y_max), (x, sheet.y_max), "")
    _text(axes, (x + _TEXT_GAP, (band.y_min + band.y_max) / 2), f"{band.height:.1f} engraved", "left")
    _text(axes, (x + _TEXT_GAP, (band.y_max + sheet.y_max) / 2), f"{sheet.y_max - band.y_max:.1f}", "left")
    _text(
        axes,
        (sheet.width / 2, sheet.y_max + _TEXT_GAP),
        f"square top edge\nmatt band on the front face, {constants.DIVIDER_MATT_BAND_INSET:.1f} mm inside the top and side edges",
        vertical="bottom",
    )


#### Side view of the bevel ####


def _draw_side_view(axes: matplotlib.axes.Axes) -> None:
    """The top of the sheet seen from the side: front face at x = 0, rear face at x = the thickness."""
    _setup(axes, _SIDE_X_LIMITS, (_SIDE_Y_BOTTOM, _SHEET_Y_LIMITS[1]), "Bevelled top edge, side view\n(not a file)")
    thickness = constants.DIVIDER_SHEET_THICKNESS
    tip = constants.DIVIDER_SHEET_LENGTH
    blank = tip + constants.DIVIDER_SANDING_ALLOWANCE
    foot = tip - thickness / math.tan(math.radians(constants.DIVIDER_BEVEL_ANGLE))

    kept = [(0.0, _SIDE_Y_BOTTOM), (thickness, _SIDE_Y_BOTTOM), (thickness, tip), (0.0, foot)]
    removed = [(0.0, foot), (thickness, tip), (thickness, blank), (0.0, blank)]
    axes.add_patch(matplotlib.patches.Polygon(kept, facecolor=_SHEET_COLOR, edgecolor=_CUT_COLOR))
    axes.add_patch(matplotlib.patches.Polygon(removed, facecolor=_ALLOWANCE_COLOR, edgecolor="0.35", alpha=0.6))

    _text(axes, (-_TEXT_GAP, _SIDE_Y_BOTTOM + _TEXT_GAP), "front face:\nnext pile\nleans here", "right", "bottom")
    _text(axes, (thickness + _TEXT_GAP, _SIDE_Y_BOTTOM + _TEXT_GAP), "rear face:\nfaces the\nlit cards", "left", "bottom")
    _text(axes, (thickness + _TEXT_GAP, tip), f"tip, {tip:.1f} above\nthe bottom edge", "left", "center")
    _text(axes, (-_TEXT_GAP, foot), f"{foot:.1f}", "right", "center")
    _text(axes, (thickness / 2, blank + _TEXT_GAP), "orange: sanded away\nbevel slopes down to the front",
          vertical="bottom")


#### Drawing helpers ####


def _setup(axes: matplotlib.axes.Axes, x_limits: tuple[float, float], y_limits: tuple[float, float], title: str) -> None:
    axes.set_xlim(*x_limits)
    axes.set_ylim(*y_limits)
    axes.set_aspect("equal")
    axes.set_axis_off()
    axes.set_title(title, fontsize=_TITLE_FONT_SIZE)


def _rectangle(axes: matplotlib.axes.Axes, bounds: models.Bounds, face: str, edge: str, width: float) -> None:
    patch = matplotlib.patches.Rectangle(
        (bounds.x_min, bounds.y_min), bounds.width, bounds.height, facecolor=face, edgecolor=edge, linewidth=width
    )
    axes.add_patch(patch)


def _dimension(axes: matplotlib.axes.Axes, start: tuple[float, float], end: tuple[float, float], text: str) -> None:
    """A double-headed arrow with its number at the middle; the number is turned along a vertical arrow."""
    arrow = {"arrowstyle": "<|-|>", "color": _DIMENSION_COLOR, "shrinkA": 0.0, "shrinkB": 0.0}
    axes.annotate("", xy=end, xytext=start, arrowprops=arrow)
    vertical = start[0] == end[0]
    axes.text(
        (start[0] + end[0]) / 2,
        (start[1] + end[1]) / 2,
        text,
        rotation=90 if vertical else 0,
        ha="center",
        va="center",
        fontsize=_FONT_SIZE,
        color=_DIMENSION_COLOR,
        bbox={"boxstyle": "round,pad=0.15", "facecolor": "white", "edgecolor": "none"},
    )


def _text(
    axes: matplotlib.axes.Axes,
    position: tuple[float, float],
    text: str,
    horizontal: str = "center",
    vertical: str = "center",
) -> None:
    axes.text(*position, text, ha=horizontal, va=vertical, fontsize=_FONT_SIZE)
