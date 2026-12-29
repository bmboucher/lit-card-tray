# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false
# (matplotlib, pyvista and shapely ship incomplete type information; this file only calls them)
"""Pictures of the three pieces of the controller tray with its boards, and of all seven trays as they stand in the box."""

import pathlib

from lit_card_tray import constants
from lit_card_tray.layout import controller_tray
from lit_card_tray.mechanical import (
    controller_parts,
    mesh_models,
    parts,
    render_core,
    renders_lead,
    section_controller,
    section_program_header,
    solids,
)
from lit_card_tray.mechanical import models as mech_models

RENDER_NAMES: tuple[str, ...] = (
    "controller_tray",
    "controller_tray_top",
    "controller_tray_exploded",
    "controller_panel",
    "section_controller",
    "controller_program_header",
    "box_seven_trays",
)
"""File stems (without .png) of the pictures of the controller tray, in drawing order."""

_END_X: float = 62.0
"""The views of the back end show the tray up to this X."""

_UP: tuple[float, float, float] = (0.0, 0.0, 1.0)
_PANEL_WINDOW: tuple[int, int] = (1500, 1250)
_PANEL_FIGURE: tuple[float, float] = (16.0, 14.5)
_FRONT_ABOVE: tuple[float, float, float] = (0.75, 0.55, 0.6)
_BEHIND: tuple[float, float, float] = (-1.0, 0.3, 0.3)
_PLUS_Y_SIDE: tuple[float, float, float] = (0.12, 1.0, 0.12)
_CUT: tuple[float, float, float] = (0.25, -1.0, 0.15)
_PANEL_FRONT: tuple[float, float, float] = (1.0, -0.4, -0.35)
_PANEL_BACK: tuple[float, float, float] = (-1.0, -0.3, 0.2)
_TOP_DIRECTION: tuple[float, float, float] = (0.0, 0.0, 1.0)
_TOP_UP: tuple[float, float, float] = (0.0, 1.0, 0.0)
_TOP_WINDOW: tuple[int, int] = (3000, 800)
_EXPLODE_BACK_DX: float = -90.0
_EXPLODE_FRONT_DX: float = 30.0
_EXPLODE_SCREW_DX: float = -40.0
"""Further move of the joint screws behind the back piece."""

_EXPLODE_LOWER_SCREW_DZ: float = -25.0
"""How far the lower joint screws are drawn below the middle piece."""
_EXPLODE_DIRECTION: tuple[float, float, float] = (-0.5, 0.65, 0.55)
_EXPLODE_WINDOW: tuple[int, int] = (2600, 1500)
_BOX_DIRECTION: tuple[float, float, float] = (-0.55, 0.0, 0.85)
_BOX_DISTANCE: float = 1500.0
_BOX_SCALE: float = 180.0
_BOX_WINDOW: tuple[int, int] = (2600, 1850)
_BOX_HIDDEN_KINDS: set[mech_models.PartKind] = {mech_models.PartKind.BOX, mech_models.PartKind.LID}
_BOARD_NAMES: tuple[str, ...] = (
    *controller_parts.BOARD_PART_NAMES,
    controller_parts.PART_SCREWS,
    *controller_parts.POWERBOOST_NAMES,
    controller_parts.PART_POWERBOOST_SCREWS,
)
"""The two boards with what is on them and their screws."""
_FITTING_NAMES: tuple[str, ...] = (controller_parts.PART_BUTTON, controller_parts.PART_SENSOR)
_INSERT_NAMES: tuple[str, ...] = (
    controller_parts.PART_INSERTS,
    controller_parts.PART_POWERBOOST_INSERTS,
    controller_parts.PART_LOWER_JOINT_INSERTS,
)


def render_all(
    controller_items: list[mesh_models.PartMesh], row_items: list[mesh_models.PartMesh], render_dir: pathlib.Path
) -> dict[str, mech_models.RenderRecord]:
    """Write the pictures of the controller tray and of the seven trays; return what each shows, by file stem."""
    everything = renders_lead.on_insert(controller_items)
    items = [item for item in everything if item.name not in controller_parts.UNDRAWN_NAMES]
    paths = {name: render_dir / f"{name}.png" for name in RENDER_NAMES}
    records = [
        render_controller_tray(items, paths["controller_tray"]),
        render_controller_tray_top(items, paths["controller_tray_top"]),
        render_exploded(items, paths["controller_tray_exploded"]),
        render_panel(items, paths["controller_panel"]),
        section_controller.draw(items, paths["section_controller"]),
        section_program_header.draw(everything, paths["controller_program_header"]),
        render_seven_trays(items, row_items, paths["box_seven_trays"]),
    ]
    return {name: record for name, record in zip(RENDER_NAMES, records, strict=True)}


def render_controller_tray(items: list[mesh_models.PartMesh], path: pathlib.Path) -> mech_models.RenderRecord:
    """The assembled back end from the front, from behind, from the +Y side and cut along the button."""
    back = back_end(items)
    views = ((back, _FRONT_ABOVE), (back, _BEHIND), (back, _PLUS_Y_SIDE), (_cut_along_button(items), _CUT))
    titles = [
        "From the front and above: deck with the grille, slanted wall, start of the card bin",
        "From behind: controller board on its lugs, the two holes of the joint screws above it",
        "The +Y side: inlet slots, end of the battery pack, wires, tongue; seam under the deck",
        "Cut along the axis of the button, seen from -Y: boards, button body, pack, slanted wall",
    ]
    shots = _panel_shots(views)
    return render_core.compose(shots, titles, path, (2, 2), (1.0, 1.0), _PANEL_FIGURE)


