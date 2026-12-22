"""
Checks of the LED board that work on its copper (shapely shapes): copper to the board edge and the connectivity of
every LED to its line. The copper clear of the screw heads is checked by ``mounting``.
"""

import shapely.geometry
import shapely.strtree

from lit_card_tray import constants
import lit_card_tray.layout.board as board_layout
from lit_card_tray.pcb import copper as pcb_copper
from lit_card_tray.pcb import models
from lit_card_tray.pcb.led_board import names

POSITION_TOLERANCE: float = 1e-4
"""Distance below which two lengths of the board are the same."""

_EDGE_TOLERANCE: float = 1e-3


def check_copper_to_edge(dump: models.BoardDump) -> list[str]:
    """Every piece of copper is inside the outline and at least ``MIN_COPPER_TO_EDGE`` from it."""
    half = constants.LED_BOARD_WIDTH / 2
    inner = shapely.geometry.box(0.0, -half, constants.LED_BOARD_LENGTH, half).buffer(-constants.MIN_COPPER_TO_EDGE + _EDGE_TOLERANCE)
    return [
        f"{item.label} is closer than {constants.MIN_COPPER_TO_EDGE} to the board edge"
        for item in pcb_copper.copper_items(dump)
        if not inner.contains(item.shape)
    ]


def check_connectivity(dump: models.BoardDump) -> list[str]:
    """Every LED anode and every resistor cathode rail reaches the back-end pad of its line, no two nets touch, and
    each pass-through line joins its back-end pad to its front-end pad."""
    items = pcb_copper.copper_items(dump)
    components = _components(items)
    problems = _short_circuits(items, components)
    pad_component = {item.label: components[index] for index, item in enumerate(items)}
    for group in board_layout.charlieplex_groups():
        for reference, pin, line in (
            *(
                (names.led_reference(group.slot_index, led_index), names.LED_ANODE_PIN, group.anode_line)
                for led_index in range(constants.LEDS_PER_SLOT)
            ),
            *(
                (names.resistor_reference(group.slot_index, led_index), names.RESISTOR_OUTER_PIN, group.cathode_line)
                for led_index in range(constants.LEDS_PER_SLOT)
            ),
        ):
            end_pad = f"{names.BACK_END_CONNECTOR}.{constants.BACK_END_PAD_NAMES.index(line) + 1}"
            if pad_component.get(f"{reference}.{pin}") != pad_component.get(end_pad):
                problems.append(f"{reference}.{pin} does not reach {end_pad} ({line})")
    for index, net in enumerate(constants.FRONT_END_PAD_NAMES, start=1):
        back_pad = f"{names.BACK_END_CONNECTOR}.{constants.BACK_END_PAD_NAMES.index(net) + 1}"
        front_pad = f"{names.FRONT_END_CONNECTOR}.{index}"
        if pad_component.get(back_pad) != pad_component.get(front_pad):
            problems.append(f"{front_pad} does not reach {back_pad} ({net})")
    return problems


###### PRIVATE ######

def _components(items: list[models.CopperItem]) -> list[int]:
    """Connected component number of every item: items touch when they overlap on a common copper layer."""
    parent = list(range(len(items)))

    def _root_of(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    for layer in pcb_copper.COPPER_LAYERS:
        on_layer = [index for index, item in enumerate(items) if layer in item.layers]
        tree = shapely.strtree.STRtree([items[index].shape for index in on_layer])
        for index in on_layer:
            for other in tree.query(items[index].shape, predicate="intersects"):
                parent[_root_of(index)] = _root_of(on_layer[int(other)])
    return [_root_of(index) for index in range(len(items))]


def _short_circuits(items: list[models.CopperItem], components: list[int]) -> list[str]:
    nets_of_component: dict[int, set[str]] = {}
    for item, component in zip(items, components, strict=True):
        if item.net:
            nets_of_component.setdefault(component, set()).add(item.net)
    return [f"copper of nets {sorted(nets)} is joined" for nets in nets_of_component.values() if len(nets) > 1]
