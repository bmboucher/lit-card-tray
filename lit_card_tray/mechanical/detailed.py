"""
The two PCB designs as meshes in the row assembly.

The STL files exported from the KiCad projects are placed in the row frame here (no OpenSCAD step), and each board
mesh is split into plate, copper layer and components so that renders can colour them separately.
"""

import pathlib

import numpy
import numpy.typing as npt
import trimesh

from lit_card_tray import constants, models
from lit_card_tray.layout import frames
from lit_card_tray.mechanical import mesh_models, parts, pcb_data, solids
from lit_card_tray.mechanical import models as mech_models

_PLATE_AXIS_LED: int = 2
_PLATE_AXIS_DRIVER: int = 0


def load(pcb_dir: pathlib.Path) -> mesh_models.DetailedBoards:
    """Place the exported board meshes in the row frame and split them for drawing."""
    led_mesh = solids.load_stl(pcb_data.stl_path(pcb_data.LED_BOARD, pcb_dir))
    driver_mesh = solids.load_stl(pcb_data.stl_path(pcb_data.DRIVER_BOARD, pcb_dir))
    whole: dict[str, trimesh.Trimesh] = {}
    pieces: list[mesh_models.PartMesh] = []
    plate_z = (constants.LED_BOARD_BOTTOM_Z, constants.LED_BOARD_BOTTOM_Z + constants.LED_BOARD_THICKNESS)
    for board in parts.boards():
        name = parts.board_part_name(mech_models.PartKind.LED_BOARD, board)
        whole[name] = place_led_board(led_mesh, board)
        pieces += _split(name, whole[name], _PLATE_AXIS_LED, plate_z, mech_models.PartKind.LED_BOARD, board)
    whole[parts.PART_DRIVER_BOARD] = place_driver_board(driver_mesh)
    plate_x = (frames.driver_face_x(models.BoardSide.FRONT), frames.driver_face_x(models.BoardSide.BACK))
    pieces += _split(
        parts.PART_DRIVER_BOARD, whole[parts.PART_DRIVER_BOARD], _PLATE_AXIS_DRIVER, plate_x, mech_models.PartKind.DRIVER_BOARD, None
    )
    return mesh_models.DetailedBoards(whole=whole, pieces=pieces)


def place_led_board(mesh: trimesh.Trimesh, board: models.LedBoardId) -> trimesh.Trimesh:
    """The LED board mesh (board frame x, y from the lower-left corner, z from the back face) in the row frame."""
    offset = numpy.array(
        [frames.led_board_origin_x(board), -constants.LED_BOARD_WIDTH / 2, constants.LED_BOARD_BOTTOM_Z], dtype=numpy.float64
    )
    return trimesh.Trimesh(vertices=numpy.asarray(mesh.vertices, dtype=numpy.float64) + offset, faces=mesh.faces, process=False)


def place_driver_board(mesh: trimesh.Trimesh) -> trimesh.Trimesh:
    """The driver board mesh (board frame x, y, z from the back face) in the row frame: X = back face X - z,
    Y = width / 2 - x, Z = bottom Z + y."""
    source: npt.NDArray[numpy.float64] = numpy.asarray(mesh.vertices, dtype=numpy.float64)
    back_x = frames.driver_face_x(models.BoardSide.BACK)
    mapped = [frames.driver_board_to_row(models.BoardPoint(x=float(row[0]), y=float(row[1]))) for row in source]
    placed = numpy.array(
        [(back_x - float(row[2]), point.row_y, point.row_z) for row, point in zip(source, mapped, strict=True)],
        dtype=numpy.float64,
    )
    return trimesh.Trimesh(vertices=placed, faces=mesh.faces, process=False)


###### PRIVATE ######


def _split(
    name: str,
    mesh: trimesh.Trimesh,
    axis: int,
    plate: tuple[float, float],
    plate_kind: mech_models.PartKind,
    board: models.LedBoardId | None,
) -> list[mesh_models.PartMesh]:
    """Split faces by distance from the board plate: plate, copper layer within the margin, components beyond."""
    centres = mesh.triangles_center[:, axis]
    outside = (plate[0] - centres).clip(min=0.0) + (centres - plate[1]).clip(min=0.0)
    classes = (
        (plate_kind, "", outside <= 0.0),
        (mech_models.PartKind.PAD, "_copper", (outside > 0.0) & (outside <= constants.DETAILED_BOARD_COPPER_MARGIN)),
        (mech_models.PartKind.DRIVER_COMPONENT, "_parts", outside > constants.DETAILED_BOARD_COPPER_MARGIN),
    )
    result: list[mesh_models.PartMesh] = []
    for kind, suffix, mask in classes:
        if not mask.any():
            continue
        subset = trimesh.Trimesh(vertices=mesh.vertices, faces=mesh.faces[mask], process=False)
        spec = mech_models.PartSpec(name=name + suffix, kind=kind, board=board)
        result.append(mesh_models.PartMesh(spec=spec, mesh=subset))
    return result
