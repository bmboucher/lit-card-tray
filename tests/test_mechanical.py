"""Tests of the OpenSCAD-based mechanical CAD: generated dimensions, part registry, exported pieces and fit checks."""

import pathlib
import re

import manifold3d
import matplotlib.image
import matplotlib.pyplot as pyplot
import numpy
import pydantic
import pytest
import trimesh

from lit_card_tray import constants, models
from lit_card_tray.layout import cards, check_chain, compartment, driver, fasteners, floor, frames, joints, profile, rim
from lit_card_tray.mechanical import (
    build,
    detailed,
    export,
    fit_access,
    fit_assembly,
    fit_chain,
    fit_checks,
    fit_closed,
    fit_driver,
    fit_envelope,
    fit_interference,
    fit_joint,
    fit_led_boards,
    fit_notches,
    fit_openings,
    fit_overhang,
    fit_pcb,
    fit_plan,
    fit_print,
    fit_screws,
    fit_report,
    fit_results,
    fit_sheets,
    fit_sweeps,
    fit_wiring,
    mesh_models,
    openscad,
    parts,
    paths,
    pcb_data,
    renders,
    scad_dimensions,
    section_back_end,
    section_draw,
    section_labels,
    section_slicing,
    sections,
    solids,
)
from lit_card_tray.mechanical import models as mech_models
from lit_card_tray.pcb import models as pcb_models

_CAD_DIR: pathlib.Path = paths.CAD_DIR
_BOX_SIZE: float = 2.0
_OFFSET: float = 1.0
_EXPECTED_OVERLAP: float = 2.204
_FAR_OFFSET: float = 2.0 * constants.MAX_GAP_SEARCH_LENGTH
_FIT_TOLERANCE_MM: float = 1e-3
_CONVEX_EXTRUSION_LIBRARIES: tuple[str, ...] = ("led_board.scad",)
"""Libraries exempt from the convexity check: their only extrusion is a convex board outline."""
_EXPECTED_DRIVER_COMPONENTS: int = 29
_KNOWN_DRIVER_COMPONENTS: dict[str, tuple[float, float, float]] = {"C1": (27.5, 38.4, 1.45), "U6": (21.5, 36.0, 1.3)}
"""Centre X, centre Y and height of two components of the driver board, read off its placement file by hand."""
_TOUCHING_OVERLAP: float = 0.01
_TOUCHING_TOLERANCE: float = 0.05
_PLAUSIBLE_MASS_G: tuple[float, float] = (100.0, 1000.0)
_PRINTED_PIECES: int = 2
_PRINT_OBJECTS: int = 2
_SMALL_SHIFT: float = 0.05
_PIN_SHIFT: float = 2.0
_PROTRUSION_STEP: float = 0.1
_HEADER_INTO_TRAY_SHIFT: float = 0.6
_AXIS_SHIFT: float = 0.5
_NOTCH_END_SHIFT: float = 0.2
_PAD_SHIFT: float = 0.5
_FLOOR_HOLE: tuple[tuple[float, float], tuple[float, float], tuple[float, float]] = ((100.0, 110.0), (-5.0, 5.0), (3.0, 6.0))
_RAIL_CUT: tuple[tuple[float, float], tuple[float, float], tuple[float, float]] = ((100.0, 105.0), (32.0, 33.6), (-1.0, 1.0))
_OVERHANG: tuple[tuple[float, float], tuple[float, float], tuple[float, float]] = ((100.0, 105.0), (-10.0, 10.0), (22.0, 23.0))
_BAR_BEHIND_HEADER: tuple[tuple[float, float], tuple[float, float], tuple[float, float]] = ((0.3, 0.6), (-38.0, -36.0), (27.0, 29.0))
_DRIVER_COMPONENT_COUNT: int = 29
_PINNED_LED_TO_TRAY_ABOVE: float = 0.956
_PINNED_RESISTOR_TO_TRAY_ABOVE: float = 1.085
_PINNED_PILE_LID_CLEARANCE: float = 4.7712
_PINNED_SCREW_HEAD_CLEARANCE: float = 0.8
_PINNED_J4_SIDE_MARGIN: float = 0.76
_PINNED_J4_TOP_MARGIN: float = 2.5
_NUMBER = re.compile(r"-?\d+\.\d+")
_MISSING_BAR: float = 1.0
_MIN_PICTURE_COLORS: int = 40
"""A picture with fewer distinct colours than this is blank or nearly so."""
_MIN_PICTURE_SIZE: tuple[int, int] = (1500, 500)
"""Smallest width and height in pixels of any drawing."""
_MAX_PICTURE_SIZE: tuple[int, int] = (8000, 8000)
_COLOR_ROUNDING: int = 100
_SHIFT: float = 1.0
_SCREW_SHIFT: float = 0.5
_BRIDGE_WIDTH: float = 30.0
_BRIDGE_GAP: float = 20.0
_SLAB_HEIGHT: float = 3.0
_PILLAR_HEIGHT: float = 5.0
_PILLAR_WIDTH: float = 5.0
_BAR_THICKNESS: float = 0.2
_BIG: float = 100.0
_EXPECTED_BRIDGE_HEIGHTS: tuple[float, ...] = (5.0, 6.8, 10.0, 35.95, 54.0)
_SPAN_TOLERANCE: float = 0.05
_STRIP_WIDTH: float = constants.COMPARTMENT_WALL_THICKNESS
_FLOATING_SLAB_LENGTH: float = 40.0
_FLOATING_SLAB_X: float = compartment.compartment_wall_span().end + 1.5
"""X of the back of a floating slab: 1.5 mm in front of the compartment wall, inside the hollow."""
_FLOATING_SLABS: tuple[tuple[float, float], ...] = (
    (constants.COMPARTMENT_WALL_THICKNESS, compartment.solder_reliefs()[0].z_span.end),
    (floor.cavities()[0].x_span.length, profile.cavity_top_z()),
    (constants.INSERT_HOLE_DIAMETER_VERTICAL / 10, floor.led_insert_holes()[0].z_span.end + constants.INSERT_HOLE_DIAMETER_VERTICAL / 2),
)
_WEDGE_ANGLE: float = 30.0
_WEDGE_BLOCK: tuple[tuple[float, float], tuple[float, float], tuple[float, float]] = ((-2.0, 2.0), (-5.0, 5.0), (-0.5, 0.5))
_BED_BLOCK_HEIGHT: float = 2.0
_FLOOR_POST: tuple[tuple[float, float], tuple[float, float]] = ((100.0, 105.0), (-5.0, 5.0))
_POST_HALF_WIDTH: float = 1.0
_SIDE_FILL: float = 1.5
_CARD_SHIFT: float = 2.0
_HEADER_OUT_SHIFT: float = 3.0
_BOARD_DROP: float = 0.2
_SLIT_MARGIN: float = 0.3
_FILL_MARGIN: float = 0.5
_WEDGE_POSITION: tuple[float, float, float] = (14.0, 0.0, 32.0)
_FLOOR_SLOT: tuple[tuple[float, float], tuple[float, float], tuple[float, float]] = ((100.0, 101.0), (-40.0, 40.0), (2.5, 6.0))
_SCREW_TO_SOCKET_SHIFT: float = 3.0
_PIN_CUT_MARGIN: float = 0.5
_LONGER_PIN: float = 3.0
_NEIGHBOUR_WALL_BLOCK: float = 2.5
_NEIGHBOUR_WALL_X: tuple[float, float] = (4.0, 7.0)
_NEIGHBOUR_WALL_Z: tuple[float, float] = (22.0, 32.0)
_ROD_MARGIN: float = 0.1
_ROD_SHORTENING: float = 0.3
_NOTCH_FILL: float = 0.3


class Exported(pydantic.BaseModel, arbitrary_types_allowed=True):
    """The result of exporting and checking everything into the project folders."""

    items: list[mesh_models.PartMesh]
    printed: dict[str, trimesh.Trimesh]
    boards: mesh_models.DetailedBoards
    report: mech_models.FitReport

    @property
    def assembly(self) -> fit_assembly.Assembly:
        """The assembly parts as solids."""
        return fit_assembly.Assembly(self.items)


###### Files, registry and helpers ######


def test_dimensions_file_is_up_to_date() -> None:
    """mechanical/cad/dimensions.scad must equal what the generator produces from constants and layout."""
    on_disk = (_CAD_DIR / scad_dimensions.DIMENSIONS_FILE_NAME).read_bytes().decode("utf-8")
    assert on_disk.replace("\r\n", "\n") == scad_dimensions.render_dimensions(paths.PCB_DIR)


def test_dimensions_contain_lists_and_names() -> None:
    """Spot-check the generated lists and constants."""
    text = scad_dimensions.render_dimensions(paths.PCB_DIR)
    assert "GENERATED FILE" in text
    for name in ("SLOT_FLOOR_STARTS", "SHEET_PROFILES", "FLOOR_PROFILE", "LED_SITES", "CHAIN_PIN_NETS"):
        assert f"{name} = " in text
    assert "RIM_STRAP" not in text


def test_every_extrusion_in_the_libraries_has_a_convexity() -> None:
    """Without convexity the OpenSCAD preview draws the concave extrusions wrongly (the render is unaffected)."""
    for path in sorted((_CAD_DIR / "lib").glob("*.scad")):
        if path.name in _CONVEX_EXTRUSION_LIBRARIES:
            continue
        for call in _extrude_calls(_without_comments(path.read_text(encoding="utf-8"))):
            assert "convexity" in call, f"{path.name}: linear_extrude({call}) has no convexity"


def test_extrude_call_finder_reads_multiline_calls_and_skips_comments() -> None:
    """The finder returns the argument text up to the matching parenthesis and ignores commented-out calls."""
    text = "// linear_extrude(height = 1)\nlinear_extrude(height = f(2),\n    convexity = 3) square(1); // linear_extrude(x)\n"
    assert _extrude_calls(_without_comments(text)) == ["height = f(2),\n    convexity = 3"]


def _without_comments(text: str) -> str:
    return "\n".join(line.split("//", 1)[0] for line in text.splitlines())


def _extrude_calls(text: str) -> list[str]:
    """The argument text of every ``linear_extrude(...)`` call, up to its closing parenthesis."""
    calls: list[str] = []
    for match in re.finditer(r"linear_extrude\s*\(", text):
        depth = 1
        position = match.end()
        while depth > 0 and position < len(text):
            depth += {"(": 1, ")": -1}.get(text[position], 0)
            position += 1
        calls.append(text[match.end() : position - 1])
    return calls


def test_part_registry() -> None:
    """Every part has a unique name; cards exist only for non-empty row slots; the boards, wires and chain connectors are listed."""
    specs = parts.part_specs()
    names = [spec.name for spec in specs]
    assert len(names) == len(set(names))
    cards_named = [name for name in names if name.startswith(parts.PART_CARD_PREFIX)]
    assert len(cards_named) == constants.SLOTS_PER_ROW - len(constants.EMPTY_ROW_SLOTS)
    assert parts.card_part_name(constants.EMPTY_ROW_SLOTS[0]) not in names
    for name in (*parts.printed_piece_names(), parts.PART_SEAM_LINKS, parts.PART_DRIVER_BOARD, parts.PART_DRIVER_WIRES):
        assert name in names or name in parts.printed_piece_names()
    assert len(parts.printed_piece_names()) == _PRINTED_PIECES


def test_cards_belong_to_the_piece_that_holds_their_slot() -> None:
    """Slots before the split divider are in the back piece, the others in the front piece."""
    assert parts.piece_of_slot(0) == models.PieceId.BACK
    assert parts.piece_of_slot(constants.SPLIT_DIVIDER_INDEX - 1) == models.PieceId.BACK
    assert parts.piece_of_slot(constants.SPLIT_DIVIDER_INDEX) == models.PieceId.FRONT
    assert parts.piece_of_slot(constants.SLOTS_PER_ROW - 1) == models.PieceId.FRONT


def test_openscad_missing_gives_clear_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """A bad override raises an error naming the environment variable."""
    monkeypatch.setenv(constants.OPENSCAD_ENV_VAR, "does-not-exist")
    with pytest.raises(openscad.OpenScadMissingError, match=constants.OPENSCAD_ENV_VAR):
        openscad.find_executable()


def test_overlap_detection_is_not_vacuous() -> None:
    """Two overlapping boxes report their shared volume; touching boxes report zero."""
    first = solids.box(mech_models.Bounds(low=(0, 0, 0), high=(_BOX_SIZE, _BOX_SIZE, _BOX_SIZE)))
    overlapping = first.translate((_OFFSET, 0.0, 0.0))
    touching = first.translate((_BOX_SIZE, 0.0, 0.0))
    assert solids.overlap_volume(first, overlapping) == pytest.approx(_BOX_SIZE * _BOX_SIZE * _OFFSET)
    assert solids.overlap_volume(first, touching) == pytest.approx(0.0)
    assert solids.min_gap(first, touching.translate((_OFFSET, 0.0, 0.0))) == pytest.approx(_OFFSET)


def test_min_gap_fails_loudly_instead_of_returning_the_search_limit() -> None:
    """An empty solid or a distance beyond the search limit raises; it never reports the limit as a distance."""
    box = solids.box(mech_models.Bounds(low=(0, 0, 0), high=(_BOX_SIZE, _BOX_SIZE, _BOX_SIZE)))
    far = box.translate((_FAR_OFFSET, 0.0, 0.0))
    with pytest.raises(ValueError, match="non-empty"):
        solids.min_gap(box, solids.union([]))
    with pytest.raises(solids.SearchLimitError, match="search limit"):
        solids.min_gap(box, far)
    with pytest.raises(solids.SearchLimitError):
        solids.near_gap(box, far, _BOX_SIZE)


