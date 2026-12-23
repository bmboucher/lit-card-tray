# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false
# (matplotlib, pyvista and shapely ship incomplete type information; this file only calls them)
"""The chain connectors: a plan cut across the gap between two rows, a cut across the row at the header pins, and a cut along the row at the holes of the socket."""

import pathlib

import matplotlib.axes
import matplotlib.pyplot as pyplot

from lit_card_tray import constants, models
from lit_card_tray.layout import compartment, driver, floor, frames
from lit_card_tray.mechanical import mesh_models, parts, render_core, section_draw, section_labels, section_slicing
from lit_card_tray.mechanical import models as mech_models

NEXT_ROW_PREFIX: str = "next_row_"
"""Prefix of the names of the parts of the neighbouring row, which the plan cut draws next to the row itself."""

_SOCKET = models.ChainConnectorKind.SOCKET
_HEADER = models.ChainConnectorKind.HEADER
_BODY_NAME: str = parts.tray_part_name(models.PieceId.BACK, mech_models.TraySelector.BODY)
_ROW_PART_NAMES: tuple[str, ...] = (
    _BODY_NAME, parts.PART_DRIVER_BOARD, parts.PART_CHAIN_SOCKET, parts.PART_CHAIN_HEADER,
)
_PIN_FOR_PLAN: int = 2
"""Index of the pin (pin 3) whose height is the plane of the plan cut."""
_PLAN_BACK_OFFSET: float = -0.3
"""X of the back of the overview panel relative to the tray's back end: just behind it."""
_PLAN_FRONT_OFFSET: float = 4.9
"""X of the front of the overview panel relative to the end of the connector notch: past it."""
_DETAIL_X_OFFSETS: tuple[float, float] = (-3.8, 1.2)
"""X extent of the detail of the gap relative to the front face of the connector bodies: the bodies and the start of the side walls."""
_PLAN_Y_MARGIN: float = 3.0
"""Distance below the end of the socket body of the neighbouring row, and above the board edge, of the overview panel."""
_DETAIL_Y_MARGIN: tuple[float, float] = (1.7, 1.9)
"""Distance above the mating face of the header body and below the mating face of the socket of the detail panel."""
_ACROSS_Y_MARGIN: float = 2.5
"""Distance beyond the pin tips and beyond the wall of the panel across the row."""
_ALONG_X_OFFSETS: tuple[float, float] = (-1.3, 3.5)
"""X extent of the panel along the row: from this far behind the tray's back end to this far in front of the compartment wall."""
_Z_MARGIN: float = 6.0
"""Distance above and below the connector (bodies and notch) of the Z extent of the panels across and along the row."""
_LEFT_MARGINS: tuple[float, float, float, float] = (3.5, 0.6, 3.5, 3.5)
"""Width in mm left of the drawn window (room for the axis numbers) of the four panels."""
_RIGHT_MARGINS: tuple[float, float, float, float] = (22.0, 4.4, 22.0, 22.0)
"""Width in mm of the text column right of the drawn window of the four panels; the detail is drawn so large that its text needs little."""
_FIGURE_SIZE: tuple[float, float] = (13.0, 28.0)
_PLOT_MARGINS: tuple[float, float, float, float] = (0.05, 0.99, 0.975, 0.03)
_PLOT_SPACE: float = 0.24
_ROW_STEPS: tuple[float, float, float, float] = (1.25, 0.36, 1.2, 1.2)
"""Distance in mm between two texts of the column of each panel."""
_OVERVIEW_ARROW_DX: dict[str, float] = {"pin stands out": -3.3, "pin in socket": -0.5}
"""X of the arrows that dimension the pin in the overview panel, relative to the front face of the connector bodies."""
_DETAIL_ARROW_DX: dict[str, float] = {"header recess": -2.2, "tray gap": -0.5, "socket recess": -2.2, "face gap": -3.1}
"""X of the arrows that dimension the Y distances at the gap in the detail panel, relative to the front face of the connector bodies."""
_SOCKET_LABEL_DX: float = 1.2
"""Distance in X beyond the face gap arrow of the hint of the label of the next row's socket in the overview panel."""
_GUIDE_X_END: float = constants.CHAIN_NOTCH_END_X
"""X to which the dotted lines that mark the side faces and the mating faces run in the plan panels."""
_BOARD_HINT_DY: float = 0.5
"""Distance inside the board edge of the line along which the hints of the board labels are taken."""
_WALL_HINT: tuple[float, float] = (1.9, 0.7)
"""Offset (X, Y) from the end of the connector notch and from the side face of a tray, into the wall, of the hint of the side wall labels in the overview panel."""
_DETAIL_HINT_DX: tuple[float, float, float] = (-0.8, 0.8, -0.3)
"""X of the hints in the detail panel of the header body, of the side walls, and of the socket body, relative to the front face of the connector bodies."""
_DETAIL_PIN_HINT_Y: float = -34.0
"""Y of the hint of the pin label in the detail panel (on the pin, between the two bodies)."""
_ACROSS_ARROW_DY: float = 1.2
"""Distance beyond the pin tips of the arrow that dimensions the pin pitch in the panel across the row."""
_CLEARANCE_ARROW_DY: float = 0.5
"""Distance from the middle of the body, toward the board, of the arrows that dimension the clearances above and below it."""
_SCREW_HINT_Y: float = -28.5
"""Y of the hint of the screw label in the panel across the row (the screw head of the driver board at the edge of the window)."""
_ALONG_ARROW_DZ: tuple[float, float, float] = (2.5, 2.5, 4.5)
"""Distance beyond the lowest and the highest pin of the arrows (joints, standoff) and (wall) in the panel along the row."""
_BOARD_HINT_Z: float = 40.0
"""Height of the hint of the driver PCB label in the panel along the row."""
_RELIEF_HINT_DZ: float = 1.5
"""Distance from the end of the relief (or the socket body) of the targets of their labels."""
_HOLLOW_HINT_DX: float = 2.0
"""Distance behind the compartment wall of the hollow label target."""
_DECIMALS: int = 3
"""Decimals of the dimensions in the detail, where two of the values differ in the third."""
_DASH_WIDTH: float = 1.1
_DETAIL_INDEX: int = 1
"""Index of the enlarged detail among the panels; its cut is drawn to the right edge of the panel, as the side walls continue toward +X."""


