"""The rails of the tray: its foot, from the box floor (Z 0) to the underside of the floor of the tray (Z 3.6). They are printed as part of the tray body.

There is no rail across the back end. Beside the driver compartment the side rails are only as thick as the compartment
side walls, and two foot blocks between the driver board and the board rail give the print more contact with the bed
while keeping the wire passage (|Y| below the wire gaps) open from the back end to the LED boards.

The controller tray uses the same rails with its own underside, which it passes as ``underside_z``; without it the
functions give the rails of the regular tray."""

from lit_card_tray import constants, models
from lit_card_tray.layout import compartment, floor


def rim_z_span(underside_z: float | None = None) -> models.Span:
    """Z extent of the rails, from the box floor to the underside of the floor of the tray (0 to 3.6)."""
    return models.Span(start=constants.BOX_FLOOR_Z, end=constants.BODY_BOTTOM_Z if underside_z is None else underside_z)


def side_rails(underside_z: float | None = None) -> list[models.Box]:
    """The two side rails under the side walls, from the compartment wall to the front end of the tray (part of the tray)."""
    rail = models.Box(
        x_span=models.Span(start=compartment.compartment_wall_span().start, end=constants.TRAY_END_X),
        y_span=models.Span(start=floor.inner_half_width(), end=floor.half_width()),
        z_span=rim_z_span(underside_z),
    )
    return [rail, rail.mirrored_y()]


def compartment_side_rails(underside_z: float | None = None) -> list[models.Box]:
    """The two rails under the thinner side walls beside the driver compartment (X 0.3 to the compartment wall).

    They continue those walls down to the box floor, so that nothing of the rails lies in the path of the driver
    board's edges as the board slides in from the back end.
    """
    rail = models.Box(
        x_span=models.Span(start=constants.TRAY_START_X, end=compartment.compartment_wall_span().start),
        y_span=models.Span(start=constants.DRIVER_COMPARTMENT_HALF_WIDTH, end=floor.half_width()),
        z_span=rim_z_span(underside_z),
    )
    return [rail, rail.mirrored_y()]


def foot_blocks() -> list[models.Box]:
    """The two foot blocks that give the print more contact with the bed (part of the tray).

    They run from the tray's back end to the board rail, from the edge of the larger wire gap out to the side of the
    tray, and from the box floor up to ``FOOT_BLOCK_BOARD_CLEARANCE`` below the driver board's bottom edge. The
    passage below the gap edge stays open from the back end to the LED boards, so the wires are not obstructed.
    """
    inner_edge = max(gap.y_span.end for gap in rail_gaps())
    block = models.Box(
        x_span=models.Span(start=constants.TRAY_START_X, end=board_rail().x_span.start),
        y_span=models.Span(start=inner_edge, end=floor.half_width()),
        z_span=models.Span(
            start=constants.BOX_FLOOR_Z, end=constants.DRIVER_BOARD_BOTTOM_Z - constants.FOOT_BLOCK_BOARD_CLEARANCE
        ),
    )
    return [block, block.mirrored_y()]


def front_rail(underside_z: float | None = None) -> models.Box:
    """The rail across the front end of the board compartment, from the last cell's end clearance to the tray's front end (part of the tray)."""
    return _cross_rail(models.Span(start=floor.board_compartment_span().end, end=constants.TRAY_END_X), underside_z)


def board_rail(underside_z: float | None = None) -> models.Box:
    """The rail across the back end of the board compartment, under the floor zone's back end (43.5 to 45.1; part of the tray)."""
    return _cross_rail(models.Span(start=floor.floor_zone_span().start, end=floor.board_compartment_span().start), underside_z)


def wall_rail(underside_z: float | None = None) -> models.Box:
    """The rail under the compartment wall (9.95 to 11.55; part of the tray)."""
    return _cross_rail(compartment.compartment_wall_span(), underside_z)


def rail_gaps(underside_z: float | None = None) -> list[models.Box]:
    """The wire gaps of the board rail and the wall rail: |Y| <= 10.5, over the full height of the rail (Z 0 to 3.6)."""
    gaps: list[models.Box] = []
    for rail in (board_rail(underside_z), wall_rail(underside_z)):
        gaps.append(
            models.Box(
                x_span=rail.x_span,
                y_span=floor.symmetric_span(constants.WIRE_WINDOW_HALF_WIDTH),
                z_span=rail.z_span,
            )
        )
    return gaps


def board_compartment_box() -> models.Box:
    """The compartment between the rails that holds the LED boards: X 45.1 to 286.9, |Y| <= inner half width, Z 0 to 3.6."""
    return models.Box(
        x_span=floor.board_compartment_span(),
        y_span=floor.symmetric_span(floor.inner_half_width()),
        z_span=rim_z_span(),
    )


def rim_solids() -> list[models.Box]:
    """The rails and the foot blocks of the tray (nine boxes) before the wire gaps are cut: the two side rails, the two rails beside the driver compartment, the front, board and wall rails, and the two foot blocks. There is no rail across the back end: the wire passage between the foot blocks is open from the back end to the LED board compartment."""
    return [*ungapped_solids(), board_rail(), wall_rail()]


def ungapped_solids() -> list[models.Box]:
    """The boxes of ``rim_solids`` that the wire gaps do not cut: all but the board rail and the wall rail."""
    return [*side_rails(), *compartment_side_rails(), front_rail(), *foot_blocks()]


###### PRIVATE ######


def _cross_rail(x_span: models.Span, underside_z: float | None) -> models.Box:
    return models.Box(x_span=x_span, y_span=floor.symmetric_span(floor.inner_half_width()), z_span=rim_z_span(underside_z))