def test_contact_area_measures_touching_faces() -> None:
    """Two boxes that touch over a 2 by 2 face report 4; boxes that overlap or are apart do not."""
    first = solids.block((0.0, _BOX_SIZE), (0.0, _BOX_SIZE), (0.0, _BOX_SIZE))
    above = solids.block((0.0, _BOX_SIZE), (0.0, _BOX_SIZE), (_BOX_SIZE, 2 * _BOX_SIZE))
    apart = above.translate((0.0, 0.0, _BOX_SIZE))
    assert solids.contact_area(first, above, _FIT_TOLERANCE_MM) == pytest.approx(_BOX_SIZE * _BOX_SIZE)
    assert solids.contact_area(first, apart, _FIT_TOLERANCE_MM) == pytest.approx(0.0)


def test_bounds_of_an_empty_solid_raises() -> None:
    """The bounding box of an empty solid is infinite, so asking for it is an error."""
    with pytest.raises(ValueError, match="non-empty"):
        solids.bounds(solids.union([]))


def test_driver_components_come_from_placement() -> None:
    """The driver board has 29 front-side components with a body; two of them are checked against values read off by hand."""
    boxes = pcb_data.driver_components(paths.PCB_DIR)
    assert len(boxes) == _EXPECTED_DRIVER_COMPONENTS
    by_name = {box.name: box for box in boxes}
    for name, (center_x, center_y, height) in _KNOWN_DRIVER_COMPONENTS.items():
        known = by_name[name]
        assert (known.center_x, known.center_y, known.height) == pytest.approx((center_x, center_y, height), abs=_FIT_TOLERANCE_MM)
    back = {part.name for part in pcb_data.driver_back_parts(paths.PCB_DIR)}
    assert {"J4", "SJ1", "TP1"} <= back


def test_kicad_pads_and_holes_are_read_in_the_placement_frame() -> None:
    """Pads and holes of the board files, in the frame of placement.json (lower-left origin, y up)."""
    led_pads = {(pad.reference, pad.net): pad for pad in pcb_data.read_pads(pcb_data.LED_BOARD, paths.PCB_DIR, ("J1", "J2"))}
    top = constants.EDGE_PAD_Y_POSITIONS[0] + constants.LED_BOARD_WIDTH / 2
    assert led_pads[("J1", "L0")].center_y == pytest.approx(top, abs=_FIT_TOLERANCE_MM)
    assert led_pads[("J1", "L0")].center_x == pytest.approx(constants.EDGE_PAD_PULLBACK + constants.EDGE_PAD_LENGTH / 2, abs=_FIT_TOLERANCE_MM)
    holes = {hole.reference: hole for hole in pcb_data.read_holes(pcb_data.LED_BOARD, paths.PCB_DIR)}
    first_x = constants.LED_SCREW_CELLS[0] * constants.SLOT_PITCH - constants.LED_BOARD_END_INSET
    assert (holes["H1"].center_x, holes["H1"].center_y) == pytest.approx((first_x, constants.LED_BOARD_WIDTH / 2 - constants.LED_SCREW_Y), abs=_FIT_TOLERANCE_MM)
    j4 = {pad.net: pad for pad in pcb_data.read_pads(pcb_data.DRIVER_BOARD, paths.PCB_DIR, ("J4",))}
    assert j4["L0"].center_y == pytest.approx(constants.DRIVER_LINK_HOLE_HEIGHT, abs=_FIT_TOLERANCE_MM)


def test_missing_placement_gives_clear_error(tmp_path: pathlib.Path) -> None:
    """A missing placement.json names the command that creates it."""
    with pytest.raises(pcb_data.PcbDataMissingError, match=r"python -m lit_card_tray.pcb.build driver_board"):
        pcb_data.driver_components(tmp_path)
    with pytest.raises(pcb_data.PcbDataMissingError, match=r"python -m lit_card_tray.pcb.build led_board"):
        pcb_data.stl_path(pcb_data.LED_BOARD, tmp_path)


def test_interference_tolerance_is_per_pair() -> None:
    """A pair with its own tolerance fails only above it."""
    touching = mech_models.Interference(first_label="a", second_label="b", volume_mm3=_TOUCHING_OVERLAP, tolerance_mm3=_TOUCHING_TOLERANCE)
    real = mech_models.Interference(first_label="a", second_label="b", volume_mm3=_TOUCHING_OVERLAP)
    report = mech_models.FitReport(checks=[], interferences=[touching, real], measurements=[], meshes=[])
    assert len(report.failures) == 1 and "overlap 0.0100" in report.failures[0]


def test_interference_with_an_expected_volume() -> None:
    """A pair that is meant to overlap passes at its expected volume and fails at any other."""
    as_expected = mech_models.Interference(first_label="a", second_label="b", volume_mm3=_EXPECTED_OVERLAP, expected_mm3=_EXPECTED_OVERLAP)
    missing = mech_models.Interference(first_label="a", second_label="b", volume_mm3=0.0, expected_mm3=_EXPECTED_OVERLAP)
    excess = mech_models.Interference(first_label="a", second_label="b", volume_mm3=2 * _EXPECTED_OVERLAP, expected_mm3=_EXPECTED_OVERLAP)
    report = mech_models.FitReport(checks=[], interferences=[as_expected, missing, excess], measurements=[], meshes=[])
    assert len(report.failures) == 2
    text = fit_report.format_report(report)
    assert "[PASS] a vs b: 2.204000 mm^3 (expected 2.204)" in text
    assert text.count("[FAIL]") == 2


###### The full export and the fit report ######


@pytest.fixture(scope="module")
def exported() -> Exported:
    """Export everything (reusing the mesh cache), reload the STL files and run every fit check once.

    Skipped in a fresh clone, which has no board STL files, until the boards have been built."""
    try:
        for board in (pcb_data.LED_BOARD, pcb_data.DRIVER_BOARD):
            pcb_data.stl_path(board, paths.PCB_DIR)
    except pcb_data.PcbDataMissingError as error:
        pytest.skip(str(error))
    meshes = export.export_all()
    printed = fit_print.load_stls(paths.STL_DIR)
    boards = detailed.load(paths.PCB_DIR)
    report = fit_checks.run(meshes.assembly, printed, boards, paths.PCB_DIR)
    return Exported(items=meshes.assembly, printed=printed, boards=boards, report=report)


def _check(report: mech_models.FitReport, fragment: str) -> mech_models.CheckResult:
    """The one check whose name contains ``fragment``."""
    found = [check for check in report.checks if fragment in check.name]
    assert len(found) == 1, f"{len(found)} checks contain {fragment!r}"
    return found[0]


def _value(check: mech_models.CheckResult) -> float:
    """The measured number of a check: the first decimal number after 'smallest' if there is one, else the first."""
    text = check.detail
    if "smallest" in text:
        text = text.split("smallest", 1)[1]
    return float(_NUMBER.findall(text)[0])


def test_fit_report_has_no_failure(exported: Exported) -> None:
    """Every check, interference and expectation of the report passes."""
    assert exported.report.failures == []


def test_generated_report_has_no_fail_and_no_warn_line(exported: Exported, tmp_path: pathlib.Path) -> None:
    """The written report file has neither a [FAIL] nor a [WARN] line, and every heading of the groups is in it."""
    path = tmp_path / build.REPORT_NAME
    fit_checks.write_report(exported.report, path)
    text = path.read_text(encoding="utf-8")
    assert "[FAIL]" not in text and "[WARN]" not in text
    for heading in (
        fit_checks.HEADING_PRINTED,
        fit_checks.HEADING_JOINTS,
        fit_checks.HEADING_ENVELOPE,
        fit_checks.HEADING_CLOSED,
        fit_checks.HEADING_LED,
        fit_checks.HEADING_DRIVER,
        fit_checks.HEADING_PCB,
    ):
        assert heading in text
    assert "strap" not in text.lower()


def test_report_file_on_disk_is_the_report_of_the_build(exported: Exported) -> None:
    """mechanical/cad/fit_report.txt has the same check lines as the report just computed (the build writes it)."""
    on_disk = (_CAD_DIR / build.REPORT_NAME).read_text(encoding="utf-8")
    assert on_disk.replace("\r\n", "\n") == fit_report.format_report(exported.report)


def test_measured_values_fixed_by_the_specification(exported: Exported) -> None:
    """The distances the specification fixes are pinned to their measured values."""
    report = exported.report
    assert _value(_check(report, "leds: smallest distance to the tray above")) == pytest.approx(_PINNED_LED_TO_TRAY_ABOVE, abs=_FIT_TOLERANCE_MM)
    assert _value(_check(report, "resistors: smallest distance to the tray above")) == pytest.approx(
        _PINNED_RESISTOR_TO_TRAY_ABOVE, abs=_FIT_TOLERANCE_MM
    )
    assert _value(_check(report, "LED board A underside above the box floor")) == pytest.approx(constants.LED_BOARD_BOTTOM_Z)
    assert _value(_check(report, "LED board A screws: screw head to the box floor")) == pytest.approx(_PINNED_SCREW_HEAD_CLEARANCE, abs=_FIT_TOLERANCE_MM)
    assert _value(_check(report, "tray back body: area of the floor underside printed on support")) == pytest.approx(
        fit_plan.floor_area(models.PieceId.BACK), abs=fit_plan.AREA_TOLERANCE
    )
    assert _value(next(item for item in report.checks if item.name.startswith("tray front body: area standing on the bed"))) == pytest.approx(
        fit_plan.standing_area(models.PieceId.FRONT), abs=fit_plan.AREA_TOLERANCE
    )
    assert _value(_check(report, "lid clearance over a pile of ten cards (smallest)")) == pytest.approx(_PINNED_PILE_LID_CLEARANCE, abs=_FIT_TOLERANCE_MM)
    assert _value(_check(report, "J4 pads: each lies inside the wire window")) == pytest.approx(_PINNED_J4_SIDE_MARGIN, abs=_FIT_TOLERANCE_MM)
    assert _value(_check(report, "J4 pads: each lies below the roof of the wire window")) == pytest.approx(_PINNED_J4_TOP_MARGIN, abs=_FIT_TOLERANCE_MM)


def test_bridges_found_are_the_ones_the_design_contains(exported: Exported) -> None:
    """The support analysis finds the bridge heights the design is known to have, and nothing else."""
    notes = " ".join(exported.report.notes)
    for height in _EXPECTED_BRIDGE_HEIGHTS:
        assert f"print Z {height:.2f}" in notes
    bridge_checks = [
        check
        for check in exported.report.checks
        if check.heading == fit_checks.HEADING_PRINTED and "every horizontal bridge is one the design contains" in check.name
    ]
    assert len(bridge_checks) == _PRINT_OBJECTS and all(check.passed for check in bridge_checks)


def test_both_insertion_paths_are_checked(exported: Exported) -> None:
    """The straight-from-below checks of both LED boards and the straight-from-the-back check of the driver board exist."""
    names = [check.name for check in exported.report.checks]
    for board in ("A", "B"):
        assert f"LED board {board} can be put in and taken out straight from below" in names
    assert "driver board goes in straight from the back" in names


def test_total_mass_is_plausible(exported: Exported) -> None:
    """The two printed pieces together weigh a few hundred grams."""
    total = next(item for item in exported.report.meshes if item.name == "all printed pieces")
    assert _PLAUSIBLE_MASS_G[0] < total.mass_g < _PLAUSIBLE_MASS_G[1]
    assert len(exported.report.meshes) == _PRINTED_PIECES + 1


def test_printed_pieces_are_the_reloaded_stl_files(exported: Exported) -> None:
    """The checks run on the STL files as written: the two pieces are present and watertight."""
    assert set(exported.printed) == set(parts.printed_piece_names())
    assert all(mesh.is_watertight for mesh in exported.printed.values())


def test_detailed_boards_are_placed_in_the_row(exported: Exported) -> None:
    """The imported board meshes sit where the layout puts the boards; the pin tails of the chain connectors behind the driver
    board end inside the room that the layout keeps for the solder joints."""
    board_a = exported.boards.whole[parts.board_part_name(mech_models.PartKind.LED_BOARD, models.LedBoardId.A)]
    span = frames.led_board_x_span(models.LedBoardId.A)
    assert board_a.bounds[0][0] == pytest.approx(span.start, abs=_FIT_TOLERANCE_MM)
    assert board_a.bounds[1][0] == pytest.approx(span.end, abs=_FIT_TOLERANCE_MM)
    assert board_a.bounds[0][2] == pytest.approx(constants.LED_BOARD_BOTTOM_Z, abs=_FIT_TOLERANCE_MM)
    driver_board = exported.boards.whole[parts.PART_DRIVER_BOARD]
    back_face = frames.driver_face_x(models.BoardSide.BACK)
    assert back_face - _FIT_TOLERANCE_MM <= driver_board.bounds[1][0] <= back_face + constants.CHAIN_JOINT_LENGTH
    assert driver_board.bounds[0][0] < frames.driver_face_x(models.BoardSide.FRONT)


###### The checks are not vacuous ######


def _with_mesh(exported: Exported, name: str, mesh: trimesh.Trimesh) -> fit_assembly.Assembly:
    """An assembly in which the named part is replaced by ``mesh``."""
    items = [
        mesh_models.PartMesh(spec=item.spec, mesh=mesh) if item.name == name else item
        for item in exported.items
    ]
    return fit_assembly.Assembly(items)


def _failed(findings: mech_models.Findings) -> list[str]:
    return [check.name for check in findings.checks if not check.passed]


def _shifted(exported: Exported, name: str, offset: tuple[float, float, float]) -> fit_assembly.Assembly:
    mesh = next(item.mesh for item in exported.items if item.name == name).copy()
    mesh.apply_translation(offset)
    return _with_mesh(exported, name, mesh)


