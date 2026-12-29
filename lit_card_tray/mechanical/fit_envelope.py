"""The tray and the cards inside the box: envelope, end walls, row width, lid clearance and the wall behind slot 0."""

import math

import manifold3d

from lit_card_tray import constants
from lit_card_tray.layout import cards, check_chain, profile
from lit_card_tray.mechanical import fit_assembly, fit_results, parts, solids
from lit_card_tray.mechanical import models as mech_models

_FIRST_SLOT: int = 0
_AXIS_Y: int = 1
"""Index of the axis across the row in a bounds tuple."""
_MIN_BACK_CARD_WALL_CLEARANCE: float = 1.0
"""Smallest distance accepted between the top of the back card of slot 0 and the box wall."""

UPRIGHT_LEAN_TOLERANCE: float = 0.02
"""Largest difference in degrees between the lean found on the meshes and the layout's most upright lean (an overlap of
0.001 mm^3 of a 59 mm wide card corresponds to a few thousandths of a degree)."""

_UPRIGHT_CLEARANCE_TOLERANCE: float = 0.02
"""Largest difference in mm between the lid clearance found on the meshes and the layout's."""

_MIN_PILE_LID_CLEARANCE: float = 3.0
"""Smallest lid clearance accepted over a pile of ten cards."""

_LEAN_SEARCH_DEGREES: tuple[float, float] = (10.0, constants.LEAN_ANGLE)
"""Range of lean angles searched for the most upright single card."""

_BISECTION_STEPS: int = 40
"""Halvings of the lean angle search (the result is exact to far less than a micrometre)."""


def measure(assembly: fit_assembly.Assembly) -> mech_models.Findings:
    """Envelope and end walls, row width, lid clearances, the most upright card and the wall behind slot 0."""
    checks = [
        _envelope_check(assembly),
        *_end_wall_checks(assembly),
        _width_check(assembly),
        *_lid_checks(assembly),
        _back_card_check(assembly),
    ]
    return mech_models.Findings(checks=checks, measurements=_measurements(assembly))


def stack_rise() -> float:
    """How far the drawn card stacks are lifted by their clearance to the sheet and the ramp."""
    lean = math.radians(constants.LEAN_ANGLE)
    return constants.CARD_STACK_CLEARANCE * (math.sin(lean) + math.cos(lean))


def stack_back_shift() -> float:
    """How far the drawn card stacks are moved toward the front by their clearance to the sheet and the ramp."""
    lean = math.radians(constants.LEAN_ANGLE)
    return constants.CARD_STACK_CLEARANCE * (math.cos(lean) - math.sin(lean))


def single_card(lean_degrees: float) -> solids.Solid:
    """One card of slot 0 (thickness, width, height) leaning ``lean_degrees`` from vertical, resting as in the design:
    its back foot edge on the back face of the slot (the sheet or block face behind it) and its front foot edge on the seat ramp.

    The foot of the card is a segment of length ``CARD_THICKNESS`` that makes the angle ``lean`` with the horizontal. With
    the seat corner P, the back foot edge is on the back face of the slot at ``a`` along it from P and the front foot edge on
    the ramp at ``b`` along it from P, where a = t sin(L - lean) and b = t cos(L - lean) for the thickness t and the lean L
    of the sheets.
    """
    lean = math.radians(lean_degrees)
    face = math.radians(constants.LEAN_ANGLE)
    along_face = constants.CARD_THICKNESS * math.sin(face - lean)
    foot_x = profile.slot_floor_start_x(_FIRST_SLOT) - along_face * math.sin(face)
    foot_z = constants.CARD_SEAT_Z + along_face * math.cos(face)
    card = manifold3d.Manifold.cube((constants.CARD_THICKNESS, constants.CARD_WIDTH, constants.CARD_HEIGHT))
    card = card.translate((0.0, -constants.CARD_WIDTH / 2, 0.0)).rotate((0.0, -lean_degrees, 0.0))
    return card.translate((foot_x, 0.0, foot_z))


def most_upright_lean(tray: solids.Solid) -> float:
    """The smallest lean of a single card in slot 0 at which it does not overlap the tray (found by halving)."""
    low, high = _LEAN_SEARCH_DEGREES
    for _ in range(_BISECTION_STEPS):
        middle = (low + high) / 2
        if solids.overlap_volume(single_card(middle), tray) > constants.INTERFERENCE_TOLERANCE_MM3:
            low = middle
        else:
            high = middle
    return high


###### PRIVATE ######


def _socket_high_y() -> float:
    """Largest Y of the socket from the row centre: the side face of the tray plus the largest protrusion of the socket."""
    return constants.TRAY_WIDTH / 2 + check_chain.max_socket_protrusion()


def _envelope_check(assembly: fit_assembly.Assembly) -> mech_models.CheckResult:
    limit = mech_models.Bounds(
        low=(0.0, -constants.ROW_PITCH / 2, 0.0),
        high=(constants.BOX_INNER_LENGTH, constants.ROW_PITCH / 2, constants.BOX_INNER_HEIGHT),
    )
    tolerance = constants.EXPECTATION_TOLERANCE_MM
    outside: list[str] = []
    tested = 0
    skipped = (mech_models.PartKind.BOX, mech_models.PartKind.LID)
    for name in assembly.names_of_kind(*(kind for kind in mech_models.PartKind if kind not in skipped)):
        if name == parts.PART_CHAIN_HEADER:
            continue
        tested += 1
        extent = assembly.part_bounds(name)
        high_y = _socket_high_y() if name == parts.PART_CHAIN_SOCKET else limit.high[_AXIS_Y]
        if any(extent.low[axis] < limit.low[axis] - tolerance for axis in range(3)) or any(
            extent.high[axis] > (high_y if axis == _AXIS_Y else limit.high[axis]) + tolerance for axis in range(3)
        ):
            outside.append(name)
    return fit_results.check(
        "every part lies inside the box along X and Z, and inside its own row's share of the width across Y (the box and the lid "
        "are not tested; the pin header, whose pins stand out of the row, is checked with the chain connectors; the socket may stand "
        "out of the side face of the tray into the header notch of the next row, by at most the recess of the pin header body face "
        "less the gap kept between the two faces)",
        not outside,
        f"outside: {', '.join(outside)}" if outside else f"all {tested} parts tested are inside ({len(assembly.items)} parts in the assembly)",
    )


