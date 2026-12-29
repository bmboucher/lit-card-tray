# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false
# (matplotlib, pyvista and shapely ship incomplete type information; this file only calls them)
"""The back end of the row: a cut through a driver board screw and the socket of the chain connector, and a cut through the wire of the pad nearest the centreline."""

import pathlib

import matplotlib.axes
import matplotlib.pyplot as pyplot

from lit_card_tray import constants, models
from lit_card_tray.layout import cards, compartment, driver, fasteners, frames, profile, rim, wiring
from lit_card_tray.mechanical import mesh_models, parts, section_draw, section_labels, section_slicing, style
from lit_card_tray.mechanical import models as mech_models

_PLANE = mech_models.SectionPlane.XZ
_SCREW_WINDOW_X: tuple[float, float] = (-4.0, 24.0)
_WIRE_WINDOW_X: tuple[float, float] = (-4.0, 56.0)
_SCREW_WINDOW_Z: tuple[float, float] = (-3.0, 62.0)
_WIRE_WINDOW_Z: tuple[float, float] = (-3.0, 93.0)
_LEFT_MARGINS: tuple[float, float] = (25.0, 32.0)
"""Width in mm of the text column left of the screw panel and of the wire panel."""
_RIGHT_MARGIN: float = 34.0
_NOTE_WIDTH: int = 30
"""Characters per line of the note about the empty slots."""
_FIGURE_SIZE: tuple[float, float] = (13.0, 16.0)
_PLOT_MARGINS: tuple[float, float, float, float] = (0.05, 0.99, 0.975, 0.04)
_HEIGHT_RATIOS: tuple[float, float] = (65.0, 96.0)
_PLOT_SPACE: float = 0.1
_ROW_STEP: float = 3.4
"""Distance in mm between two texts of a column."""
_INSIDE_EDGE: float = 0.3
"""How far inside the edge of a part a hint that names a feature on its boundary (the ceiling, a deck, a lug top) lies."""
_FOOT_BLOCK_HINT_DX: float = 3.0
"""Distance in X from the back end of the tray of the hint of the foot block label (clear of the lower lug)."""
_CEILING_HINT_DX: float = 1.0
"""Distance from the back end of the tray to the hint of the ceiling slope label."""
_DECK_HINT_DX: float = 3.0
"""Distance from the end of the back deck to the hint of the deck label."""
_PCB_ROW_DZ: float = 8.0
"""Distance below the upper screw axis of the arrow that dimensions the thickness of the driver PCB."""
_COMPARTMENT_LEVEL_DZ: float = 3.5
"""Height above the deck top of the arrow that dimensions the depth of the compartment."""
_HEIGHT_TEXT_DX: float = -0.8
"""Distance from a vertical dimension arrow to its text (negative: to the left)."""
_HEIGHT_COLUMNS_DX: tuple[float, float, float] = (-2.0, -6.0, -11.0)
"""Distances from the left edge of the window of the three vertical dimensions of the screw panel."""
_HEIGHT_TEXT_DZ: tuple[float, float, float] = (-2.0, 1.0, -1.0)
"""Height of the text of each vertical dimension of the screw panel (deck top, upper and lower screw axis) relative to
the top of its arrow. The text of the lower screw axis lies below the top of its arrow, clear of the axis number 10."""
_NOTCH_LINE_WIDTH: float = 1.1
_ROOF_ARROW_FRACTION: float = 0.25
"""Where along the roof span (from the compartment wall) the arrow that dimensions the roof thickness stands."""
_ROOF_HINT_FRACTION: float = 0.75
"""Where along the roof span (from the compartment wall) the hint of the roof label lies."""
_BACK_WALL_HINT_Z_FRACTION: float = 0.5
"""Height of the hint of the label of the wall behind slot 0, between the card seat and the roof, as a fraction."""
_ENVELOPE_LABEL_FRACTION: float = 0.25
"""Where above the middle of the screw axes the label of the parts envelope points, as a fraction of their distance."""
_WIRE_HINT_DX: float = 1.5
"""Distance from the compartment wall to the hint of the driver wire label (on the straight part of the wire)."""
_FLOOR_HINT_DX: float = 6.0
"""Distance from the right edge of the window to the hint of the box floor label of the wire panel."""
_NOTE_Z: float = 67.0
"""Height of the middle of the note about the empty slots, in the empty upper left of the wire panel."""
_BOTTOM_ROWS: int = 2
"""Number of text rows kept free at the bottom of the text columns for the leaders of the box floor and wall."""
_CARD_NOTE_ROWS: int = 2
"""Distance in rows below the top of the back card of the text that dimensions its distance to the wall."""


