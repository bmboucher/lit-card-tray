# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false
# (matplotlib, pyvista and shapely ship incomplete type information; this file only calls them)
"""Detail sections of two neighbouring slots: through the middle LED (Y = 0) and through an LED board screw (Y = 20)."""

import math
import pathlib

import matplotlib.axes
import matplotlib.pyplot as pyplot

from lit_card_tray import constants, models
from lit_card_tray.layout import fasteners, floor, profile
from lit_card_tray.mechanical import mesh_models, parts, section_draw, section_labels, section_slicing, style
from lit_card_tray.mechanical import models as mech_models

_PLANE = mech_models.SectionPlane.XZ
_CAVITY_ARROW_INSET: float = 0.5
"""Distance from the front end of the cavity to the arrow that dimensions its height."""
_BODY_HINT_Z: float = 5.0
"""Height near which the hint of the tray body label picks the floor of the tray."""
_CARD_HINT_Z: float = 19.0
_BODY_HINT_DX: float = 4.0
"""Distance from the slot centre back to the hint of the tray body label."""
_SHEET_HINT_Z: float = 27.0
"""Height near which the hint of the sheet label picks the sheet."""
_LED_HINT_DZ: float = 0.3
"""Height above the rails of the hint of the LED label."""
_BOARD_HINT_DX: float = 4.0
"""Distance from the slot centre to the hint of the LED PCB and box floor labels."""
_LEAN_NOTE_OFFSET: float = 3.0
_PITCH_TEXT_DY: float = -1.3
_VERTICAL_TEXT_DX: float = -0.7
_WALL_LEVEL_DZ: float = 1.5
"""Height above the rails of the arrows that dimension the walls beside the screw hole."""
_SCREW_BOARD_HINT_DX: float = 8.0
_FLOOR_PART_HINT_DX: float = 6.0
"""Distance from the screw axis to the hint of the tray body label."""
_SCREW_FLOOR_HINT_DX: float = 5.0
_SCREW_CELL_INDEX: int = 1
"""Which cell boundary of LED board A the second panel cuts: 0 is the boundary at X 56, 1 the one at X 106 (the +Y screw there)."""
_WINDOW_HALF_WIDTH: float = 18.0
_CLIP_Z: tuple[float, float] = (-7.0, 35.0)
_AXES_Z: tuple[float, float] = (-11.0, 39.0)
_AXES_MARGIN: float = 27.0
_FIGURE_SIZE: tuple[float, float] = (12.0, 14.0)
_PLOT_MARGINS: tuple[float, float, float, float] = (0.05, 0.99, 0.965, 0.05)
_PLOT_SPACE: float = 0.14
_ROW_STEP: float = 3.4
_COLUMN_TOP_Z: float = 33.0
_SCREW_COLUMN_TOP_Z: float = 17.0
_PROBE_Z: float = 24.0
"""Height at which the slot and sheet thicknesses are dimensioned."""
_ARC_RADIUS: float = 11.0
_PITCH_LEVEL_Z: float = -4.5
_LEAN_BASE: tuple[float, float] = (-7.0, 18.0)
"""Offset of the base of the lean marker from the left edge of the window (X), and its Z."""
_LEAN_LENGTH: float = 15.0
_VERTICAL_DIMENSION_DX: tuple[float, float] = (-3.0, -13.0)
_CAVITY_LEVEL_DZ: float = -0.8
_HEAD_DIMENSION_DX: float = 2.5
_NOTE_Z: float = -4.5
_EMPTY_NOTE_Z: float = -9.0
"""Height of the middle of the note about the empty slots, below the pitch dimension of the first panel."""
_NOTE_WIDTH: int = 70
"""Characters per line of the note about the empty slots."""


def cut_screw() -> models.Fastener:
    """The LED board screw that the second panel (and the screw-rib panel of the cross sections) cuts through."""
    return fasteners.led_board_fasteners()[_SCREW_CELL_INDEX * 2 + 1]


def cut_planes() -> list[tuple[mech_models.SectionPlane, float]]:
    """The planes this drawing cuts the assembly with: the middle LED and the screw."""
    return [(_PLANE, 0.0), (_PLANE, cut_screw().hole.y_span.start)]