def header_pin_plane_z() -> float:
    """Z of the plan cut: the axis of pin 3 of the pin header."""
    return driver.chain_pins(_HEADER)[_PIN_FOR_PLAN].row_z


def header_axis_x() -> float:
    """X of the cut across the row: the axis of the header pins."""
    return driver.chain_header_pins()[0].x_span.center


def socket_row_y() -> float:
    """Y of the cut along the row: the row of holes of the socket."""
    return driver.chain_pins(_SOCKET)[0].row_y


def tray_gap() -> float:
    """Distance between the side faces of two neighbouring trays."""
    return constants.ROW_PITCH - constants.TRAY_WIDTH


def roof_clearance_at_axis() -> float:
    """Distance from the top of the header body to the roof of the connector notch at the pin axis."""
    return compartment.connector_notch_roof_z(header_axis_x()) - driver.chain_body(_HEADER).z_span.end


def floor_clearance() -> float:
    """Distance from the bottom of the connector notch to the underside of the header body."""
    return driver.chain_body(_HEADER).z_span.start - constants.CHAIN_NOTCH_BOTTOM_Z


def cut_planes() -> list[tuple[mech_models.SectionPlane, float]]:
    """The planes this drawing cuts the assembly with: across the gap at pin 3, across the row at the header pins, along the row at the socket holes."""
    return [
        (mech_models.SectionPlane.XY, header_pin_plane_z()),
        (mech_models.SectionPlane.YZ, header_axis_x()),
        (mech_models.SectionPlane.XZ, socket_row_y()),
    ]


