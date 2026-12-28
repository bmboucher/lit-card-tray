"""
Reads the generated PCB outputs that the mechanical model depends on.

Each board folder under ``pcb/`` holds ``placement.json`` (the placed parts with their
fabrication boxes and body heights) and an STL of the assembled board.
"""

import math
import pathlib

from lit_card_tray import models as base_models
from lit_card_tray import constants
from lit_card_tray.mechanical import models as mech_models
from lit_card_tray.pcb import models as pcb_models
from lit_card_tray.pcb import sexpr

LED_BOARD: str = "led_board"
"""Folder and file stem of the LED board."""

DRIVER_BOARD: str = "driver_board"
"""Folder and file stem of the driver board."""

CONTROLLER_BOARD: str = "controller_board"
"""Folder and file stem of the controller board."""

CONTROLLER_HEADER_REFERENCE: str = "J2"
"""Reference of the controller board's pin header of the chain, which the mechanical model draws from the layout."""

CONTROLLER_PROGRAM_HEADER_REFERENCE: str = "J3"
"""Reference of the controller board's programming header, which the mechanical model draws from the layout."""

PLACEMENT_FILE_NAME: str = "placement.json"
"""Name of the placement file in each board folder."""

DRIVER_LINK_REFERENCE: str = "J4"
"""Reference of the driver board's connector whose pads the eight link wires are soldered to."""

LED_BACK_LINK_REFERENCE: str = "J1"
"""Reference of the LED board's connector pads at its back end."""

LED_FRONT_LINK_REFERENCE: str = "J2"
"""Reference of the LED board's connector pads at its front end."""

DRIVER_CHAIN_REFERENCE_OF: dict[base_models.ChainConnectorKind, str] = {
    base_models.ChainConnectorKind.SOCKET: "J1",
    base_models.ChainConnectorKind.HEADER: "J2",
}
"""Reference of each chain connector of the driver board; the mechanical model draws them from the layout, not from the
placement file."""

DRIVER_CHAIN_REFERENCES: tuple[str, ...] = tuple(DRIVER_CHAIN_REFERENCE_OF.values())
"""References of the two chain connectors of the driver board."""

_TAG_FOOTPRINT: str = "footprint"
_TAG_PAD: str = "pad"
_TAG_AT: str = "at"
_TAG_SIZE: str = "size"
_TAG_NET: str = "net"
_TAG_LAYERS: str = "layers"
_TAG_DRILL: str = "drill"
_TAG_PROPERTY: str = "property"
_PROPERTY_REFERENCE: str = "Reference"
_NON_PLATED: str = "np_thru_hole"
_PAD_KIND_INDEX: int = 2
_ROTATION_INDEX: int = 3
_AXIS_COUNT: int = 2


class PcbDataMissingError(RuntimeError):
    """Raised when a generated PCB output the mechanical model needs does not exist."""


def placement_path(board: str, pcb_dir: pathlib.Path) -> pathlib.Path:
    """Path of a board's placement.json."""
    return pcb_dir / board / PLACEMENT_FILE_NAME


def stl_path(board: str, pcb_dir: pathlib.Path) -> pathlib.Path:
    """Path of a board's assembled STL (not in the repository); raise PcbDataMissingError with the command that creates it."""
    path = pcb_dir / board / f"{board}.stl"
    if not path.is_file():
        raise PcbDataMissingError(f"{path} does not exist. Run `python -m lit_card_tray.pcb.build {board}` first.")
    return path


def load_placement(board: str, pcb_dir: pathlib.Path) -> pcb_models.PlacementFile:
    """Parse a board's placement.json; raise PcbDataMissingError with the command that creates it."""
    path = placement_path(board, pcb_dir)
    if not path.is_file():
        raise PcbDataMissingError(
            f"{path} does not exist. Run `python -m lit_card_tray.pcb.build {board}` first."
        )
    return pcb_models.PlacementFile.model_validate_json(path.read_text(encoding="utf-8"))


def driver_components(pcb_dir: pathlib.Path) -> list[mech_models.DriverComponent]:
    """Boxes for every front-side driver board part that has a body (fabrication box times body height), without the two
    chain connectors."""
    return _front_components(DRIVER_BOARD, pcb_dir, DRIVER_CHAIN_REFERENCES)


