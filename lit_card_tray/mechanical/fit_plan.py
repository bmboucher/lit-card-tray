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


def piece_region(piece: models.PieceId, row_z: float) -> manifold3d.CrossSection:
    """The plan region at height ``row_z`` on the side of the cut of the given body piece that the piece occupies,
    bounded by the cut itself (its keys included)."""
    boundary = [(point.x, point.y) for point in joints.split_boundary(piece, row_z)]
    if piece == models.PieceId.BACK:
        corners = [(-_FAR, boundary[-1][1]), (-_FAR, boundary[0][1])]
        return manifold3d.CrossSection([[*boundary, *corners]])
    corners = [(_FAR, boundary[0][1]), (_FAR, boundary[-1][1])]
    return manifold3d.CrossSection([[*reversed(boundary), *corners]])


def floor_area(piece: models.PieceId) -> float:
    """Plan area of the underside of the tray floor within one piece: the board compartment and the wire gap of the board
    rail, less the LED cavities and the insert holes."""
    return float(floor_region(piece).area())


def floor_region(piece: models.PieceId) -> manifold3d.CrossSection:
    """Plan region of the underside of the tray floor within one piece (the region whose area is ``floor_area``)."""
    gap = rim.rail_gaps()[0]
    region = rectangle(_span(floor.board_compartment_span()), (-floor.inner_half_width(), floor.inner_half_width()))
    region = region + box_plan(gap)
    cut = [box_plan_of_rect(cavity) for cavity in floor.cavities()]
    cut += [
        manifold3d.CrossSection.circle(hole.radius, CIRCLE_SEGMENTS).translate((hole.x_span.start, hole.y_span.start))
        for hole in floor.led_insert_holes()
    ]
    remaining = region - manifold3d.CrossSection.batch_boolean(cut, manifold3d.OpType.Add)
    return remaining ^ piece_region(piece, constants.BODY_BOTTOM_Z)


def floor_bounds(piece: models.PieceId) -> tuple[float, float, float, float]:
    """X low, Y low, X high and Y high of the underside of the tray floor within one piece."""
    gap = rim.rail_gaps()[0]
    region = rectangle(_span(floor.board_compartment_span()), (-floor.inner_half_width(), floor.inner_half_width()))
    shape = (region + box_plan(gap)) ^ piece_region(piece, constants.BODY_BOTTOM_Z)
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


def deck_lip_box() -> models.Box:
    """The strip of the underside of the controller tray's deck that the panel, the USB opening and the two bosses of the
    PowerBoost enclose: a patch of its own, apart from the rest of the underside."""
    lower, upper = powerboost.bosses()
    height = controller_tray.deck_z_span().start
    return models.Box(
        x_span=models.Span(start=controller_tray.panel_x(), end=powerboost.usb_opening().x_span.start),
        y_span=models.Span(start=lower.block.y_span.end, end=upper.block.y_span.start),
        z_span=models.Span(start=height, end=height),
    )


def deck_underside_region() -> manifold3d.CrossSection:
    """Plan region of the underside of the deck that is printed on support: from the panel to its front edge over the
    full width, less the openings of the slits, the button hole, the sensor's lead hole, the USB opening, the footprints of
    the PowerBoost bosses and the strip of ``deck_lip_box``."""
    half = floor.half_width()
    under = controller_tray.deck_z_span().start
    region = rectangle((controller_tray.panel_x(), controller_tray.deck_front_x()), (-half, half))
    cut = [box_plan(powerboost.usb_opening()), box_plan(deck_lip_box())]
    cut += [box_plan(boss.block) for boss in powerboost.bosses()]
    for slit in grille.slits():
        across = [point.x for point in slit.profile if point.z == under]
        cut.append(rectangle((min(across), max(across)), _span(slit.y_span)))
    cut += [
        manifold3d.CrossSection.circle(hole.radius, CIRCLE_SEGMENTS).translate((hole.x_span.start, hole.y_span.start))
        for hole in (controller_tray.button_hole(), controller_tray.sensor_lead_hole())
    ]
    return region - manifold3d.CrossSection.batch_boolean(cut, manifold3d.OpType.Add)


def deck_column_region() -> manifold3d.CrossSection:
    """The part of ``deck_underside_region`` under which support reaches the bed: all but what lies over the two locating
    tenons, on which the support above them stands."""
    tenons = [box_plan(tenon.block) for tenon in controller_tray.tenons()]
    return deck_underside_region() - manifold3d.CrossSection.batch_boolean(tenons, manifold3d.OpType.Add)


def box_plan_of_rect(rect: models.Rect) -> manifold3d.CrossSection:
    """The plan outline of a rectangle of the layout."""
    return rectangle(_span(rect.x_span), _span(rect.y_span))


###### PRIVATE ######


def _span(span: models.Span) -> solids.Range:
    return (span.start, span.end)
