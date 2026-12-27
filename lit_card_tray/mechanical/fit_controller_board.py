"""
Fit checks of the controller board in its compartment and of the parts in the deck: clearances, the lugs it rests on, its
screws and solder joints, the way it goes in, the room for the push button, the light sensor and the wires of the board's
wire holes, and the board files against the layout.
"""

import pathlib

from lit_card_tray import constants, models
from lit_card_tray.layout import compartment, controller_tray, driver, floor, frames
from lit_card_tray.mechanical import (
    controller_parts,
    fit_assembly,
    fit_chain,
    fit_controller,
    fit_driver,
    fit_results,
    fit_sweeps,
    parts,
    pcb_data,
    scad_controller,
    solids,
)
from lit_card_tray.mechanical import models as mech_models

_BELOW_FLOOR: float = -1.0
"""Z from which things are pushed up into the control chamber from below."""

_CHAMBER_PROBE_Y: float = -11.0
"""Y of the rays that measure the chamber, clear of the holes in the deck."""

_CHAMBER_PROBE_Z: float = 50.0
"""Z of the ray that measures the width of the chamber, above the lead channel."""

_DECK_STAND_OFF: float = 2.0
"""How far below the deck the button body is cut off before its distance to the walls is measured."""

_SIDE_WALL_PROBE_X: float = 0.1
"""How far in front of the lugs the side walls are cut out, so that the lugs do not count as wall."""

_LUG_AREA_TOLERANCE: float = 0.05
"""Largest difference in mm^2 between the contact area of a lug here and in the regular tray."""

_WIRE_HOLES_REFERENCE: str = "J4"
"""Reference of the wire holes of the controller board, which are the driver board's J4 holes."""

_WIRE_INSULATION_DIAMETER: float = 1.7
"""Outside diameter of the insulated AWG 22 wire that is soldered into a wire hole."""

_MIN_WIRE_CLEARANCE: float = 0.4
"""Smallest distance from a wire running straight back from its hole to the tray."""


def measure(model: fit_assembly.Assembly, regular: fit_assembly.Assembly, pcb_dir: pathlib.Path) -> mech_models.Findings:
    """The board in its compartment and the parts in the deck."""
    checks = [
        *_board_file_checks(pcb_dir),
        *_clearances(model),
        *_lugs(model, regular),
        *_overlaps(model),
        *_screw_checks(model),
        *_joint_checks(model, pcb_dir),
        *_chamber_checks(model),
        *_wire_checks(model, pcb_dir),
    ]
    insertion = fit_sweeps.sweep_check(
        "controller board goes in straight from the back",
        _swept_volume(model),
        {"the controller tray": fit_controller.tray_body(model)},
    )
    return mech_models.Findings(checks=checks, measurements=_room_measurements(model)) + insertion


###### PRIVATE ######

#### Board files ####


def _board_file_checks(pcb_dir: pathlib.Path) -> list[mech_models.CheckResult]:
    """The outline is the driver board's, the holes of the pin header are where the layout has the connector and the wire
    holes are the driver board's J4 holes."""
    placement = pcb_data.load_placement(pcb_data.CONTROLLER_BOARD, pcb_dir)
    outline = [
        mech_models.Expected(label=label, measured=measured, expected=expected)
        for label, measured, expected in (
            ("width", placement.board_length, constants.DRIVER_BOARD_WIDTH),
            ("height", placement.board_width, constants.DRIVER_BOARD_HEIGHT),
            ("thickness", placement.board_thickness, constants.DRIVER_BOARD_THICKNESS),
        )
    ]
    holes = pcb_data.read_plated_holes(pcb_data.CONTROLLER_BOARD, pcb_dir)
    checks = [fit_results.all_match("controller board: outline against the driver board's", outline)]
    return [*checks, *_header_hole_checks(holes), *_wire_hole_checks(_wire_holes(pcb_dir))]


def _header_hole_checks(holes: list[mech_models.BoardHole]) -> list[mech_models.CheckResult]:
    reference = pcb_data.CONTROLLER_HEADER_REFERENCE
    kind = models.ChainConnectorKind.HEADER
    found = sorted((hole for hole in holes if hole.reference == reference), key=lambda hole: -hole.center_y)
    pins = driver.chain_pins(kind)
    offsets: list[mech_models.Expected] = []
    for hole, pin in zip(found, pins, strict=False):
        offsets.append(mech_models.Expected(label=f"pin {pin.number} x", measured=hole.center_x, expected=pin.center.x))
        offsets.append(mech_models.Expected(label=f"pin {pin.number} y", measured=hole.center_y, expected=pin.center.y))
    return [
        fit_results.check(
            f"controller board: {reference} has one hole for each of the {len(pins)} pins",
            len(found) == len(pins),
            f"{len(found)} holes",
        ),
        fit_results.all_match(f"controller board: holes of {reference} at the holes of the driver board's {kind}", offsets),
    ]