def roof_clearance_at_notch_end() -> float:
    """Distance from the top of the header body to the roof of the connector notch at its end (the smallest clearance)."""
    return constants.CHAIN_NOTCH_TOP_Z - driver.chain_body(_HEADER).z_span.end


def draw(items: list[mesh_models.PartMesh], path: pathlib.Path) -> mech_models.SectionRecord:
    """Four panels: plan cut across the gap between two rows (overview and enlarged detail), cut across the row at the pins, cut along the row at the socket holes."""
    scene = [*items, *_next_row(items)]
    (plan_plane, plan_at), (across_plane, across_at), (along_plane, along_at) = cut_planes()
    plan_cut = section_slicing.slice_parts(scene, plan_plane, plan_at)
    across_cut = section_slicing.slice_parts(items, across_plane, across_at)
    along_cut = section_slicing.slice_parts(items, along_plane, along_at)
    z_range = _z_range()
    specs = [
        (_plan_x(), _plan_y_range()),
        (_detail_x(), _detail_y_range()),
        (_across_y_range(), z_range),
        (_along_x(), z_range),
    ]
    ratios = [
        abs(vertical[1] - vertical[0]) / (abs(horizontal[1] - horizontal[0]) + left + right)
        for (horizontal, vertical), left, right in zip(specs, _LEFT_MARGINS, _RIGHT_MARGINS, strict=True)
    ]
    figure, all_axes = pyplot.subplots(len(specs), 1, figsize=_FIGURE_SIZE, gridspec_kw={"height_ratios": ratios})
    left_edge, right_edge, top, bottom = _PLOT_MARGINS
    figure.subplots_adjust(left=left_edge, right=right_edge, top=top, bottom=bottom, hspace=_PLOT_SPACE)
    plan_height = section_draw.fmt_decimal(plan_at)
    titles = [
        f"Plan cut at Z = {plan_height} through pin 3 of the header, seen from above: overview of the gap between two neighbouring rows\n"
        f"(the next row is {section_draw.fmt_decimal(constants.ROW_PITCH)} to the -Y side)",
        "Enlarged detail of the same plan cut (seen from above):\nthe gap between the pin header of this row and the socket of the next row",
        f"Cut across the row at X = {section_draw.fmt_decimal(across_at)} (axis of the header pins), seen from the back\n"
        "(viewer at the -X end, looking toward +X): side wall with its connector notch, header body and six pins",
        f"Cut along the row at Y = {section_draw.fmt_decimal(along_at)} (the holes of the socket), seen from the -Y side\n"
        "(viewer on the -Y side, looking toward +Y): board, room for the solder joints, compartment wall with its solder relief",
    ]
    axis_names = [
        ("X (mm), row frame", "Y (mm), row frame"), ("X (mm), row frame", "Y (mm), row frame"),
        ("Y (mm), row frame, seen from the back", "Z (mm)"), ("X (mm), row frame", "Z (mm)"),
    ]
    cuts = [plan_cut, plan_cut, across_cut, along_cut]
    for index, axes in enumerate(all_axes):
        horizontal, vertical = specs[index]
        low, high = min(horizontal), max(horizontal)
        window = (low, min(vertical), high, max(vertical))
        reversed_axis = horizontal[0] > horizontal[1]
        left, right = _LEFT_MARGINS[index], _RIGHT_MARGINS[index]
        drawn = (low, min(vertical), high + right, max(vertical)) if index == _DETAIL_INDEX else window
        section_draw.draw_pieces(axes, section_draw.clipped(cuts[index], drawn), hatched=False)
        limits = (high + left, low - right) if reversed_axis else (low - left, high + right)
        section_draw.setup_axes(axes, limits, vertical, axis_names[index][0], titles[index], axis_names[index][1], window=window)
    with section_draw.leaders_at_text_edge():
        _overview_panel(all_axes[0], plan_cut)
        _detail_panel(all_axes[1], plan_cut)
        _across_panel(all_axes[2], across_cut)
        _along_panel(all_axes[3], along_cut)
    record = section_draw.record_of("section_chain", list(all_axes))
    section_draw.save(figure, path)
    return record


