# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false
# (matplotlib ships incomplete type information; this file only calls it)
"""Render of the imported PCB meshes in place: both LED boards between the rails of the tray from below, and the driver board in its compartment."""

import pathlib

from lit_card_tray import constants
from lit_card_tray.mechanical import mesh_models, parts, render_core
from lit_card_tray.mechanical import models as mech_models

_NOT_SHOWN: set[mech_models.PartKind] = {mech_models.PartKind.BOX, mech_models.PartKind.LID, mech_models.PartKind.CARD}
_REPLACED_BY_IMPORT: frozenset[str] = frozenset(
    {
        *(
            parts.board_part_name(kind, board)
            for board in parts.boards()
            for kind in (
                mech_models.PartKind.LED_BOARD, mech_models.PartKind.LED, mech_models.PartKind.RESISTOR, mech_models.PartKind.PAD
            )
        ),
        *parts.DRIVER_PART_NAMES,
    }
)
_UNDER_DIRECTION: tuple[float, float, float] = (0.0, 0.12, -1.0)
_ROW_WINDOW: tuple[int, int] = (3000, 760)
_ROW_SCALE: float = 42.0
_END_WINDOW: tuple[int, int] = (1500, 1250)
_END_SCALE: float = 33.0
_END_FOCAL_X: float = 30.0
_END_DIRECTION: tuple[float, float, float] = (-0.35, 0.3, -1.0)
_FIGURE_SIZE: tuple[float, float] = (20.0, 14.0)
_HEIGHT_RATIOS: tuple[float, float] = (5.06, 8.0)
_COLUMNS_PER_ROW: tuple[int, ...] = (1, 2)


def render_detailed_boards(
    items: list[mesh_models.PartMesh], boards: list[mesh_models.PartMesh], path: pathlib.Path
) -> mech_models.RenderRecord:
    """The assembly with the imported KiCad meshes instead of the simple board models; cards and box are hidden."""
    kept = [item for item in items if item.name not in _REPLACED_BY_IMPORT and item.kind not in _NOT_SHOWN]
    scene = kept + boards
    shots = [
        mesh_models.Shot(items=scene, view=render_core.under_view(constants.BOX_INNER_LENGTH / 2, _UNDER_DIRECTION, _ROW_SCALE), window=_ROW_WINDOW),
        mesh_models.Shot(items=scene, view=render_core.under_view(_END_FOCAL_X, _END_DIRECTION, _END_SCALE), window=_END_WINDOW),
        mesh_models.Shot(items=scene, view=render_core.compartment_view(), window=render_core.COMPARTMENT_WINDOW),
    ]
    titles = [
        "Both LED boards (imported KiCad meshes) between the rails of the tray, from below; screw heads, seam links, wires; driver end on the left",
        "Back end from below and behind:\ndriver board and the back end of LED board A",
        "Driver board (imported) in its compartment, from behind: component side;\nthe socket and the pin header shown are the board model's own",
    ]
    return render_core.compose(shots, titles, path, _COLUMNS_PER_ROW, _HEIGHT_RATIOS, _FIGURE_SIZE)
