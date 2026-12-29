# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false
# (manifold3d, trimesh and shapely ship incomplete type information; this file only calls them)
"""
Checks of the raised words of the two stop bars, measured on the exported meshes of each bar and its word, which share
the bar's print frame. Each word's footprint is compared with its reference.
"""

import numpy
import shapely
import shapely.affinity
import trimesh

from lit_card_tray import constants
from lit_card_tray.bevel_jig import models, reference
from lit_card_tray.mechanical import solids

_UNDER_FACE: float = 0.05
"""Depth below the exposed face at which a bar is sectioned: a flat face shows only its outline and two counterbores."""

_TOUCH: float = 0.001
"""Largest gap between a letter and the face it stands on that still counts as touching."""


def check_labels(
    plan: models.JigPlan, meshes: dict[models.Part, trimesh.Trimesh], shapes: reference.Shapes
) -> models.CheckResult:
    """Each word reads as its reference, stands centred on the flat face of its bar, inside the margins and of the
    wanted size."""
    problems: list[str] = []
    details: list[str] = []
    for grit in models.Grit:
        word = measure_label(meshes[grit.part], meshes[grit.text_part], shapes[grit.label])
        if word is None:
            problems.append(f"the face of the {grit.value} stop bar is not flat with two counterbores")
            continue
        problems += [f"{grit.label}: {problem}" for problem in _problems(plan.stop_bar(grit), grit, word)]
        details.append(
            f"{grit.label} {word.letters} solids, shape differs {word.mismatch:.4f}, centre off {word.off_along:.2f} "
            f"along and {word.off_across:.2f} across, capitals {word.cap_height:.2f} high, {word.edge_margin:.2f} from "
            f"the long edges, {word.screw_margin:.2f} from the counterbores, {word.bottom:g} to {word.top:g}"
        )
    detail = (
        f"{'; '.join(details)} (shape seen from above the face against a plain reference of the word, at most "
        f"{constants.BEVEL_JIG_SHAPE_MISMATCH_LIMIT:g} of its area differing; centre off at most "
        f"{constants.BEVEL_JIG_BAR_TEXT_CENTER_TOLERANCE:g}, capitals {constants.BEVEL_JIG_BAR_CAP_HEIGHT:g} "
        f"+/-{constants.BEVEL_JIG_BAR_CAP_TOLERANCE:g}, edges at least {constants.BEVEL_JIG_BAR_TEXT_EDGE_MARGIN:g}, "
        f"counterbores at least {constants.BEVEL_JIG_BAR_TEXT_SCREW_MARGIN:g}, standing on the face)"
    )
    return models.CheckResult(name="17 stop bar words", problems=problems, detail=detail)


def measure_label(
    bar_mesh: trimesh.Trimesh, text_mesh: trimesh.Trimesh, wanted: reference.Shape
) -> models.LabelMeasure | None:
    """The size and place of a word on its bar, or None if the bar's exposed face is not flat with two counterbores."""
    bar, text = solids.from_mesh(bar_mesh), solids.from_mesh(text_mesh)
    face = solids.bounds(bar).high[2]
    loops = sorted(
        (shapely.Polygon(loop) for loop in bar.slice(face - _UNDER_FACE).to_polygons()),
        key=lambda loop: float(loop.area),
        reverse=True,
    )
    if len(loops) != 3:
        return None
    outline, *counterbores = loops

    letters = solids.pieces(text)
    low, high = solids.bounds(text).low, solids.bounds(text).high
    footprint = reference.area_of([numpy.asarray(loop) for loop in text.slice((low[2] + high[2]) / 2).to_polygons()])
    # The word reads along +y of the bar with the tops of its letters toward -u; turned, it reads along +x, tops to +y.
    reading = shapely.affinity.affine_transform(footprint, [0.0, 1.0, -1.0, 0.0, 0.0, 0.0])
    left, _, right, _ = outline.bounds
    between = sum(float(counterbore.centroid.y) for counterbore in counterbores) / len(counterbores)
    return models.LabelMeasure(
        letters=len(letters),
        # The letters read along the bar, so their height is across it, in u; round letters overshoot the flat ones.
        cap_height=min(solids.bounds(letter).high[0] - solids.bounds(letter).low[0] for letter in letters),
        edge_margin=min(low[0] - left, right - high[0]),
        screw_margin=min(float(footprint.distance(counterbore)) for counterbore in counterbores),
        bottom=round(low[2], 4),
        top=round(high[2], 4),
        face=face,
        overlap=solids.overlap_volume(bar, text),
        gap=max(solids.min_gap(bar, letter) for letter in letters),
        mismatch=reference.mismatch(reading, wanted),
        off_along=abs((low[1] + high[1]) / 2 - between),
        off_across=abs((low[0] + high[0]) / 2 - (left + right) / 2),
    )


###### PRIVATE ######


def _problems(bar: models.StopBar, grit: models.Grit, word: models.LabelMeasure) -> list[str]:
    problems: list[str] = []
    if word.letters != len(grit.label):
        problems.append(f"{word.letters} solids for {len(grit.label)} letters")
    if word.mismatch > constants.BEVEL_JIG_SHAPE_MISMATCH_LIMIT:
        problems.append(f"does not read as {grit.label}: {word.mismatch:.3f} of its area differs from the reference")
    if max(word.off_along, word.off_across) > constants.BEVEL_JIG_BAR_TEXT_CENTER_TOLERANCE:
        problems.append(f"off centre by {word.off_along:.2f} along and {word.off_across:.2f} across")
    if word.overlap > constants.TOUCHING_OVERLAP_TOLERANCE_MM3:
        problems.append(f"sunk into the bar ({word.overlap:.3f} mm3 shared)")
    if word.gap > _TOUCH or word.bottom > word.face + _TOUCH:
        problems.append(f"floats {max(word.gap, word.bottom - word.face):.3f} above the face")
    if abs(word.top - word.face - bar.text_height) > constants.BEVEL_JIG_MESH_TOLERANCE:
        problems.append(f"stands {word.top - word.face:.3f} above the face, not {bar.text_height:g}")
    if abs(word.cap_height - constants.BEVEL_JIG_BAR_CAP_HEIGHT) > constants.BEVEL_JIG_BAR_CAP_TOLERANCE:
        problems.append(f"capitals {word.cap_height:.2f} high")
    if word.edge_margin < constants.BEVEL_JIG_BAR_TEXT_EDGE_MARGIN:
        problems.append(f"only {word.edge_margin:.2f} from a long edge")
    if word.screw_margin < constants.BEVEL_JIG_BAR_TEXT_SCREW_MARGIN:
        problems.append(f"only {word.screw_margin:.2f} from a counterbore")
    return problems
