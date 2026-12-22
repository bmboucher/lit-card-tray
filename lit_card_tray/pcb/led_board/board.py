"""
Board specification of the LED board: placement, nets from the schematic netlist, copper, holes and outline.

Everything positional comes from ``layout``; pad positions come from the
footprint catalog (real KiCad footprints), nets from the exported netlist.
The front copper carries the LEDs, the resistors and the rails of each slot; the back copper carries the
connection pads and the lanes of the eight lines (L0-L3 between the back-end pads and the rail vias, P0-P3 from the
back-end pads to the front-end pads).
"""

from lit_card_tray import constants
import lit_card_tray.layout.board as board_layout
from lit_card_tray import models as base_models
from lit_card_tray.pcb import marks, models, mounting, shapes, transforms
from lit_card_tray.pcb.led_board import names, parts, silkscreen

LED_ROTATION: float = 270.0
"""LED rotation: long axis along y, pad 2 (anode) toward -y, pad 1 (cathode) toward the resistor at +y."""

RESISTOR_ROTATION: float = 90.0
"""Resistor rotation: long axis along y, pad 1 toward the LED at -y, pad 2 toward the cathode rail at +y."""

STEP_VIA_DISTANCE: float = 1.0
"""Smallest distance from the 45 degree step of a P line (centre line) to the centre of any via."""

_ANODE_PAD: str = names.LED_ANODE_PIN
_CATHODE_PAD: str = names.LED_CATHODE_PIN


def build_board_spec(
    pcb_path: str,
    library_dir: str,
    netlist: models.Netlist,
    catalog: models.FootprintCatalog,
) -> models.BoardSpec:
    """The complete specification of the LED board."""
    plan = _Plan(netlist, catalog)
    return models.BoardSpec(
        pcb_path=pcb_path,
        libraries=[models.LibraryRef(nickname=constants.PCB_LIBRARY_NAME, path=library_dir)],
        origin=base_models.BoardPoint(x=constants.PCB_PAGE_ORIGIN[0], y=constants.PCB_PAGE_ORIGIN[1]),
        drill_origin=base_models.BoardPoint(x=0.0, y=-constants.LED_BOARD_WIDTH / 2),
        stackup=models.StackupSpec(
            thickness=constants.LED_BOARD_THICKNESS,
            copper_layers=2,
            copper_thickness=constants.PCB_COPPER_THICKNESS,
            mask_color=constants.LED_BOARD_MASK_COLOR,
            silk_color=constants.LED_BOARD_SILK_COLOR,
        ),
        nets=[net.name for net in netlist.nets],
        footprints=plan.footprints(),
        tracks=plan.tracks(),
        vias=plan.vias(),
        zones=mounting.keepout_zones(board_layout.mount_holes()),
        shapes=[*_outline(), marks.logo_shape(silkscreen.MARKS)],
        texts=silkscreen.silk_texts(),
    )


def lane_y(net: str) -> float:
    """y of the back-layer lane of a line (the y of its back-end pad)."""
    return constants.EDGE_PAD_Y_POSITIONS[constants.BACK_END_PAD_NAMES.index(net)]


###### PRIVATE ######

#### Placement and nets ####


