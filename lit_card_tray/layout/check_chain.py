"""Design checks of the chain connectors that join the driver boards of neighbouring rows: how they mate, how they pass
through the connector notches, and the room for their solder joints."""

import math

from lit_card_tray import constants, models
from lit_card_tray.layout import battery_bay, check_support, compartment, driver, floor, frames

_MIN_ENGAGEMENT: float = 4.0
_MIN_FACE_RECESS: float = 0.3
_MIN_FACE_GAP: float = 0.2
"""Smallest distance kept between the entry face of the socket and the face of the pin header body of the next row, with
the trays touching."""
_MIN_NOTCH_CLEARANCE_BELOW: float = 0.5
_MIN_NOTCH_CLEARANCE_ABOVE: float = 0.5
_MIN_NOTCH_CLEARANCE_TOWARD_BACK_WALL: float = 0.25
_MIN_ROOF_ANGLE: float = 45.0
_MIN_WALL_ABOVE_NOTCH: float = 5.0
_MIN_JOINT_CLEARANCE: float = 0.4
_MIN_RELIEF_DISTANCE: float = 0.5
_MIN_BODY_TO_SCREW_HEAD: float = 0.5
_MIN_HEADER_BODY_SUPPORT: float = 0.4
_MIN_PIN_TO_SOCKET_END: float = 1.0
_KINDS: tuple[models.ChainConnectorKind, ...] = (models.ChainConnectorKind.SOCKET, models.ChainConnectorKind.HEADER)


def max_socket_protrusion() -> float:
    """Largest protrusion of the socket entry face out of the side face of the tray. The socket enters the header notch of
    the next row, up to the face of the pin header body, which is recessed behind the side face of that row: the recess
    less ``_MIN_FACE_GAP``. All seven trays are plugged together outside the box and lowered in as one block, so the spare
    width of the box does not limit the protrusion."""
    return driver.chain_face_recess(models.ChainConnectorKind.HEADER) - _MIN_FACE_GAP


def problems() -> list[str]:
    """Every violated invariant of the chain connectors, their notches and their solder reliefs."""
    return (
        _check_mating()
        + _check_notches()
        + _check_solder_joints()
        + _check_reliefs()
        + _check_screw_heads()
        + _check_pins()
        + _check_supply_pins_mirrored()
        + _check_lower_lugs_reach_box_floor()
    )


###### PRIVATE ######


def _check_mating() -> list[str]:
    found: list[str] = []
    row_gap = constants.ROW_PITCH - constants.TRAY_WIDTH
    found += check_support.at_least(
        "length of header pin inside the socket of the next row (CHAIN_HEADER_ROW_X, CHAIN_SOCKET_ROW_X, ROW_PITCH)",
        driver.chain_engagement(row_gap),
        _MIN_ENGAGEMENT,
    )
    found += check_support.at_least(
        "recess of the mating face of the pin header behind the side face of the tray",
        driver.chain_face_recess(models.ChainConnectorKind.HEADER),
        _MIN_FACE_RECESS,
    )
    found += check_support.at_most(
        "protrusion of the mating face of the socket out of the side face of the tray, which must stay short of the pin header "
        "body in the header notch of the next row (CHAIN_SOCKET_ROW_X, CHAIN_SOCKET_BODY_OFFSET, CHAIN_HEADER_ROW_X)",
        driver.chain_socket_protrusion(),
        max_socket_protrusion(),
    )
    found += check_support.at_most(
        "width of the seven trays touching, which are lowered into the box as one block, with the tongue tip and the battery wires "
        "that stand out of the +Y face of the controller tray (ROW_COUNT, TRAY_WIDTH, BOX_INNER_WIDTH)",
        constants.ROW_COUNT * constants.TRAY_WIDTH + battery_bay.face_protrusion(),
        constants.BOX_INNER_WIDTH,
    )
    found += check_support.at_least(
        "gap between the header pin tips and the closed end of the socket with the trays touching "
        "(CHAIN_SOCKET_BODY_DEPTH, CHAIN_HEADER_PIN_LENGTH)",
        constants.CHAIN_SOCKET_BODY_DEPTH - driver.chain_engagement(0.0),
        _MIN_PIN_TO_SOCKET_END,
    )
    found += check_support.at_least(
        "depth of the pin header body that lies on the board (CHAIN_HEADER_ROW_X, CHAIN_HEADER_BODY_OFFSET)",
        driver.chain_header_body_support(),
        _MIN_HEADER_BODY_SUPPORT,
    )
    return found


