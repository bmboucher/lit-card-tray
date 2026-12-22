"""
3D model of the Mill-Max 7939 pogo pin as a VRML 2.0 file, generated from the ``POGO_`` constants.

KiCad reads VRML in units of 0.1 inch, so every length is divided by ``MM_PER_UNIT``. Frame: z up, z = 0 is the top face of
the board where the flange sits, the pin axis is the origin. Only ``IndexedFaceSet`` geometry is used.
"""

import math
import pathlib

from lit_card_tray import constants

MODEL_NAME: str = "PogoPin_MillMax_7939.wrl"
MODEL_DIR_NAME: str = f"{constants.PCB_LIBRARY_NAME}.3dshapes"
MODEL_PATH_IN_FOOTPRINT: str = f"${{KIPRJMOD}}/../lib/{MODEL_DIR_NAME}/{MODEL_NAME}"
"""Model path in the footprint: the project directory is ``pcb/<board>``, the library is ``pcb/lib``."""

MM_PER_UNIT: float = 2.54
"""Length of one VRML unit in KiCad models (0.1 inch)."""

PLUNGER_EXPOSED_MARGIN: float = 0.3
"""Margin in mm added to the stroke for the length of the plunger that stands out of the barrel. The data sheet does not
give the split of the free height into barrel and plunger; this is an approximation used only by the model."""

PLUNGER_EXPOSED_LENGTH: float = constants.POGO_STROKE + PLUNGER_EXPOSED_MARGIN

GOLD: tuple[float, float, float] = (0.83, 0.69, 0.22)
"""Diffuse colour of the gold plated parts."""

_SEGMENTS: int = 24
_TIP_RINGS: int = 4
_SPECULAR: tuple[float, float, float] = (0.6, 0.5, 0.3)
_SHININESS: float = 0.6

_Ring = tuple[float, float]
"""Radius and height in mm of one ring of a solid of revolution."""


def write(library_root: pathlib.Path) -> pathlib.Path:
    """Write the model into the project's 3D shapes directory and return its path."""
    directory = library_root / MODEL_DIR_NAME
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / MODEL_NAME
    path.write_text(vrml(), encoding="utf-8", newline="\n")
    return path


def vrml() -> str:
    """The VRML 2.0 text of the pin: tail, flange, barrel and plunger with a rounded tip."""
    barrel_top = constants.POGO_FREE_HEIGHT - PLUNGER_EXPOSED_LENGTH
    tip_radius = constants.POGO_PLUNGER_DIAMETER / 2
    plunger_rings = [(tip_radius, barrel_top), (tip_radius, constants.POGO_FREE_HEIGHT - tip_radius), *_tip_rings(tip_radius)]
    solids = [
        _solid([(constants.POGO_TAIL_DIAMETER / 2, -constants.POGO_TAIL_LENGTH), (constants.POGO_TAIL_DIAMETER / 2, 0.0)]),
        _solid([(constants.POGO_FLANGE_DIAMETER / 2, 0.0), (constants.POGO_FLANGE_DIAMETER / 2, constants.POGO_FLANGE_THICKNESS)]),
        _solid([(constants.POGO_BODY_DIAMETER / 2, constants.POGO_FLANGE_THICKNESS), (constants.POGO_BODY_DIAMETER / 2, barrel_top)]),
        _solid(plunger_rings),
    ]
    return "#VRML V2.0 utf8\n" + "".join(solids)


###### PRIVATE ######


def _tip_rings(radius: float) -> list[_Ring]:
    """Rings of the quarter sphere that closes the plunger, from its equator to the pole."""
    top = constants.POGO_FREE_HEIGHT - radius
    rings: list[_Ring] = []
    for step in range(1, _TIP_RINGS + 1):
        angle = (math.pi / 2) * step / _TIP_RINGS
        rings.append((radius * math.cos(angle), top + radius * math.sin(angle)))
    return rings


def _solid(rings: list[_Ring]) -> str:
    """A closed solid of revolution through the rings (bottom to top), as one gold ``Shape``."""
    points: list[str] = []
    for radius, height in rings:
        for index in range(_SEGMENTS):
            angle = 2 * math.pi * index / _SEGMENTS
            points.append(_point(radius * math.cos(angle), radius * math.sin(angle), height))
    faces: list[str] = []
    for ring in range(len(rings) - 1):
        for index in range(_SEGMENTS):
            nxt = (index + 1) % _SEGMENTS
            a, b = ring * _SEGMENTS + index, ring * _SEGMENTS + nxt
            c, d = (ring + 1) * _SEGMENTS + nxt, (ring + 1) * _SEGMENTS + index
            faces.append(f"{a},{b},{c},{d},-1")
    bottom_center, top_center = len(points), len(points) + 1
    points.append(_point(0.0, 0.0, rings[0][1]))
    points.append(_point(0.0, 0.0, rings[-1][1]))
    last = (len(rings) - 1) * _SEGMENTS
    for index in range(_SEGMENTS):
        nxt = (index + 1) % _SEGMENTS
        faces.append(f"{bottom_center},{nxt},{index},-1")
        if rings[-1][0] > 0.0:
            faces.append(f"{top_center},{last + index},{last + nxt},-1")
    colour = " ".join(f"{value:g}" for value in GOLD)
    specular = " ".join(f"{value:g}" for value in _SPECULAR)
    return (
        "Shape {\n"
        f" appearance Appearance {{ material Material {{ diffuseColor {colour} specularColor {specular} shininess {_SHININESS:g} }} }}\n"
        " geometry IndexedFaceSet {\n"
        "  solid TRUE\n"
        f"  coord Coordinate {{ point [{', '.join(points)}] }}\n"
        f"  coordIndex [{', '.join(faces)}]\n"
        " }\n}\n"
    )


def _point(x: float, y: float, z: float) -> str:
    return f"{x / MM_PER_UNIT:.5f} {y / MM_PER_UNIT:.5f} {z / MM_PER_UNIT:.5f}"
