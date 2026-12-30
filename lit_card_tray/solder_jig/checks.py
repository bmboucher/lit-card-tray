# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false
# (shapely ships incomplete type information; this file only calls it)
"""
Checks of the solder jig's plan. Every check returns a list of problem strings; an empty list means the check passed.
"""

import itertools
import pathlib

import shapely

from lit_card_tray import constants, models
from lit_card_tray.layout import check_support, driver
from lit_card_tray.mechanical import models as mech_models
from lit_card_tray.mechanical import paths, pcb_data
from lit_card_tray.solder_jig import models as jig_models
from lit_card_tray.solder_jig import placement
from lit_card_tray.solder_jig import plan as jig_plan

_MIN_HOLE_WALL: float = 1.0
_MIN_FLOOR_UNDER_HOLE: float = 1.0
_MIN_SEPARATION: float = 1.0
"""Smallest distance between a pedestal and a post, between a label and a raised feature and between a component and a
post."""
_MIN_PEDESTAL_TO_HEADER: float = 0.5
_MIN_ABOVE_PEDESTAL: float = 0.5
_MIN_HEIGHT_BEYOND_PARTS: float = 5.0
_OUTLINE_SEGMENTS: int = 64
_CONTROLLER_BOARD: str = "controller board"


def check_all(plan: jig_models.SolderJigPlan) -> list[str]:
    """Every check that does not need the exported mesh."""
    return [
        *check_holes(plan),
        *check_footprints(plan),
        *check_socket_support(plan),
        *check_mating(plan),
        *check_components(plan),
        *check_free_height(plan),
        *check_labels(plan),
    ]


def check_holes(plan: jig_models.SolderJigPlan) -> list[str]:
    """The wall round every insert hole, its depth for the insert and the screw, and the plastic below it."""
    wall = (plan.post_top_diameter - plan.hole_diameter) / 2
    return [
        *check_support.at_least("wall of a post round its insert hole", wall, _MIN_HOLE_WALL),
        *check_support.at_least("depth of an insert hole for the insert", plan.hole_depth, constants.INSERT_LENGTH),
        *check_support.at_least(
            "depth of an insert hole for the screw through the board",
            plan.hole_depth,
            constants.SCREW_LENGTH - constants.DRIVER_BOARD_THICKNESS,
        ),
        *check_support.at_least(
            "plastic between an insert hole and the print bed",
            plan.board_face_z - plan.hole_depth,
            _MIN_FLOOR_UNDER_HOLE,
        ),
    ]


def check_footprints(plan: jig_models.SolderJigPlan) -> list[str]:
    """Posts and pedestals lie on the base plate and stand clear of each other."""
    outline = _outline(plan)
    radius = plan.post_base_diameter / 2
    problems: list[str] = []
    for post in plan.posts:
        inside = float(outline.exterior.distance(shapely.Point(post.x, post.y)))
        if not outline.covers(shapely.Point(post.x, post.y)):
            inside = -inside
        problems += check_support.at_least(f"distance of the {post.name} to the edge of the base", inside, radius)
    for pedestal in plan.pedestals:
        if not outline.covers(_polygon(pedestal.footprint)):
            problems.append(f"the pedestal of position {pedestal.position} reaches beyond the base plate")
        for post in plan.posts:
            problems += check_support.at_least(
                f"distance of the pedestal of position {pedestal.position} to the {post.name}",
                _distance(post, pedestal.footprint) - radius,
                _MIN_SEPARATION,
            )
    for first, second in itertools.combinations(plan.posts, 2):
        problems += check_support.at_least(
            f"distance between the axes of the {first.name} and the {second.name}",
            float(shapely.Point(first.x, first.y).distance(shapely.Point(second.x, second.y))),
            plan.post_base_diameter,
        )
    return problems