def draw(items: list[mesh_models.PartMesh], path: pathlib.Path) -> mech_models.SectionRecord:
    """Two panels one above the other: slots 5 and 6 at Y = 0, and the same two slots at Y = LED_SCREW_Y through the screw between them."""
    screw = cut_screw()
    boundary = screw.hole.x_span.start
    figure, (middle_axes, screw_axes) = pyplot.subplots(2, 1, figsize=_FIGURE_SIZE)
    left, right, top, bottom = _PLOT_MARGINS
    figure.subplots_adjust(left=left, right=right, top=top, bottom=bottom, hspace=_PLOT_SPACE)
    window = (boundary - _WINDOW_HALF_WIDTH, _CLIP_Z[0], boundary + _WINDOW_HALF_WIDTH, _CLIP_Z[1])
    cuts: list[list[mesh_models.SectionPiece]] = []
    for axes, (_, position), title in zip(
        (middle_axes, screw_axes), cut_planes(),
        ("Through the middle LED, Y = {y}: two neighbouring slots", "Through an LED board screw, Y = {y}: the same two slots"),
        strict=True,
    ):
        whole = section_slicing.slice_parts(items, _PLANE, position)
        cuts.append(whole)
        section_draw.draw_pieces(axes, section_draw.clipped(whole, window), hatched=False)
        limits = (window[0] - _AXES_MARGIN, window[2] + _AXES_MARGIN)
        section_draw.setup_axes(
            axes, limits, _AXES_Z, "X (mm), row frame", title.format(y=section_draw.fmt(position)) + " (seen from the -Y side)",
            window=window,
        )
    _middle_panel(middle_axes, cuts[0], boundary)
    _screw_panel(screw_axes, cuts[1], screw, boundary)
    record = section_draw.record_of("section_slot", [middle_axes, screw_axes])
    section_draw.save(figure, path)
    return record


###### PRIVATE ######


def _slot_numbers(boundary: float) -> tuple[int, int]:
    first = round((boundary - constants.ROW_CELLS_START_X) / constants.SLOT_PITCH) - 1
    return first, first + 1


def _board_of(slot_index: int) -> models.LedBoardId:
    return models.LedBoardId.A if slot_index < constants.SLOTS_PER_BOARD else models.LedBoardId.B


def _along_normal(start: tuple[float, float], distance: float) -> tuple[float, float]:
    lean = math.radians(constants.LEAN_ANGLE)
    return (start[0] + distance * math.cos(lean), start[1] + distance * math.sin(lean))


