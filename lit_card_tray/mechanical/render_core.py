# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false
# (matplotlib, pyvista and shapely ship incomplete type information; this file only calls them)
"""Shared pyvista off-screen rendering: cameras, part colours, screenshots, legends and panel composition."""

import pathlib
import typing

import matplotlib
import matplotlib.axes
import matplotlib.lines
import matplotlib.pyplot as pyplot
import numpy
import numpy.typing as npt
import pyvista

from lit_card_tray.mechanical import mesh_models, style
from lit_card_tray.mechanical import models as mech_models

matplotlib.use("Agg")

_BACKGROUND: str = "white"
_VIEW_ANGLE_DEGREES: float = 30.0
_EDGE_ANGLE_DEGREES: float = 35.0
_EDGE_LINE_WIDTH: float = 1.0
_EDGE_COLOR_DARK_PART: tuple[float, float, float] = (0.25, 0.25, 0.3)
_EDGE_COLOR_LIGHT_PART: tuple[float, float, float] = (0.2, 0.2, 0.2)
_DARK_PART_KINDS: set[mech_models.PartKind] = {
    mech_models.PartKind.BODY, mech_models.PartKind.DRIVER_COMPONENT, mech_models.PartKind.RESISTOR,
    mech_models.PartKind.CONTROLLER_COMPONENT,
}
_FIGURE_DPI: int = 150
_LEGEND_COLUMNS: int = 7
_LEGEND_ROW_HEIGHT_INCHES: float = 0.3
_LEGEND_MARGIN_INCHES: float = 0.25
_TITLE_SIZE: float = 13.0
_TITLE_HEIGHT_INCHES: float = 0.5
_PANEL_TITLE_SIZE: float = 11.0
_LEGEND_FONT_SIZE: float = 9.0
_LEGEND_STRIP_HEIGHT: float = 0.09
"""Fraction of the figure height kept free at the bottom for the legend."""
_SPECULAR: float = 0.15
_FIT_MARGIN: float = 1.05
"""Share by which a fitted view is wider than the parts in it."""
_TRIANGLE_VERTEX_COUNT: int = 3
_KIND_CODE_STEP: int = 10
"""Difference between the red levels of two kinds in the flat pass that finds the visible kinds."""
_COLOR_LEVELS: float = 255.0
_MIN_VISIBLE_PIXELS: int = 20
"""A part kind that covers fewer pixels than this in a picture counts as not visible."""

UNDER_DISTANCE: float = 500.0
"""Camera distance of the parallel views from below (any value beyond the parts gives the same picture)."""
UNDER_UP: tuple[float, float, float] = (0.0, -1.0, 0.0)
"""Up direction of the views from below: the row's +Y points down the picture, so the driver end is on the left."""
COMPARTMENT_DIRECTION: tuple[float, float, float] = (-1.0, -0.4, 0.25)
COMPARTMENT_FOCAL: tuple[float, float, float] = (3.0, -9.0, 28.0)
COMPARTMENT_DISTANCE: float = 300.0
COMPARTMENT_SCALE: float = 33.0
COMPARTMENT_WINDOW: tuple[int, int] = (1500, 1250)
"""Window in pixels of the view of the driver compartment."""


def screenshot(shot: mesh_models.Shot) -> npt.NDArray[numpy.uint8]:
    """Render the parts of the shot off-screen from its camera and return the RGB image."""
    plotter = _plotter(shot)
    for item in shot.items:
        _add_part(plotter, item)
    return _grab(plotter)