###### PRIVATE ######


def _next_row(items: list[mesh_models.PartMesh]) -> list[mesh_models.PartMesh]:
    """Copies of the parts of the row moved to the next row on the -Y side, under names with ``NEXT_ROW_PREFIX``."""
    moved: list[mesh_models.PartMesh] = []
    for item in items:
        if item.name in _ROW_PART_NAMES:
            shifted = render_core.shifted(item, 0.0, 0.0, -constants.ROW_PITCH)
            spec = shifted.spec.model_copy(update={"name": f"{NEXT_ROW_PREFIX}{item.name}"})
            moved.append(mesh_models.PartMesh(spec=spec, mesh=shifted.mesh))
    return moved


def _z_range() -> tuple[float, float]:
    body = driver.chain_body(_HEADER)
    return (body.z_span.start - _Z_MARGIN, body.z_span.end + _Z_MARGIN)


def _plan_y_range() -> tuple[float, float]:
    """Y extent of the overview panel: the board edge of this row down to the end of the socket body of the next row."""
    top = -frames.driver_board_box().y_span.end + _PLAN_Y_MARGIN
    bottom = driver.chain_body(_SOCKET).y_span.start - constants.ROW_PITCH - _PLAN_Y_MARGIN
    return (bottom, top)


def _detail_y_range() -> tuple[float, float]:
    """Y extent of the detail panel: a little above the mating face of the header body to a little below the entry face of the socket."""
    top = driver.chain_mating_face_y(_HEADER) + _DETAIL_Y_MARGIN[0]
    bottom = driver.chain_mating_face_y(_SOCKET) - constants.ROW_PITCH - _DETAIL_Y_MARGIN[1]
    return (bottom, top)


def _across_y_range() -> tuple[float, float]:
    """Y extent of the panel across the row, +Y first (the picture is seen from the back): wall, body and pin tips."""
    tip = min(pin.y_span.start for pin in driver.chain_header_pins())
    return (-floor.inner_half_width() + _ACROSS_Y_MARGIN, tip - _ACROSS_Y_MARGIN)


def _body_front_x() -> float:
    """X of the front face of the connector bodies, from which the arrows and hints of the panels are placed."""
    return driver.chain_body(_SOCKET).x_span.end


def _plan_x() -> tuple[float, float]:
    return constants.TRAY_START_X + _PLAN_BACK_OFFSET, constants.CHAIN_NOTCH_END_X + _PLAN_FRONT_OFFSET


def _detail_x() -> tuple[float, float]:
    return _body_front_x() + _DETAIL_X_OFFSETS[0], _body_front_x() + _DETAIL_X_OFFSETS[1]


def _along_x() -> tuple[float, float]:
    return constants.TRAY_START_X + _ALONG_X_OFFSETS[0], compartment.compartment_wall_span().end + _ALONG_X_OFFSETS[1]


def _overview_arrow_x() -> dict[str, float]:
    return {name: _body_front_x() + offset for name, offset in _OVERVIEW_ARROW_DX.items()}


def _detail_arrow_x() -> dict[str, float]:
    return {name: _body_front_x() + offset for name, offset in _DETAIL_ARROW_DX.items()}


def _detail_hint_x() -> tuple[float, float, float]:
    first, second, third = (_body_front_x() + offset for offset in _DETAIL_HINT_DX)
    return first, second, third


def _guides(axes: "matplotlib.axes.Axes") -> tuple[float, float, float, float, float]:
    """Dotted lines at the side faces of the two trays and at the two mating faces; returns the Y of the header face, the
    side face of this tray, the side face of the next tray, the socket face and the pin tips."""
    half = floor.half_width()
    header_face = driver.chain_mating_face_y(_HEADER)
    socket_face = driver.chain_mating_face_y(_SOCKET) - constants.ROW_PITCH
    next_side = half - constants.ROW_PITCH
    for row_y in (-half, next_side, header_face, socket_face):
        section_draw.guide_line(axes, (_plan_x()[0], row_y), (_GUIDE_X_END, row_y))
    tip = min(pin.y_span.start for pin in driver.chain_header_pins())
    return header_face, -half, next_side, socket_face, tip


