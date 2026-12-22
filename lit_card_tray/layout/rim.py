"""The rails of the tray: its foot, from the box floor (Z 0) to the underside of the floor of the tray (Z 5.6). They are printed as part of the tray body."""

from lit_card_tray import constants, models
from lit_card_tray.layout import compartment, floor


def rim_x_span() -> models.Span:
    """X extent of the rails: the same as the tray (0.3 to 288.7)."""
    return models.Span(start=constants.TRAY_START_X, end=constants.TRAY_END_X)


def rim_z_span() -> models.Span:
    """Z extent of the rails, from the box floor to the underside of the floor of the tray (0 to 5.6)."""
    return models.Span(start=constants.BOX_FLOOR_Z, end=constants.BODY_BOTTOM_Z)


def side_rails() -> list[models.Box]:
    """The two side rails under the side walls, over the whole length of the tray (part of the tray)."""
    rail = models.Box(
        x_span=rim_x_span(),
        y_span=models.Span(start=floor.inner_half_width(), end=floor.half_width()),
        z_span=rim_z_span(),
    )
    return [rail, rail.mirrored_y()]


def front_rail() -> models.Box:
    """The rail across the front end of the board compartment, from the last cell's end clearance to the tray's front end (part of the tray)."""
    return _cross_rail(models.Span(start=floor.board_compartment_span().end, end=constants.TRAY_END_X))


def board_rail() -> models.Box:
    """The rail across the back end of the board compartment, under the floor zone's back end (43.5 to 45.1; part of the tray)."""
    return _cross_rail(models.Span(start=floor.floor_zone_span().start, end=floor.board_compartment_span().start))


def wall_rail() -> models.Box:
    """The rail under the compartment wall (6.9 to 8.5; part of the tray)."""
    return _cross_rail(compartment.compartment_wall_span())


def rail_gaps() -> list[models.Box]:
    """The wire gaps of the board rail and the wall rail: |Y| <= 10.5, over the full height of the rail (Z 0 to 5.6)."""
    gaps: list[models.Box] = []
    for rail in (board_rail(), wall_rail()):
        gaps.append(
            models.Box(
                x_span=rail.x_span,
                y_span=floor.symmetric_span(constants.WIRE_WINDOW_HALF_WIDTH),
                z_span=rail.z_span,
            )
        )
    return gaps


def board_compartment_box() -> models.Box:
    """The compartment between the rails that holds the LED boards: X 45.1 to 286.9, |Y| <= inner half width, Z 0 to 5.6."""
    return models.Box(
        x_span=floor.board_compartment_span(),
        y_span=floor.symmetric_span(floor.inner_half_width()),
        z_span=rim_z_span(),
    )


def rim_solids() -> list[models.Box]:
    """The five rails of the tray before the wire gaps are cut: two side rails and the front, board and wall rails. There is no rail across the back end: the driver compartment is open below the board between the side rails."""
    return [*side_rails(), front_rail(), board_rail(), wall_rail()]


###### PRIVATE ######


def _cross_rail(x_span: models.Span) -> models.Box:
    return models.Box(
        x_span=x_span, y_span=floor.symmetric_span(floor.inner_half_width()), z_span=rim_z_span()
    )
