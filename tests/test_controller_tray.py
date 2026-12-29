"""The controller tray: its layout checks, its fit checks, their reaction to mistakes, and its pictures."""

# pyright: reportUnknownMemberType=false, reportUnknownArgumentType=false, reportUnknownVariableType=false
# (matplotlib ships incomplete type information)

import math
import pathlib
import typing

import manifold3d
import matplotlib.image
import numpy
import pytest

from lit_card_tray import constants
from lit_card_tray.layout import (
    battery_bay,
    cards,
    check_battery,
    check_controller,
    check_grille,
    check_program_header,
    compartment,
    controller_joint,
    controller_tray,
    fasteners,
    floor,
    grille,
    powerboost,
)
from lit_card_tray.mechanical import (
    controller_parts,
    detailed,
    fit_assembly,
    fit_battery,
    fit_checks,
    fit_controller,
    fit_controller_board,
    fit_deck,
    fit_lower_joint,
    fit_overhang,
    fit_print,
    fit_program_header,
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
_JOINT_DROP: float = 3.0
_BELOW_PACK: float = 0.3
_SCREW_DROP: float = 0.5
_NARROWING: float = 0.3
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
    assert check_battery.problems() == []
    assert check_grille.problems() == []
    assert check_program_header.problems() == []


@pytest.mark.parametrize(
    "name, value",
    [
        ("CONTROLLER_SLANT_FOOT_X", 50.0),
        ("CONTROLLER_SLANT_WALL_THICKNESS", 1.0),
        ("CONTROLLER_POWERBOOST_ROW_Y", 13.5),
        ("CONTROLLER_POWERBOOST_LUG_HALF_SIZE", 2.5),
        ("CONTROLLER_POWERBOOST_LUG_TOP_HEIGHT", 2.4),
        ("CONTROLLER_POWERBOOST_LUG_RIDGE_HALF_WIDTH", 2.0),
        ("POWERBOOST_BACK_JOINT_RADIUS", 1.6),
        ("CONTROLLER_SENSOR_ROW_Y", -6.0),
        ("CONTROLLER_BAY_SKIN_THICKNESS", 0.2),
        ("CONTROLLER_LIP_LENGTH", 2.5),
        ("CONTROLLER_TONGUE_THICKNESS", 3.5),
        ("CONTROLLER_LEAD_NOTCH_DEPTH", 1.0),
        ("CONTROLLER_JOINT_SCREW_Z", 47.0),
        ("CONTROLLER_JOINT_SCREW_Y", 30.5),
        ("CONTROLLER_GRILLE_SHIFT", 1.0),
        ("CONTROLLER_GRILLE_PITCH", 2.0),
        ("CONTROLLER_GRILLE_SEGMENT_LENGTH", 14.0),
        ("CONTROLLER_BUTTON_ZONE_RADIUS", 4.0),
        ("CONTROLLER_LAP_LAND", 0.2),
        ("CONTROLLER_PROGRAM_SOCKET_CLEARANCE", 2.0),
        ("CONTROLLER_PROGRAM_SOCKET_SIZE", (2.54, 7.62, 11.0)),
        ("CONTROLLER_PROGRAM_SOCKET_SIZE", (3.3, 7.62, 14.0)),
        ("CONTROLLER_PROGRAM_RELIEF_DEPTH", 1.2),
        ("CONTROLLER_LOWER_JOINT_SCREW_Y", 21.0),
        ("CONTROLLER_LOWER_JOINT_SCREW_Y", 24.0),
        ("CONTROLLER_LOWER_JOINT_HEAD_RECESS_DEPTH", 1.4),
        ("CONTROLLER_LOWER_JOINT_PAD_TOP_Z", 2.6),
        ("CONTROLLER_USB_PLUG_MARGIN", 0.1),
        ("CONTROLLER_USB_PLUG_SHEATH_SIZE", (5.8, 16.0)),
        ("CONTROLLER_SENSOR_SEAT_DEPTH", 2.6),
    ],
)
def test_a_wrong_constant_is_reported(
    monkeypatch: pytest.MonkeyPatch, name: str, value: float | tuple[float, ...]
) -> None:
    """A wall too thin or too far back, a part in the way, a tongue too stiff, a slit too open or a rib too thin is
    found, in a message that names the constant."""
    monkeypatch.setattr(constants, name, value)
    assert any(name in problem for problem in check_controller.problems())


def test_the_programming_connector_goes_straight_down_onto_the_header() -> None:
    """The opening is the connector with its clearance, centred on the middle pin, and the connector stands above the deck
    with the whole length of the pins inside while the bare pins stay below it."""
    opening = controller_tray.program_opening_box()
    assert (opening.x_span.start, opening.x_span.end) == pytest.approx((3.81, 7.35))
    assert (opening.y_span.start, opening.y_span.end) == pytest.approx((-10.65, -2.03))
    assert opening.z_span.end == constants.WALL_TOP_Z
    socket = controller_tray.program_socket_box()
    pins = controller_tray.program_header_pins()
    assert socket.z_span.start == controller_tray.program_header_body().z_span.end
    assert socket.z_span.end - constants.WALL_TOP_Z == pytest.approx(2.14)
    assert constants.WALL_TOP_Z - pins[0].z_span.end == pytest.approx(5.86)
    assert pins[1].y_span.center == pytest.approx(opening.y_span.center)


def test_the_lean_angle_is_derived_from_the_lid_gap_of_ten_cards(monkeypatch: pytest.MonkeyPatch) -> None:
    """The cards lean at 14.16 degrees, and a thicker floor changes the angle while the two gaps to the lid stay equal."""
    assert math.degrees(controller_tray.lean_angle()) == pytest.approx(14.1604, abs=0.001)
    ten_cards = cards.stack_lid_clearance(constants.PILE_CARD_COUNT)
    assert controller_tray.card_lid_gap() == pytest.approx(ten_cards)

    original = controller_tray.lean_angle()
    monkeypatch.setattr(constants, "CONTROLLER_FLOOR_THICKNESS", 4.0)
    assert controller_tray.lean_angle() != pytest.approx(original)
    assert controller_tray.card_lid_gap() == pytest.approx(ten_cards)


def test_the_grille_has_its_slits_and_open_area() -> None:
    """Eighteen slits, none in a solid zone, closed to a view from above."""
    slits = grille.slits()
    assert len(slits) == 18
    assert grille.open_area() == pytest.approx(226.2, abs=0.5)
    assert grille.flow_area() == pytest.approx(202.3, abs=0.5)
    low, high = grille.sight_band()
    assert math.degrees(low) == pytest.approx(5.7, abs=0.1)
    assert math.degrees(high) == pytest.approx(42.0, abs=0.1)
    for zone in grille.solid_zones():
        shape = grille.zone_shape(zone)
        assert all(grille.swept_strip(slit).intersection(shape).area < 1e-6 for slit in slits), zone.name


def test_the_slits_follow_the_solid_zones(monkeypatch: pytest.MonkeyPatch) -> None:
    """Larger zones for a larger button and sensor leave fewer or shorter slits, still clear of the zones."""
    before = grille.open_area()
    monkeypatch.setattr(constants, "CONTROLLER_BUTTON_ZONE_RADIUS", 12.0)
    monkeypatch.setattr(constants, "CONTROLLER_SENSOR_ZONE_RADIUS", 8.0)
    assert grille.open_area() < before
    assert not [problem for problem in check_grille.problems() if "solid zone" in problem]


def test_the_controller_tray_is_three_pieces() -> None:
    """Back, middle and front, named as their STL files."""
    assert [piece.name for piece in controller_tray.printed_pieces()] == [
        "controller_tray_back_body",
        "controller_tray_middle_body",
        "controller_tray_front_body",
    ]


def test_the_joint_and_the_powerboost_have_their_fasteners() -> None:
    """Screws with inserts each, engaged far enough: four for the joint, four for the PowerBoost."""
    assert len(fasteners.controller_joint_fasteners()) == 4
    assert len(fasteners.powerboost_fasteners()) == 4
    assert controller_joint.insert_engagement() == pytest.approx(2.3)
    assert controller_joint.lower_insert_engagement() == pytest.approx(2.5)
    assert controller_joint.lower_head_above_floor() == pytest.approx(0.2)
    assert powerboost.insert_engagement() == pytest.approx(2.4)
    assert powerboost.iron_room() == pytest.approx(5.44)


def test_the_lower_screws_of_the_powerboost_go_through_the_shield_leg_holes() -> None:
    """Upper two screws first, then the two at the shield leg holes of the USB-A footprint, 13.14 apart."""
    axes = [(hole.y_span.start, hole.z_span.start) for hole in powerboost.insert_holes()]
    assert [value for axis in axes[2:] for value in axis] == pytest.approx([0.2475, 16.191, 13.3875, 16.191])
    assert [hole.radius for hole in powerboost.plate_holes()] == pytest.approx([1.25, 1.25, 1.15, 1.15])
    assert powerboost.parts_box().z_span.start == pytest.approx(powerboost.row_z(30.0))


def test_the_lower_lugs_of_the_powerboost_leave_room_for_the_solder_joints() -> None:
    """45 degree shoulders and gussets, walls of the insert holes, and the clearances to the joints and the wires."""
    for lug in powerboost.lower_lugs():
        points = lug.profile
        for first, second in ((points[2], points[3]), (points[4], points[5])):
            assert abs(second.row_y - first.row_y) == pytest.approx(abs(second.row_z - first.row_z))
        assert (lug.x_span.start, lug.x_span.end) == pytest.approx((11.55, 14.75))
    for gusset in powerboost.lower_lug_gussets():
        wall, face, high = gusset.profile
        assert high.z - wall.z == pytest.approx(face.x - wall.x)
        assert gusset.y_span.length == pytest.approx(1.6)
    assert check_battery.lug_shoulder_wall() == pytest.approx(1.0956, abs=1e-3)
    assert check_battery.lug_joint_clearance() == pytest.approx(0.4415, abs=1e-3)
    assert check_battery.lug_wire_room() >= 2.0
    assert min(point.row_z for point in powerboost.lower_lugs()[0].profile) == pytest.approx(13.241)


def test_the_controller_tray_has_no_opening_toward_the_box_wall() -> None:
    """The only notch for a connector is in the -Y side wall."""
    assert controller_tray.connector_notch().y_span.end < 0


def test_the_back_piece_is_printed_deck_down() -> None:
    """Only the back piece is turned; it stands as high as the tray's walls."""
    back, middle, front = controller_tray.printed_pieces()
    assert back.deck_down and not middle.deck_down and not front.deck_down
    assert back.print_height == pytest.approx(56.0)


def test_the_compartment_has_a_flat_ceiling_of_its_own() -> None:
    """The ceiling is flat under the deck while that of the regular tray still rises toward the back."""
    assert controller_tray.ceiling_z() == pytest.approx(53.0)
    assert [point.z for point in controller_tray.compartment_profile()[2:]] == pytest.approx([53.0, 53.0])
    assert compartment.driver_compartment_profile()[-1].z > compartment.driver_compartment_profile()[-2].z
    assert compartment.driver_compartment_profile()[-1].z == pytest.approx(54.6)
    assert controller_tray.board_ceiling_clearance() == pytest.approx(7.9)


def test_the_45_degree_faces_of_the_back_piece_are_toward_the_print_bed() -> None:
    """The lugs carry their gussets on top, the tenons are cut back at the top and the notch has a sloped bottom."""
    for lug in controller_tray.lugs():
        assert min(point.z for point in lug.gusset) == pytest.approx(lug.block.z_span.end)
    low, high = constants.CONTROLLER_TENON_Z_SPAN
    panel = controller_tray.panel_x()
    for tenon in controller_tray.tenons():
        corners = [value for point in tenon.profile for value in (point.x, point.z)]
        assert corners == pytest.approx([panel, low, panel + 3.0, low, panel + 3.0, high - 3.0, panel, high])
    notch = [(point.x, point.z) for point in controller_tray.connector_notch_profile()]
    assert notch[1][1] - notch[0][1] == pytest.approx(notch[1][0] - notch[0][0])
    assert notch[2][1] == pytest.approx(notch[3][1])


def test_the_sensor_rests_on_a_cone_and_the_usb_opening_is_an_obround() -> None:
    """Lead hole, cone and seat at their levels, and the opening round the sheath with its margin."""
    lead, seat = controller_tray.sensor_lead_hole(), controller_tray.sensor_seat()
    assert (lead.z_span.start, lead.z_span.end) == pytest.approx((53.0, 53.3))
    assert seat.z_span.start == pytest.approx(54.0)
    assert controller_tray.sensor_body().z_span.start == pytest.approx(53.8)
    opening = powerboost.usb_opening()
    assert (opening.x_span.length, opening.y_span.length) == pytest.approx((6.8, 11.1))
    assert [cap.radius for cap in powerboost.usb_opening_caps()] == pytest.approx([3.4, 3.4])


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
        fit_checks.HEADING_CONTROLLER_PROGRAM,
        fit_checks.HEADING_CONTROLLER_BATTERY,
        fit_checks.HEADING_CONTROLLER_JOINT,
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


def test_the_bridges_of_the_controller_tray_are_the_ones_the_design_contains(exported: Exported) -> None:
    """The back piece is bridged at the two foot blocks (on support), the solder reliefs and the header pocket, the middle
    piece at the two bay roofs and the two screw head recesses, and the front piece nowhere."""
    bridges = {
        check.name.split(":")[0]: check
        for check in exported.report.checks
        if check.heading == fit_checks.HEADING_CONTROLLER_PRINTED and "every horizontal bridge" in check.name
    }
    assert set(bridges) == {f"controller tray {piece} body" for piece in ("back", "middle", "front")}
    assert all(check.passed for check in bridges.values())
    back = bridges["controller tray back body"].detail
    assert f"{fit_overhang.KIND_FOOT_BLOCK} 2 of 2" in back
    assert f"{fit_overhang.KIND_RELIEF} 2 of 2" in back
    assert f"{fit_controller.KIND_PROGRAM_POCKET} 1 of 1" in back
    assert f"{fit_controller.KIND_BAY_ROOF} 2 of 2" in bridges["controller tray middle body"].detail
    assert f"{fit_controller.KIND_HEAD_RECESS} 2 of 2" in bridges["controller tray middle body"].detail
    assert "none expected" in bridges["controller tray front body"].detail


def test_pieces_are_watertight_and_fit_the_box(exported: Exported) -> None:
    """The three pieces are single closed solids inside the width of a row."""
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


def _nothing() -> solids.Solid:
    return solids.union([])


def _changed(
    exported: Exported, name: str, added: solids.Solid, removed: solids.Solid
) -> fit_assembly.Assembly:
    """The exported assembly with plastic added to and taken from one part."""
    items = exported.controller.assembly
    part = next(item for item in items if item.name == name)
    solid = solids.from_mesh(part.mesh)
    if not solids.is_empty(removed):
        solid = solids.difference(solid, removed)
    if not solids.is_empty(added):
        solid = solids.union([solid, added])
    changed = mesh_models.PartMesh(spec=part.spec, mesh=solids.to_mesh(solid))
    return fit_assembly.Assembly([changed if item.name == name else item for item in items])


def _low_roof() -> tuple[solids.Solid, solids.Solid]:
    """The flat tops of the bay are 1 mm lower."""
    roof, z = battery_bay.bay_roof_x_span(), battery_bay.bay_roof_z()
    inner, half = floor.inner_half_width(), floor.half_width()
    slabs = [solids.block((roof.start, roof.end), span, (z - 1.0, z + _CUT_MARGIN)) for span in ((-half, -inner), (inner, half))]
    return solids.union(slabs), _nothing()


def _no_lip() -> tuple[solids.Solid, solids.Solid]:
    """The lip of the tongue is cut off below the lowest line of the battery."""
    tongue, lip = battery_bay.tongue_x_span(), battery_bay.lip_y_span()
    removed = solids.block(
        (tongue.start - _CUT_MARGIN, tongue.end + _CUT_MARGIN),
        (lip.start - _CUT_MARGIN, lip.end + _CUT_MARGIN),
        (constants.CONTROLLER_BATTERY_BOTTOM_Z - _BELOW_PACK, constants.CONTROLLER_LIP_TOP_Z + _CUT_MARGIN),
    )
    return _nothing(), removed


def _no_skin() -> tuple[solids.Solid, solids.Solid]:
    """The bay is open on the -Y face."""
    skin, pack = battery_bay.skin_y_span(), battery_bay.battery_box()
    removed = solids.block(
        (pack.x_span.start - 1.0, pack.x_span.end + 1.0),
        (skin.start - _CUT_MARGIN, skin.end + _CUT_MARGIN),
        (pack.z_span.start - 0.3, pack.z_span.end + 0.3),
    )
    return _nothing(), removed


def _no_notch() -> tuple[solids.Solid, solids.Solid]:
    """The lead notch is filled."""
    notch = battery_bay.lead_notch()
    outline = [(point.x, point.z) for point in notch.profile]
    section = manifold3d.CrossSection([outline])
    if section.area() == 0.0:
        section = manifold3d.CrossSection([outline[::-1]])
    filled = section.extrude(notch.y_span.length).rotate((90.0, 0.0, 0.0)).translate((0.0, notch.y_span.end, 0.0))
    return filled, _nothing()


def _no_deck_seat() -> tuple[solids.Solid, solids.Solid]:
    """The seat of the deck is not cut from the side walls."""
    half, inner = floor.half_width(), floor.inner_half_width()
    deck = controller_tray.deck_z_span()
    x_span = (controller_tray.card_part_start_x(), controller_tray.deck_top_front_x())
    walls = [solids.block(x_span, span, (deck.start - _CUT_MARGIN, deck.end)) for span in ((-half, -inner), (inner, half))]
    return solids.union(walls), _nothing()


@pytest.mark.parametrize(
    "mistake, failing",
    [
        (_low_roof, "battery does not overlap the middle piece"),
        (_no_lip, "every movement out of its place is stopped"),
        (_no_skin, "every movement out of its place is stopped"),
        (_no_notch, "battery lead does not overlap the middle piece"),
    ],
)
def test_a_mistake_in_the_battery_bay_is_refused(
    exported: Exported, mistake: typing.Callable[[], tuple[solids.Solid, solids.Solid]], failing: str
) -> None:
    """A lower roof, a missing lip, skin or lead notch each fail the check that is meant to catch them."""
    model = _changed(exported, controller_parts.PART_MIDDLE_BODY, *mistake())
    failed = [check.name for check in fit_battery.measure(model).checks if not check.passed]
    assert any(failing in name for name in failed), failed


def test_a_middle_piece_without_the_deck_seat_is_refused(exported: Exported) -> None:
    """Side walls up to the deck overlap the back piece."""
    model = _changed(exported, controller_parts.PART_MIDDLE_BODY, *_no_deck_seat())
    failed = [check.name for check in fit_deck.measure(model).checks if not check.passed]
    assert "back piece and middle piece do not overlap" in failed


def test_slits_cut_straight_down_are_refused(exported: Exported) -> None:
    """Upright slits can be seen through."""
    top, under = controller_tray.deck_z_span().end, controller_tray.deck_z_span().start
    filled: list[solids.Solid] = []
    upright: list[solids.Solid] = []
    for slit in grille.slits():
        xs = [point.x for point in slit.profile]
        start = min(point.x for point in slit.profile if point.z == top)
        y_span = (slit.y_span.start, slit.y_span.end)
        filled.append(solids.block((min(xs), max(xs)), y_span, (under, top)))
        upright.append(solids.block((start, start + constants.CONTROLLER_GRILLE_SLIT_WIDTH), y_span, (under - 1.0, top + 1.0)))
    items = exported.controller.assembly
    back = next(item for item in items if item.name == controller_parts.PART_BACK_BODY)
    solid = solids.difference(solids.union([solids.from_mesh(back.mesh), *filled]), solids.union(upright))
    changed = mesh_models.PartMesh(spec=back.spec, mesh=solids.to_mesh(solid))
    straight = fit_assembly.Assembly([changed if item.name == back.name else item for item in items])
    failed = [check.name for check in fit_deck.measure(straight).checks if not check.passed]
    assert "grille: no vertical line of sight through any slit" in failed


def _no_opening() -> tuple[solids.Solid, solids.Solid]:
    """The opening above the programming header is filled."""
    opening = controller_tray.program_opening_box()
    return solids.block(
        (opening.x_span.start - _CUT_MARGIN, opening.x_span.end + _CUT_MARGIN),
        (opening.y_span.start - _CUT_MARGIN, opening.y_span.end + _CUT_MARGIN),
        (opening.z_span.start, constants.WALL_TOP_Z),
    ), _nothing()


def _low_ceiling() -> tuple[solids.Solid, solids.Solid]:
    """The compartment ceiling over the programming header is 3 mm lower."""
    socket = controller_tray.program_socket_box()
    return solids.block(
        (constants.TRAY_START_X, compartment.compartment_wall_span().start),
        (socket.y_span.start, socket.y_span.end),
        (controller_tray.ceiling_z() - 3.0, controller_tray.ceiling_z()),
    ), _nothing()


def _no_pocket() -> tuple[solids.Solid, solids.Solid]:
    """The pocket behind the solder joints of the programming header is filled."""
    pocket = controller_tray.program_header_relief()
    return solids.block(
        (pocket.x_span.start, pocket.x_span.end + _CUT_MARGIN),
        (pocket.y_span.start - _CUT_MARGIN, pocket.y_span.end + _CUT_MARGIN),
        (pocket.z_span.start - _CUT_MARGIN, pocket.z_span.end + _CUT_MARGIN),
    ), _nothing()


@pytest.mark.parametrize(
    "mistake, failing",
    [
        (_no_opening, "programming connector: clearance to the tray all round, seated on the header"),
        (_low_ceiling, "programming header: distance to the tray while the board slides in"),
        (_no_pocket, "programming pocket: depth of its floor"),
    ],
)
def test_a_mistake_at_the_programming_header_is_refused(
    exported: Exported, mistake: typing.Callable[[], tuple[solids.Solid, solids.Solid]], failing: str
) -> None:
    """A filled opening or pocket fails the check that is meant to catch it."""
    model = _changed(exported, controller_parts.PART_BACK_BODY, *mistake())
    failed = [check.name for check in fit_program_header.measure(model, paths.PCB_DIR).checks if not check.passed]
    assert any(name.startswith(failing) for name in failed), failed


def test_a_programming_connector_thicker_than_the_pin_height_is_refused(
    exported: Exported, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A housing 3.3 mm thick would be inside the controller board."""
    monkeypatch.setattr(constants, "CONTROLLER_PROGRAM_SOCKET_SIZE", (3.3, 7.62, 14.0))
    socket = controller_tray.program_socket_box()
    thicker = solids.block(
        (socket.x_span.start, socket.x_span.end),
        (socket.y_span.start, socket.y_span.end),
        (socket.z_span.start, socket.z_span.end),
    )
    model = _changed(exported, controller_parts.PART_PROGRAM_SOCKET, thicker, _nothing())
    failed = [check.name for check in fit_program_header.measure(model, paths.PCB_DIR).checks if not check.passed]
    assert "programming connector: gap from its housing to the component face of the board" in failed


def test_joint_screws_set_too_low_are_refused(exported: Exported) -> None:
    """A joint 3 mm lower puts the screwdriver into the controller board."""
    items = exported.controller.assembly
    screws = next(item for item in items if item.name == controller_parts.PART_JOINT_SCREWS)
    lowered = solids.translated(solids.from_mesh(screws.mesh), (0.0, 0.0, -_JOINT_DROP))
    changed = mesh_models.PartMesh(spec=screws.spec, mesh=solids.to_mesh(lowered))
    model = fit_assembly.Assembly([changed if item.name == screws.name else item for item in items])
    failed = [check for check in fit_deck.measure(model).checks if not check.passed]
    screwdriver = [check for check in failed if check.name.startswith("screwdriver reaches joint screw")]
    assert len(screwdriver) == 2
    assert all("the controller board and its parts" in check.detail for check in screwdriver)


def _failed_printed(exported: Exported, back: solids.Solid) -> list[str]:
    """The failed checks of the printed pieces with the back STL replaced by ``back``."""
    name = controller_parts.PART_BACK_BODY
    printed = {**exported.printed.printed, name: solids.to_mesh(back)}
    meshes = mesh_models.ControllerMeshes(printed=printed, assembly=exported.printed.assembly)
    return [check.name for check in fit_controller.measure_printed(meshes).checks if not check.passed]


def _back_stl(exported: Exported) -> solids.Solid:
    return solids.from_mesh(exported.printed.printed[controller_parts.PART_BACK_BODY])


@pytest.mark.parametrize("mistake", ["upright", "mirrored"])
def test_a_back_piece_exported_upright_or_mirrored_is_refused(exported: Exported, mistake: str) -> None:
    """The STL has to be the piece of the assembly turned deck down."""
    part = next(item for item in exported.printed.assembly if item.name == controller_parts.PART_BACK_BODY)
    back = solids.from_mesh(part.mesh) if mistake == "upright" else _back_stl(exported).mirror((0.0, 1.0, 0.0))
    failed = _failed_printed(exported, back)
    assert any("turned back into the row frame" in name for name in failed), failed


def test_a_lug_without_its_45_degree_face_is_refused(exported: Exported) -> None:
    """Without it the lug is an overhang in the deck down print."""
    lug = controller_tray.lugs()[2]
    top, bed = lug.block.z_span.end, constants.WALL_TOP_Z
    gusset_top = max(point.z for point in lug.gusset)
    removed = solids.block(
        (lug.block.x_span.start, lug.block.x_span.end),
        (-lug.block.y_span.end, -lug.block.y_span.start + _CUT_MARGIN),
        (bed - gusset_top - _CUT_MARGIN, bed - top),
    )
    failed = _failed_printed(exported, solids.difference(_back_stl(exported), removed))
    assert any("every horizontal bridge is one the design contains" in name for name in failed), failed


def test_a_post_under_a_foot_block_is_refused(exported: Exported) -> None:
    """The support under a foot block stands on a ceiling with nothing on it."""
    base = constants.WALL_TOP_Z - controller_tray.ceiling_z()
    post = solids.block((2.0, 4.0), (18.0, 20.0), (base - _CUT_MARGIN, base + 10.0))
    failed = _failed_printed(exported, solids.union([_back_stl(exported), post]))
    assert any(f"the space under the {fit_overhang.KIND_FOOT_BLOCK} is open" in name for name in failed), failed


def test_a_filled_head_recess_of_the_lower_joint_is_refused(exported: Exported) -> None:
    """A screw head has no room in the pad."""
    recess = controller_joint.lower_head_recesses()[0]
    plug = solids.cylinder(
        2, (recess.z_span.start, recess.z_span.end), (recess.x_span.start, recess.y_span.start), recess.diameter
    )
    model = _changed(exported, controller_parts.PART_MIDDLE_BODY, plug, _nothing())
    failed = [check.name for check in fit_lower_joint.measure(model).checks if not check.passed]
    assert "lower joint screws do not overlap the middle piece" in failed


def test_a_missing_pad_of_the_lower_joint_is_refused(exported: Exported) -> None:
    """Without its pad the middle piece does not meet the lug."""
    pad = controller_joint.lower_pads()[0]
    removed = solids.block(
        (pad.x_span.start - _CUT_MARGIN, pad.x_span.end + _CUT_MARGIN),
        (pad.y_span.start - _CUT_MARGIN, pad.y_span.end + _CUT_MARGIN),
        (controller_tray.floor_top_z(), pad.z_span.end + _CUT_MARGIN),
    )
    model = _changed(exported, controller_parts.PART_MIDDLE_BODY, _nothing(), removed)
    failed = [check.name for check in fit_deck.measure(model).checks if not check.passed]
    assert any("under both lower joint lugs" in name for name in failed), failed


def test_lower_joint_screws_set_too_low_are_refused(exported: Exported) -> None:
    """A screw head below the floor of the box."""
    items = exported.controller.assembly
    screws = next(item for item in items if item.name == controller_parts.PART_LOWER_JOINT_SCREWS)
    lowered = solids.translated(solids.from_mesh(screws.mesh), (0.0, 0.0, -_SCREW_DROP))
    changed = mesh_models.PartMesh(spec=screws.spec, mesh=solids.to_mesh(lowered))
    model = fit_assembly.Assembly([changed if item.name == screws.name else item for item in items])
    failed = [check.name for check in fit_lower_joint.measure(model).checks if not check.passed]
    assert "lower joint screws: head above the box floor" in failed


def test_a_lower_lug_in_the_way_of_the_powerboost_is_refused(exported: Exported) -> None:
    """A lug that reaches to Y 15 is in the column the PowerBoost goes up."""
    lug = controller_joint.lower_lugs()[0]
    block = solids.block(
        (controller_tray.panel_x(), max(point.x for point in lug.profile)),
        (15.0, lug.y_span.end),
        (controller_joint.lower_lug_underside_z(), 8.0),
    )
    model = _changed(exported, controller_parts.PART_BACK_BODY, block, _nothing())
    failed = [check.name for check in fit_battery.measure(model).checks if not check.passed]
    assert "PowerBoost goes straight up into the chamber from below" in failed


def test_a_lower_lug_of_the_powerboost_without_shoulders_is_refused(exported: Exported) -> None:
    """A square lug reaches into the solder joint beside it."""
    lug = powerboost.lower_lugs()[0]
    across = [point.row_y for point in lug.profile]
    up = [point.row_z for point in lug.profile]
    block = solids.block((lug.x_span.start, lug.x_span.end), (min(across), max(across)), (min(up), max(up)))
    model = _changed(exported, controller_parts.PART_BACK_BODY, block, _nothing())
    failed = [check.name for check in fit_battery.measure(model).checks if not check.passed]
    assert "solder joints on the back of the PowerBoost do not overlap the back piece" in failed


def test_a_block_in_the_way_of_the_button_is_refused(exported: Exported) -> None:
    """The button comes in under the deck from the front."""
    button = controller_tray.button_body()
    middle_z = button.z_span.center - 12.0
    block = solids.block(
        (30.0, 32.0), (button.y_span.start - 2.0, button.y_span.start + 2.0), (middle_z - 1.0, middle_z + 1.0)
    )
    model = _changed(exported, controller_parts.PART_BACK_BODY, block, _nothing())
    findings = fit_controller_board.measure(model, fit_assembly.Assembly(exported.row), paths.PCB_DIR)
    failed = [check.name for check in findings.checks if not check.passed]
    assert any(name.startswith("push button comes in under the deck") for name in failed), failed


def test_a_rectangular_usb_opening_is_refused(exported: Exported) -> None:
    """The corners of the obround are part of the closed deck."""
    opening = powerboost.usb_opening()
    removed = solids.block(
        (opening.x_span.start, opening.x_span.end),
        (opening.y_span.start, opening.y_span.end),
        (opening.z_span.start - _CUT_MARGIN, opening.z_span.end + _CUT_MARGIN),
    )
    model = _changed(exported, controller_parts.PART_BACK_BODY, _nothing(), removed)
    findings = fit_controller.measure_tray(model, fit_assembly.Assembly(exported.row))
    failed = [check.name for check in findings.checks if not check.passed]
    assert any("the deck is closed from above" in name for name in failed), failed


def test_a_usb_opening_too_narrow_for_the_sheath_is_refused(exported: Exported) -> None:
    """0.3 mm less on one side leaves too little room round the sheath."""
    opening = powerboost.usb_opening()
    middle_y = opening.y_span.center
    strip = solids.block(
        (opening.x_span.end - _NARROWING, opening.x_span.end + _CUT_MARGIN),
        (middle_y - 1.0, middle_y + 1.0),
        (opening.z_span.start, opening.z_span.end),
    )
    model = _changed(exported, controller_parts.PART_BACK_BODY, strip, _nothing())
    failed = [check.name for check in fit_battery.measure(model).checks if not check.passed]
    assert "micro-B plug sheath: room on each side above the mouth" in failed


def test_the_pictures_of_the_controller_tray_are_drawn(exported: Exported, tmp_path: pathlib.Path) -> None:
    """Each render is written, is not blank, and shows everything its legend names."""
    records = renders_controller.render_all(exported.controller.assembly, exported.row, tmp_path)
    records |= renders_battery.render_all(exported.controller.assembly, tmp_path)
    assert set(records) == {*renders_controller.RENDER_NAMES, *renders_battery.RENDER_NAMES}
    for name, record in records.items():
        pixels = numpy.asarray(matplotlib.image.imread(str(tmp_path / f"{name}.png")))
        assert len(numpy.unique(pixels.reshape(-1, pixels.shape[2]), axis=0)) >= _MIN_PICTURE_COLORS
        assert set(record.legend_kinds) == set(record.visible_kinds)
