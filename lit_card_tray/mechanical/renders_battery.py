# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false
# (matplotlib, pyvista and shapely ship incomplete type information; this file only calls them)
"""Pictures of the battery bay with its tongue and lead, and of what can be seen through the grille of the deck."""

import math
import pathlib

from lit_card_tray import constants
from lit_card_tray.layout import controller_tray
from lit_card_tray.mechanical import controller_parts, mesh_models, render_core, renders_controller, renders_lead, solids
from lit_card_tray.mechanical import models as mech_models

RENDER_NAMES: tuple[str, ...] = ("battery_bay", "controller_deck")
"""File stems (without .png) of the pictures of the battery bay and the deck, in drawing order."""

_DISTANCE: float = 500.0
_PLAYER_DISTANCE_X: float = 400.0
_PLAYER_HEIGHT: float = 350.0
"""Where the player's eye is from the deck: this far in front of the tray and this far above the deck."""

_REAR: tuple[float, float, float] = (-1.0, 0.55, 0.55)
_SIDE: tuple[float, float, float] = (0.18, 1.0, 0.18)
_BELOW: tuple[float, float, float] = (0.35, 0.5, -1.0)
_ROUTE: tuple[float, float, float] = (-0.75, 1.0, 0.35)
_END: tuple[float, float, float] = (-0.25, 1.0, 0.2)
_BEHIND_ANGLE: float = 33.0
"""Angle from vertical of the view of the deck from behind the back wall of the box."""
_PANEL_WINDOW: tuple[int, int] = (1500, 1250)
_PANEL_FIGURE: tuple[float, float] = (16.0, 21.0)
_DECK_WINDOW: tuple[int, int] = (1300, 1500)
_DECK_FIGURE: tuple[float, float] = (18.0, 9.0)


def render_all(items: list[mesh_models.PartMesh], render_dir: pathlib.Path) -> dict[str, mech_models.RenderRecord]:
    """Draw both pictures from the parts of the controller tray; the result maps file stems to what each picture shows."""
    scene = [item for item in renders_lead.on_insert(items) if item.name not in controller_parts.UNDRAWN_NAMES]
    records = [
        render_battery_bay(scene, render_dir / f"{RENDER_NAMES[0]}.png"),
        render_deck(scene, render_dir / f"{RENDER_NAMES[1]}.png"),
    ]
    return dict(zip(RENDER_NAMES, records, strict=True))


def render_battery_bay(items: list[mesh_models.PartMesh], path: pathlib.Path) -> mech_models.RenderRecord:
    """The bay without and with the pack, the +Y side, the tongue from below, the route of the lead and the +Y end."""
    end = renders_controller.back_end(items)
    middle = _named(end, (controller_parts.PART_MIDDLE_BODY,))
    loaded = _named(end, (controller_parts.PART_MIDDLE_BODY, controller_parts.PART_BATTERY, controller_parts.PART_BATTERY_LEAD))
    route = _named(
        items,
        (
            controller_parts.PART_BATTERY, controller_parts.PART_BATTERY_LEAD, controller_parts.PART_PLUG,
            *controller_parts.POWERBOOST_NAMES, controller_parts.PART_POWERBOOST_SCREWS,
        ),
    )
    pack = _named(items, (controller_parts.PART_BATTERY, controller_parts.PART_BATTERY_LEAD))
    up = (0.0, 0.0, 1.0)
    below = _without(loaded, controller_parts.PART_BATTERY_LEAD)
    views = (
        (middle, _REAR, up), (loaded, _REAR, up), (end, _SIDE, up), (below, _BELOW, render_core.UNDER_UP),
        (route, _ROUTE, up), (pack, _END, up),
    )
    titles = [
        "Middle piece from behind, empty: slanted hole through both side walls, cradle",
        "Middle piece from behind with the pack in its hole",
        "+Y side from outside: pack end, tongue lip, finger scoop, wires into the lead notch",
        "From below: the tongue in its channel, under the pack",
        "Tray pieces not drawn: the wires from the pack end to the plug at the PowerBoost",
        "The +Y end of the pack: wires out at one flat, across the insert, round the other",
    ]
    shots = [
        mesh_models.Shot(items=shown, view=render_core.fitted_view(shown, direction, _PANEL_WINDOW, up), window=_PANEL_WINDOW)
        for shown, direction, up in views
    ]
    return render_core.compose(shots, titles, path, (2, 2, 2), (1.0, 1.0, 1.0), _PANEL_FIGURE)


def render_deck(items: list[mesh_models.PartMesh], path: pathlib.Path) -> mech_models.RenderRecord:
    """The deck straight from above, from the direction of a player and from behind, with everything under it in place."""
    end = renders_controller.back_end(items)
    deck = renders_controller.clipped(
        end, (-solids.UNBOUNDED, controller_tray.slant_front_x(constants.WALL_TOP_Z)),
    )
    from_vertical = math.atan2(_PLAYER_DISTANCE_X, _PLAYER_HEIGHT)
    behind = math.radians(_BEHIND_ANGLE)
    views = (
        ((0.0, 0.0, 1.0), (0.0, 1.0, 0.0)),
        ((math.sin(from_vertical), 0.0, math.cos(from_vertical)), (0.0, 0.0, 1.0)),
        ((-math.sin(behind), 0.0, math.cos(behind)), (0.0, 0.0, 1.0)),
    )
    titles = [
        "Straight from above (the back end is on the left)",
        f"As a player sees it: from the front, {math.degrees(from_vertical):.0f} degrees from vertical",
        f"From behind the back wall of the box, {_BEHIND_ANGLE:.0f} degrees from vertical",
    ]
    shots: list[mesh_models.Shot] = []
    for direction, up in views:
        # The camera is fitted to the deck alone; everything under it stays in the scene.
        view = render_core.fitted_view(deck, direction, _DECK_WINDOW, up)
        shots.append(mesh_models.Shot(items=end, view=view, window=_DECK_WINDOW))
    title = (
        "The deck with the electronics in place. From above and from the front the slits show nothing under the deck, "
        "from behind they are open.\nThrough the USB opening the PowerBoost with its connector is seen."
    )
    return render_core.compose(shots, titles, path, (3,), (1.0,), _DECK_FIGURE, title)


###### PRIVATE ######


def _named(items: list[mesh_models.PartMesh], names: tuple[str, ...]) -> list[mesh_models.PartMesh]:
    return [item for item in items if item.name in names]


def _without(items: list[mesh_models.PartMesh], name: str) -> list[mesh_models.PartMesh]:
    return [item for item in items if item.name != name]
