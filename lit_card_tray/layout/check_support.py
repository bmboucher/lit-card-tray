"""Small helpers shared by the design checks: minimum comparisons and gaps between intervals and blocks."""

from lit_card_tray import models

TOLERANCE: float = 1e-6
"""Rounding allowance for comparisons of derived lengths."""


def at_least(label: str, value: float, minimum: float) -> list[str]:
    """One problem sentence if ``value`` is below ``minimum`` (allowing for rounding), else none."""
    if value < minimum - TOLERANCE:
        return [f"{label} is {value:.4f}, which is {minimum - value:.4f} below the minimum {minimum}"]
    return []


def at_most(label: str, value: float, maximum: float) -> list[str]:
    """One problem sentence if ``value`` is above ``maximum`` (allowing for rounding), else none."""
    if value > maximum + TOLERANCE:
        return [f"{label} is {value:.4f}, which is {value - maximum:.4f} above the maximum {maximum}"]
    return []


def equal(label: str, first: float, second: float) -> list[str]:
    """One problem sentence if the two values differ by more than the rounding allowance, else none."""
    if abs(first - second) > TOLERANCE:
        return [f"{label}: {first:.4f} differs from {second:.4f} by {abs(first - second):.4f}"]
    return []


def span_gap(first: models.Span, second: models.Span) -> float:
    """Distance between two intervals along their axis; negative by the overlap when they overlap."""
    return max(first.start - second.end, second.start - first.end)


def box_gap(first: models.Box, second: models.Box) -> float:
    """Distance between two blocks (the largest gap along any axis); negative when they share volume."""
    return max(
        span_gap(first.x_span, second.x_span),
        span_gap(first.y_span, second.y_span),
        span_gap(first.z_span, second.z_span),
    )


def cylinder_box(cylinder: models.Cylinder) -> models.Box:
    """The block that bounds a cylinder (the axis span in full, the other two extended by the radius)."""
    radius = cylinder.radius
    return models.Box(
        x_span=_widen(cylinder.x_span, radius, cylinder.axis != models.Axis.ALONG_ROW),
        y_span=_widen(cylinder.y_span, radius, True),
        z_span=_widen(cylinder.z_span, radius, cylinder.axis != models.Axis.VERTICAL),
    )


def prism_box(prism: models.Prism) -> models.Box:
    """The block that bounds a prism of an (X, Z) outline."""
    along = [point.x for point in prism.profile]
    up = [point.z for point in prism.profile]
    return models.Box(
        x_span=models.Span(start=min(along), end=max(along)), y_span=prism.y_span, z_span=models.Span(start=min(up), end=max(up))
    )


def cross_prism_box(prism: models.CrossPrism) -> models.Box:
    """The block that bounds a prism of a (Y, Z) outline."""
    across = [point.row_y for point in prism.profile]
    up = [point.row_z for point in prism.profile]
    return models.Box(
        x_span=prism.x_span, y_span=models.Span(start=min(across), end=max(across)), z_span=models.Span(start=min(up), end=max(up))
    )


###### PRIVATE ######


def _widen(span: models.Span, radius: float, widen: bool) -> models.Span:
    if not widen:
        return span
    return models.Span(start=span.start - radius, end=span.end + radius)
