# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false
# (matplotlib, pyvista and shapely ship incomplete type information; this file only calls them)
"""Renders of the printed pieces (they stand on their rails): top view, underside views, and the keyed joint of the two halves."""

import pathlib

import matplotlib.axes
import numpy
import numpy.typing as npt

from lit_card_tray import constants, models
from lit_card_tray.layout import joints
from lit_card_tray.mechanical import mesh_models, render_core
from lit_card_tray.mechanical import models as mech_models

_BODY_KINDS: set[mech_models.PartKind] = {mech_models.PartKind.BODY, mech_models.PartKind.LIGHT_PIPE}
_PIECE_GAP_X: float = 30.0
_JOINT_GAP_X: float = 22.0
_TOP_WINDOW: tuple[int, int] = (2800, 1500)
_TOP_DIRECTION: tuple[float, float, float] = (-0.5, -0.3, 0.8)
_TOP_UP: tuple[float, float, float] = (0.0, 1.0, 0.0)
_TOP_DISTANCE: float = 900.0
_TOP_SCALE: float = 112.0
_TOP_FOCAL_Z: float = 14.0
_TOP_TITLE: str = (
    f"The two printed halves of the tray as printed, standing on their rails (front half moved {_PIECE_GAP_X:.0f} mm along X): "
    "body with its rails, and light pipes"
)
_UNDER_DIRECTION: tuple[float, float, float] = (0.0, 0.12, -1.0)
_OVERVIEW_WINDOW: tuple[int, int] = (2800, 1300)
_OVERVIEW_SCALE: float = 80.0
_CLOSEUP_WINDOW: tuple[int, int] = (1100, 900)
_CLOSEUP_SCALE: float = 38.0
_UNDER_FIGURE: tuple[float, float] = (18.0, 12.0)
_UNDER_ROW_RATIOS: tuple[float, float] = (1.0, 0.6)
_UNDER_COLUMNS_PER_ROW: tuple[int, ...] = (1, 3)
_BACK_END_FOCAL_X: float = 26.0
_FRONT_END_FOCAL_X: float = 262.0
_OBLIQUE_DIRECTION: tuple[float, float, float] = (0.55, -0.8, 0.55)
_OBLIQUE_FOCAL_Z: float = 24.0
_OBLIQUE_SCALE: float = 88.0
_FACE_FROM_BACK: tuple[float, float, float] = (-0.8, -0.35, 0.45)
_FACE_FROM_FRONT: tuple[float, float, float] = (0.8, -0.35, 0.45)
_FACE_FOCAL_Z: float = 25.0
_JOINT_VIEW_DISTANCE: float = 400.0
_JOINT_SCALE: float = 42.0
_RAIL_DIRECTION: tuple[float, float, float] = (0.25, -1.0, -0.45)
_RAIL_FOCAL_Z: float = 3.0
_RAIL_SCALE: float = 38.0
_SUPPORT_TEXT: str = "floor between the rails:\nprinted on support"
_SUPPORT_FONT_SIZE: float = 11.0
_SUPPORT_COLOR: str = "yellow"
_SUPPORT_BOX_ALPHA: float = 0.6
_JOINT_FIGURE: tuple[float, float] = (16.0, 11.8)
_JOINT_COLUMNS_PER_ROW: tuple[int, ...] = (2, 2)
_JOINT_ROW_RATIOS: tuple[float, float] = (1.0, 1.0)


def render_pieces_top(items: list[mesh_models.PartMesh], path: pathlib.Path) -> mech_models.RenderRecord:
    """The two printed halves as printed: each body (with its rails) and its light pipes, standing on the rails."""
    scene = _print_scene(items)
    view = mech_models.View(
        focal=(_scene_center_x(scene), 0.0, _TOP_FOCAL_Z), direction=_TOP_DIRECTION, distance=_TOP_DISTANCE,
        up=_TOP_UP, parallel_scale=_TOP_SCALE,
    )
    return render_core.save(mesh_models.Shot(items=scene, view=view, window=_TOP_WINDOW), path, title=_TOP_TITLE)