def _middle_panel(axes: "matplotlib.axes.Axes", pieces: list[mesh_models.SectionPiece], boundary: float) -> None:
    first, second = _slot_numbers(boundary)
    right_x = section_draw.right_text_x(axes)
    board = _board_of(second)
    centre = profile.slot_center_x(second)
    slot_start = (profile.back_face_x(second, _PROBE_Z), _PROBE_Z)
    slot_end = _along_normal(slot_start, profile.slot_thickness())
    sheet_end = _along_normal(slot_end, constants.DIVIDER_SHEET_THICKNESS)
    opening = (profile.seat_point(second, 0.0), profile.seat_point(second, profile.ledge_edge_v()))
    ledge = (opening[1], profile.seat_point(second, constants.DIVIDER_GROOVE_WIDTH))
    cavity = floor.cavities()[second].x_span
    level = profile.cavity_top_z() + _CAVITY_LEVEL_DZ
    body = section_labels.body_name(parts.piece_of_slot(second))
    sheet = parts.sheet_part_name(second)
    card = parts.card_part_name(second + 1)
    on_part = section_labels.point_on
    led = parts.board_part_name(mech_models.PartKind.LED, board)
    led_board = parts.board_part_name(mech_models.PartKind.LED_BOARD, board)
    entry = section_labels.part_entry
    dimension = section_labels.dimension_entry
    entries: list[section_labels.Entry] = [
        dimension(axes, slot_start, slot_end, f"slot {profile.slot_thickness():.2f} thick, across the card"),
        dimension(axes, slot_end, sheet_end, f"sheet {section_draw.fmt_decimal(constants.DIVIDER_SHEET_THICKNESS)} thick"),
        dimension(
            axes, (opening[0].x, opening[0].z), (opening[1].x, opening[1].z),
            f"opening under the sheet {section_draw.fmt_decimal(profile.ledge_edge_v())}",
        ),
        dimension(axes, (ledge[0].x, ledge[0].z), (ledge[1].x, ledge[1].z), f"ledge {section_draw.fmt_decimal(constants.DIVIDER_LEDGE_WIDTH)}"),
        dimension(
            axes, (centre, profile.led_top_z()), (centre, profile.led_top_z() + constants.LED_TO_DIVIDER_GAP),
            f"LED to sheet {section_draw.fmt_decimal(constants.LED_TO_DIVIDER_GAP)}",
        ),
        dimension(axes, (cavity.start, level), (cavity.end, level), f"cavity {section_draw.fmt_decimal(cavity.length)} long"),
        dimension(
            axes, (cavity.end - _CAVITY_ARROW_INSET, constants.BODY_BOTTOM_Z), (cavity.end - _CAVITY_ARROW_INSET, profile.cavity_top_z()),
            f"cavity {section_draw.fmt_decimal(constants.LED_CAVITY_HEIGHT)} high",
        ),
        entry(axes, pieces, body, "tray body: floor", on_part(axes, pieces, body, horizontal=centre - _BODY_HINT_DX, near=_BODY_HINT_Z)),
        entry(axes, pieces, card, "card, 10-card pile", on_part(axes, pieces, card, horizontal=centre, near=_CARD_HINT_Z)),
        entry(axes, pieces, sheet, "acrylic sheet", on_part(axes, pieces, sheet, vertical=_SHEET_HINT_Z, near=centre)),
        entry(axes, pieces, led, "LED", on_part(axes, pieces, led, horizontal=centre, near=constants.BODY_BOTTOM_Z + _LED_HINT_DZ)),
        entry(axes, pieces, led_board, "LED PCB", on_part(axes, pieces, led_board, horizontal=centre + _BOARD_HINT_DX)),
        entry(axes, pieces, parts.PART_BOX_FLOOR, "box floor", on_part(axes, pieces, parts.PART_BOX_FLOOR, horizontal=centre + _BOARD_HINT_DX)),
    ]
    section_labels.column(entries, right_x, _COLUMN_TOP_Z, _ROW_STEP)
    base = (axes.get_xlim()[0] + _AXES_MARGIN + _LEAN_BASE[0], _LEAN_BASE[1])
    section_draw.lean_marker(
        axes, base, _LEAN_LENGTH, _ARC_RADIUS, f"cards lean {section_draw.fmt(constants.LEAN_ANGLE)} deg\nfrom vertical",
        (base[0] - _LEAN_NOTE_OFFSET, base[1] + _LEAN_LENGTH + _LEAN_NOTE_OFFSET), "center",
    )
    section_draw.note(axes, section_draw.wrapped(style.EMPTY_SLOTS_TEXT, _NOTE_WIDTH), (boundary, _EMPTY_NOTE_Z), "center")
    _horizontal_dimensions(axes, first, second)
    _vertical_dimensions(axes, boundary - _WINDOW_HALF_WIDTH)


def _horizontal_dimensions(axes: "matplotlib.axes.Axes", first: int, second: int) -> None:
    start = profile.slot_floor_start_x(first)
    end = profile.slot_floor_start_x(second)
    for guide_x in (start, end):
        section_draw.guide_line(axes, (guide_x, 0.0), (guide_x, _PITCH_LEVEL_Z))
    section_draw.dimension_horizontal(
        axes, start, end, _PITCH_LEVEL_Z, f"slot pitch {section_draw.fmt_decimal(constants.SLOT_PITCH)}", _PITCH_TEXT_DY
    )