def _without(exported: Exported, name: str, removed: solids.Solid) -> fit_assembly.Assembly:
    """An assembly in which ``removed`` is cut out of the named part."""
    original = next(item.mesh for item in exported.items if item.name == name)
    return _with_mesh(exported, name, solids.to_mesh(solids.difference(solids.from_mesh(original), removed)))


def test_the_real_insertion_paths_are_free(exported: Exported) -> None:
    """On the real export no board's sweep touches the tray."""
    assembly = exported.assembly
    for board in parts.boards():
        assert _failed(fit_led_boards.insertion_path(assembly, board)) == []
    assert _failed(fit_driver.insertion_path(assembly)) == []


def test_a_bar_under_an_led_board_blocks_its_insertion(exported: Exported) -> None:
    """A thin bar on the box floor under board A, inside its outline, fails the straight-from-below check and is named."""
    assembly = exported.assembly
    extent = assembly.part_bounds(parts.board_part_name(mech_models.PartKind.LED_BOARD, models.LedBoardId.A))
    bar = solids.block(
        (extent.low[0] + _BOX_SIZE, extent.low[0] + 2 * _BOX_SIZE),
        (-_BOX_SIZE, _BOX_SIZE),
        (assembly.box_floor_top(), assembly.box_floor_top() + _BAR_THICKNESS + _BOX_SIZE),
    )
    swept = fit_led_boards.swept_volume(assembly, models.LedBoardId.A)
    result = fit_sweeps.sweep_check("board A from below", swept, {"the rails": assembly.rails(), "a bar": bar})
    assert _failed(result) == ["board A from below"]
    assert "a bar" in result.checks[0].detail and "the rails" not in result.checks[0].detail


def test_a_bar_behind_the_driver_board_blocks_its_insertion(exported: Exported) -> None:
    """A bar behind the component face, across the board's outline, fails the straight-from-the-back check."""
    assembly = exported.assembly
    swept = fit_driver.swept_volume(assembly)
    bar = solids.block(
        (constants.TRAY_START_X, constants.TRAY_START_X + _BAR_THICKNESS),
        (-_BOX_SIZE, _BOX_SIZE),
        (constants.DRIVER_BOARD_BOTTOM_Z + _BOX_SIZE, constants.DRIVER_BOARD_BOTTOM_Z + 2 * _BOX_SIZE),
    )
    result = fit_sweeps.sweep_check("driver from the back", swept, {"the tray body": assembly.whole_body(), "a bar": bar})
    assert _failed(result) == ["driver from the back"]


def test_an_led_board_moved_by_a_millimetre_fails(exported: Exported) -> None:
    """Board A moved by one millimetre across the row no longer has the gaps to the rails that the layout gives."""
    name = parts.board_part_name(mech_models.PartKind.LED_BOARD, models.LedBoardId.A)
    moved = _shifted(exported, name, (0.0, _SHIFT, 0.0))
    assert any("gap to the rails" in failed for failed in _failed(fit_led_boards.measure(moved)))


def test_a_screw_moved_off_its_hole_fails(exported: Exported) -> None:
    """The screws of board A moved by half a millimetre are no longer at their holes."""
    name = parts.board_part_name(mech_models.PartKind.SCREW, models.LedBoardId.A)
    moved = _shifted(exported, name, (0.0, _SCREW_SHIFT, 0.0))
    assert any("screws" in failed for failed in _failed(fit_led_boards.measure(moved)))


def test_a_lug_removed_fails(exported: Exported) -> None:
    """With one lug cut away the board no longer rests on four lugs."""
    lug = compartment.lugs()[0].block
    cut = solids.block(
        (lug.x_span.start, lug.x_span.end), (lug.y_span.start, lug.y_span.end), (lug.z_span.start, lug.z_span.end)
    )
    broken = _without(exported, parts.tray_part_name(models.PieceId.BACK), cut)
    failed = _failed(fit_driver.measure(broken, paths.PCB_DIR))
    assert any("each of the four lugs touches" in name for name in failed)


def test_a_filled_rail_joint_is_found(exported: Exported) -> None:
    """With the cut in the +Y side rail filled across the joint gap, the gap measured in the rails fails although the floor
    still has it."""
    assert _failures(fit_joint.measure(exported.assembly), "in the two side rails") == []
    outer = floor.half_width()
    filler = solids.block(
        (joints.split_x() - constants.JOINT_GAP - _OFFSET, joints.split_x() + _OFFSET),
        (outer - joints.key_shoulder_width(), outer),
        (rim.rim_z_span().start, rim.rim_z_span().end),
    )
    broken = _with_added(exported, _BACK_BODY, filler)
    findings = fit_joint.measure(broken)
    assert _failures(findings, "in the two side rails") != []


def test_a_body_piece_moved_along_x_fails_the_joint(exported: Exported) -> None:
    """The front body moved 0.05 mm toward the back no longer has the joint gap."""
    moved = _shifted(exported, parts.tray_part_name(models.PieceId.FRONT), (-_SMALL_SHIFT, 0.0, 0.0))
    assert _failures(fit_joint.measure(moved), "body pieces: gap along X on the cut") != []


def _bridge(width: float, gap: float) -> trimesh.Trimesh:
    """A slab ``width`` wide on two pillars ``gap`` apart."""
    left = solids.block((0.0, _PILLAR_WIDTH), (0.0, width), (0.0, _PILLAR_HEIGHT))
    right = solids.block((_PILLAR_WIDTH + gap, 2 * _PILLAR_WIDTH + gap), (0.0, width), (0.0, _PILLAR_HEIGHT))
    slab = solids.block((0.0, 2 * _PILLAR_WIDTH + gap), (0.0, width), (_PILLAR_HEIGHT, _PILLAR_HEIGHT + _SLAB_HEIGHT))
    return solids.to_mesh(solids.union([left, right, slab]))


@pytest.mark.parametrize("width", [_BRIDGE_WIDTH, constants.COMPARTMENT_WALL_THICKNESS])
def test_a_long_bridge_is_found_by_the_overhang_check(width: float) -> None:
    """A slab on two pillars 20 mm apart is a bridge of that span, narrow or wide, and fails the 12 mm limit; a short one
    passes."""
    long = fit_overhang.analyse("synthetic", _bridge(width, _BRIDGE_GAP))
    short = fit_overhang.analyse("synthetic", _bridge(width, _PILLAR_WIDTH))
    assert any(not check.passed and "widest unsupported span" in check.name for check in long.checks)
    assert all(check.passed for check in short.checks if "widest unsupported span" in check.name)


def test_a_floating_slab_is_found_by_the_overhang_check() -> None:
    """A slab with nothing under any of its edges has no anchored edge: it is not a bridge of any span."""
    slab = solids.to_mesh(solids.block((0.0, _BIG), (0.0, _BIG), (_PILLAR_HEIGHT, _PILLAR_HEIGHT + _SLAB_HEIGHT)))
    findings = fit_overhang.analyse("synthetic", slab)
    assert any(not check.passed and "widest unsupported span" in check.name for check in findings.checks)
    assert any(not check.passed and "is anchored" in check.name for check in findings.checks)


def test_the_spans_of_the_real_bridges_are_the_layouts(exported: Exported) -> None:
    """Twice the largest distance to an anchored edge gives, on the back piece, the length of the window top, of the relief
    tops and of the hollow roof, and the width of the cavity ceilings and insert hole ends."""
    patches = fit_overhang.patches(fit_print.mesh_of(fit_print.print_objects(exported.printed)[models.PieceId.BACK]))

    def span_at(height: float) -> float:
        return max(patch.span for patch in patches if patch.horizontal and abs(patch.height - height) < _SPAN_TOLERANCE)

    window = compartment.wire_window()
    assert span_at(window.z_span.end) == pytest.approx(window.y_span.length, abs=_SPAN_TOLERANCE)
    relief = compartment.solder_reliefs()[0]
    assert span_at(relief.z_span.end) == pytest.approx(relief.y_span.length, abs=_SPAN_TOLERANCE)
    assert span_at(compartment.hollow_roof_z()) == pytest.approx(compartment.hollow_roof_length(), abs=_SPAN_TOLERANCE)
    cavity = floor.cavities()[0].x_span
    top = profile.cavity_top_z()
    widest_strip = max(profile.plane_x(0, 0.0, top) - cavity.start, cavity.end - profile.plane_x(0, profile.ledge_edge_v(), top))
    assert span_at(top) == pytest.approx(2 * widest_strip, abs=_SPAN_TOLERANCE)
    hole = floor.led_insert_holes()[0]
    assert span_at(hole.z_span.end) == pytest.approx(constants.INSERT_HOLE_DIAMETER_VERTICAL, abs=_SPAN_TOLERANCE)


def test_the_window_top_is_printed_on_support_and_named_in_the_findings(exported: Exported) -> None:
    """The back piece has two faces on support (floor underside and window top), the front piece one; the window top is
    explained in the findings with its length and width."""
    findings = [
        fit_overhang.analyse(f"piece {piece.value}", fit_print.mesh_of(body), piece)
        for piece, body in fit_print.print_objects(exported.printed).items()
    ]
    notes = {piece: " ".join(finding.notes) for piece, finding in zip(fit_print.print_objects(exported.printed), findings, strict=True)}
    assert "wire window top" in notes[models.PieceId.BACK] and "wire window top" not in notes[models.PieceId.FRONT]
    assert all("nothing else needs support" in text for text in notes.values())


@pytest.mark.parametrize(("width", "height"), _FLOATING_SLABS)
def test_a_slab_floating_in_the_hollow_is_found(exported: Exported, width: float, height: float) -> None:
    """A slab floating in the hollow at the height of a relief top, a cavity roof or a hole top is not a bridge the
    design contains, whatever its width, and it is not anchored."""
    body = fit_print.print_objects(exported.printed)[models.PieceId.BACK]
    slab = solids.block(
        (_FLOATING_SLAB_X, _FLOATING_SLAB_X + width), (-_FLOATING_SLAB_LENGTH / 2, _FLOATING_SLAB_LENGTH / 2), (height, height + 1.0)
    )
    failed = _failed(fit_overhang.analyse("piece", fit_print.mesh_of(solids.union([body, slab])), models.PieceId.BACK))
    assert any("every horizontal bridge is one the design contains" in name for name in failed)
    assert any("is anchored" in name for name in failed)


def test_a_missing_cavity_ceiling_is_found(exported: Exported) -> None:
    """With one cavity of the back piece filled there is one cavity ceiling too few."""
    cavity = next(item for item in floor.cavities() if joints.body_piece_at_underside(item.x_span.center) == models.PieceId.BACK)
    filler = solids.block(
        (cavity.x_span.start, cavity.x_span.end), (cavity.y_span.start, cavity.y_span.end), (constants.BODY_BOTTOM_Z, profile.cavity_top_z())
    )
    body = fit_print.print_objects(exported.printed)[models.PieceId.BACK]
    failed = _failed(fit_overhang.analyse("piece", fit_print.mesh_of(solids.union([body, filler])), models.PieceId.BACK))
    assert any("every horizontal bridge is one the design contains" in name for name in failed)


def test_a_floating_wedge_is_not_a_sloped_overhang_at_a_round_hole(exported: Exported) -> None:
    """A slab tilted 30 degrees, floating in the hollow and touching nothing, is a sloped overhang away from the round holes
    and fails."""
    body = fit_print.print_objects(exported.printed)[models.PieceId.BACK]
    wedge = solids.block(*_WEDGE_BLOCK).rotate((0.0, _WEDGE_ANGLE, 0.0)).translate(_WEDGE_POSITION)
    assert solids.overlap_volume(body, wedge) == 0.0 and solids.min_gap(body, wedge) > 0.0
    failed = _failed(fit_overhang.analyse("piece", fit_print.mesh_of(solids.union([body, wedge])), models.PieceId.BACK))
    assert any("sloped overhangs are only the tops of the round horizontal holes" in name for name in failed)


def _column_failures(exported: Exported, added: solids.Solid, fragment: str) -> list[str]:
    """Names of the back piece's support checks containing ``fragment`` that fail with ``added`` joined to the piece."""
    body = fit_print.print_objects(exported.printed)[models.PieceId.BACK]
    mesh = fit_print.mesh_of(solids.union([body, added]))
    return [name for name in _failed(fit_overhang.analyse("piece", mesh, models.PieceId.BACK)) if fragment in name]


def test_a_wall_under_the_window_top_closes_the_space_for_its_support(exported: Exported) -> None:
    """A block standing on the bed under the window top (a rail without its wire gap) leaves no room for the support."""
    window = compartment.wire_window()
    wall = solids.block(
        (window.x_span.start, window.x_span.end), (-_POST_HALF_WIDTH, _POST_HALF_WIDTH), (0.0, window.z_span.end - _BED_BLOCK_HEIGHT)
    )
    assert _column_failures(exported, wall, "the space under the wire window top is open down to the bed") != []


def test_a_block_under_the_floor_closes_the_space_for_its_support(exported: Exported) -> None:
    """A block on the bed under the floor that does not touch it still stands in the column of the support."""
    block = solids.block(_FLOOR_POST[0], _FLOOR_POST[1], (0.0, _BED_BLOCK_HEIGHT))
    assert _column_failures(exported, block, "the space under the floor underside is open down to the bed") != []


def test_a_window_top_that_is_split_or_narrower_is_found(exported: Exported) -> None:
    """A slit cut up through the window top, across its width, splits the top into two patches; a block filling the side of
    the window under it makes the top narrower. The first fails the patch line, the second the area line."""
    window = compartment.wire_window()
    x_range = (window.x_span.start - _SLIT_MARGIN, window.x_span.end + _SLIT_MARGIN)
    body = fit_print.print_objects(exported.printed)[models.PieceId.BACK]
    slit = solids.block(x_range, (-_POST_HALF_WIDTH, _POST_HALF_WIDTH), (window.z_span.end, window.z_span.end + _BED_BLOCK_HEIGHT))
    split = fit_print.mesh_of(solids.difference(body, slit))
    failed = _failed(fit_overhang.analyse("piece", split, models.PieceId.BACK))
    assert any("the wire window top is one connected patch at its place" in name for name in failed)
    side = solids.block(x_range, (window.y_span.end - _SIDE_FILL, window.y_span.end), (0.0, window.z_span.end))
    assert _column_failures(exported, side, "area of the wire window top printed on support") != []


