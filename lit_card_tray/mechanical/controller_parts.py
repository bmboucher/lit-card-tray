"""
The named parts of the controller tray assembly and its three printed pieces, and the export and loading of their meshes.

The assembly part names must match the ``part`` selector of ``controller_assembly.scad``. The names of the printed pieces
(``controller_tray_back_body``, ``controller_tray_middle_body``,
``controller_tray_front_body``) are the stems of their STL files.
"""

import pathlib

from lit_card_tray import models
from lit_card_tray.layout import controller_tray
from lit_card_tray.mechanical import mesh_io, mesh_models, openscad
from lit_card_tray.mechanical import models as mech_models

ASSEMBLY_SCAD: str = "controller_assembly.scad"
"""File name of the controller tray assembly in the CAD directory."""

PIECE_SCAD: str = "controller_tray_piece.scad"
"""File name of the printable piece of the controller tray in the CAD directory."""

PART_BACK_BODY: str = "controller_tray_back_body"
"""Name of the back piece of the controller tray."""

PART_MIDDLE_BODY: str = "controller_tray_middle_body"
"""Name of the middle piece of the controller tray."""

PART_FRONT_BODY: str = "controller_tray_front_body"
"""Name of the front piece of the controller tray."""

PART_BOARD: str = "controller_board"
"""Name of the controller board plate."""

PART_COMPONENTS: str = "controller_components"
"""Name of the controller board components."""

PART_HEADER: str = "controller_header"
"""Name of the pin header of the chain on the controller board, with its six pins."""

PART_JOINTS: str = "controller_joints"
"""Name of the room for the solder joints behind the controller board."""

PART_INSERTS: str = "controller_inserts"
"""Name of the four heat-set inserts in the lugs of the controller tray."""

PART_SCREWS: str = "controller_screws"
"""Name of the four screws of the controller board."""

PART_BUTTON: str = "controller_button"
"""Name of the push buttons in the deck."""

PART_SENSOR: str = "controller_sensor"
"""Name of the light sensor in the deck."""

PART_BATTERY: str = "controller_battery"
"""Name of the battery pack."""

PART_PLUG: str = "controller_battery_plug"
"""Name of the plug of the battery lead, mated with the PowerBoost."""

PART_POWERBOOST_BOARD: str = "controller_powerboost"
"""Name of the board of the PowerBoost."""

PART_POWERBOOST_PARTS: str = "controller_powerboost_parts"
"""Name of the parts on the PowerBoost."""

PART_POWERBOOST_SCREWS: str = "controller_powerboost_screws"
"""Name of the four screws of the PowerBoost."""

PART_POWERBOOST_INSERTS: str = "controller_powerboost_inserts"
"""Name of the four heat-set inserts in the bosses and lugs of the PowerBoost."""

PART_POWERBOOST_JOINTS: str = "controller_powerboost_joints"
"""Name of the room for the solder joints on the back of the PowerBoost."""

PART_JOINT_INSERTS: str = "controller_joint_inserts"
"""Name of the two upper heat-set inserts of the joint of the back and middle piece."""

PART_JOINT_SCREWS: str = "controller_joint_screws"
"""Name of the two screws of that joint."""

PART_LOWER_JOINT_INSERTS: str = "controller_lower_joint_inserts"
"""Name of the two heat-set inserts in the lower joint lugs of the back piece."""

PART_LOWER_JOINT_SCREWS: str = "controller_lower_joint_screws"
"""Name of the two screws from below into those inserts."""

PART_BATTERY_LEAD: str = "controller_battery_lead"
"""Name of the lead of the battery."""

PART_PROGRAM_SOCKET: str = "controller_program_socket"
"""Name of the programming connector plugged onto the controller board's programming header."""

UNDRAWN_NAMES: tuple[str, ...] = (PART_JOINTS, PART_POWERBOOST_JOINTS, PART_PROGRAM_SOCKET)
"""Parts that the 3D pictures leave out: the room for solder joints and the connector, which is plugged in only to
reflash the controller."""

POWERBOOST_NAMES: tuple[str, ...] = (PART_POWERBOOST_BOARD, PART_POWERBOOST_PARTS)
"""Names of the PowerBoost board and its parts (without its fasteners)."""

BOARD_PART_NAMES: tuple[str, ...] = (PART_BOARD, PART_COMPONENTS, PART_HEADER, PART_JOINTS)
"""Names of the controller board and everything on it (without its fasteners)."""

