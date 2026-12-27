"""The controller tray: its layout checks, its fit checks, their reaction to mistakes, and its pictures."""

# pyright: reportUnknownMemberType=false, reportUnknownArgumentType=false, reportUnknownVariableType=false
# (matplotlib ships incomplete type information)

import pathlib
import typing

import manifold3d
import matplotlib.image
import numpy
import pytest

from lit_card_tray import constants
from lit_card_tray.layout import battery_bay, check_controller, compartment, controller_tray, floor
from lit_card_tray.mechanical import (
    controller_parts,
    detailed,
    fit_assembly,
    fit_battery,
    fit_checks,
    fit_controller,
    fit_controller_board,
    fit_print,
    mesh_models,
    parts,
    paths,
    pcb_data,
    renders_battery,
    renders_controller,
    solids,
)
from lit_card_tray.mechanical import models as mech_models

_MIN_PICTURE_COLORS: int = 20
_CUT_MARGIN: float = 0.1
_NARROWED: float = 0.6
_EARLIER_LIP: float = 1.54
_EARLIER_ROOF_Z: float = 45.8
_EARLIER_TONGUE_WIDTH: float = 4.8
_EARLIER_TONGUE_THICKNESS: float = 1.6
_EARLIER_GAP: float = 0.2
_POST_Y_START: float = 9.0
"""Y from which a post fills the wire window up to its edge, across the wire of the outermost hole."""


class Exported(typing.NamedTuple):
    """The exported controller tray and card row, with the fit report."""

    controller: mesh_models.ControllerMeshes
    row: list[mesh_models.PartMesh]
    report: mech_models.FitReport
    printed: mesh_models.ControllerMeshes


def test_the_layout_of_the_controller_tray_has_no_problems() -> None:
    """Every design check of the layout passes."""
    assert check_controller.problems() == []


@pytest.mark.parametrize(
    "name, value",
    [
        ("CONTROLLER_CHAMBER_LENGTH", 14.0),
        ("CONTROLLER_BUTTON_HOLE_DIAMETER", 14.0),
        ("CONTROLLER_SENSOR_SEAT_DEPTH", 3.5),
        ("CONTROLLER_BAY_LEDGE_WIDTH", 7.5),
        ("CONTROLLER_BATTERY_BOTTOM_Z", 2.0),
        ("CONTROLLER_TONGUE_ROOT_Y", 10.0),
        ("CONTROLLER_TONGUE_THICKNESS", 2.7),
        ("CONTROLLER_TONGUE_WIDTH", 8.6),
        ("CONTROLLER_LIP_TOP_Z", 4.5),
        ("CONTROLLER_LIP_LENGTH", 0.6),
        ("CONTROLLER_LIP_GAP", 0.2),
        ("CONTROLLER_SCOOP_WIDTH", 14.0),
        ("CONTROLLER_PLUG_MARGIN", 0.5),
        ("CONTROLLER_LEAD_WAY_WIDTH", 3.4),
        ("CONTROLLER_BOSS_PILOT_DIAMETER", 2.0),
        ("CONTROLLER_BAY_ROOF_WIDTH", 14.0),
        ("CONTROLLER_BAY_SIDE_Z", 40.0),
        ("CONTROLLER_BATTERY_LENGTH_WITH_LEAD", 70.0),
        ("CONTROLLER_POWERBOOST_STANDOFF", 4.5),
    ],
)
def test_a_wrong_constant_is_reported(monkeypatch: pytest.MonkeyPatch, name: str, value: float) -> None:
    """A roof too long to bridge, a hole too large, a ledge too narrow, a tongue too stiff or too high, a lip too low, a
    window too tight, a wall too thin or a lead too long is found."""
    monkeypatch.setattr(constants, name, value)
    assert check_controller.problems()


def test_the_controller_tray_has_no_opening_toward_the_box_wall() -> None:
    """The only notch for a connector is in the -Y side wall."""
    assert controller_tray.connector_notch().y_span.end < 0