class _Plan:
    """Placement and routing of the LED board, derived from the netlist and the footprint catalog."""

    def __init__(self, netlist: models.Netlist, catalog: models.FootprintCatalog) -> None:
        self.netlist = netlist
        self.led = catalog.find(names.lib_id(names.LED_FOOTPRINT))
        self.resistor = catalog.find(names.lib_id(names.RESISTOR_FOOTPRINT))

    def footprints(self) -> list[models.FootprintInstance]:
        """LEDs, resistors, the two pad rows and the mounting holes."""
        result: list[models.FootprintInstance] = []
        for site in board_layout.led_sites():
            result.append(
                self._instance(
                    names.led_reference(site.slot_index, site.led_index),
                    names.LED_FOOTPRINT,
                    site.led_center,
                    LED_ROTATION,
                    [names.LED_ANODE_PIN, names.LED_CATHODE_PIN],
                )
            )
            result.append(
                self._instance(
                    names.resistor_reference(site.slot_index, site.led_index),
                    names.RESISTOR_FOOTPRINT,
                    site.resistor_center,
                    RESISTOR_ROTATION,
                    [names.RESISTOR_INNER_PIN, names.RESISTOR_OUTER_PIN],
                )
            )
        for reference, edge in (
            (names.BACK_END_CONNECTOR, base_models.PadEdge.BACK),
            (names.FRONT_END_CONNECTOR, base_models.PadEdge.FRONT),
        ):
            origin = base_models.BoardPoint(x=parts.edge_connector_origin_x(edge), y=0.0)
            pads = [str(number) for number in range(1, len(parts.edge_pads_of(edge)) + 1)]
            result.append(
                self._instance(
                    reference, parts.edge_footprint_name(edge), origin, 0.0, pads, side=base_models.BoardSide.BACK
                )
            )
        result += mounting.instances(board_layout.mount_holes())
        return result

    def _instance(
        self,
        reference: str,
        footprint: str,
        position: base_models.BoardPoint,
        rotation: float,
        pads: list[str],
        side: base_models.BoardSide = base_models.BoardSide.FRONT,
    ) -> models.FootprintInstance:
        component = self.netlist.component(reference)
        return models.FootprintInstance(
            reference=reference,
            value=component.value,
            lib_id=names.lib_id(footprint),
            position=position,
            rotation=rotation,
            side=side,
            symbol_uuid=component.symbol_uuid,
            fields=component.fields,
            pad_nets=[models.PadNet(pad=pad, net=self.netlist.net_of(reference, pad)) for pad in pads],
            reference_layer=models.Layer.BACK_FAB if side == base_models.BoardSide.BACK else models.Layer.FRONT_FAB,
        )

    #### Copper ####

    def tracks(self) -> list[models.TrackSpec]:
        """Rails with their stubs, LED-to-resistor links and the back-layer lanes."""
        tracks: list[models.TrackSpec] = []
        for slot_index in range(constants.SLOTS_PER_BOARD):
            tracks += self._slot_tracks(slot_index)
        for site in board_layout.led_sites():
            tracks.append(self._link_track(site))
        tracks += _lanes(self.vias())
        return tracks

    def vias(self) -> list[models.ViaSpec]:
        """Rail vias: one on each rail at the y of its line's lane."""
        vias: list[models.ViaSpec] = []
        for slot_index in range(constants.SLOTS_PER_BOARD):
            first_site = self._slot_sites(slot_index)[0]
            for net, rail_x in (
                (self._anode_net(first_site), board_layout.anode_rail_x(slot_index)),
                (self._cathode_net(first_site), board_layout.cathode_rail_x(slot_index)),
            ):
                vias.append(
                    models.ViaSpec(
                        net=net,
                        position=base_models.BoardPoint(x=rail_x, y=lane_y(net)),
                        drill=constants.VIA_DRILL,
                        diameter=constants.VIA_DIAMETER,
                    )
                )
        return vias

    def _slot_sites(self, slot_index: int) -> list[base_models.LedSite]:
        return [site for site in board_layout.led_sites() if site.slot_index == slot_index]

    def _anode_net(self, site: base_models.LedSite) -> str:
        return self.netlist.net_of(names.led_reference(site.slot_index, site.led_index), names.LED_ANODE_PIN)

    def _cathode_net(self, site: base_models.LedSite) -> str:
        reference = names.resistor_reference(site.slot_index, site.led_index)
        return self.netlist.net_of(reference, names.RESISTOR_OUTER_PIN)

    def _slot_tracks(self, slot_index: int) -> list[models.TrackSpec]:
        """The two rails of a slot and the stub from each pad to its rail; a rail spans its lowest to highest stub."""
        sites = self._slot_sites(slot_index)
        anode_x = board_layout.anode_rail_x(slot_index)
        cathode_x = board_layout.cathode_rail_x(slot_index)
        anode_pads = [transforms.pad_center(self.led.pad(_ANODE_PAD), site.led_center, LED_ROTATION) for site in sites]
        cathode_pads = [
            transforms.pad_center(self.resistor.pad(names.RESISTOR_OUTER_PIN), site.resistor_center, RESISTOR_ROTATION)
            for site in sites
        ]
        tracks: list[models.TrackSpec] = []
        for net, rail_x, pads in (
            (self._anode_net(sites[0]), anode_x, anode_pads),
            (self._cathode_net(sites[0]), cathode_x, cathode_pads),
        ):
            tracks += [
                _track(net, models.Layer.FRONT_COPPER, pad.x, pad.y, rail_x, pad.y, constants.RAIL_WIDTH) for pad in pads
            ]
            low = min(pad.y for pad in pads)
            high = max(pad.y for pad in pads)
            tracks.append(_track(net, models.Layer.FRONT_COPPER, rail_x, low, rail_x, high, constants.RAIL_WIDTH))
        return tracks

    def _link_track(self, site: base_models.LedSite) -> models.TrackSpec:
        led_pad = transforms.pad_center(self.led.pad(_CATHODE_PAD), site.led_center, LED_ROTATION)
        resistor_pad = transforms.pad_center(
            self.resistor.pad(names.RESISTOR_INNER_PIN), site.resistor_center, RESISTOR_ROTATION
        )
        net = self.netlist.net_of(names.led_reference(site.slot_index, site.led_index), _CATHODE_PAD)
        return _track(net, models.Layer.FRONT_COPPER, led_pad.x, led_pad.y, resistor_pad.x, resistor_pad.y, constants.RAIL_WIDTH)


