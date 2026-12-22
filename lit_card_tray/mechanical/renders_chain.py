# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false
# (matplotlib, pyvista and shapely ship incomplete type information; this file only calls them)
"""Render of the chain connectors: the back ends of three neighbouring rows, seen from the box wall at the driver end."""

import pathlib

from lit_card_tray import constants
from lit_card_tray.mechanical import mesh_models, parts, render_core
from lit_card_tray.mechanical import models as mech_models

ROWS_SHOWN: int = 3
"""Number of neighbouring rows drawn side by side (the middle one at Y 0)."""

_ROW_SHIFTS_Y: tuple[float, ...] = (-constants.ROW_PITCH, 0.0, constants.ROW_PITCH)
_PIECE_NAMES: tuple[str, ...] = (
    parts.tray_part_name(parts.pieces()[0], mech_models.TraySelector.BODY),
    parts.PART_DRIVER_BOARD,
    parts.PART_DRIVER_COMPONENTS,
    parts.PART_CHAIN_SOCKET,
    parts.PART_CHAIN_HEADER,
    parts.PART_DRIVER_INSERTS,
    parts.PART_DRIVER_SCREWS,
)
_OVERVIEW_DIRECTION: tuple[float, float, float] = (-1.0, -0.12, 0.28)
_OVERVIEW_FOCAL: tuple[float, float, float] = (3.0, 0.0, 28.0)
_OVERVIEW_DISTANCE: float = 400.0
_OVERVIEW_SCALE: float = 33.0
_OVERVIEW_WINDOW: tuple[int, int] = (3000, 1000)
_JOINT_DIRECTION: tuple[float, float, float] = (-1.0, 0.45, 0.3)
_JOINT_FOCAL: tuple[float, float, float] = (3.0, -constants.ROW_PITCH / 2, 26.0)
_JOINT_SCALE: float = 20.0
_JOINT_WINDOW: tuple[int, int] = (1500, 1100)
_FIGURE_SIZE: tuple[float, float] = (20.0, 14.0)
_HEIGHT_RATIOS: tuple[float, float] = (1.0, 1.1)
_TITLES: tuple[str, str] = (
    f"Back ends of {ROWS_SHOWN} neighbouring rows ({constants.ROW_PITCH:.2f} mm apart), seen from the box wall at the driver end: "
    "each driver board has a socket and a pin header on its component side",
    "Junction of two rows: the header pins of one row reach through the notches of both side walls into the socket of the next row",
)


def render_chain_connectors(items: list[mesh_models.PartMesh], path: pathlib.Path) -> mech_models.RenderRecord:
    """Three back tray halves with their driver boards and chain connectors, side by side at the row pitch."""
    scene = [
        render_core.shifted(item, 0.0, 0.0, shift_y)
        for shift_y in _ROW_SHIFTS_Y
        for item in items
        if item.name in _PIECE_NAMES
    ]
    overview = mech_models.View(
        focal=_OVERVIEW_FOCAL, direction=_OVERVIEW_DIRECTION, distance=_OVERVIEW_DISTANCE, parallel_scale=_OVERVIEW_SCALE
    )
    junction = mech_models.View(
        focal=_JOINT_FOCAL, direction=_JOINT_DIRECTION, distance=_OVERVIEW_DISTANCE, parallel_scale=_JOINT_SCALE
    )
    shots = [
        mesh_models.Shot(items=scene, view=overview, window=_OVERVIEW_WINDOW),
        mesh_models.Shot(items=scene, view=junction, window=_JOINT_WINDOW),
    ]
    return render_core.compose(shots, list(_TITLES), path, (1, 1), _HEIGHT_RATIOS, _FIGURE_SIZE)
