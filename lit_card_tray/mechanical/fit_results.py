"""Builders for the lines of the fit report: a check against a limit or an expected value, and measurements."""

import collections.abc

from lit_card_tray import constants
from lit_card_tray.mechanical import models as mech_models

ROUND_TOLERANCE_MM: float = 2.0e-3
"""Tolerance for values measured across round parts, whose 48-sided outlines differ from true circles by up to 0.7 um
per 0.3 mm of gap, and across single-precision STL files."""

_NO_ITEMS: str = "no items"


def check(name: str, passed: bool, detail: str) -> mech_models.CheckResult:
    """A check with a free-form detail."""
    return mech_models.CheckResult(name=name, passed=passed, detail=detail)


def at_least(name: str, value: float, limit: float, note: str = "") -> mech_models.CheckResult:
    """Passes when ``value`` is at least ``limit``."""
    return check(name, value >= limit - constants.EXPECTATION_TOLERANCE_MM, f"{value:.3f} (at least {limit:.3f}){note}")


def at_most(name: str, value: float, limit: float, note: str = "") -> mech_models.CheckResult:
    """Passes when ``value`` is at most ``limit``."""
    return check(name, value <= limit + constants.EXPECTATION_TOLERANCE_MM, f"{value:.3f} (at most {limit:.3f}){note}")


def equals(
    name: str, value: float, expected: float, tolerance: float = constants.EXPECTATION_TOLERANCE_MM, note: str = ""
) -> mech_models.CheckResult:
    """Passes when ``value`` equals ``expected`` within ``tolerance``."""
    return check(name, abs(value - expected) <= tolerance, f"{value:.3f} (expected {expected:.3f}){note}")


def zero_volume(name: str, volume_mm3: float, tolerance: float = constants.INTERFERENCE_TOLERANCE_MM3, note: str = "") -> mech_models.CheckResult:
    """Passes when an overlap volume is zero within ``tolerance``."""
    return check(name, volume_mm3 <= tolerance, f"overlap {volume_mm3:.6f} mm^3 (expected 0){note}")


def smallest_at_least(name: str, items: list[mech_models.Labelled], limit: float) -> mech_models.CheckResult:
    """Passes when every item is at least ``limit``; the detail names the smallest and the largest."""
    return _extreme(name, items, f"at least {limit:.3f}", lambda value: value >= limit - constants.EXPECTATION_TOLERANCE_MM)


def all_equal(
    name: str, items: list[mech_models.Labelled], expected: float, tolerance: float = constants.EXPECTATION_TOLERANCE_MM
) -> mech_models.CheckResult:
    """Passes when every item equals ``expected``; the detail names the smallest and the largest."""
    return _extreme(name, items, f"expected {expected:.3f}", lambda value: abs(value - expected) <= tolerance)


def all_match(
    name: str, items: list[mech_models.Expected], tolerance: float = constants.EXPECTATION_TOLERANCE_MM
) -> mech_models.CheckResult:
    """Passes when every item is within ``tolerance`` of its expected value; the detail gives the errors (measured minus
    expected) and the worst item's values."""
    if not items:
        return check(name, False, _NO_ITEMS)
    worst = max(items, key=lambda item: abs(item.error))
    return check(
        f"{name} (measured minus layout)",
        all(abs(item.error) <= tolerance for item in items),
        f"{len(items)} items, largest error {worst.error:+.3f} ({worst.label}: measured {worst.measured:.3f}, "
        f"layout {worst.expected:.3f}) (expected within {tolerance:g})",
    )


def all_at_most(name: str, items: list[mech_models.Labelled], limit: float) -> mech_models.CheckResult:
    """Passes when every item is at most ``limit``."""
    return _extreme(name, items, f"at most {limit:.3f}", lambda value: value <= limit + constants.EXPECTATION_TOLERANCE_MM)


def measurement(name: str, value: float, expected: float | None = None) -> mech_models.Measurement:
    """A measurement line, with the expected value when the design fixes one."""
    return mech_models.Measurement(name=name, value_mm=value, expected_mm=expected)


def smallest(items: list[mech_models.Labelled]) -> mech_models.Labelled:
    """The item with the smallest value."""
    return min(items, key=lambda item: item.value)


def largest(items: list[mech_models.Labelled]) -> mech_models.Labelled:
    """The item with the largest value."""
    return max(items, key=lambda item: item.value)


###### PRIVATE ######


def _extreme(name: str, items: list[mech_models.Labelled], rule: str, accepts: collections.abc.Callable[[float], bool]) -> mech_models.CheckResult:
    if not items:
        return check(name, False, _NO_ITEMS)
    low = smallest(items)
    high = largest(items)
    passed = all(accepts(item.value) for item in items)
    return check(
        name,
        passed,
        f"{len(items)} items, smallest {low.value:.3f} ({low.label}), largest {high.value:.3f} ({high.label}) ({rule})",
    )