def controller_components(pcb_dir: pathlib.Path) -> list[mech_models.DriverComponent]:
    """Boxes for every front-side controller board part that has a body, without its two pin headers."""
    return _front_components(CONTROLLER_BOARD, pcb_dir, (CONTROLLER_HEADER_REFERENCE, CONTROLLER_PROGRAM_HEADER_REFERENCE))


def driver_back_parts(pcb_dir: pathlib.Path) -> list[mech_models.DriverComponent]:
    """Boxes for every back-side part of the driver board (J4, the solder jumpers, the test points): fabrication box and
    the height of the copper model above the back face when the part has no body."""
    placement = load_placement(DRIVER_BOARD, pcb_dir)
    return [
        mech_models.DriverComponent(
            name=part.reference,
            center_x=(part.fabrication.min_x + part.fabrication.max_x) / 2,
            center_y=(part.fabrication.min_y + part.fabrication.max_y) / 2,
            size_x=part.fabrication.max_x - part.fabrication.min_x,
            size_y=part.fabrication.max_y - part.fabrication.min_y,
            height=max(part.body_height or 0.0, constants.PAD_MODEL_THICKNESS),
        )
        for part in placement.parts
        if part.side == base_models.BoardSide.BACK and part.fabrication is not None
    ]


def read_plated_holes(board: str, pcb_dir: pathlib.Path) -> list[mech_models.BoardHole]:
    """The plated holes of the footprints of a board file, centres in the placement frame. Footprints may be rotated."""
    root, origin = _read_board(board, pcb_dir)
    holes: list[mech_models.BoardHole] = []
    for footprint in sexpr.children(root, _TAG_FOOTPRINT):
        at = sexpr.child(footprint, _TAG_AT)
        if at is None:
            raise ValueError("footprint without a position")
        position = (float(sexpr.atom(at, 1)), float(sexpr.atom(at, 2)))
        angle = math.radians(float(sexpr.atom(at, _ROTATION_INDEX))) if len(at) > _ROTATION_INDEX else 0.0
        for pad in sexpr.children(footprint, _TAG_PAD):
            drill = sexpr.child(pad, _TAG_DRILL)
            if drill is None or pad[_PAD_KIND_INDEX] == _NON_PLATED:
                continue
            local_x, local_y = _point_of(pad)
            # KiCad turns a footprint counterclockwise on the screen, with the page Y axis pointing down.
            page_x = position[0] + local_x * math.cos(angle) + local_y * math.sin(angle)
            page_y = position[1] - local_x * math.sin(angle) + local_y * math.cos(angle)
            holes.append(
                mech_models.BoardHole(
                    reference=_reference_of(footprint),
                    center_x=page_x - origin[0],
                    center_y=origin[1] - page_y,
                    diameter=float(sexpr.atom(drill, 1)),
                )
            )
    return holes


def pcb_path(board: str, pcb_dir: pathlib.Path) -> pathlib.Path:
    """Path of a board's KiCad board file."""
    return pcb_dir / board / f"{board}.kicad_pcb"


def read_pads(board: str, pcb_dir: pathlib.Path, references: tuple[str, ...]) -> list[mech_models.BoardPad]:
    """Pads of the listed footprints of a board file, centres in the placement frame (lower-left corner origin, y up).

    Only footprints without rotation are read: the pad position is the footprint position plus the local offset.
    """
    root, origin = _read_board(board, pcb_dir)
    found: list[mech_models.BoardPad] = []
    for footprint in sexpr.children(root, _TAG_FOOTPRINT):
        reference = _reference_of(footprint)
        if reference not in references:
            continue
        position = _position_of(footprint)
        for pad in sexpr.children(footprint, _TAG_PAD):
            local = _point_of(pad)
            size = sexpr.child(pad, _TAG_SIZE)
            net = sexpr.child(pad, _TAG_NET)
            layers = sexpr.child(pad, _TAG_LAYERS)
            drill = sexpr.child(pad, _TAG_DRILL)
            found.append(
                mech_models.BoardPad(
                    reference=reference,
                    name=sexpr.atom(pad, 1),
                    net=sexpr.atom(net, 1) if net is not None else "",
                    layers=[sexpr.atom(layers, index) for index in range(1, len(layers))] if layers is not None else [],
                    center_x=position[0] + local[0] - origin[0],
                    center_y=origin[1] - (position[1] + local[1]),
                    size_x=float(sexpr.atom(size, 1)) if size is not None else 0.0,
                    size_y=float(sexpr.atom(size, 2)) if size is not None else 0.0,
                    kind=sexpr.atom(pad, _PAD_KIND_INDEX),
                    drill=float(sexpr.atom(drill, 1)) if drill is not None else 0.0,
                )
            )
    return found


