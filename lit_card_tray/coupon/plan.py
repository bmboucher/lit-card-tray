"""The coupon as a plan: its outline and holes, derived from the INSERT FIT COUPON constants."""

from lit_card_tray import constants
from lit_card_tray.coupon import models


def build_plan() -> models.CouponPlan:
    """The coupon with one column of four holes per candidate diameter."""
    columns = [
        models.CouponColumn(
            x=constants.INSERT_COUPON_END_MARGIN + index * constants.INSERT_COUPON_PITCH, diameter=diameter
        )
        for index, diameter in enumerate(constants.INSERT_COUPON_DIAMETERS)
    ]
    height = constants.BODY_BOTTOM_Z + constants.LED_INSERT_HOLE_DEPTH + constants.INSERT_COUPON_SKIN
    return models.CouponPlan(
        length=2 * constants.INSERT_COUPON_END_MARGIN + (len(columns) - 1) * constants.INSERT_COUPON_PITCH,
        block_width=constants.INSERT_COUPON_BLOCK_WIDTH,
        shelf_width=constants.INSERT_COUPON_SHELF_WIDTH,
        rail_width=constants.INSERT_COUPON_RAIL_WIDTH,
        height=height,
        shelf_underside_z=constants.BODY_BOTTOM_Z,
        columns=columns,
        holes=[hole for column in columns for hole in _column_holes(column, height)],
    )


###### PRIVATE ######


def _column_holes(column: models.CouponColumn, height: float) -> list[models.CouponHole]:
    mouths = {
        models.HoleOrientation.HORIZONTAL: (column.x, 0.0, constants.INSERT_COUPON_HORIZONTAL_Z),
        models.HoleOrientation.UPWARD: (column.x, constants.INSERT_COUPON_VERTICAL_Y, height),
        models.HoleOrientation.ON_BED: (column.x, constants.INSERT_COUPON_VERTICAL_Y, 0.0),
        models.HoleOrientation.OVER_SUPPORT: (column.x, constants.INSERT_COUPON_SHELF_HOLE_Y, constants.BODY_BOTTOM_Z),
    }
    return [
        models.CouponHole(
            orientation=orientation,
            diameter=column.diameter,
            depth=constants.LED_INSERT_HOLE_DEPTH,
            mouth=mouth,
        )
        for orientation, mouth in mouths.items()
    ]
