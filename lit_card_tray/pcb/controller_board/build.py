"""
Builds everything of the controller board: library, project, schematic, board, checks, fabrication outputs and images.

Output layout (under ``<project root>/pcb``): the shared ``lib/`` plus ``controller_board/`` with the KiCad project,
``gerbers/`` and its zip, BOM, CPL, placement.json, STEP and STL, ``netlist.txt``, ``fabrication_notes.txt``,
``test_points.csv`` (every contact a jig touches), ``jig_pinout.md`` (the pin table of the driver board's test jig),
``reports/`` and ``renders/``. The normal build applies the stored routes (``routes.json``) and never runs the router.
"""

import pathlib
import tempfile

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.pcb import fabrication, kicad, library, models, netlist, pipeline, project, renders, verification
from lit_card_tray.pcb.controller_board import board, checks, design, jig_map, notes, parts, reroute, rules, routes, schematic, supply
from lit_card_tray.pcb.controller_board import models as controller_models
from lit_card_tray.pcb.driver_board import contact_table
from lit_card_tray.pcb.driver_board import models as driver_models
from lit_card_tray.pcb.schematic import models as sch_models
from lit_card_tray.pcb.schematic import symbols, writer

NETLIST_NAME: str = "netlist.txt"
_STALE_ROUTES_HINT: str = (
    "The stored routes (routes.json) may not match the current placement or netlist; "
    "to route the board again run `python -m lit_card_tray.pcb.build controller_board --reroute`."
)


def build(root: pathlib.Path | None = None) -> None:
    """Regenerate every controller board output with the stored routes; raise ``BuildError`` on any failed check."""
    output_root = (root or pipeline.project_root()) / constants.PCB_OUTPUT_ROOT
    library_root = output_root / "lib"
    board_dir = output_root / design.BOARD_NAME
    paths = pipeline.Paths(board_dir, design.BOARD_NAME)
    with kicad.project_lock_guard(board_dir):
        parts.refresh_catalog(library_root)
        stored = routes.load_current()
        build_sources(library_root, board_dir, stored)
        pipeline.require_clean(verification.run_erc(paths.schematic, paths.report("erc.json")), "ERC")
        dump = inspect_board(paths.board)
        report = verification.run_drc(paths.board, paths.report("drc.json"))
        pipeline.require_clean(report, "DRC", allow_unconnected=not stored.complete, hint=_STALE_ROUTES_HINT)
        if stored.complete and report.unconnected:
            raise pipeline.BuildError(f"DRC reported {len(report.unconnected)} unconnected items\n{_STALE_ROUTES_HINT}")
        if not stored.complete:
            print(f"warning: the board is not routed; DRC reports {len(report.unconnected)} unconnected items")
        supply_results = supply.measure(dump) if stored.complete else []
        problems = checks.run_all(dump, stored, supply_results)
        if problems:
            raise pipeline.BuildError("geometry checks failed:\n" + "\n".join(problems))
        _write_outputs(paths, dump, supply_results)


def build_sources(library_root: pathlib.Path, board_dir: pathlib.Path, stored: driver_models.StoredRoutes | None) -> None:
    """Project, schematic and board files only (no checks or outputs); ``parts.refresh_catalog`` has built the library."""
    paths = pipeline.Paths(board_dir, design.BOARD_NAME)
    project.write_project(
        board_dir, design.BOARD_NAME, writer.root_uuid(design.BOARD_NAME), rules.design_rules(), rules.net_settings()
    )
    writer.write_schematic(schematic_spec(library_root), library_root, paths.schematic)
    write_board(make_board_spec(library_root, paths.schematic, paths.board, stored))


def schematic_spec(library_root: pathlib.Path) -> sch_models.SchematicSpec:
    """The schematic specification, with pin geometry read from the project library."""
    names = {part.symbol for part in design.parts()} | {parts.POWER_FLAG_SYMBOL}
    pins = {name: symbols.pins(library.library_symbol_text(library_root, name)) for name in names}
    return schematic.build_schematic(pins)


def make_board_spec(
    library_root: pathlib.Path,
    schematic_path: pathlib.Path,
    pcb_path: pathlib.Path,
    stored: driver_models.StoredRoutes | None,
) -> models.BoardSpec:
    """Board specification from the nets KiCad derives from the given schematic and the stored routes."""
    with tempfile.TemporaryDirectory() as scratch:
        net_list = netlist.export_netlist(schematic_path, pathlib.Path(scratch) / "netlist.xml")
    return board.build_board_spec(str(pcb_path), str(library.footprint_library_dir(library_root)), net_list, stored)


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


def _write_outputs(
    paths: pipeline.Paths, dump: models.BoardDump, supply_results: list[controller_models.SupplyResult]
) -> None:
    directory = paths.directory
    fabrication.export_gerbers(paths.board, directory / fabrication.GERBER_DIR_NAME, design.BOARD_NAME)
    fabrication.write_bom(fabrication.bom_rows(dump), directory / pipeline.BOM_NAME)
    fabrication.write_cpl(fabrication.cpl_rows(dump), directory / pipeline.CPL_NAME)
    (directory / pipeline.NOTES_NAME).write_text(notes.fabrication_notes(dump), encoding="utf-8")
    (directory / NETLIST_NAME).write_text(notes.netlist_text(dump), encoding="utf-8")
    placement = fabrication.placement_file(
        dump, constants.DRIVER_BOARD_WIDTH, constants.DRIVER_BOARD_HEIGHT, design.BODY_HEIGHTS
    )
    pipeline.write_json(placement, directory / pipeline.PLACEMENT_NAME)
    contact_table.write_csv(contact_table.rows(dump), directory / contact_table.CONTACT_TABLE_NAME)
    (directory / jig_map.PINOUT_NAME).write_text(jig_map.pinout_markdown(dump), encoding="utf-8")
    paths.report(supply.REPORT_NAME).write_text(supply.report_text(supply_results), encoding="utf-8")
    reroute.write_request(paths)
    fabrication.export_3d(paths.board, directory / f"{design.BOARD_NAME}.step", directory / f"{design.BOARD_NAME}.stl")
    _write_images(paths)


def _write_images(paths: pipeline.Paths) -> None:
    directory = paths.renders
    directory.mkdir(parents=True, exist_ok=True)
    renders.render_3d(paths.board, directory)
    front_layers = [models.Layer.FRONT_COPPER, models.Layer.FRONT_SILK, models.Layer.EDGE_CUTS]
    back_layers = [models.Layer.BACK_COPPER, models.Layer.BACK_SILK, models.Layer.EDGE_CUTS]
    with tempfile.TemporaryDirectory() as scratch:
        scratch_dir = pathlib.Path(scratch)
        front = renders.plot_layers(paths.board, front_layers, scratch_dir / "front.svg")
        back = renders.plot_layers(paths.board, back_layers, scratch_dir / "back.svg", mirror=True)
        renders.rasterise(front, directory / "front_copper_silk.png", renders.PLOT_DPI)
        renders.rasterise(back, directory / "back_copper_silk.png", renders.PLOT_DPI)
        for name, region in notes.crop_regions().items():
            renders.rasterise(front, directory / f"crop_{name}.png", renders.CROP_DPI, region)
        renders.schematic_image(paths.schematic, directory / "schematic.png", scratch_dir / "schematic.pdf")
