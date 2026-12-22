# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false
# (matplotlib, pyvista and shapely ship incomplete type information; this file only calls them)
"""Renders of the row seen from below and of the driver compartment seen from behind."""

import pathlib

from lit_card_tray import constants
from lit_card_tray.mechanical import mesh_models, parts, render_core
from lit_card_tray.mechanical import models as mech_models

_NOT_UNDER: set[mech_models.PartKind] = {mech_models.PartKind.BOX, mech_models.PartKind.LID, mech_models.PartKind.CARD}
_UNDER_DIRECTION: tuple[float, float, float] = (0.0, 0.12, -1.0)
_OVERVIEW_WINDOW: tuple[int, int] = (3000, 760)
_OVERVIEW_SCALE: float = 42.0
_CLOSE_WINDOW: tuple[int, int] = (3000, 1300)
_CLOSE_SCALE: float = 40.0
_CLOSE_FOCAL_X: float = 55.0
_CLOSE_DIRECTION: tuple[float, float, float] = (-0.3, 0.25, -1.0)
_UNDER_FIGURE: tuple[float, float] = (20.0, 15.8)
_UNDER_ROW_RATIOS: tuple[float, float] = (5.06, 8.66)
_COMPARTMENT_FIGURE: tuple[float, float] = (16.0, 8.0)
_COMPARTMENT_KINDS: set[mech_models.PartKind] = {
    mech_models.PartKind.BODY, mech_models.PartKind.LIGHT_PIPE, mech_models.PartKind.DRIVER_BOARD,
    mech_models.PartKind.DRIVER_COMPONENT, mech_models.PartKind.CHAIN_CONNECTOR, mech_models.PartKind.INSERT, mech_models.PartKind.SCREW, mech_models.PartKind.PAD,
}
_HIDDEN_NAMES: tuple[str, ...] = (parts.PART_DRIVER_WIRES, parts.PART_CHAIN_JOINTS)
_BOARD_PART_NAMES: tuple[str, ...] = (*parts.DRIVER_PART_NAMES, parts.PART_DRIVER_SCREWS, parts.PART_DRIVER_WIRES)


def render_underside(items: list[mesh_models.PartMesh], path: pathlib.Path) -> mech_models.RenderRecord:
    """The row from below without the box: an overview and a close-up of the back end, where the wires reach the pads."""
    scene = [item for item in items if item.kind not in _NOT_UNDER]
    overview = render_core.under_view(constants.BOX_INNER_LENGTH / 2, _UNDER_DIRECTION, _OVERVIEW_SCALE)
    close = render_core.under_view(_CLOSE_FOCAL_X, _CLOSE_DIRECTION, _CLOSE_SCALE)
    shots = [
        mesh_models.Shot(items=scene, view=overview, window=_OVERVIEW_WINDOW),
        mesh_models.Shot(items=scene, view=close, window=_CLOSE_WINDOW),
    ]
    titles = [
        "Row from below (driver end on the left): rails of the tray, both LED boards with their screw heads, seam links, driver wires",
        "Back end from below and behind: driver compartment, wires through the hollow and the gaps in the rails to the pads of LED board A",
    ]
    return render_core.compose(shots, titles, path, (1, 1), _UNDER_ROW_RATIOS, _UNDER_FIGURE)


def render_driver_compartment(items: list[mesh_models.PartMesh], path: pathlib.Path) -> mech_models.RenderRecord:
    """The driver compartment from behind without the box wall: the board mounted, and the board removed."""
    scene = [item for item in items if item.kind in _COMPARTMENT_KINDS and item.name not in _HIDDEN_NAMES]
    bare = [item for item in scene if item.name not in _BOARD_PART_NAMES]
    view = render_core.compartment_view()
    window = render_core.COMPARTMENT_WINDOW
    shots = [mesh_models.Shot(items=scene, view=view, window=window), mesh_models.Shot(items=bare, view=view, window=window)]
    titles = [
        "Driver board screwed to the lugs, component side toward the back:\n"
        "socket and pin header lie in the notches of the side walls,\nthe header pins stand out of the side face",
        "Board removed: lugs with inserts, wire window, sloped ceiling over the compartment,\nconnector notches in both side walls, two solder reliefs (slots in the compartment wall)",
    ]
    return render_core.compose(shots, titles, path, (2,), (1.0,), _COMPARTMENT_FIGURE)
