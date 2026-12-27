"""
The named parts of the row assembly and the four printed pieces, and the export and loading of their meshes.

The assembly part names must match the ``part`` selector of ``row_assembly.scad``. The names of the printed pieces
(``tray_back_body``, ``tray_front_light_pipes``, ...) are the stems of the STL files; the assembly has parts of the same names in the
row frame.
"""

import pathlib

from lit_card_tray import constants, models
from lit_card_tray.layout import joints
from lit_card_tray.mechanical import mesh_io, mesh_models, openscad
from lit_card_tray.mechanical import models as mech_models

ASSEMBLY_SCAD: str = "row_assembly.scad"
"""File name of the row assembly in the CAD directory."""

TRAY_SCAD: str = "tray_piece.scad"
"""File name of the printable piece in the CAD directory."""

MESH_SUFFIX: str = ".3mf"
"""File extension of cached meshes."""

PRINT_PREFIX: str = "print_"
"""Prefix of the cached meshes of the printed pieces (print frame), which keeps them apart from the assembly parts."""

PART_CARD_PREFIX: str = "card_"
"""Prefix of the card stack part names; followed by the two-digit row slot number."""

PART_BOX_FLOOR: str = "box_floor"
"""Name of the box floor part."""

PART_BOX_WALL_DRIVER_END: str = "box_wall_driver_end"
"""Name of the box wall at the driver end."""

PART_BOX_WALL_FAR_END: str = "box_wall_far_end"
"""Name of the box wall at the far end."""

PART_BOX_LID: str = "box_lid"
"""Name of the box lid part."""

PART_DRIVER_BOARD: str = "driver_board"
"""Name of the driver board plate."""

PART_DRIVER_COMPONENTS: str = "driver_components"
"""Name of the driver board components."""

PART_DRIVER_LINK_PADS: str = "driver_link_pads"
"""Name of the J4 link pads on the back face of the driver board."""

PART_DRIVER_INSERTS: str = "inserts_driver"
"""Name of the four heat-set inserts in the lugs."""

PART_DRIVER_SCREWS: str = "screws_driver"
"""Name of the four screws of the driver board."""

PART_CHAIN_SOCKET: str = "chain_socket"
"""Name of the socket (J1) of the chain connector at the left edge of the driver board."""

PART_CHAIN_HEADER: str = "chain_header"
"""Name of the pin header (J2) of the chain connector at the right edge of the driver board, with its six pins."""

PART_CHAIN_JOINTS: str = "chain_joints"
"""Name of the room for the twelve solder joints of the chain connectors behind the driver board."""

PART_SEAM_LINKS: str = "seam_links"
"""Name of the solder links across the seam between the LED boards."""

PART_DRIVER_WIRES: str = "driver_wires"
"""Name of the eight hand-made wires between J4 on the driver board and the back-end pads of LED board A."""

BOX_WALL_NAMES: tuple[str, str] = (PART_BOX_WALL_DRIVER_END, PART_BOX_WALL_FAR_END)
"""Names of the two end walls of the box."""

DRIVER_PART_NAMES: tuple[str, ...] = (
    PART_DRIVER_BOARD,
    PART_DRIVER_COMPONENTS,
    PART_DRIVER_LINK_PADS,
    PART_CHAIN_SOCKET,
    PART_CHAIN_HEADER,
    PART_CHAIN_JOINTS,
)
"""Names of the driver board and everything on it (without its fasteners)."""

BOARD_PART_KINDS: tuple[mech_models.PartKind, ...] = (
    mech_models.PartKind.LED_BOARD,
    mech_models.PartKind.LED,
    mech_models.PartKind.RESISTOR,
    mech_models.PartKind.PAD,
    mech_models.PartKind.INSERT,
    mech_models.PartKind.SCREW,
)
"""Kinds of the parts that exist once per LED board, in drawing order."""

