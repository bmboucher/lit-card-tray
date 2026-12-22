"""The eight hand-made wires between J4 on the driver board and the back-end pads of LED board A (row frame)."""

import math

from lit_card_tray import constants, models
from lit_card_tray.layout import board, compartment, driver, frames


def run_height() -> float:
    """Row-frame Z of the centre line of the long run: the wire's top touches the underside of the LED board's pad model (3.55)."""
    return constants.LED_BOARD_BOTTOM_Z - constants.PAD_MODEL_THICKNESS - constants.DRIVER_WIRE_DIAMETER / 2


def start_x() -> float:
    """Row-frame X of the wire's first point: the outer face of the J4 pad model on the driver board's back face (5.45)."""
    return frames.driver_face_x(models.BoardSide.BACK) + constants.PAD_MODEL_THICKNESS


def end_x() -> float:
    """Row-frame X of the wire's last point: the far end of the back-end pads of LED board A (48.4)."""
    return board.edge_pad_row_x_span(models.LedBoardId.A, models.PadEdge.BACK).end


def driver_wires() -> list[models.DriverWire]:
    """The eight wires in the order of ``driver.link_pads()``, each in the plane Y = the row Y of its J4 pad.

    The centre line runs from the J4 pad straight toward +X through the wire window to ``DRIVER_WIRE_EXIT_LENGTH`` beyond
    the hollow side of the compartment wall, slopes down over ``DRIVER_WIRE_SLOPE_LENGTH`` to the run height, and runs
    straight to the far end of the back-end pads of LED board A. No rail of the tray lies under a wire: the gaps in the
    wall rail and the board rail are open from the box floor to the body underside.
    """
    wires: list[models.DriverWire] = []
    for pad in driver.link_pads():
        pad_z = (pad.row_z_span.start + pad.row_z_span.end) / 2
        exit_x = compartment.compartment_wall_span().end + constants.DRIVER_WIRE_EXIT_LENGTH
        points = [
            models.ProfilePoint(x=start_x(), z=pad_z),
            models.ProfilePoint(x=exit_x, z=pad_z),
            models.ProfilePoint(x=exit_x + constants.DRIVER_WIRE_SLOPE_LENGTH, z=run_height()),
            models.ProfilePoint(x=end_x(), z=run_height()),
        ]
        wires.append(models.DriverWire(net=pad.net, row_y=pad.row_y, diameter=constants.DRIVER_WIRE_DIAMETER, points=points))
    return wires


def wire_length(wire: models.DriverWire) -> float:
    """Length of the centre line of a wire (44.678)."""
    return sum(
        math.hypot(second.x - first.x, second.z - first.z) for first, second in zip(wire.points, wire.points[1:], strict=False)
    )


def z_at(wire: models.DriverWire, row_x: float) -> float:
    """Height of the centre line of a wire at ``row_x`` (which must lie between its first and last point)."""
    for first, second in zip(wire.points, wire.points[1:], strict=False):
        if first.x <= row_x <= second.x:
            if second.x == first.x:
                return first.z
            return first.z + (second.z - first.z) * (row_x - first.x) / (second.x - first.x)
    raise ValueError(f"X={row_x} is outside wire {wire.net}")


def highest_top_z(wire: models.DriverWire, x_span: models.Span) -> float:
    """Highest point of the wire's upper surface over ``x_span``: the centre line (extreme at a corner) plus the radius."""
    xs = [x_span.start, x_span.end, *(point.x for point in wire.points if x_span.start <= point.x <= x_span.end)]
    return max(z_at(wire, row_x) for row_x in xs) + wire.diameter / 2


def lowest_bottom_z(wire: models.DriverWire, x_span: models.Span) -> float:
    """Lowest point of the wire's lower surface over ``x_span``."""
    xs = [x_span.start, x_span.end, *(point.x for point in wire.points if x_span.start <= point.x <= x_span.end)]
    return min(z_at(wire, row_x) for row_x in xs) - wire.diameter / 2
