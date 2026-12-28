# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false
# (matplotlib and shapely ship incomplete type information; this file only calls them)
"""
The section (plane Y = constant) across the back end of the controller tray through the middle pin of the programming
header: the board with the header, the pocket behind its solder joint, the opening through the top and the connector
pushed onto the header.
"""

import pathlib

import matplotlib.axes
import matplotlib.pyplot as pyplot

from lit_card_tray import constants
from lit_card_tray.layout import compartment, controller_tray
from lit_card_tray.mechanical import controller_parts, mesh_models, section_draw, section_labels, section_slicing
from lit_card_tray.mechanical import models as mech_models

_PLANE = mech_models.SectionPlane.XZ
_WINDOW: tuple[float, float, float, float] = (-1.0, 32.0, 17.0, 61.0)
_TEXT_ROOM: tuple[float, float] = (-18.0, 36.0)
_FIGURE_SIZE: tuple[float, float] = (14.0, 8.6)
_LEGEND_COLUMNS: int = 6
_LEFT_TEXT_X: float = -17.5
_RIGHT_TEXT_X: float = 19.0

_OPENING_ARROW_Z: float = 59.3
"""Height of the arrows of the opening's width and of the land behind it, above the connector."""

_POCKET_ARROW_Z: float = 36.6
_PANEL_ARROW_Z: float = 34.6
_ABOVE_DECK_ARROW_X: float = 8.6
_TIPS_ARROW_X: float = 1.8


def draw(items: list[mesh_models.PartMesh], path: pathlib.Path) -> mech_models.RenderRecord:
    """Draw the section into one picture and return what it shows."""
    figure, axes = pyplot.subplots(figsize=_FIGURE_SIZE)
    cut_y = controller_tray.program_opening_box().y_span.center
    pieces = section_draw.clipped(section_slicing.slice_parts(items, _PLANE, cut_y), _WINDOW)
    section_draw.draw_pieces(axes, pieces, hatched=False)
    title = (
        f"Reflashing with the box assembled: cut across the back end at Y = {section_draw.fmt(cut_y)}, "
        "through the middle pin of the programming header"
    )
    section_draw.setup_axes(axes, _TEXT_ROOM, (_WINDOW[1], _WINDOW[3]), "X (mm)", title, window=_WINDOW)

    _labels(axes, pieces)
    _dimensions(axes)
    kinds = section_labels.add_legend(figure, pieces, _LEGEND_COLUMNS)
    figure.tight_layout(rect=(0.0, 0.07, 1.0, 1.0))
    section_draw.save(figure, path)
    return mech_models.RenderRecord(name=path.stem, legend_kinds=kinds, visible_kinds=kinds)


###### PRIVATE ######


def _labels(axes: "matplotlib.axes.Axes", pieces: list[mesh_models.SectionPiece]) -> None:
    back = section_slicing.find_piece(pieces, controller_parts.PART_BACK_BODY)
    board = section_slicing.find_piece(pieces, controller_parts.PART_BOARD)
    header = section_slicing.find_piece(pieces, controller_parts.PART_COMPONENTS)
    joints = section_slicing.find_piece(pieces, controller_parts.PART_JOINTS)
    socket = section_slicing.find_piece(pieces, controller_parts.PART_PROGRAM_SOCKET)
    sensor = section_slicing.find_piece(pieces, controller_parts.PART_SENSOR)
    body_box = controller_tray.program_header_body()
    socket_box = controller_tray.program_socket_box()
    opening = controller_tray.program_opening_box()
    pocket = controller_tray.program_header_relief()
    pin_z = controller_tray.program_header_points()[0].row_z
    face_x = compartment.compartment_wall_span().start
    with section_draw.leaders_at_text_edge():
        section_draw.label_part(axes, "programming connector,\n3-pin female, plugged in", socket, (socket_box.x_span.start + 0.3, 54.0), (_LEFT_TEXT_X, 55.0))
        section_draw.label(axes, "opening through the top", (opening.x_span.start + 0.2, 50.8), (_LEFT_TEXT_X, 51.0))
        section_draw.label_part(axes, "programming header J3", header, (body_box.x_span.start + 0.4, body_box.z_span.center), (_LEFT_TEXT_X, 44.5))
        section_draw.label(axes, "compartment (open to the back)", (2.0, 40.0), (_LEFT_TEXT_X, 39.0))
        section_draw.label_part(axes, "back piece", back, (12.5, 55.0), (_RIGHT_TEXT_X, 56.3))
        section_draw.label_part(axes, "light sensor in the deck", sensor, (sensor.bounds.horizontal_max - 0.3, 54.5), (_RIGHT_TEXT_X, 54.0))
        section_draw.label(axes, "pocket in the panel for the\nsolder joints", (pocket.x_span.end - 0.2, pin_z + 1.2), (_RIGHT_TEXT_X, 45.0))
        section_draw.label_part(axes, "room for the solder joint", joints, (face_x - 0.5, pin_z), (_RIGHT_TEXT_X, 40.0))
        section_draw.label_part(axes, "panel", back, (face_x + 0.9, 34.0), (_RIGHT_TEXT_X, 33.0))
        section_draw.label_part(axes, "controller board", board, (board.bounds.horizontal_min + 0.8, 33.5), (_LEFT_TEXT_X, 33.5))