def render_controller_tray_top(items: list[mesh_models.PartMesh], path: pathlib.Path) -> mech_models.RenderRecord:
    """The whole assembled controller tray straight from above."""
    title = (
        "The controller tray straight from above (the back end is on the left): the deck with button, light sensor,\n"
        "grille and USB opening, behind it the opening over the programming header, and one card bin"
    )
    view = render_core.fitted_view(items, _TOP_DIRECTION, _TOP_WINDOW, _TOP_UP)
    return render_core.save(mesh_models.Shot(items=items, view=view, window=_TOP_WINDOW), path, title=title)


def render_exploded(items: list[mesh_models.PartMesh], path: pathlib.Path) -> mech_models.RenderRecord:
    """The three pieces drawn apart along X, each with what is mounted in it."""
    moves = {
        controller_parts.PART_FRONT_BODY: _EXPLODE_FRONT_DX,
        controller_parts.PART_JOINT_SCREWS: _EXPLODE_BACK_DX + _EXPLODE_SCREW_DX,
        **{
            name: _EXPLODE_BACK_DX
            for name in (controller_parts.PART_BACK_BODY, *_BOARD_NAMES, *_FITTING_NAMES, *_INSERT_NAMES)
        },
    }
    left_out = (controller_parts.PART_BATTERY_LEAD, controller_parts.PART_PLUG)
    drops = {controller_parts.PART_LOWER_JOINT_SCREWS: _EXPLODE_LOWER_SCREW_DZ}
    scene = [
        render_core.shifted(item, moves.get(item.name, 0.0), drops.get(item.name, 0.0))
        for item in items
        if item.name not in left_out
    ]
    view = render_core.fitted_view(scene, _EXPLODE_DIRECTION, _EXPLODE_WINDOW)
    title = (
        f"The three pieces apart along X, seen from behind and the +Y side: back piece {-_EXPLODE_BACK_DX:.0f} mm back with both boards (the PowerBoost is behind the panel), "
        f"upper joint screws {-_EXPLODE_SCREW_DX:.0f} mm further back,\nmiddle piece in place with the battery pack, its lower "
        f"screws {-_EXPLODE_LOWER_SCREW_DZ:.0f} mm below it, front piece {_EXPLODE_FRONT_DX:.0f} mm forward (battery wires and "
        "plug not drawn)"
    )
    return render_core.save(mesh_models.Shot(items=scene, view=view, window=_EXPLODE_WINDOW), path, title=title)


def render_panel(items: list[mesh_models.PartMesh], path: pathlib.Path) -> mech_models.RenderRecord:
    """The back piece alone from both sides of its panel, with the boards and without them."""
    with_boards = _named(items, (controller_parts.PART_BACK_BODY, *_BOARD_NAMES, *_FITTING_NAMES, *_INSERT_NAMES))
    bare = _named(items, (controller_parts.PART_BACK_BODY, *_INSERT_NAMES))
    views = ((with_boards, _PANEL_FRONT), (with_boards, _PANEL_BACK), (bare, _PANEL_FRONT), (bare, _PANEL_BACK))
    titles = [
        "Front of the panel, from below the deck: PowerBoost on its bosses and lugs; button, sensor",
        "Back of the panel: controller board on its lugs, the programming header at its top edge",
        "Front without boards: PowerBoost bosses and lugs, two tenons, lower joint screw lugs",
        "Back of the panel without boards: lugs, screw holes, header pocket and opening",
    ]
    shots = _panel_shots(views)
    return render_core.compose(
        shots, titles, path, (2, 2), (1.0, 1.0), _PANEL_FIGURE, "The back piece alone: both faces of the panel are open"
    )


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
        focal=(constants.BOX_INNER_LENGTH / 2, 0.0, 0.0), direction=_BOX_DIRECTION, distance=_BOX_DISTANCE, up=_UP,
        parallel_scale=_BOX_SCALE,
    )
    title = (
        "The seven trays as they are lowered into the box as one block, seen from above the driver end (box not drawn):\n"
        "controller tray at the far left; the card row at the far right has no pin header"
    )
    return render_core.save(mesh_models.Shot(items=scene, view=view, window=_BOX_WINDOW), path, title=title)


def back_end(items: list[mesh_models.PartMesh]) -> list[mesh_models.PartMesh]:
    """The parts cut off at the X up to which the views of the back end show the tray."""
    return clipped(items, (-solids.UNBOUNDED, _END_X))


def clipped(
    items: list[mesh_models.PartMesh], x_range: solids.Range, y_range: solids.Range | None = None,
    z_range: solids.Range | None = None,
) -> list[mesh_models.PartMesh]:
    """What lies of the parts inside the given ranges."""
    result: list[mesh_models.PartMesh] = []
    for item in items:
        kept = solids.clip(solids.from_mesh(item.mesh), x_range=x_range, y_range=y_range, z_range=z_range)
        if not solids.is_empty(kept):
            result.append(mesh_models.PartMesh(spec=item.spec, mesh=solids.to_mesh(kept)))
    return result


###### PRIVATE ######


def _panel_shots(
    views: tuple[tuple[list[mesh_models.PartMesh], tuple[float, float, float]], ...],
) -> list[mesh_models.Shot]:
    return [
        mesh_models.Shot(items=shown, view=render_core.fitted_view(shown, direction, _PANEL_WINDOW), window=_PANEL_WINDOW)
        for shown, direction in views
    ]


def _named(items: list[mesh_models.PartMesh], names: tuple[str, ...]) -> list[mesh_models.PartMesh]:
    return [item for item in items if item.name in names]


def _cut_along_button(items: list[mesh_models.PartMesh]) -> list[mesh_models.PartMesh]:
    """The back end of the tray on the +Y side of the plane through the axis of the button."""
    cut_y = controller_tray.button_body().y_span.center
    return clipped(items, (-solids.UNBOUNDED, _END_X), (cut_y, solids.UNBOUNDED))
