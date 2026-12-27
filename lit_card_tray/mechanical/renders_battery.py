# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false
# (matplotlib, pyvista and shapely ship incomplete type information; this file only calls them)
"""Renders of the battery bay, its ledges and tongue, the plug window and the PowerBoost of the controller tray."""

import pathlib

from lit_card_tray import constants
from lit_card_tray.layout import battery_bay, controller_tray
from lit_card_tray.mechanical import controller_parts, mesh_models, render_core, solids
from lit_card_tray.mechanical import models as mech_models

RENDER_NAMES: tuple[str, ...] = ("battery_bay", "controller_deck")
"""File stems (without .png) of the renders of the battery bay and the PowerBoost, in drawing order."""

_END_X: float = 62.0
"""The views show the back end of the tray up to this X."""

_BELOW_START_X: float = 12.0
"""X from which the view from below shows the tray."""

_SECTION_CUT_Y: float = 12.0
"""Y of the cross-section of the cells, on the ledges and above the tongue."""

_PLUG_CUT_Z: float = 41.0
"""Z of the level cut through the socket of the PowerBoost and the plug."""

_BELOW_DIRECTION: tuple[float, float, float] = (-0.3, 0.7, -1.0)
_BELOW_FOCAL: tuple[float, float, float] = (35.0, 16.0, 6.0)
_BELOW_SCALE: float = 27.0
_BELOW_Z: float = 22.0
"""Height up to which the view from below shows the tray, so that the floor of the bay is seen."""
_SECTION_DIRECTION: tuple[float, float, float] = (0.0, -1.0, 0.0)
_SECTION_FOCAL: tuple[float, float, float] = (31.0, 0.0, 29.0)
_SECTION_SCALE: float = 33.0
_SIDE_DIRECTION: tuple[float, float, float] = (0.0, 1.0, 0.0)
_SIDE_FOCAL: tuple[float, float, float] = (31.0, 0.0, 28.0)
_SIDE_SCALE: float = 33.0
_LENGTH_DIRECTION: tuple[float, float, float] = (-1.0, 0.0, 0.0)
_LENGTH_FOCAL: tuple[float, float, float] = (35.0, 27.0, 8.0)
_LENGTH_SCALE: float = 11.0
_LEVEL_DIRECTION: tuple[float, float, float] = (0.0, 0.0, 1.0)
_LEVEL_UP: tuple[float, float, float] = (0.0, 1.0, 0.0)
_LEVEL_FOCAL: tuple[float, float, float] = (31.0, 8.0, 41.0)
_LEVEL_SCALE: float = 33.0
_DECK_DIRECTION: tuple[float, float, float] = (0.0, 0.0, 1.0)
_DECK_UP: tuple[float, float, float] = (0.0, 1.0, 0.0)
_DECK_FOCAL: tuple[float, float, float] = (31.0, 0.0, 56.0)
_DECK_SCALE: float = 37.0
_DISTANCE: float = 400.0
_PANEL_WINDOW: tuple[int, int] = (1500, 1250)
_PANEL_FIGURE: tuple[float, float] = (16.0, 21.0)
_DECK_WINDOW: tuple[int, int] = (1600, 1700)
_PANEL_TITLES: tuple[str, ...] = (
    "Cut across the bay (X/Z): round cells on both ledges, tongue below",
    "+Y side from outside: pack in its drawer, tongue, plug window",
    "+Y side without the pack",
    "From below, without the pack: V of the ledges, tongue, scoop",
    "Cut along the tongue (Y/Z): lip at the end of the lower cell",
    "Level cut at the socket: plug in the window",
)


def render_all(items: list[mesh_models.PartMesh], render_dir: pathlib.Path) -> dict[str, mech_models.RenderRecord]:
    """Draw both pictures from the parts of the controller tray; the result maps file stems to what each picture shows."""
    records = [
        render_battery_bay(items, render_dir / f"{RENDER_NAMES[0]}.png"),
        render_deck(items, render_dir / f"{RENDER_NAMES[1]}.png"),
    ]
    return dict(zip(RENDER_NAMES, records, strict=True))


