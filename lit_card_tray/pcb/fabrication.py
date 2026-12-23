"""
Fabrication and mechanical outputs of a board: Gerbers, drill files, JLCPCB BOM and CPL, placement data, 3D export.

Everything is derived from the saved ``.kicad_pcb`` through ``kicad-cli`` and the
worker's inspect command. All position outputs use the board's drill/place
origin (its lower-left corner).
"""

import csv
import pathlib
import re
import subprocess
import typing
import zipfile

from lit_card_tray import models as base_models
from lit_card_tray import constants
from lit_card_tray.layout import wiring
from lit_card_tray.pcb import kicad, models

GERBER_LAYERS: tuple[models.Layer, ...] = (
    models.Layer.FRONT_COPPER,
    models.Layer.BACK_COPPER,
    models.Layer.FRONT_MASK,
    models.Layer.BACK_MASK,
    models.Layer.FRONT_PASTE,
    models.Layer.BACK_PASTE,
    models.Layer.FRONT_SILK,
    models.Layer.BACK_SILK,
    models.Layer.EDGE_CUTS,
)
"""Layers plotted to Gerber files."""

JLCPCB_ROTATION_OFFSETS: tuple[tuple[str, float], ...] = (
    ("SOT-23", 180.0),
    ("CP_Elec_6.3x5.4", 180.0),
    ("TQFP-32_7x7mm_P0.8mm", 270.0),
    ("HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.46x2.31mm", 270.0),
)
"""Degrees added to KiCad's rotation to get JLCPCB's, per footprint name (default 0).
JLCPCB's pick-and-place orientation convention differs from KiCad's for some packages. These values are the ones
community conversion tables commonly use for these footprints; they are UNVERIFIED. Chip parts need no offset.
Every polarised part must be checked in JLCPCB's placement preview before ordering."""

BOM_HEADER: tuple[str, ...] = ("Comment", "Designator", "Footprint", "LCSC Part #")
CPL_HEADER: tuple[str, ...] = ("Designator", "Mid X", "Mid Y", "Layer", "Rotation")
LCSC_FIELD: str = "LCSC"
ZIP_NAME_SUFFIX: str = "_gerbers.zip"
GERBER_DIR_NAME: str = "gerbers"
VRML_WARNING: str = "Cannot use VRML models when exporting to non-mesh formats."
"""The only message the STEP export may print when ``allow_vrml_models`` is set."""

_COORDINATE_DECIMALS: int = 4
_SIDE_NAMES: dict[base_models.BoardSide, str] = {base_models.BoardSide.FRONT: "top", base_models.BoardSide.BACK: "bottom"}
_FULL_TURN: float = 360.0
_VRML_WARNING_EXIT_CODE: int = 2
"""Exit code of a STEP export that left VRML models out."""


def wire_length_text() -> str:
    """Length of the hand-made wires between the driver board and the LED board for the notes: the run of the centre line
    from the layout and the length to cut (the run plus ``DRIVER_WIRE_CUT_ALLOWANCE``)."""
    run = max(wiring.wire_length(wire) for wire in wiring.driver_wires())
    return f"run {run:.0f} mm, cut to about {run + constants.DRIVER_WIRE_CUT_ALLOWANCE:.0f} mm"


def export_gerbers(pcb_path: pathlib.Path, output_dir: pathlib.Path, board_name: str) -> pathlib.Path:
    """Plot Gerbers and Excellon drill files (plated and non-plated separately), zip them; return the zip path."""
    output_dir.mkdir(parents=True, exist_ok=True)
    layers = ",".join(layer.value for layer in GERBER_LAYERS)
    kicad.run_cli(
        ["pcb", "export", "gerbers", "--use-drill-file-origin", "--layers", layers, "--output", str(output_dir), str(pcb_path)]
    )
    kicad.run_cli(
        [
            "pcb", "export", "drill", "--format", "excellon", "--drill-origin", "plot", "--excellon-separate-th",
            "--output", str(output_dir), str(pcb_path),
        ]
    )
    archive = output_dir.parent / f"{board_name}{ZIP_NAME_SUFFIX}"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zip_file:
        for path in sorted(output_dir.iterdir()):
            if path.suffix not in {".gbrjob", ".rpt"}:
                zip_file.write(path, path.name)
    return archive


def bom_rows(dump: models.BoardDump) -> list[models.BomRow]:
    """Bill of materials rows (one per distinct part) of the assembled footprints."""
    groups: dict[tuple[str, str, str], list[str]] = {}
    for footprint in dump.footprints:
        if footprint.exclude_from_bom or footprint.board_only or footprint.dnp:
            continue
        lcsc = next((field.value for field in footprint.fields if field.name == LCSC_FIELD), "")
        key = (footprint.value, footprint.lib_id.split(":", 1)[-1], lcsc)
        groups.setdefault(key, []).append(footprint.reference)
    return [
        models.BomRow(comment=value, designators=sorted(references, key=_reference_sort_key), footprint=package, lcsc=lcsc)
        for (value, package, lcsc), references in sorted(groups.items())
    ]


def write_bom(rows: list[models.BomRow], path: pathlib.Path) -> None:
    """Write the JLCPCB BOM CSV."""
    with path.open("w", newline="", encoding="utf-8") as bom_file:
        writer = csv.writer(bom_file)
        writer.writerow(BOM_HEADER)
        for row in rows:
            writer.writerow([row.comment, ",".join(row.designators), row.footprint, row.lcsc])


