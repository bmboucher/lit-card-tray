"""
The grille in the deck of the controller tray, in the tray's row frame: rows of narrow slits along Y, cut at a slant
through the deck so that nothing inside shows from above, between solid zones round the button, the sensor, the USB
opening and the parts under the deck.

At height z a slit of the row at x lies between ``x + SHIFT (top - z) / thickness`` and that plus the slit width.
"""

import math

import shapely
import shapely.geometry.base
import shapely.ops

from lit_card_tray import constants, models
from lit_card_tray.layout import controller_joint, controller_tray, floor, powerboost

_CIRCLE_QUARTER_SEGMENTS: int = 64
"""Segments per quarter circle of a round solid zone."""


def rows() -> list[float]:
    """X of the back edge of each row of slits at the top of the deck."""
    margin = constants.CONTROLLER_GRILLE_EDGE_MARGIN
    first = controller_tray.panel_x() + margin
    last = controller_tray.deck_top_front_x() - margin - constants.CONTROLLER_GRILLE_SLIT_WIDTH
    count = math.floor((last - first) / constants.CONTROLLER_GRILLE_PITCH) + 1
    return [first + index * constants.CONTROLLER_GRILLE_PITCH for index in range(count)]


def segments() -> list[models.Span]:
    """Y extent of the segments of a row between its cross ribs, the same in every row, centred on the centreline."""
    length, rib = constants.CONTROLLER_GRILLE_SEGMENT_LENGTH, constants.CONTROLLER_GRILLE_CROSS_RIB
    count = math.floor((2 * constants.CONTROLLER_GRILLE_SIDE_LIMIT + rib) / (length + rib))
    total = count * length + (count - 1) * rib
    starts = [-total / 2 + index * (length + rib) for index in range(count)]
    return [models.Span(start=start, end=start + length) for start in starts]


def solid_zones() -> list[models.PlanZone]:
    """The named areas of the deck that no slit may enter."""
    hole_x = controller_tray.deck_hole_x()
    margin = constants.CONTROLLER_GRILLE_PART_MARGIN
    opening = powerboost.usb_opening()
    return [
        _circle("button", hole_x, constants.CONTROLLER_BUTTON_ROW_Y, constants.CONTROLLER_BUTTON_ZONE_RADIUS),
        _circle("sensor", hole_x, constants.CONTROLLER_SENSOR_ROW_Y, constants.CONTROLLER_SENSOR_ZONE_RADIUS),
        _rectangles("usb", [(opening.x_span, opening.y_span)], constants.CONTROLLER_USB_FRAME),
        _rectangles("powerboost", _powerboost_outlines(), margin),
        _rectangles("joint", _joint_outlines(), margin),
    ]


def zone_shape(zone: models.PlanZone) -> shapely.geometry.base.BaseGeometry:
    """The area of a solid zone."""
    return shapely.ops.unary_union(
        [shapely.Polygon([(point.x, point.row_y) for point in outline]) for outline in zone.outlines]
    )


def swept_strip(slit: models.Prism) -> shapely.geometry.base.BaseGeometry:
    """The area in plan that a slit passes through on its way through the deck."""
    across = [point.x for point in slit.profile]
    return shapely.box(min(across), slit.y_span.start, max(across), slit.y_span.end)


def slits() -> list[models.Prism]:
    """Every slit, as its section (X, Z) between the top and the underside of the deck and its Y extent."""
    blocked = shapely.ops.unary_union([zone_shape(zone) for zone in solid_zones()])
    result: list[models.Prism] = []
    for row_x in rows():
        for segment in segments():
            for y_span in _free_spans(row_x, segment, blocked):
                result.append(models.Prism(profile=_section(row_x), y_span=y_span))
    return result


def slant_angle() -> float:
    """Angle from vertical of the slits (radians)."""
    return math.atan(constants.CONTROLLER_GRILLE_SHIFT / constants.CONTROLLER_DECK_THICKNESS)


def open_area() -> float:
    """Area of all slits at a surface of the deck (224.4 mm2)."""
    return sum(slit.y_span.length for slit in slits()) * constants.CONTROLLER_GRILLE_SLIT_WIDTH


def flow_area() -> float:
    """Area of all slits across their own direction (200.7 mm2)."""
    return open_area() * math.cos(slant_angle())


def sight_band() -> tuple[float, float]:
    """The angles from vertical (radians), leaning toward +X going down, between which a straight line passes a slit."""
    shift, width = constants.CONTROLLER_GRILLE_SHIFT, constants.CONTROLLER_GRILLE_SLIT_WIDTH
    thickness = constants.CONTROLLER_DECK_THICKNESS
    return math.atan((shift - width) / thickness), math.atan((shift + width) / thickness)