_MESH_SUFFIX: str = ".3mf"
_PRINT_PREFIX: str = "print_"
_KINDS: dict[str, mech_models.PartKind] = {
    PART_BACK_BODY: mech_models.PartKind.BODY,
    PART_MIDDLE_BODY: mech_models.PartKind.BODY,
    PART_FRONT_BODY: mech_models.PartKind.BODY,
    PART_BOARD: mech_models.PartKind.CONTROLLER_BOARD,
    PART_COMPONENTS: mech_models.PartKind.CONTROLLER_COMPONENT,
    PART_HEADER: mech_models.PartKind.CHAIN_CONNECTOR,
    PART_JOINTS: mech_models.PartKind.CHAIN_CONNECTOR,
    PART_INSERTS: mech_models.PartKind.INSERT,
    PART_SCREWS: mech_models.PartKind.SCREW,
    PART_BUTTON: mech_models.PartKind.BUTTON,
    PART_SENSOR: mech_models.PartKind.SENSOR,
    PART_BATTERY: mech_models.PartKind.BATTERY,
    PART_PLUG: mech_models.PartKind.BATTERY,
    PART_POWERBOOST_BOARD: mech_models.PartKind.MODULE_BOARD,
    PART_POWERBOOST_PARTS: mech_models.PartKind.MODULE_COMPONENT,
    PART_POWERBOOST_SCREWS: mech_models.PartKind.SCREW,
    PART_POWERBOOST_INSERTS: mech_models.PartKind.INSERT,
    PART_POWERBOOST_JOINTS: mech_models.PartKind.CHAIN_CONNECTOR,
    PART_JOINT_INSERTS: mech_models.PartKind.INSERT,
    PART_JOINT_SCREWS: mech_models.PartKind.SCREW,
    PART_LOWER_JOINT_INSERTS: mech_models.PartKind.INSERT,
    PART_LOWER_JOINT_SCREWS: mech_models.PartKind.SCREW,
    PART_BATTERY_LEAD: mech_models.PartKind.BATTERY,
    PART_PROGRAM_SOCKET: mech_models.PartKind.PROGRAM_SOCKET,
}
_BODY_PIECES: dict[str, models.ControllerPieceId] = {
    PART_BACK_BODY: models.ControllerPieceId.BACK,
    PART_MIDDLE_BODY: models.ControllerPieceId.MIDDLE,
    PART_FRONT_BODY: models.ControllerPieceId.FRONT,
}


def part_specs() -> list[mech_models.PartSpec]:
    """Every part that controller_assembly.scad exports, in drawing order."""
    return [mech_models.PartSpec(name=name, kind=kind, piece=_BODY_PIECES.get(name)) for name, kind in _KINDS.items()]


def printed_piece_names() -> list[str]:
    """Names (STL stems) of the three printed pieces, back first."""
    return [piece.name for piece in controller_tray.printed_pieces()]


def export_jobs(cad_dir: pathlib.Path, cache_dir: pathlib.Path) -> list[mech_models.ExportJob]:
    """Every OpenSCAD job of the controller tray: the printed pieces (print frame; the back piece deck down), then the
    assembly parts (row frame)."""
    printed = [
        mech_models.ExportJob(
            scad_file=cad_dir / PIECE_SCAD,
            output=cache_dir / f"{_PRINT_PREFIX}{piece.name}{_MESH_SUFFIX}",
            defines={"piece": f'"{piece.piece.value}"'},
        )
        for piece in controller_tray.printed_pieces()
    ]
    assembly = [
        mech_models.ExportJob(
            scad_file=cad_dir / ASSEMBLY_SCAD,
            output=cache_dir / f"{spec.name}{_MESH_SUFFIX}",
            defines={"part": f'"{spec.name}"'},
        )
        for spec in part_specs()
    ]
    return [*printed, *assembly]


def export_all(cad_dir: pathlib.Path, cache_dir: pathlib.Path) -> mesh_models.ControllerMeshes:
    """Export (or reuse cached) meshes of the three printed pieces and of every assembly part, and load them."""
    jobs = export_jobs(cad_dir, cache_dir)
    openscad.run_jobs(jobs, cad_dir)
    names = printed_piece_names()
    printed = {name: mesh_io.read_3mf(job.output) for name, job in zip(names, jobs[: len(names)], strict=True)}
    assembly = [
        mesh_models.PartMesh(spec=spec, mesh=mesh_io.read_3mf(job.output))
        for spec, job in zip(part_specs(), jobs[len(names) :], strict=True)
    ]
    return mesh_models.ControllerMeshes(printed=printed, assembly=assembly)