def screw_plane_y() -> float:
    """Y of the first cut: through the axes of the two driver screws on the +Y side."""
    return abs(driver.mount_hole_row_positions()[0].row_y)


def wire_plane_y() -> float:
    """Y of the second cut: the plane of the driver wire nearest the centreline (no pad lies at Y = 0)."""
    return min((wire.row_y for wire in wiring.driver_wires()), key=abs)


def cut_planes() -> list[tuple[mech_models.SectionPlane, float]]:
    """The planes this drawing cuts the assembly with."""
    return [(_PLANE, screw_plane_y()), (_PLANE, wire_plane_y())]


def draw(items: list[mesh_models.PartMesh], path: pathlib.Path) -> mech_models.SectionRecord:
    """Two panels one above the other: the cut at the screws of the driver board and the cut in the plane of a wire."""
    screw_y, wire_y = screw_plane_y(), wire_plane_y()
    figure, (screw_axes, wire_axes) = pyplot.subplots(2, 1, figsize=_FIGURE_SIZE, gridspec_kw={"height_ratios": _HEIGHT_RATIOS})
    left, right, top, bottom = _PLOT_MARGINS
    figure.subplots_adjust(left=left, right=right, top=top, bottom=bottom, hspace=_PLOT_SPACE)
    screw_pieces = section_slicing.slice_parts(items, _PLANE, screw_y)
    wire_pieces = section_slicing.slice_parts(items, _PLANE, wire_y)
    _prepare(screw_axes, screw_pieces, _SCREW_WINDOW_X, _SCREW_WINDOW_Z, f"Through a driver board screw and the socket of the chain connector, Y = {section_draw.fmt(screw_y)}", _LEFT_MARGINS[0])
    _prepare(
        wire_axes, wire_pieces, _WIRE_WINDOW_X, _WIRE_WINDOW_Z,
        f"In the plane of the wire nearest the centreline, Y = {section_draw.fmt_decimal(wire_y)} (no pad lies at Y = 0)", _LEFT_MARGINS[1],
    )
    _screw_panel(screw_axes, screw_pieces)
    _wire_panel(wire_axes, wire_pieces)
    record = section_draw.record_of("section_back_end", [screw_axes, wire_axes])
    section_draw.save(figure, path)
    return record


###### PRIVATE ######


def _prepare(
    axes: "matplotlib.axes.Axes", pieces: list[mesh_models.SectionPiece], window_x: tuple[float, float],
    window_z: tuple[float, float], title: str, left_margin: float,
) -> None:
    window = (window_x[0], window_z[0], window_x[1], window_z[1])
    section_draw.draw_pieces(axes, section_draw.clipped(pieces, window), hatched=False)
    section_draw.setup_axes(
        axes, (window_x[0] - left_margin, window_x[1] + _RIGHT_MARGIN), window_z, "X (mm), row frame", title, window=window
    )


def _upper_lower(screw_y: float) -> tuple[models.Fastener, models.Fastener]:
    """The upper and the lower driver fastener on the side of the cut (Y = ``screw_y``)."""
    side = [fastener for fastener in fasteners.driver_board_fasteners() if abs(fastener.hole.y_span.start - screw_y) < 1.0]
    return max(side, key=lambda fastener: fastener.hole.z_span.start), min(side, key=lambda fastener: fastener.hole.z_span.start)


