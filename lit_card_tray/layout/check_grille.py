"""Design checks of the grille in the deck of the controller tray."""

import math

from lit_card_tray import constants
from lit_card_tray.layout import check_support, controller_tray, grille

_SLIT_WIDTH_RANGE: tuple[float, float] = (1.0, 1.5)
_MIN_RIB: float = 1.2
_MIN_CROSS_RIB: float = 1.6
_MAX_BRIDGE: float = 12.0
_MIN_OVERLAP: float = 0.3
_MAX_SLANT_DEGREES: float = 40.0
_MIN_BEFORE_LEDGE: float = 0.5
_MIN_FLOW_AREA: float = 150.0
_MIN_BUTTON_ZONE_MARGIN: float = 5.0
_MIN_SENSOR_ZONE_MARGIN: float = 2.5
_PRESS_FORCE: float = 20.0
_MAX_PRESS_STRESS: float = 15.0
_MAX_RIB_STRESS: float = 40.0
_MAX_OVERLAP_AREA: float = 1e-6


def problems() -> list[str]:
    """Every violated invariant of the grille."""
    return _check_ribs() + _check_slits() + _check_strength()


###### PRIVATE ######


def _check_ribs() -> list[str]:
    low, high = _SLIT_WIDTH_RANGE
    width = constants.CONTROLLER_GRILLE_SLIT_WIDTH
    label = "width of a slit (CONTROLLER_GRILLE_SLIT_WIDTH)"
    found = check_support.at_least(label, width, low) + check_support.at_most(label, width, high)
    found += check_support.at_least("rib between two rows of slits (CONTROLLER_GRILLE_PITCH)", constants.CONTROLLER_GRILLE_PITCH - width, _MIN_RIB)
    found += check_support.at_least("cross rib (CONTROLLER_GRILLE_CROSS_RIB)", constants.CONTROLLER_GRILLE_CROSS_RIB, _MIN_CROSS_RIB)
    found += check_support.at_most("bridge over a slit (CONTROLLER_GRILLE_SEGMENT_LENGTH)", constants.CONTROLLER_GRILLE_SEGMENT_LENGTH, _MAX_BRIDGE)
    found += check_support.at_least(
        "deck closing a slit as seen from above (CONTROLLER_GRILLE_SHIFT)", constants.CONTROLLER_GRILLE_SHIFT - width, _MIN_OVERLAP
    )
    found += check_support.at_most(
        "slant of the slits from vertical in degrees (CONTROLLER_GRILLE_SHIFT)", math.degrees(grille.slant_angle()), _MAX_SLANT_DEGREES
    )
    return found


def _check_slits() -> list[str]:
    slits = grille.slits()
    if not slits:
        return ["the grille (CONTROLLER_GRILLE_EDGE_MARGIN, CONTROLLER_GRILLE_SIDE_LIMIT) has no slit"]
    found = check_support.at_least(
        "shortest slit (CONTROLLER_GRILLE_MIN_SLIT_LENGTH)",
        min(slit.y_span.length for slit in slits),
        constants.CONTROLLER_GRILLE_MIN_SLIT_LENGTH,
    )
    margin = constants.CONTROLLER_GRILLE_EDGE_MARGIN
    across = [point.x for slit in slits for point in slit.profile]
    tops = [point.x for slit in slits for point in slit.profile if point.z == controller_tray.deck_z_span().end]
    found += check_support.at_least("slits from the panel (CONTROLLER_GRILLE_EDGE_MARGIN)", min(across) - controller_tray.panel_x(), margin)
    found += check_support.at_least("slits from the front edge of the deck (CONTROLLER_GRILLE_EDGE_MARGIN)", controller_tray.deck_top_front_x() - max(tops), margin)
    found += check_support.at_least("slits before the ledge (CONTROLLER_GRILLE_SHIFT)", controller_tray.ledge_x_span().start - max(across), _MIN_BEFORE_LEDGE)
    found += check_support.at_least("open area across the flow (CONTROLLER_GRILLE_SEGMENT_LENGTH, CONTROLLER_GRILLE_PITCH)", grille.flow_area(), _MIN_FLOW_AREA)
    for zone in grille.solid_zones():
        shape = grille.zone_shape(zone)
        if any(grille.swept_strip(slit).intersection(shape).area > _MAX_OVERLAP_AREA for slit in slits):
            found.append(f"a slit of the grille enters the solid zone of the {zone.name}")
    return found


def _check_strength() -> list[str]:
    found = check_support.at_least(
        "button zone beyond the button hole (CONTROLLER_BUTTON_ZONE_RADIUS)",
        constants.CONTROLLER_BUTTON_ZONE_RADIUS - controller_tray.button_hole().radius,
        _MIN_BUTTON_ZONE_MARGIN,
    )
    found += check_support.at_least(
        "sensor zone beyond the sensor seat (CONTROLLER_SENSOR_ZONE_RADIUS)",
        constants.CONTROLLER_SENSOR_ZONE_RADIUS - controller_tray.sensor_seat().radius,
        _MIN_SENSOR_ZONE_MARGIN,
    )
    found += check_support.at_most("stress of a press on the button (CONTROLLER_BUTTON_ZONE_RADIUS)", grille.press_stress(_PRESS_FORCE), _MAX_PRESS_STRESS)
    found += check_support.at_most("stress of a press on one rib (CONTROLLER_GRILLE_PITCH)", grille.rib_stress(_PRESS_FORCE), _MAX_RIB_STRESS)
    return found
