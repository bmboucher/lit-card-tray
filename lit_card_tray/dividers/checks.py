"""
Checks of the written divider drawings. Every check returns a list of problem strings; an empty list means the check
passed. The expected sizes are taken from the ACRYLIC DIVIDER SHEETS constants, not from the shapes that were written.
"""

import pathlib

from lit_card_tray import constants
from lit_card_tray.dividers import dxf, models

_TOLERANCE: float = 1e-6


def check_all(plan: models.DividerPlan, dxf_dir: pathlib.Path) -> list[str]:
    """Read back every drawing of the plan from the folder and check it."""
    problems: list[str] = []
    for drawing in plan.drawings:
        try:
            text = (dxf_dir / drawing.file_name).read_bytes().decode("utf-8")
            document = dxf.read(text)
        except (OSError, ValueError) as error:
            problems.append(f"{drawing.file_name} cannot be read: {error}")
            continue
        found = check_document(document, drawing.band_height)
        if "\r" in text:
            found.append("the line ends are not LF")
        problems += [f"{drawing.file_name}: {problem}" for problem in found]
    return problems


def check_document(document: models.DxfDocument, band_height: float | None) -> list[str]:
    """Header, layers, outlines and sizes of one drawing; ``band_height`` is None for the bevel blank."""
    actions = [models.LaserAction.CUT]
    if band_height is not None:
        actions.append(models.LaserAction.AREA_ENGRAVING)
    problems = [*check_header(document), *check_layers(document, actions), *check_outlines(document, actions)]
    if problems:
        return problems
    return check_sizes(document, band_height)


def check_header(document: models.DxfDocument) -> list[str]:
    """The DXF version, the millimetre units and the metric measurement are declared."""
    problems: list[str] = []
    if document.version != constants.DIVIDER_DXF_VERSION:
        problems.append(f"the version is {document.version}, expected {constants.DIVIDER_DXF_VERSION}")
    if document.units != constants.DIVIDER_DXF_UNITS:
        problems.append(f"$INSUNITS is {document.units}, expected {constants.DIVIDER_DXF_UNITS} (millimetres)")
    if document.measurement != constants.DIVIDER_DXF_MEASUREMENT:
        problems.append(f"$MEASUREMENT is {document.measurement}, expected {constants.DIVIDER_DXF_MEASUREMENT} (metric)")
    return problems


def check_layers(document: models.DxfDocument, actions: list[models.LaserAction]) -> list[str]:
    """Apart from the standard layers, the layer table has exactly the layers of the actions, each with its colour."""
    expected = {dxf.LAYER_NAMES[action]: dxf.LAYER_COLORS[action] for action in actions}
    actual = {name: color for name, color in document.layers.items() if name not in dxf.STANDARD_LAYERS}
    if actual == expected:
        return []
    return [f"the layers are {actual}, expected {expected}"]


def check_outlines(document: models.DxfDocument, actions: list[models.LaserAction]) -> list[str]:
    """One closed rectangle per action, on its layer and in its colour, and no other entity."""
    problems: list[str] = []
    if document.other_entities:
        problems.append(f"unexpected entities {document.other_entities}")
    layers = [polyline.layer for polyline in document.polylines]
    expected_layers = [dxf.LAYER_NAMES[action] for action in actions]
    if layers != expected_layers:
        return [*problems, f"the polylines are on layers {layers}, expected {expected_layers}"]
    for action, polyline in zip(actions, document.polylines, strict=True):
        if polyline.color != dxf.LAYER_COLORS[action]:
            problems.append(f"the {action} outline has colour {polyline.color}, expected {dxf.LAYER_COLORS[action]}")
        if not polyline.closed:
            problems.append(f"the {action} outline is not closed")
        if not _is_rectangle(polyline.points):
            problems.append(f"the {action} outline is not a rectangle: {polyline.points}")
    return problems


def check_sizes(document: models.DxfDocument, band_height: float | None) -> list[str]:
    """The sheet has its exact size from the origin; the band is engraved ``band_height`` high and keeps the inset to the
    top and side edges of the sheet. Expects the outlines to have passed ``check_outlines``."""
    length = constants.DIVIDER_SHEET_LENGTH
    if band_height is None:
        length += constants.DIVIDER_SANDING_ALLOWANCE
    sheet = models.Bounds(x_min=0.0, y_min=0.0, x_max=constants.DIVIDER_SHEET_WIDTH, y_max=length)
    problems = _bound_problems("sheet", _bounds_of(document.polylines[0]), sheet)
    if band_height is not None:
        problems += _band_problems(_bounds_of(document.polylines[1]), sheet, band_height)
    return problems


###### PRIVATE ######


def _bounds_of(polyline: models.DxfPolyline) -> models.Bounds:
    xs = [x for x, _ in polyline.points]
    ys = [y for _, y in polyline.points]
    return models.Bounds(x_min=min(xs), y_min=min(ys), x_max=max(xs), y_max=max(ys))


def _is_rectangle(points: list[tuple[float, float]]) -> bool:
    """Four distinct corners of their own bounding box, joined by sides parallel to the axes."""
    if len(points) != 4 or len(set(points)) != 4:
        return False
    if len({x for x, _ in points}) != 2 or len({y for _, y in points}) != 2:
        return False
    sides = zip(points, [*points[1:], points[0]], strict=True)
    return all((start[0] == end[0]) != (start[1] == end[1]) for start, end in sides)


def _band_problems(band: models.Bounds, sheet: models.Bounds, band_height: float) -> list[str]:
    inset = constants.DIVIDER_MATT_BAND_INSET
    measures = [
        ("band height", band.height, band_height),
        ("band margin below the top edge", sheet.y_max - band.y_max, inset),
        ("band left margin", band.x_min - sheet.x_min, inset),
        ("band right margin", sheet.x_max - band.x_max, inset),
    ]
    return [
        f"{name} is {value:.4f}, expected {wanted:.4f}"
        for name, value, wanted in measures
        if abs(value - wanted) > _TOLERANCE
    ]


def _bound_problems(name: str, actual: models.Bounds, expected: models.Bounds) -> list[str]:
    return [
        f"{name} {field} is {value:.4f}, expected {wanted:.4f}"
        for (field, value), wanted in zip(actual.model_dump().items(), expected.model_dump().values(), strict=True)
        if abs(value - wanted) > _TOLERANCE
    ]
