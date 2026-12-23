"""
Where the driver board sits on the test jig, and every position the jig PCB and the spacer take from it.

The driver board under test lies back-down on the pogo pins with its front frame parallel to the jig frame (see the TEST
JIG section of ``constants``) and its lower-left corner at (``TEST_JIG_DUT_X``, ``TEST_JIG_DUT_Y``). A contact at (x, y) in
the driver board's contact table, which gives positions as seen from the front, is therefore touched by a pin at
(``TEST_JIG_DUT_X`` + x, ``TEST_JIG_DUT_Y`` + y): no mirroring.

Everything is read from the driver board's generated outputs (``test_points.csv`` and ``placement.json`` in
``pcb/driver_board/``), which come from the built board rather than from the plan. Rebuild the driver board first when its
contacts move.
"""

import csv
import pathlib

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.jig import models
from lit_card_tray.mechanical import paths
from lit_card_tray.pcb import models as pcb_models
from lit_card_tray.pcb import pipeline
from lit_card_tray.pcb import transforms
from lit_card_tray.pcb.driver_board import contact_table, design
from lit_card_tray.pcb.driver_board import models as driver_models

DRIVER_BOARD_DIR: pathlib.Path = paths.PROJECT_ROOT / constants.PCB_OUTPUT_ROOT / design.BOARD_NAME
"""Generated outputs of the driver board."""

CONTACT_TABLE_PATH: pathlib.Path = DRIVER_BOARD_DIR / contact_table.CONTACT_TABLE_NAME
"""The driver board's table of every contact a jig touches or must clear."""

PLACEMENT_PATH: pathlib.Path = DRIVER_BOARD_DIR / pipeline.PLACEMENT_NAME
"""The driver board's placed parts with their fabrication boxes."""

JUMPER_FOOTPRINT_PREFIX: str = "SolderJumper"
"""Footprint name prefix of the solder jumpers, the only back-side parts that can stand out of the back face."""

TAIL_RELIEF_KINDS: tuple[driver_models.ContactKind, ...] = (
    driver_models.ContactKind.CHAIN_CONNECTOR_HOLE,
    driver_models.ContactKind.UPDI_HEADER_HOLE,
)
"""Contact kinds whose holes may hold pin tails that stand out of the back face (J1, J2, J3)."""

CORNER_INSERT_PREFIX: str = "S"
"""Name prefix of the corner insert holes in the underside of the spacer."""

CENTRAL_INSERT_PREFIX: str = "M"
"""Name prefix of the central insert holes in the underside; the holes in the pocket floor take the mounting hole references
of the board under test (H1 to H4)."""


def pogo_pins(contacts: list[driver_models.ContactRow] | None = None) -> list[models.PogoPin]:
    """One pin per surface contact of the board under test (TP1 to TP29, then the three pads of J5), in table order."""
    rows = contact_rows() if contacts is None else contacts
    return [
        models.PogoPin(reference=row.reference, pad=row.pad, net=row.net, position=dut_point(row.x, row.y))
        for row in rows
        if row.kind in contact_table.SURFACE_KINDS
    ]


def insert_holes(contacts: list[driver_models.ContactRow] | None = None) -> list[models.InsertHole]:
    """The insert holes: one in the pocket floor at each mounting hole of the board under test, then the four corner ones
    and the two central ones in the underside."""
    rows = contact_rows() if contacts is None else contacts
    board_screws = [
        models.InsertHole(name=row.reference, center=dut_point(row.x, row.y), face=models.InsertFace.POCKET_FLOOR)
        for row in rows
        if row.kind == driver_models.ContactKind.MOUNTING_HOLE
    ]
    corners = [
        models.InsertHole(
            name=f"{CORNER_INSERT_PREFIX}{number}",
            center=transforms.rounded_point(x_jig, y_jig),
            face=models.InsertFace.UNDERSIDE,
        )
        for number, (x_jig, y_jig) in enumerate(constants.TEST_JIG_CORNER_INSERTS, start=1)
    ]
    central = [
        models.InsertHole(
            name=f"{CENTRAL_INSERT_PREFIX}{number}", center=dut_point(x_front, y_front), face=models.InsertFace.UNDERSIDE
        )
        for number, (x_front, y_front) in enumerate(constants.TEST_JIG_CENTRAL_INSERTS, start=1)
    ]
    return board_screws + corners + central


