"""
Builds everything of the LED board: library, project, schematic, board, checks, fabrication outputs and images.

Output layout (under ``<project root>/pcb``)::

    lib/lit_card_tray.kicad_sym, lib/lit_card_tray.pretty/   shared project library
    led_board/led_board.kicad_pro, .kicad_sch, .kicad_pcb, sym-lib-table, fp-lib-table
    led_board/gerbers/, led_board_gerbers.zip, bom_jlcpcb.csv, cpl_jlcpcb.csv, fabrication_notes.txt
    led_board/led_board.step, led_board.stl, placement.json
    led_board/reports/   ERC and DRC JSON reports
    led_board/renders/   images for review
"""

import pathlib
import tempfile

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.pcb import (
    catalog,
    fabrication,
    kicad,
    library,
    models,
    mounting,
    netlist,
    pipeline,
    project,
    renders,
    verification,
)
from lit_card_tray.pcb.led_board import board, checks, names, notes, parts
from lit_card_tray.pcb.led_board import schematic as led_schematic
from lit_card_tray.pcb.schematic import models as sch_models
from lit_card_tray.pcb.schematic import symbols, writer

PAD_CROP_LENGTH: float = 16.0
"""Length along x of the zoomed images of the two pad rows."""

_BODY_HEIGHTS: tuple[tuple[str, float], ...] = (
    (names.LED_FOOTPRINT, constants.LED_BODY_HEIGHT),
    (names.RESISTOR_FOOTPRINT, constants.RESISTOR_BODY_HEIGHT),
)
"""Height above the board surface of the LED board footprints."""


def build(root: pathlib.Path | None = None) -> None:
    """Regenerate every LED board output; raise ``BuildError`` if ERC, DRC or a geometry check fails."""
    output_root = (root or pipeline.project_root()) / constants.PCB_OUTPUT_ROOT
    library_root = output_root / "lib"
    board_dir = output_root / names.BOARD_NAME
    paths = pipeline.Paths(board_dir, names.BOARD_NAME)
    with kicad.project_lock_guard(board_dir):
        build_sources(library_root, board_dir)
        pipeline.require_clean(verification.run_erc(paths.schematic, paths.report("erc.json")), "ERC")
        dump = inspect_board(paths.board)
        pipeline.require_clean(verification.run_drc(paths.board, paths.report("drc.json")), "DRC")
        problems = checks.run_all(dump)
        if problems:
            raise pipeline.BuildError("geometry checks failed:\n" + "\n".join(problems))
        _write_fabrication(paths, dump)
        _write_images(paths)


def build_sources(library_root: pathlib.Path, board_dir: pathlib.Path) -> None:
    """Library, project, schematic and board files only (no checks or outputs)."""
    paths = pipeline.Paths(board_dir, names.BOARD_NAME)
    library.build_library(library_root, parts.library_parts())
    project.write_project(board_dir, names.BOARD_NAME, writer.root_uuid(names.BOARD_NAME))
    writer.write_schematic(_schematic_spec(library_root), library_root, paths.schematic)
    catalog.rebuild_catalog(names.BOARD_NAME, library_root, footprint_ids())
    write_board(make_board_spec(library_root, paths.schematic, paths.board))


def footprint_ids() -> list[str]:
    """Library ids of every footprint the LED board uses (the contents of the footprint catalog)."""
    return [
        names.lib_id(name)
        for name in (
            names.LED_FOOTPRINT,
            names.RESISTOR_FOOTPRINT,
            names.BACK_END_FOOTPRINT,
            names.FRONT_END_FOOTPRINT,
            mounting.FOOTPRINT_NAME,
        )
    ]


def make_board_spec(
    library_root: pathlib.Path, schematic_path: pathlib.Path, pcb_path: pathlib.Path
) -> models.BoardSpec:
    """Board specification from the library and the nets KiCad derives from the given schematic."""
    with tempfile.TemporaryDirectory() as scratch:
        net_list = netlist.export_netlist(schematic_path, pathlib.Path(scratch) / "netlist.xml")
    return board.build_board_spec(
        str(pcb_path), str(library.footprint_library_dir(library_root)), net_list, catalog.load_catalog(names.BOARD_NAME)
    )