def _overview_panel(axes: "matplotlib.axes.Axes", pieces: list[mesh_models.SectionPiece]) -> None:
    overview_arrow_x = _overview_arrow_x()
    header_face, side, next_side, socket_face, tip = _guides(axes)
    label = section_labels.part_entry
    dimension = section_labels.dimension_entry
    on_part = section_labels.point_on
    next_name = f"{NEXT_ROW_PREFIX}{{}}"
    board_edge = -frames.driver_board_box().y_span.end
    entries: list[section_labels.Entry] = [
        label(axes, pieces, _BODY_NAME, f"side wall of this tray (notch ends at the line X {section_draw.fmt_decimal(constants.CHAIN_NOTCH_END_X)})", (constants.CHAIN_NOTCH_END_X + _WALL_HINT[0], side + _WALL_HINT[1])),
        label(axes, pieces, next_name.format(_BODY_NAME), "side wall of the next tray", (constants.CHAIN_NOTCH_END_X + _WALL_HINT[0], next_side - _WALL_HINT[1])),
        label(axes, pieces, parts.PART_DRIVER_BOARD, "driver PCB of this row", on_part(axes, pieces, parts.PART_DRIVER_BOARD, vertical=board_edge + _BOARD_HINT_DY)),
        label(
            axes, pieces, next_name.format(parts.PART_DRIVER_BOARD), "driver PCB of the next row",
            on_part(axes, pieces, next_name.format(parts.PART_DRIVER_BOARD), vertical=-board_edge - constants.ROW_PITCH - _BOARD_HINT_DY),
        ),
        label(
            axes, pieces, parts.PART_CHAIN_HEADER, "pin header: body and pin 3",
            on_part(axes, pieces, parts.PART_CHAIN_HEADER, horizontal=header_axis_x(), near=(header_face + tip) / 2),
        ),
        label(
            axes, pieces, next_name.format(parts.PART_CHAIN_SOCKET), "socket of the next row",
            on_part(axes, pieces, next_name.format(parts.PART_CHAIN_SOCKET), horizontal=_detail_arrow_x()["face gap"] + _SOCKET_LABEL_DX, near=tip),
        ),
        dimension(
            axes, (overview_arrow_x["pin stands out"], side), (overview_arrow_x["pin stands out"], tip),
            f"pins stand out of the tray {section_draw.fmt_decimal(driver.chain_pin_protrusion())}",
        ),
        dimension(
            axes, (overview_arrow_x["pin in socket"], socket_face), (overview_arrow_x["pin in socket"], tip),
            f"pin length in the socket {section_draw.fmt_decimal(driver.chain_engagement(tray_gap()))}",
        ),
    ]
    section_labels.column_at_targets(entries, section_draw.right_text_x(axes), _ROW_STEPS[0], axes.get_ylim()[0] + _ROW_STEPS[0])


