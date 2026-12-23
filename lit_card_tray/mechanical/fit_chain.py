"""The chain connectors on the driver board and the chain of rows: where the meshes put the socket, the pin header and the
solder joints, how they sit in the connector notches, and how the header of one row enters the socket of the next.

Neighbouring rows are the row of the export moved sideways by the row pitch (or by the width of a tray, when the trays
touch); no further export is needed. The layout gives every expected value; the meshes give every measured one.
"""

import math

from lit_card_tray import constants, models
from lit_card_tray.layout import compartment, driver, fasteners, floor
from lit_card_tray.mechanical import fit_assembly, fit_driver, fit_results, fit_screws, mesh_models, parts, solids
from lit_card_tray.mechanical import models as mech_models

MIN_JOINT_CLEARANCE: float = 0.4
"""Smallest distance from a solder joint to the tray all round (the layout leaves 0.5)."""

MIN_ENGAGEMENT: float = 4.0
"""Smallest length of a header pin inside the socket of the next row."""

MIN_TIP_TO_SOCKET_END: float = 1.0
"""Smallest distance from the tip of a header pin to the closed end of the socket when the trays touch."""

MIN_BODY_TO_TRAY: float = 0.2
"""Smallest distance from the body of a connector to the tray of the neighbouring row."""

AXIS_TOLERANCE: float = 0.01
"""Largest difference of position between a header pin and the contact of the socket it enters."""

BODY_SLICE: float = 0.2
"""Thickness along Z of the slice between two header pins in which only the body of the header is found."""

MIN_FACE_GAP: float = 0.2
"""Smallest gap between the body face of the pin header and the entry face of the socket it enters (the bodies must not touch)."""

_PROBE_INSET: float = 0.05
"""Distance above the notch bottom at which the rays up to the roof start."""

_ROOF_PROBE_OFFSETS: tuple[float, float] = (0.5, 1.5)
"""Distances in front of the end of the notch at which its roof height is measured, to find the roof at the end."""

_SOCKET: models.ChainConnectorKind = models.ChainConnectorKind.SOCKET
_HEADER: models.ChainConnectorKind = models.ChainConnectorKind.HEADER
_NEIGHBOUR: float = -1.0
"""Side of the neighbouring row that is measured: -1 for the row at -Y, which owns the socket the pins enter."""
_X: int = 0
_Y: int = 1
_Z: int = 2


def measure_board(assembly: fit_assembly.Assembly) -> mech_models.Findings:
    """The connectors against the layout, in the notches, with their solder joints, and against the screws."""
    checks = [
        *_positions(assembly),
        *_reach(assembly),
        *_notch_clearances(assembly),
        *_joints(assembly),
        _screw_heads(assembly),
    ]
    measurements = [
        fit_results.measurement(
            "pin header: how far the pins reach beyond the side face of the tray",
            _pin_reach(assembly),
            driver.chain_pin_protrusion(),
        )
    ]
    return mech_models.Findings(checks=checks, measurements=measurements)


def measure_rows(assembly: fit_assembly.Assembly) -> mech_models.Findings:
    """Two rows side by side at the row pitch and with the trays touching, and the side slack in one gap.

    The pin header of one row meets the socket of the next. The neighbour on the other side of a row is the same pair of
    connectors seen from the other row, so one neighbour is measured in each configuration.
    """
    pitch_gap = constants.ROW_PITCH - constants.TRAY_WIDTH
    slack = constants.BOX_INNER_WIDTH - constants.ROW_COUNT * constants.TRAY_WIDTH
    result = mech_models.Findings(
        notes=[
            "Chain of rows: the neighbour on the other side of a row is the same pair of connectors seen from the other row, so "
            "one neighbour is measured in each configuration."
        ]
    )
    for gap, label in ((pitch_gap, "rows at the row pitch"), (0.0, "trays touching")):
        result += mate(header_row(assembly), socket_row(assembly), gap, _NEIGHBOUR, label)
    name = (
        f"pins in the socket with all the side slack of the box ({slack:.2f}) in one gap between two trays (the checks require "
        f"{MIN_ENGAGEMENT} at the row pitch, so keep the rows pushed together)"
    )
    engaged = _engagement(header_row(assembly), socket_row(assembly), slack, _NEIGHBOUR)
    return result + mech_models.Findings(measurements=[fit_results.measurement(name, engaged)])


