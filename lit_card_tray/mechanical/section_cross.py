# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false
# (matplotlib, pyvista and shapely ship incomplete type information; this file only calls them)
"""Cross-sections of the row (planes X = constant): at a cavity, at a screw boundary, and in the driver compartment."""

import pathlib

import matplotlib.axes
import matplotlib.pyplot as pyplot

from lit_card_tray import constants, models
from lit_card_tray.layout import compartment, driver, floor, frames, joints, profile, rim
from lit_card_tray.mechanical import mesh_models, parts, section_draw, section_labels, section_slicing, section_slot, style
from lit_card_tray.mechanical import models as mech_models

_PLANE = mech_models.SectionPlane.YZ
_CAVITY_SLOT: int = 5
_FIGURE_SIZE: tuple[float, float] = (13.0, 15.0)
_PLOT_MARGINS: tuple[float, float, float, float] = (0.05, 0.99, 0.975, 0.03)
_PLOT_SPACE: float = 0.14
_HALF_WINDOW_Y: float = 38.0
_CAVITY_Z: tuple[float, float] = (-6.0, 38.0)
_SCREW_Z: tuple[float, float] = (-6.0, 20.0)
_COMPARTMENT_Z: tuple[float, float] = (-3.0, 60.0)
_LEFT_MARGIN: float = 24.0
_RIGHT_MARGIN: float = 34.0
_WALL_HINT_Z: float = 14.0
"""Height near which the hint of the tray side wall label picks the wall."""
_CARD_HINT_DZ: float = 15.0
"""Height above the card seat near which the hint of the card label picks the card."""
_BOARD_HINT_DY: float = 4.0
"""Distance from the LED axis to the hint of the LED PCB label."""
_FLOOR_BODY_HINT_DY: float = 8.0
"""Distance from the screw axis to the hint of the floor label (the hint is half way up the floor)."""
_EDGE_HINT_DY: float = 0.3
"""Distance inside the tray wall from its outer face of the hints of the side wall labels."""
_COMPARTMENT_WALL_HINT_Z: float = 32.0
_FLOOR_HINT_DY: float = 3.0
_NOTE_Z: float = 10.0
"""Height of the middle of the note about the empty slots, in the left text column of the screw panel."""
_NOTE_WIDTH: int = 24
_ROW_STEP: float = 3.4
_OUTLINE_WIDTH: float = 1.1
_DIM_LEVELS_Z: tuple[float, ...] = (7.0, 28.0, 32.0)
"""Heights of the arrows that dimension the cavity width, the tray width and the side wall."""
_SPACING_LEVEL_Z: float = 1.0
_BELOW_BOARD_DZ: float = 1.0
"""Distance below the bottom edge of the driver board of the arrow that dimensions its width."""
_ABOVE_BOARD_DZ: float = 3.0
"""Distance above the top edge of the driver board of the arrow that dimensions the compartment width."""
_VIEW_FROM_FRONT: str = "Y (mm), row frame, seen from the front"
_VIEW_FROM_BACK: str = "Y (mm), row frame, seen from the back"


def _cavity_x() -> float:
    return profile.slot_center_x(_CAVITY_SLOT)


def _wall_middle_y() -> float:
    """Y of the middle of the +Y side wall."""
    return (floor.inner_half_width() + floor.half_width()) / 2


def _board_x() -> float:
    return (frames.driver_face_x(models.BoardSide.FRONT) + frames.driver_face_x(models.BoardSide.BACK)) / 2


def cut_planes() -> list[tuple[mech_models.SectionPlane, float]]:
    """The planes this drawing cuts the assembly with: a cavity, a screw boundary and the driver board."""
    return [(_PLANE, _cavity_x()), (_PLANE, section_slot.cut_screw().hole.x_span.start), (_PLANE, _board_x())]