def mounting_holes(contacts: list[driver_models.ContactRow] | None = None) -> list[base_models.MountingHole]:
    """The unplated screw holes of the jig PCB, one under each insert hole in the underside of the spacer, in
    ``insert_holes`` order."""
    return [
        base_models.MountingHole(
            center=hole.center,
            diameter=constants.MOUNT_HOLE_DIAMETER,
            front_keepout_radius=constants.TEST_JIG_HOLE_FRONT_KEEPOUT_RADIUS,
            back_keepout_radius=constants.TEST_JIG_HOLE_BACK_KEEPOUT_RADIUS,
        )
        for hole in insert_holes(contacts)
        if hole.face == models.InsertFace.UNDERSIDE
    ]


def reliefs(
    contacts: list[driver_models.ContactRow] | None = None, placement: pcb_models.PlacementFile | None = None
) -> list[models.Relief]:
    """Every cut into the spacer: under the tails of J1, J2 and J3, under the solder jumpers, and the J4 wire slot."""
    rows = contact_rows() if contacts is None else contacts
    placed = load_placement() if placement is None else placement
    return [*_tail_reliefs(rows), *_jumper_reliefs(placed), _wire_relief(rows)]


def board_outline() -> base_models.Rect:
    """The jig PCB in the jig frame."""
    return _rect(0.0, constants.TEST_JIG_BOARD_WIDTH, 0.0, constants.TEST_JIG_BOARD_HEIGHT)


def dut_outline() -> base_models.Rect:
    """The board under test in the jig frame."""
    return _rect(
        constants.TEST_JIG_DUT_X,
        constants.TEST_JIG_DUT_X + constants.DRIVER_BOARD_WIDTH,
        constants.TEST_JIG_DUT_Y,
        constants.TEST_JIG_DUT_Y + constants.DRIVER_BOARD_HEIGHT,
    )


def spacer_outline() -> base_models.Rect:
    """Plan of the spacer: the board under test grown by the wall on the left, right and top; flush with it along J4."""
    dut = dut_outline()
    wall = constants.TEST_JIG_SPACER_WALL
    return _rect(dut.x_span.start - wall, dut.x_span.end + wall, dut.y_span.start, dut.y_span.end + wall)


def pocket_outline() -> base_models.Rect:
    """Plan of the pocket that locates the board under test; it runs out through the spacer's front face."""
    dut = dut_outline()
    gap = constants.TEST_JIG_POCKET_CLEARANCE
    return _rect(
        dut.x_span.start - gap, dut.x_span.end + gap, dut.y_span.start - constants.TEST_JIG_EDGE_OVERRUN, dut.y_span.end + gap
    )


def spacer_height() -> float:
    """Height of the spacer: the pocket floor plus the rim."""
    return constants.TEST_JIG_FLOOR_HEIGHT + constants.TEST_JIG_POCKET_DEPTH


def pin_compression() -> float:
    """Travel of each plunger with the board under test screwed down on the pocket floor."""
    return constants.POGO_FREE_HEIGHT - constants.TEST_JIG_FLOOR_HEIGHT


def dut_point(x_front: float, y_front: float) -> base_models.BoardPoint:
    """Jig-frame position of a point of the board under test given in its front frame."""
    return transforms.rounded_point(constants.TEST_JIG_DUT_X + x_front, constants.TEST_JIG_DUT_Y + y_front)


def contact_rows(path: pathlib.Path = CONTACT_TABLE_PATH) -> list[driver_models.ContactRow]:
    """The driver board's contact table (front-frame positions); an empty drill cell means a surface pad."""
    if not path.is_file():
        raise FileNotFoundError(f"{path} does not exist. Run `python -m lit_card_tray.pcb.build driver_board` first.")
    with path.open(newline="", encoding="utf-8") as table:
        return [
            driver_models.ContactRow.model_validate({**row, "drill": row["drill"] or None})
            for row in csv.DictReader(table)
        ]


def load_placement(path: pathlib.Path = PLACEMENT_PATH) -> pcb_models.PlacementFile:
    """The driver board's placement file."""
    if not path.is_file():
        raise FileNotFoundError(f"{path} does not exist. Run `python -m lit_card_tray.pcb.build driver_board` first.")
    return pcb_models.PlacementFile.model_validate_json(path.read_text(encoding="utf-8"))


###### PRIVATE ######


def _rect(x_start: float, x_end: float, y_start: float, y_end: float) -> base_models.Rect:
    return base_models.Rect(
        x_span=base_models.Span(start=x_start, end=x_end), y_span=base_models.Span(start=y_start, end=y_end)
    )


def _grown_box(points: list[base_models.BoardPoint], margin: float) -> base_models.Rect:
    """The bounding box of the points grown by ``margin`` on every side."""
    xs = [point.x for point in points]
    ys = [point.y for point in points]
    return _rect(min(xs) - margin, max(xs) + margin, min(ys) - margin, max(ys) + margin)


