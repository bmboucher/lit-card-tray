"""The jig as a plan, derived from the BEVEL SANDING JIG and ACRYLIC DIVIDER SHEETS constants."""

import math

from lit_card_tray import constants
from lit_card_tray.bevel_jig import geometry, models


def build_plan() -> models.JigPlan:
    """The pivot, the index holes, the parts, the insert holes and the screws."""
    pivot = _pivot()
    pivot_height = constants.BEVEL_JIG_PIVOT_TIP_DISTANCE * math.cos(math.radians(constants.BEVEL_JIG_ANGLE_STEP))
    index_holes = [_index_hole(pivot, pivot_height, angle) for angle in constants.BEVEL_JIG_ANGLES]
    return models.JigPlan(
        angles=constants.BEVEL_JIG_ANGLES,
        pivot=pivot,
        pivot_height=pivot_height,
        hole_lift=constants.BEVEL_JIG_RADIAL_PLAY,
        finished_length=constants.DIVIDER_SHEET_LENGTH,
        blank_length=constants.DIVIDER_SHEET_LENGTH + constants.DIVIDER_SANDING_ALLOWANCE,
        sheet_width=constants.DIVIDER_SHEET_WIDTH,
        sheet_thickness=constants.DIVIDER_SHEET_THICKNESS,
        carrier_profile=list(constants.BEVEL_JIG_CARRIER_PROFILE),
        carrier_width=constants.BEVEL_JIG_CARRIER_WIDTH,
        ledge=models.Rect(horizontal=constants.BEVEL_JIG_LEDGE_U, vertical=(0.0, constants.BEVEL_JIG_LEDGE_HEIGHT)),
        stop_bar_coarse=_stop_bar(models.Grit.COARSE, constants.BEVEL_JIG_COARSE_BAR_WIDTH),
        stop_bar_fine=_stop_bar(models.Grit.FINE, constants.BEVEL_JIG_FINE_BAR_WIDTH),
        spring=_spring(),
        base=_base(_top_z(index_holes)),
        index_insert=constants.BEVEL_JIG_INDEX_INSERT,
        index_holes=index_holes,
        angle_labels=_angle_labels(index_holes),
        insert_holes=_insert_holes(pivot),
        screws=_screws(pivot),
    )


###### PRIVATE ######


def _pivot() -> models.PlanePoint:
    """(u, v) of the pivot: the finished tip lies directly below it at the middle setting."""
    distance = constants.BEVEL_JIG_PIVOT_TIP_DISTANCE
    angle = math.radians(constants.BEVEL_JIG_MIDDLE_ANGLE)
    return (constants.DIVIDER_SHEET_LENGTH - distance * math.sin(angle), -distance * math.cos(angle))


def _index_hole(pivot: models.PlanePoint, pivot_height: float, angle: float) -> models.IndexHole:
    x, z = models.carrier_point_in_base(pivot, pivot_height, angle, *constants.BEVEL_JIG_INDEX_INSERT)
    return models.IndexHole(angle=angle, x=x, z=z + constants.BEVEL_JIG_RADIAL_PLAY)


def _angle_labels(index_holes: list[models.IndexHole]) -> list[models.AngleLabel]:
    """Each number with its leader, which runs straight toward its hole's centre and ends where it meets the recess."""
    recess = geometry.recess([(hole.x, hole.z) for hole in index_holes], constants.BEVEL_JIG_COUNTERBORE_DIAMETER / 2)
    return [
        models.AngleLabel(
            angle=hole.angle, number=number, start=start, end=geometry.first_meeting(start, (hole.x, hole.z), recess)
        )
        for hole, number, start in zip(
            index_holes, constants.BEVEL_JIG_ANGLE_NUMBERS, constants.BEVEL_JIG_ANGLE_LEADER_STARTS, strict=True
        )
    ]


def _stop_bar(grit: models.Grit, width: float) -> models.StopBar:
    return models.StopBar(
        grit=grit,
        back_u=constants.BEVEL_JIG_LEDGE_U[1],
        width=width,
        height=constants.BEVEL_JIG_STOP_BAR_HEIGHT,
        length=constants.BEVEL_JIG_STOP_BAR_LENGTH,
        screw_u=constants.BEVEL_JIG_STOP_SCREW_U,
        screw_y=constants.BEVEL_JIG_STOP_SCREW_Y,
        text_height=constants.BEVEL_JIG_BAR_TEXT_LAYERS * constants.PRINT_LAYER_HEIGHT,
    )


def _spring() -> models.Spring:
    return models.Spring(
        center_u=constants.BEVEL_JIG_SPRING_U,
        width=constants.BEVEL_JIG_SPRING_WIDTH,
        span=constants.BEVEL_JIG_SPRING_SPAN,
        outer_width=constants.BEVEL_JIG_CARRIER_WIDTH,
        height=constants.BEVEL_JIG_SPRING_HEIGHT,
        beam_thickness=constants.BEVEL_JIG_SPRING_BEAM_THICKNESS,
        bump_length=constants.BEVEL_JIG_SPRING_BUMP_LENGTH,
        bump_height=constants.BEVEL_JIG_SPRING_BUMP_HEIGHT,
        bump_width=constants.BEVEL_JIG_SPRING_BUMP_WIDTH,
        screw_y=constants.BEVEL_JIG_SPRING_SCREW_Y,
    )