def draw(items: list[mesh_models.PartMesh], path: pathlib.Path) -> mech_models.SectionRecord:
    """Three panels: at a cavity, between two cavities at the screws and from behind at the driver board."""
    screw = section_slot.cut_screw()
    positions = [position for _, position in cut_planes()]
    cavity_at, screw_at, board_at = positions
    specs = [
        ((-_HALF_WINDOW_Y, _HALF_WINDOW_Y), _CAVITY_Z, f"At a cavity, X = {section_draw.fmt_decimal(cavity_at)}: LEDs, board, rails and card"),
        ((-_HALF_WINDOW_Y, _HALF_WINDOW_Y), _SCREW_Z, f"At a screw boundary, X = {section_draw.fmt_decimal(screw_at)}: two screws"),
        ((_HALF_WINDOW_Y, -_HALF_WINDOW_Y), _COMPARTMENT_Z, f"Driver compartment seen from behind, cut through the driver PCB at X = {section_draw.fmt_decimal(board_at)}"),
    ]
    ratios = [(z_range[1] - z_range[0]) / (abs(y_range[1] - y_range[0]) + _LEFT_MARGIN + _RIGHT_MARGIN) for y_range, z_range, _ in specs]
    figure, all_axes = pyplot.subplots(len(specs), 1, figsize=_FIGURE_SIZE, gridspec_kw={"height_ratios": ratios})
    left, right, top, bottom = _PLOT_MARGINS
    figure.subplots_adjust(left=left, right=right, top=top, bottom=bottom, hspace=_PLOT_SPACE)
    cuts: list[list[mesh_models.SectionPiece]] = []
    for axes, position, (y_range, z_range, title) in zip(all_axes, positions, specs, strict=True):
        pieces = section_slicing.slice_parts(items, _PLANE, position)
        cuts.append(pieces)
        low, high = min(y_range), max(y_range)
        window = (low, z_range[0], high, z_range[1])
        section_draw.draw_pieces(axes, section_draw.clipped(pieces, window), hatched=False)
        reversed_axis = y_range[0] > y_range[1]
        limits = (high + _LEFT_MARGIN, low - _RIGHT_MARGIN) if reversed_axis else (low - _LEFT_MARGIN, high + _RIGHT_MARGIN)
        section_draw.setup_axes(axes, limits, z_range, _VIEW_FROM_BACK if reversed_axis else _VIEW_FROM_FRONT, title, window=window)
    cavity_axes, screw_axes, compartment_axes = all_axes
    cavity_cut, screw_cut, compartment_cut = cuts
    _cavity_panel(cavity_axes, cavity_cut)
    _screw_panel(screw_axes, screw_cut, screw)
    _compartment_panel(compartment_axes, compartment_cut)
    record = section_draw.record_of("section_cross", list(all_axes))
    section_draw.save(figure, path)
    return record


###### PRIVATE ######


def _piece_at(x_position: float) -> models.PieceId:
    return models.PieceId.BACK if x_position < joints.split_x() else models.PieceId.FRONT


def _board_at(x_position: float) -> models.LedBoardId:
    return models.LedBoardId.A if x_position < frames.led_board_x_span(models.LedBoardId.B).start else models.LedBoardId.B


def _lowest_card(pieces: list[mesh_models.SectionPiece]) -> str:
    """Name of the card whose cut face is lowest (the leaning cards cross the plane one above the other)."""
    cards = [piece for piece in pieces if piece.spec.kind == mech_models.PartKind.CARD]
    return min(cards, key=lambda piece: piece.bounds.vertical_min).spec.name


