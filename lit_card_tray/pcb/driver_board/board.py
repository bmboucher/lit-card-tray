"""
Board specification of the driver board: footprints from the placement table, nets from the schematic
netlist, outline, copper pours, silkscreen and the stored routes.

Frame: origin at the lower-left corner (also the drill/place origin), x across, y up, viewed from the front.
"""

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.layout import driver as driver_layout
from lit_card_tray.pcb import marks, models, mounting, shapes
from lit_card_tray.pcb.driver_board import design, placement, rules, silkscreen
from lit_card_tray.pcb.driver_board import models as driver_models

def build_board_spec(
    pcb_path: str,
    library_dir: str,
    netlist: models.Netlist,
    routes: driver_models.StoredRoutes | None,
) -> models.BoardSpec:
    """The complete specification of the driver board; ``routes`` is the stored copper (None for an unrouted board)."""
    return models.BoardSpec(
        pcb_path=pcb_path,
        libraries=[models.LibraryRef(nickname=constants.PCB_LIBRARY_NAME, path=library_dir)],
        origin=base_models.BoardPoint(x=constants.PCB_PAGE_ORIGIN[0], y=constants.PCB_PAGE_ORIGIN[1]),
        drill_origin=base_models.BoardPoint(x=0.0, y=0.0),
        stackup=models.StackupSpec(
            thickness=constants.DRIVER_BOARD_THICKNESS,
            copper_layers=2,
            copper_thickness=constants.PCB_COPPER_THICKNESS,
            mask_color=constants.DRIVER_BOARD_MASK_COLOR,
            silk_color=constants.DRIVER_BOARD_SILK_COLOR,
        ),
        nets=[net.name for net in netlist.nets],
        footprints=footprints(netlist),
        tracks=routes.tracks if routes else [],
        vias=routes.vias if routes else [],
        zones=[*pours(), *mounting.keepout_zones(driver_layout.mount_holes())],
        shapes=[*outline(), marks.logo_shape(silkscreen.MARKS)],
        texts=silkscreen.texts(),
    )


def footprints(netlist: models.Netlist) -> list[models.FootprintInstance]:
    """Every footprint with its pad nets from the netlist, then the four mounting holes."""
    specs = {part.reference: part for part in design.parts()}
    result: list[models.FootprintInstance] = []
    for item in placement.placements():
        part = specs[item.reference]
        component = netlist.component(item.reference)
        back = item.side == base_models.BoardSide.BACK
        result.append(
            models.FootprintInstance(
                reference=item.reference,
                value=component.value,
                lib_id=f"{constants.PCB_LIBRARY_NAME}:{part.footprint}",
                position=base_models.BoardPoint(x=item.x, y=item.y),
                rotation=item.rotation,
                side=item.side,
                symbol_uuid=component.symbol_uuid,
                fields=component.fields,
                pad_nets=_pad_nets(netlist, item.reference),
                reference_layer=models.Layer.BACK_FAB if back else models.Layer.FRONT_FAB,
                exclude_from_bom=not part.assembled,
                exclude_from_pos_files=not part.assembled,
                dnp=part.dnp,
            )
        )
    return result + mounting.instances(driver_layout.mount_holes())


def outline() -> list[models.Shape]:
    """Board outline on Edge.Cuts."""
    return shapes.rounded_rectangle(
        0.0,
        0.0,
        constants.DRIVER_BOARD_WIDTH,
        constants.DRIVER_BOARD_HEIGHT,
        constants.DRIVER_BOARD_CORNER_RADIUS,
        constants.PCB_OUTLINE_WIDTH,
        models.Layer.EDGE_CUTS,
    )


def back_pour_outline() -> list[base_models.BoardPoint]:
    """The rectangle the back pour fills, which is also the router's plane area: clear of the edge strips and of
    the LED link strip at the bottom (the J4 tracks and the wires use that strip on the back)."""
    return _pour_rectangle(constants.DRIVER_LINK_KEEPOUT_HEIGHT)


def front_pour_outline() -> list[base_models.BoardPoint]:
    """The rectangle the front pour fills: that of the back pour, extended down to the minimum copper to edge
    distance. The strip below the link keep-out height holds only the J4 pads and the wire joints there."""
    return _pour_rectangle(constants.MIN_COPPER_TO_EDGE)


def pour_outline(layer: models.Layer) -> list[base_models.BoardPoint]:
    """The outline of the pour of a copper layer, whichever net it carries."""
    return front_pour_outline() if layer == models.Layer.FRONT_COPPER else back_pour_outline()


def pours() -> list[models.ZoneSpec]:
    """A pour on each copper layer, on the net ``rules.POUR_NETS`` gives it."""
    return [
        models.ZoneSpec(
            net=net,
            layers=[layer],
            outline=pour_outline(layer),
            clearance=constants.DRIVER_POUR_CLEARANCE,
            min_width=constants.DRIVER_POUR_MIN_WIDTH,
            connection=models.ZoneConnection.THERMAL,
            thermal_gap=constants.DRIVER_POUR_THERMAL_GAP,
            thermal_spoke_width=constants.DRIVER_POUR_SPOKE_WIDTH,
            name=f"{net} {layer.value}",
        )
        for layer, net in rules.POUR_NETS.items()
    ]


###### PRIVATE ######


def _pour_rectangle(bottom: float) -> list[base_models.BoardPoint]:
    """A pour rectangle inside the edge strips and the top edge clearance, from ``bottom`` up."""
    left = constants.DRIVER_EDGE_KEEPOUT
    right = constants.DRIVER_BOARD_WIDTH - constants.DRIVER_EDGE_KEEPOUT
    top = constants.DRIVER_BOARD_HEIGHT - constants.MIN_COPPER_TO_EDGE
    return [
        base_models.BoardPoint(x=left, y=bottom),
        base_models.BoardPoint(x=right, y=bottom),
        base_models.BoardPoint(x=right, y=top),
        base_models.BoardPoint(x=left, y=top),
    ]


def _pad_nets(netlist: models.Netlist, reference: str) -> list[models.PadNet]:
    pins = sorted({node.pin for net in netlist.nets for node in net.nodes if node.reference == reference})
    return [models.PadNet(pad=pin, net=netlist.net_of(reference, pin)) for pin in pins]