def visible_kinds(shot: mesh_models.Shot) -> tuple[mech_models.PartKind, ...]:
    """The part kinds that can be seen in the shot, in legend order.

    Renders the same scene once more with every kind in its own flat, unlit colour and without anti-aliasing, and keeps the kinds
    that cover at least ``_MIN_VISIBLE_PIXELS`` pixels.
    """
    plotter = _plotter(shot)
    plotter.disable_anti_aliasing()
    order = list(style.KIND_COLORS)
    for item in shot.items:
        code = (order.index(item.kind) + 1) * _KIND_CODE_STEP
        data = _polydata(item)
        plotter.add_mesh(
            data, color=(code / _COLOR_LEVELS, 0.0, 0.0), lighting=False, smooth_shading=False, show_edges=False
        )
    image = _grab(plotter)
    codes, counts = numpy.unique(image.reshape(-1, image.shape[2]), axis=0, return_counts=True)
    seen: set[mech_models.PartKind] = set()
    for pixel, count in zip(codes, counts, strict=True):
        index, remainder = divmod(int(pixel[0]), _KIND_CODE_STEP)
        if remainder == 0 and pixel[1] == 0 and pixel[2] == 0 and 1 <= index <= len(order) and count >= _MIN_VISIBLE_PIXELS:
            seen.add(order[index - 1])
    return tuple(kind for kind in order if kind in seen)


def under_view(
    focal_x: float, direction: tuple[float, float, float], scale: float, focal_y: float = 0.0
) -> mech_models.View:
    """Parallel view from below with the row's Y axis pointing down the picture; the driver end is on the left."""
    return mech_models.View(
        focal=(focal_x, focal_y, 0.0), direction=direction, distance=UNDER_DISTANCE, up=UNDER_UP, parallel_scale=scale
    )


def fitted_view(
    items: list[mesh_models.PartMesh], direction: tuple[float, float, float], window: tuple[int, int],
    up: tuple[float, float, float] = (0.0, 0.0, 1.0),
) -> mech_models.View:
    """Parallel view from ``direction`` that holds every part completely, centred, with a small margin."""
    toward = numpy.array(direction, dtype=numpy.float64)
    toward /= numpy.linalg.norm(toward)
    right = numpy.cross(numpy.array(up, dtype=numpy.float64), toward)
    right /= numpy.linalg.norm(right)
    basis = numpy.array([right, numpy.cross(toward, right), toward])
    points = numpy.vstack([numpy.asarray(item.mesh.vertices, dtype=numpy.float64) for item in items]) @ basis.T

    low, high = points.min(axis=0), points.max(axis=0)
    center = (low + high) / 2
    half_width, half_height = (high[0] - low[0]) / 2, (high[1] - low[1]) / 2
    scale = max(half_height, half_width * window[1] / window[0]) * _FIT_MARGIN
    focal = center @ basis
    return mech_models.View(
        focal=(float(focal[0]), float(focal[1]), float(focal[2])), direction=direction, distance=UNDER_DISTANCE, up=up,
        parallel_scale=float(scale),
    )


def compartment_view() -> mech_models.View:
    """Parallel view of the driver compartment from behind, from the side of the driver board's component face."""
    return mech_models.View(
        focal=COMPARTMENT_FOCAL, direction=COMPARTMENT_DIRECTION, distance=COMPARTMENT_DISTANCE,
        parallel_scale=COMPARTMENT_SCALE,
    )


def shifted(item: mesh_models.PartMesh, dx: float, dz: float, dy: float = 0.0) -> mesh_models.PartMesh:
    """Copy of a part moved by ``dx`` along X, ``dz`` along Z and ``dy`` along Y."""
    mesh = item.mesh.copy()
    mesh.apply_translation([dx, dy, dz])
    return mesh_models.PartMesh(spec=item.spec, mesh=mesh)