def _tail_reliefs(rows: list[driver_models.ContactRow]) -> list[models.Relief]:
    """One relief per connector whose holes may hold tails, around the hole centres."""
    references = sorted({row.reference for row in rows if row.kind in TAIL_RELIEF_KINDS}, key=design.reference_sort_key)
    return [
        models.Relief(
            name=reference,
            kind=models.ReliefKind.TAILS,
            area=_grown_box(
                [dut_point(row.x, row.y) for row in rows if row.reference == reference], constants.TEST_JIG_TAIL_RELIEF_MARGIN
            ),
            depth=constants.TEST_JIG_TAIL_RELIEF_DEPTH,
        )
        for reference in references
    ]


def _jumper_reliefs(placement: pcb_models.PlacementFile) -> list[models.Relief]:
    """Shallow reliefs under the back-side solder jumpers: each fabrication box grown by the jumper margin, and jumpers
    closer together than the thinnest printable wall joined into one relief (SJ1 to SJ3 lie 0.45 mm apart)."""
    return _join_close(_single_jumper_reliefs(placement))


def _single_jumper_reliefs(placement: pcb_models.PlacementFile) -> list[models.Relief]:
    reliefs_found: list[models.Relief] = []
    for part in placement.parts:
        if part.side != base_models.BoardSide.BACK or not part.footprint.startswith(JUMPER_FOOTPRINT_PREFIX):
            continue
        if part.fabrication is None:
            raise ValueError(f"{part.reference} has no fabrication box in the placement file")
        corners = [dut_point(part.fabrication.min_x, part.fabrication.min_y), dut_point(part.fabrication.max_x, part.fabrication.max_y)]
        reliefs_found.append(
            models.Relief(
                name=part.reference,
                kind=models.ReliefKind.JUMPER,
                area=_grown_box(corners, constants.TEST_JIG_JUMPER_RELIEF_MARGIN),
                depth=constants.TEST_JIG_JUMPER_RELIEF_DEPTH,
            )
        )
    return reliefs_found


def _join_close(reliefs_in: list[models.Relief]) -> list[models.Relief]:
    """Replace any two reliefs whose gap is below TEST_JIG_MIN_WALL by one covering both, until no such pair is left."""
    joined = list(reliefs_in)
    merged = True
    while merged:
        merged = False
        for first_index, first in enumerate(joined):
            partner = next(
                (second for second in joined[first_index + 1 :] if _gap(first.area, second.area) < constants.TEST_JIG_MIN_WALL),
                None,
            )
            if partner is not None:
                joined.remove(first)
                joined.remove(partner)
                joined.insert(first_index, _covering(first, partner))
                merged = True
                break
    return joined


def _gap(first: base_models.Rect, second: base_models.Rect) -> float:
    """Distance between two rectangles (zero when they touch or overlap)."""
    dx = max(first.x_span.start - second.x_span.end, second.x_span.start - first.x_span.end, 0.0)
    dy = max(first.y_span.start - second.y_span.end, second.y_span.start - first.y_span.end, 0.0)
    return (dx**2 + dy**2) ** 0.5


def _covering(first: models.Relief, second: models.Relief) -> models.Relief:
    """One relief over the bounding box of two of the same kind, the deeper depth, the names joined."""
    return models.Relief(
        name=f"{first.name}+{second.name}",
        kind=first.kind,
        area=_rect(
            min(first.area.x_span.start, second.area.x_span.start),
            max(first.area.x_span.end, second.area.x_span.end),
            min(first.area.y_span.start, second.area.y_span.start),
            max(first.area.y_span.end, second.area.y_span.end),
        ),
        depth=max(first.depth, second.depth),
    )


def _wire_relief(rows: list[driver_models.ContactRow]) -> models.Relief:
    """The slot under the J4 holes: past the outer holes by the link margin, from beyond the spacer's front face to the
    link relief height, through the whole spacer."""
    holes = [dut_point(row.x, row.y) for row in rows if row.kind == driver_models.ContactKind.LINK_HOLE]
    if not holes:
        raise ValueError("the contact table lists no J4 holes")
    margin = constants.TEST_JIG_LINK_RELIEF_MARGIN
    return models.Relief(
        name=design.LINK_REFERENCE,
        kind=models.ReliefKind.WIRES,
        area=_rect(
            min(hole.x for hole in holes) - margin,
            max(hole.x for hole in holes) + margin,
            constants.TEST_JIG_DUT_Y - constants.TEST_JIG_EDGE_OVERRUN,
            constants.TEST_JIG_DUT_Y + constants.TEST_JIG_LINK_RELIEF_HEIGHT,
        ),
        depth=spacer_height(),
    )
