# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false
# (matplotlib, pyvista and trimesh ship incomplete type information; this file only calls them)
"""
The two 3D pictures of the jig: assembled on the paper with a clear sheet, and its parts apart with the screws.

The shared renderer of the mechanical model draws opaque parts coloured by their kind, so these pictures, which need a
clear sheet and their own colours, have a small renderer of their own.
"""

import pathlib

import matplotlib
import matplotlib.pyplot as pyplot
import numpy
import numpy.typing as npt
import pydantic
import pyvista
import trimesh

from lit_card_tray import constants
from lit_card_tray.bevel_jig import assembly, models
from lit_card_tray.mechanical import solids

matplotlib.use("Agg")

ASSEMBLED_NAME: str = f"{constants.BEVEL_JIG_NAME}.png"
"""File name of the picture of the assembled jig."""

EXPLODED_NAME: str = f"{constants.BEVEL_JIG_NAME}_exploded.png"
"""File name of the exploded picture."""

_PICTURE_ANGLE: float = 30.0
_WINDOW: tuple[int, int] = (1600, 1150)
_DPI: int = 150
_TITLE_HEIGHT_INCHES: float = 0.75
_EDGE_ANGLE_DEGREES: float = 30.0
_SHEET_COLOR: str = "#7fd4f5"
_SHEET_OPACITY: float = 0.7
_PAPER_COLOR: str = "#ece6d4"
_SCREW_COLOR: str = "#404850"
_PAPER_X: tuple[float, float] = (-125.0, 40.0)
_PAPER_HALF_WIDTH: float = 60.0
_PAPER_THICKNESS: float = 0.3
_ZOOM: float = 1.08
_COLORS: dict[models.Part, str] = {
    models.Part.BASE: "#c3c9d3",
    models.Part.CARRIER: "#e0a84b",
    models.Part.STOP_BAR_COARSE: "#c2453d",
    models.Part.STOP_BAR_FINE: "#3f9b57",
    models.Part.SPRING_BAR: "#5b79c4",
    models.Part.STOP_BAR_COARSE_TEXT: "#f4f1e8",
    models.Part.STOP_BAR_FINE_TEXT: "#f4f1e8",
}
_CARRIER_OPACITY: float = 0.3
"""Opacity of the carrier in the assembled picture, so that the sheet and the spring bar under it can be seen."""
_CARRIER_LIFT: float = 70.0
"""Distance by which the carrier and what is fitted to it are lifted out of the base in the exploded picture."""
_NORMAL_PULL: dict[models.Part, float] = {
    models.Part.CARRIER: 0.0,
    models.Part.STOP_BAR_FINE: 28.0,
    models.Part.STOP_BAR_COARSE: 28.0,
    models.Part.SPRING_BAR: 28.0,
    models.Part.STOP_BAR_COARSE_TEXT: 28.0,
    models.Part.STOP_BAR_FINE_TEXT: 28.0,
}
"""Distance of each part from the carrier's reference face in the exploded picture."""
_SCREW_PULL: float = 18.0
"""Distance by which each screw is drawn back from its part in the exploded picture."""
_BAR_SCREW_PULL: float = 8.0
"""The same for the stop bar screws, less, so that they do not hide the word on the bar."""
_COARSE_ASIDE: float = 24.0
"""Offset of the COARSE bar from the FINE bar against u in the exploded picture, so that neither hides the other."""


class _Item(pydantic.BaseModel, arbitrary_types_allowed=True):
    """One mesh of a scene."""

    mesh: trimesh.Trimesh
    color: str
    opacity: float = 1.0


def render_all(plan: models.JigPlan, meshes: dict[models.Part, trimesh.Trimesh], render_dir: pathlib.Path) -> list[pathlib.Path]:
    """Write ``bevel_jig.png`` and ``bevel_jig_exploded.png``; return their paths."""
    render_dir.mkdir(parents=True, exist_ok=True)
    assembled_path, exploded_path = render_dir / ASSEMBLED_NAME, render_dir / EXPLODED_NAME
    _save(
        _assembled_items(plan, meshes),
        (1.0, -0.75, 0.55),
        assembled_path,
        f"Bevel sanding jig at {_PICTURE_ANGLE:g} degrees on the paper, seen from the front\n"
        "carrier drawn see-through; under it: clear sheet (shown as sanded), green FINE stop bar, blue spring bar",
    )
    _save(
        _exploded_items(plan, meshes),
        (-0.55, -1.0, 0.85),
        exploded_path,
        "Bevel sanding jig upside down, as for assembly; the words on the bars print in a second colour\n"
        "gray base, orange carrier, red COARSE and green FINE bar (one is fitted), blue spring bar, "
        "eight M2 x 4 screws",
    )
    return [assembled_path, exploded_path]


###### PRIVATE ######


def _assembled_items(plan: models.JigPlan, meshes: dict[models.Part, trimesh.Trimesh]) -> list[_Item]:
    parts = (
        models.Part.BASE, models.Part.CARRIER, models.Part.STOP_BAR_FINE, models.Part.STOP_BAR_FINE_TEXT,
        models.Part.SPRING_BAR,
    )
    items = [
        _Item(
            mesh=assembly.placed(plan, part, meshes[part], _PICTURE_ANGLE),
            color=_COLORS[part],
            opacity=_CARRIER_OPACITY if part == models.Part.CARRIER else 1.0,
        )
        for part in parts
    ]
    sheet = assembly.sheet_solid(plan, models.Grit.FINE, _PICTURE_ANGLE)
    sanded = solids.clip(sheet, z_range=(0.0, solids.UNBOUNDED))
    items.append(_Item(mesh=solids.to_mesh(sanded), color=_SHEET_COLOR, opacity=_SHEET_OPACITY))
    items += [_Item(mesh=_screw(plan, screw, _PICTURE_ANGLE, 0.0), color=_SCREW_COLOR) for screw in plan.screws]

    paper = trimesh.creation.box(extents=(_PAPER_X[1] - _PAPER_X[0], 2 * _PAPER_HALF_WIDTH, _PAPER_THICKNESS))
    paper.apply_translation((sum(_PAPER_X) / 2, 0.0, -_PAPER_THICKNESS / 2 - 0.01))
    items.append(_Item(mesh=paper, color=_PAPER_COLOR))
    return items