def _lug(screw_y: float, upper: bool) -> models.Lug:
    """The upper or the lower lug on the side of the cut."""
    side = [lug for lug in compartment.lugs() if abs(lug.block.y_span.start) < screw_y < lug.block.y_span.end]
    return max(side, key=lambda lug: lug.block.z_span.end) if upper else min(side, key=lambda lug: lug.block.z_span.end)


def _screw_panel(axes: "matplotlib.axes.Axes", pieces: list[mesh_models.SectionPiece]) -> None:
    upper_fastener, lower_fastener = _upper_lower(screw_plane_y())
    upper, lower = upper_fastener.hole.z_span.start, lower_fastener.hole.z_span.start
    middle = (upper + lower) / 2
    envelope = frames.driver_part_envelope_box()
    entries = [*_screw_panel_labels(axes, pieces, upper_fastener, middle), *_screw_panel_dimensions(axes, envelope, upper, lower)]
    with section_draw.leaders_at_text_edge():
        section_labels.column_at_targets(entries, section_draw.right_text_x(axes), _ROW_STEP, _SCREW_WINDOW_Z[0] + _BOTTOM_ROWS)
    _box_wall_label(axes, pieces, lower, middle)
    _notch_outline(axes)
    _envelope_outline(axes, envelope)
    _screw_heights(axes, upper, lower)


def _screw_panel_labels(
    axes: "matplotlib.axes.Axes", pieces: list[mesh_models.SectionPiece], upper_fastener: models.Fastener, middle: float
) -> list[section_labels.Entry]:
    """The labels of the parts and of the features of the tray body in the screw panel."""
    upper = upper_fastener.hole.z_span.start
    board_front = frames.driver_face_x(models.BoardSide.FRONT)
    board_back = frames.driver_face_x(models.BoardSide.BACK)
    wall = compartment.compartment_wall_span()
    lug = _lug(screw_plane_y(), upper=True).block
    lower_lug = _lug(screw_plane_y(), upper=False).block
    foot_block = rim.foot_blocks()[0]
    socket = driver.chain_body(models.ChainConnectorKind.SOCKET)
    body = section_labels.body_name(models.PieceId.BACK)
    on_part = section_labels.point_on
    label = section_labels.part_entry
    ceiling_x = compartment.compartment_x_span().start + _CEILING_HINT_DX
    deck_x = section_draw.back_deck_span().end - _DECK_HINT_DX
    return [
        label(axes, pieces, body, "upper lug (tray body)", (lug.x_span.center, lug.z_span.end - _INSIDE_EDGE)),
        label(axes, pieces, body, "lower lug, on the foot block", (lower_lug.x_span.center, lower_lug.z_span.end - _INSIDE_EDGE)),
        label(axes, pieces, body, "foot block, on the box floor", (foot_block.x_span.start + _FOOT_BLOCK_HINT_DX, foot_block.z_span.center)),
        label(
            axes, pieces, parts.PART_CHAIN_SOCKET, "chain connector: socket body (cut)",
            on_part(axes, pieces, parts.PART_CHAIN_SOCKET, horizontal=socket.x_span.center, near=socket.z_span.center),
        ),
        label(
            axes, pieces, parts.PART_DRIVER_INSERTS, "heat-set insert",
            on_part(axes, pieces, parts.PART_DRIVER_INSERTS, horizontal=upper_fastener.insert.x_span.center, near=upper),
        ),
        label(
            axes, pieces, parts.PART_DRIVER_SCREWS, "M2 screw",
            on_part(axes, pieces, parts.PART_DRIVER_SCREWS, horizontal=upper_fastener.shaft.x_span.center, near=upper),
        ),
        label(axes, pieces, parts.PART_DRIVER_BOARD, "driver PCB", on_part(axes, pieces, parts.PART_DRIVER_BOARD, horizontal=(board_front + board_back) / 2, near=middle)),
        label(axes, pieces, parts.PART_BOX_FLOOR, "box floor", on_part(axes, pieces, parts.PART_BOX_FLOOR, horizontal=_SCREW_WINDOW_X[1] - _DECK_HINT_DX)),
        label(axes, pieces, body, "ceiling slope, 45 deg", (ceiling_x, compartment.ceiling_z(ceiling_x) + _INSIDE_EDGE)),
        label(axes, pieces, body, "deck", (deck_x, constants.WALL_TOP_Z - _INSIDE_EDGE)),
        label(axes, pieces, body, "compartment wall", (wall.center, middle)),
    ]


