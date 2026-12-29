"""
Fit checks of the controller board in its compartment and of the parts in the deck: clearances, the lugs it rests on, its
screws and solder joints, the way it goes in, the room for the push button, the light sensor and the wires of the board's
wire holes, and the board files against the layout.
"""

import math
import pathlib

from lit_card_tray import constants, models
from lit_card_tray.layout import compartment, controller_joint, controller_tray, driver, floor, frames, grille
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
"""Z of the ray that measures the width of the chamber, above the battery bay."""

_CHAMBER_PROBE_X: float = 20.0
"""X of the rays that measure the width and height of the chamber, in front of the joint bosses."""

_CHAMBER_LENGTH_PROBE_Z: float = 40.0
"""Z of the ray that measures the length of the chamber, from the panel to the slanted wall."""

_MIN_TO_JOINT_BOSS: float = 0.8
_MIN_TO_TENON: float = 0.5

_DECK_STAND_OFF: float = 2.0
"""How far below the deck the button body is cut off before its distance to the walls is measured."""

_SIDE_WALL_PROBE_X: float = 0.1
"""How far in front of the lugs the side walls are cut out, so that the lugs do not count as wall."""

_LUG_AREA_TOLERANCE: float = 0.05
"""Largest difference in mm^2 between the contact area of a lug here and in the regular tray."""

_BUTTON_ENTRY_START_X: float = 45.0
"""X in front of the PowerBoost from which the push button is brought in under the deck."""

_BUTTON_ENTRY_DROP: float = 12.0
"""How far below its seated place the button is brought in: the thickness of the deck and up to 9 mm of bush and cap (an
assumption; no button is chosen)."""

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
            controller_tray.board_ceiling_clearance(),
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
    """The volume the board sweeps going straight out of the back. Each group is extruded from its own front face: the
    board reaches further in than the parts on it, whose outlines must not be carried to its back face."""
    groups = [
        model.solid(controller_parts.PART_BOARD),
        model.solid(controller_parts.PART_COMPONENTS),
        model.solid(controller_parts.PART_HEADER),
        model.solid(controller_parts.PART_JOINTS),
    ]
    return solids.union([fit_driver.extruded_to_back(group) for group in groups])


#### Control chamber ####


def _rising_column(cylinder: models.Cylinder, bottom: float, top: float) -> solids.Solid:
    """The space that something of the diameter of ``cylinder`` passes when it is pushed up from ``bottom`` to ``top``."""
    return solids.cylinder(2, (bottom, top), (cylinder.x_span.start, cylinder.y_span.start), cylinder.diameter)


def _wire_runs(pcb_dir: pathlib.Path) -> list[solids.Solid]:
    """Each wire as it leaves its hole: straight from the back face of the board through the wire window to the axis of the
    deck holes in front of the panel."""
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


def _button_entry(button: models.Cylinder) -> solids.Solid:
    """The space the push button passes on its way into its hole: under the deck from the front, ``_BUTTON_ENTRY_DROP``
    below its seated place, and then straight up."""
    bottom = button.z_span.start - _BUTTON_ENTRY_DROP
    axis_x, axis_y = button.x_span.start, button.y_span.start
    along = solids.block(
        (axis_x, _BUTTON_ENTRY_START_X),
        (axis_y - button.radius, axis_y + button.radius),
        (bottom, button.z_span.end - _BUTTON_ENTRY_DROP),
    )
    return solids.union([along, _rising_column(button, bottom, button.z_span.end)])


