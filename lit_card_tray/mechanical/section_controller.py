# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false
# (matplotlib and shapely ship incomplete type information; this file only calls them)
"""
Sections (planes Y = constant) of the back end of the controller tray: between the side walls with ten cards leaning on
the slanted wall under the lid line, inside the +Y side wall, and along one upper and one lower screw of the joint of back
and middle piece.
"""

import math
import pathlib

import matplotlib.axes
import matplotlib.patches
import matplotlib.pyplot as pyplot

from lit_card_tray import constants
from lit_card_tray.layout import battery_bay, controller_joint, controller_tray, powerboost
from lit_card_tray.mechanical import mesh_models, section_draw, section_labels, section_slicing, style
from lit_card_tray.mechanical import models as mech_models

_PLANE = mech_models.SectionPlane.XZ
_MIDDLE_CUT_Y: float = 0.0
_WALL_CUT_Y: float = 32.0
_CARD_PANEL_WINDOW: tuple[float, float, float, float] = (-1.0, -1.0, 63.0, 96.0)
_WALL_PANEL_WINDOW: tuple[float, float, float, float] = (-1.0, -1.0, 55.0, 58.0)
_SCREW_PANEL_WINDOW: tuple[float, float, float, float] = (3.0, 43.5, 19.0, 56.4)
_TEXT_ROOM_CARDS: tuple[float, float] = (-36.0, 92.0)
_TEXT_ROOM_WALL: tuple[float, float] = (-18.0, 80.0)
_TEXT_ROOM_SCREW: tuple[float, float] = (-4.0, 34.0)
_LOWER_PANEL_WINDOW: tuple[float, float, float, float] = (8.0, -1.5, 21.0, 17.0)
_TEXT_ROOM_LOWER: tuple[float, float] = (-2.0, 36.0)
_LOWER_PANEL_TOP: float = 17.0
_SCREW_PANEL_TOP: float = 61.0
"""Top of the joint panel, with room for its dimensions above the deck."""
_FIGURE_SIZE: tuple[float, float] = (17.0, 16.0)
_WIDTH_RATIOS: tuple[float, float] = (1.15, 1.0)
_LEGEND_COLUMNS: int = 8
_ANGLE_LINE_HEIGHT: float = 30.0
_ANGLE_ARC_RADIUS: float = 24.0
_ARC_STEPS: int = 16
_LINE_WIDTH: float = 1.0
_CARD_DISTANCE_Z: float = 66.0
"""Height of the arrow from the button axis to the rearmost card."""


def draw(items: list[mesh_models.PartMesh], path: pathlib.Path) -> mech_models.RenderRecord:
    """Draw the four sections into one picture and return what it shows."""
    figure, mosaic = pyplot.subplot_mosaic(
        [["cards", "wall"], ["cards", "screw"], ["cards", "lower"]], figsize=_FIGURE_SIZE, width_ratios=_WIDTH_RATIOS
    )
    cards_axes, wall_axes, screw_axes = mosaic["cards"], mosaic["wall"], mosaic["screw"]
    lower_axes = mosaic["lower"]
    screw_y = controller_joint.screw_positions()[0].row_y
    lower_y = controller_joint.lower_insert_holes()[0].y_span.start
    panels = (
        (cards_axes, _MIDDLE_CUT_Y, _CARD_PANEL_WINDOW, _TEXT_ROOM_CARDS,
         f"Cut at Y = 0, between the side walls, with {constants.PILE_CARD_COUNT} cards"),
        (wall_axes, _WALL_CUT_Y, _WALL_PANEL_WINDOW, _TEXT_ROOM_WALL, f"Cut at Y = {section_draw.fmt(_WALL_CUT_Y)}, inside the +Y side wall"),
        (screw_axes, screw_y, _SCREW_PANEL_WINDOW, _TEXT_ROOM_SCREW, f"Cut along the +Y upper joint screw, Y = {section_draw.fmt(screw_y)}"),
        (lower_axes, lower_y, _LOWER_PANEL_WINDOW, _TEXT_ROOM_LOWER, f"Cut along the +Y lower joint screw, Y = {section_draw.fmt(lower_y)}"),
    )
    cuts: list[list[mesh_models.SectionPiece]] = []
    for axes, cut_y, window, room, title in panels:
        pieces = section_draw.clipped(section_slicing.slice_parts(items, _PLANE, cut_y), window)
        cuts.append(pieces)
        section_draw.draw_pieces(axes, pieces, hatched=False)
        top = _SCREW_PANEL_TOP if axes is screw_axes else _LOWER_PANEL_TOP if axes is lower_axes else window[3]
        section_draw.setup_axes(axes, room, (window[1], top), "X (mm)", title, window=window)

    _annotate_cards(cards_axes, cuts[0])
    _annotate_wall(wall_axes, cuts[1])
    _annotate_screw(screw_axes, cuts[2])
    _annotate_lower_screw(lower_axes, cuts[3])
    kinds = section_labels.add_legend(
        figure, [piece for pieces in cuts for piece in pieces], _LEGEND_COLUMNS, (mech_models.PartKind.CARD,)
    )
    figure.tight_layout(rect=(0.0, 0.06, 1.0, 1.0))
    section_draw.save(figure, path)
    return mech_models.RenderRecord(name=path.stem, legend_kinds=kinds, visible_kinds=kinds)


