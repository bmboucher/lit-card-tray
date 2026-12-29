"""The divider drawings as a plan, derived from the ACRYLIC DIVIDER SHEETS constants."""

from lit_card_tray import constants
from lit_card_tray.dividers import models


def build_plan() -> models.DividerPlan:
    """The blank that gets the sanded bevel, and one sheet per matt band height."""
    matt_bands = [_matt_band_drawing(height) for height in constants.DIVIDER_MATT_BAND_HEIGHTS]
    return models.DividerPlan(drawings=[_bevel_blank_drawing(), *matt_bands])


###### PRIVATE ######


def _bevel_blank_drawing() -> models.SheetDrawing:
    length = constants.DIVIDER_SHEET_LENGTH + constants.DIVIDER_SANDING_ALLOWANCE
    return models.SheetDrawing(
        stem=constants.DIVIDER_BEVEL_BLANK_STEM,
        title="Blank for the sanded bevel",
        length=length,
        shapes=[_cut_outline(length)],
    )


def _matt_band_drawing(band_height: float) -> models.SheetDrawing:
    length = constants.DIVIDER_SHEET_LENGTH
    inset = constants.DIVIDER_MATT_BAND_INSET
    band = models.Bounds(
        x_min=inset,
        y_min=length - inset - band_height,
        x_max=constants.DIVIDER_SHEET_WIDTH - inset,
        y_max=length - inset,
    )
    return models.SheetDrawing(
        stem=f"{constants.DIVIDER_MATT_BAND_STEM}_{band_height:g}mm",
        title=f"Matt band {band_height:g} mm, square top",
        length=length,
        band_height=band_height,
        shapes=[_cut_outline(length), models.Shape(action=models.LaserAction.AREA_ENGRAVING, bounds=band)],
    )


def _cut_outline(length: float) -> models.Shape:
    outline = models.Bounds(x_min=0.0, y_min=0.0, x_max=constants.DIVIDER_SHEET_WIDTH, y_max=length)
    return models.Shape(action=models.LaserAction.CUT, bounds=outline)