@pytest.fixture(scope="module")
def exported() -> Exported:
    """Export everything once (reusing the mesh cache) and run every fit check.

    Skipped in a fresh clone, which has no board STL files, until the boards have been built."""
    try:
        for board in (pcb_data.LED_BOARD, pcb_data.DRIVER_BOARD, pcb_data.CONTROLLER_BOARD):
            pcb_data.stl_path(board, paths.PCB_DIR)
    except pcb_data.PcbDataMissingError as error:
        pytest.skip(str(error))
    row = parts.export_all(paths.CAD_DIR, paths.CACHE_DIR).assembly
    controller = controller_parts.export_all(paths.CAD_DIR, paths.CACHE_DIR)
    printed = fit_print.load_stls(paths.STL_DIR)
    report = fit_checks.run(row, printed, detailed.load(paths.PCB_DIR), paths.PCB_DIR)
    reloaded = fit_controller.load(paths.CAD_DIR, paths.CACHE_DIR, paths.STL_DIR)
    return Exported(controller=controller, row=row, report=report, printed=reloaded)


def test_every_check_of_the_controller_tray_passes(exported: Exported) -> None:
    """The report holds checks under each controller heading, and none of them fails."""
    headings = (
        fit_checks.HEADING_CONTROLLER_PRINTED,
        fit_checks.HEADING_CONTROLLER_TRAY,
        fit_checks.HEADING_CONTROLLER_BOARD,
        fit_checks.HEADING_CONTROLLER_BATTERY,
        fit_checks.HEADING_CONTROLLER_CHAIN,
    )
    for heading in headings:
        checks = [check for check in exported.report.checks if check.heading == heading]
        assert checks, heading
        assert [check.name for check in checks if not check.passed] == []


_WIRE_LINE: str = "wires of the wire holes run straight back into the control chamber"


def test_the_wires_of_the_wire_holes_reach_the_control_chamber(exported: Exported) -> None:
    """Each wire clears the tray, and a post in the wire window in front of an outer hole fails the line."""
    items = exported.controller.assembly
    regular = fit_assembly.Assembly(exported.row)
    body = next(item for item in items if item.name == controller_parts.PART_BACK_BODY)
    wall = compartment.compartment_wall_span()
    post = solids.block((wall.start, wall.end), (_POST_Y_START, constants.WIRE_WINDOW_HALF_WIDTH), (0.0, constants.WIRE_WINDOW_TOP_Z))
    changed = mesh_models.PartMesh(spec=body.spec, mesh=solids.to_mesh(solids.union([solids.from_mesh(body.mesh), post])))
    blocked = fit_assembly.Assembly([changed if item.name == body.name else item for item in items])

    for assembly, expected in ((fit_assembly.Assembly(items), True), (blocked, False)):
        findings = fit_controller_board.measure(assembly, regular, paths.PCB_DIR)
        assert [check.passed for check in findings.checks if check.name.startswith(_WIRE_LINE)] == [expected]


def test_the_bridges_of_the_controller_tray_are_the_roofs_and_the_wire_window(exported: Exported) -> None:
    """The printed back piece bridges the control chamber, the wire window, the solder reliefs, the top of the battery bay
    and the plug window, and nothing unexpected; the front piece bridges nothing."""
    bridges = {
        check.name.split(":")[0]: check
        for check in exported.report.checks
        if check.heading == fit_checks.HEADING_CONTROLLER_PRINTED and "every horizontal bridge" in check.name
    }
    assert set(bridges) == {"controller tray back body", "controller tray front body"}
    assert all(check.passed for check in bridges.values())
    assert f"{fit_controller.KIND_CHAMBER_ROOF} 1 of 1" in bridges["controller tray back body"].detail
    assert f"{fit_controller.KIND_BAY_ROOF} 1 of 1" in bridges["controller tray back body"].detail
    assert f"{fit_controller.KIND_PLUG_WINDOW} 1 of 1" in bridges["controller tray back body"].detail
    assert "none expected" in bridges["controller tray front body"].detail