def _wire_hole_checks(found: list[mech_models.BoardPad]) -> list[mech_models.CheckResult]:
    pads = driver.link_pads()
    sizes: list[mech_models.Expected] = []
    for index, (hole, pad) in enumerate(zip(found, pads, strict=False)):
        sizes += [
            mech_models.Expected(label=f"hole {index + 1} {label}", measured=measured, expected=expected)
            for label, measured, expected in (
                ("x", hole.center_x, pad.board_x),
                ("y", hole.center_y, constants.DRIVER_LINK_HOLE_HEIGHT),
                ("pad", hole.size_x, constants.DRIVER_LINK_PAD_DIAMETER),
                ("drill", hole.drill, constants.DRIVER_LINK_HOLE_DRILL),
            )
        ]
    return [
        fit_results.check(
            f"controller board: {_WIRE_HOLES_REFERENCE} has the {len(pads)} holes of the driver board's",
            len(found) == len(pads),
            f"{len(found)} holes",
        ),
        fit_results.all_match(f"controller board: holes of {_WIRE_HOLES_REFERENCE} are the driver board's J4 holes", sizes),
    ]


def _wire_holes(pcb_dir: pathlib.Path) -> list[mech_models.BoardPad]:
    """The pads of the wire holes of the board file, in increasing board x."""
    pads = pcb_data.read_pads(pcb_data.CONTROLLER_BOARD, pcb_dir, (_WIRE_HOLES_REFERENCE,))
    return sorted(pads, key=lambda pad: pad.center_x)


#### Clearances ####


def _board_solids(model: fit_assembly.Assembly) -> solids.Solid:
    return model.union([controller_parts.PART_BOARD, controller_parts.PART_COMPONENTS])