def read_holes(board: str, pcb_dir: pathlib.Path) -> list[mech_models.BoardHole]:
    """The unplated holes of a board file (footprints with a non-plated pad), centres in the placement frame."""
    root, origin = _read_board(board, pcb_dir)
    holes: list[mech_models.BoardHole] = []
    for footprint in sexpr.children(root, _TAG_FOOTPRINT):
        for pad in sexpr.children(footprint, _TAG_PAD):
            if len(pad) > _PAD_KIND_INDEX and pad[_PAD_KIND_INDEX] == _NON_PLATED:
                position = _position_of(footprint)
                local = _point_of(pad)
                drill = sexpr.child(pad, _TAG_DRILL)
                holes.append(
                    mech_models.BoardHole(
                        reference=_reference_of(footprint),
                        center_x=position[0] + local[0] - origin[0],
                        center_y=origin[1] - (position[1] + local[1]),
                        diameter=float(sexpr.atom(drill, 1)) if drill is not None else 0.0,
                    )
                )
    return holes


###### PRIVATE ######


def _front_components(board: str, pcb_dir: pathlib.Path, skipped: tuple[str, ...]) -> list[mech_models.DriverComponent]:
    """Boxes for the front-side parts of a board that have a body, without the skipped references."""
    placement = load_placement(board, pcb_dir)
    return [
        mech_models.DriverComponent(
            name=part.reference,
            center_x=(part.fabrication.min_x + part.fabrication.max_x) / 2,
            center_y=(part.fabrication.min_y + part.fabrication.max_y) / 2,
            size_x=part.fabrication.max_x - part.fabrication.min_x,
            size_y=part.fabrication.max_y - part.fabrication.min_y,
            height=part.body_height,
        )
        for part in placement.parts
        if part.reference not in skipped
        and part.side == base_models.BoardSide.FRONT
        and part.fabrication is not None
        and part.body_height is not None
        and part.body_height > 0.0
    ]


def _read_board(board: str, pcb_dir: pathlib.Path) -> tuple[list[sexpr.SExpr], tuple[float, float]]:
    """The parsed board file and the placement frame origin in KiCad page coordinates (the drill origin)."""
    path = pcb_path(board, pcb_dir)
    if not path.is_file():
        raise PcbDataMissingError(f"{path} does not exist. Run `python -m lit_card_tray.pcb.build {board}` first.")
    root = sexpr.parse_file(path)
    setup = sexpr.child(root, "setup")
    aux = sexpr.child(setup, "aux_axis_origin") if setup is not None else None
    if aux is None:
        raise ValueError(f"{path} has no drill origin")
    return root, (float(sexpr.atom(aux, 1)), float(sexpr.atom(aux, 2)))


def _reference_of(footprint: list[sexpr.SExpr]) -> str:
    for item in sexpr.children(footprint, _TAG_PROPERTY):
        if item[1] == _PROPERTY_REFERENCE:
            return sexpr.atom(item, 2)
    return ""


def _position_of(footprint: list[sexpr.SExpr]) -> tuple[float, float]:
    """Footprint position in KiCad page coordinates (y down)."""
    at = sexpr.child(footprint, _TAG_AT)
    if at is None:
        raise ValueError("footprint without a position")
    if len(at) > _ROTATION_INDEX and float(sexpr.atom(at, _ROTATION_INDEX)) != 0.0:
        raise ValueError("rotated footprints are not read")
    return float(sexpr.atom(at, 1)), float(sexpr.atom(at, 2))


def _point_of(node: list[sexpr.SExpr]) -> tuple[float, float]:
    at = sexpr.child(node, _TAG_AT)
    if at is None:
        raise ValueError("pad without a position")
    return float(sexpr.atom(at, 1)), float(sexpr.atom(at, 2))