def header_row(assembly: fit_assembly.Assembly) -> mesh_models.HeaderRow:
    """A row of the export as the owner of the pin header."""
    return mesh_models.HeaderRow(body=assembly.whole_body(), header=assembly.solid(parts.PART_CHAIN_HEADER))


def socket_row(assembly: fit_assembly.Assembly) -> mesh_models.SocketRow:
    """A row of the export as the owner of the socket that the pins enter."""
    return mesh_models.SocketRow(
        body=assembly.whole_body(), socket=assembly.solid(parts.PART_CHAIN_SOCKET), board=fit_driver.driver_assembly(assembly)
    )


def mate(
    header_owner: mesh_models.HeaderRow, socket_owner: mesh_models.SocketRow, tray_gap: float, sign: float, label: str
) -> mech_models.Findings:
    """The pin header of one row against the socket of the next, with the trays ``tray_gap`` apart; ``sign`` is -1 when the
    row with the socket is at -Y of the row with the header."""
    header_dy, socket_dy = _offsets(tray_gap, sign)
    header = header_owner.header
    socket = _moved(socket_owner.socket, socket_dy)
    pins = [_moved(pin, header_dy) for pin in _header_pins(header)]
    if len(pins) != len(driver.chain_header_pins()):
        count = len(driver.chain_header_pins())
        return mech_models.Findings(
            checks=[fit_results.check(f"{label}: all {count} pins of the header are there", False, f"{len(pins)} pins found")]
        )
    socket_tray = _moved(socket_owner.body, socket_dy)
    lengths = _pin_lengths(header_owner, socket_owner, tray_gap, sign)
    wanted = driver.chain_engagement(tray_gap)
    fits = [mech_models.Expected(label=f"pin {index + 1}", measured=length, expected=wanted) for index, length in enumerate(lengths)]
    face_gap = solids.bounds(_moved(_header_body(header), header_dy)).low[_Y] - solids.bounds(socket).high[_Y]
    tip_to_end = min(solids.bounds(pin).low[_Y] for pin in pins) - solids.bounds(socket).low[_Y]
    tolerance = fit_results.ROUND_TOLERANCE_MM
    checks = [
        fit_results.all_match(
            f"{label}: length of each pin inside the socket block (the pin overlaps the socket by design: that is the engagement, not an interference)",
            fits,
            tolerance,
        ),
        fit_results.smallest_at_least(
            f"{label}: pins inside the socket (smallest engagement)",
            [mech_models.Labelled(label=f"pin {index + 1}", value=length) for index, length in enumerate(lengths)],
            MIN_ENGAGEMENT,
        ),
        _alignment(label, pins, socket),
        fit_results.equals(
            f"{label}: gap between the body face of the pin header and the entry face of the socket",
            face_gap,
            driver.chain_face_gap(tray_gap),
            tolerance,
        ),
        fit_results.at_least(f"{label}: the bodies of the two connectors do not touch", face_gap, MIN_FACE_GAP),
        fit_results.equals(
            f"{label}: distance from the tips of the pins to the closed end of the socket",
            tip_to_end,
            constants.CHAIN_SOCKET_BODY_DEPTH - wanted,
            tolerance,
        ),
        fit_results.at_least(
            f"{label}: the pins do not reach the closed end of the socket", tip_to_end, MIN_TIP_TO_SOCKET_END
        ),
        *_tray_distances(header_owner, socket_owner, (header_dy, socket_dy), pins, socket_tray, label),
    ]
    return mech_models.Findings(checks=checks)


###### PRIVATE ######

#### Parts of the connectors ####


def _body_face(header: solids.Solid) -> float:
    """Row Y of the outer face of the body of the pin header: found in a slice between two pins, where there is only body."""
    pins = driver.chain_pins(_HEADER)
    middle = (pins[0].row_z + pins[1].row_z) / 2
    body = solids.clip(header, z_range=(middle - BODY_SLICE / 2, middle + BODY_SLICE / 2))
    return solids.bounds(body).low[_Y]


