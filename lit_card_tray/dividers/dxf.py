"""
Writes and reads the DXF text of a divider drawing with ezdxf. The file is DXF 2007 in millimetres with one closed
LWPOLYLINE per shape. Each outline carries its colour both on its layer and on the entity itself, so that software
which ignores the layer table still sees it. The output depends only on the drawing.
"""

# pyright: reportUnknownMemberType=false
# (some ezdxf methods have parameters without complete types; this file only calls them)

import collections.abc
import contextlib
import io

import ezdxf
import ezdxf.document
import ezdxf.entities.lwpolyline
import ezdxf.filemanagement
import ezdxf.lldxf.const

from lit_card_tray import constants
from lit_card_tray.dividers import models

LAYER_NAMES: dict[models.LaserAction, str] = {
    models.LaserAction.CUT: constants.DIVIDER_DXF_CUT_LAYER,
    models.LaserAction.AREA_ENGRAVING: constants.DIVIDER_DXF_ENGRAVE_LAYER,
}
"""Layer of each laser action."""

LAYER_COLORS: dict[models.LaserAction, int] = {
    models.LaserAction.CUT: constants.DIVIDER_DXF_CUT_COLOR,
    models.LaserAction.AREA_ENGRAVING: constants.DIVIDER_DXF_ENGRAVE_COLOR,
}
"""AutoCAD colour index of each laser action."""

STANDARD_LAYERS: frozenset[str] = frozenset({"0", "Defpoints"})
"""Layers that every new ezdxf document has; they hold nothing."""


def render(drawing: models.SheetDrawing) -> str:
    """The complete DXF text of a drawing, with LF line ends. Only the layers that the drawing uses are added."""
    with _fixed_meta_data():
        document = ezdxf.filemanagement.new(constants.DIVIDER_DXF_VERSION)
        document.header["$INSUNITS"] = constants.DIVIDER_DXF_UNITS
        document.header["$MEASUREMENT"] = constants.DIVIDER_DXF_MEASUREMENT
        for action in dict.fromkeys(shape.action for shape in drawing.shapes):
            document.layers.add(LAYER_NAMES[action], color=LAYER_COLORS[action])

        modelspace = document.modelspace()
        for shape in drawing.shapes:
            attributes = {"layer": LAYER_NAMES[shape.action], "color": LAYER_COLORS[shape.action]}
            modelspace.add_lwpolyline(shape.bounds.corners, close=True, dxfattribs=attributes)

        _sort_classes(document)
        stream = io.StringIO()
        document.write(stream)
    return stream.getvalue()


def read(text: str) -> models.DxfDocument:
    """Read back the header variables, layers and outlines of a DXF text. Raises ``ValueError`` on malformed input."""
    try:
        document = ezdxf.filemanagement.read(io.StringIO(text, newline=None))
    except (OSError, ezdxf.lldxf.const.DXFError) as error:
        raise ValueError(f"not a readable DXF text: {error}") from error
    entities = list(document.modelspace())
    return models.DxfDocument(
        version=document.dxfversion,
        units=document.header.get("$INSUNITS"),
        measurement=document.header.get("$MEASUREMENT"),
        layers={layer.dxf.name: layer.dxf.color for layer in document.layers},
        polylines=[_polyline(entity) for entity in entities if isinstance(entity, ezdxf.entities.lwpolyline.LWPolyline)],
        other_entities=[
            entity.dxftype() for entity in entities if not isinstance(entity, ezdxf.entities.lwpolyline.LWPolyline)
        ],
    )


###### PRIVATE ######


@contextlib.contextmanager
def _fixed_meta_data() -> collections.abc.Generator[None]:
    """Have ezdxf write constant dates and identifiers while the block runs, then restore its option."""
    options = ezdxf.options  # pyright: ignore[reportPrivateImportUsage]  # ezdxf's documented way to reach its options
    former = options.write_fixed_meta_data_for_testing
    options.write_fixed_meta_data_for_testing = True
    try:
        yield
    finally:
        options.write_fixed_meta_data_for_testing = former


def _sort_classes(document: ezdxf.document.Drawing) -> None:
    """ezdxf registers the CLASS records in the order of a set, which differs from one process to the next: register
    them all now and put them in order, so that writing adds none."""
    document.classes.add_required_classes(document.dxfversion)
    document.classes.classes = dict(sorted(document.classes.classes.items()))


def _polyline(entity: ezdxf.entities.lwpolyline.LWPolyline) -> models.DxfPolyline:
    return models.DxfPolyline(
        layer=entity.dxf.layer,
        color=entity.dxf.color,
        closed=entity.closed,
        points=[(float(x), float(y)) for x, y in entity.get_points("xy")],
    )