def press_stress(force: float) -> float:
    """Bending stress (MPa) at the section through the button hole when ``force`` (N) presses the button and only the
    panel carries the solid zone, a strip as wide as the zone."""
    arm = controller_tray.deck_hole_x() - controller_tray.panel_x()
    wide = 2 * constants.CONTROLLER_BUTTON_ZONE_RADIUS - constants.CONTROLLER_BUTTON_HOLE_DIAMETER
    return 6 * force * arm / (wide * constants.CONTROLLER_DECK_THICKNESS**2)


def rib_stress(force: float) -> float:
    """Bending stress (MPa) in one rib between two slits with ``force`` (N) at mid span, simply supported."""
    wide = constants.CONTROLLER_GRILLE_PITCH - constants.CONTROLLER_GRILLE_SLIT_WIDTH
    section_modulus = wide * constants.CONTROLLER_DECK_THICKNESS**2 / 6
    return force * constants.CONTROLLER_GRILLE_SEGMENT_LENGTH / 4 / section_modulus


###### PRIVATE ######


def _section(row_x: float) -> list[models.ProfilePoint]:
    top, bottom = controller_tray.deck_z_span().end, controller_tray.deck_z_span().start
    width, shift = constants.CONTROLLER_GRILLE_SLIT_WIDTH, constants.CONTROLLER_GRILLE_SHIFT
    return [
        models.ProfilePoint(x=row_x, z=top),
        models.ProfilePoint(x=row_x + width, z=top),
        models.ProfilePoint(x=row_x + width + shift, z=bottom),
        models.ProfilePoint(x=row_x + shift, z=bottom),
    ]


def _free_spans(row_x: float, segment: models.Span, blocked: shapely.geometry.base.BaseGeometry) -> list[models.Span]:
    """What is left of a segment of a row after the Y intervals in which a solid zone meets the slit's swept strip."""
    reach = constants.CONTROLLER_GRILLE_SLIT_WIDTH + constants.CONTROLLER_GRILLE_SHIFT
    taken = blocked.intersection(shapely.box(row_x, segment.start, row_x + reach, segment.end))
    parts = [part for part in shapely.get_parts(taken) if not part.is_empty]
    cuts = sorted((float(part.bounds[1]), float(part.bounds[3])) for part in parts)

    result: list[models.Span] = []
    cursor = segment.start
    for low, high in [*cuts, (segment.end, segment.end)]:
        if low - cursor >= constants.CONTROLLER_GRILLE_MIN_SLIT_LENGTH:
            result.append(models.Span(start=cursor, end=low))
        cursor = max(cursor, high)
    return result


def _circle(name: str, center_x: float, center_y: float, radius: float) -> models.PlanZone:
    shape = shapely.Point(center_x, center_y).buffer(radius, quad_segs=_CIRCLE_QUARTER_SEGMENTS)
    outline = [models.PlanPoint(x=x, row_y=row_y) for x, row_y in shape.exterior.coords]
    return models.PlanZone(name=name, outlines=[outline])


def _rectangles(name: str, outlines: list[tuple[models.Span, models.Span]], margin: float) -> models.PlanZone:
    """A zone of rectangles (X span, Y span), each grown by ``margin`` on every side."""
    result: list[list[models.PlanPoint]] = []
    for x_span, y_span in outlines:
        x_low, x_high = x_span.start - margin, x_span.end + margin
        y_low, y_high = y_span.start - margin, y_span.end + margin
        corners = [(x_low, y_low), (x_high, y_low), (x_high, y_high), (x_low, y_high)]
        result.append([models.PlanPoint(x=x, row_y=row_y) for x, row_y in corners])
    return models.PlanZone(name=name, outlines=result)


def _powerboost_outlines() -> list[tuple[models.Span, models.Span]]:
    """The PowerBoost in plan: its board with the block of parts, and its two bosses."""
    plate = powerboost.plate_box()
    board = models.Span(start=plate.x_span.start, end=powerboost.parts_box().x_span.end)
    return [(board, plate.y_span), *((boss.block.x_span, boss.block.y_span) for boss in powerboost.bosses())]


def _joint_outlines() -> list[tuple[models.Span, models.Span]]:
    inner, outer = controller_joint.boss_inner_y(), floor.inner_half_width()
    x_span = controller_joint.boss_x_span()
    return [(x_span, models.Span(start=inner, end=outer)), (x_span, models.Span(start=-outer, end=-inner))]