###### PRIVATE ######


def _annotate_cards(axes: "matplotlib.axes.Axes", pieces: list[mesh_models.SectionPiece]) -> None:
    lean = controller_tray.lean_angle()
    foot, floor_z = constants.CONTROLLER_SLANT_FOOT_X, controller_tray.floor_top_z()
    height, thickness = constants.CARD_HEIGHT, constants.CARD_THICKNESS
    step = thickness / math.cos(lean)
    for index in range(constants.PILE_CARD_COUNT):
        back = foot + index * step
        top = (back - height * math.sin(lean), floor_z + height * math.cos(lean))
        front = (thickness * math.cos(lean), thickness * math.sin(lean))
        corners = [(back, floor_z), top, (top[0] + front[0], top[1] + front[1]), (back + front[0], floor_z + front[1])]
        axes.add_patch(matplotlib.patches.Polygon(corners, color=style.KIND_COLORS[mech_models.PartKind.CARD], linewidth=0.3))
    _projected_fittings(axes)

    # The lid, the gap under it and the distance of the card from the button.
    lid = constants.BOX_INNER_HEIGHT
    axes.axhline(lid, color="black", linewidth=_LINE_WIDTH)
    card = controller_tray.card_top_point()
    highest = lid - controller_tray.card_lid_gap()
    section_draw.note(axes, f"inside of the lid, Z {section_draw.fmt(lid)}", (-34.0, lid + 0.1))
    section_draw.dimension_remote(
        axes, (card.x + 2.0, highest), (card.x + 2.0, lid), f"gap {section_draw.fmt(lid - highest)}", (-34.0, lid - 7.0)
    )
    hole_x = controller_tray.deck_hole_x()
    section_draw.guide_line(axes, (hole_x, constants.WALL_TOP_Z), (hole_x, _CARD_DISTANCE_Z))
    section_draw.guide_line(axes, (card.x, _CARD_DISTANCE_Z), (card.x, card.z))
    section_draw.dimension_horizontal(
        axes, hole_x, card.x, _CARD_DISTANCE_Z, f"{section_draw.fmt(card.x - hole_x)}", text_dy=0.8
    )
    section_draw.note(axes, "button and sensor axes to the\ntop of the rearmost card, in plan", (-34.0, _CARD_DISTANCE_Z + 7.0))
    _angle_marker(axes, lean)
    _card_panel_labels(axes, pieces)


def _projected_fittings(axes: "matplotlib.axes.Axes") -> None:
    """Outlines of the button and the sensor, which lie beside the cut."""
    button = controller_tray.button_body()
    sensor = controller_tray.sensor_body()
    for rod, kind in ((button, mech_models.PartKind.BUTTON), (sensor, mech_models.PartKind.SENSOR)):
        half = rod.diameter / 2
        x_center = controller_tray.deck_hole_x()
        axes.add_patch(
            matplotlib.patches.Rectangle(
                (x_center - half, rod.z_span.start), rod.diameter, rod.z_span.length, fill=False,
                edgecolor=style.KIND_COLORS[kind], linestyle="--", linewidth=1.4, zorder=5,
            )
        )