def render_pieces_underside(items: list[mesh_models.PartMesh], path: pathlib.Path) -> mech_models.RenderRecord:
    """The pieces from below: an overview and close-ups of the back end, the joint and the front end."""
    scene = _print_scene(items)
    joint_x = joints.split_x() + _PIECE_GAP_X / 2
    overview = render_core.under_view(_scene_center_x(scene), _UNDER_DIRECTION, _OVERVIEW_SCALE)
    closeups = [
        render_core.under_view(focal_x, _UNDER_DIRECTION, _CLOSEUP_SCALE) for focal_x in (_BACK_END_FOCAL_X, joint_x, _FRONT_END_FOCAL_X)
    ]
    shots = [mesh_models.Shot(items=scene, view=overview, window=_OVERVIEW_WINDOW)]
    shots += [mesh_models.Shot(items=scene, view=closeup, window=_CLOSEUP_WINDOW) for closeup in closeups]
    titles = [
        f"Underside of the two halves (driver end on the left; front half moved {_PIECE_GAP_X:.0f} mm along X): "
        "the rails, the foot blocks, the lugs that reach the box floor, and the cut through the rails",
        "Back end of the back half:\ndriver compartment, hollow, LED cavities, foot blocks, lugs",
        "Joint: key of the back half (left),\nsocket of the front half (right), cut through the rails",
        "Front end of the front half:\nLED cavities, front block",
    ]
    centers = [_scene_center_x([item for item in scene if item.spec.piece == piece]) for piece in models.PieceId]
    window_width, window_height = _OVERVIEW_WINDOW
    pixels_per_mm = window_height / (2 * _OVERVIEW_SCALE)
    middle = _scene_center_x(scene)

    def label_support(axes: "matplotlib.axes.Axes") -> None:
        """Name the floor between the rails on each half."""
        for center in centers:
            axes.text(
                window_width / 2 + (center - middle) * pixels_per_mm, window_height / 2, _SUPPORT_TEXT, ha="center", va="center",
                fontsize=_SUPPORT_FONT_SIZE, color="black", bbox={"facecolor": _SUPPORT_COLOR, "alpha": _SUPPORT_BOX_ALPHA},
            )

    return render_core.compose(
        shots, titles, path, _UNDER_COLUMNS_PER_ROW, _UNDER_ROW_RATIOS, _UNDER_FIGURE, annotations={0: label_support}
    )


def render_joint_detail(items: list[mesh_models.PartMesh], path: pathlib.Path) -> mech_models.RenderRecord:
    """The keyed joint of the two halves: halves apart, the rails across the cut, and each joint face alone."""
    tray = [item for item in items if item.kind in _BODY_KINDS]
    apart = [render_core.shifted(item, _JOINT_GAP_X if item.spec.piece == models.PieceId.FRONT else 0.0, 0.0) for item in tray]
    back_only = [item for item in tray if item.spec.piece == models.PieceId.BACK]
    front_only = [item for item in tray if item.spec.piece == models.PieceId.FRONT]
    mid_x = joints.split_x()
    oblique = mech_models.View(
        focal=(mid_x + _JOINT_GAP_X / 2, 0.0, _OBLIQUE_FOCAL_Z), direction=_OBLIQUE_DIRECTION, distance=_JOINT_VIEW_DISTANCE,
        parallel_scale=_OBLIQUE_SCALE,
    )
    to_front = _face_view(mid_x, _FACE_FROM_BACK)
    to_back = _face_view(mid_x, _FACE_FROM_FRONT)
    rails = mech_models.View(
        focal=(mid_x, -constants.TRAY_WIDTH / 2, _RAIL_FOCAL_Z),
        direction=_RAIL_DIRECTION, distance=_JOINT_VIEW_DISTANCE, parallel_scale=_RAIL_SCALE,
    )
    shots = [
        mesh_models.Shot(items=apart, view=oblique, window=_CLOSEUP_WINDOW),
        mesh_models.Shot(items=tray, view=rails, window=_CLOSEUP_WINDOW),
        mesh_models.Shot(items=front_only, view=to_front, window=_CLOSEUP_WINDOW),
        mesh_models.Shot(items=back_only, view=to_back, window=_CLOSEUP_WINDOW),
    ]
    titles = [
        f"Tray halves {_JOINT_GAP_X:.0f} mm apart, seen from the side\n(back half left; keys in the wall ends)",
        "From below and outside: the cut and the keys\nrun through the rail and the side wall in one plane",
        "Front body, joint face seen from behind:\nsockets in both side walls",
        "Back body, joint face seen from the front:\nkeys in both side walls",
    ]
    return render_core.compose(shots, titles, path, _JOINT_COLUMNS_PER_ROW, _JOINT_ROW_RATIOS, _JOINT_FIGURE)


###### PRIVATE ######


def _print_scene(items: list[mesh_models.PartMesh]) -> list[mesh_models.PartMesh]:
    """Bodies and light pipes as printed (the pieces stand on their rails, Z 0 is the print bed); the front half moved along X."""
    return [
        render_core.shifted(item, _PIECE_GAP_X if item.spec.piece == models.PieceId.FRONT else 0.0, 0.0)
        for item in items
        if item.kind in _BODY_KINDS
    ]


def _scene_center_x(scene: list[mesh_models.PartMesh]) -> float:
    lows: list[float] = []
    highs: list[float] = []
    for item in scene:
        bounds: npt.NDArray[numpy.float64] = numpy.asarray(item.mesh.bounds)
        lows.append(float(bounds[0][0]))
        highs.append(float(bounds[1][0]))
    return (min(lows) + max(highs)) / 2


def _face_view(mid_x: float, direction: tuple[float, float, float]) -> mech_models.View:
    return mech_models.View(
        focal=(mid_x, 0.0, _FACE_FOCAL_Z), direction=direction, distance=_JOINT_VIEW_DISTANCE, parallel_scale=_JOINT_SCALE
    )
