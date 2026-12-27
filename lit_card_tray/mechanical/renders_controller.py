# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false
# (matplotlib, pyvista and shapely ship incomplete type information; this file only calls them)
"""Renders of the controller tray with its board, and of all seven trays as they stand in the box."""

import pathlib

from lit_card_tray import constants
from lit_card_tray.layout import controller_tray
from lit_card_tray.mechanical import controller_parts, mesh_models, parts, render_core, solids
from lit_card_tray.mechanical import models as mech_models

RENDER_NAMES: tuple[str, ...] = ("controller_tray", "controller_tray_top", "box_seven_trays")
"""File stems (without .png) of the renders of the controller tray, in drawing order."""

_BOARD_NAMES: tuple[str, ...] = (*controller_parts.BOARD_PART_NAMES, controller_parts.PART_SCREWS)
_BEHIND_DIRECTION: tuple[float, float, float] = (-1.0, -0.45, 0.3)
_CLOSED_SIDE_DIRECTION: tuple[float, float, float] = (-0.55, 1.0, 0.3)
_BEHIND_FOCAL: tuple[float, float, float] = (10.0, -3.0, 28.0)
_BEHIND_SCALE: float = 42.0
_CUT_DIRECTION: tuple[float, float, float] = (0.2, -1.0, 0.15)
_CUT_FOCAL: tuple[float, float, float] = (26.0, 0.0, 29.0)
_CUT_SCALE: float = 33.0
_CUT_END_X: float = 55.0
"""The cut view shows the back end of the tray up to this X."""
_DECK_DIRECTION: tuple[float, float, float] = (-0.5, -0.45, 0.75)
_DECK_FOCAL: tuple[float, float, float] = (18.0, -6.0, 46.0)
_DECK_SCALE: float = 45.0
_PANEL_DISTANCE: float = 400.0
_PANEL_WINDOW: tuple[int, int] = (1500, 1250)
_PANEL_FIGURE: tuple[float, float] = (16.0, 14.5)
_PIECE_GAP_X: float = 30.0
_WHOLE_DIRECTION: tuple[float, float, float] = (-0.5, -0.55, 0.7)
_WHOLE_FOCAL_Z: float = 14.0
_WHOLE_DISTANCE: float = 900.0
_WHOLE_SCALE: float = 120.0
_WHOLE_WINDOW: tuple[int, int] = (2600, 1600)
_BOX_DIRECTION: tuple[float, float, float] = (-0.55, 0.0, 0.85)
_BOX_UP: tuple[float, float, float] = (0.0, 0.0, 1.0)
_BOX_DISTANCE: float = 1500.0
_BOX_SCALE: float = 180.0
_BOX_WINDOW: tuple[int, int] = (2600, 1850)
_BOX_HIDDEN_KINDS: set[mech_models.PartKind] = {mech_models.PartKind.BOX, mech_models.PartKind.LID}
_PANEL_TITLES: tuple[str, ...] = (
    "Back end from behind: the board on the lugs, the pin header in the -Y notch",
    "The +Y side, toward the box wall: the pack, the tongue and the plug window",
    "Cut along the axis of the button: board, button body in the chamber, deck",
    "The deck: push button and light sensor toward the next tray, USB opening and vents",
)


def render_all(
    controller_items: list[mesh_models.PartMesh], row_items: list[mesh_models.PartMesh], render_dir: pathlib.Path
) -> dict[str, mech_models.RenderRecord]:
    """Write the renders of the controller tray and of the seven trays; return what each shows, by file stem."""
    paths = {name: render_dir / f"{name}.png" for name in RENDER_NAMES}
    records = [
        render_controller_tray(controller_items, paths["controller_tray"]),
        render_controller_tray_top(controller_items, paths["controller_tray_top"]),
        render_seven_trays(controller_items, row_items, paths["box_seven_trays"]),
    ]
    return {name: record for name, record in zip(RENDER_NAMES, records, strict=True)}