def _angle_marker(axes: "matplotlib.axes.Axes", lean: float) -> None:
    base_x, base_z = constants.CONTROLLER_SLANT_FOOT_X, controller_tray.floor_top_z()
    color = section_draw.DIMENSION_COLOR
    axes.plot([base_x, base_x], [base_z, base_z + _ANGLE_LINE_HEIGHT], color=color, linewidth=_LINE_WIDTH, linestyle="--", zorder=6)
    angles = [lean * step / _ARC_STEPS for step in range(_ARC_STEPS + 1)]
    axes.plot(
        [base_x - _ANGLE_ARC_RADIUS * math.sin(angle) for angle in angles],
        [base_z + _ANGLE_ARC_RADIUS * math.cos(angle) for angle in angles],
        color=color, linewidth=_LINE_WIDTH, zorder=6,
    )
    middle = (base_x - _ANGLE_ARC_RADIUS * math.sin(lean / 2), base_z + _ANGLE_ARC_RADIUS * math.cos(lean / 2))
    text = f"{section_draw.fmt(math.degrees(lean))} deg from vertical"
    axes.annotate(
        text, xy=middle, xytext=(64.0, 34.0), fontsize=10, color=color, annotation_clip=False,
        arrowprops={"arrowstyle": "-", "color": color, "linewidth": 0.6},
    )


def _card_panel_labels(axes: "matplotlib.axes.Axes", pieces: list[mesh_models.SectionPiece]) -> None:
    middle = section_slicing.find_piece(pieces, "controller_tray_middle_body")
    back = section_slicing.find_piece(pieces, "controller_tray_back_body")
    pack = section_slicing.find_piece(pieces, "controller_battery")
    pcb = section_slicing.find_piece(pieces, "controller_powerboost")
    board = section_slicing.find_piece(pieces, "controller_board")
    mid_pack = battery_bay.pack_center()
    with section_draw.leaders_at_text_edge():
        section_draw.label_part(axes, "deck with the grille", back, (31.0, 54.5), (-34.0, 59.0))
        section_draw.label_part(axes, "panel", back, (10.7, 30.0), (-34.0, 32.0))
        section_draw.label_part(axes, "controller board", board, (board.bounds.horizontal_min + 0.8, 20.0), (-34.0, 16.0))
        section_draw.label_part(axes, "PowerBoost", pcb, (powerboost.back_x() + 0.8, 24.0), (-34.0, 24.0))
        section_draw.label_part(axes, "battery pack", pack, (mid_pack.x, mid_pack.z), (-34.0, 8.0))
        section_draw.label_part(axes, "slanted wall", middle, (controller_tray.slant_front_x(46.0) - 1.0, 46.0), (64.0, 48.0))
        section_draw.label_part(axes, "floor of the card bin", middle, (60.0, 1.0), (64.0, 12.0))
    section_draw.label(axes, "button (dashed, beside the cut)", (controller_tray.deck_hole_x() - 5.0, 40.0), (-34.0, 40.0))
    section_draw.note(axes, "sensor (dashed)\nin the same place in X", (-34.0, 50.0))


def _annotate_wall(axes: "matplotlib.axes.Axes", pieces: list[mesh_models.SectionPiece]) -> None:
    middle = section_slicing.find_piece(pieces, "controller_tray_middle_body")
    back = section_slicing.find_piece(pieces, "controller_tray_back_body")
    pack = section_slicing.find_piece(pieces, "controller_battery")
    wires = section_slicing.find_piece(pieces, "controller_battery_lead")
    notch = battery_bay.lead_notch().profile
    notch_at = (sum(point.x for point in notch) / len(notch), sum(point.z for point in notch) / len(notch))
    slot_x = constants.CONTROLLER_INLET_X[1] + constants.CONTROLLER_INLET_WIDTH / 2
    pack_at = battery_bay.pack_center()
    wire_bounds = wires.bounds
    with section_draw.leaders_at_text_edge():
        section_draw.label_part(axes, "back piece", back, (5.0, 54.0), (-16.0, 55.0))
        section_draw.label(axes, "three air inlet slots", (slot_x, 20.0), (-16.0, 26.0))
        section_draw.label_part(axes, "side wall of the\nmiddle piece", middle, (44.0, 46.0), (57.0, 49.0))
        section_draw.label_part(axes, "pack in its slanted\nhole through the wall", pack, (pack_at.x, pack_at.z + 6.0), (57.0, 32.0))
        section_draw.label_part(
            axes, "battery wires in the\nlead notch", wires, (wire_bounds.horizontal_min + 0.6, notch_at[1]), (-16.0, 11.0)
        )
        section_draw.label(axes, "tongue channel", (battery_bay.channel_x_span().end - 0.3, 3.5), (57.0, 5.0))