def save(
    shot: mesh_models.Shot,
    path: pathlib.Path,
    annotate: typing.Callable[["matplotlib.axes.Axes"], None] | None = None,
    title: str = "",
) -> mech_models.RenderRecord:
    """Write one picture with the colour legend in a strip below it; ``annotate`` may draw in pixel coordinates."""
    path.parent.mkdir(parents=True, exist_ok=True)
    image = screenshot(shot)
    kinds = visible_kinds(shot)
    legend_rows = -(-len(_legend_handles(kinds, shot.items)) // _LEGEND_COLUMNS)
    strip = legend_rows * _LEGEND_ROW_HEIGHT_INCHES + _LEGEND_MARGIN_INCHES
    head = _title_height(title)
    width = image.shape[1] / _FIGURE_DPI
    height = image.shape[0] / _FIGURE_DPI
    total = height + strip + head
    figure = pyplot.figure(figsize=(width, total), dpi=_FIGURE_DPI)
    axes = figure.add_axes((0.0, strip / total, 1.0, height / total))
    axes.imshow(image)
    axes.axis("off")
    if title:
        axes.set_title(title, fontsize=_TITLE_SIZE)
    figure.legend(
        handles=_legend_handles(kinds, shot.items), loc="lower center", ncol=_LEGEND_COLUMNS, frameon=True,
        fontsize=_LEGEND_FONT_SIZE, bbox_to_anchor=(0.5, _LEGEND_MARGIN_INCHES / 2 / total),
    )
    if annotate is not None:
        annotate(axes)
    figure.savefig(path, dpi=_FIGURE_DPI, facecolor="white")
    pyplot.close(figure)
    return mech_models.RenderRecord(name=path.stem, legend_kinds=kinds, visible_kinds=kinds)


def save_titled(shot: mesh_models.Shot, path: pathlib.Path, title: str) -> None:
    """Write one picture under its title, without a legend: for a picture of a single part, which the shared legend
    would name a tray body."""
    path.parent.mkdir(parents=True, exist_ok=True)
    image = screenshot(shot)
    width = image.shape[1] / _FIGURE_DPI
    height = image.shape[0] / _FIGURE_DPI
    total = height + _TITLE_HEIGHT_INCHES
    figure = pyplot.figure(figsize=(width, total), dpi=_FIGURE_DPI)
    axes = figure.add_axes((0.0, 0.0, 1.0, height / total))
    axes.imshow(image)
    axes.axis("off")
    axes.set_title(title, fontsize=_TITLE_SIZE)
    figure.savefig(path, dpi=_FIGURE_DPI, facecolor="white")
    pyplot.close(figure)


def compose(
    shots: list[mesh_models.Shot],
    titles: list[str],
    path: pathlib.Path,
    columns_per_row: tuple[int, ...],
    height_ratios: tuple[float, ...],
    figure_size: tuple[float, float],
    title: str = "",
    annotations: dict[int, typing.Callable[["matplotlib.axes.Axes"], None]] | None = None,
) -> mech_models.RenderRecord:
    """Panels in rows (``columns_per_row`` panels per row, a row's panels sharing its width), with one legend of the visible kinds.

    ``annotations`` maps a panel index to a function that draws in the pixel coordinates of that panel's picture.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    images = [screenshot(shot) for shot in shots]
    seen = {kind for shot in shots for kind in visible_kinds(shot)}
    kinds = tuple(kind for kind in style.KIND_COLORS if kind in seen)
    figure = pyplot.figure(figsize=figure_size, dpi=_FIGURE_DPI)
    grid = figure.add_gridspec(len(columns_per_row), 1, height_ratios=height_ratios)
    spots: list[typing.Any] = []
    for row, count in enumerate(columns_per_row):
        sub = grid[row].subgridspec(1, count)
        spots += [sub[0, column] for column in range(count)]
    for index, (image, panel_title, spot) in enumerate(zip(images, titles, spots, strict=True)):
        axes = figure.add_subplot(spot)
        axes.imshow(image)
        axes.set_title(panel_title, fontsize=_PANEL_TITLE_SIZE)
        axes.axis("off")
        if annotations is not None and index in annotations:
            annotations[index](axes)
    if title:
        figure.suptitle(title, fontsize=_TITLE_SIZE)
    figure.legend(
        handles=_legend_handles(kinds, [item for shot in shots for item in shot.items]), loc="lower center",
        ncol=_LEGEND_COLUMNS, frameon=True, fontsize=_LEGEND_FONT_SIZE,
    )
    figure.tight_layout(rect=(0.0, _LEGEND_STRIP_HEIGHT, 1.0, 1.0 - _suptitle_fraction(title, figure_size[1])))
    figure.savefig(path, dpi=_FIGURE_DPI, facecolor="white")
    pyplot.close(figure)
    return mech_models.RenderRecord(name=path.stem, legend_kinds=kinds, visible_kinds=kinds)


###### PRIVATE ######


def _title_height(title: str) -> float:
    return _TITLE_HEIGHT_INCHES * (title.count("\n") + 1) if title else 0.0


def _suptitle_fraction(title: str, figure_height: float) -> float:
    return _title_height(title) / figure_height


def _plotter(shot: mesh_models.Shot) -> pyvista.Plotter:
    plotter = pyvista.Plotter(off_screen=True, window_size=list(shot.window))
    plotter.set_background(_BACKGROUND)  # pyright: ignore[reportArgumentType]  # pyvista types this method as unbound
    plotter.enable_lightkit()
    _aim(plotter, shot.view)
    return plotter


def _grab(plotter: pyvista.Plotter) -> npt.NDArray[numpy.uint8]:
    plotter.reset_camera_clipping_range()
    image = numpy.asarray(plotter.screenshot(return_img=True), dtype=numpy.uint8)
    plotter.close()
    return image


def _polydata(item: mesh_models.PartMesh) -> pyvista.PolyData:
    faces = numpy.hstack(
        [numpy.full((len(item.mesh.faces), 1), _TRIANGLE_VERTEX_COUNT, dtype=numpy.int64), numpy.asarray(item.mesh.faces)]
    ).ravel()
    return pyvista.PolyData(numpy.asarray(item.mesh.vertices, dtype=numpy.float64), faces)


def _add_part(plotter: pyvista.Plotter, item: mesh_models.PartMesh) -> None:
    data = _polydata(item)
    plotter.add_mesh(data, color=style.part_color(item.name, item.kind), smooth_shading=False, specular=_SPECULAR)
    edges = data.extract_feature_edges(
        feature_angle=_EDGE_ANGLE_DEGREES, boundary_edges=False, non_manifold_edges=False, manifold_edges=False
    )
    if edges.n_points:
        color = _EDGE_COLOR_DARK_PART if item.kind in _DARK_PART_KINDS else _EDGE_COLOR_LIGHT_PART
        plotter.add_mesh(edges, color=color, line_width=_EDGE_LINE_WIDTH)


def _aim(plotter: pyvista.Plotter, view: mech_models.View) -> None:
    direction = numpy.array(view.direction, dtype=numpy.float64)
    direction /= numpy.linalg.norm(direction)
    focal = numpy.array(view.focal, dtype=numpy.float64)
    position = focal + direction * view.distance
    plotter.camera_position = [tuple(position), tuple(focal), view.up]
    plotter.camera.view_angle = _VIEW_ANGLE_DEGREES
    if view.parallel_scale is not None:
        plotter.camera.parallel_projection = True
        plotter.camera.parallel_scale = view.parallel_scale


def _legend_handles(
    kinds: tuple[mech_models.PartKind, ...], items: list[mesh_models.PartMesh]
) -> list[matplotlib.lines.Line2D]:
    """One entry per kind, then one per part with its own colour; a kind all of whose parts have their own is left out."""
    plain = {item.kind for item in items if item.name not in style.PART_COLORS}
    names = {item.name for item in items}
    entries = [(style.KIND_COLORS[kind], style.KIND_LABELS[kind]) for kind in kinds if kind in plain]
    entries += [(color, style.PART_LABELS[name]) for name, color in style.PART_COLORS.items() if name in names]
    return [
        matplotlib.lines.Line2D(
            [0], [0], marker="s", linestyle="", markersize=10, markerfacecolor=color, markeredgecolor="black", label=label
        )
        for color, label in entries
    ]