def _screw_panel_dimensions(axes: "matplotlib.axes.Axes", envelope: models.Box, upper: float, lower: float) -> list[section_labels.Entry]:
    """The dimensions and the notes on the two dashed outlines in the screw panel."""
    board_front = frames.driver_face_x(models.BoardSide.FRONT)
    board_back = frames.driver_face_x(models.BoardSide.BACK)
    wall = compartment.compartment_wall_span()
    span = compartment.compartment_x_span()
    dimension = section_labels.dimension_entry
    middle = (upper + lower) / 2
    notch_x = (constants.TRAY_START_X + constants.CHAIN_NOTCH_END_X) / 2
    return [
        dimension(
            axes, (span.start, constants.WALL_TOP_Z + _COMPARTMENT_LEVEL_DZ), (wall.start, constants.WALL_TOP_Z + _COMPARTMENT_LEVEL_DZ),
            f"compartment {section_draw.fmt_decimal(span.length)} deep",
        ),
        section_labels.point_entry(
            axes, "connector notch (dashed, in the side wall behind the cut)",
            (notch_x, (constants.CHAIN_NOTCH_BOTTOM_Z + compartment.connector_notch_roof_z(notch_x)) / 2),
        ),
        section_labels.point_entry(
            axes, "parts envelope (dashed): space for the parts on the component side",
            (envelope.x_span.center, middle + (upper - lower) * _ENVELOPE_LABEL_FRACTION),
        ),
        dimension(
            axes, (board_front, upper - _PCB_ROW_DZ), (board_back, upper - _PCB_ROW_DZ),
            f"PCB {section_draw.fmt_decimal(constants.DRIVER_BOARD_THICKNESS)} thick",
        ),
        dimension(
            axes, (envelope.x_span.start, middle), (envelope.x_span.end, middle),
            f"parts envelope {section_draw.fmt_decimal(envelope.x_span.length)} deep",
        ),
    ]


def _box_wall_label(axes: "matplotlib.axes.Axes", pieces: list[mesh_models.SectionPiece], lower: float, middle: float) -> None:
    """The label of the box wall, alone in the left text column."""
    wall_name = parts.PART_BOX_WALL_DRIVER_END
    entry = section_labels.part_entry(
        axes, pieces, wall_name, "box wall", section_labels.point_on(axes, pieces, wall_name, vertical=(lower + middle) / 2)
    )
    section_labels.column_at_targets([entry], section_draw.left_text_x(axes), _ROW_STEP, lower, on_left=True)


def _notch_outline(axes: "matplotlib.axes.Axes") -> None:
    """Dashed outline of the connector notch in the side wall, which lies behind this cut."""
    outline = compartment.connector_notch_profile()
    xs = [point.x for point in outline] + [outline[0].x]
    zs = [point.z for point in outline] + [outline[0].z]
    axes.plot(xs, zs, color=section_draw.DIMENSION_COLOR, linewidth=_NOTCH_LINE_WIDTH, linestyle="--")


def _envelope_outline(axes: "matplotlib.axes.Axes", envelope: models.Box) -> None:
    """Dashed outline of the space for the parts on the component side; only the socket body of the chain connector lies in this cut plane."""
    xs = [envelope.x_span.start, envelope.x_span.end, envelope.x_span.end, envelope.x_span.start, envelope.x_span.start]
    zs = [envelope.z_span.start, envelope.z_span.start, envelope.z_span.end, envelope.z_span.end, envelope.z_span.start]
    axes.plot(xs, zs, color=section_draw.DIMENSION_COLOR, linewidth=_NOTCH_LINE_WIDTH, linestyle="--")


