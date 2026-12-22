# pyright: reportUnknownMemberType=false
# (matplotlib ships incomplete type information; this file only calls it)
"""Pictures of the spacer seen from above and from below, drawn with the project's shared off-screen renderer."""

import pathlib

import matplotlib.pyplot
import trimesh

from lit_card_tray import constants
from lit_card_tray.jig import models
from lit_card_tray.mechanical import mesh_models, render_core
from lit_card_tray.mechanical import models as mech_models

RENDER_DIR_NAME: str = "renders"
"""Folder of the pictures under the spacer's output folder."""

VIEWS: tuple[models.SpacerView, ...] = (
    models.SpacerView(suffix="top", direction=(0.0, -0.35, 1.0), title="Spacer seen from above (pocket side)"),
    models.SpacerView(suffix="bottom", direction=(0.0, -0.35, -1.0), title="Spacer seen from below (jig PCB side)"),
)
"""The pictures: the camera direction and title of each, by file suffix."""

_PART_NAME: str = "spacer"
_VIEW_DISTANCE: float = 500.0
_VIEW_HALF_HEIGHT: float = 30.0
"""Half the height in millimetres of the picture (the view is parallel)."""
_WINDOW: tuple[int, int] = (1500, 1000)
_UP: tuple[float, float, float] = (0.0, 1.0, 0.0)
_FIGURE_DPI: int = 150
_TITLE_SIZE: float = 13.0
_TITLE_HEIGHT_INCHES: float = 0.5


def render_all(mesh: trimesh.Trimesh, render_dir: pathlib.Path) -> list[pathlib.Path]:
    """Write ``test_jig_spacer_top.png`` and ``test_jig_spacer_bottom.png``; return their paths."""
    paths: list[pathlib.Path] = []
    part = mesh_models.PartMesh(spec=mech_models.PartSpec(name=_PART_NAME, kind=mech_models.PartKind.BODY), mesh=mesh)
    center = tuple(float(value) for value in mesh.bounds.mean(axis=0))
    for spacer_view in VIEWS:
        view = mech_models.View(
            focal=(center[0], center[1], center[2]),
            direction=spacer_view.direction,
            distance=_VIEW_DISTANCE,
            up=_UP,
            parallel_scale=_VIEW_HALF_HEIGHT,
        )
        path = render_dir / f"{constants.TEST_JIG_SPACER_NAME}_{spacer_view.suffix}.png"
        _save(mesh_models.Shot(items=[part], view=view, window=_WINDOW), path, spacer_view.title)
        paths.append(path)
    return paths


###### PRIVATE ######


def _save(shot: mesh_models.Shot, path: pathlib.Path, title: str) -> None:
    """Write the picture under its title. There is no legend: the picture shows one part, and the shared legend would
    name it a tray body."""
    path.parent.mkdir(parents=True, exist_ok=True)
    image = render_core.screenshot(shot)
    width = image.shape[1] / _FIGURE_DPI
    height = image.shape[0] / _FIGURE_DPI
    total = height + _TITLE_HEIGHT_INCHES
    figure = matplotlib.pyplot.figure(figsize=(width, total), dpi=_FIGURE_DPI)
    axes = figure.add_axes((0.0, 0.0, 1.0, height / total))
    axes.imshow(image)
    axes.axis("off")
    axes.set_title(title, fontsize=_TITLE_SIZE)
    figure.savefig(path, dpi=_FIGURE_DPI, facecolor="white")
    matplotlib.pyplot.close(figure)
