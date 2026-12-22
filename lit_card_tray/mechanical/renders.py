# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false
# (matplotlib, pyvista and shapely ship incomplete type information; this file only calls them)
"""Off-screen 3D renders of the whole row (pyvista): assembly, top view and exploded view; entry point of all renders."""

import pathlib

import matplotlib.axes

from lit_card_tray import constants
from lit_card_tray.layout import profile
from lit_card_tray.mechanical import mesh_models, parts, render_core, renders_boards, renders_chain, renders_compartment, renders_tray, section_draw, style
from lit_card_tray.mechanical import models as mech_models

_WINDOW_WIDE: tuple[int, int] = (1800, 1300)
_WINDOW_TALL: tuple[int, int] = (2300, 2150)
_WINDOW_TOP: tuple[int, int] = (3000, 720)
_TOP_VIEW_HALF_HEIGHT_MM: float = 46.0
_TOP_ARROW_MARGIN_PX: float = 34.0
_TOP_TEXT_GAP_PX: float = 12.0
_TOP_FONT_SIZE: float = 9.0
_ARROW_LINE_WIDTH: float = 1.0
"""Line width of the dimension arrows of the top view."""
_TOP_VIEW_DISTANCE: float = 600.0
_TOP_VIEW_DIRECTION: tuple[float, float, float] = (0.0, 0.0, 1.0)
_TOP_VIEW_UP: tuple[float, float, float] = (0.0, 1.0, 0.0)
_ROW_VIEW_FOCAL_Z: float = 40.0
_ROW_VIEW_DIRECTION: tuple[float, float, float] = (0.5, -0.55, 0.7)
_ROW_VIEW_DISTANCE: float = 520.0
_EXPLODE_VIEW_DIRECTION: tuple[float, float, float] = (0.55, -1.0, 0.55)
_EXPLODE_VIEW_FOCAL_Z: float = 120.0
_EXPLODE_VIEW_DISTANCE: float = 1000.0
_EXPLODE_BOX_DZ: float = -45.0
_EXPLODE_LED_SCREW_DZ: float = -22.0
_EXPLODE_TRAY_DZ: float = 50.0
_EXPLODE_CARD_DZ: float = 150.0
_EXPLODE_LID_DZ: float = 215.0
_EXPLODE_DRIVER_DX: float = -70.0
_EXPLODE_DRIVER_SCREW_DX: float = -110.0
_EXPLODE_DRIVER_INSERT_DX: float = -30.0
_EXPLODE_LED_INSERT_DZ: float = 12.0
_EXPLODE_PIPE_TRAVEL: float = 62.0
"""How far the light pipes are lifted out of their slots, along the slot axis."""
_ROW_TITLE: str = f"Whole row, seen from the front and above (box walls and lid left out).\n{style.EMPTY_SLOTS_TEXT}"
_TOP_TITLE: str = (
    "Straight from above, without cards: decks, side walls and divider tops. "
    "The light pipes are under the leaning dividers and not visible."
)
_TRAY_KINDS: set[mech_models.PartKind] = {mech_models.PartKind.BODY, mech_models.PartKind.LIGHT_PIPE}


RENDER_NAMES: tuple[str, ...] = (
    "row_assembly",
    "row_top_view",
    "row_exploded",
    "row_underside",
    "driver_compartment",
    "tray_pieces_top",
    "tray_pieces_underside",
    "joint_detail",
    "detailed_boards",
    "chain_connectors",
)
"""File stems (without .png) of the ten 3D renders, in drawing order."""


def render_all(
    items: list[mesh_models.PartMesh], boards: mesh_models.DetailedBoards, render_dir: pathlib.Path
) -> dict[str, mech_models.RenderRecord]:
    """Write every 3D render of the assembly, the tray pieces and the boards; return what each shows, by file stem."""
    paths = {name: render_dir / f"{name}.png" for name in RENDER_NAMES}
    records = [
        render_row_assembly(items, paths["row_assembly"]),
        render_row_top_view(items, paths["row_top_view"]),
        render_row_exploded(items, paths["row_exploded"]),
        renders_compartment.render_underside(items, paths["row_underside"]),
        renders_compartment.render_driver_compartment(items, paths["driver_compartment"]),
        renders_tray.render_pieces_top(items, paths["tray_pieces_top"]),
        renders_tray.render_pieces_underside(items, paths["tray_pieces_underside"]),
        renders_tray.render_joint_detail(items, paths["joint_detail"]),
        renders_boards.render_detailed_boards(items, boards.pieces, paths["detailed_boards"]),
        renders_chain.render_chain_connectors(items, paths["chain_connectors"]),
    ]
    return {name: record for name, record in zip(RENDER_NAMES, records, strict=True)}


