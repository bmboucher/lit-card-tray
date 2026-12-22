"""Clearance of a straight path: a swept volume must overlap none of the obstacles."""

from lit_card_tray import constants
from lit_card_tray.mechanical import fit_results, solids
from lit_card_tray.mechanical import models as mech_models


def sweep_check(name: str, swept: solids.Solid, obstacles: dict[str, solids.Solid]) -> mech_models.Findings:
    """A check that the swept volume overlaps none of the obstacles; the detail names what it would hit."""
    volumes = {label: solids.overlap_volume(swept, obstacle) for label, obstacle in obstacles.items()}
    total = sum(volumes.values())
    hit = [f"{label} ({volume:.3f} mm^3)" for label, volume in volumes.items() if volume > constants.INTERFERENCE_TOLERANCE_MM3]
    return mech_models.Findings(
        checks=[
            fit_results.check(
                name,
                not hit,
                f"swept volume {solids.volume(swept):.1f} mm^3, overlap {total:.6f} mm^3 (expected 0)"
                + (f", it would hit {', '.join(hit)}" if hit else ""),
            )
        ]
    )
