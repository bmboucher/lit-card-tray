"""Design rules and net classes of the test jig PCB (written into its project file)."""

from lit_card_tray import constants
from lit_card_tray.pcb import models, project
from lit_card_tray.pcb.test_jig import design

DEFAULT_CLASS: str = "Default"
POWER_CLASS: str = "Power"
RAIL_CLASS: str = "Rail3V3"

_POWER_PRIORITY: int = 0
_RAIL_PRIORITY: int = 1


def design_rules() -> models.DesignRules:
    """JLCPCB two-layer limits with this board's clearance."""
    rules = project.design_rules()
    rules.min_clearance = constants.TEST_JIG_CLEARANCE
    rules.min_hole_clearance = constants.TEST_JIG_CLEARANCE
    return rules


def net_settings() -> models.NetSettings:
    """The Default, Power and Rail3V3 classes and the patterns that assign them to nets."""
    return models.NetSettings(
        classes=[
            _net_class(DEFAULT_CLASS, constants.SIGNAL_TRACE_WIDTH, models.DEFAULT_NET_CLASS_PRIORITY),
            _net_class(POWER_CLASS, constants.TEST_JIG_POWER_TRACK_WIDTH, _POWER_PRIORITY),
            _net_class(RAIL_CLASS, constants.TEST_JIG_RAIL_3V3_TRACK_WIDTH, _RAIL_PRIORITY),
        ],
        netclass_patterns=[
            *(models.NetClassPattern(netclass=POWER_CLASS, pattern=net) for net in design.POWER_NETS),
            *(models.NetClassPattern(netclass=RAIL_CLASS, pattern=net) for net in design.RAIL_3V3_NETS),
        ],
    )


def class_of(net: str) -> str:
    """Name of the net class a net belongs to."""
    if net in design.POWER_NETS:
        return POWER_CLASS
    if net in design.RAIL_3V3_NETS:
        return RAIL_CLASS
    return DEFAULT_CLASS


def track_width(net: str) -> float:
    """Track width of a net: that of its net class."""
    widths = {
        POWER_CLASS: constants.TEST_JIG_POWER_TRACK_WIDTH,
        RAIL_CLASS: constants.TEST_JIG_RAIL_3V3_TRACK_WIDTH,
        DEFAULT_CLASS: constants.SIGNAL_TRACE_WIDTH,
    }
    return widths[class_of(net)]


###### PRIVATE ######


def _net_class(name: str, track_width_mm: float, priority: int) -> models.NetClass:
    return models.NetClass(
        name=name,
        clearance=constants.TEST_JIG_CLEARANCE,
        track_width=track_width_mm,
        via_diameter=constants.VIA_DIAMETER,
        via_drill=constants.VIA_DRILL,
        priority=priority,
    )