def _top_z(index_holes: list[models.IndexHole]) -> float:
    """The flat top edge: the margin above the index recess, rounded up to a whole print layer."""
    recess_top = max(hole.z for hole in index_holes) + constants.BEVEL_JIG_COUNTERBORE_DIAMETER / 2
    layer = constants.PRINT_LAYER_HEIGHT
    return round(math.ceil((recess_top + constants.BEVEL_JIG_TOP_MARGIN) / layer) * layer, 6)


def _base(top_z: float) -> models.Base:
    foot_z = (0.0, constants.BEVEL_JIG_STRIP_Z[0])
    return models.Base(
        inner_width=constants.BEVEL_JIG_CARRIER_WIDTH + 2 * constants.BEVEL_JIG_CARRIER_SIDE_GAP,
        cheek_thickness=constants.BEVEL_JIG_CHEEK_THICKNESS,
        strip=models.Rect(horizontal=constants.BEVEL_JIG_STRIP_X, vertical=constants.BEVEL_JIG_STRIP_Z),
        front_foot=models.Rect(horizontal=constants.BEVEL_JIG_FRONT_FOOT_X, vertical=foot_z),
        rear_foot=models.Rect(horizontal=constants.BEVEL_JIG_REAR_FOOT_X, vertical=foot_z),
        cross_bar=models.Rect(
            horizontal=constants.BEVEL_JIG_CROSS_BAR_X,
            vertical=(top_z - constants.BEVEL_JIG_CROSS_BAR_HEIGHT, top_z),
        ),
        top_z=top_z,
        top_corner_x=constants.BEVEL_JIG_TOP_CORNER_X,
    )


def _insert_holes(pivot: models.PlanePoint) -> list[models.InsertHole]:
    half_width = constants.BEVEL_JIG_CARRIER_WIDTH / 2
    sides = ((models.HoleFace.POSITIVE_SIDE, half_width), (models.HoleFace.NEGATIVE_SIDE, -half_width))
    holes: list[models.InsertHole] = []
    for name, (u, v) in (("pivot", pivot), ("index", constants.BEVEL_JIG_INDEX_INSERT)):
        holes += [_hole(f"{name} insert, {face.value}", face, u, v, y) for face, y in sides]
    face_holes = (
        ("stop bar", constants.BEVEL_JIG_STOP_SCREW_U, constants.BEVEL_JIG_STOP_SCREW_Y),
        ("spring bar", constants.BEVEL_JIG_SPRING_U, constants.BEVEL_JIG_SPRING_SCREW_Y),
    )
    for name, u, distance in face_holes:
        holes += [
            _hole(f"{name} insert at y {y:g}", models.HoleFace.REFERENCE, u, 0.0, y) for y in (distance, -distance)
        ]
    return holes


def _hole(name: str, face: models.HoleFace, u: float, v: float, y: float) -> models.InsertHole:
    on_reference = face == models.HoleFace.REFERENCE
    diameter = constants.INSERT_HOLE_DIAMETER_VERTICAL if on_reference else constants.INSERT_HOLE_DIAMETER_HORIZONTAL
    return models.InsertHole(
        name=name, face=face, u=u, v=v, y=y, diameter=diameter, depth=constants.BEVEL_JIG_INSERT_HOLE_DEPTH
    )


def _screws(pivot: models.PlanePoint) -> list[models.Screw]:
    """Two pivot and two index screws through the cheeks, two stop bar and two spring bar screws into the reference face."""
    floor, gap = constants.BEVEL_JIG_SCREW_FLOOR, constants.BEVEL_JIG_CARRIER_SIDE_GAP
    bearing_y = constants.BEVEL_JIG_CARRIER_WIDTH / 2 + gap + floor
    screws: list[models.Screw] = []
    for name, (u, v) in (("pivot", pivot), ("index", constants.BEVEL_JIG_INDEX_INSERT)):
        screws += [
            models.Screw(
                name=f"{name} screw", bearing=(u, v, side * bearing_y), direction=(0.0, 0.0, -side),
                floor=floor, gap=gap,
            )
            for side in (1.0, -1.0)
        ]
    pairs = (
        ("stop bar", constants.BEVEL_JIG_STOP_SCREW_U, constants.BEVEL_JIG_STOP_SCREW_Y),
        ("spring bar", constants.BEVEL_JIG_SPRING_U, constants.BEVEL_JIG_SPRING_SCREW_Y),
    )
    for name, u, distance in pairs:
        screws += [
            models.Screw(
                name=f"{name} screw", bearing=(u, floor, y), direction=(0.0, -1.0, 0.0), floor=floor, gap=0.0
            )
            for y in (distance, -distance)
        ]
    return screws