def _check_notches() -> list[str]:
    """Clearances of the connector bodies against the Z and X limits of the connector notch. Only the socket body lies in a
    notch. The pin header body lies in the driver compartment, inboard of its notch (only its pins pass through the notch),
    but it has the same height and pin axis as the socket (``CHAIN_BODY_HEIGHT``, ``CHAIN_PIN_AXIS_HEIGHT``), so the same
    limits keep it level with its pins in the notch. The socket protrudes out of its tray and enters the pin header notch
    of the neighbouring row, and both notches have the same shape, so its clearances also hold in the notch of the
    neighbour. The pin header body has to lie inside the outer face of the side wall."""
    found: list[str] = []
    for kind in _KINDS:
        body = driver.chain_body(kind)
        in_notch = kind is models.ChainConnectorKind.SOCKET
        place = "in its connector notch" if in_notch else "in the driver compartment (level with the notch)"
        notch = "its connector notch" if in_notch else "the connector notch level with it"
        found += check_support.at_least(
            f"clearance below the {kind} body {place} (CHAIN_NOTCH_BOTTOM_Z)",
            body.z_span.start - constants.CHAIN_NOTCH_BOTTOM_Z,
            _MIN_NOTCH_CLEARANCE_BELOW,
        )
        found += check_support.at_least(
            f"clearance above the {kind} body {place} (CHAIN_NOTCH_TOP_Z)",
            constants.CHAIN_NOTCH_TOP_Z - body.z_span.end,
            _MIN_NOTCH_CLEARANCE_ABOVE,
        )
        found += check_support.at_least(
            f"clearance between the {kind} body and the end of {notch} (CHAIN_NOTCH_END_X)",
            constants.CHAIN_NOTCH_END_X - body.x_span.end,
            _MIN_NOTCH_CLEARANCE_TOWARD_BACK_WALL,
        )
    header_body = driver.chain_body(models.ChainConnectorKind.HEADER)
    found += check_support.at_least(
        "distance of the outer face of the pin header body inside the outer face of the side wall",
        floor.half_width() - max(abs(header_body.y_span.start), abs(header_body.y_span.end)),
        0.0,
    )
    found += check_support.at_least(
        "angle of the roof of a connector notch (CHAIN_NOTCH_ROOF_ANGLE)",
        constants.CHAIN_NOTCH_ROOF_ANGLE,
        _MIN_ROOF_ANGLE,
    )
    found += check_support.at_least(
        "side wall left above a connector notch at the back end (CHAIN_NOTCH_TOP_Z, CHAIN_NOTCH_ROOF_ANGLE)",
        constants.WALL_TOP_Z - compartment.connector_notch_roof_z(constants.TRAY_START_X),
        _MIN_WALL_ABOVE_NOTCH,
    )
    return found


def _check_solder_joints() -> list[str]:
    found: list[str] = []
    found += check_support.at_least(
        "room beside a solder joint across the relief (CHAIN_RELIEF_HALF_WIDTH, CHAIN_JOINT_RADIUS)",
        constants.CHAIN_RELIEF_HALF_WIDTH - constants.CHAIN_JOINT_RADIUS,
        _MIN_JOINT_CLEARANCE,
    )
    found += check_support.at_least(
        "room beyond the end solder joints along the relief (CHAIN_RELIEF_END_MARGIN, CHAIN_JOINT_RADIUS)",
        constants.CHAIN_RELIEF_END_MARGIN - constants.CHAIN_JOINT_RADIUS,
        _MIN_JOINT_CLEARANCE,
    )
    found += check_support.at_most(
        "length of a solder joint behind the board (CHAIN_JOINT_LENGTH, DRIVER_STANDOFF, COMPARTMENT_WALL_THICKNESS)",
        constants.CHAIN_JOINT_LENGTH,
        constants.DRIVER_STANDOFF + constants.COMPARTMENT_WALL_THICKNESS,
    )
    return found


