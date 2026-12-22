"""
Reads the 3MF files written by OpenSCAD.

OpenSCAD 2021.01 writes STL, OFF and AMF with only six significant digits, which
loses 0.001 mm at the far end of the row. Its 3MF writer keeps six decimals, so
that is the format used for every exported mesh. trimesh needs lxml for 3MF, which
is not installed, so the small subset of 3MF that OpenSCAD writes is parsed here.
"""

import pathlib
import xml.etree.ElementTree as xml_tree
import zipfile

import numpy
import numpy.typing as npt
import trimesh

_MODEL_ENTRY: str = "3D/3dmodel.model"
_XML_NAMESPACE: str = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"


def read_3mf(path: pathlib.Path) -> trimesh.Trimesh:
    """Load the single mesh object of an OpenSCAD 3MF file."""
    with zipfile.ZipFile(path) as archive:
        root = xml_tree.fromstring(archive.read(_MODEL_ENTRY))
    vertices = [
        (float(vertex.get("x", "")), float(vertex.get("y", "")), float(vertex.get("z", "")))
        for vertex in root.iter(f"{_XML_NAMESPACE}vertex")
    ]
    faces = [
        (int(triangle.get("v1", "")), int(triangle.get("v2", "")), int(triangle.get("v3", "")))
        for triangle in root.iter(f"{_XML_NAMESPACE}triangle")
    ]
    vertex_array: npt.NDArray[numpy.float64] = numpy.array(vertices, dtype=numpy.float64)
    face_array: npt.NDArray[numpy.int64] = numpy.array(faces, dtype=numpy.int64)
    return trimesh.Trimesh(vertices=vertex_array, faces=face_array, process=False)


def write_binary_stl(mesh: trimesh.Trimesh, path: pathlib.Path) -> None:
    """Write the mesh as a binary STL file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    mesh.export(str(path), file_type="stl")  # pyright: ignore[reportUnknownMemberType]