def cpl_rows(dump: models.BoardDump) -> list[models.CplRow]:
    """Placement rows of the assembled footprints in the drill/place origin (lower-left corner), y up."""
    offsets = dict(JLCPCB_ROTATION_OFFSETS)
    rows: list[models.CplRow] = []
    for footprint in sorted(dump.footprints, key=lambda item: _reference_sort_key(item.reference)):
        if footprint.exclude_from_pos_files or footprint.board_only or footprint.dnp:
            continue
        package = footprint.lib_id.split(":", 1)[-1]
        rotation = (footprint.rotation + offsets.get(package, 0.0)) % _FULL_TURN
        rows.append(
            models.CplRow(
                designator=footprint.reference,
                x=footprint.position.x - dump.drill_origin.x,
                y=footprint.position.y - dump.drill_origin.y,
                layer=_SIDE_NAMES[footprint.side],
                rotation=rotation,
            )
        )
    return rows


def write_cpl(rows: list[models.CplRow], path: pathlib.Path) -> None:
    """Write the JLCPCB CPL CSV (millimetres)."""
    with path.open("w", newline="", encoding="utf-8") as cpl_file:
        writer = csv.writer(cpl_file)
        writer.writerow(CPL_HEADER)
        for row in rows:
            writer.writerow(
                [
                    row.designator,
                    f"{row.x:.{_COORDINATE_DECIMALS}f}",
                    f"{row.y:.{_COORDINATE_DECIMALS}f}",
                    row.layer,
                    f"{row.rotation:g}",
                ]
            )


def placement_file(
    dump: models.BoardDump, board_length: float, board_width: float, body_heights: typing.Mapping[str, float | None]
) -> models.PlacementFile:
    """Every footprint with position, rotation and fabrication-layer box (the courtyard if it has none),
    origin at the lower-left corner.

    ``body_heights`` (by footprint name) gives the height above the board of the front-side parts; parts on
    the back side, parts marked do-not-populate and parts without an entry (or with ``None``) have no body height.
    """
    parts = [
        models.PlacedPart(
            reference=footprint.reference,
            footprint=footprint.lib_id.split(":", 1)[-1],
            x=footprint.position.x - dump.drill_origin.x,
            y=footprint.position.y - dump.drill_origin.y,
            rotation=footprint.rotation,
            side=footprint.side,
            fabrication=_shift_box(footprint.fabrication or footprint.courtyard, dump.drill_origin.x, dump.drill_origin.y),
            body_height=_body_height(footprint, body_heights),
        )
        for footprint in sorted(dump.footprints, key=lambda item: _reference_sort_key(item.reference))
    ]
    return models.PlacementFile(
        board_length=board_length,
        board_width=board_width,
        board_thickness=dump.thickness,
        parts=parts,
    )


def export_3d(
    pcb_path: pathlib.Path, step_path: pathlib.Path, stl_path: pathlib.Path, *, allow_vrml_models: bool = False
) -> None:
    """Export STEP and STL models using the drill/place origin.

    Components marked do-not-populate have no 3D body. The STEP file carries the copper, pads and solder mask.
    The STL has only the board body and the component bodies, which is all the mechanical model needs and is 4 times smaller than with copper.
    Both files are deleted first and must exist afterwards. With ``allow_vrml_models`` the STEP export may exit with 2 when
    the board has VRML models, which KiCad leaves out of a STEP file with a warning (the STL does contain them); any other
    message in its output still fails.
    """
    step_options = ["--drill-origin", "--no-dnp", "--include-tracks", "--include-pads", "--include-soldermask", "--force"]
    for path in (step_path, stl_path):
        path.unlink(missing_ok=True)
    step = kicad.run_cli(
        ["pcb", "export", "step", *step_options, "--output", str(step_path), str(pcb_path)],
        allowed_return_codes=(0, _VRML_WARNING_EXIT_CODE) if allow_vrml_models else (0,),
    )
    if step.returncode == _VRML_WARNING_EXIT_CODE:
        unexpected = _unexpected_messages(step)
        if unexpected:
            raise kicad.KicadError("STEP export failed: " + "; ".join(unexpected))
    stl_options = ["--drill-origin", "--no-dnp", "--force"]
    stl = kicad.run_cli(["pcb", "export", "stl", *stl_options, "--output", str(stl_path), str(pcb_path)])
    for path, completed in ((step_path, step), (stl_path, stl)):
        if not path.is_file():
            raise kicad.KicadError(f"kicad-cli wrote no {path}\n{completed.stdout}\n{completed.stderr}")


###### PRIVATE ######


def _unexpected_messages(completed: subprocess.CompletedProcess[str]) -> list[str]:
    """Lines of the error stream, and lines of the output that name a warning or an error, other than the VRML warning."""
    lines = [line.strip() for line in completed.stderr.splitlines()]
    lines += [line.strip() for line in completed.stdout.splitlines() if re.search("error|warning", line, re.IGNORECASE)]
    return [line for line in lines if line and line != VRML_WARNING]


def _body_height(footprint: models.FootprintDump, body_heights: typing.Mapping[str, float | None]) -> float | None:
    if footprint.side != base_models.BoardSide.FRONT or footprint.dnp:
        return None
    return body_heights.get(footprint.lib_id.split(":", 1)[-1])


def _reference_sort_key(reference: str) -> tuple[str, int]:
    prefix = reference.rstrip("0123456789")
    number = reference[len(prefix) :]
    return prefix, int(number) if number else 0


def _shift_box(box: models.BoundingBox | None, origin_x: float, origin_y: float) -> models.BoundingBox | None:
    if box is None:
        return None
    return models.BoundingBox(
        min_x=box.min_x - origin_x, min_y=box.min_y - origin_y, max_x=box.max_x - origin_x, max_y=box.max_y - origin_y
    )
