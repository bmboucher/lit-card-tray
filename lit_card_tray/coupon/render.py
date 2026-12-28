"""Pictures of the insert fit coupon from above and from below, drawn with the project's shared off-screen renderer."""

import pathlib

import trimesh

from lit_card_tray import constants
from lit_card_tray.mechanical import mesh_models, render_core
from lit_card_tray.mechanical import models as mech_models

RENDER_DIR_NAME: str = "renders"
"""Folder of the pictures under the coupon's output folder."""

VIEWS: tuple[mech_models.PartPicture, ...] = (
    mech_models.PartPicture(
        suffix="top",
        direction=(0.0, -0.8, 1.0),
        up=(0.0, 0.0, 1.0),
        title="Insert fit coupon from the front and above: labels and horizontal holes",
    ),
    mech_models.PartPicture(
        suffix="bottom",
        direction=(0.0, -0.3, -1.0),
        up=(0.0, 1.0, 0.0),
        title="Insert fit coupon from below: holes on the bed and under the shelf",
    ),
)
"""The pictures: the camera direction and title of each, by file suffix."""

_PART_NAME: str = "coupon"
_WINDOW: tuple[int, int] = (1500, 1000)


def render_all(mesh: trimesh.Trimesh, render_dir: pathlib.Path) -> list[pathlib.Path]:
    """Write ``insert_fit_coupon_top.png`` and ``insert_fit_coupon_bottom.png``; return their paths."""
    paths: list[pathlib.Path] = []
    part = mesh_models.PartMesh(spec=mech_models.PartSpec(name=_PART_NAME, kind=mech_models.PartKind.BODY), mesh=mesh)
    for picture in VIEWS:
        view = render_core.fitted_view([part], picture.direction, _WINDOW, picture.up)
        path = render_dir / f"{constants.INSERT_COUPON_NAME}_{picture.suffix}.png"
        render_core.save_titled(mesh_models.Shot(items=[part], view=view, window=_WINDOW), path, picture.title)
        paths.append(path)
    return paths