def check_socket_support(plan: jig_models.SolderJigPlan) -> list[str]:
    """The pedestal gap is within its range, every pedestal top lies that gap below the socket body and inside the body's
    outline, and every pedestal stays clear of the pin header body of a neighbouring board."""
    gap = constants.SOLDER_JIG_PEDESTAL_GAP
    problems = [
        *check_support.at_least("SOLDER_JIG_PEDESTAL_GAP", gap, constants.SOLDER_JIG_PEDESTAL_GAP_MIN),
        *check_support.at_most("SOLDER_JIG_PEDESTAL_GAP", gap, constants.SOLDER_JIG_PEDESTAL_GAP_MAX),
    ]
    for pedestal in plan.pedestals:
        name = f"pedestal of position {pedestal.position}"
        body = placement.chain_body_box(pedestal.position, models.ChainConnectorKind.SOCKET)
        problems += check_support.equal(
            f"top of the {name} against the underside of the socket body less the gap", pedestal.top_z,
            body.z_span.start - gap,
        )
        flat, chamfer = pedestal.footprint, plan.pedestal_chamfer
        margin = min(
            flat.x_span.start + chamfer - body.x_span.start,
            body.x_span.end - (flat.x_span.end - chamfer),
            flat.y_span.start + chamfer - body.y_span.start,
            body.y_span.end - (flat.y_span.end - chamfer),
        )
        problems += check_support.at_least(f"margin of the flat top of the {name} inside the socket body", margin, 0.0)
        for position in range(constants.SOLDER_JIG_BOARD_COUNT):
            if position == pedestal.position:
                continue
            header = placement.chain_body_box(position, models.ChainConnectorKind.HEADER)
            header_outline = shapely.box(header.x_span.start, header.y_span.start, header.x_span.end, header.y_span.end)
            problems += check_support.at_least(
                f"distance of the {name} to the pin header body of position {position}",
                float(header_outline.distance(_polygon(pedestal.footprint))),
                _MIN_PEDESTAL_TO_HEADER,
            )
    return problems


def check_mating(plan: jig_models.SolderJigPlan) -> list[str]:
    """The header pins of each board lie on the axes of the socket of the board before it, as deep inside it as in two
    neighbouring trays."""
    problems: list[str] = []
    expected = driver.chain_engagement(constants.ROW_PITCH - constants.TRAY_WIDTH)
    axis_z = plan.board_face_z - constants.CHAIN_PIN_AXIS_HEIGHT
    for position in range(1, constants.SOLDER_JIG_BOARD_COUNT):
        socket = placement.chain_body_box(position - 1, models.ChainConnectorKind.SOCKET)
        holes = sorted(
            placement.to_jig(position - 1, pin.center).y
            for pin in driver.chain_pins(models.ChainConnectorKind.SOCKET)
        )
        pins = sorted(placement.header_pin_boxes(position), key=lambda pin: pin.y_span.center)
        for hole_y, pin in zip(holes, pins, strict=True):
            problems += check_support.equal("y of a header pin against its socket contact", pin.y_span.center, hole_y)
            problems += check_support.equal("z of a header pin against its socket contact", pin.z_span.center, axis_z)
            engagement = min(pin.x_span.end, socket.x_span.end) - max(pin.x_span.start, socket.x_span.start)
            problems += check_support.equal("length of a header pin inside the socket", engagement, expected)
    return problems


def check_components(plan: jig_models.SolderJigPlan, pcb_dir: pathlib.Path = paths.PCB_DIR) -> list[str]:
    """The parts on the component face of a driver board or a controller board (the two have one outline), in either
    position, stand clear of every post and do not touch a pedestal. The controller board's programming header J3 is taken
    from the layout."""
    boards = {
        "driver board": pcb_data.driver_components(pcb_dir),
        _CONTROLLER_BOARD: pcb_data.controller_components(pcb_dir),
    }
    problems: list[str] = []
    for board, components in boards.items():
        for position in range(constants.SOLDER_JIG_BOARD_COUNT):
            parts = _parts(position, components)
            if board == _CONTROLLER_BOARD:
                parts += [
                    jig_models.UnderPart(name="programming header J3", box=box)
                    for box in placement.programming_header_boxes(position)
                ]
            for part in parts:
                label = f"{part.name} of the {board} in position {position}"
                problems += _post_problems(plan, label, part.box)
                problems += _pedestal_problems(plan, label, part.box, position if part.is_socket else None)
    return problems