def _vertical_dimensions(axes: "matplotlib.axes.Axes", window_left: float) -> None:
    section_draw.dimension_vertical(
        axes, 0.0, constants.BODY_BOTTOM_Z, window_left + _VERTICAL_DIMENSION_DX[0],
        f"rail height {section_draw.fmt_decimal(constants.BODY_BOTTOM_Z)}", _VERTICAL_TEXT_DX, text_at=constants.BODY_BOTTOM_Z / 2,
    )
    section_draw.dimension_vertical(
        axes, 0.0, constants.CARD_SEAT_Z, window_left + _VERTICAL_DIMENSION_DX[1],
        f"card seat {section_draw.fmt_decimal(constants.CARD_SEAT_Z)}", _VERTICAL_TEXT_DX, text_at=constants.CARD_SEAT_Z / 2,
    )


def _screw_panel(
    axes: "matplotlib.axes.Axes", pieces: list[mesh_models.SectionPiece], screw: models.Fastener, boundary: float
) -> None:
    first, second = _slot_numbers(boundary)
    board = _board_of(second)
    radius = screw.hole.radius
    first_cavity = floor.cavities()[first].x_span
    second_cavity = floor.cavities()[second].x_span
    level = constants.BODY_BOTTOM_Z + _WALL_LEVEL_DZ
    head = screw.head
    wall_back = boundary - radius - first_cavity.end
    wall_front = second_cavity.start - (boundary + radius)
    on_part = section_labels.point_on
    entry = section_labels.part_entry
    dimension = section_labels.dimension_entry
    insert, screw_part, led_board = (
        parts.board_part_name(kind, board) for kind in (mech_models.PartKind.INSERT, mech_models.PartKind.SCREW, mech_models.PartKind.LED_BOARD)
    )
    body = section_labels.body_name(parts.piece_of_slot(second))
    left_entries: list[section_labels.Entry] = [
        entry(axes, pieces, insert, "heat-set insert", on_part(axes, pieces, insert, vertical=screw.insert.z_span.center, near=boundary - radius)),
        entry(axes, pieces, led_board, "LED PCB", on_part(axes, pieces, led_board, horizontal=boundary - _SCREW_BOARD_HINT_DX)),
        dimension(
            axes, (first_cavity.end, level), (boundary - radius, level),
            f"wall {section_draw.fmt_decimal(wall_back)} between hole and cavity",
        ),
    ]
    entries: list[section_labels.Entry] = [
        entry(axes, pieces, screw_part, "M2 screw", on_part(axes, pieces, screw_part, vertical=screw.shaft.z_span.center, near=boundary)),
        entry(axes, pieces, body, "tray body: floor", on_part(axes, pieces, body, horizontal=boundary + _FLOOR_PART_HINT_DX, near=_BODY_HINT_Z)),
        entry(axes, pieces, parts.PART_BOX_FLOOR, "box floor", on_part(axes, pieces, parts.PART_BOX_FLOOR, horizontal=boundary + _SCREW_FLOOR_HINT_DX)),
        dimension(
            axes, (boundary + radius, level), (second_cavity.start, level),
            f"wall {section_draw.fmt_decimal(wall_front)} between hole and cavity",
        ),
        dimension(
            axes, (boundary + _HEAD_DIMENSION_DX, 0.0), (boundary + _HEAD_DIMENSION_DX, head.z_span.start),
            f"screw head to box floor {section_draw.fmt_decimal(head.z_span.start)}",
        ),
    ]
    section_labels.column(entries, section_draw.right_text_x(axes), _SCREW_COLUMN_TOP_Z, _ROW_STEP)
    section_labels.column(left_entries, section_draw.left_text_x(axes), _SCREW_COLUMN_TOP_Z, _ROW_STEP)
    section_draw.note(
        axes,
        f"insert {section_draw.fmt_decimal(screw.insert.z_span.length)} long in a hole {section_draw.fmt_decimal(screw.hole.diameter)} wide; "
        f"screw {section_draw.fmt_decimal(screw.shaft.z_span.length)} long under a head "
        f"{section_draw.fmt_decimal(head.z_span.length)} high",
        (boundary, _NOTE_Z), "center",
    )