def render_row_assembly(items: list[mesh_models.PartMesh], path: pathlib.Path) -> mech_models.RenderRecord:
    """The full row with cards and the box floor, seen from the front and above; box walls and lid are left out."""
    visible = [item for item in items if item.kind != mech_models.PartKind.LID and item.name not in parts.BOX_WALL_NAMES]
    view = mech_models.View(
        focal=(constants.BOX_INNER_LENGTH / 2, 0.0, _ROW_VIEW_FOCAL_Z), direction=_ROW_VIEW_DIRECTION, distance=_ROW_VIEW_DISTANCE
    )
    return render_core.save(mesh_models.Shot(items=visible, view=view, window=_WINDOW_WIDE), path, title=_ROW_TITLE)


def render_row_top_view(items: list[mesh_models.PartMesh], path: pathlib.Path) -> mech_models.RenderRecord:
    """The tray seen straight from above without cards: decks, side walls and divider tops (the light pipes are under the leaning dividers)."""
    visible = [item for item in items if item.kind in _TRAY_KINDS]
    view = mech_models.View(
        focal=(constants.BOX_INNER_LENGTH / 2, 0.0, 0.0), direction=_TOP_VIEW_DIRECTION, distance=_TOP_VIEW_DISTANCE,
        up=_TOP_VIEW_UP, parallel_scale=_TOP_VIEW_HALF_HEIGHT_MM,
    )
    shot = mesh_models.Shot(items=visible, view=view, window=_WINDOW_TOP)
    return render_core.save(shot, path, _annotate_top_view, _TOP_TITLE)


def render_row_exploded(items: list[mesh_models.PartMesh], path: pathlib.Path) -> mech_models.RenderRecord:
    """Every part kind separated: box, LED screws, boards, tray with inserts, cards, lid; driver board and screws pulled out backwards."""
    scene = [_exploded(item) for item in items]
    view = mech_models.View(
        focal=(constants.BOX_INNER_LENGTH / 2 + _EXPLODE_DRIVER_DX / 2, 0.0, _EXPLODE_VIEW_FOCAL_Z),
        direction=_EXPLODE_VIEW_DIRECTION, distance=_EXPLODE_VIEW_DISTANCE,
    )
    shot = mesh_models.Shot(items=scene, view=view, window=_WINDOW_TALL)
    return render_core.save(shot, path, title=_exploded_title())


###### PRIVATE ######


def _exploded_title() -> str:
    """Title naming every move of the exploded view, from the ``_EXPLODE_*`` constants (up is +Z, back is -X)."""
    lines = [
        "Exploded view. Moves (up is +Z, back is toward the driver end):",
        f"box {-_EXPLODE_BOX_DZ:.0f} mm down; LED screws {-_EXPLODE_LED_SCREW_DZ:.0f} mm down; LED boards in place; "
        f"LED inserts {_EXPLODE_TRAY_DZ - _EXPLODE_LED_INSERT_DZ:.0f} mm up;",
        f"tray {_EXPLODE_TRAY_DZ:.0f} mm up; light pipes {_EXPLODE_PIPE_TRAVEL:.0f} mm out of their slots along the lean; "
        f"cards {_EXPLODE_CARD_DZ:.0f} mm up; lid {_EXPLODE_LID_DZ:.0f} mm up;",
        f"driver board with its chain connectors and parts {-_EXPLODE_DRIVER_DX:.0f} mm back; driver screws {-_EXPLODE_DRIVER_SCREW_DX:.0f} mm back; "
        f"driver inserts {-_EXPLODE_DRIVER_INSERT_DX:.0f} mm back and {_EXPLODE_TRAY_DZ:.0f} mm up.",
        style.EMPTY_SLOTS_TEXT,
    ]
    return "\n".join(lines)