def render_battery_bay(items: list[mesh_models.PartMesh], path: pathlib.Path) -> mech_models.RenderRecord:
    """Cuts across and along the bay, the +Y side with and without the battery, the tray from below and the plug."""
    scene = _back_end(items)
    without = [item for item in scene if item.name != controller_parts.PART_BATTERY]
    tongue_x = battery_bay.tongue_x_span().center
    along = _clipped(items, (tongue_x, _END_X), (-solids.UNBOUNDED, solids.UNBOUNDED))
    level = _clipped(items, (-solids.UNBOUNDED, _END_X), (-solids.UNBOUNDED, solids.UNBOUNDED), (0.0, _PLUG_CUT_Z))
    low = [
        item
        for item in _clipped(items, (_BELOW_START_X, _END_X), (-solids.UNBOUNDED, solids.UNBOUNDED), (-1.0, _BELOW_Z))
        if item.name != controller_parts.PART_BATTERY
    ]
    up = (0.0, 0.0, 1.0)
    views = (
        (_cut_at(scene, _SECTION_CUT_Y), _SECTION_DIRECTION, _SECTION_FOCAL, _SECTION_SCALE, up),
        (scene, _SIDE_DIRECTION, _SIDE_FOCAL, _SIDE_SCALE, up),
        (without, _SIDE_DIRECTION, _SIDE_FOCAL, _SIDE_SCALE, up),
        (low, _BELOW_DIRECTION, _BELOW_FOCAL, _BELOW_SCALE, render_core.UNDER_UP),
        (along, _LENGTH_DIRECTION, _LENGTH_FOCAL, _LENGTH_SCALE, up),
        (level, _LEVEL_DIRECTION, _LEVEL_FOCAL, _LEVEL_SCALE, _LEVEL_UP),
    )
    shots = [
        mesh_models.Shot(
            items=shown,
            view=mech_models.View(focal=focal, direction=direction, distance=_DISTANCE, parallel_scale=scale, up=view_up),
            window=_PANEL_WINDOW,
        )
        for shown, direction, focal, scale, view_up in views
    ]
    return render_core.compose(shots, list(_PANEL_TITLES), path, (2, 2, 2), (1.0, 1.0, 1.0), _PANEL_FIGURE)


def render_deck(items: list[mesh_models.PartMesh], path: pathlib.Path) -> mech_models.RenderRecord:
    """The deck from above."""
    view = mech_models.View(
        focal=_DECK_FOCAL, direction=_DECK_DIRECTION, distance=_DISTANCE, parallel_scale=_DECK_SCALE, up=_DECK_UP
    )
    title = (
        "The deck from above: vent slots and USB opening, sensor and button, block over the battery\n"
        f"bay up to X {controller_tray.bin_x_span().start:.2f}"
    )
    return render_core.save(mesh_models.Shot(items=_back_end(items), view=view, window=_DECK_WINDOW), path, title=title)


###### PRIVATE ######


def _back_end(items: list[mesh_models.PartMesh]) -> list[mesh_models.PartMesh]:
    return _clipped(items, (-solids.UNBOUNDED, _END_X), (-constants.TRAY_WIDTH, constants.TRAY_WIDTH))


def _cut_at(items: list[mesh_models.PartMesh], cut_y: float) -> list[mesh_models.PartMesh]:
    """What lies on the +Y side of the plane Y = ``cut_y``."""
    return _clipped(items, (-solids.UNBOUNDED, _END_X), (cut_y, solids.UNBOUNDED))


def _clipped(
    items: list[mesh_models.PartMesh], x_range: solids.Range, y_range: solids.Range, z_range: solids.Range | None = None
) -> list[mesh_models.PartMesh]:
    result: list[mesh_models.PartMesh] = []
    for item in items:
        if item.name == controller_parts.PART_JOINTS:
            continue
        kept = solids.clip(solids.from_mesh(item.mesh), x_range=x_range, y_range=y_range, z_range=z_range)
        if not solids.is_empty(kept):
            result.append(mesh_models.PartMesh(spec=item.spec, mesh=solids.to_mesh(kept)))
    return result