def test_a_filled_round_hole_leaves_its_top_missing(exported: Exported) -> None:
    """With one round driver screw hole filled there is a hole without a sloped top."""
    hole = compartment.driver_screw_holes()[0]
    filler = solids.block(
        (hole.x_span.start - _FILL_MARGIN, hole.x_span.end + _FILL_MARGIN),
        (hole.y_span.start - hole.radius, hole.y_span.start + hole.radius),
        (hole.z_span.start - hole.radius, hole.z_span.start + hole.radius),
    )
    pieces = [piece for piece in models.PieceId if hole in fit_overhang.driver_hole_tops(piece)]
    body = fit_print.print_objects(exported.printed)[pieces[0]]
    failed = _failed(fit_overhang.analyse("piece", fit_print.mesh_of(solids.union([body, filler])), pieces[0]))
    assert any("sloped overhangs are only the tops of the round horizontal holes" in name for name in failed)


def test_a_slot_through_the_floor_splits_the_floor_underside(exported: Exported) -> None:
    """A slot across the floor and both rails makes the underside two patches: it is no longer one connected patch."""
    body = fit_print.print_objects(exported.printed)[models.PieceId.BACK]
    slotted = fit_print.mesh_of(solids.difference(body, solids.block(*_FLOOR_SLOT)))
    failed = _failed(fit_overhang.analyse("piece", slotted, models.PieceId.BACK))
    assert any("the floor underside is one connected patch" in name for name in failed)


def test_a_mirrored_led_placement_is_found(exported: Exported) -> None:
    """If the resistors lay on the -y side of their LEDs (a placement file mirrored in y), the site check fails."""
    del exported
    led = pcb_data.load_placement(pcb_data.LED_BOARD, paths.PCB_DIR)
    assert _failed(fit_pcb.site_findings(led, models.LedBoardId.A)) == []
    mirrored = led.model_copy(
        update={"parts": [part.model_copy(update={"y": led.board_width - part.y}) for part in led.parts]}
    )
    assert _failed(fit_pcb.site_findings(mirrored, models.LedBoardId.A)) != []