def test_pieces_are_watertight_and_fit_the_box(exported: Exported) -> None:
    """Both pieces are single closed solids inside the width of a row."""
    assert set(exported.printed.printed) == set(controller_parts.printed_piece_names())
    for mesh in exported.printed.printed.values():
        assert mesh.is_watertight
        assert len(mesh.split()) == 1
        # The tip of the tongue reaches past the outer face, into the spare width of the box.
        assert mesh.extents[1] <= constants.TRAY_WIDTH + battery_bay.tongue_protrusion() + constants.EXPECTATION_TOLERANCE_MM


def test_a_compartment_with_filled_sides_is_refused(exported: Exported) -> None:
    """A back end that differs from that of the regular tray, with no room for the board, fails a check."""
    items = exported.controller.assembly
    body = next(item for item in items if item.name == controller_parts.PART_BACK_BODY)
    block = controller_tray.back_block_box()
    filled = solids.union([solids.from_mesh(body.mesh), solids.block(
        (block.x_span.start, block.x_span.end),
        (block.y_span.start, block.y_span.end),
        (block.z_span.start, block.z_span.end),
    )])
    changed = mesh_models.PartMesh(spec=body.spec, mesh=solids.to_mesh(filled))
    model = fit_assembly.Assembly([changed if item.name == body.name else item for item in items])
    regular = fit_assembly.Assembly(exported.row)
    assert [check.name for check in fit_controller.measure_tray(model, regular).checks if not check.passed]


def _without_ledge() -> tuple[solids.Solid, solids.Solid]:
    """Plastic to add to and to take from the back piece: the ledge on the partition side is removed."""
    bay, channel = controller_tray.bay_x_span(), battery_bay.channel_x_span()
    half = floor.half_width()
    removed = solids.block((bay.start, channel.start + _CUT_MARGIN), (-half, half), (-1.0, constants.CONTROLLER_BAY_LEDGE_WIDTH))
    return solids.union([]), removed


def _narrower_ledge() -> tuple[solids.Solid, solids.Solid]:
    """The sloped face of the ledge on the bin side is set back, as of a narrower ledge."""
    bay = controller_tray.bay_x_span()
    half = floor.half_width()
    width = constants.CONTROLLER_BAY_LEDGE_WIDTH
    outline = [(bay.end - width, 0.0), (bay.end - width + _NARROWED, 0.0), (bay.end + _NARROWED, width), (bay.end, width)]
    strip = manifold3d.CrossSection([outline]).extrude(2 * half).rotate((90.0, 0.0, 0.0)).translate((0.0, half, 0.0))
    return solids.union([]), solids.clip(strip, x_range=(bay.start, bay.end))


def _low_lip() -> tuple[solids.Solid, solids.Solid]:
    """The lip is cut down to the 1.54 mm above the lowest line of the battery of the earlier design."""
    tongue = battery_bay.tongue_x_span()
    lip = battery_bay.lip_y_span()
    removed = solids.block(
        (tongue.start - _CUT_MARGIN, tongue.end + _CUT_MARGIN),
        (lip.start - _CUT_MARGIN, lip.end + _CUT_MARGIN),
        (constants.CONTROLLER_BATTERY_BOTTOM_Z + _EARLIER_LIP, constants.CONTROLLER_LIP_TOP_Z + _CUT_MARGIN),
    )
    return solids.union([]), removed


def _high_roof() -> tuple[solids.Solid, solids.Solid]:
    """The bay is cut to the roof of the earlier design, which leaves the pack 5 mm and more to rise."""
    bay = controller_tray.bay_x_span()
    half = floor.half_width()
    removed = solids.block((bay.start, bay.end), (-half, half), (constants.CONTROLLER_BAY_SIDE_Z - 5.0, _EARLIER_ROOF_Z))
    return solids.union([]), removed