def render_controller_tray(items: list[mesh_models.PartMesh], path: pathlib.Path) -> mech_models.RenderRecord:
    """The back end of the controller tray from behind, from its closed side, cut along the button and from above."""
    scene = [item for item in items if item.name != controller_parts.PART_JOINTS]
    back = [item for item in scene if item.name != controller_parts.PART_FRONT_BODY]
    views = (
        (back, _BEHIND_DIRECTION, _BEHIND_FOCAL, _BEHIND_SCALE),
        (back, _CLOSED_SIDE_DIRECTION, _BEHIND_FOCAL, _BEHIND_SCALE),
        (_cut_open(scene), _CUT_DIRECTION, _CUT_FOCAL, _CUT_SCALE),
        (back, _DECK_DIRECTION, _DECK_FOCAL, _DECK_SCALE),
    )
    shots = [
        mesh_models.Shot(
            items=list(shown),
            view=mech_models.View(focal=focal, direction=direction, distance=_PANEL_DISTANCE, parallel_scale=scale),
            window=_PANEL_WINDOW,
        )
        for shown, direction, focal, scale in views
    ]
    return render_core.compose(shots, list(_PANEL_TITLES), path, (2, 2), (1.0, 1.0), _PANEL_FIGURE)


def render_controller_tray_top(items: list[mesh_models.PartMesh], path: pathlib.Path) -> mech_models.RenderRecord:
    """The whole controller tray from above, with the front piece drawn apart from the back piece."""
    scene = [
        render_core.shifted(item, _PIECE_GAP_X if item.name == controller_parts.PART_FRONT_BODY else 0.0, 0.0)
        for item in items
        if item.name != controller_parts.PART_JOINTS
    ]
    view = mech_models.View(
        focal=((constants.BOX_INNER_LENGTH + _PIECE_GAP_X) / 2, 0.0, _WHOLE_FOCAL_Z), direction=_WHOLE_DIRECTION,
        distance=_WHOLE_DISTANCE, parallel_scale=_WHOLE_SCALE,
    )
    title = (
        f"The controller tray: deck over the board, control chamber and battery bay, and one card bin (front piece moved "
        f"{_PIECE_GAP_X:.0f} mm along X)"
    )
    return render_core.save(mesh_models.Shot(items=scene, view=view, window=_WHOLE_WINDOW), path, title=title)


def render_seven_trays(
    controller_items: list[mesh_models.PartMesh], row_items: list[mesh_models.PartMesh], path: pathlib.Path
) -> mech_models.RenderRecord:
    """All seven trays at the row pitch, seen from above the driver end: the controller tray at the far left, the six card
    rows to its right, the farthest of them without a pin header."""
    regular_rows = constants.ROW_COUNT - 1
    middle = regular_rows / 2
    scene: list[mesh_models.PartMesh] = []
    for row in range(regular_rows):
        offset = (row - middle) * constants.ROW_PITCH
        scene += [
            render_core.shifted(item, 0.0, 0.0, offset)
            for item in row_items
            if item.kind not in _BOX_HIDDEN_KINDS and not (row == 0 and item.name == parts.PART_CHAIN_HEADER)
        ]
    scene += [render_core.shifted(item, 0.0, 0.0, middle * constants.ROW_PITCH) for item in controller_items]
    view = mech_models.View(
        focal=(constants.BOX_INNER_LENGTH / 2, 0.0, 0.0), direction=_BOX_DIRECTION, distance=_BOX_DISTANCE, up=_BOX_UP,
        parallel_scale=_BOX_SCALE,
    )
    title = (
        "The seven trays as they are lowered into the box as one block, seen from above the driver end (box not drawn):\n"
        "controller tray at the far left; the card row at the far right has no pin header"
    )
    return render_core.save(mesh_models.Shot(items=scene, view=view, window=_BOX_WINDOW), path, title=title)


###### PRIVATE ######


def _cut_open(items: list[mesh_models.PartMesh]) -> list[mesh_models.PartMesh]:
    """The back end of the tray and what is in it on the +Y side of the plane through the axis of the button."""
    cut_y = controller_tray.button_body().y_span.start
    result: list[mesh_models.PartMesh] = []
    for item in items:
        kept = solids.clip(solids.from_mesh(item.mesh), x_range=(-solids.UNBOUNDED, _CUT_END_X), y_range=(cut_y, solids.UNBOUNDED))
        if not solids.is_empty(kept):
            result.append(mesh_models.PartMesh(spec=item.spec, mesh=solids.to_mesh(kept)))
    return result
