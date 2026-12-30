# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false
# (manifold3d and trimesh ship incomplete type information; this file only calls them)
"""The solids of the pictures of the solder jig: boards, chain connectors with their tails, and screws."""

import trimesh

from lit_card_tray import constants, models
from lit_card_tray.layout import driver
from lit_card_tray.mechanical import mesh_models, solids
from lit_card_tray.mechanical import models as mech_models
from lit_card_tray.solder_jig import models as jig_models
from lit_card_tray.solder_jig import placement

_TAIL_LENGTH: float = 1.5
"""Length drawn of a connector tail above the back face of a board."""
_CONTACT_CHANNEL: float = 1.0
"""Width of the square channel drawn for a contact of an opened socket."""
_CHANNEL_CLOSED_END: float = 1.0
"""Plastic drawn at the closed end of a contact channel. The channel runs the same distance past the entry face."""
_HOLE_OVERSHOOT: float = 1.0
"""Distance by which the cut of a mounting hole runs past both faces of a board."""
_AXIS_Z: int = 2


def jig_part(mesh: trimesh.Trimesh) -> mesh_models.PartMesh:
    """The exported jig as a part of a scene."""
    spec = mech_models.PartSpec(name=jig_models.ScenePartName.JIG, kind=mech_models.PartKind.BODY)
    return mesh_models.PartMesh(spec=spec, mesh=mesh)


def junction_x() -> float:
    """Jig x halfway between the boards of positions 0 and 1."""
    return (placement.board_origin_x(0) + constants.DRIVER_BOARD_WIDTH + placement.board_origin_x(1)) / 2


def front_pin_y() -> float:
    """Jig y of the axis of the header pin nearest the front."""
    return min(pin.y_span.center for pin in placement.header_pin_boxes(1))


def in_use_parts(plan: jig_models.SolderJigPlan, open_sockets: bool = False) -> list[mesh_models.PartMesh]:
    """Two boards on the posts, each with its socket, pin header and four screws. With ``open_sockets`` the socket bodies
    have their contact channels, so that a cut through them shows the pins."""
    parts: list[mesh_models.PartMesh] = []
    for position in range(constants.SOLDER_JIG_BOARD_COUNT):
        posts = [post for post in plan.posts if post.position == position]
        parts.append(_part("board", mech_models.PartKind.DRIVER_BOARD, _board(plan, position, posts)))
        kind = mech_models.PartKind.CHAIN_CONNECTOR
        parts.append(_part(jig_models.ScenePartName.SOCKET, kind, _socket(plan, position, open_sockets)))
        parts.append(_part(jig_models.ScenePartName.HEADER, kind, _header(plan, position)))
        parts += [_part("screw", mech_models.PartKind.SCREW, _screw(plan, post)) for post in posts]
    return parts


###### PRIVATE ######


def _part(name: str, kind: mech_models.PartKind, solid: solids.Solid) -> mesh_models.PartMesh:
    return mesh_models.PartMesh(spec=mech_models.PartSpec(name=name, kind=kind), mesh=solids.to_mesh(solid))


def _block(box: models.Box) -> solids.Solid:
    return solids.block(
        (box.x_span.start, box.x_span.end), (box.y_span.start, box.y_span.end), (box.z_span.start, box.z_span.end)
    )


def _board(plan: jig_models.SolderJigPlan, position: int, posts: list[jig_models.JigPost]) -> solids.Solid:
    low = placement.board_origin_x(position)
    front = constants.SOLDER_JIG_BASE_MARGIN
    z_range = (plan.board_face_z, plan.board_face_z + constants.DRIVER_BOARD_THICKNESS)
    board = solids.block(
        (low, low + constants.DRIVER_BOARD_WIDTH), (front, front + constants.DRIVER_BOARD_HEIGHT), z_range
    )
    for post in posts:
        span = (z_range[0] - _HOLE_OVERSHOOT, z_range[1] + _HOLE_OVERSHOOT)
        board = solids.difference(board, solids.cylinder(_AXIS_Z, span, (post.x, post.y), constants.MOUNT_HOLE_DIAMETER))
    return board


def _tails(plan: jig_models.SolderJigPlan, position: int, kind: models.ChainConnectorKind) -> list[solids.Solid]:
    """The leads of a connector, from the back of its body to the pin holes and out of the back face of the board, where
    they are soldered."""
    half = constants.CHAIN_HEADER_PIN_WIDTH / 2
    axis_z = plan.board_face_z - constants.CHAIN_PIN_AXIS_HEIGHT
    top = plan.board_face_z + constants.DRIVER_BOARD_THICKNESS + _TAIL_LENGTH
    body = placement.chain_body_box(position, kind).x_span
    tails: list[solids.Solid] = []
    for center in [placement.to_jig(position, pin.center) for pin in driver.chain_pins(kind)]:
        across = (center.y - half, center.y + half)
        body_side = min((body.start, body.end), key=lambda end: abs(end - center.x))
        reach = (min(body_side, center.x - half), max(body_side, center.x + half))
        tails.append(solids.block((center.x - half, center.x + half), across, (axis_z - half, top)))
        tails.append(solids.block(reach, across, (axis_z - half, axis_z + half)))
    return tails


def _socket(plan: jig_models.SolderJigPlan, position: int, opened: bool) -> solids.Solid:
    body = placement.chain_body_box(position, models.ChainConnectorKind.SOCKET)
    solid = _block(body)
    if opened:
        half = _CONTACT_CHANNEL / 2
        axis_z = plan.board_face_z - constants.CHAIN_PIN_AXIS_HEIGHT
        for center in [placement.to_jig(position, pin.center) for pin in driver.chain_pins(models.ChainConnectorKind.SOCKET)]:
            channel = solids.block(
                (body.x_span.start + _CHANNEL_CLOSED_END, body.x_span.end + _CHANNEL_CLOSED_END),
                (center.y - half, center.y + half),
                (axis_z - half, axis_z + half),
            )
            solid = solids.difference(solid, channel)
    return solids.union([solid, *_tails(plan, position, models.ChainConnectorKind.SOCKET)])


def _header(plan: jig_models.SolderJigPlan, position: int) -> solids.Solid:
    body = _block(placement.chain_body_box(position, models.ChainConnectorKind.HEADER))
    pins = [_block(pin) for pin in placement.header_pin_boxes(position)]
    return solids.union([body, *pins, *_tails(plan, position, models.ChainConnectorKind.HEADER)])


def _screw(plan: jig_models.SolderJigPlan, post: jig_models.JigPost) -> solids.Solid:
    seat = plan.board_face_z + constants.DRIVER_BOARD_THICKNESS
    head = solids.cylinder(_AXIS_Z, (seat, seat + constants.SCREW_HEAD_HEIGHT), (post.x, post.y), constants.SCREW_HEAD_DIAMETER)
    shank = solids.cylinder(_AXIS_Z, (seat - constants.SCREW_LENGTH, seat), (post.x, post.y), constants.SCREW_DIAMETER)
    return solids.union([head, shank])