def _clearances(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    body = fit_controller.tray_body(model)
    board = model.solid(controller_parts.PART_BOARD)
    everything = _board_solids(model)
    back_face = frames.driver_face_x(models.BoardSide.BACK)
    inner = constants.DRIVER_COMPARTMENT_HALF_WIDTH
    components = solids.bounds(model.solid(controller_parts.PART_COMPONENTS))
    ceiling = solids.clip(
        body,
        x_range=(constants.TRAY_START_X, back_face),
        y_range=(-inner + solids.CONTACT_PROBE, inner - solids.CONTACT_PROBE),
        z_range=(solids.bounds(board).high[2], solids.UNBOUNDED),
    )
    side_walls = [
        mech_models.Labelled(
            label=label,
            value=solids.min_gap(
                everything, solids.clip(body, x_range=(constants.TRAY_START_X, back_face - _SIDE_WALL_PROBE_X), y_range=y_range)
            ),
        )
        for label, y_range in (("+Y wall", (inner, solids.UNBOUNDED)), ("-Y wall", (-solids.UNBOUNDED, -inner)))
    ]
    foot_blocks = solids.clip(
        body,
        x_range=(-solids.UNBOUNDED, back_face - solids.CONTACT_PROBE),
        y_range=(-inner + solids.CONTACT_PROBE, inner - solids.CONTACT_PROBE),
        z_range=(-solids.UNBOUNDED, solids.bounds(board).low[2]),
    )
    ceiling_gaps = [
        mech_models.Labelled(label=f"part {index}", value=solids.min_gap(piece, ceiling))
        for index, piece in enumerate(model.pieces_of(controller_parts.PART_COMPONENTS))
    ]
    return [
        fit_results.all_equal(
            "controller board and parts to the side walls", side_walls, inner - constants.DRIVER_BOARD_WIDTH / 2, fit_results.ROUND_TOLERANCE_MM
        ),
        fit_results.equals(
            "controller board and parts to the foot blocks below",
            solids.min_gap(everything, foot_blocks),
            constants.FOOT_BLOCK_BOARD_CLEARANCE,
            fit_results.ROUND_TOLERANCE_MM,
        ),
        fit_results.equals(
            "controller board top edge to the ceiling",
            solids.min_gap(board, ceiling),
            compartment.driver_board_ceiling_clearance(),
            fit_results.ROUND_TOLERANCE_MM,
        ),
        fit_results.smallest_at_least("controller parts to the ceiling (each part)", ceiling_gaps, fit_driver.MIN_CEILING_CLEARANCE),
        fit_results.at_most(
            "controller parts: height of the tallest above the component face",
            frames.driver_face_x(models.BoardSide.FRONT) - components.low[0],
            constants.DRIVER_COMPONENT_HEIGHT,
        ),
        fit_results.at_least(
            "tallest controller part to the tray's back plane",
            components.low[0] - solids.bounds(body).low[0],
            constants.DRIVER_COMPONENT_MARGIN,
        ),
    ]


def _lug_area(board: solids.Solid, body: solids.Solid, lug: models.Lug) -> float:
    window = (lug.block.y_span.start, lug.block.y_span.end), (lug.block.z_span.start, lug.block.z_span.end)
    return solids.contact_area(
        solids.clip(board, y_range=window[0], z_range=window[1]),
        solids.clip(body, y_range=window[0], z_range=window[1]),
        solids.CONTACT_PROBE,
        axis=0,
    )


def _lugs(model: fit_assembly.Assembly, regular: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    """The board rests on the four lugs with the same areas as the driver board does."""
    body = fit_controller.tray_body(model)
    board = model.solid(controller_parts.PART_BOARD)
    areas: list[mech_models.Expected] = []
    for index, lug in enumerate(compartment.lugs()):
        measured = _lug_area(board, body, lug)
        expected = _lug_area(regular.solid(parts.PART_DRIVER_BOARD), regular.whole_body(), lug)
        areas.append(mech_models.Expected(label=f"lug {index + 1}", measured=measured, expected=expected))
    touching = [item for item in areas if item.measured > 0.0]
    return [
        fit_results.check(
            "controller board rests on each of its four lugs", len(touching) == len(areas), f"{len(touching)} of {len(areas)} touch"
        ),
        fit_results.all_match("controller board: contact area of each lug against the driver board's (mm^2)", areas, _LUG_AREA_TOLERANCE),
    ]


def _overlaps(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    body = fit_controller.tray_body(model)
    pairs = [
        (controller_parts.PART_BOARD, "the tray", body),
        (controller_parts.PART_COMPONENTS, "the tray", body),
        (controller_parts.PART_HEADER, "the tray", body),
        (controller_parts.PART_JOINTS, "the tray", body),
        (controller_parts.PART_INSERTS, "the tray", body),
        (controller_parts.PART_SCREWS, "the tray", body),
        (controller_parts.PART_BUTTON, "the tray", body),
        (controller_parts.PART_SENSOR, "the tray", body),
        (controller_parts.PART_SCREWS, "the board", model.solid(controller_parts.PART_BOARD)),
        (controller_parts.PART_SCREWS, "the parts", model.solid(controller_parts.PART_COMPONENTS)),
        (controller_parts.PART_HEADER, "the parts", model.solid(controller_parts.PART_COMPONENTS)),
    ]
    return [
        fit_results.zero_volume(f"{name} does not overlap {label}", solids.overlap_volume(model.solid(name), other))
        for name, label, other in pairs
    ]


def _screw_checks(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    front = frames.driver_face_x(models.BoardSide.FRONT)
    heads = solids.pieces(
        solids.clip(model.solid(controller_parts.PART_SCREWS), x_range=(-solids.UNBOUNDED, front - solids.CONTACT_PROBE))
    )
    around = model.union([controller_parts.PART_COMPONENTS, controller_parts.PART_HEADER])
    gaps = [mech_models.Labelled(label=f"screw {index + 1}", value=solids.min_gap(head, around)) for index, head in enumerate(heads)]
    return [fit_results.smallest_at_least("controller board screws: head to the parts", gaps, fit_driver.MIN_HEAD_TO_PARTS)]


def _joint_checks(model: fit_assembly.Assembly, pcb_dir: pathlib.Path) -> list[mech_models.CheckResult]:
    """The solder joint of every plated hole behind the board is clear of the tray."""
    body = fit_controller.tray_body(model)
    expected = scad_controller.controller_joints(pcb_dir)
    rods = model.pieces_of(controller_parts.PART_JOINTS)
    gaps = [mech_models.Labelled(label=f"joint {index + 1}", value=solids.min_gap(rod, body)) for index, rod in enumerate(rods)]
    return [
        fit_results.check(
            "controller board: one solder joint room for each plated hole",
            len(rods) == len(expected),
            f"{len(rods)} rods (expected {len(expected)})",
        ),
        fit_results.smallest_at_least(
            "controller board: distance of each solder joint to the tray (all round)", gaps, fit_chain.MIN_JOINT_CLEARANCE
        ),
    ]


def _swept_volume(model: fit_assembly.Assembly) -> solids.Solid:
    groups = [
        _board_solids(model),
        model.solid(controller_parts.PART_HEADER),
        model.solid(controller_parts.PART_JOINTS),
    ]
    return solids.union([fit_driver.extruded_to_back(group) for group in groups])


#### Control chamber ####


def _rising_column(cylinder: models.Cylinder, top: float) -> solids.Solid:
    """The space that something of the diameter of ``cylinder`` passes when it is pushed up from below to ``top``."""
    return solids.cylinder(2, (_BELOW_FLOOR, top), (cylinder.x_span.start, cylinder.y_span.start), cylinder.diameter)


def _wire_runs(pcb_dir: pathlib.Path) -> list[solids.Solid]:
    """Each wire as it leaves its hole: straight from the back face of the board through the wire window to the axis of the
    deck holes in the control chamber."""
    x_span = (frames.driver_face_x(models.BoardSide.BACK), controller_tray.deck_hole_x())
    positions = [frames.driver_board_to_row(models.BoardPoint(x=hole.center_x, y=hole.center_y)) for hole in _wire_holes(pcb_dir)]
    return [solids.cylinder(0, x_span, (position.row_y, position.row_z), _WIRE_INSULATION_DIAMETER) for position in positions]


def _wire_checks(model: fit_assembly.Assembly, pcb_dir: pathlib.Path) -> list[mech_models.CheckResult]:
    body = fit_controller.tray_body(model)
    gaps = [
        mech_models.Labelled(label=f"wire {index + 1}", value=solids.min_gap(wire, body))
        for index, wire in enumerate(_wire_runs(pcb_dir))
    ]
    return [
        fit_results.smallest_at_least(
            "wires of the wire holes run straight back into the control chamber (distance to the tray)", gaps, _MIN_WIRE_CLEARANCE
        )
    ]


def _chamber_checks(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    body = fit_controller.tray_body(model)
    fixed = solids.union([body, _board_solids(model), model.solid(controller_parts.PART_JOINTS)])
    button = controller_tray.button_body()
    checks = [
        fit_results.zero_volume(
            "push button goes up into the control chamber from below",
            solids.overlap_volume(_rising_column(button, button.z_span.end), fixed),
        )
    ]
    lead = controller_tray.sensor_lead_hole()
    checks += [
        fit_results.zero_volume(
            "sensor leads and wires reach down from the lead hole through the chamber",
            solids.overlap_volume(_rising_column(lead, lead.z_span.end), fixed),
        ),
        fit_results.equals(
            "light sensor: its top is flush with the top of the deck",
            solids.bounds(model.solid(controller_parts.PART_SENSOR)).high[2],
            constants.WALL_TOP_Z,
        ),
    ]
    return checks


def _room_measurements(model: fit_assembly.Assembly) -> list[mech_models.Measurement]:
    """The room in the chamber, in the wire window behind the board and on the deck for the button, its nut and the wires."""
    body = fit_controller.tray_body(model)
    chamber = controller_tray.chamber_box()
    start = (chamber.x_span.center, _CHAMBER_PROBE_Y, chamber.z_span.center)

    def reach(direction: solids.Vector) -> float:
        return solids.distance_or_unbounded(solids.first_distance(body, start, direction))

    window = compartment.wire_window()
    across = (start[0], start[1], _CHAMBER_PROBE_Z)

    def width(direction: solids.Vector) -> float:
        return solids.distance_or_unbounded(solids.first_distance(body, across, direction))

    result = [
        fit_results.measurement("control chamber: length along X", reach(solids.PLUS_X) + reach(solids.MINUS_X), chamber.x_span.length),
        fit_results.measurement("control chamber: width", width(solids.PLUS_Y) + width(solids.MINUS_Y), chamber.y_span.length),
        fit_results.measurement(
            "control chamber: height from the box floor to the underside of the deck", start[2] + reach(solids.PLUS_Z), chamber.z_span.length
        ),
        fit_results.measurement("wire window behind the board: width", window.y_span.length),
        fit_results.measurement("wire window behind the board: top above the box floor", window.z_span.end - constants.BOX_FLOOR_Z),
    ]
    button = controller_tray.button_body()
    below_deck = solids.clip(
        model.solid(controller_parts.PART_BUTTON), z_range=(button.z_span.start, button.z_span.end - _DECK_STAND_OFF)
    )
    axis_x = button.x_span.start
    seat = controller_tray.sensor_seat()
    to_edge = min(
        axis_x - constants.TRAY_START_X,
        controller_tray.chamber_x_span().end - axis_x,
        floor.half_width() - abs(button.y_span.start),
        abs(button.y_span.start - seat.y_span.start) - seat.radius,
    )
    result += [
        fit_results.measurement(
            "push button: body to the walls of the chamber",
            solids.min_gap(below_deck, body),
            chamber.x_span.length / 2 - button.radius,
        ),
        fit_results.measurement("push button: lower end of the body above the box floor", button.z_span.start - constants.BOX_FLOOR_Z),
        fit_results.measurement("push button: flat deck round its axis, for the nut (radius)", to_edge),
        fit_results.measurement(
            "push button: body to the column of the sensor wires",
            solids.min_gap(below_deck, _rising_column(controller_tray.sensor_lead_hole(), chamber.z_span.end)),
        ),
    ]
    result.append(
        fit_results.measurement("lid clearance over the deck, for the button and its nut", constants.BOX_INNER_HEIGHT - constants.WALL_TOP_Z)
    )
    return result