def check_free_height(plan: jig_models.SolderJigPlan) -> list[str]:
    """The room under the boards takes their parts with room to spare."""
    return check_support.at_least(
        "free height under the boards (SOLDER_JIG_POST_HEIGHT)",
        plan.post_height,
        constants.DRIVER_COMPONENT_HEIGHT + _MIN_HEIGHT_BEYOND_PARTS,
    )


def check_labels(plan: jig_models.SolderJigPlan) -> list[str]:
    """Every engraved name lies on the base plate, clear of the posts and pedestals (its width is an estimate)."""
    outline = _outline(plan)
    problems: list[str] = []
    for label in plan.labels:
        half_width = jig_plan.label_width(label.text) / 2
        half_height = constants.SOLDER_JIG_TEXT_SIZE / 2
        area = shapely.box(label.x - half_width, label.y - half_height, label.x + half_width, label.y + half_height)
        name = f"label {label.text} at x {label.x:.2f}"
        if not outline.covers(area):
            problems.append(f"{name} reaches beyond the base plate")
        for post in plan.posts:
            distance = float(area.distance(shapely.Point(post.x, post.y))) - plan.post_base_diameter / 2
            problems += check_support.at_least(f"distance of {name} to the {post.name}", distance, _MIN_SEPARATION)
        for pedestal in plan.pedestals:
            problems += check_support.at_least(
                f"distance of {name} to the pedestal of position {pedestal.position}",
                float(area.distance(_polygon(pedestal.footprint))),
                _MIN_SEPARATION,
            )
    return problems


###### PRIVATE ######


def _outline(plan: jig_models.SolderJigPlan) -> shapely.Polygon:
    radius = plan.corner_radius
    core = shapely.box(radius, radius, plan.length - radius, plan.width - radius)
    return core.buffer(radius, quad_segs=_OUTLINE_SEGMENTS)


def _polygon(rect: models.Rect) -> shapely.Polygon:
    return shapely.box(rect.x_span.start, rect.y_span.start, rect.x_span.end, rect.y_span.end)


def _distance(post: jig_models.JigPost, rect: models.Rect) -> float:
    """Distance in plan from the axis of a post to a rectangle."""
    return float(_polygon(rect).distance(shapely.Point(post.x, post.y)))


def _parts(position: int, components: list[mech_models.DriverComponent]) -> list[jig_models.UnderPart]:
    """The components and both chain connector bodies under the board in a position; both bodies are taken for both
    boards."""
    parts = [
        jig_models.UnderPart(name=component.name, box=placement.component_box(position, component))
        for component in components
    ]
    for kind in models.ChainConnectorKind:
        parts.append(
            jig_models.UnderPart(
                name=f"{kind.value} body",
                box=placement.chain_body_box(position, kind),
                is_socket=kind == models.ChainConnectorKind.SOCKET,
            )
        )
    return parts


def _post_problems(plan: jig_models.SolderJigPlan, label: str, box: models.Box) -> list[str]:
    """The box against every post, with the radius the post has at the depth to which the part reaches."""
    radius = plan.post_radius_at(plan.board_face_z - box.z_span.start)
    rect = models.Rect(x_span=box.x_span, y_span=box.y_span)
    problems: list[str] = []
    for post in plan.posts:
        problems += check_support.at_least(
            f"clearance of the {label} to the {post.name}", _distance(post, rect) - radius, _MIN_SEPARATION
        )
    return problems


def _pedestal_problems(
    plan: jig_models.SolderJigPlan, label: str, box: models.Box, own_position: int | None
) -> list[str]:
    """A part over a pedestal is lower than the room above it. The socket is left out on its own pedestal
    (``own_position``), which carries it."""
    problems: list[str] = []
    for pedestal in plan.pedestals:
        footprint = pedestal.footprint
        over = box.x_span.overlaps(footprint.x_span) and box.y_span.overlaps(footprint.y_span)
        if over and pedestal.position != own_position:
            problems += check_support.at_least(
                f"room between the {label} and the pedestal of position {pedestal.position}",
                box.z_span.start - pedestal.top_z,
                _MIN_ABOVE_PEDESTAL,
            )
    return problems
