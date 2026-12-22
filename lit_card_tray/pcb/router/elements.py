# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false, reportAttributeAccessIssue=false, reportArgumentType=false
# (shapely ships incomplete type information; this module only calls it)
"""The checker's own description of copper: exact shapely geometry per element, independent of the search grid."""

import enum

import pydantic

from lit_card_tray import models as base_models
from lit_card_tray.pcb import models as pcb_models
from lit_card_tray.pcb.router import geometry
from lit_card_tray.pcb.router import models as router_models


class ElementKind(enum.StrEnum):
    """What an element is."""

    PAD = "pad"
    TRACK = "track"
    VIA = "via"


class Element(pydantic.BaseModel, arbitrary_types_allowed=True):
    """A piece of copper."""

    number: int
    kind: ElementKind
    net: str | None
    layers: list[pcb_models.Layer]
    shape: geometry.Geometry
    new: bool
    """Created by the router (part of the result)."""
    label: str
    solderable: geometry.Geometry | None = None
    drill: float | None = None
    centre: base_models.BoardPoint | None = None
    terminal: tuple[str, str] | None = None
    track: pcb_models.TrackSpec | None = None


def build_elements(request: router_models.RouterRequest, result: router_models.RouterResult) -> list[Element]:
    """Every pad, kept item and result item of a request and its result."""
    elements: list[Element] = []
    for pad in request.pads:
        elements.append(
            Element(
                number=len(elements),
                kind=ElementKind.PAD,
                net=pad.net,
                layers=pad.layers,
                shape=geometry.polygon_from_points(pad.copper),
                new=False,
                label=f"pad {pad.reference}.{pad.name}",
                solderable=geometry.polygon_from_points(pad.solderable),
                drill=pad.drill,
                centre=pad.connection,
                terminal=(pad.reference, pad.name),
            )
        )
    for tracks, new in ((request.kept_tracks, False), (result.tracks, True)):
        for track in tracks:
            elements.append(_track_element(len(elements), track, new))
    for vias, new in ((request.kept_vias, False), (result.vias, True)):
        for via in vias:
            elements.append(
                Element(
                    number=len(elements),
                    kind=ElementKind.VIA,
                    net=via.net,
                    layers=[pcb_models.Layer.FRONT_COPPER, pcb_models.Layer.BACK_COPPER],
                    shape=geometry.disc(via.position, via.diameter),
                    new=new,
                    label=f"via at ({via.position.x:.3f}, {via.position.y:.3f})",
                    drill=via.drill,
                    centre=via.position,
                )
            )
    return elements


###### PRIVATE ######


def _track_element(number: int, track: pcb_models.TrackSpec, new: bool) -> Element:
    return Element(
        number=number,
        kind=ElementKind.TRACK,
        net=track.net,
        layers=[track.layer],
        shape=geometry.track_polygon(track),
        new=new,
        label=(
            f"track ({track.start.x:.3f}, {track.start.y:.3f})-({track.end.x:.3f}, {track.end.y:.3f}) on {track.layer.value}"
        ),
        track=track,
    )
