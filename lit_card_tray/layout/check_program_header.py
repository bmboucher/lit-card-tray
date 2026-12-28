"""
Design checks of the programming header of the controller board in the controller tray: the opening above it, the
connector that goes through it and the pocket behind its solder joints.
"""

from lit_card_tray import constants, models
from lit_card_tray.layout import check_support, compartment, controller_tray, frames

MIN_ABOVE_DECK: float = 1.5
"""Least height of the seated connector above the top of the deck, so that it can be gripped."""

MIN_PIN_ENGAGEMENT: float = 4.0
"""Least length of the header pins inside the seated connector."""

MIN_TIPS_BELOW_DECK: float = 1.0
"""Least depth of the pin tips below the top of the deck."""

MIN_INSERTION_MARGIN: float = 0.5
"""Least distance from the header to the tray while the board slides in."""

MIN_LAND: float = 2.0
"""Least plastic left round the opening: to the tray's back end, to the panel and to every other opening."""

MIN_PANEL_BEHIND_POCKET: float = 0.6
"""Least thickness of the panel left behind the pocket."""


def problems() -> list[str]:
    """Every violated invariant of the programming header, its opening and its pocket."""
    opening = controller_tray.program_opening_box()
    socket = controller_tray.program_socket_box()
    tip = controller_tray.program_header_pins()[0].z_span.end
    relief = controller_tray.program_header_relief()
    found: list[str] = []
    for label, value, minimum in (
        ("height of the programming connector above the deck (CONTROLLER_PROGRAM_SOCKET_SIZE)",
         socket.z_span.end - constants.WALL_TOP_Z, MIN_ABOVE_DECK),
        ("gap between the programming connector and the component face of the board (CONTROLLER_PROGRAM_SOCKET_SIZE)",
         frames.driver_face_x(models.BoardSide.FRONT) - socket.x_span.end, 0.0),
        ("length of the header pins in the programming connector (CHAIN_HEADER_PIN_LENGTH)",
         min(tip, socket.z_span.end) - socket.z_span.start, MIN_PIN_ENGAGEMENT),
        ("pin tips of the programming header below the top of the deck (UPDI_HEADER_PIN_1)",
         constants.WALL_TOP_Z - tip, MIN_TIPS_BELOW_DECK),
        ("compartment ceiling behind the programming opening over the pin tips (UPDI_HEADER_PIN_1)",
         compartment.ceiling_z(opening.x_span.start) - tip, MIN_INSERTION_MARGIN),
        ("land between the programming opening and the tray's back end (CONTROLLER_PROGRAM_SOCKET_CLEARANCE)",
         opening.x_span.start - constants.TRAY_START_X, MIN_LAND),
        ("land between the programming opening and the panel (CONTROLLER_PROGRAM_SOCKET_CLEARANCE)",
         compartment.compartment_wall_span().start - opening.x_span.end, MIN_LAND),
        ("panel behind the pocket of the programming header (CONTROLLER_PROGRAM_RELIEF_DEPTH)",
         compartment.compartment_wall_span().end - relief.x_span.end, MIN_PANEL_BEHIND_POCKET),
    ):
        found += check_support.at_least(label, value, minimum)
    return found