def _cavity_panel(axes: "matplotlib.axes.Axes", pieces: list[mesh_models.SectionPiece]) -> None:
    x_position = _cavity_x()
    piece_id, board = _piece_at(x_position), _board_at(x_position)
    side = _wall_middle_y()
    cavity_half = constants.LED_CAVITY_WIDTH / 2
    led_y = constants.LED_Y_POSITIONS[-1]
    label = section_labels.part_entry
    dimension = section_labels.dimension_entry
    on_part = section_labels.point_on
    body = section_labels.body_name(piece_id)
    led, resistor, led_board = (
        parts.board_part_name(kind, board) for kind in (mech_models.PartKind.LED, mech_models.PartKind.RESISTOR, mech_models.PartKind.LED_BOARD)
    )
    card = _lowest_card(pieces)
    sheet = parts.sheet_part_name(_CAVITY_SLOT)
    side_rail = rim.side_rails()[0]
    right: list[section_labels.Entry] = [
        label(axes, pieces, body, "tray side wall", on_part(axes, pieces, body, horizontal=side, near=_WALL_HINT_Z)),
        label(axes, pieces, body, "rail of the tray (one solid with the side wall)", (side_rail.y_span.center, side_rail.z_span.center)),
        label(axes, pieces, led, "LEDs, 3 per cavity", on_part(axes, pieces, led, horizontal=led_y, near=constants.BODY_BOTTOM_Z)),
        label(axes, pieces, resistor, "resistors", on_part(axes, pieces, resistor, horizontal=led_y + constants.RESISTOR_OFFSET_Y, near=constants.BODY_BOTTOM_Z)),
        label(axes, pieces, sheet, "acrylic sheet over this cavity", on_part(axes, pieces, sheet, horizontal=led_y, near=constants.CARD_SEAT_Z)),
        label(axes, pieces, card, "card (lowest cut by this plane)", on_part(axes, pieces, card, horizontal=led_y - _BOARD_HINT_DY, near=constants.CARD_SEAT_Z + _CARD_HINT_DZ)),
        label(axes, pieces, led_board, "LED PCB between the rails", on_part(axes, pieces, led_board, horizontal=led_y + _BOARD_HINT_DY)),
        label(axes, pieces, parts.PART_BOX_FLOOR, "box floor", on_part(axes, pieces, parts.PART_BOX_FLOOR, horizontal=led_y)),
        dimension(axes, (-cavity_half, _DIM_LEVELS_Z[0]), (cavity_half, _DIM_LEVELS_Z[0]), f"cavity {section_draw.fmt_decimal(constants.LED_CAVITY_WIDTH)} wide"),
        dimension(
            axes, (-constants.TRAY_WIDTH / 2, _DIM_LEVELS_Z[1]), (constants.TRAY_WIDTH / 2, _DIM_LEVELS_Z[1]),
            f"tray {section_draw.fmt_decimal(constants.TRAY_WIDTH)} wide",
        ),
        dimension(
            axes, (floor.inner_half_width(), _DIM_LEVELS_Z[2]), (constants.TRAY_WIDTH / 2, _DIM_LEVELS_Z[2]),
            f"side wall {section_draw.fmt_decimal(constants.SIDE_WALL_THICKNESS)} thick",
        ),
    ]
    lowest = axes.get_ylim()[0] + _ROW_STEP
    section_labels.column_at_targets(right, section_draw.right_text_x(axes), _ROW_STEP, lowest)
    resistor_level = constants.BODY_BOTTOM_Z + constants.RESISTOR_BODY_HEIGHT / 2
    left: list[section_labels.Entry] = [
        dimension(axes, (-led_y, constants.LED_BOARD_BOTTOM_Z), (-led_y, 0.0), f"under the PCB {section_draw.fmt_decimal(constants.LED_BOARD_BOTTOM_Z)}"),
        dimension(axes, (-side, 0.0), (-side, constants.BODY_BOTTOM_Z), f"rail height {section_draw.fmt_decimal(constants.BODY_BOTTOM_Z)}"),
        dimension(axes, (-led_y, resistor_level), (0.0, resistor_level), f"LED pitch {section_draw.fmt_decimal(led_y)}"),
    ]
    section_labels.column_at_targets(left, section_draw.left_text_x(axes), _ROW_STEP, lowest, on_left=True)


def _screw_panel(axes: "matplotlib.axes.Axes", pieces: list[mesh_models.SectionPiece], screw: models.Fastener) -> None:
    x_position = screw.hole.x_span.start
    board = _board_at(x_position)
    screw_y = screw.hole.y_span.start
    label = section_labels.part_entry
    on_part = section_labels.point_on
    screw_part, insert, led_board = (
        parts.board_part_name(kind, board) for kind in (mech_models.PartKind.SCREW, mech_models.PartKind.INSERT, mech_models.PartKind.LED_BOARD)
    )
    body = section_labels.body_name(_piece_at(x_position))
    floor_z = (constants.BODY_BOTTOM_Z + profile.cavity_top_z()) / 2
    entries: list[section_labels.Entry] = [
        label(axes, pieces, screw_part, "M2 screws, one at each side", on_part(axes, pieces, screw_part, horizontal=screw_y, near=screw.shaft.z_span.center)),
        label(axes, pieces, insert, "heat-set inserts", on_part(axes, pieces, insert, vertical=screw.insert.z_span.center, near=screw_y + screw.insert.radius)),
        label(axes, pieces, body, "floor of the tray body", (screw_y + _FLOOR_BODY_HINT_DY, floor_z)),
        label(axes, pieces, led_board, "LED PCB", on_part(axes, pieces, led_board, horizontal=(screw_y + frames.led_board_y_span().end) / 2)),
        label(axes, pieces, parts.PART_BOX_FLOOR, "box floor", on_part(axes, pieces, parts.PART_BOX_FLOOR, horizontal=screw_y + _FLOOR_BODY_HINT_DY)),
        section_labels.dimension_entry(
            axes, (-screw_y, _SPACING_LEVEL_Z), (screw_y, _SPACING_LEVEL_Z), f"screws {section_draw.fmt_decimal(2 * screw_y)} apart"
        ),
    ]
    section_labels.column_at_targets(entries, section_draw.right_text_x(axes), _ROW_STEP, axes.get_ylim()[0] + _ROW_STEP)
    section_draw.note(axes, section_draw.wrapped(style.EMPTY_SLOTS_TEXT, _NOTE_WIDTH), (section_draw.left_text_x(axes), _NOTE_Z))