def _dimensions(axes: "matplotlib.axes.Axes") -> None:
    top = constants.WALL_TOP_Z
    opening = controller_tray.program_opening_box()
    socket = controller_tray.program_socket_box()
    pin = controller_tray.program_header_pins()[1]
    pocket = controller_tray.program_header_relief()
    panel = compartment.compartment_wall_span()
    tip = pin.z_span.end

    # Above the tray: how far the connector stands up, the opening and the land behind it.
    section_draw.guide_line(axes, (socket.x_span.end, socket.z_span.end), (_ABOVE_DECK_ARROW_X, socket.z_span.end))
    section_draw.dimension_remote(
        axes, (_ABOVE_DECK_ARROW_X, top), (_ABOVE_DECK_ARROW_X, socket.z_span.end),
        f"{section_draw.fmt(socket.z_span.end - top)} above the top, to grip", (_RIGHT_TEXT_X, 58.2),
    )
    for edge in (constants.TRAY_START_X, opening.x_span.start, opening.x_span.end):
        section_draw.guide_line(axes, (edge, top), (edge, _OPENING_ARROW_Z))
    section_draw.dimension_remote(
        axes, (constants.TRAY_START_X, _OPENING_ARROW_Z), (opening.x_span.start, _OPENING_ARROW_Z),
        f"land {section_draw.fmt(opening.x_span.start - constants.TRAY_START_X)}", (_LEFT_TEXT_X, _OPENING_ARROW_Z),
    )
    section_draw.dimension_remote(
        axes, (opening.x_span.start, _OPENING_ARROW_Z), (opening.x_span.end, _OPENING_ARROW_Z),
        f"opening {section_draw.fmt(opening.x_span.length)}", (_RIGHT_TEXT_X, 60.2),
    )

    # Inside: the pin tips below the top and under the ceiling that they pass when the board slides in.
    section_draw.guide_line(axes, (_TIPS_ARROW_X, tip), (pin.x_span.start, tip))
    section_draw.dimension_remote(
        axes, (_TIPS_ARROW_X, tip), (_TIPS_ARROW_X, top), f"pin tips {section_draw.fmt(top - tip)}\nbelow the top",
        (_LEFT_TEXT_X, 47.8),
    )
    ceiling = compartment.ceiling_z(opening.x_span.start)
    section_draw.dimension_remote(
        axes, (opening.x_span.start, tip), (opening.x_span.start, ceiling),
        f"{section_draw.fmt(ceiling - tip)} over the pins as the\nboard slides in", (_RIGHT_TEXT_X, 50.5),
    )

    # The pocket and the panel left behind it.
    for edge in (pocket.x_span.start, pocket.x_span.end, panel.end):
        section_draw.guide_line(axes, (edge, pocket.z_span.start), (edge, _PANEL_ARROW_Z))
    section_draw.dimension_remote(
        axes, (pocket.x_span.start, _POCKET_ARROW_Z), (pocket.x_span.end, _POCKET_ARROW_Z),
        f"pocket {section_draw.fmt(pocket.x_span.length)} deep", (_RIGHT_TEXT_X, 37.0),
    )
    section_draw.dimension_remote(
        axes, (pocket.x_span.end, _PANEL_ARROW_Z), (panel.end, _PANEL_ARROW_Z),
        f"panel left {section_draw.fmt(panel.end - pocket.x_span.end)}", (_RIGHT_TEXT_X, 35.0),
    )