def _exploded(item: mesh_models.PartMesh) -> mesh_models.PartMesh:
    """The part moved to its place in the exploded view."""
    shift_by_kind = {
        mech_models.PartKind.BOX: (0.0, _EXPLODE_BOX_DZ),
        mech_models.PartKind.LID: (0.0, _EXPLODE_LID_DZ),
        mech_models.PartKind.CARD: (0.0, _EXPLODE_CARD_DZ),
        mech_models.PartKind.BODY: (0.0, _EXPLODE_TRAY_DZ),
        mech_models.PartKind.LIGHT_PIPE: (
            -_EXPLODE_PIPE_TRAVEL * profile.lean_sin(), _EXPLODE_TRAY_DZ + _EXPLODE_PIPE_TRAVEL * profile.lean_cos()
        ),
    }
    shift_by_name = {
        parts.PART_DRIVER_INSERTS: (_EXPLODE_DRIVER_INSERT_DX, _EXPLODE_TRAY_DZ),
        parts.PART_DRIVER_SCREWS: (_EXPLODE_DRIVER_SCREW_DX, 0.0),
        **{name: (_EXPLODE_DRIVER_DX, 0.0) for name in (*parts.DRIVER_PART_NAMES, parts.PART_DRIVER_WIRES)},
        **{name: (0.0, _EXPLODE_TRAY_DZ - _EXPLODE_LED_INSERT_DZ) for name in _led_insert_names()},
    }
    if item.name in shift_by_name:
        dx, dz = shift_by_name[item.name]
    elif item.kind == mech_models.PartKind.SCREW:
        dx, dz = 0.0, _EXPLODE_LED_SCREW_DZ
    else:
        dx, dz = shift_by_kind.get(item.kind, (0.0, 0.0))
    return render_core.shifted(item, dx, dz)


def _led_insert_names() -> list[str]:
    return [parts.board_part_name(mech_models.PartKind.INSERT, board) for board in parts.boards()]


def _annotate_top_view(axes: "matplotlib.axes.Axes") -> None:
    """Dimension arrows under and beside the top view; the picture scale is known (parallel projection)."""
    width, height = _WINDOW_TOP
    pixels_per_mm = height / (2 * _TOP_VIEW_HALF_HEIGHT_MM)
    center_x = constants.BOX_INNER_LENGTH / 2

    def column(row_x: float) -> float:
        """Pixel column of a row X in the top view."""
        return width / 2 + (row_x - center_x) * pixels_per_mm

    below = height / 2 + constants.TRAY_WIDTH / 2 * pixels_per_mm + _TOP_ARROW_MARGIN_PX
    back_deck_end = max(point.x for point in profile.back_block_profile() if point.z == constants.WALL_TOP_Z)
    front_deck = profile.front_block_deck_span()
    spans = [
        (constants.TRAY_START_X, back_deck_end, f"back deck {section_draw.fmt(back_deck_end - constants.TRAY_START_X)}"),
        (
            back_deck_end, front_deck.start,
            f"{constants.SLOTS_PER_ROW - 1} divider tops, pitch {section_draw.fmt(constants.SLOT_PITCH)}",
        ),
        (front_deck.start, constants.TRAY_END_X, f"front deck {section_draw.fmt(front_deck.length)}"),
    ]
    for start, end, text in spans:
        _arrow(axes, (column(start), below), (column(end), below))
        axes.text(
            (column(start) + column(end)) / 2, below + _TOP_TEXT_GAP_PX, text, color=section_draw.DIMENSION_COLOR,
            fontsize=_TOP_FONT_SIZE, ha="center", va="top",
        )
    right = column(constants.TRAY_END_X) + _TOP_ARROW_MARGIN_PX
    half = constants.TRAY_WIDTH / 2 * pixels_per_mm
    _arrow(axes, (right, height / 2 - half), (right, height / 2 + half))
    axes.text(
        right + _TOP_TEXT_GAP_PX, height / 2, f"tray width {section_draw.fmt(constants.TRAY_WIDTH)}",
        color=section_draw.DIMENSION_COLOR, fontsize=_TOP_FONT_SIZE, va="center",
    )


def _arrow(axes: "matplotlib.axes.Axes", start: tuple[float, float], end: tuple[float, float]) -> None:
    axes.annotate(
        "", xy=end, xytext=start,
        arrowprops={"arrowstyle": "<|-|>", "color": section_draw.DIMENSION_COLOR, "linewidth": _ARROW_LINE_WIDTH, "shrinkA": 0, "shrinkB": 0},
    )
