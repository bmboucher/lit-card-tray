"""The solder jig as a plan, derived from the SOLDER JIG constants and the layout of the driver board."""

from lit_card_tray import constants, models
from lit_card_tray.layout import driver
from lit_card_tray.solder_jig import models as jig_models
from lit_card_tray.solder_jig import placement

_SOCKET_LABEL: str = "J1"
_HEADER_LABEL: str = "J2"


def build_plan() -> jig_models.SolderJigPlan:
    """The jig with four posts and one socket pedestal per board position."""
    positions = range(constants.SOLDER_JIG_BOARD_COUNT)
    pedestals = [_pedestal(position) for position in positions]
    last_board_x = placement.board_origin_x(constants.SOLDER_JIG_BOARD_COUNT - 1)
    return jig_models.SolderJigPlan(
        length=last_board_x + constants.DRIVER_BOARD_WIDTH + constants.SOLDER_JIG_BASE_MARGIN,
        width=2 * constants.SOLDER_JIG_BASE_MARGIN + constants.DRIVER_BOARD_HEIGHT,
        base_thickness=constants.SOLDER_JIG_BASE_THICKNESS,
        corner_radius=constants.SOLDER_JIG_BASE_CORNER_RADIUS,
        post_height=constants.SOLDER_JIG_POST_HEIGHT,
        post_top_diameter=constants.SOLDER_JIG_POST_TOP_DIAMETER,
        post_base_diameter=constants.SOLDER_JIG_POST_BASE_DIAMETER,
        hole_diameter=constants.INSERT_HOLE_DIAMETER_VERTICAL,
        hole_depth=constants.SOLDER_JIG_INSERT_HOLE_DEPTH,
        pedestal_chamfer=constants.SOLDER_JIG_PEDESTAL_CHAMFER,
        posts=[post for position in positions for post in _posts(position)],
        pedestals=pedestals,
        labels=[label for pedestal in pedestals for label in _labels(pedestal)],
    )


def label_width(text: str) -> float:
    """Estimated width of an engraved name."""
    return len(text) * constants.SOLDER_JIG_TEXT_SIZE * constants.SOLDER_JIG_TEXT_WIDTH_PER_SIZE


###### PRIVATE ######


def _posts(position: int) -> list[jig_models.JigPost]:
    centers = [placement.to_jig(position, hole.center) for hole in driver.mount_holes()]
    return [jig_models.JigPost(position=position, x=center.x, y=center.y) for center in centers]


def _pedestal(position: int) -> jig_models.JigPedestal:
    """Under the body of the socket J1. The pin header has none: the socket it is plugged into holds it."""
    body = placement.chain_body_box(position, models.ChainConnectorKind.SOCKET)
    return jig_models.JigPedestal(
        position=position,
        footprint=models.Rect(x_span=body.x_span, y_span=body.y_span),
        top_z=placement.board_face_z() - constants.CHAIN_BODY_HEIGHT - constants.SOLDER_JIG_PEDESTAL_GAP,
    )


def _labels(pedestal: jig_models.JigPedestal) -> list[jig_models.JigLabel]:
    """"J1" beside the pedestal and "J2" near the header end, both on the side toward the middle of the board."""
    connector_y = placement.to_jig(pedestal.position, models.BoardPoint(x=0.0, y=constants.CHAIN_CENTER_Y)).y
    socket_x = (
        pedestal.footprint.x_span.start - constants.SOLDER_JIG_SOCKET_LABEL_GAP - label_width(_SOCKET_LABEL) / 2
    )
    header_x = placement.board_origin_x(pedestal.position) + constants.SOLDER_JIG_HEADER_LABEL_INSET
    return [
        jig_models.JigLabel(text=_SOCKET_LABEL, x=socket_x, y=connector_y),
        jig_models.JigLabel(text=_HEADER_LABEL, x=header_x, y=connector_y),
    ]