def _header_pins(header: solids.Solid) -> list[solids.Solid]:
    """The pins of the pin header beyond its body, pin 1 (the top pin) first."""
    beyond = solids.clip(header, y_range=(-solids.UNBOUNDED, _body_face(header)))
    return sorted(solids.pieces(beyond), key=lambda pin: -solids.center(pin)[_Z])


def _header_body(header: solids.Solid) -> solids.Solid:
    return solids.clip(header, y_range=(_body_face(header), solids.UNBOUNDED))


def _moved(solid: solids.Solid, offset_y: float) -> solids.Solid:
    return solids.translated(solid, (0.0, offset_y, 0.0))


def _roof_at_end(body: solids.Solid, wall_y: float) -> float:
    """Z of the roof of the notch at its end wall, from the roof heights found by rays up at two X in front of the end."""
    heights: list[tuple[float, float]] = []
    for offset in _ROOF_PROBE_OFFSETS:
        probe_x = constants.CHAIN_NOTCH_END_X - offset
        rise = solids.distance_or_unbounded(solids.first_distance(body, (probe_x, wall_y, constants.CHAIN_NOTCH_BOTTOM_Z + _PROBE_INSET), solids.PLUS_Z))
        heights.append((probe_x, constants.CHAIN_NOTCH_BOTTOM_Z + _PROBE_INSET + rise))
    (near_x, near_z), (far_x, far_z) = heights
    return near_z + (near_z - far_z) / (near_x - far_x) * (constants.CHAIN_NOTCH_END_X - near_x)


#### Connectors against the layout ####


def _ends(box: models.Box, axis: int) -> tuple[float, float]:
    span = (box.x_span, box.y_span, box.z_span)[axis]
    return (span.start, span.end)