def _annotate_screw(axes: "matplotlib.axes.Axes", pieces: list[mesh_models.SectionPiece]) -> None:
    middle = section_slicing.find_piece(pieces, "controller_tray_middle_body")
    back = section_slicing.find_piece(pieces, "controller_tray_back_body")
    screw = section_slicing.find_piece(pieces, "controller_joint_screws")
    insert = section_slicing.find_piece(pieces, "controller_joint_inserts")
    height = controller_joint.screw_positions()[0].row_z
    seat, panel = controller_joint.seat_x(), controller_tray.panel_x()
    start = controller_tray.card_part_start_x()
    tip = seat + constants.SCREW_LENGTH
    board = section_slicing.find_piece(pieces, "controller_board")
    with section_draw.leaders_at_text_edge():
        section_draw.label(axes, "room for the screwdriver", (6.5, height + 1.4), (21.0, 56.0))
        section_draw.label_part(axes, "M2 x 4 screw", screw, (screw.bounds.horizontal_min + 0.3, height + 1.0), (21.0, 53.5))
        section_draw.label_part(
            axes, "heat-set insert", insert, (start + 1.5, insert.bounds.vertical_max - 0.1), (21.0, 51.0)
        )
        section_draw.label_part(axes, "boss of the middle piece", middle, (start + 3.0, height - 2.6), (21.0, 47.0))
        section_draw.label_part(axes, "panel of the back piece", back, (10.7, 46.5), (21.0, 44.5))
        section_draw.label_part(
            axes, "controller board", board, (board.bounds.horizontal_max - 0.5, board.bounds.vertical_max - 0.3), (-3.0, 44.5)
        )
    low_row, high_row = 57.5, 59.5
    for edge in (seat, panel):
        section_draw.guide_line(axes, (edge, height), (edge, low_row))
    section_draw.dimension_remote(axes, (seat, low_row), (panel, low_row), f"panel {section_draw.fmt(panel - seat)}", (-3.0, low_row))
    for edge in (start, tip):
        section_draw.guide_line(axes, (edge, height), (edge, high_row))
    section_draw.dimension_remote(
        axes, (start, high_row), (tip, high_row), f"in the insert {section_draw.fmt(controller_joint.insert_engagement())}",
        (21.0, high_row),
    )


def _annotate_lower_screw(axes: "matplotlib.axes.Axes", pieces: list[mesh_models.SectionPiece]) -> None:
    middle = section_slicing.find_piece(pieces, "controller_tray_middle_body")
    back = section_slicing.find_piece(pieces, "controller_tray_back_body")
    screw = section_slicing.find_piece(pieces, "controller_lower_joint_screws")
    insert = section_slicing.find_piece(pieces, "controller_lower_joint_inserts")
    axis_x = controller_joint.lower_screw_x()
    underside = controller_joint.lower_lug_underside_z()
    head = controller_joint.lower_screw_heads()[0].z_span
    pad = constants.CONTROLLER_LOWER_JOINT_PAD_TOP_Z
    with section_draw.leaders_at_text_edge():
        section_draw.label_part(axes, "lug of the back piece", back, (axis_x + 2.2, 8.0), (23.0, 12.5))
        section_draw.label_part(axes, "heat-set insert", insert, (axis_x + 1.3, underside + 2.2), (23.0, 9.5))
        section_draw.label_part(axes, "M2 x 4 screw", screw, (axis_x + 0.3, head.start + 0.4), (23.0, 0.2))
        section_draw.label_part(axes, "pad of the middle piece", middle, (axis_x + 2.6, pad - 0.6), (23.0, 3.0))
        section_draw.label(axes, "head recess", (axis_x - 2.0, 0.8), (-1.5, 1.0))
    tip = controller_joint.lower_screw_shafts()[0].z_span.end
    section_draw.guide_line(axes, (axis_x, underside), (6.5, underside))
    section_draw.guide_line(axes, (axis_x, tip), (6.5, tip))
    section_draw.dimension_remote(
        axes, (6.5, underside), (6.5, tip),
        f"in the insert {section_draw.fmt(controller_joint.lower_insert_engagement())}", (-1.5, 6.5),
    )
    section_draw.note(
        axes, f"head {section_draw.fmt(controller_joint.lower_head_above_floor())} above the box floor", (-1.5, -0.8)
    )
