# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false
# (matplotlib and shapely ship incomplete type information; this file only calls them)
"""Side sections of the jig at y = 0 at three settings, each whole and enlarged at the tip."""

import pathlib

import matplotlib
import matplotlib.axes
import matplotlib.patches
import matplotlib.pyplot as pyplot
import shapely

from lit_card_tray import constants
from lit_card_tray.bevel_jig import geometry, models

matplotlib.use("Agg")

SECTION_NAME: str = f"{constants.BEVEL_JIG_NAME}_section.png"
"""File name of the picture."""

SECTION_ANGLES: tuple[float, ...] = (25.0, 30.0, 45.0)
"""Settings that are drawn."""

_DPI: int = 150
_FIGURE_SIZE: tuple[float, float] = (18.0, 10.5)
_FULL_X: tuple[float, float] = (-102.0, 18.0)
_FULL_Z: tuple[float, float] = (-8.0, 62.0)
_ZOOM_X: tuple[float, float] = (-9.0, 9.0)
_ZOOM_Z: tuple[float, float] = (-5.0, 10.0)
_CARRIER_COLOR: str = "#e0a84b"
_BAR_COLOR: str = "#3f9b57"
_LABEL_COLOR: str = "#f4f1e8"
_SPRING_COLOR: str = "#5b79c4"
_SHEET_COLOR: str = "#bfe6f7"
_REMOVED_COLOR: str = "#e2574c"
_CHEEK_COLOR: str = "0.45"


def render(plan: models.JigPlan, render_dir: pathlib.Path) -> pathlib.Path:
    """Write ``bevel_jig_section.png`` and return its path."""
    render_dir.mkdir(parents=True, exist_ok=True)
    path = render_dir / SECTION_NAME
    figure, rows = pyplot.subplots(2, len(SECTION_ANGLES), figsize=_FIGURE_SIZE, height_ratios=(1.0, 1.15))
    for column, angle in enumerate(SECTION_ANGLES):
        _draw(rows[0][column], plan, angle, _FULL_X, _FULL_Z, f"{angle:g} degrees")
        _draw(rows[1][column], plan, angle, _ZOOM_X, _ZOOM_Z, f"{angle:g} degrees, at the tip")
        _annotate_tip(rows[1][column], plan, angle)
    figure.suptitle(
        "Bevel sanding jig, sections through the middle (FINE stop bar). Orange: carrier; green: stop bar, white: its "
        "raised word; "
        "blue: spring bar, unloaded;\nlight blue: sheet; red: sanded away; thick line: paper; dashed: cheek and feet, "
        "behind the section. Dimensions in mm.",
        fontsize=12,
    )
    figure.tight_layout(rect=(0.0, 0.0, 1.0, 0.94), h_pad=2.5)
    figure.savefig(path, dpi=_DPI)
    pyplot.close(figure)
    return path


###### PRIVATE ######


def _draw(
    axes: matplotlib.axes.Axes,
    plan: models.JigPlan,
    angle: float,
    x_limits: tuple[float, float],
    z_limits: tuple[float, float],
    title: str,
) -> None:
    axes.set_xlim(*x_limits)
    axes.set_ylim(*z_limits)
    axes.set_aspect("equal")
    axes.set_title(title, fontsize=11)
    axes.axhline(0.0, color="black", linewidth=2.0, zorder=5)
    _draw_cheek(axes, plan)

    _patch(axes, geometry.posed(plan, angle, plan.carrier_profile), _CARRIER_COLOR)
    _patch(axes, geometry.posed(plan, angle, plan.ledge.corners), _CARRIER_COLOR)
    _patch(axes, geometry.posed(plan, angle, plan.stop_bar_fine.outline.corners), _BAR_COLOR)
    _patch(axes, geometry.posed(plan, angle, plan.stop_bar_fine.text_outline.corners), _LABEL_COLOR)
    _patch(axes, geometry.posed(plan, angle, plan.spring.beam_outline.corners), _SPRING_COLOR)
    _patch(axes, geometry.posed(plan, angle, plan.spring.bump_outline), _SPRING_COLOR)

    front = plan.stop_bar_fine.front_u
    blank = models.Rect(horizontal=(front, front + plan.blank_length), vertical=(0.0, plan.sheet_thickness))
    sheet = shapely.Polygon(geometry.posed(plan, angle, blank.corners))
    for side, color in ((shapely.box(-200.0, 0.0, 200.0, 200.0), _SHEET_COLOR),
                        (shapely.box(-200.0, -200.0, 200.0, 0.0), _REMOVED_COLOR)):
        piece = sheet.intersection(side)
        assert isinstance(piece, shapely.Polygon)
        _patch(axes, [(float(x), float(z)) for x, z in piece.exterior.coords], color)


def _draw_cheek(axes: matplotlib.axes.Axes, plan: models.JigPlan) -> None:
    outline = [(float(x), float(z)) for x, z in geometry.cheek_outline(plan).exterior.coords]
    shapes = [outline, plan.base.front_foot.corners, plan.base.rear_foot.corners]
    for points in shapes:
        axes.add_patch(matplotlib.patches.Polygon(points, fill=False, edgecolor=_CHEEK_COLOR, linestyle="--"))
    _patch(axes, plan.base.cross_bar.corners, "0.7")
    axes.plot([0.0], [plan.pivot_height], marker="+", color="black", markersize=9, zorder=6)
    for hole in plan.index_holes:
        circle = matplotlib.patches.Circle(
            (hole.x, hole.z), constants.BEVEL_JIG_CLEARANCE_HOLE_DIAMETER / 2, fill=False, edgecolor=_CHEEK_COLOR
        )
        axes.add_patch(circle)


def _annotate_tip(axes: matplotlib.axes.Axes, plan: models.JigPlan, angle: float) -> None:
    tip_x, tip_z = plan.to_base(angle, plan.stop_bar_fine.front_u + plan.finished_length, 0.0)
    axes.plot([tip_x], [tip_z], marker="o", color="black", markersize=4, zorder=7)
    axes.annotate(
        f"tip {tip_z:+.2f} from the paper",
        xy=(tip_x, tip_z),
        xytext=(tip_x + 1.5, -3.5),
        arrowprops={"arrowstyle": "->"},
        fontsize=9,
        zorder=7,
    )
    axes.text(0.5, plan.pivot_height - 1.3, "pivot", fontsize=9)


def _patch(axes: matplotlib.axes.Axes, points: list[models.PlanePoint], color: str) -> None:
    axes.add_patch(matplotlib.patches.Polygon(points, facecolor=color, edgecolor="black", linewidth=0.7, zorder=3))
