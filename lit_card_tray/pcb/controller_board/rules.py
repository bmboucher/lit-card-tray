"""Design rules and net classes of the controller board (written into its project file)."""

from lit_card_tray import constants
from lit_card_tray.pcb import models, project
from lit_card_tray.pcb.controller_board import design

POWER_CLASS: str = "Power"
INPUT_CLASS: str = "Input"
DEFAULT_CLASS: str = "Default"

GROUND_NET: str = "GND"
"""The ground net."""

SUPPLY_NET: str = "VBUS"
"""The switched 5 V net, which supplies the driver boards through J2."""

POUR_NETS: dict[models.Layer, str] = {models.Layer.FRONT_COPPER: SUPPLY_NET, models.Layer.BACK_COPPER: GROUND_NET}
"""The net of the copper pour on each layer, as on the driver board."""

PLANE_TRAVEL_COST: dict[models.Layer, int] = {models.Layer.FRONT_COPPER: 5, models.Layer.BACK_COPPER: 20}
"""Extra router cost per step of a track on a layer inside the pour area (tracks cut the pour of that layer)."""

POUR_GOAL_MARGIN: float = 0.0
"""A track that joins a pour island may end anywhere inside a piece of the pour."""

_POWER_PRIORITY: int = 0
_INPUT_PRIORITY: int = 1


def design_rules() -> models.DesignRules:
    """JLCPCB two-layer limits with the clearance of the driver board."""
    rules = project.design_rules()
    rules.min_clearance = constants.DRIVER_BOARD_CLEARANCE
    rules.min_hole_clearance = constants.DRIVER_BOARD_CLEARANCE
    return rules


def net_settings() -> models.NetSettings:
    """The Default, Power and Input classes and the patterns that assign them to nets."""
    return models.NetSettings(
        classes=[
            _net_class(DEFAULT_CLASS, constants.SIGNAL_TRACE_WIDTH, models.DEFAULT_NET_CLASS_PRIORITY),
            _net_class(POWER_CLASS, constants.POWER_TRACE_WIDTH, _POWER_PRIORITY),
            _net_class(INPUT_CLASS, constants.CONTROLLER_BOARD_INPUT_TRACK_WIDTH, _INPUT_PRIORITY),
        ],
        netclass_patterns=[
            *(models.NetClassPattern(netclass=POWER_CLASS, pattern=net) for net in design.POWER_NETS),
            *(models.NetClassPattern(netclass=INPUT_CLASS, pattern=net) for net in design.INPUT_NETS),
        ],
    )


def class_of(net: str) -> str:
    """Name of the net class a net belongs to."""
    if net in design.POWER_NETS:
        return POWER_CLASS
    if net in design.INPUT_NETS:
        return INPUT_CLASS
    return DEFAULT_CLASS


def pour_layer_of(net: str) -> models.Layer | None:
    """The layer whose pour carries a net, or None for a net that is routed with tracks."""
    return next((layer for layer, pour_net in POUR_NETS.items() if pour_net == net), None)


def track_width(net: str) -> float:
    """Track width of a net: that of its net class."""
    widths = {
        POWER_CLASS: constants.POWER_TRACE_WIDTH,
        INPUT_CLASS: constants.CONTROLLER_BOARD_INPUT_TRACK_WIDTH,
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