def write_board(spec: models.BoardSpec) -> None:
    """Have KiCad create the board file described by the specification."""
    kicad.run_worker(models.BuildBoardRequest(output_path="", board=spec), models.WorkerReceipt)


def inspect_board(pcb_path: pathlib.Path) -> models.BoardDump:
    """Dump a saved board in board frame coordinates."""
    request = models.InspectRequest(
        output_path="",
        pcb_path=str(pcb_path),
        origin=base_models.BoardPoint(x=constants.PCB_PAGE_ORIGIN[0], y=constants.PCB_PAGE_ORIGIN[1]),
    )
    return kicad.run_worker(request, models.BoardDump)


###### PRIVATE ######


def _schematic_spec(library_root: pathlib.Path) -> sch_models.SchematicSpec:
    def pins(symbol: str) -> list[sch_models.PinGeometry]:
        return symbols.pins(library.library_symbol_text(library_root, symbol))

    return led_schematic.build_schematic(
        pins(names.LED_SYMBOL), pins(names.RESISTOR_SYMBOL), pins(names.BACK_END_SYMBOL), pins(names.FRONT_END_SYMBOL)
    )


def _write_fabrication(paths: pipeline.Paths, dump: models.BoardDump) -> None:
    directory = paths.directory
    fabrication.export_gerbers(paths.board, directory / fabrication.GERBER_DIR_NAME, names.BOARD_NAME)
    fabrication.write_bom(fabrication.bom_rows(dump), directory / pipeline.BOM_NAME)
    fabrication.write_cpl(fabrication.cpl_rows(dump), directory / pipeline.CPL_NAME)
    (directory / pipeline.NOTES_NAME).write_text(notes.fabrication_notes(dump), encoding="utf-8")
    placement = fabrication.placement_file(dump, constants.LED_BOARD_LENGTH, constants.LED_BOARD_WIDTH, dict(_BODY_HEIGHTS))
    pipeline.write_json(placement, directory / pipeline.PLACEMENT_NAME)
    fabrication.export_3d(paths.board, directory / f"{names.BOARD_NAME}.step", directory / f"{names.BOARD_NAME}.stl")


def _write_images(paths: pipeline.Paths) -> None:
    directory = paths.renders
    directory.mkdir(parents=True, exist_ok=True)
    renders.render_3d(paths.board, directory)
    with tempfile.TemporaryDirectory() as scratch:
        scratch_dir = pathlib.Path(scratch)
        front = renders.plot_layers(
            paths.board, [models.Layer.FRONT_COPPER, models.Layer.FRONT_SILK, models.Layer.EDGE_CUTS], scratch_dir / "front.svg"
        )
        back = renders.plot_layers(
            paths.board,
            [models.Layer.BACK_COPPER, models.Layer.BACK_SILK, models.Layer.EDGE_CUTS],
            scratch_dir / "back.svg",
            mirror=True,
        )
        renders.rasterise(front, directory / "front_copper_silk.png", renders.PLOT_DPI)
        renders.rasterise(back, directory / "back_copper.png", renders.PLOT_DPI)
        back_end, front_end = _crop_regions()
        renders.rasterise(back, directory / "crop_back_end_pads.png", renders.CROP_DPI, _mirror(back_end))
        renders.rasterise(back, directory / "crop_front_end_pads.png", renders.CROP_DPI, _mirror(front_end))
        renders.schematic_image(paths.schematic, directory / "schematic.png", scratch_dir / "schematic.pdf")


def _crop_regions() -> tuple[models.BoundingBox, models.BoundingBox]:
    """Crop boxes in millimetres from the board's lower-left corner: the back-end pads and the front-end pads."""
    width = constants.LED_BOARD_WIDTH
    return (
        models.BoundingBox(min_x=0.0, min_y=0.0, max_x=PAD_CROP_LENGTH, max_y=width),
        models.BoundingBox(min_x=constants.LED_BOARD_LENGTH - PAD_CROP_LENGTH, min_y=0.0, max_x=constants.LED_BOARD_LENGTH, max_y=width),
    )


def _mirror(box: models.BoundingBox) -> models.BoundingBox:
    """The same region in a mirrored plot (the plot of the back face has x flipped)."""
    length = constants.LED_BOARD_LENGTH
    return models.BoundingBox(min_x=length - box.max_x, min_y=box.min_y, max_x=length - box.min_x, max_y=box.max_y)
