"""Colours and display names shared by the 3D renders and the section drawings."""

from lit_card_tray import constants
from lit_card_tray.mechanical import controller_parts
from lit_card_tray.mechanical import models as mech_models
from lit_card_tray.solder_jig import models as solder_jig_models

KIND_COLORS: dict[mech_models.PartKind, tuple[float, float, float]] = {
    mech_models.PartKind.BODY: (0.62, 0.62, 0.67),
    mech_models.PartKind.SHEET: (0.62, 0.86, 0.95),
    mech_models.PartKind.LED_BOARD: (0.1, 0.5, 0.2),
    mech_models.PartKind.LED: (1.0, 1.0, 1.0),
    mech_models.PartKind.RESISTOR: (0.05, 0.05, 0.05),
    mech_models.PartKind.DRIVER_BOARD: (0.1, 0.5, 0.2),
    mech_models.PartKind.DRIVER_COMPONENT: (0.15, 0.15, 0.18),
    mech_models.PartKind.CARD: (0.25, 0.45, 0.85),
    mech_models.PartKind.INSERT: (0.8, 0.62, 0.1),
    mech_models.PartKind.SCREW: (0.72, 0.76, 0.8),
    mech_models.PartKind.PAD: (0.85, 0.55, 0.2),
    mech_models.PartKind.LINK: (0.85, 0.1, 0.75),
    mech_models.PartKind.WIRE: (1.0, 0.4, 0.0),
    mech_models.PartKind.CHAIN_CONNECTOR: (0.0, 0.7, 0.75),
    mech_models.PartKind.PROGRAM_SOCKET: (0.9, 0.35, 0.6),
    mech_models.PartKind.CONTROLLER_BOARD: (0.1, 0.5, 0.2),
    mech_models.PartKind.CONTROLLER_COMPONENT: (0.15, 0.15, 0.18),
    mech_models.PartKind.BUTTON: (0.8, 0.15, 0.15),
    mech_models.PartKind.SENSOR: (0.95, 0.75, 0.2),
    mech_models.PartKind.BATTERY: (0.55, 0.3, 0.8),
    mech_models.PartKind.MODULE_BOARD: (0.1, 0.3, 0.75),
    mech_models.PartKind.MODULE_COMPONENT: (0.85, 0.85, 0.35),
    mech_models.PartKind.BOX: (0.78, 0.72, 0.62),
    mech_models.PartKind.LID: (0.8, 0.8, 0.85),
}
"""RGB colour (0-1) of every part kind."""

KIND_LABELS: dict[mech_models.PartKind, str] = {
    mech_models.PartKind.BODY: "tray body",
    mech_models.PartKind.SHEET: "acrylic sheet",
    mech_models.PartKind.LED_BOARD: "LED PCB",
    mech_models.PartKind.LED: "LED",
    mech_models.PartKind.RESISTOR: "resistor",
    mech_models.PartKind.DRIVER_BOARD: "driver PCB",
    mech_models.PartKind.DRIVER_COMPONENT: "driver component",
    mech_models.PartKind.CARD: "cards",
    mech_models.PartKind.INSERT: "heat-set insert",
    mech_models.PartKind.SCREW: "M2 screw",
    mech_models.PartKind.PAD: "solder pad / copper",
    mech_models.PartKind.LINK: "seam solder link",
    mech_models.PartKind.WIRE: "driver wire",
    mech_models.PartKind.CHAIN_CONNECTOR: "chain connector",
    mech_models.PartKind.PROGRAM_SOCKET: "programming connector",
    mech_models.PartKind.CONTROLLER_BOARD: "controller PCB",
    mech_models.PartKind.CONTROLLER_COMPONENT: "controller component",
    mech_models.PartKind.BUTTON: "push button",
    mech_models.PartKind.SENSOR: "light sensor",
    mech_models.PartKind.BATTERY: "battery and plug",
    mech_models.PartKind.MODULE_BOARD: "PowerBoost PCB",
    mech_models.PartKind.MODULE_COMPONENT: "PowerBoost part",
    mech_models.PartKind.BOX: "box",
    mech_models.PartKind.LID: "lid",
}
"""Human-readable name of every part kind, used in drawing labels and legends."""

PART_COLORS: dict[str, tuple[float, float, float]] = {
    controller_parts.PART_BACK_BODY: (0.80, 0.69, 0.56),
    controller_parts.PART_MIDDLE_BODY: (0.55, 0.68, 0.80),
    controller_parts.PART_BATTERY_LEAD: (1.0, 0.45, 0.0),
    controller_parts.PART_JOINTS: (0.95, 0.6, 0.1),
    solder_jig_models.ScenePartName.JIG: (0.62, 0.62, 0.67),
    solder_jig_models.ScenePartName.SOCKET: (0.0, 0.7, 0.75),
    solder_jig_models.ScenePartName.HEADER: (0.95, 0.55, 0.1),
}
"""RGB colour of the parts that are told apart from the others of their kind."""

PART_LABELS: dict[str, str] = {
    controller_parts.PART_BACK_BODY: "back piece",
    controller_parts.PART_MIDDLE_BODY: "middle piece",
    controller_parts.PART_BATTERY_LEAD: "battery wires",
    controller_parts.PART_JOINTS: "room for solder joints",
    solder_jig_models.ScenePartName.JIG: "solder jig",
    solder_jig_models.ScenePartName.SOCKET: "socket J1 and its leads",
    solder_jig_models.ScenePartName.HEADER: "pin header J2 and its leads",
}
"""Legend text of the parts that have their own colour."""

EMPTY_SLOTS_TEXT: str = (
    f"Slots {', '.join(str(slot) for slot in constants.EMPTY_ROW_SLOTS[:-1])} and {constants.EMPTY_ROW_SLOTS[-1]} "
    "(row slots counted from 0 at the driver end) are drawn without cards on purpose."
)
"""The note that the empty row slots are intentional, for every picture that shows cards."""


def part_color(name: str, kind: mech_models.PartKind) -> tuple[float, float, float]:
    """The colour of a part: its own where it has one, else the colour of its kind."""
    return PART_COLORS.get(name, KIND_COLORS[kind])