_BOARD_SUFFIX: dict[models.LedBoardId, str] = {models.LedBoardId.A: "a", models.LedBoardId.B: "b"}
_BOARD_PART_BASES: dict[mech_models.PartKind, str] = {
    mech_models.PartKind.LED_BOARD: "led_board",
    mech_models.PartKind.LED: "leds",
    mech_models.PartKind.RESISTOR: "resistors",
    mech_models.PartKind.PAD: "pads",
    mech_models.PartKind.INSERT: "inserts",
    mech_models.PartKind.SCREW: "screws",
}
_SELECTOR_KINDS: dict[mech_models.TraySelector, mech_models.PartKind] = {
    mech_models.TraySelector.BODY: mech_models.PartKind.BODY,
    mech_models.TraySelector.LIGHT_PIPES: mech_models.PartKind.LIGHT_PIPE,
}
_PIECE_KIND_SELECTORS: dict[models.PieceKind, str] = {
    models.PieceKind.BODY: mech_models.TraySelector.BODY.value,
    models.PieceKind.LIGHT_PIPES: mech_models.TraySelector.LIGHT_PIPES.value,
}


def pieces() -> tuple[models.PieceId, ...]:
    """Both ends of the row, back first."""
    return tuple(models.PieceId)


def boards() -> tuple[models.LedBoardId, ...]:
    """Every LED board, A first."""
    return tuple(models.LedBoardId)


def card_part_name(row_slot: int) -> str:
    """Name of the card stack part in the given row slot."""
    return f"{PART_CARD_PREFIX}{row_slot:02d}"


def board_part_name(kind: mech_models.PartKind, board: models.LedBoardId) -> str:
    """Name of a per-board part of the given kind (LED board, LED, resistor, pad, insert or screw), e.g. ``leds_a``."""
    return f"{_BOARD_PART_BASES[kind]}_{_BOARD_SUFFIX[board]}"


def tray_part_name(piece: models.PieceId, selector: mech_models.TraySelector) -> str:
    """Name of a tray part, e.g. ``tray_back_body`` or ``tray_front_light_pipes``."""
    return f"tray_{piece.value}_{selector.value}"


def piece_of_slot(slot_index: int) -> models.PieceId:
    """The printed piece that holds the given row slot."""
    for piece in joints.printed_pieces():
        if piece.kind == models.PieceKind.LIGHT_PIPES and slot_index in piece.slot_indices:
            return models.PieceId(piece.piece)
    raise ValueError(f"slot {slot_index} belongs to no piece")


def part_specs() -> list[mech_models.PartSpec]:
    """Every part that row_assembly.scad exports, in drawing order."""
    specs: list[mech_models.PartSpec] = [
        mech_models.PartSpec(name=PART_BOX_FLOOR, kind=mech_models.PartKind.BOX),
        mech_models.PartSpec(name=PART_BOX_WALL_DRIVER_END, kind=mech_models.PartKind.BOX),
        mech_models.PartSpec(name=PART_BOX_WALL_FAR_END, kind=mech_models.PartKind.BOX),
    ]
    for piece in pieces():
        for selector in mech_models.TraySelector:
            specs.append(
                mech_models.PartSpec(name=tray_part_name(piece, selector), kind=_SELECTOR_KINDS[selector], piece=piece)
            )
    for board in boards():
        for kind in BOARD_PART_KINDS:
            specs.append(mech_models.PartSpec(name=board_part_name(kind, board), kind=kind, board=board))
    specs += _driver_and_card_specs()
    specs.append(mech_models.PartSpec(name=PART_BOX_LID, kind=mech_models.PartKind.LID))
    return specs


def printed_piece_names() -> list[str]:
    """Names (STL stems) of the four printed pieces, in the order of ``joints.printed_pieces``."""
    return [piece.name for piece in joints.printed_pieces()]