def _detail_panel(axes: "matplotlib.axes.Axes", pieces: list[mesh_models.SectionPiece]) -> None:
    header_face, side, next_side, socket_face, _ = _guides(axes)
    label = section_labels.part_entry
    dimension = section_labels.dimension_entry
    next_name = f"{NEXT_ROW_PREFIX}{{}}"
    arrow_x = _detail_arrow_x()
    hint_x = _detail_hint_x()
    pin_x = header_axis_x()
    body = driver.chain_body(_HEADER)

    def number(value: float) -> str:
        return f"{value:.{_DECIMALS}f}"

    entries: list[section_labels.Entry] = [
        label(axes, pieces, parts.PART_CHAIN_HEADER, "pin header body", (hint_x[0], body.y_span.start + _BOARD_HINT_DY)),
        label(axes, pieces, parts.PART_CHAIN_HEADER, "pin 3 (cut lengthwise)", (pin_x, _DETAIL_PIN_HINT_Y)),
        label(axes, pieces, _BODY_NAME, "side wall of this tray", (hint_x[1], side + _BOARD_HINT_DY)),
        label(axes, pieces, next_name.format(_BODY_NAME), "side wall of the next tray", (hint_x[1], next_side - _BOARD_HINT_DY)),
        label(axes, pieces, next_name.format(parts.PART_CHAIN_SOCKET), "socket body of the next row", (hint_x[2], socket_face - _BOARD_HINT_DY)),
        dimension(
            axes, (arrow_x["header recess"], header_face), (arrow_x["header recess"], side),
            f"pin header face {number(driver.chain_face_recess(_HEADER))} inside the side face",
        ),
        dimension(axes, (arrow_x["tray gap"], side), (arrow_x["tray gap"], next_side), f"gap between trays {number(tray_gap())}"),
        dimension(
            axes, (arrow_x["socket recess"], next_side), (arrow_x["socket recess"], socket_face),
            f"socket face {number(driver.chain_socket_protrusion())} outside the side face",
        ),
        dimension(
            axes, (arrow_x["face gap"], header_face), (arrow_x["face gap"], socket_face),
            f"gap between the faces {number(driver.chain_face_gap(tray_gap()))}",
        ),
    ]
    section_labels.column_at_targets(entries, section_draw.right_text_x(axes), _ROW_STEPS[1], axes.get_ylim()[0] + _ROW_STEPS[1])


def _across_panel(axes: "matplotlib.axes.Axes", pieces: list[mesh_models.SectionPiece]) -> None:
    body = driver.chain_body(_HEADER)
    pins = driver.chain_header_pins()
    wall_y = -(floor.inner_half_width() + floor.half_width()) / 2
    tip = min(pin.y_span.start for pin in pins)
    label = section_labels.part_entry
    dimension = section_labels.dimension_entry
    on_part = section_labels.point_on
    middle_y = body.y_span.center
    roof = compartment.connector_notch_roof_z(header_axis_x())
    arrow_y = middle_y - _CLEARANCE_ARROW_DY
    pin_one, pin_two = (pin.z_span.center for pin in pins[:2])
    entries: list[section_labels.Entry] = [
        label(axes, pieces, _BODY_NAME, "side wall of the tray, with the notch", (wall_y, constants.CHAIN_NOTCH_BOTTOM_Z - _ALONG_ARROW_DZ[0])),
        label(axes, pieces, parts.PART_CHAIN_HEADER, "pin header body", on_part(axes, pieces, parts.PART_CHAIN_HEADER, horizontal=middle_y)),
        label(
            axes, pieces, parts.PART_CHAIN_HEADER, "six pins (cut lengthwise)",
            on_part(axes, pieces, parts.PART_CHAIN_HEADER, horizontal=(tip + body.y_span.start) / 2, near=pins[2].z_span.center),
        ),
        dimension(
            axes, (arrow_y, constants.CHAIN_NOTCH_BOTTOM_Z), (arrow_y, body.z_span.start),
            f"clearance below the body {section_draw.fmt_decimal(floor_clearance())}",
        ),
        dimension(axes, (arrow_y, body.z_span.end), (arrow_y, roof), f"clearance above the body {section_draw.fmt_decimal(roof_clearance_at_axis())} in this plane (X {section_draw.fmt_decimal(header_axis_x())});\n"
            f"the roof slopes: {section_draw.fmt_decimal(roof_clearance_at_notch_end())} at the end of the notch (X {section_draw.fmt_decimal(constants.CHAIN_NOTCH_END_X)})"),
        dimension(
            axes, (tip - _ACROSS_ARROW_DY, pin_one), (tip - _ACROSS_ARROW_DY, pin_two),
            f"pin pitch {section_draw.fmt_decimal(constants.CHAIN_PIN_PITCH)}",
        ),
        label(
            axes, pieces, parts.PART_DRIVER_SCREWS, "M2 screw head of the driver board (cut by the edge of the window)",
            on_part(axes, pieces, parts.PART_DRIVER_SCREWS, horizontal=_SCREW_HINT_Y),
        ),
        section_labels.point_entry(axes, "connector notch (open to the back end)", (wall_y, (constants.CHAIN_NOTCH_BOTTOM_Z + roof) / 2)),
    ]
    section_labels.column_at_targets(entries, section_draw.right_text_x(axes), _ROW_STEPS[2], axes.get_ylim()[0] + _ROW_STEPS[2])


