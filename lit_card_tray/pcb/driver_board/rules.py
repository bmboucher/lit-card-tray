"""Design rules and net classes of the driver board (written into its project file)."""

from lit_card_tray import constants
from lit_card_tray.pcb import models, project
from lit_card_tray.pcb.driver_board import design

POWER_CLASS: str = "Power"
DRIVE_CLASS: str = "Drive"
DEFAULT_CLASS: str = "Default"

GROUND_NET: str = "GND"
"""The ground net."""

SUPPLY_NET: str = "VBUS"
"""The 5 V net, which carries the supply of every row through J1 and J2."""

POUR_NETS: dict[models.Layer, str] = {models.Layer.FRONT_COPPER: SUPPLY_NET, models.Layer.BACK_COPPER: GROUND_NET}
"""The net of the copper pour on each layer. To swap the pours, exchange the two nets, set ``PLANE_TRAVEL_COST`` to suit (5 and 10 routed cleanly with 5 V on the back) and reroute."""

PLANE_TRAVEL_COST: dict[models.Layer, int] = {models.Layer.FRONT_COPPER: 5, models.Layer.BACK_COPPER: 20}
"""Extra router cost per step of a track on a layer inside the pour area (tracks cut the pour of that layer)."""

POUR_GOAL_MARGIN: float = 0.0
"""A track that joins a pour island may end anywhere inside a piece of the pour. With the margin of
``constants.ROUTER_POUR_GOAL_MARGIN`` the router leaves a thermal spoke of this board on an isolated island."""

_POWER_PRIORITY: int = 0
_DRIVE_PRIORITY: int = 1


def design_rules() -> models.DesignRules:
    """JLCPCB two-layer limits with this board's 0.15 mm clearance."""
    rules = project.design_rules()
    rules.min_clearance = constants.DRIVER_BOARD_CLEARANCE
    rules.min_hole_clearance = constants.DRIVER_BOARD_CLEARANCE
    return rules


def net_settings() -> models.NetSettings:
    """The Default, Power and Drive classes and the patterns that assign them to nets."""
    return models.NetSettings(
        classes=[
            _net_class(DEFAULT_CLASS, constants.SIGNAL_TRACE_WIDTH, models.DEFAULT_NET_CLASS_PRIORITY),
            _net_class(POWER_CLASS, constants.POWER_TRACE_WIDTH, _POWER_PRIORITY),
            _net_class(DRIVE_CLASS, constants.DRIVE_TRACE_WIDTH, _DRIVE_PRIORITY),
        ],
        netclass_patterns=[
            *(models.NetClassPattern(netclass=POWER_CLASS, pattern=net) for net in design.POWER_NETS),
            *(models.NetClassPattern(netclass=DRIVE_CLASS, pattern=net) for net in design.DRIVE_NETS),
        ],
    )


def class_of(net: str) -> str:
    """Name of the net class a net belongs to."""
    if net in design.POWER_NETS:
        return POWER_CLASS
    if net in design.DRIVE_NETS:
        return DRIVE_CLASS
    return DEFAULT_CLASS


def pour_layer_of(net: str) -> models.Layer | None:
    """The layer whose pour carries a net, or None for a net that is routed with tracks."""
    return next((layer for layer, pour_net in POUR_NETS.items() if pour_net == net), None)


def track_width(net: str) -> float:
    """Track width of a net: that of its net class."""
    widths = {
        POWER_CLASS: constants.POWER_TRACE_WIDTH,
        DRIVE_CLASS: constants.DRIVE_TRACE_WIDTH,
        DEFAULT_CLASS: constants.SIGNAL_TRACE_WIDTH,
    }
    return widths[class_of(net)]


###### PRIVATE ######


def _net_class(name: str, track_width_mm: float, priority: int) -> models.NetClass:
    return models.NetClass(
        name=name,
        clearance=constants.DRIVER_BOARD_CLEARANCE,
        track_width=track_width_mm,
        via_diameter=constants.VIA_DIAMETER,
        via_drill=constants.VIA_DRILL,
        priority=priority,
    )