def export_jobs(cad_dir: pathlib.Path, cache_dir: pathlib.Path) -> list[mech_models.ExportJob]:
    """Every OpenSCAD job of the build: the four printed pieces (print frame), then the assembly parts (row frame)."""
    printed = [
        mech_models.ExportJob(
            scad_file=cad_dir / TRAY_SCAD,
            output=cache_dir / f"{PRINT_PREFIX}{piece.name}{MESH_SUFFIX}",
            defines={"piece": f'"{piece.piece.value}"', "part": f'"{_PIECE_KIND_SELECTORS[piece.kind]}"'},
        )
        for piece in joints.printed_pieces()
    ]
    assembly = [
        mech_models.ExportJob(
            scad_file=cad_dir / ASSEMBLY_SCAD,
            output=cache_dir / f"{spec.name}{MESH_SUFFIX}",
            defines={"part": f'"{spec.name}"'},
        )
        for spec in part_specs()
    ]
    return [*printed, *assembly]


def export_all(cad_dir: pathlib.Path, cache_dir: pathlib.Path) -> mesh_models.ExportedMeshes:
    """Export (or reuse cached) meshes of the four printed pieces and of every assembly part, and load them."""
    jobs = export_jobs(cad_dir, cache_dir)
    openscad.run_jobs(jobs, cad_dir)
    printed_count = len(joints.printed_pieces())
    names = printed_piece_names()
    printed = {name: mesh_io.read_3mf(job.output) for name, job in zip(names, jobs[:printed_count], strict=True)}
    specs = part_specs()
    assembly = [
        mesh_models.PartMesh(spec=spec, mesh=mesh_io.read_3mf(job.output))
        for spec, job in zip(specs, jobs[printed_count:], strict=True)
    ]
    return mesh_models.ExportedMeshes(printed=printed, assembly=assembly)


def find(items: list[mesh_models.PartMesh], name: str) -> mesh_models.PartMesh:
    """The part with the given name."""
    for item in items:
        if item.name == name:
            return item
    raise KeyError(f"no part named {name}")


def only_kinds(items: list[mesh_models.PartMesh], kinds: set[mech_models.PartKind]) -> list[mesh_models.PartMesh]:
    """Subset of the parts whose kind is in the set."""
    return [item for item in items if item.kind in kinds]


def without_kinds(items: list[mesh_models.PartMesh], kinds: set[mech_models.PartKind]) -> list[mesh_models.PartMesh]:
    """Parts whose kind is not in the set."""
    return [item for item in items if item.kind not in kinds]


###### PRIVATE ######


def _driver_and_card_specs() -> list[mech_models.PartSpec]:
    specs = [
        mech_models.PartSpec(name=PART_DRIVER_BOARD, kind=mech_models.PartKind.DRIVER_BOARD),
        mech_models.PartSpec(name=PART_DRIVER_COMPONENTS, kind=mech_models.PartKind.DRIVER_COMPONENT),
        mech_models.PartSpec(name=PART_DRIVER_LINK_PADS, kind=mech_models.PartKind.PAD),
        mech_models.PartSpec(name=PART_CHAIN_SOCKET, kind=mech_models.PartKind.CHAIN_CONNECTOR),
        mech_models.PartSpec(name=PART_CHAIN_HEADER, kind=mech_models.PartKind.CHAIN_CONNECTOR),
        mech_models.PartSpec(name=PART_CHAIN_JOINTS, kind=mech_models.PartKind.CHAIN_CONNECTOR),
        mech_models.PartSpec(name=PART_DRIVER_INSERTS, kind=mech_models.PartKind.INSERT),
        mech_models.PartSpec(name=PART_DRIVER_SCREWS, kind=mech_models.PartKind.SCREW),
        mech_models.PartSpec(name=PART_SEAM_LINKS, kind=mech_models.PartKind.LINK),
        mech_models.PartSpec(name=PART_DRIVER_WIRES, kind=mech_models.PartKind.WIRE),
    ]
    for row_slot in range(constants.SLOTS_PER_ROW):
        if row_slot not in constants.EMPTY_ROW_SLOTS:
            specs.append(
                mech_models.PartSpec(name=card_part_name(row_slot), kind=mech_models.PartKind.CARD, piece=piece_of_slot(row_slot))
            )
    return specs