def _slender_tongue() -> tuple[solids.Solid, solids.Solid]:
    """The tongue is trimmed to the width and thickness of the earlier design."""
    channel = battery_bay.channel_x_span()
    tongue = battery_bay.tongue_x_span()
    end = battery_bay.lip_y_span().start - _CUT_MARGIN
    y_span = (constants.CONTROLLER_TONGUE_ROOT_Y, end)
    half = _EARLIER_TONGUE_WIDTH / 2
    top = constants.CONTROLLER_TONGUE_THICKNESS + _CUT_MARGIN
    sides = [
        solids.block(x_span, y_span, (-_CUT_MARGIN, top))
        for x_span in ((channel.start, tongue.center - half), (tongue.center + half, channel.end))
    ]
    upper = solids.block((channel.start, channel.end), y_span, (_EARLIER_TONGUE_THICKNESS, top))
    return solids.union([]), solids.union([*sides, upper])


def _close_lip() -> tuple[solids.Solid, solids.Solid]:
    """The lip stands 0.2 mm from the end of the battery, as in the earlier design."""
    tongue = battery_bay.tongue_x_span()
    lip = battery_bay.lip_y_span()
    added = solids.block(
        (tongue.start, tongue.end),
        (battery_bay.battery_box().y_span.end + _EARLIER_GAP, lip.start + _CUT_MARGIN),
        (constants.CONTROLLER_TONGUE_THICKNESS - _CUT_MARGIN, constants.CONTROLLER_LIP_TOP_Z),
    )
    return added, solids.union([])


def _closed_window() -> tuple[solids.Solid, solids.Solid]:
    """The window in the side wall is filled."""
    window = battery_bay.plug_window()
    filled = solids.block(
        (window.x_span.start, window.x_span.end),
        (floor.inner_half_width(), window.y_span.end),
        (window.z_span.start, window.z_span.end),
    )
    return filled, solids.union([])


@pytest.mark.parametrize(
    "mistake, failing",
    [
        (_without_ledge, "both ledges are under the lower cell"),
        (_narrower_ledge, "both ledges are under the lower cell"),
        (_high_roof, "height of the lip in its way"),
        (_high_roof, "highest either end can rise"),
        (_high_roof, "flat top of the bay"),
        (_low_lip, "at the middle of the lip"),
        (_low_lip, "at both edges of the lip"),
        (_slender_tongue, "width in the mesh"),
        (_slender_tongue, "thickness in the mesh"),
        (_close_lip, "comes up behind a battery"),
        (_closed_window, "battery plug goes straight in"),
    ],
)
def test_a_mistake_in_the_battery_bay_is_refused(
    exported: Exported, mistake: typing.Callable[[], tuple[solids.Solid, solids.Solid]], failing: str
) -> None:
    """A missing or narrower ledge, the roof, lip, tongue or lip gap of the earlier design and a closed window each fail the
    check that is meant to catch them."""
    items = exported.controller.assembly
    body = next(item for item in items if item.name == controller_parts.PART_BACK_BODY)
    added, removed = mistake()
    solid = solids.from_mesh(body.mesh)
    if not solids.is_empty(added):
        solid = solids.union([solid, added])
    if not solids.is_empty(removed):
        solid = solids.difference(solid, removed)
    changed = mesh_models.PartMesh(spec=body.spec, mesh=solids.to_mesh(solid))
    model = fit_assembly.Assembly([changed if item.name == body.name else item for item in items])
    failed = [check.name for check in fit_battery.measure(model).checks if not check.passed]
    assert any(failing in name for name in failed), failed


def test_the_pictures_of_the_controller_tray_are_drawn(exported: Exported, tmp_path: pathlib.Path) -> None:
    """Each render is written, is not blank, and shows everything its legend names."""
    records = renders_controller.render_all(exported.controller.assembly, exported.row, tmp_path)
    records |= renders_battery.render_all(exported.controller.assembly, tmp_path)
    assert set(records) == {*renders_controller.RENDER_NAMES, *renders_battery.RENDER_NAMES}
    for name, record in records.items():
        pixels = numpy.asarray(matplotlib.image.imread(str(tmp_path / f"{name}.png")))
        assert len(numpy.unique(pixels.reshape(-1, pixels.shape[2]), axis=0)) >= _MIN_PICTURE_COLORS
        assert set(record.legend_kinds) == set(record.visible_kinds)