def _chamber_checks(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    """The button and the sensor's wires go into the deck of the back piece alone, as it is assembled (the button from the
    front, above the lower joint lug), and in the joined tray the sensor's wires have room down to the floor and both parts stay clear of the joint bosses and the tenons."""
    back = model.solid(controller_parts.PART_BACK_BODY)
    board = [_board_solids(model), model.solid(controller_parts.PART_JOINTS)]
    alone = solids.union([back, *board])
    joined = solids.union([fit_controller.tray_body(model), *board])
    button = controller_tray.button_body()
    lead = controller_tray.sensor_lead_hole()
    floor_top = controller_tray.floor_top_z()
    return [
        fit_results.zero_volume(
            "push button comes in under the deck of the back piece from the front and goes up into its hole",
            solids.overlap_volume(_button_entry(button), alone),
        ),
        fit_results.zero_volume(
            "sensor leads and wires reach down from the lead hole through the back piece",
            solids.overlap_volume(_rising_column(lead, _BELOW_FLOOR, lead.z_span.end), alone),
        ),
        fit_results.zero_volume(
            "sensor leads and wires reach from the lead hole to the floor of the joined tray",
            solids.overlap_volume(_rising_column(lead, floor_top, lead.z_span.end), joined),
        ),
        fit_results.equals(
            "light sensor: its top is flush with the top of the deck",
            solids.bounds(model.solid(controller_parts.PART_SENSOR)).high[2],
            constants.WALL_TOP_Z,
        ),
        *_neighbour_gaps(model),
    ]


def _neighbour_gaps(model: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    """Distance of the button and the sensor to the joint bosses of the middle piece and to the tenons of the back piece."""
    half = floor.inner_half_width()
    bosses = solids.clip(
        model.solid(controller_parts.PART_MIDDLE_BODY),
        x_range=(-solids.UNBOUNDED, controller_joint.boss_x_span().end),
        y_range=(-half + solids.CONTACT_PROBE, half - solids.CONTACT_PROBE),
        z_range=(constants.CONTROLLER_TENON_Z_SPAN[1], controller_tray.deck_seat_z()),
    )
    panel = controller_tray.panel_x()
    tenons = solids.union([
        solids.clip(
            model.solid(controller_parts.PART_BACK_BODY),
            x_range=(panel + solids.CONTACT_PROBE, panel + constants.CONTROLLER_TENON_LENGTH),
            y_range=span,
            z_range=constants.CONTROLLER_TENON_Z_SPAN,
        )
        for span in (
            (half - constants.CONTROLLER_TENON_WIDTH - constants.CONTROLLER_LAP_GAP - solids.CONTACT_PROBE, half),
            (-half, -half + constants.CONTROLLER_TENON_WIDTH + constants.CONTROLLER_LAP_GAP + solids.CONTACT_PROBE),
        )
    ])
    items = (("push button", controller_parts.PART_BUTTON), ("light sensor", controller_parts.PART_SENSOR))
    return [
        fit_results.smallest_at_least(
            f"push button and light sensor to the {what}",
            [mech_models.Labelled(label=name, value=solids.min_gap(model.solid(part), other)) for name, part in items],
            limit,
        )
        for what, other, limit in (
            ("joint bosses", bosses, _MIN_TO_JOINT_BOSS),
            ("locating tenons", tenons, _MIN_TO_TENON),
        )
    ]


def _room_measurements(model: fit_assembly.Assembly) -> list[mech_models.Measurement]:
    """The room between panel, deck, floor and side walls, in the wire window behind the board and on the deck for the
    button, its nut and the wires."""
    body = fit_controller.tray_body(model)

    def reach(start: solids.Vector, direction: solids.Vector) -> float:
        return solids.distance_or_unbounded(solids.first_distance(body, start, direction))

    along = (controller_tray.deck_hole_x(), _CHAMBER_PROBE_Y, _CHAMBER_LENGTH_PROBE_Z)
    across = (_CHAMBER_PROBE_X, _CHAMBER_PROBE_Y, _CHAMBER_PROBE_Z)
    height = controller_tray.deck_z_span().start - controller_tray.floor_top_z()
    window = compartment.wire_window()
    result = [
        fit_results.measurement(
            f"control chamber: length along X from the panel to the slanted wall at Z {_CHAMBER_LENGTH_PROBE_Z:g}",
            reach(along, solids.PLUS_X) + reach(along, solids.MINUS_X),
            controller_tray.slant_back_x(_CHAMBER_LENGTH_PROBE_Z) - controller_tray.panel_x(),
        ),
        fit_results.measurement(
            "control chamber: width between the side walls",
            reach(across, solids.PLUS_Y) + reach(across, solids.MINUS_Y),
            2 * floor.inner_half_width(),
        ),
        fit_results.measurement(
            "control chamber: height from the floor to the underside of the deck",
            reach(across, solids.PLUS_Z) + reach(across, solids.MINUS_Z),
            height,
        ),
        fit_results.measurement("wire window behind the board: width", window.y_span.length),
        fit_results.measurement("wire window behind the board: top above the box floor", window.z_span.end - constants.BOX_FLOOR_Z),
    ]
    return result + _button_measurements(model, body)


def _button_measurements(model: fit_assembly.Assembly, body: solids.Solid) -> list[mech_models.Measurement]:
    button = controller_tray.button_body()
    below_deck = solids.clip(
        model.solid(controller_parts.PART_BUTTON), z_range=(button.z_span.start, button.z_span.end - _DECK_STAND_OFF)
    )
    axis = (button.x_span.start, button.y_span.start)
    seat = controller_tray.sensor_seat()
    slit_gaps = [_plan_distance(axis, slit) for slit in grille.slits()]
    to_edge = min(
        axis[0] - constants.TRAY_START_X,
        controller_tray.deck_top_front_x() - axis[0],
        floor.half_width() - abs(axis[1]),
        abs(axis[1] - seat.y_span.start) - seat.radius,
        *slit_gaps,
    )
    column = _rising_column(controller_tray.sensor_lead_hole(), controller_tray.floor_top_z(), controller_tray.deck_z_span().start)
    return [
        fit_results.measurement(
            "push button: body to the walls of the chamber",
            solids.min_gap(below_deck, body),
            axis[0] - controller_tray.panel_x() - button.radius,
        ),
        fit_results.measurement("push button: lower end of the body above the box floor", button.z_span.start - constants.BOX_FLOOR_Z),
        fit_results.measurement("push button: closed flat deck round its axis, for the nut (radius)", to_edge),
        fit_results.measurement("push button: body to the column of the sensor wires", solids.min_gap(below_deck, column)),
        fit_results.measurement("lid clearance over the deck, for the button and its nut", constants.BOX_INNER_HEIGHT - constants.WALL_TOP_Z),
    ]


def _plan_distance(point: tuple[float, float], slit: models.Prism) -> float:
    """Distance in plan from a point to the opening of a slit at the top of the deck."""
    top = controller_tray.deck_z_span().end
    across = [each.x for each in slit.profile if each.z == top]
    return math.hypot(
        max(min(across) - point[0], 0.0, point[0] - max(across)),
        max(slit.y_span.start - point[1], 0.0, point[1] - slit.y_span.end),
    )