def _positions(assembly: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    """The meshes of the socket and the header at the layout's boxes, and the six pins at the layout's holes."""
    header = assembly.solid(parts.PART_CHAIN_HEADER)
    socket_box = driver.chain_body(_SOCKET)
    header_box = driver.chain_body(_HEADER)
    found: list[mech_models.Expected] = []
    for name, solid, box, axes in (
        ("socket", assembly.solid(parts.PART_CHAIN_SOCKET), socket_box, (_X, _Y, _Z)),
        ("pin header body", _header_body(header), header_box, (_X, _Z)),
    ):
        extent = solids.bounds(solid)
        for axis in axes:
            for end, (wanted, measured) in enumerate(zip(_ends(box, axis), (extent.low[axis], extent.high[axis]), strict=True)):
                found.append(mech_models.Expected(label=f"{name} {'XYZ'[axis]} {('low', 'high')[end]}", measured=measured, expected=wanted))
    found.append(mech_models.Expected(label="pin header body face Y", measured=_body_face(header), expected=header_box.y_span.start))
    pins = _header_pins(header)
    boxes = driver.chain_header_pins()
    for index, (pin, box) in enumerate(zip(pins, boxes, strict=False)):
        for axis in (_X, _Z):
            wanted = (_ends(box, axis)[0] + _ends(box, axis)[1]) / 2
            found.append(mech_models.Expected(label=f"pin {index + 1} {'XYZ'[axis]}", measured=solids.center(pin)[axis], expected=wanted))
    return [
        fit_results.check(
            "pin header: six pins beyond the body", len(pins) == len(boxes), f"{len(pins)} found (expected {len(boxes)})"
        ),
        fit_results.all_match(
            "chain connectors: socket, pin header body and pins against the layout's boxes", found, fit_results.ROUND_TOLERANCE_MM
        ),
    ]


def _pin_reach(assembly: fit_assembly.Assembly) -> float:
    """How far the tips of the header pins are beyond the side face of the tray."""
    tray = solids.bounds(assembly.whole_body())
    return tray.low[_Y] - solids.bounds(assembly.solid(parts.PART_CHAIN_HEADER)).low[_Y]


def _reach(assembly: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    """The pins reach the layout's distance beyond the tray, the socket face stands out of it by the layout's distance and the
    pin header body stands back from its side face."""
    tray = solids.bounds(assembly.whole_body())
    socket_recess = tray.high[_Y] - solids.bounds(assembly.solid(parts.PART_CHAIN_SOCKET)).high[_Y]
    header_recess = -tray.low[_Y] - abs(_body_face(assembly.solid(parts.PART_CHAIN_HEADER)))
    tolerance = fit_results.ROUND_TOLERANCE_MM
    header = solids.bounds(assembly.solid(parts.PART_CHAIN_HEADER))
    inside = (
        header.low[_X] >= 0.0
        and header.high[_X] <= constants.BOX_INNER_LENGTH
        and header.low[_Z] >= 0.0
        and header.high[_Z] <= constants.BOX_INNER_HEIGHT
        and abs(_body_face(assembly.solid(parts.PART_CHAIN_HEADER))) <= constants.ROW_PITCH / 2
    )
    return [
        fit_results.check(
            "pin header: inside the box interior along X and Z, and its body inside the width of its row (the pins stand out of the row by design)",
            inside,
            f"X {header.low[_X]:.2f} to {header.high[_X]:.2f}, Z {header.low[_Z]:.2f} to {header.high[_Z]:.2f}, body face at |Y| "
            f"{abs(_body_face(assembly.solid(parts.PART_CHAIN_HEADER))):.2f} (row half width {constants.ROW_PITCH / 2:.2f})",
        ),
        fit_results.equals(
            "pin header: pins reach beyond the side face of the tray by", _pin_reach(assembly), driver.chain_pin_protrusion(), tolerance
        ),
        fit_results.equals(
            "socket: its entry face stands out of the side face of the tray by", -socket_recess, driver.chain_socket_protrusion(), tolerance
        ),
        fit_results.equals(
            "pin header: its body face is inside the side face of the tray by", header_recess, driver.chain_face_recess(_HEADER), tolerance
        ),
    ]


#### Clearance in the notches ####


def _notch_wall_y(box: models.Box) -> float:
    """Y in the middle of the side wall of the compartment on the side of the connector box, where the rays are cast."""
    return math.copysign((constants.DRIVER_COMPARTMENT_HALF_WIDTH + floor.half_width()) / 2, box.y_span.center)


def _layout_clearances(box: models.Box) -> tuple[float, float, float]:
    """The layout's clearances of a connector body: below it to the notch bottom, above its front end to the roof, and
    from its front face to the end of the notch."""
    return (
        box.z_span.start - constants.CHAIN_NOTCH_BOTTOM_Z,
        compartment.connector_notch_roof_z(box.x_span.end) - box.z_span.end,
        constants.CHAIN_NOTCH_END_X - box.x_span.end,
    )


def _socket_in_notch(body: solids.Solid, socket: solids.Solid) -> list[mech_models.CheckResult]:
    """The four clearances of the socket body in its connector notch, measured by rays from the body at the middle of the
    side wall. Only the socket lies in a notch; the body of the pin header is inboard of its notch (see ``_smallest_gaps``)."""
    box = driver.chain_body(_SOCKET)
    wall_y = _notch_wall_y(box)
    extent = solids.bounds(socket)
    middle = solids.center(socket)
    down = solids.distance_or_unbounded(solids.first_distance(body, (middle[_X], wall_y, extent.low[_Z]), solids.MINUS_Z))
    up = solids.distance_or_unbounded(solids.first_distance(body, (extent.high[_X], wall_y, extent.high[_Z]), solids.PLUS_Z))
    at_end = _roof_at_end(body, wall_y) - extent.high[_Z]
    forward = solids.distance_or_unbounded(solids.first_distance(body, (extent.high[_X], wall_y, middle[_Z]), solids.PLUS_X))
    wanted_below, wanted_above, wanted_forward = _layout_clearances(box)
    beyond = constants.CHAIN_NOTCH_END_X - box.x_span.end
    tolerance = fit_results.ROUND_TOLERANCE_MM
    label = "socket"
    return [
        fit_results.all_match(
            "socket body in its notch: clearance below the body to the notch bottom",
            [mech_models.Expected(label=label, measured=down, expected=wanted_below)],
            tolerance,
        ),
        fit_results.all_match(
            "socket body in its notch: clearance above the front end of the body to the roof (the roof rises toward the back)",
            [mech_models.Expected(label=label, measured=up, expected=wanted_above)],
            tolerance,
        ),
        fit_results.all_match(
            "socket body in its notch: vertical distance from the top of the body to the roof at the end of the notch "
            f"(X {constants.CHAIN_NOTCH_END_X}, {beyond:.1f} beyond the front face of the body; the roof height there is found "
            "from a line through two roof heights)",
            [mech_models.Expected(label=label, measured=at_end, expected=constants.CHAIN_NOTCH_TOP_Z - box.z_span.end)],
            tolerance,
        ),
        fit_results.all_match(
            "socket body in its notch: clearance from the front face of the body to the end of the notch",
            [mech_models.Expected(label=label, measured=forward, expected=wanted_forward)],
            tolerance,
        ),
    ]


def _smallest_gaps(body: solids.Solid, bodies: dict[str, tuple[models.ChainConnectorKind, solids.Solid]]) -> list[mech_models.CheckResult]:
    """The smallest distance of each connector body to the tray. A body that reaches past the side wall of the compartment
    is in a notch and must keep the smallest of the layout's clearances; one inside the compartment (the pin header body)
    must keep at least that distance."""
    nearest: list[mech_models.Expected] = []
    inboard: list[mech_models.CheckResult] = []
    for name, (kind, solid) in bodies.items():
        box = driver.chain_body(kind)
        gap = solids.min_gap(solid, body)
        smallest = min(_layout_clearances(box))
        if max(abs(box.y_span.start), abs(box.y_span.end)) > constants.DRIVER_COMPARTMENT_HALF_WIDTH:
            nearest.append(mech_models.Expected(label=name, measured=gap, expected=smallest))
        else:
            inboard.append(
                fit_results.at_least(f"{name} lies in the driver compartment, inboard of the notch: smallest distance to the tray", gap, smallest)
            )
    return [
        fit_results.all_match(
            "connector bodies: smallest distance to the tray (the smallest of the three layout clearances)",
            nearest,
            fit_results.ROUND_TOLERANCE_MM,
        ),
        *inboard,
    ]


def _notch_clearances(assembly: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    """The socket body in its notch, and the smallest distance of both connector bodies to the tray."""
    body = assembly.whole_body()
    socket = assembly.solid(parts.PART_CHAIN_SOCKET)
    bodies = {
        "socket": (_SOCKET, socket),
        "pin header body": (_HEADER, _header_body(assembly.solid(parts.PART_CHAIN_HEADER))),
    }
    return [*_socket_in_notch(body, socket), *_smallest_gaps(body, bodies)]


#### Two rows side by side ####


def _offsets(tray_gap: float, sign: float) -> tuple[float, float]:
    """Sideways offsets of the row that owns the pin header and of the row that owns the socket it enters. The export is
    one of the two rows; the other is a tray width plus ``tray_gap`` away, on the side given by ``sign`` (-1: the
    neighbour is at -Y and owns the socket)."""
    pitch = constants.TRAY_WIDTH + tray_gap
    return (0.0, -pitch) if sign < 0 else (pitch, 0.0)


def _pin_lengths(
    header_owner: mesh_models.HeaderRow, socket_owner: mesh_models.SocketRow, tray_gap: float, sign: float
) -> list[float]:
    """Length of each header pin inside the block of the socket it enters: the pin and the socket overlap by design."""
    header_dy, socket_dy = _offsets(tray_gap, sign)
    socket = _moved(socket_owner.socket, socket_dy)
    lengths: list[float] = []
    for pin in _header_pins(header_owner.header):
        inside = solids.intersection(_moved(pin, header_dy), socket)
        lengths.append(0.0 if solids.is_empty(inside) else solids.bounds(inside).size[_Y])
    return lengths


def _engagement(
    header_owner: mesh_models.HeaderRow, socket_owner: mesh_models.SocketRow, tray_gap: float, sign: float
) -> float:
    """Length of the shortest pin inside the socket."""
    return min(_pin_lengths(header_owner, socket_owner, tray_gap, sign), default=0.0)


def _alignment(label: str, pins: list[solids.Solid], socket: solids.Solid) -> mech_models.CheckResult:
    """Each header pin is on the axis of a socket contact: the same Z as one of the six contacts, and the same X as the middle
    of the socket body (the contacts are at half the body height). The meshes cannot tell pin 1 from pin 6; which pin meets
    which is checked on the pads of the board file."""
    contacts = [contact.row_z for contact in driver.chain_pins(_SOCKET)]
    axis_x = solids.center(socket)[_X]
    offsets: list[mech_models.Labelled] = []
    for index, pin in enumerate(pins):
        centre = solids.center(pin)
        offsets.append(mech_models.Labelled(label=f"pin {index + 1} Z", value=min(abs(centre[_Z] - each) for each in contacts)))
        offsets.append(mech_models.Labelled(label=f"pin {index + 1} X", value=abs(centre[_X] - axis_x)))
    return fit_results.all_at_most(
        f"{label}: each header pin is on the axis of a socket contact, in Z and X (which pin meets which is checked on the board pads, "
        "in the PCB cross-checks)",
        offsets,
        AXIS_TOLERANCE,
    )


def _tray_distances(
    header_owner: mesh_models.HeaderRow,
    socket_owner: mesh_models.SocketRow,
    offsets: tuple[float, float],
    pins: list[solids.Solid],
    socket_tray: solids.Solid,
    label: str,
) -> list[mech_models.CheckResult]:
    """The pins and the connector bodies against the tray of the other row, and the pins against its driver board."""
    header_dy, socket_dy = offsets
    header_tray = _moved(header_owner.body, header_dy)
    board = _moved(socket_owner.board, socket_dy)
    every_pin = solids.union(pins)
    pin_box = driver.chain_header_pins()[0]
    tolerance = fit_results.ROUND_TOLERANCE_MM
    return [
        fit_results.equals(
            f"{label}: pins to the tray of the row whose socket they enter (the layout's clearance to the end of the notch)",
            solids.min_gap(every_pin, socket_tray),
            constants.CHAIN_NOTCH_END_X - pin_box.x_span.end,
            tolerance,
        ),
        fit_results.equals(
            f"{label}: pins to the driver board of that row (the board face is one pin axis height less a half pin width away)",
            solids.min_gap(every_pin, board),
            constants.CHAIN_PIN_AXIS_HEIGHT - constants.CHAIN_HEADER_PIN_WIDTH / 2,
            tolerance,
        ),
        fit_results.at_least(
            f"{label}: body of the pin header to the tray of the row whose socket the pins enter",
            solids.min_gap(_moved(_header_body(header_owner.header), header_dy), socket_tray),
            MIN_BODY_TO_TRAY,
        ),
        fit_results.at_least(
            f"{label}: body of the socket to the tray of the row whose pins enter it",
            solids.min_gap(_moved(socket_owner.socket, socket_dy), header_tray),
            MIN_BODY_TO_TRAY,
        ),
    ]


#### Solder joints ####


def _joints(assembly: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    rods = assembly.pieces_of(parts.PART_CHAIN_JOINTS)
    body = assembly.whole_body()
    wanted = [*driver.chain_joints(_SOCKET), *driver.chain_joints(_HEADER)]
    gaps = [mech_models.Labelled(label=f"joint {index + 1}", value=solids.min_gap(rod, body)) for index, rod in enumerate(rods)]
    relief_start = compartment.solder_reliefs()[0].x_span.start
    ends = [
        mech_models.Expected(
            label=f"joint {index + 1}",
            measured=solids.bounds(rod).high[_X] - relief_start,
            expected=wanted[0].x_span.end - relief_start,
        )
        for index, rod in enumerate(rods)
    ]
    return [
        fit_results.check("solder joints: twelve rods", len(rods) == len(wanted), f"{len(rods)} found (expected {len(wanted)})"),
        fit_results.smallest_at_least("solder joints: distance of each to the tray (all round)", gaps, MIN_JOINT_CLEARANCE),
        fit_results.all_match(
            "solder joints: how far the far end of each reaches into the relief window past the front face of the compartment wall",
            ends,
            fit_results.ROUND_TOLERANCE_MM,
        ),
    ]


def _screw_heads(assembly: fit_assembly.Assembly) -> mech_models.CheckResult:
    chosen = fit_screws.screw_heads(assembly, fasteners.driver_board_fasteners(), fit_driver.screw_parts())
    connectors = fit_driver.chain_assembly(assembly)
    gaps = [
        mech_models.Labelled(label=f"screw {index + 1}", value=solids.min_gap(head, connectors)) for index, head in enumerate(chosen)
    ]
    return fit_results.smallest_at_least(
        "driver board screws: head to the chain connectors and their solder joints", gaps, fit_driver.MIN_HEAD_TO_PARTS
    )