def _compartment_panel(axes: "matplotlib.axes.Axes", pieces: list[mesh_models.SectionPiece]) -> None:
    board = frames.driver_board_box()
    holes = driver.mount_hole_row_positions()
    half = constants.DRIVER_COMPARTMENT_HALF_WIDTH
    wall_y = -(floor.half_width() + floor.inner_half_width()) / 2
    lugs = compartment.lugs()
    for lug in lugs:
        _outline_box(axes, lug.block.y_span, lug.block.z_span)
    for notch in compartment.connector_notches():
        _outline_box(axes, notch.y_span, notch.z_span)
    label = section_labels.part_entry
    dimension = section_labels.dimension_entry
    on_part = section_labels.point_on
    upper = max(holes, key=lambda hole: hole.row_z)
    lug = max((lug.block for lug in lugs if lug.block.y_span.end < 0), key=lambda block: block.z_span.end)
    notch = compartment.connector_notches()[1]
    body = section_labels.body_name(models.PieceId.BACK)
    entries: list[section_labels.Entry] = [
        label(axes, pieces, body, "side wall of the back piece", on_part(axes, pieces, body, horizontal=wall_y, near=_COMPARTMENT_WALL_HINT_Z)),
        label(axes, pieces, parts.PART_DRIVER_BOARD, "driver PCB (cut)", on_part(axes, pieces, parts.PART_DRIVER_BOARD, horizontal=0.0, near=board.z_span.end)),
        label(axes, pieces, parts.PART_DRIVER_SCREWS, "M2 screws, 4", on_part(axes, pieces, parts.PART_DRIVER_SCREWS, horizontal=upper.row_y, near=upper.row_z)),
        label(axes, pieces, body, "foot block of the tray (on the box floor)", (rim.foot_blocks()[1].y_span.center, rim.foot_blocks()[1].z_span.center)),
        label(axes, pieces, parts.PART_BOX_FLOOR, "box floor", on_part(axes, pieces, parts.PART_BOX_FLOOR, horizontal=wall_y)),
        section_labels.point_entry(axes, "lugs behind the cut (dashed)", (lug.y_span.center, lug.z_span.end)),
        section_labels.point_entry(axes, "connector notch (dashed)", (notch.y_span.center, notch.z_span.start)),
        dimension(
            axes, (-board.y_span.end, board.z_span.start - _BELOW_BOARD_DZ), (-board.y_span.start, board.z_span.start - _BELOW_BOARD_DZ),
            f"driver PCB {section_draw.fmt_decimal(board.y_span.length)} wide",
        ),
        dimension(
            axes, (-half, board.z_span.end + _ABOVE_BOARD_DZ), (half, board.z_span.end + _ABOVE_BOARD_DZ),
            f"compartment {section_draw.fmt_decimal(2 * half)} wide",
        ),
    ]
    section_labels.column_at_targets(entries, section_draw.right_text_x(axes), _ROW_STEP, axes.get_ylim()[0] + _ROW_STEP)


def _outline_box(axes: "matplotlib.axes.Axes", y_span: models.Span, z_span: models.Span) -> None:
    ys = [y_span.start, y_span.end, y_span.end, y_span.start, y_span.start]
    zs = [z_span.start, z_span.start, z_span.end, z_span.end, z_span.start]
    axes.plot(ys, zs, color=section_draw.DIMENSION_COLOR, linewidth=_OUTLINE_WIDTH, linestyle="--")