def _end_wall_checks(assembly: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    tray = assembly.whole_body()
    checks: list[mech_models.CheckResult] = []
    for name in parts.BOX_WALL_NAMES:
        gap = solids.min_gap(tray, assembly.solid(name))
        checks.append(fit_results.equals(f"tray clearance to {name}", gap, constants.ROW_END_CLEARANCE))
    return checks


def _width_check(assembly: fit_assembly.Assembly) -> mech_models.CheckResult:
    tray = solids.bounds(assembly.whole_body())
    floor_box = assembly.part_bounds(parts.PART_BOX_FLOOR)
    each_side = [floor_box.high[1] - tray.high[1], tray.low[1] - floor_box.low[1]]
    return fit_results.at_least(
        "tray width in the row pitch: smaller side clearance (design value: seven trays in the box leave 0.15 at each side)",
        min(each_side),
        constants.ROW_SIDE_CLEARANCE / 2,
        f", tray {tray.size[1]:.3f} wide in a pitch of {constants.ROW_PITCH:.3f}",
    )


def _lid_checks(assembly: fit_assembly.Assembly) -> list[mech_models.CheckResult]:
    lid = assembly.lid_underside()
    piles = [
        mech_models.Labelled(label=name, value=lid - assembly.part_bounds(name).high[2] + stack_rise())
        for name in assembly.card_names()
    ]
    nominal = cards.stack_lid_clearance(constants.PILE_CARD_COUNT)
    lean = most_upright_lean(solids.union([assembly.whole_body(), assembly.sheets()]))
    clearance = lid - solids.bounds(single_card(lean)).high[2]
    return [
        fit_results.all_equal(
            f"lid clearance over a pile of {constants.PILE_CARD_COUNT} cards, every drawn slot (drawn offset removed)",
            piles,
            nominal,
        ),
        fit_results.at_least("lid clearance over a pile of ten cards (smallest)", min(item.value for item in piles), _MIN_PILE_LID_CLEARANCE),
        fit_results.equals(
            "most upright single card: lean found against the tray and sheets (degrees) against the layout's",
            lean,
            cards.most_upright_lean(),
            UPRIGHT_LEAN_TOLERANCE,
        ),
        fit_results.equals(
            "most upright single card: lid clearance found against the layout's",
            clearance,
            cards.most_upright_lid_clearance(),
            _UPRIGHT_CLEARANCE_TOLERANCE,
        ),
    ]


def _back_card_check(assembly: fit_assembly.Assembly) -> mech_models.CheckResult:
    gap = assembly.part_bounds(parts.card_part_name(_FIRST_SLOT)).low[0] - assembly.part_bounds(parts.PART_BOX_WALL_DRIVER_END).high[0]
    expected = cards.back_card_wall_clearance() + stack_back_shift()
    return fit_results.check(
        "the back card of slot 0 clears the box wall",
        gap >= _MIN_BACK_CARD_WALL_CLEARANCE and abs(gap - expected) <= constants.EXPECTATION_TOLERANCE_MM,
        f"{gap:.4f} (at least {_MIN_BACK_CARD_WALL_CLEARANCE:.3f}; layout value plus the drawn offset {expected:.4f})",
    )


def _measurements(assembly: fit_assembly.Assembly) -> list[mech_models.Measurement]:
    count = constants.PILE_CARD_COUNT
    lid = assembly.lid_underside()
    drawn = lid - max(assembly.part_bounds(name).high[2] for name in assembly.card_names())
    return [
        fit_results.measurement(f"lid clearance over the drawn piles of {count} cards", drawn, cards.stack_lid_clearance(count) - stack_rise()),
        fit_results.measurement(f"lid clearance over a pile of {count} cards, nominal (layout)", cards.stack_lid_clearance(count)),
        fit_results.measurement(
            f"lid clearance over a full slot of {constants.FULL_SLOT_CARD_COUNT} cards (layout)",
            cards.stack_lid_clearance(constants.FULL_SLOT_CARD_COUNT),
        ),
        fit_results.measurement(
            f"lid clearance over the most upright single card, lean {cards.most_upright_lean():.3f} degrees (layout)",
            cards.most_upright_lid_clearance(),
        ),
        fit_results.measurement(
            "top of the back card of slot 0 to the box wall (layout)", cards.back_card_wall_clearance()
        ),
        fit_results.measurement(
            f"flattest card of slot 0, lean {cards.flattest_lean():.3f} degrees: top X (accepted: it rests on the wall first)",
            cards.flattest_card_top_x(),
        ),
        fit_results.measurement(
            f"visible length of the front card above a pile of {count}, viewed from straight above (layout)",
            cards.visible_length(count, 0.0),
        ),
        fit_results.measurement(
            f"visible length of the front card above a pile of {count}, viewed {constants.VIEW_ANGLE_FRONT:.0f} degrees in front (layout)",
            cards.visible_length(count, constants.VIEW_ANGLE_FRONT),
        ),
    ]