def _check_reliefs() -> list[str]:
    found: list[str] = []
    obstacles: list[tuple[str, models.Box]] = [("the wire window", compartment.wire_window())]
    for lug in compartment.lugs():
        obstacles.append(("a lug", lug.block))
        if lug.gusset:
            obstacles.append(("a lug gusset", _gusset_box(lug)))
    obstacles += [("a driver insert hole", check_support.cylinder_box(hole)) for hole in compartment.driver_screw_holes()]
    for kind, relief in zip(_KINDS, compartment.solder_reliefs(), strict=True):
        for name, box in obstacles:
            found += check_support.at_least(
                f"distance of the solder relief of the {kind} to {name} at Z={box.z_span.start:.1f}..{box.z_span.end:.1f}",
                check_support.box_gap(relief, box),
                _MIN_RELIEF_DISTANCE,
            )
    return found


def _gusset_box(lug: models.Lug) -> models.Box:
    return models.Box(
        x_span=models.Span(start=min(point.x for point in lug.gusset), end=max(point.x for point in lug.gusset)),
        y_span=lug.block.y_span,
        z_span=models.Span(start=min(point.z for point in lug.gusset), end=max(point.z for point in lug.gusset)),
    )


def _check_screw_heads() -> list[str]:
    found: list[str] = []
    for kind in _KINDS:
        body = driver.chain_body(kind)
        corners = [
            frames.row_to_driver_board(models.CrossPoint(row_y=body.y_span.start, row_z=body.z_span.start)),
            frames.row_to_driver_board(models.CrossPoint(row_y=body.y_span.end, row_z=body.z_span.end)),
        ]
        board_x = models.Span(start=min(corner.x for corner in corners), end=max(corner.x for corner in corners))
        board_y = models.Span(start=min(corner.y for corner in corners), end=max(corner.y for corner in corners))
        for hole in driver.mount_holes():
            nearest_x = min(max(hole.center.x, board_x.start), board_x.end)
            nearest_y = min(max(hole.center.y, board_y.start), board_y.end)
            distance = math.hypot(hole.center.x - nearest_x, hole.center.y - nearest_y)
            found += check_support.at_least(
                f"distance of the {kind} body to the screw head at board position ({hole.center.x:.1f}, {hole.center.y:.1f})",
                distance - hole.front_keepout_radius,
                _MIN_BODY_TO_SCREW_HEAD,
            )
    return found


def _check_pins() -> list[str]:
    found: list[str] = []
    if len(constants.CHAIN_PIN_NETS) != constants.CHAIN_PIN_COUNT:
        found.append("CHAIN_PIN_NETS does not name one net for each pin (CHAIN_PIN_COUNT)")
    for socket_pin, header_pin in zip(
        driver.chain_pins(models.ChainConnectorKind.SOCKET), driver.chain_pins(models.ChainConnectorKind.HEADER), strict=True
    ):
        found += check_support.equal(
            f"board y of pin {socket_pin.number} of the socket against the header", socket_pin.center.y, header_pin.center.y
        )
        if socket_pin.net != header_pin.net:
            found.append(f"pin {socket_pin.number} is on net {socket_pin.net} on the socket and {header_pin.net} on the header")
    return found


def _check_supply_pins_mirrored() -> list[str]:
    """Every supply net is on a pin and on the pin mirrored about the middle, so a board turned over still joins supply to supply."""
    found: list[str] = []
    nets = constants.CHAIN_PIN_NETS
    for supply in constants.CHAIN_SUPPLY_NETS:
        if supply not in nets:
            found.append(f"supply net {supply} of CHAIN_SUPPLY_NETS is on no pin of CHAIN_PIN_NETS")
    if len(nets) != constants.CHAIN_PIN_COUNT:
        return found
    for index, net in enumerate(nets):
        mirrored = nets[constants.CHAIN_PIN_COUNT - 1 - index]
        if net in constants.CHAIN_SUPPLY_NETS and mirrored != net:
            found.append(
                f"pin {index + 1} carries supply net {net} but the mirrored pin {constants.CHAIN_PIN_COUNT - index} carries {mirrored}"
            )
    return found


def _check_lower_lugs_reach_box_floor() -> list[str]:
    return check_support.equal(
        "Z of the bottom of the lower lugs against the box floor",
        min(lug.block.z_span.start for lug in compartment.lugs()),
        constants.BOX_FLOOR_Z,
    )