def _screw_heights(axes: "matplotlib.axes.Axes", upper: float, lower: float) -> None:
    wall_x = _SCREW_WINDOW_X[0]
    section_draw.dimension_vertical(
        axes, 0.0, constants.WALL_TOP_Z, wall_x + _HEIGHT_COLUMNS_DX[0], f"deck top {section_draw.fmt_decimal(constants.WALL_TOP_Z)}",
        _HEIGHT_TEXT_DX, text_at=constants.WALL_TOP_Z + _HEIGHT_TEXT_DZ[0],
    )
    section_draw.dimension_vertical(
        axes, 0.0, upper, wall_x + _HEIGHT_COLUMNS_DX[1], f"upper screw axis {section_draw.fmt_decimal(upper)}", _HEIGHT_TEXT_DX,
        text_at=upper + _HEIGHT_TEXT_DZ[1],
    )
    section_draw.dimension_vertical(
        axes, 0.0, lower, wall_x + _HEIGHT_COLUMNS_DX[2], f"lower screw axis {section_draw.fmt_decimal(lower)}", _HEIGHT_TEXT_DX,
        text_at=lower + _HEIGHT_TEXT_DZ[2],
    )


def _wire_panel(axes: "matplotlib.axes.Axes", pieces: list[mesh_models.SectionPiece]) -> None:
    wire = min(wiring.driver_wires(), key=lambda candidate: abs(candidate.row_y - wire_plane_y()))
    left_entries, right_entries = _wire_labels(axes, pieces, wire)
    dimensions_left, dimensions_right = _wire_dimensions(axes, wire)
    lowest = _WIRE_WINDOW_Z[0] + _BOTTOM_ROWS
    section_labels.column_at_targets(right_entries + dimensions_right, section_draw.right_text_x(axes), _ROW_STEP, lowest)
    left_x = section_draw.left_text_x(axes)
    section_labels.column_at_targets(left_entries + dimensions_left, left_x, _ROW_STEP, lowest, on_left=True)
    top_z = cards.card_placement(0, 0).top_z
    section_draw.dimension_remote(
        axes, (0.0, top_z), (cards.back_card_wall_clearance(), top_z),
        f"back card to wall {section_draw.fmt(cards.back_card_wall_clearance())}", (left_x, top_z - _CARD_NOTE_ROWS * _ROW_STEP),
    )
    section_draw.note(axes, section_draw.wrapped(style.EMPTY_SLOTS_TEXT, _NOTE_WIDTH), (left_x, _NOTE_Z))