def _exploded_items(plan: models.JigPlan, meshes: dict[models.Part, trimesh.Trimesh]) -> list[_Item]:
    items: list[_Item] = []
    for part in models.Part:
        mesh = assembly.placed(plan, part, meshes[part], _PICTURE_ANGLE)
        mesh.apply_translation(_pulled(plan, part))
        items.append(_Item(mesh=mesh, color=_COLORS[part]))
    for screw in plan.screws:
        pull = _BAR_SCREW_PULL if screw.name.startswith("stop bar") else _SCREW_PULL
        mesh = _screw(plan, screw, _PICTURE_ANGLE, pull)
        mesh.apply_translation(_pulled(plan, _screw_part(screw)))
        items.append(_Item(mesh=mesh, color=_SCREW_COLOR))

    # Turn everything half a turn about x: the reference face then looks up.
    for item in items:
        item.mesh.apply_transform(numpy.diag([1.0, -1.0, -1.0, 1.0]))
    return items


def _pulled(plan: models.JigPlan, part: models.Part) -> npt.NDArray[numpy.float64]:
    """Offset of a part from its assembled place in the exploded picture, base frame (before it is turned over)."""
    if part == models.Part.BASE:
        return numpy.zeros(3)
    along, normal = assembly.carrier_to_base(plan, _PICTURE_ANGLE)[:3, :2].T
    coarse = part in (models.Part.STOP_BAR_COARSE, models.Part.STOP_BAR_COARSE_TEXT)
    aside = -_COARSE_ASIDE * along if coarse else numpy.zeros(3)
    return numpy.array([0.0, 0.0, -_CARRIER_LIFT]) + _NORMAL_PULL[part] * normal + aside


def _screw_part(screw: models.Screw) -> models.Part:
    """The part beside which a screw is drawn when the parts are apart."""
    if screw.name.startswith("stop bar"):
        return models.Part.STOP_BAR_FINE
    if screw.name.startswith("spring bar"):
        return models.Part.SPRING_BAR
    return models.Part.CARRIER


def _screw(plan: models.JigPlan, screw: models.Screw, angle: float, pull: float) -> trimesh.Trimesh:
    """Shank and head of a screw, drawn back from its place against its thread direction."""
    bearing = numpy.array(screw.bearing) - pull * numpy.array(screw.direction)
    direction = numpy.array(screw.direction)
    shank = _rod(bearing, bearing + constants.SCREW_LENGTH * direction, constants.SCREW_DIAMETER)
    head = _rod(bearing - constants.SCREW_HEAD_HEIGHT * direction, bearing, constants.SCREW_HEAD_DIAMETER)
    mesh = trimesh.util.concatenate([shank, head])
    assert isinstance(mesh, trimesh.Trimesh)
    mesh.apply_transform(assembly.carrier_to_base(plan, angle))
    return mesh


def _rod(start: npt.NDArray[numpy.float64], end: npt.NDArray[numpy.float64], diameter: float) -> trimesh.Trimesh:
    return trimesh.creation.cylinder(radius=diameter / 2, segment=numpy.array([start, end]))


def _save(items: list[_Item], direction: tuple[float, float, float], path: pathlib.Path, title: str) -> None:
    image = _screenshot(items, direction)
    width, height = image.shape[1] / _DPI, image.shape[0] / _DPI
    total = height + _TITLE_HEIGHT_INCHES
    figure = pyplot.figure(figsize=(width, total), dpi=_DPI)
    axes = figure.add_axes((0.0, 0.0, 1.0, height / total))
    axes.imshow(image)
    axes.axis("off")
    axes.set_title(title, fontsize=13)
    figure.savefig(path, dpi=_DPI, facecolor="white")
    pyplot.close(figure)


def _screenshot(items: list[_Item], direction: tuple[float, float, float]) -> npt.NDArray[numpy.uint8]:
    plotter = pyvista.Plotter(off_screen=True, window_size=list(_WINDOW))
    plotter.set_background("white")  # pyright: ignore[reportArgumentType]  # pyvista types this method as unbound
    plotter.enable_lightkit()
    for item in items:
        data = pyvista.wrap(item.mesh)
        plotter.add_mesh(data, color=item.color, opacity=item.opacity, specular=0.15, smooth_shading=False)
        edges = data.extract_feature_edges(
            feature_angle=_EDGE_ANGLE_DEGREES, boundary_edges=False, non_manifold_edges=False, manifold_edges=False
        )
        if edges.n_points:
            plotter.add_mesh(edges, color="#303030", line_width=1.0)
    plotter.view_vector(direction, viewup=(0.0, 0.0, 1.0))  # pyright: ignore[reportArgumentType, reportCallIssue]  # typed as unbound
    plotter.enable_parallel_projection()  # pyright: ignore[reportArgumentType, reportCallIssue]  # typed as unbound
    plotter.reset_camera()  # pyright: ignore[reportArgumentType, reportCallIssue]  # typed as unbound
    plotter.camera.zoom(_ZOOM)
    plotter.reset_camera_clipping_range()
    image = numpy.asarray(plotter.screenshot(return_img=True), dtype=numpy.uint8)
    plotter.close()
    return image
