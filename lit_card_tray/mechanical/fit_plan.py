"""Plan shapes that the layout gives, as areas to compare with what the meshes show: the floor of the tray that is printed on
support, and the area on which a piece stands on the bed or the box floor."""

import typing

import manifold3d

from lit_card_tray import constants, models
from lit_card_tray.layout import compartment, controller_tray, floor, grille, joints, powerboost, rim
from lit_card_tray.mechanical import solids

AREA_TOLERANCE: float = 0.5
"""Largest difference in mm^2 between a plan area of the layout and the area of the faces that print it. The holes in the
meshes are polygons whose area is a little below the circle's."""

CIRCLE_SEGMENTS: int = 96
"""Number of sides of the circles that stand for the insert holes."""

_FAR: float = 1.0e3
"""Distance beyond the tray at which the region of a piece is closed."""


def rectangle(x_range: solids.Range, y_range: solids.Range) -> manifold3d.CrossSection:
    """The rectangle with the given X and Y intervals."""
    return manifold3d.CrossSection(
        [[(x_range[0], y_range[0]), (x_range[1], y_range[0]), (x_range[1], y_range[1]), (x_range[0], y_range[1])]]
    )


def box_plan(box: models.Box) -> manifold3d.CrossSection:
    """The plan outline of a box of the layout."""
    return rectangle((box.x_span.start, box.x_span.end), (box.y_span.start, box.y_span.end))


def piece_region(piece: models.PieceId, row_z: float, cut: models.SplitCut | None = None) -> manifold3d.CrossSection:
    """The plan region at height ``row_z`` on the side of the cut of the given body piece that the piece occupies,
    bounded by the cut itself (its keys included). Without ``cut`` it is the cut of the regular tray."""
    boundary = [(point.x, point.y) for point in joints.split_boundary(piece, row_z, cut)]
    if piece == models.PieceId.BACK:
        corners = [(-_FAR, boundary[-1][1]), (-_FAR, boundary[0][1])]
        return manifold3d.CrossSection([[*boundary, *corners]])
    corners = [(_FAR, boundary[0][1]), (_FAR, boundary[-1][1])]
    return manifold3d.CrossSection([[*reversed(boundary), *corners]])


def floor_area(piece: models.PieceId) -> float:
    """Plan area of the underside of the tray floor within one piece: the board compartment and the wire gap of the board
    rail and the foot of the wall behind slot 0, less the LED cavities and the insert holes."""
    return float(floor_region(piece).area())


def floor_region(piece: models.PieceId) -> manifold3d.CrossSection:
    """Plan region of the underside of the tray floor within one piece (the region whose area is ``floor_area``)."""
    region = _floor_outline()
    cut = [box_plan_of_rect(cavity) for cavity in floor.cavities()]
    cut += [
        manifold3d.CrossSection.circle(hole.radius, CIRCLE_SEGMENTS).translate((hole.x_span.start, hole.y_span.start))
        for hole in floor.led_insert_holes()
    ]
    remaining = region - manifold3d.CrossSection.batch_boolean(cut, manifold3d.OpType.Add)
    return remaining ^ piece_region(piece, constants.BODY_BOTTOM_Z)


def floor_bounds(piece: models.PieceId) -> tuple[float, float, float, float]:
    """X low, Y low, X high and Y high of the underside of the tray floor within one piece."""
    shape = _floor_outline() ^ piece_region(piece, constants.BODY_BOTTOM_Z)
    values = typing.cast(tuple[float, float, float, float], shape.bounds())  # pyright: ignore[reportUnknownMemberType]
    return values


def standing_area(piece: models.PieceId) -> float:
    """Plan area on which one piece stands on the bed or the box floor: the rails less their wire gaps and the cut between
    the pieces (the rails include the two foot blocks), plus the feet of the lower lugs."""
    shapes = [box_plan(box) for box in rim.rim_solids()]
    shapes += [box_plan(lug.block) for lug in compartment.lugs() if lug.block.z_span.start <= constants.BOX_FLOOR_Z]
    union = manifold3d.CrossSection.batch_boolean(shapes, manifold3d.OpType.Add)
    gaps = manifold3d.CrossSection.batch_boolean([box_plan(gap) for gap in rim.rail_gaps()], manifold3d.OpType.Add)
    return float(((union - gaps) ^ piece_region(piece, constants.BOX_FLOOR_Z)).area())


def lug_footprints() -> manifold3d.CrossSection:
    """Plan region under or over the four lugs of the controller board."""
    return manifold3d.CrossSection.batch_boolean(
        [box_plan(lug.block) for lug in controller_tray.lugs()], manifold3d.OpType.Add
    )


def foot_block_faces() -> list[manifold3d.CrossSection]:
    """Plan region of the face of each foot block that looks into the compartment (printed on support in the back piece,
    which lies deck down): the block up to the compartment wall, within the compartment, less the lugs."""
    half = constants.DRIVER_COMPARTMENT_HALF_WIDTH
    wall = compartment.compartment_wall_span().start
    inside = rectangle((constants.TRAY_START_X, wall), (-half, half))
    return [(box_plan(block) ^ inside) - lug_footprints() for block in controller_tray.foot_blocks()]


def deck_top_region() -> manifold3d.CrossSection:
    """Plan region of the top of the deck and of the back end, on which the back piece stands on the bed: all of it up to
    the front edge of the deck's top, less the button hole, the sensor seat, the USB opening, the programming opening and
    the slits."""
    half = floor.half_width()
    region = rectangle((constants.TRAY_START_X, controller_tray.deck_top_front_x()), (-half, half))
    top = controller_tray.deck_z_span().end
    cut = [box_plan(controller_tray.program_opening_box())]
    for slit in grille.slits():
        across = [point.x for point in slit.profile if point.z == top]
        cut.append(rectangle((min(across), max(across)), _span(slit.y_span)))
    cut += [_circle(hole) for hole in (controller_tray.button_hole(), controller_tray.sensor_seat())]
    low, high = powerboost.usb_opening_caps()
    cut += [_circle(low), _circle(high)]
    cut.append(rectangle(_span(powerboost.usb_opening().x_span), (low.y_span.start, high.y_span.start)))
    return region - manifold3d.CrossSection.batch_boolean(cut, manifold3d.OpType.Add)


def box_plan_of_rect(rect: models.Rect) -> manifold3d.CrossSection:
    """The plan outline of a rectangle of the layout."""
    return rectangle(_span(rect.x_span), _span(rect.y_span))


###### PRIVATE ######


def _floor_outline() -> manifold3d.CrossSection:
    """Plan region of the underside of the tray floor before the cavities and holes: the board compartment, the wire gap
    of the board rail, and the foot of the wall behind slot 0, which reaches back past the board rail to the hollow and
    is a downward face between the two foot blocks."""
    half = floor.inner_half_width()
    region = rectangle(_span(floor.board_compartment_span()), (-half, half))
    foot = rectangle((compartment.hollow_front_x(), floor.floor_zone_span().start), (-half, half))
    foot -= manifold3d.CrossSection.batch_boolean([box_plan(block) for block in rim.foot_blocks()], manifold3d.OpType.Add)
    return region + foot + box_plan(rim.rail_gaps()[0])


def _circle(rod: models.Cylinder) -> manifold3d.CrossSection:
    """The plan outline of a vertical rod."""
    return manifold3d.CrossSection.circle(rod.radius, CIRCLE_SEGMENTS).translate((rod.x_span.start, rod.y_span.start))


def _span(span: models.Span) -> solids.Range:
    return (span.start, span.end)