def test_plastic_wall_around_an_insert_hole_is_the_layouts(exported: Exported) -> None:
    """The measured wall round an LED insert hole is the thinner of the web to the cavity beside it and, near the top of
    the hole, which reaches above the seat ramp beside it, the plastic from the hole toward the back to the sloped seat
    plane at the highest height that is measured."""
    hole = fasteners.led_board_fasteners()[0].hole
    station = int((hole.x_span.start - constants.FIRST_SLOT_CENTER_X) // constants.SLOT_PITCH)
    height = hole.z_span.start + max(fit_screws._WALL_FRACTIONS) * hole.z_span.length  # pyright: ignore[reportPrivateUsage]
    ledge = profile.seat_point(station, profile.ledge_edge_v())
    ramp_x = ledge.x + (height - ledge.z) / profile.lean_tan()
    measured = _value(_check(exported.report, "LED board A screws: plastic wall around the insert hole"))
    rib = next(span for span in floor.ribs() if span.start < hole.x_span.start < span.end)
    web = min(hole.x_span.start - rib.start, rib.end - hole.x_span.start) - hole.radius
    assert measured == pytest.approx(min(web, hole.x_span.start - hole.radius - ramp_x), abs=_FIT_TOLERANCE_MM * 2)


def test_search_limit_becomes_a_failed_check() -> None:
    """A distance search that reaches its limit is reported as a failed check, not as an exception."""
    def broken() -> mech_models.Findings:
        raise solids.SearchLimitError("too far")

    result = fit_checks._guarded("group", broken)  # pyright: ignore[reportPrivateUsage]
    assert _failed(result) and "too far" in result.checks[0].detail


def test_findings_merge_and_take_a_heading() -> None:
    """Findings add up in order and ``under`` sets the heading of every check."""
    first = mech_models.Findings(checks=[fit_results.check("a", True, "x")], notes=["n1"])
    second = mech_models.Findings(checks=[fit_results.check("b", False, "y")], notes=["n2"])
    merged = (first + second).under("heading")
    assert [check.name for check in merged.checks] == ["a", "b"]
    assert {check.heading for check in merged.checks} == {"heading"}
    assert merged.notes == ["n1", "n2"]


###### Checks that can fail: altered copies of the meshes or of the input ######

_COMPARTMENT_WALL_HOLE: tuple[tuple[float, float], tuple[float, float]] = ((10.25, 11.25), (-3.0, 3.0))
"""X and Y of a 1 x 6 mm hole through the deck above the compartment wall."""
_SIDE_WALL_HOLE: tuple[tuple[float, float], tuple[float, float]] = ((1.0, 3.0), (32.0, 33.4))
"""X and Y of a 2 x 1.4 mm hole through a side-wall top above a connector notch."""
_HOLLOW_SLOT: tuple[tuple[float, float], tuple[float, float]] = ((14.1, 14.9), (-25.0, 25.0))
"""X and Y of a 0.8 x 50 mm slot through the deck over the hollow."""
_DECK_THICKNESS: float = 12.0
"""Depth below the wall top over which the cuts in the deck go."""
_DEPTH_ABOVE: float = 1.0
_LID_DROP: float = 3.0
_WINDOW_SHIFT: float = 2.0
_DRIVER_BOARD_SHIFT: float = 1.0
_LUG_PART_SIZE: float = 6.0
_ACCESS_BLOCK: float = 1.0
_STRIP_HEIGHT: float = 0.8
_SECTION_FRAGMENT: str = "against the layout's plan"
_KEY_CUT_SIDE: float = 40.0
"""Half the width, along Y, of the half space that removes the keys of the back body."""
_KEY_CUT_BELOW: float = 5.0
_IMPORTED_SHIFT: float = 2.0
_CONNECTOR_COMPARISON_SHIFT: float = 0.5
_CONNECTOR_LOST_SHIFT: float = 1.0
"""Shift toward +Y that takes the pin header body (0.39 mm past the board edge) out of the part of the mesh that is read."""


def _with_added(exported: Exported, name: str, added: solids.Solid) -> fit_assembly.Assembly:
    """An assembly in which ``added`` is joined to the named part."""
    original = next(item.mesh for item in exported.items if item.name == name)
    return _with_mesh(exported, name, solids.to_mesh(solids.union([solids.from_mesh(original), added])))


def _failures(findings: mech_models.Findings, fragment: str) -> list[str]:
    return [name for name in _failed(findings) if fragment in name]


_BACK_BODY: str = parts.tray_part_name(models.PieceId.BACK)


@pytest.mark.parametrize(
    ("hole", "fragment"),
    [
        (_COMPARTMENT_WALL_HOLE, f"{_SECTION_FRAGMENT} (whole tray less card bin, grooves and joint gap): missing area"),
        (_SIDE_WALL_HOLE, f"{_SECTION_FRAGMENT} (whole tray less card bin, grooves and joint gap): missing area"),
        (_HOLLOW_SLOT, f"{_SECTION_FRAGMENT} (whole tray less card bin, grooves and joint gap): missing area"),
    ],
)
def test_a_small_opening_in_the_top_is_found(
    exported: Exported, hole: tuple[tuple[float, float], tuple[float, float]], fragment: str
) -> None:
    """Three openings that the 1 mm grid of rays could miss are found by the sections just below the wall top."""
    assert _failures(fit_closed.measure(exported.assembly), _SECTION_FRAGMENT) == []
    cut = solids.block(hole[0], hole[1], (constants.WALL_TOP_Z - _DECK_THICKNESS, constants.WALL_TOP_Z + _DEPTH_ABOVE))
    broken = _without(exported, _BACK_BODY, cut)
    assert _failures(fit_closed.measure(broken), fragment) != []


def test_a_filled_connector_notch_is_not_open(exported: Exported) -> None:
    """With the first two millimetres of one connector notch filled, the ray from the back finds a wall and the notch is no
    longer open through the side wall."""
    notch = compartment.connector_notches()[0]
    filler = solids.block(
        (notch.x_span.start, notch.x_span.start + _BOX_SIZE),
        (notch.y_span.start, notch.y_span.end),
        (notch.z_span.start, notch.z_span.end),
    )
    assert _failed(fit_notches.measure(exported.assembly)) == []
    findings = fit_notches.measure(_with_added(exported, _BACK_BODY, filler))
    assert _failures(findings, "connector notches: open to the back") != []
    assert _failures(findings, "connector notches: open through the side wall") != []


def test_a_lowered_notch_roof_is_found(exported: Exported) -> None:
    """With both notch roofs lowered by a millimetre at their end, the measured roof differs from the layout's line."""
    notches = compartment.connector_notches()
    fillers = [
        solids.block(
            (notch.x_span.start, notch.x_span.end),
            (notch.y_span.start, notch.y_span.end),
            (constants.CHAIN_NOTCH_TOP_Z - _OFFSET, notch.z_span.end),
        )
        for notch in notches
    ]
    broken = _with_added(exported, _BACK_BODY, solids.union(fillers))
    assert _failures(fit_notches.measure(broken), "connector notches: roof against the layout's line") != []


def test_a_closed_solder_relief_is_found(exported: Exported) -> None:
    """A block in the relief window behind the socket row closes the window; a relief with a lowered top is found too."""
    relief = compartment.solder_reliefs()[0]
    middle = relief.z_span.center
    block = solids.block(
        (relief.x_span.start, relief.x_span.end),
        (relief.y_span.start, relief.y_span.end),
        (middle - _OFFSET, middle + _OFFSET),
    )
    findings = fit_notches.measure(_with_added(exported, _BACK_BODY, block))
    assert _failures(findings, "solder reliefs inside the width of the hollow") != []
    top = solids.block(
        (relief.x_span.start, relief.x_span.end),
        (relief.y_span.start, relief.y_span.end),
        (relief.z_span.end - _OFFSET, relief.z_span.end),
    )
    assert _failures(fit_notches.measure(_with_added(exported, _BACK_BODY, top)), "solder reliefs: top Z") != []


def test_wires_and_openings_pass_on_the_real_export(exported: Exported) -> None:
    """The wire, window and rail gap checks have no failure on the real export."""
    assert _failed(fit_wiring.measure(exported.assembly, paths.PCB_DIR)) == []


def test_the_supports_are_classified_on_the_real_pieces(exported: Exported) -> None:
    """On both printed pieces the floor underside is the only face on support and everything else is an expected bridge."""
    for piece, body in fit_print.print_objects(exported.printed).items():
        assert _failed(fit_overhang.analyse(f"piece {piece.value}", fit_print.mesh_of(body), piece)) == []


def test_an_extra_unsupported_bridge_is_found(exported: Exported) -> None:
    """A 5 mm wide slab at Z 22 under no wall is a horizontal bridge the design does not contain."""
    body = fit_print.print_objects(exported.printed)[models.PieceId.BACK]
    slab = solids.block(*_OVERHANG)
    mesh = fit_print.mesh_of(solids.union([body, slab]))
    failed = _failed(fit_overhang.analyse("piece", mesh, models.PieceId.BACK))
    assert any("every horizontal bridge is one the design contains" in name for name in failed)
    assert not any("nothing else needs support" in note for note in fit_overhang.analyse("piece", mesh, models.PieceId.BACK).notes)


def test_a_floor_area_that_differs_from_the_layouts_is_found(exported: Exported) -> None:
    """A hole cut through the floor changes the area printed on support, and a piece of rail cut away changes the area
    standing on the bed; each fails its own line."""
    body = fit_print.print_objects(exported.printed)[models.PieceId.BACK]
    holed = fit_print.mesh_of(solids.difference(body, solids.block(*_FLOOR_HOLE)))
    failed = _failed(fit_overhang.analyse("piece", holed, models.PieceId.BACK))
    assert any("area of the floor underside printed on support" in name for name in failed)
    shorter = fit_print.mesh_of(solids.difference(body, solids.block(*_RAIL_CUT)))
    failed = _failed(fit_overhang.analyse("piece", shorter, models.PieceId.BACK))
    assert any("area standing on the bed" in name for name in failed)


def test_a_notch_clearance_that_differs_from_the_layouts_is_found(exported: Exported) -> None:
    """The socket moved 0.2 mm toward the end of the notch no longer has the clearance the layout gives."""
    assert _failed(fit_chain.measure_board(exported.assembly)) == []
    moved = _shifted(exported, parts.PART_CHAIN_SOCKET, (_NOTCH_END_SHIFT, 0.0, 0.0))
    failed = _failed(fit_chain.measure_board(moved))
    assert any("clearance from the front face of the body to the end of the notch" in name for name in failed)


def test_a_solder_joint_near_the_tray_is_found(exported: Exported) -> None:
    """A block 0.1 mm from the first solder joint leaves less than the 0.4 mm that the joints need."""
    rod = solids.bounds(exported.assembly.pieces_of(parts.PART_CHAIN_JOINTS)[0])
    block = solids.block(
        (rod.low[0], rod.high[0]), (rod.high[1] + _SMALL_SHIFT, rod.high[1] + _OFFSET), (rod.low[2], rod.high[2])
    )
    failed = _failed(fit_chain.measure_board(_with_added(exported, _BACK_BODY, block)))
    assert any("solder joints: distance of each to the tray" in name for name in failed)


def test_a_bar_in_the_path_of_the_pin_header_blocks_the_insertion(exported: Exported) -> None:
    """A bar outside the side wall, behind the pins of the header and in line with them, stops the board going in from
    the back."""
    assert _failed(fit_driver.insertion_path(exported.assembly)) == []
    bar = solids.block(*_BAR_BEHIND_HEADER)
    broken = _with_added(exported, _BACK_BODY, bar)
    assert _failed(fit_driver.insertion_path(broken)) == ["driver board goes in straight from the back"]


@pytest.mark.parametrize(
    ("shift", "fragment"),
    [
        ((0.0, _PIN_SHIFT, 0.0), "pins inside the socket (smallest engagement)"),
        ((0.0, _PIN_SHIFT, 0.0), "length of each pin inside the socket block"),
        ((0.0, 0.0, _AXIS_SHIFT), "each header pin is on the axis of a socket contact"),
        ((_AXIS_SHIFT, 0.0, 0.0), "pins to the tray of the row whose socket they enter"),
        ((0.0, -_HEADER_INTO_TRAY_SHIFT, 0.0), "gap between the body face of the pin header and the entry face of the socket"),
        ((0.0, -_HEADER_INTO_TRAY_SHIFT, 0.0), "trays touching: the bodies of the two connectors do not touch"),
    ],
)
def test_a_moved_pin_header_is_found_in_the_chain_of_rows(
    exported: Exported, shift: tuple[float, float, float], fragment: str
) -> None:
    """The pin header moved by a fraction of a millimetre or two breaks the way it meets the socket of the next row."""
    assert _failed(fit_chain.measure_rows(exported.assembly)) == []
    moved = _shifted(exported, parts.PART_CHAIN_HEADER, shift)
    assert _failures(fit_chain.measure_rows(moved), fragment) != []


def test_the_engagement_with_all_the_side_slack_in_one_gap_is_reported(exported: Exported) -> None:
    """The pins stay in the socket when the whole spare width of the box opens in one gap, and the value is the layout's."""
    slack = constants.BOX_INNER_WIDTH - constants.ROW_COUNT * constants.TRAY_WIDTH
    measurement = next(item for item in fit_chain.measure_rows(exported.assembly).measurements if "side slack" in item.name)
    assert measurement.value_mm == pytest.approx(driver.chain_engagement(slack), abs=_FIT_TOLERANCE_MM * 2)
    assert all(check.name != measurement.name for check in fit_chain.measure_rows(exported.assembly).checks)


def _cut_first_pin(exported: Exported) -> fit_assembly.Assembly:
    """The pin header with its first pin cut off at the body face."""
    pin = driver.chain_header_pins()[0]
    body = driver.chain_body(models.ChainConnectorKind.HEADER)
    cut = solids.block(
        (pin.x_span.start - _PIN_CUT_MARGIN, pin.x_span.end + _PIN_CUT_MARGIN),
        (-_BIG, body.y_span.start + _SMALL_SHIFT),
        (pin.z_span.start - _SMALL_SHIFT, pin.z_span.end + _SMALL_SHIFT),
    )
    return _without(exported, parts.PART_CHAIN_HEADER, cut)


def _rod_block(exported: Exported, margin: float, shorten: float = 0.0) -> solids.Solid:
    """A block round the first solder joint rod, or round its far end of length ``shorten``."""
    rod = solids.bounds(exported.assembly.pieces_of(parts.PART_CHAIN_JOINTS)[0])
    start = rod.high[0] - shorten if shorten else rod.low[0] - margin
    return solids.block(
        (start, rod.high[0] + margin), (rod.low[1] - margin, rod.high[1] + margin), (rod.low[2] - margin, rod.high[2] + margin)
    )


def test_a_missing_header_pin_is_found(exported: Exported) -> None:
    """With one pin cut off, the board checks find five pins, and the rows checks name the missing pin."""
    broken = _cut_first_pin(exported)
    assert _failures(fit_chain.measure_board(broken), "pin header: six pins beyond the body") != []
    assert _failures(fit_chain.measure_rows(broken), "pins of the header are there") != []


@pytest.mark.parametrize(
    "offset", [(_SMALL_SHIFT * 2, 0.0, 0.0), (0.0, _SMALL_SHIFT * 2, 0.0), (0.0, 0.0, _SMALL_SHIFT * 2)]
)
def test_a_connector_off_its_layout_box_is_found(exported: Exported, offset: tuple[float, float, float]) -> None:
    """The socket moved 0.1 mm along any one axis differs from the layout's box."""
    moved = _shifted(exported, parts.PART_CHAIN_SOCKET, offset)
    assert _failures(fit_chain.measure_board(moved), "against the layout's boxes") != []


def test_pins_that_reach_too_far_or_too_little_beyond_the_side_face_are_found(exported: Exported) -> None:
    """The pin header moved 0.3 mm in Y changes how far the pins stand out and how far the body face is inside the tray."""
    moved = _shifted(exported, parts.PART_CHAIN_HEADER, (0.0, -_NOTCH_FILL, 0.0))
    findings = fit_chain.measure_board(moved)
    assert _failures(findings, "pins reach beyond the side face of the tray") != []
    assert _failures(findings, "its body face is inside the side face of the tray") != []
    shifted_socket = _shifted(exported, parts.PART_CHAIN_SOCKET, (0.0, _NOTCH_FILL, 0.0))
    assert _failures(fit_chain.measure_board(shifted_socket), "socket: its entry face stands out of the side face of the tray") != []


@pytest.mark.parametrize(
    "fragment",
    [
        "clearance below the body to the notch bottom",
        "clearance above the front end of the body to the roof",
        "vertical distance from the top of the body to the roof at the end of the notch",
    ],
)
def test_a_socket_off_its_height_in_the_notch_is_found(exported: Exported, fragment: str) -> None:
    """The socket raised by 0.2 mm has other clearances below and above than the layout gives."""
    moved = _shifted(exported, parts.PART_CHAIN_SOCKET, (0.0, 0.0, _NOTCH_END_SHIFT))
    assert _failures(fit_chain.measure_board(moved), fragment) != []


def test_a_missing_and_a_short_solder_joint_are_found(exported: Exported) -> None:
    """One joint rod cut away leaves eleven; one rod cut short ends before the relief window's end."""
    missing = _without(exported, parts.PART_CHAIN_JOINTS, _rod_block(exported, _ROD_MARGIN))
    assert _failures(fit_chain.measure_board(missing), "solder joints: twelve rods") != []
    short = _without(exported, parts.PART_CHAIN_JOINTS, _rod_block(exported, _ROD_MARGIN, _ROD_SHORTENING))
    assert _failures(fit_chain.measure_board(short), "how far the far end of each reaches") != []


def test_a_screw_head_near_the_chain_connectors_is_found(exported: Exported) -> None:
    """The driver board screws moved sideways put a head against a chain connector."""
    assert _failures(fit_chain.measure_board(exported.assembly), "driver board screws: head to the chain connectors") == []
    moved = _shifted(exported, parts.PART_DRIVER_SCREWS, (0.0, _SCREW_TO_SOCKET_SHIFT, 0.0))
    assert _failures(fit_chain.measure_board(moved), "driver board screws: head to the chain connectors") != []


def test_a_longer_pin_reaches_the_closed_end_of_the_socket(exported: Exported) -> None:
    """A pin 3 mm longer than the others leaves less than the required room before the closed end of the socket."""
    pin = driver.chain_header_pins()[0]
    body = driver.chain_body(models.ChainConnectorKind.HEADER)
    tip = body.y_span.start - constants.CHAIN_HEADER_PIN_LENGTH
    extension = solids.block((pin.x_span.start, pin.x_span.end), (tip - _LONGER_PIN, tip + _SMALL_SHIFT), (pin.z_span.start, pin.z_span.end))
    findings = fit_chain.measure_rows(_with_added(exported, parts.PART_CHAIN_HEADER, extension))
    assert _failures(findings, "the pins do not reach the closed end of the socket") != []


def test_a_header_moved_toward_the_board_of_the_next_row_is_found(exported: Exported) -> None:
    """The pin header moved 1 mm along X puts its pins against the driver board of the row whose socket they enter."""
    moved = _shifted(exported, parts.PART_CHAIN_HEADER, (_OFFSET, 0.0, 0.0))
    assert _failures(fit_chain.measure_rows(moved), "pins to the driver board of that row") != []


@pytest.mark.parametrize(
    ("side", "fragment"),
    [
        (1.0, "body of the pin header to the tray of the row whose socket the pins enter"),
        (-1.0, "body of the socket to the tray of the row whose pins enter it"),
    ],
)
def test_a_tray_wall_that_stands_out_at_a_connector_is_found(exported: Exported, side: float, fragment: str) -> None:
    """A block on the outside of a side wall at the notch brings the neighbouring row's connector body too close."""
    face = side * constants.TRAY_WIDTH / 2
    ends = sorted((face, face + side * _NEIGHBOUR_WALL_BLOCK))
    block = solids.block(_NEIGHBOUR_WALL_X, (ends[0], ends[1]), _NEIGHBOUR_WALL_Z)
    findings = fit_chain.measure_rows(_with_added(exported, _BACK_BODY, block))
    assert _failures(findings, fragment) != []


def test_a_notch_with_a_raised_bottom_and_a_relief_with_a_raised_floor_are_found(exported: Exported) -> None:
    """A filler 0.3 mm thick on the bottom of one notch raises its flat bottom; one on the bottom of a relief raises the
    relief's bottom."""
    notch = compartment.connector_notches()[0]
    bottom = solids.block(
        (notch.x_span.start, notch.x_span.end), (notch.y_span.start, notch.y_span.end), (notch.z_span.start, notch.z_span.start + _NOTCH_FILL)
    )
    assert _failures(fit_notches.measure(_with_added(exported, _BACK_BODY, bottom)), "connector notches: flat bottom Z") != []
    relief = compartment.solder_reliefs()[0]
    base = solids.block(
        (relief.x_span.start, relief.x_span.end), (relief.y_span.start, relief.y_span.end), (relief.z_span.start, relief.z_span.start + _NOTCH_FILL)
    )
    assert _failures(fit_notches.measure(_with_added(exported, _BACK_BODY, base)), "solder reliefs: bottom Z") != []


def test_a_filled_relief_inside_the_hollow_is_found(exported: Exported) -> None:
    """In revision B both reliefs lie inside the width of the hollow and open into it, so there is no relief beside the
    hollow and that line passes with "no relief lies beside the hollow". A block filling a relief stops its rays inside the
    compartment wall instead of letting them run into the hollow, and fails the line for reliefs inside the hollow."""
    reliefs = compartment.solder_reliefs()
    assert all(abs(position) <= floor.inner_half_width() for relief in reliefs for position in (relief.y_span.start, relief.y_span.end))
    assert _failures(fit_notches.measure(exported.assembly), "solder reliefs beside the hollow") == []
    plug_relief = reliefs[0]
    plug = solids.block(
        (plug_relief.x_span.start, plug_relief.x_span.end),
        (plug_relief.y_span.start, plug_relief.y_span.end),
        (plug_relief.z_span.start, plug_relief.z_span.end),
    )
    assert _failures(fit_notches.measure(_with_added(exported, _BACK_BODY, plug)), "solder reliefs inside the width of the hollow") != []


def test_the_pocket_line_fails_when_rays_beside_the_hollow_run_free(exported: Exported, monkeypatch: pytest.MonkeyPatch) -> None:
    """No relief lies beside the hollow in revision B, so the pocket path is tested with a synthetic width of the hollow:
    with it narrower than the pin header relief, the rays in the outer strip of that relief count as beside the hollow, and
    since they run on into the real hollow instead of ending at the back face of the wall, the pocket line fails."""
    header_relief = min(compartment.solder_reliefs(), key=lambda relief: relief.y_span.center)
    narrow = abs(header_relief.y_span.center)
    monkeypatch.setattr(floor, "inner_half_width", lambda: narrow)
    assert _failures(fit_notches.measure(exported.assembly), "solder reliefs beside the hollow") != []


def test_a_missing_foot_changes_the_contact_area_on_the_box_floor(exported: Exported) -> None:
    """A piece of rail cut away leaves less standing area on the box floor than the layout has."""
    assert _failures(fit_led_boards.measure(exported.assembly), "contact area against the layout") == []
    broken = _without(exported, _BACK_BODY, solids.block(*_RAIL_CUT))
    assert _failures(fit_led_boards.measure(broken), "contact area against the layout") != []


def test_the_chain_pads_of_the_board_file_are_compared_with_the_layout(exported: Exported) -> None:
    """The pads of J1 and J2 match the layout; one moved by half a millimetre, two swapped nets, and a pad that is not a
    through-hole each fail."""
    del exported
    found = pcb_data.read_pads(pcb_data.DRIVER_BOARD, paths.PCB_DIR, pcb_data.DRIVER_CHAIN_REFERENCES)
    assert len(found) == 2 * constants.CHAIN_PIN_COUNT
    assert fit_pcb.chain_pads(found).passed
    moved = [found[0].model_copy(update={"center_y": found[0].center_y + _PAD_SHIFT}), *found[1:]]
    assert not fit_pcb.chain_pads(moved).passed
    swapped = list(found)
    third = next(index for index, pad in enumerate(found) if pad.reference == "J2" and pad.net == "SDA")
    fourth = next(index for index, pad in enumerate(found) if pad.reference == "J2" and pad.net == "SCL")
    swapped[third] = found[third].model_copy(update={"net": found[fourth].net})
    swapped[fourth] = found[fourth].model_copy(update={"net": found[third].net})
    assert not fit_pcb.chain_pads(swapped).passed
    surface = [found[0].model_copy(update={"kind": "smd", "drill": 0.0}), *found[1:]]
    assert not fit_pcb.chain_pads(surface).passed


def test_the_driver_components_leave_out_exactly_the_chain_connectors(exported: Exported, monkeypatch: pytest.MonkeyPatch) -> None:
    """The check passes on the real board file and fails when a component other than J1 and J2 is missing from the list."""
    assert fit_pcb.chain_components_left_out(paths.PCB_DIR).passed
    real = pcb_data.driver_components(paths.PCB_DIR)

    def without_one(pcb_dir: pathlib.Path) -> list[mech_models.DriverComponent]:
        del pcb_dir
        return real[1:]

    monkeypatch.setattr(pcb_data, "driver_components", without_one)
    assert not fit_pcb.chain_components_left_out(paths.PCB_DIR).passed
    del exported


def test_an_imported_driver_board_moved_sideways_fails_the_connector_comparison(exported: Exported) -> None:
    """The imported driver board moved 0.5 mm across the row has its connector models away from the layout's boxes (it is
    moved toward the pin header side: the header body, now close to the board edge, would leave the part of the mesh beyond
    the edge that the comparison reads if it moved the other way)."""
    mesh = exported.boards.whole[parts.PART_DRIVER_BOARD].copy()
    mesh.apply_translation((0.0, -_CONNECTOR_COMPARISON_SHIFT, 0.0))
    boards = exported.boards.model_copy(update={"whole": {**exported.boards.whole, parts.PART_DRIVER_BOARD: mesh}})
    findings = fit_pcb.measure(exported.assembly, boards, paths.PCB_DIR)
    assert _failures(findings, "the chain connector models against the layout's boxes") != []


def test_an_imported_driver_board_moved_far_toward_the_header_side_fails_instead_of_raising(exported: Exported) -> None:
    """Moved 1 mm toward +Y, the header body no longer reaches beyond the board edge (it did by 0.39 mm): the comparison has
    nothing to measure and reports a failed line instead of raising an error."""
    mesh = exported.boards.whole[parts.PART_DRIVER_BOARD].copy()
    mesh.apply_translation((0.0, _CONNECTOR_LOST_SHIFT, 0.0))
    boards = exported.boards.model_copy(update={"whole": {**exported.boards.whole, parts.PART_DRIVER_BOARD: mesh}})
    findings = fit_pcb.measure(exported.assembly, boards, paths.PCB_DIR)
    assert _failures(findings, "the chain connector models against the layout's boxes") != []


def test_the_keys_of_the_body_are_needed_for_the_check_to_pass(exported: Exported) -> None:
    """With the keys cut off the back piece the flat faces still touch, but the sideways move no longer meets a key."""
    divider = joints.split_x() - constants.JOINT_GAP
    lean = profile.lean_shift(constants.WALL_TOP_Z) - profile.lean_shift(constants.CARD_SEAT_Z)
    outline = manifold3d.CrossSection(
        [[
            (divider - _BIG, -_KEY_CUT_BELOW),
            (divider, -_KEY_CUT_BELOW),
            (divider, constants.CARD_SEAT_Z),
            (divider - lean, constants.WALL_TOP_Z),
            (divider - _BIG, constants.WALL_TOP_Z),
        ]]
    )
    slab = outline.extrude(2 * _KEY_CUT_SIDE).rotate((solids.QUARTER_TURN, 0.0, 0.0)).translate((0.0, _KEY_CUT_SIDE, 0.0))
    original = solids.from_mesh(next(item.mesh for item in exported.items if item.name == _BACK_BODY))
    keyless = solids.to_mesh(solids.intersection(original, slab))
    front = exported.assembly.body(models.PieceId.FRONT)
    assert fit_joint.keys_engage(exported.assembly.body(models.PieceId.BACK), front).passed
    assert not fit_joint.keys_engage(solids.from_mesh(keyless), front).passed


def test_a_window_moved_sideways_leaves_the_pads_without_margin(exported: Exported) -> None:
    """The body piece with the wire window moved 2 mm in Y: the margins measured at the pads become negative."""
    assert _failures(fit_openings.measure(exported.assembly), "J4 pads: each lies") == []
    moved = _shifted(exported, _BACK_BODY, (0.0, _WINDOW_SHIFT, 0.0))
    assert _failures(fit_openings.measure(moved), "J4 pads: each lies inside the wire window") != []


def test_a_strip_in_the_rail_gap_is_found(exported: Exported) -> None:
    """A 0.8 mm strip put at the bottom of the board rail gap closes the gap. It lies 1.3 mm
    from the pads, outside the 1.0 mm margin of the iron, so only the gap check sees it; a block under the pad, within the
    margin, is seen by the access check."""
    gap = rim.rail_gaps()[0]
    strip = solids.block(
        (gap.x_span.start, gap.x_span.end), (gap.y_span.start, gap.y_span.end), (0.0, _STRIP_HEIGHT)
    )
    assembly = exported.assembly
    findings = fit_openings.measure(_with_added(exported, _BACK_BODY, strip))
    assert _failures(findings, "board rail gap: open down to the box floor") != []
    assert _failures(fit_openings.measure(assembly), "rail gap") == []
    pad = fit_openings.back_end_pads(assembly)[0]
    extent = solids.bounds(pad)
    under = solids.block(
        (extent.low[0] - _ACCESS_BLOCK / 2, extent.high[0]), (extent.low[1], extent.high[1]), (0.0, _STRIP_HEIGHT)
    )
    blocked = fit_openings.measure(_with_added(exported, _BACK_BODY, under))
    assert _failures(blocked, "soldering access from below") != []
    assert _failures(fit_openings.measure(assembly), "soldering access from below") == []


def test_a_driver_screw_moved_fails(exported: Exported) -> None:
    """The driver screws moved by half a millimetre are no longer at their holes."""
    moved = _shifted(exported, parts.PART_DRIVER_SCREWS, (0.0, _SCREW_SHIFT, 0.0))
    assert any("driver board screws" in name for name in _failed(fit_driver.measure(moved, paths.PCB_DIR)))


def test_the_driver_board_moved_toward_a_side_wall_fails(exported: Exported) -> None:
    """The driver board moved 1 mm across the row no longer has equal gaps to the two side walls."""
    moved = _shifted(exported, parts.PART_DRIVER_BOARD, (0.0, _DRIVER_BOARD_SHIFT, 0.0))
    assert _failures(fit_driver.measure(moved, paths.PCB_DIR), "driver board assembly to the side walls") != []


def test_a_back_side_part_moved_into_a_lug_fails(exported: Exported, tmp_path: pathlib.Path) -> None:
    """A part of the placement file on the back face of the driver board, moved onto a lug, overlaps the tray body."""
    placement = pcb_data.load_placement(pcb_data.DRIVER_BOARD, paths.PCB_DIR)
    hole = driver.mount_holes()[0].center
    half = _LUG_PART_SIZE / 2
    index = next(
        index
        for index, part in enumerate(placement.parts)
        if part.side == models.BoardSide.BACK and part.fabrication is not None
    )
    moved = placement.parts[index].model_copy(
        update={"fabrication": pcb_models.BoundingBox(min_x=hole.x - half, max_x=hole.x + half, min_y=hole.y - half, max_y=hole.y + half)}
    )
    parts_list = [moved if each == index else part for each, part in enumerate(placement.parts)]
    folder = tmp_path / pcb_data.DRIVER_BOARD
    folder.mkdir()
    (folder / pcb_data.PLACEMENT_FILE_NAME).write_text(placement.model_copy(update={"parts": parts_list}).model_dump_json(), encoding="utf-8")
    assert _failures(fit_driver.measure(exported.assembly, paths.PCB_DIR), "back-side parts of the placement file") == []
    failed = _failures(fit_driver.measure(exported.assembly, tmp_path), "back-side parts of the placement file")
    assert any("overlap with the tray body" in name for name in failed)


def test_a_lid_lowered_onto_the_card_piles_fails(exported: Exported) -> None:
    """The lid moved down 3 mm leaves less than the 3 mm over the piles of ten cards that the design requires."""
    assert _failures(fit_envelope.measure(exported.assembly), "lid clearance") == []
    moved = _shifted(exported, parts.PART_BOX_LID, (0.0, 0.0, -_LID_DROP))
    failed = _failures(fit_envelope.measure(moved), "lid clearance")
    assert any("pile of ten cards (smallest)" in name for name in failed)
    assert not any(name.startswith("lid clearance over the most upright") for name in failed)


def test_a_socket_standing_out_past_its_limit_fails(exported: Exported) -> None:
    """The socket may stand out of the side face of the tray up to the limit of the check chain, which keeps it short of the
    pin header body of the next row: just inside the limit the envelope check passes, just past it the check fails."""
    name = "every part lies inside the box along X and Z"
    assert _failures(fit_envelope.measure(exported.assembly), name) == []
    limit = check_chain.max_socket_protrusion()
    for target, passes in ((limit - _PROTRUSION_STEP, True), (limit + _PROTRUSION_STEP, False)):
        moved = _shifted(exported, parts.PART_CHAIN_SOCKET, (0.0, target - driver.chain_socket_protrusion(), 0.0))
        assert (_failures(fit_envelope.measure(moved), name) == []) is passes


def test_a_part_moved_into_another_is_an_interference(exported: Exported) -> None:
    """LED board A moved 1 mm up into the floor of the tray overlaps the tray: a pair no longer has its expected overlap."""
    assert all(pair.as_expected for pair in fit_interference.measure(exported.assembly))
    moved = _shifted(exported, parts.board_part_name(mech_models.PartKind.LED_BOARD, models.LedBoardId.A), (0.0, 0.0, _OFFSET))
    assert not all(pair.as_expected for pair in fit_interference.measure(moved))


def test_a_card_stack_moved_into_a_wall_is_an_interference(exported: Exported) -> None:
    """A card stack moved 2 mm along X goes into the wall behind it: the pair of card stacks and tray is no longer as expected."""
    moved = _shifted(exported, exported.assembly.card_names()[0], (_CARD_SHIFT, 0.0, 0.0))
    pairs = [pair for pair in fit_interference.measure(moved) if pair.first_label == "card stacks" and "tray" in pair.second_label]
    assert len(pairs) == 1 and not pairs[0].as_expected


def test_a_pin_header_pushed_out_of_its_row_is_found(exported: Exported) -> None:
    """The pin header moved 3 mm toward its side puts its body face outside its row's share of the width."""
    moved = _shifted(exported, parts.PART_CHAIN_HEADER, (0.0, -_HEADER_OUT_SHIFT, 0.0))
    assert _failures(fit_chain.measure_board(moved), "pin header: inside the box interior") != []


def test_a_socket_moved_along_x_changes_its_smallest_distance_to_the_tray(exported: Exported) -> None:
    """The socket moved 0.1 mm along X fails the line of the smallest distance of the connector bodies to the tray."""
    moved = _shifted(exported, parts.PART_CHAIN_SOCKET, (_SMALL_SHIFT * 2, 0.0, 0.0))
    assert _failures(fit_chain.measure_board(moved), "connector bodies: smallest distance to the tray") != []


def test_a_driver_board_assembly_lowered_toward_the_foot_blocks_is_found(exported: Exported) -> None:
    """The driver board moved down 0.2 mm is 0.3 mm from the foot blocks below, not the layout's 0.5 mm."""
    assert _failures(fit_driver.measure(exported.assembly, paths.PCB_DIR), "driver board assembly to the foot blocks below") == []
    moved = _shifted(exported, parts.PART_DRIVER_BOARD, (0.0, 0.0, -_BOARD_DROP))
    assert _failures(fit_driver.measure(moved, paths.PCB_DIR), "driver board assembly to the foot blocks below") != []


def test_an_imported_board_mesh_moved_into_the_tray_fails(exported: Exported) -> None:
    """The imported mesh of LED board A moved up by 2 mm overlaps the tray."""
    name = parts.board_part_name(mech_models.PartKind.LED_BOARD, models.LedBoardId.A)
    mesh = exported.boards.whole[name].copy()
    mesh.apply_translation((0.0, 0.0, _IMPORTED_SHIFT))
    boards = exported.boards.model_copy(update={"whole": {**exported.boards.whole, name: mesh}})
    findings = fit_pcb.measure(exported.assembly, boards, paths.PCB_DIR)
    assert _failures(findings, "imported LED board A against the tray and the divider sheets") != []


def test_a_block_in_the_way_of_a_screwdriver_fails(exported: Exported) -> None:
    """A block in the rails below a screw head of an LED board stops the screwdriver and the insert tool; one behind a
    driver screw head stops the screwdriver."""
    assert _failed(fit_access.measure(exported.assembly)) == []
    fastener = fasteners.led_board_fasteners()[0]
    block = solids.block(
        (fastener.head.x_span.start - _ACCESS_BLOCK, fastener.head.x_span.start + _ACCESS_BLOCK),
        (fastener.head.y_span.start - _ACCESS_BLOCK, fastener.head.y_span.start + _ACCESS_BLOCK),
        (0.0, constants.LED_BOARD_BOTTOM_Z - constants.SCREW_HEAD_HEIGHT),
    )
    blocked = _with_added(exported, _BACK_BODY, block)
    failed = _failed(fit_access.measure(blocked))
    assert any("access to the LED screws" in name for name in failed)
    assert any("inserts can be pressed in: the 12 LED" in name for name in failed)
    driver_head = fasteners.driver_board_fasteners()[0].head
    behind = solids.block(
        (constants.TRAY_START_X, constants.TRAY_START_X + _ACCESS_BLOCK),
        (driver_head.y_span.start - _ACCESS_BLOCK, driver_head.y_span.start + _ACCESS_BLOCK),
        (driver_head.z_span.start - _ACCESS_BLOCK, driver_head.z_span.start + _ACCESS_BLOCK),
    )
    failed = _failed(fit_access.measure(_with_added(exported, _BACK_BODY, behind)))
    assert any("access to the driver screws" in name for name in failed)


def test_the_plastic_around_the_driver_insert_holes_is_measured(exported: Exported) -> None:
    """The first lug has 3.2 mm between its inner edge and the hole axis: 1.75 mm of plastic around the 2.9 mm hole."""
    hole = fasteners.driver_board_fasteners()[0].hole
    lug = compartment.lugs()[0].block
    expected = min(lug.y_span.end - hole.y_span.start, hole.y_span.start - lug.y_span.start, lug.z_span.end - hole.z_span.start, hole.z_span.start - lug.z_span.start) - hole.radius
    measured = _value(_check(exported.report, "driver board screws: plastic wall around the insert hole"))
    assert measured == pytest.approx(expected, abs=_FIT_TOLERANCE_MM * 2)


def test_the_most_upright_card_found_on_the_meshes_matches_the_layout(exported: Exported) -> None:
    """The lean found by turning a card against the meshes is the layout's most upright lean."""
    lean = fit_envelope.most_upright_lean(solids.union([exported.assembly.whole_body(), exported.assembly.sheets()]))
    assert lean == pytest.approx(cards.most_upright_lean(), abs=fit_envelope.UPRIGHT_LEAN_TOLERANCE)


_WALL_SLIT: tuple[float, float] = (71.0, 71.6)
"""X extent of a slit 0.6 wide cut across the +Y side wall top, between the grooves of two sheets."""
_JOINT_HOLE: tuple[tuple[float, float], tuple[float, float]] = ((141.0, 141.6), (31.0, 33.0))
"""X and Y of a hole 0.6 x 2 in the side-wall top, in the band of the glued joint."""
_POST: tuple[tuple[float, float], tuple[float, float], tuple[float, float]] = ((10.2, 10.5), (9.6, 10.6), (5.6, 10.0))
"""X, Y and Z of a post 0.3 thick that narrows the wire window between coarsely spaced probe positions."""
_SLIT_DEPTH: float = 4.0
_WIRE_PASSAGE_LINE: str = "wire passage open below the floor underside"
_BACK_RAIL_WIDTH: float = 1.6
"""Length along X of the rail added across the back end in the wire passage test."""
_INTRUDING_FOOT_BLOCK: tuple[tuple[float, float], tuple[float, float], tuple[float, float]] = (
    (2.0, 40.0),
    (constants.WIRE_WINDOW_HALF_WIDTH - 1.0, constants.WIRE_WINDOW_HALF_WIDTH + 1.0),
    (0.0, 4.6),
)
"""X, Y and Z of a block like a foot block whose inner face lies 1 mm inside the wire passage."""


def _cut_from_bodies(exported: Exported, cut: solids.Solid) -> fit_assembly.Assembly:
    """An assembly in which ``cut`` is removed from both body pieces."""
    items: list[mesh_models.PartMesh] = []
    names = {parts.tray_part_name(piece) for piece in parts.pieces()}
    for item in exported.items:
        if item.name in names:
            mesh = solids.to_mesh(solids.difference(solids.from_mesh(item.mesh), cut))
            items.append(mesh_models.PartMesh(spec=item.spec, mesh=mesh))
        else:
            items.append(item)
    return fit_assembly.Assembly(items)


def test_a_slit_through_a_side_wall_top_and_a_hole_in_the_joint_band_are_found(exported: Exported) -> None:
    """The sections compare the whole plan with the layout's, so a slit across a side wall top and a small hole in the
    band of the joint, which the 1 mm rays and the deck sections missed, fail the missing-area lines."""
    top = constants.WALL_TOP_Z
    slit = solids.block(_WALL_SLIT, (floor.inner_half_width(), floor.half_width()), (top - _SLIT_DEPTH, top + _DEPTH_ABOVE))
    hole = solids.block(_JOINT_HOLE[0], _JOINT_HOLE[1], (top - _DECK_THICKNESS, top + _DEPTH_ABOVE))
    for cut in (slit, hole):
        failed = _failures(fit_closed.measure(_cut_from_bodies(exported, cut)), "missing area")
        assert failed != []
    assert _failures(fit_closed.measure(exported.assembly), "against the layout's plan") == []


def test_a_post_between_the_old_probe_positions_narrows_the_window(exported: Exported) -> None:
    """A post 0.3 thick at X 10.2 to 10.5 narrows the wire window to Y 9.6; the edges are measured every 0.1 mm along X."""
    post = solids.block(*_POST)
    findings = fit_openings.measure(_with_added(exported, _BACK_BODY, post))
    assert _failures(findings, "wire window: narrowest width") != []
    assert _failures(findings, "wires: outermost wire of the eight to the nearer edge of the wire window") != []


def test_the_wire_passage_is_open_and_a_rail_or_a_block_in_it_is_found(exported: Exported) -> None:
    """On the real tray nothing lies in the wire passage (|Y| below the wire notch half width), from the back end to the
    LED board compartment; a rail added across the back end, or a foot block reaching into the passage, fails the line."""
    assert _failures(fit_driver.measure(exported.assembly, paths.PCB_DIR), _WIRE_PASSAGE_LINE) == []
    inner = floor.inner_half_width()
    rail = solids.block((constants.TRAY_START_X, constants.TRAY_START_X + _BACK_RAIL_WIDTH), (-inner, inner), (0.0, constants.BODY_BOTTOM_Z))
    broken = _with_added(exported, _BACK_BODY, rail)
    assert _failures(fit_driver.measure(broken, paths.PCB_DIR), _WIRE_PASSAGE_LINE) != []
    intruding = _with_added(exported, _BACK_BODY, solids.block(*_INTRUDING_FOOT_BLOCK))
    assert _failures(fit_driver.measure(intruding, paths.PCB_DIR), _WIRE_PASSAGE_LINE) != []


###### The pictures ######

_PICTURE_STEMS: tuple[str, ...] = (*renders.RENDER_NAMES, *sections.SECTION_NAMES)
_PIXEL_STRIDE: int = 4
"""Every fourth pixel in each direction is looked at when counting the colours of a picture (the pictures are large)."""
_COLOR_ROUNDING_BASE: int = 256
"""Base that packs the three rounded colour channels into one integer."""
_PRINTED_PRECISION: float = 0.006
"""A dimension text prints at most two decimals, so its number can differ from the arrow length by this much."""
_SHIFT_OF_THE_BAD_HINT: float = 5.0
"""How far the hint of the label in the failing-label test is moved off its part."""
_PRESENT_KINDS: dict[str, tuple[mech_models.PartKind, ...]] = {
    "row_assembly": (mech_models.PartKind.CARD, mech_models.PartKind.BODY, mech_models.PartKind.BOX),
    "row_top_view": (mech_models.PartKind.BODY, mech_models.PartKind.SHEET),
    "row_exploded": (mech_models.PartKind.CARD, mech_models.PartKind.LID, mech_models.PartKind.LED, mech_models.PartKind.BOX),
    "row_underside": (mech_models.PartKind.BODY, mech_models.PartKind.LED_BOARD),
    "driver_compartment": (mech_models.PartKind.DRIVER_BOARD, mech_models.PartKind.CHAIN_CONNECTOR),
    "tray_pieces_top": (mech_models.PartKind.BODY,),
    "chain_connectors": (mech_models.PartKind.CHAIN_CONNECTOR, mech_models.PartKind.DRIVER_BOARD, mech_models.PartKind.BODY),
}
"""Kinds that must be visible (and so in the legend) in a render."""
_ABSENT_KINDS: dict[str, tuple[mech_models.PartKind, ...]] = {
    "row_assembly": (mech_models.PartKind.LED, mech_models.PartKind.LID),
    "row_top_view": (mech_models.PartKind.CARD, mech_models.PartKind.LED, mech_models.PartKind.BOX),
    "row_underside": (mech_models.PartKind.CARD, mech_models.PartKind.BOX, mech_models.PartKind.LID),
    "driver_compartment": (mech_models.PartKind.CARD, mech_models.PartKind.LID),
    "tray_pieces_top": (mech_models.PartKind.CARD, mech_models.PartKind.BOX, mech_models.PartKind.LED),
    "tray_pieces_underside": (mech_models.PartKind.CARD, mech_models.PartKind.BOX, mech_models.PartKind.LID),
    "joint_detail": (mech_models.PartKind.CARD, mech_models.PartKind.BOX, mech_models.PartKind.LED),
    "detailed_boards": (mech_models.PartKind.CARD, mech_models.PartKind.BOX, mech_models.PartKind.LID),
    "chain_connectors": (mech_models.PartKind.CARD, mech_models.PartKind.BOX, mech_models.PartKind.LID, mech_models.PartKind.LED),
}
"""Kinds that must not be visible (and so not in the legend) in a render."""
_LAYOUT_DIMENSIONS: list[tuple[str, str, float]] = [
    ("section_longitudinal", "pitch", constants.SLOT_PITCH),
    ("section_longitudinal", "rail", constants.BODY_BOTTOM_Z),
    ("section_longitudinal", "seat", constants.CARD_SEAT_Z),
    ("section_longitudinal", "wall top", constants.WALL_TOP_Z),
    ("section_longitudinal", "pile top", cards.stack_top_z(constants.PILE_CARD_COUNT)),
    ("section_longitudinal", "lid gap", cards.stack_lid_clearance(constants.PILE_CARD_COUNT)),
    ("section_longitudinal", "back card to wall", cards.back_card_wall_clearance()),
    ("section_longitudinal", "lid 93", constants.BOX_INNER_HEIGHT),
    ("section_longitudinal", "back deck", section_draw.back_deck_span().length),
    ("section_longitudinal", "front deck", profile.front_block_deck_span().length),
    ("section_longitudinal", "hollow", compartment.hollow_front_x() - compartment.compartment_wall_span().end),
    ("section_back_end", "hollow", compartment.hollow_front_x() - compartment.compartment_wall_span().end),
    ("section_back_end", "roof", compartment.hollow_roof_thickness()),
    ("section_back_end", "deck top", constants.WALL_TOP_Z),
    ("section_back_end", "upper screw axis", max(hole.row_z for hole in driver.mount_hole_row_positions())),
    ("section_back_end", "lower screw axis", min(hole.row_z for hole in driver.mount_hole_row_positions())),
    ("section_back_end", "wire window", compartment.wire_window().z_span.length),
    ("section_front_end", "front deck", profile.front_block_deck_span().length),
    ("section_slot", "sheet", constants.DIVIDER_SHEET_THICKNESS),
    ("section_slot", "slot 5", profile.slot_thickness()),
    ("section_slot", "opening under the sheet", profile.ledge_edge_v()),
    ("section_slot", "ledge", constants.DIVIDER_LEDGE_WIDTH),
    ("section_slot", "LED to sheet", constants.LED_TO_DIVIDER_GAP),
    ("section_slot", "cavity 4.0", constants.LED_CAVITY_LENGTH),
    ("section_slot", "slot pitch", constants.SLOT_PITCH),
    ("section_slot", "card seat", constants.CARD_SEAT_Z),
    ("section_slot", "rail height", constants.BODY_BOTTOM_Z),
    ("section_slot", "cavity 1.4", constants.LED_CAVITY_HEIGHT),
    ("section_cross", "side wall", constants.SIDE_WALL_THICKNESS),
    ("section_cross", "tray", constants.TRAY_WIDTH),
    ("section_cross", "cavity", constants.LED_CAVITY_WIDTH),
    ("section_cross", "rail height", constants.BODY_BOTTOM_Z),
    ("section_cross", "compartment", 2 * constants.DRIVER_COMPARTMENT_HALF_WIDTH),
    ("section_cross", "screws", 2 * fasteners.led_board_fasteners()[3].hole.y_span.start),
    ("section_joint", "gap", constants.JOINT_GAP),
    ("section_joint", "side wall", constants.SIDE_WALL_THICKNESS),
    ("section_joint", "key depth", constants.JOINT_KEY_DEPTH),
    ("section_chain", "pin header face", driver.chain_face_recess(models.ChainConnectorKind.HEADER)),
    ("section_chain", "socket face", driver.chain_socket_protrusion()),
    ("section_chain", "gap between trays", constants.ROW_PITCH - constants.TRAY_WIDTH),
    ("section_chain", "gap between the faces", driver.chain_face_gap(constants.ROW_PITCH - constants.TRAY_WIDTH)),
    ("section_chain", "pin length in the socket", driver.chain_engagement(constants.ROW_PITCH - constants.TRAY_WIDTH)),
    ("section_chain", "pins stand out", driver.chain_pin_protrusion()),
    ("section_chain", "clearance below", driver.chain_body(models.ChainConnectorKind.HEADER).z_span.start - constants.CHAIN_NOTCH_BOTTOM_Z),
    (
        "section_chain", "clearance above",
        constants.CHAIN_NOTCH_TOP_Z
        + (constants.CHAIN_NOTCH_END_X - driver.chain_header_pins()[0].x_span.center)
        - driver.chain_body(models.ChainConnectorKind.HEADER).z_span.end,
    ),
    ("section_chain", "pin pitch", constants.CHAIN_PIN_PITCH),
    ("section_chain", "room for joints", constants.CHAIN_JOINT_LENGTH),
    ("section_chain", "standoff", constants.DRIVER_STANDOFF),
    ("section_chain", "wall", compartment.compartment_wall_span().length),
]
"""(picture, start of the text of the dimension, layout value): the dimension must state the layout value."""


class Pictures(pydantic.BaseModel):
    """The folder the pictures were drawn into and what each picture recorded."""

    directory: pathlib.Path
    renders: dict[str, mech_models.RenderRecord]
    sections: dict[str, mech_models.SectionRecord]


@pytest.fixture(scope="module")
def drawn(exported: Exported, tmp_path_factory: pytest.TempPathFactory) -> Pictures:
    """Draw every render and section drawing into a temporary directory once."""
    directory = tmp_path_factory.mktemp("pictures")
    render_records = renders.render_all(exported.items, exported.boards, directory)
    section_records = sections.draw_all(exported.items, directory)
    return Pictures(directory=directory, renders=render_records, sections=section_records)


@pytest.fixture(scope="module")
def pictures(drawn: Pictures) -> pathlib.Path:
    """The folder with every picture."""
    return drawn.directory


@pytest.mark.parametrize("stem", _PICTURE_STEMS)
def test_every_picture_exists_has_a_plausible_size_and_is_not_blank(pictures: pathlib.Path, stem: str) -> None:
    """Each of the 17 pictures is written, is not tiny or huge, and has many distinct colours."""
    path = pictures / f"{stem}.png"
    assert path.exists()
    pixels = numpy.asarray(matplotlib.image.imread(str(path)))
    height, width = int(pixels.shape[0]), int(pixels.shape[1])
    assert _MIN_PICTURE_SIZE[0] <= width <= _MAX_PICTURE_SIZE[0]
    assert _MIN_PICTURE_SIZE[1] <= height <= _MAX_PICTURE_SIZE[1]
    rounded = numpy.round(pixels[::_PIXEL_STRIDE, ::_PIXEL_STRIDE, :3] * _COLOR_ROUNDING).astype(int)
    codes = (rounded[:, :, 0] * _COLOR_ROUNDING_BASE + rounded[:, :, 1]) * _COLOR_ROUNDING_BASE + rounded[:, :, 2]
    assert len(numpy.unique(codes)) >= _MIN_PICTURE_COLORS


def test_the_picture_names_are_distinct() -> None:
    """The list of pictures has 17 distinct names."""
    assert len(set(_PICTURE_STEMS)) == len(_PICTURE_STEMS) == 17


_CUT_PARTS: dict[tuple[str, int], tuple[str, ...]] = {
    ("section_longitudinal", 0): (parts.PART_BOX_FLOOR, parts.PART_DRIVER_BOARD, "led_board_a", "led_board_b", "tray_back_body", "tray_front_body"),
    ("section_slot", 0): ("led_board_a", "tray_back_body", parts.PART_BOX_FLOOR),
    ("section_slot", 1): ("inserts_a", "screws_a", "led_board_a"),
    ("section_back_end", 0): (parts.PART_DRIVER_INSERTS, parts.PART_DRIVER_SCREWS),
    ("section_back_end", 1): (parts.PART_DRIVER_BOARD, "led_board_a", "tray_back_body"),
    ("section_front_end", 0): ("led_board_b", "tray_front_body"),
    ("section_cross", 0): ("tray_back_body", "led_board_a", parts.board_part_name(mech_models.PartKind.LED, models.LedBoardId.A)),
    ("section_cross", 1): ("inserts_a", "screws_a"),
    ("section_cross", 2): (parts.PART_DRIVER_BOARD, parts.PART_DRIVER_SCREWS),
    ("section_joint", 0): ("tray_back_body", "tray_front_body"),
    ("section_joint", 1): ("tray_back_body", "tray_front_body"),
    ("section_joint", 2): ("tray_back_body", "tray_front_body"),
    ("section_chain", 0): (parts.PART_CHAIN_HEADER, parts.PART_DRIVER_BOARD, "tray_back_body"),
    ("section_chain", 1): (parts.PART_CHAIN_HEADER, "tray_back_body"),
    ("section_chain", 2): (parts.PART_DRIVER_BOARD, parts.PART_CHAIN_JOINTS, "tray_back_body"),
}
"""The parts that the planes returned by each drawing module's ``cut_planes()`` must cut (plane index within the module)."""


def _cut_cases() -> list[tuple[str, int, mech_models.SectionPlane, float]]:
    planes = sections.cut_planes()
    return [(stem, index, plane, position) for stem, cuts in planes.items() for index, (plane, position) in enumerate(cuts)]


@pytest.mark.parametrize(("stem", "index", "plane", "position"), _cut_cases())
def test_the_cuts_used_by_the_drawings_are_not_empty(
    exported: Exported, stem: str, index: int, plane: mech_models.SectionPlane, position: float
) -> None:
    """Every plane a drawing module reports cuts the parts the drawing labels (the planes come from the modules themselves)."""
    cut = {piece.spec.name for piece in section_slicing.slice_parts(exported.items, plane, position)}
    assert cut, f"{stem} plane {index} at {position} cuts nothing"
    assert set(_CUT_PARTS.get((stem, index), ())) <= cut


def test_the_table_of_parts_to_cut_names_only_planes_that_exist() -> None:
    """The table of parts to cut has no entry for a plane that a module does not report."""
    expected = {(stem, index) for stem, cuts in sections.cut_planes().items() for index in range(len(cuts))}
    assert set(_CUT_PARTS) <= expected


def test_the_wire_plane_and_the_joint_planes_are_among_the_cut_planes() -> None:
    """The plane through the wires (Y -1.27) and the joint planes (Z 5 and 22) are cut by the drawings."""
    planes = sections.cut_planes()
    back = {round(position, 2) for _, position in planes["section_back_end"]}
    assert round(section_back_end.wire_plane_y(), 2) in back
    joint = {position for _, position in planes["section_joint"]}
    assert {5.0, 22.0} <= joint


@pytest.mark.parametrize("stem", sections.SECTION_NAMES)
def test_every_leader_ends_on_the_part_it_names_inside_the_drawn_window(drawn: Pictures, stem: str) -> None:
    """A label with a part ends its leader within the hint distance of that part's cut face, and inside the drawn window."""
    record = drawn.sections[stem]
    assert record.labels
    for panel in record.panels:
        left, bottom, right, top = panel.window
        for label in panel.labels:
            assert label.hint_distance <= section_draw.MAX_HINT_DISTANCE, label.text
            assert left <= label.leader_end[0] <= right, label.text
            assert bottom <= label.leader_end[1] <= top, label.text
            assert label.part_name is None or label.hint is not None, label.text


@pytest.mark.parametrize("stem", sections.SECTION_NAMES)
def test_every_dimension_number_equals_the_length_of_its_arrow(drawn: Pictures, stem: str) -> None:
    """The first number of a dimension text equals the distance between the arrow ends, to the printed precision."""
    closed = [dimension for dimension in drawn.sections[stem].dimensions if dimension.closed]
    assert closed
    for dimension in closed:
        assert abs(dimension.length - dimension.value) <= _PRINTED_PRECISION, dimension.text


@pytest.mark.parametrize(("stem", "start", "value"), _LAYOUT_DIMENSIONS)
def test_the_named_dimensions_state_the_layout_values(drawn: Pictures, stem: str, start: str, value: float) -> None:
    """Each dimension named in the table states the number the layout gives (and its arrow is that long)."""
    found = [dimension for dimension in drawn.sections[stem].dimensions if dimension.text.startswith(start)]
    assert found, f"{stem} has no dimension starting with {start!r}"
    for dimension in found:
        assert abs(dimension.value - value) <= _PRINTED_PRECISION, dimension.text
        assert abs(dimension.length - value) <= _PRINTED_PRECISION, dimension.text


@pytest.mark.parametrize("stem", renders.RENDER_NAMES)
def test_the_legend_of_every_render_lists_exactly_the_kinds_that_are_visible(drawn: Pictures, stem: str) -> None:
    """Legend kinds equal the kinds found by the flat-colour pass, and the tables of present and absent kinds hold."""
    record = drawn.renders[stem]
    assert set(record.legend_kinds) == set(record.visible_kinds)
    assert set(_PRESENT_KINDS.get(stem, ())) <= set(record.legend_kinds)
    assert not set(_ABSENT_KINDS.get(stem, ())) & set(record.legend_kinds)


def test_a_label_whose_hint_is_off_its_part_raises(exported: Exported) -> None:
    """A part label whose hint is moved 5 mm off the part fails when it is drawn, and names the label in the message."""
    pieces = section_slicing.slice_parts(exported.items, mech_models.SectionPlane.XZ, 0.0)
    figure, axes = pyplot.subplots()
    try:
        section_draw.setup_axes(axes, (0.0, 300.0), (-5.0, 100.0), "X", "test")
        roof_x = (compartment.compartment_wall_span().end + compartment.back_wall_rear_x(compartment.hollow_roof_z())) / 2
        hint = (roof_x, (compartment.hollow_roof_z() + constants.WALL_TOP_Z) / 2)
        section_labels.part_entry(axes, pieces, "tray_back_body", "good label", hint)
        with pytest.raises(ValueError, match="bad label"):
            section_labels.part_entry(axes, pieces, "tray_back_body", "bad label", (hint[0], hint[1] + _SHIFT_OF_THE_BAD_HINT))
    finally:
        pyplot.close(figure)


###### The divider sheet checks are not vacuous ######


_TESTED_SHEET: int = 8
"""A sheet in the back piece with a card stack leaning on its front face."""
_SEAT_CUT_DEPTH: float = 0.5
_SEAT_CUT_RISE: float = 0.01
_LENGTH_CHANGE: float = 0.5


def test_the_divider_sheet_checks_pass_on_the_real_export(exported: Exported) -> None:
    assert _failed(fit_sheets.measure(exported.assembly)) == []


def _without_seat(exported: Exported, v_range: tuple[float, float], y_range: tuple[float, float]) -> fit_assembly.Assembly:
    """An assembly in which the plastic just under one sheet is removed over ``v_range`` of its station and ``y_range``."""
    corners = ((v_range[0], -_SEAT_CUT_DEPTH), (v_range[1], -_SEAT_CUT_DEPTH), (v_range[1], _SEAT_CUT_RISE), (v_range[0], _SEAT_CUT_RISE))
    points = [profile.sheet_point(_TESTED_SHEET, v, up) for v, up in corners]
    return _cut_from_bodies(exported, solids.profile_prism([(point.x, point.z) for point in points], y_range))


def test_a_removed_ledge_under_one_sheet_is_found(exported: Exported) -> None:
    span = floor.cavities()[0].y_span
    altered = _without_seat(exported, (profile.ledge_edge_v(), constants.DIVIDER_GROOVE_WIDTH), (span.start, span.end))
    assert _failed(fit_sheets.measure(altered)) == ["divider sheets: the bottom edge rests on the ledge"]


@pytest.mark.parametrize(("side", "label"), [(1.0, "+Y"), (-1.0, "-Y")])
def test_a_removed_groove_end_is_found(exported: Exported, side: float, label: str) -> None:
    inner = floor.inner_half_width()
    low, high = sorted((side * inner, side * (inner + constants.DIVIDER_GROOVE_DEPTH)))
    altered = _without_seat(exported, (0.0, constants.DIVIDER_GROOVE_WIDTH), (low, high))
    assert _failed(fit_sheets.measure(altered)) == [f"divider sheets: the bottom edge rests on the end of the {label} groove"]


@pytest.mark.parametrize(
    ("offset", "fragment"),
    [
        ((_SHIFT, 0.0, 0.0), "against the tray"),
        ((_SHIFT, 0.0, 0.0), "against the card stacks"),
        ((0.0, 0.0, -2 * _SHIFT), "against the LED boards with their parts"),
        ((0.0, 0.0, constants.BOX_INNER_HEIGHT - constants.WALL_TOP_Z + _SHIFT), "against the lid"),
    ],
)
def test_a_shifted_sheet_is_found(exported: Exported, offset: tuple[float, float, float], fragment: str) -> None:
    name = exported.assembly.sheet_names()[_TESTED_SHEET]
    if "LED boards" in fragment:
        offset = (0.0, 0.0, constants.LED_BOARD_BOTTOM_Z - exported.assembly.part_bounds(name).low[2])
    assert _failures(fit_sheets.measure(_shifted(exported, name, offset)), fragment) != []


def test_a_missing_sheet_is_found(exported: Exported) -> None:
    name = exported.assembly.sheet_names()[_TESTED_SHEET]
    altered = fit_assembly.Assembly([item for item in exported.items if item.name != name])
    assert _failures(fit_sheets.measure(altered), "one for each slot") != []


def test_a_block_over_a_groove_stops_the_sheet_sliding_out(exported: Exported) -> None:
    """A block on the wall top over the +Y groove leaves the sheet in place free but lies in the way out."""
    top = constants.WALL_TOP_Z
    x = profile.plane_x(_TESTED_SHEET, constants.DIVIDER_SHEET_THICKNESS / 2, top)
    inner = floor.inner_half_width()
    block = solids.block((x - _SHIFT, x + _SHIFT), (inner, inner + constants.DIVIDER_GROOVE_DEPTH), (top, top + _SHIFT))
    findings = fit_sheets.measure(_with_added(exported, _BACK_BODY, block))
    assert _failed(findings) == ["divider sheets: each slides out along the lean from its place to clear of the tray"]


@pytest.mark.parametrize("change", [_LENGTH_CHANGE, -_LENGTH_CHANGE])
def test_a_sheet_too_long_or_too_short_is_found(exported: Exported, change: float) -> None:
    name = exported.assembly.sheet_names()[_TESTED_SHEET]
    if change < 0:
        cut_z = exported.assembly.part_bounds(name).high[2] + change
        cut = solids.block(
            (-solids.UNBOUNDED, solids.UNBOUNDED), (-solids.UNBOUNDED, solids.UNBOUNDED), (cut_z, solids.UNBOUNDED)
        )
        altered = _without(exported, name, cut)
    else:
        length = constants.DIVIDER_SHEET_LENGTH
        below = length - profile.sheet_bevel_drop()
        corners = ((0.0, below), (_SHIFT, below), (_SHIFT, length + change), (0.0, length + change))
        points = [profile.sheet_point(_TESTED_SHEET, v, up) for v, up in corners]
        half = floor.inner_half_width() / 2
        altered = _with_added(exported, name, solids.profile_prism([(point.x, point.z) for point in points], (-half, half)))
    assert _failures(fit_sheets.measure(altered), "distance of a tip") != []