def _track(net: str, layer: models.Layer, x_start: float, y_start: float, x_end: float, y_end: float, width: float) -> models.TrackSpec:
    return models.TrackSpec(
        net=net,
        layer=layer,
        start=base_models.BoardPoint(x=x_start, y=y_start),
        end=base_models.BoardPoint(x=x_end, y=y_end),
        width=width,
    )


def _lanes(vias: list[models.ViaSpec]) -> list[models.TrackSpec]:
    """The back-layer lanes: an L lane runs from its back-end pad to its last via; a P lane runs from its back-end
    pad straight along its own y and takes one 45 degree step into the front-end pad, which is one pad pitch away."""
    back_x = board_layout.edge_pad_x_span(base_models.PadEdge.BACK).center
    front_x = board_layout.edge_pad_x_span(base_models.PadEdge.FRONT).center
    front_pad_y = {pad.net: pad.y for pad in parts.edge_pads_of(base_models.PadEdge.FRONT)}
    lanes: list[models.TrackSpec] = []
    for net, y_position in zip(constants.BACK_END_PAD_NAMES, constants.EDGE_PAD_Y_POSITIONS, strict=True):
        if net.startswith(constants.LINE_NET_PREFIX):
            last_via_x = max(via.position.x for via in vias if via.net == net)
            lanes.append(_track(net, models.Layer.BACK_COPPER, back_x, y_position, last_via_x, y_position, constants.LANE_WIDTH))
            continue
        step_x = parts.pass_step_x(net)
        lanes.append(_track(net, models.Layer.BACK_COPPER, back_x, y_position, step_x, y_position, constants.LANE_WIDTH))
        lanes.append(_track(net, models.Layer.BACK_COPPER, step_x, y_position, front_x, front_pad_y[net], constants.LANE_WIDTH))
    return lanes


def _outline() -> list[models.Shape]:
    half = constants.LED_BOARD_WIDTH / 2
    return shapes.rounded_rectangle(
        0.0,
        -half,
        constants.LED_BOARD_LENGTH,
        half,
        constants.LED_BOARD_CORNER_RADIUS,
        constants.PCB_OUTLINE_WIDTH,
        models.Layer.EDGE_CUTS,
    )
