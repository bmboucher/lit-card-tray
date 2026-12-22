"""
Board specification of the test jig: footprints from the placement table, nets from the schematic netlist, outline, the
back ground pour, the keep-outs under the Pico antenna and around the screw holes, silkscreen and the stored routes.

Frame: origin at the lower-left corner (also the drill/place origin), x across, y up, viewed from the front.
"""

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.jig import geometry
from lit_card_tray.pcb import models, mounting, shapes
from lit_card_tray.pcb.driver_board import models as driver_models
from lit_card_tray.pcb.test_jig import design, placement, silkscreen

GROUND_NET: str = "GND"
"""The plane net."""


def build_board_spec(
    pcb_path: str,
    library_dir: str,
    netlist: models.Netlist,
    routes: driver_models.StoredRoutes | None,
) -> models.BoardSpec:
    """The complete specification of the jig PCB; ``routes`` is the stored copper (None for an unrouted board)."""
    return models.BoardSpec(
        pcb_path=pcb_path,
        libraries=[models.LibraryRef(nickname=constants.PCB_LIBRARY_NAME, path=library_dir)],
        origin=base_models.BoardPoint(x=constants.PCB_PAGE_ORIGIN[0], y=constants.PCB_PAGE_ORIGIN[1]),
        drill_origin=base_models.BoardPoint(x=0.0, y=0.0),
        stackup=models.StackupSpec(
            thickness=constants.DRIVER_BOARD_THICKNESS,
            copper_layers=2,
            copper_thickness=constants.PCB_COPPER_THICKNESS,
            mask_color=constants.TEST_JIG_MASK_COLOR,
            silk_color=constants.TEST_JIG_SILK_COLOR,
        ),
        nets=[net.name for net in netlist.nets],
        footprints=footprints(netlist),
        tracks=routes.tracks if routes else [],
        vias=routes.vias if routes else [],
        zones=[ground_pour(), antenna_keepout(), *mounting.keepout_zones(geometry.mounting_holes())],
        shapes=[*outline(), *silkscreen.shapes()],
        texts=silkscreen.texts(),
    )


def footprints(netlist: models.Netlist) -> list[models.FootprintInstance]:
    """Every footprint with its pad nets from the netlist, then the six mounting holes."""
    specs = {part.reference: part for part in design.parts()}
    result: list[models.FootprintInstance] = []
    for item in placement.placements():
        part = specs[item.reference]
        component = netlist.component(item.reference)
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
                reference_layer=models.Layer.FRONT_FAB,
                exclude_from_bom=not part.assembled,
                exclude_from_pos_files=part.footprint == design.POGO_FOOTPRINT or not part.assembled,
                dnp=part.dnp,
            )
        )
    return result + mounting.instances(geometry.mounting_holes())


def outline() -> list[models.Shape]:
    """Board outline on Edge.Cuts."""
    return shapes.rounded_rectangle(
        0.0,
        0.0,
        constants.TEST_JIG_BOARD_WIDTH,
        constants.TEST_JIG_BOARD_HEIGHT,
        constants.TEST_JIG_CORNER_RADIUS,
        constants.PCB_OUTLINE_WIDTH,
        models.Layer.EDGE_CUTS,
    )


def pour_outline() -> list[base_models.BoardPoint]:
    """The rectangle the back ground pour fills, which is also the router's plane area."""
    edge = constants.MIN_COPPER_TO_EDGE
    right = constants.TEST_JIG_BOARD_WIDTH - edge
    top = constants.TEST_JIG_BOARD_HEIGHT - edge
    return [
        base_models.BoardPoint(x=edge, y=edge),
        base_models.BoardPoint(x=right, y=edge),
        base_models.BoardPoint(x=right, y=top),
        base_models.BoardPoint(x=edge, y=top),
    ]


def ground_pour() -> models.ZoneSpec:
    """The GND pour on the back copper layer."""
    return models.ZoneSpec(
        net=GROUND_NET,
        layers=[models.Layer.BACK_COPPER],
        outline=pour_outline(),
        clearance=constants.TEST_JIG_POUR_CLEARANCE,
        min_width=constants.TEST_JIG_POUR_MIN_WIDTH,
        connection=models.ZoneConnection.THERMAL,
        thermal_gap=constants.TEST_JIG_POUR_THERMAL_GAP,
        thermal_spoke_width=constants.TEST_JIG_POUR_SPOKE_WIDTH,
        name="GND back",
    )


def antenna_region() -> models.BoundingBox:
    """The region under the Pico antenna that holds no copper on either layer: the last 9 mm of the module, between the
    two rows of pins."""
    lower = constants.TEST_JIG_PICO_LOWER_ROW_Y + constants.TEST_JIG_ANTENNA_KEEPOUT_PAD_MARGIN
    upper = (
        constants.TEST_JIG_PICO_LOWER_ROW_Y
        + constants.TEST_JIG_PICO_ROW_SPACING
        - constants.TEST_JIG_ANTENNA_KEEPOUT_PAD_MARGIN
    )
    return models.BoundingBox(
        min_x=constants.TEST_JIG_BOARD_WIDTH - constants.TEST_JIG_ANTENNA_KEEPOUT_LENGTH,
        min_y=lower,
        max_x=constants.TEST_JIG_BOARD_WIDTH,
        max_y=upper,
    )


def antenna_keepout() -> models.ZoneSpec:
    """Keep-out zone of the antenna region: no tracks, vias or pour on any copper layer."""
    region = antenna_region()
    return models.ZoneSpec(
        layers=[models.Layer.FRONT_COPPER, models.Layer.BACK_COPPER],
        outline=[
            base_models.BoardPoint(x=region.min_x, y=region.min_y),
            base_models.BoardPoint(x=region.max_x, y=region.min_y),
            base_models.BoardPoint(x=region.max_x, y=region.max_y),
            base_models.BoardPoint(x=region.min_x, y=region.max_y),
        ],
        clearance=0.0,
        min_width=0.0,
        name="Pico antenna keep-out",
        keepout=models.KeepoutSpec(no_tracks=True, no_vias=True, no_pour=True, no_pads=False),
    )


###### PRIVATE ######


def _pad_nets(netlist: models.Netlist, reference: str) -> list[models.PadNet]:
    pins = sorted({node.pin for net in netlist.nets for node in net.nodes if node.reference == reference})
    return [models.PadNet(pad=pin, net=netlist.net_of(reference, pin)) for pin in pins]