def _wire_labels(
    axes: "matplotlib.axes.Axes", pieces: list[mesh_models.SectionPiece], wire: models.DriverWire
) -> tuple[list[section_labels.Entry], list[section_labels.Entry]]:
    """The labels of the wire panel: those of the driver side (left column) and those of the LED board side (right column)."""
    wall = compartment.compartment_wall_span()
    roof = compartment.hollow_roof_z()
    roof_span = models.Span(start=wall.end, end=compartment.back_wall_rear_x(roof))
    gaps = rim.rail_gaps()
    back_wall_z = constants.CARD_SEAT_Z + (roof - constants.CARD_SEAT_Z) * _BACK_WALL_HINT_Z_FRACTION
    back_wall_x = (compartment.back_wall_rear_x(back_wall_z) + profile.back_face_x(0, back_wall_z)) / 2
    board_a = models.LedBoardId.A
    pad_name = parts.board_part_name(mech_models.PartKind.PAD, board_a)
    face_back = frames.driver_face_x(models.BoardSide.BACK)
    card_name = parts.card_part_name(0)
    card = section_slicing.find_piece(pieces, card_name).bounds
    wire_x = wall.end + _WIRE_HINT_DX
    label = section_labels.part_entry
    on_part = section_labels.point_on
    body = section_labels.body_name(models.PieceId.BACK)
    board_name = parts.board_part_name(mech_models.PartKind.LED_BOARD, board_a)
    left = [
        label(axes, pieces, parts.PART_DRIVER_BOARD, "driver PCB", on_part(axes, pieces, parts.PART_DRIVER_BOARD, horizontal=(face_back + frames.driver_face_x(models.BoardSide.FRONT)) / 2)),
        label(axes, pieces, parts.PART_DRIVER_LINK_PADS, "J4 pad on the driver PCB", ((face_back + wiring.start_x()) / 2, wire.points[0].z)),
        label(axes, pieces, parts.PART_DRIVER_WIRES, "driver wire (round)", (wire_x, wiring.z_at(wire, wire_x))),
        section_labels.point_entry(axes, "gap in the wall rail: the wires pass", (gaps[0].x_span.center, gaps[0].z_span.center)),
    ]
    right = [
        label(axes, pieces, pad_name, "solder pad of LED PCB A", (wiring.end_x() - _INSIDE_EDGE, constants.LED_BOARD_BOTTOM_Z - constants.PAD_MODEL_THICKNESS / 2)),
        label(axes, pieces, board_name, "LED PCB A", on_part(axes, pieces, board_name, horizontal=_WIRE_WINDOW_X[1] - _DECK_HINT_DX)),
        section_labels.point_entry(axes, "gap in the board rail: the wires pass", (gaps[1].x_span.center, gaps[1].z_span.center)),
        label(axes, pieces, parts.PART_BOX_FLOOR, "box floor", on_part(axes, pieces, parts.PART_BOX_FLOOR, horizontal=_WIRE_WINDOW_X[1] - _FLOOR_HINT_DX)),
        label(axes, pieces, body, "hollow roof", (roof_span.start + _ROOF_HINT_FRACTION * roof_span.length, (roof + constants.WALL_TOP_Z) / 2)),
        label(axes, pieces, body, "printed wall behind slot 0", (back_wall_x, back_wall_z)),
        label(axes, pieces, card_name, "back card of slot 0", on_part(axes, pieces, card_name, horizontal=(card.horizontal_min + card.horizontal_max) / 2, near=(card.vertical_min + card.vertical_max) / 2)),
    ]
    return left, right


def _wire_dimensions(
    axes: "matplotlib.axes.Axes", wire: models.DriverWire
) -> tuple[list[section_labels.Entry], list[section_labels.Entry]]:
    """The dimensions of the wire panel: roof and wire window (left column), hollow length (right column)."""
    wall = compartment.compartment_wall_span()
    roof = compartment.hollow_roof_z()
    hollow_end = compartment.hollow_front_x()
    hollow_x = models.Span(start=wall.end, end=hollow_end)
    over_wire = wiring.highest_top_z(wire, hollow_x)
    hollow_level = (over_wire + compartment.hollow_knee_z()) / 2
    roof_x = wall.end + _ROOF_ARROW_FRACTION * (compartment.back_wall_rear_x(roof) - wall.end)
    window = compartment.wire_window()
    dimension = section_labels.dimension_entry
    left = [
        dimension(
            axes, (roof_x, roof), (roof_x, constants.WALL_TOP_Z),
            f"roof {section_draw.fmt_decimal(constants.WALL_TOP_Z - roof)} thick",
        ),
        dimension(
            axes, (window.x_span.start, window.z_span.start), (window.x_span.start, window.z_span.end),
            f"wire window {section_draw.fmt_decimal(window.z_span.length)} high (up to Z {section_draw.fmt_decimal(window.z_span.end)})",
        ),
    ]
    right = [dimension(axes, (hollow_x.start, hollow_level), (hollow_x.end, hollow_level), f"hollow {section_draw.fmt_decimal(hollow_x.length)} long")]
    return left, right