def _along_panel(axes: "matplotlib.axes.Axes", pieces: list[mesh_models.SectionPiece]) -> None:
    board_back = frames.driver_face_x(models.BoardSide.BACK)
    board_front = frames.driver_face_x(models.BoardSide.FRONT)
    wall = compartment.compartment_wall_span()
    relief = compartment.solder_reliefs()[0]
    pin_zs = [pin.row_z for pin in driver.chain_pins(_SOCKET)]
    socket = driver.chain_body(_SOCKET)
    label = section_labels.part_entry
    dimension = section_labels.dimension_entry
    on_part = section_labels.point_on
    joint_level = max(pin_zs)
    bottom_level = min(pin_zs) - _ALONG_ARROW_DZ[1]
    wall_level = min(pin_zs) - _ALONG_ARROW_DZ[2]
    _outline(axes, socket.x_span, socket.z_span)
    entries: list[section_labels.Entry] = [
        label(axes, pieces, parts.PART_DRIVER_BOARD, "driver PCB", ((board_front + board_back) / 2, _BOARD_HINT_Z)),
        label(
            axes, pieces, parts.PART_CHAIN_JOINTS, "room for the solder joints (6 cylinders)",
            on_part(axes, pieces, parts.PART_CHAIN_JOINTS, horizontal=board_back + constants.CHAIN_JOINT_LENGTH / 2, near=pin_zs[2]),
        ),
        label(axes, pieces, _BODY_NAME, "compartment wall", (wall.center, relief.z_span.end + _ALONG_ARROW_DZ[0] + 1.0)),
        section_labels.point_entry(axes, "solder relief: window through the wall", (wall.center, relief.z_span.start + _RELIEF_HINT_DZ)),
        section_labels.point_entry(axes, "socket body (dashed): beside this plane, Y "
            f"{section_draw.fmt_decimal(socket.y_span.start)} to {section_draw.fmt_decimal(socket.y_span.end)}", (socket.x_span.center, socket.z_span.end - _RELIEF_HINT_DZ)),
        section_labels.point_entry(axes, "hollow behind the wall", (wall.end + _HOLLOW_HINT_DX, relief.z_span.start + _RELIEF_HINT_DZ)),
        dimension(
            axes, (board_back, joint_level), (board_back + constants.CHAIN_JOINT_LENGTH, joint_level),
            f"room for joints {section_draw.fmt_decimal(constants.CHAIN_JOINT_LENGTH)}",
        ),
        dimension(
            axes, (board_back, bottom_level), (wall.start, bottom_level),
            f"standoff {section_draw.fmt_decimal(constants.DRIVER_STANDOFF)}",
        ),
        dimension(axes, (wall.start, wall_level), (wall.end, wall_level), f"wall {section_draw.fmt_decimal(wall.length)} thick"),
    ]
    section_labels.column_at_targets(entries, section_draw.right_text_x(axes), _ROW_STEPS[3], axes.get_ylim()[0] + _ROW_STEPS[3])


def _outline(axes: "matplotlib.axes.Axes", x_span: models.Span, z_span: models.Span) -> None:
    xs = [x_span.start, x_span.end, x_span.end, x_span.start, x_span.start]
    zs = [z_span.start, z_span.start, z_span.end, z_span.end, z_span.start]
    axes.plot(xs, zs, color=section_draw.DIMENSION_COLOR, linewidth=_DASH_WIDTH, linestyle="--")
