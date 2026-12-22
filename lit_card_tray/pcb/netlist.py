"""Export a schematic's netlist through ``kicad-cli`` and read it back as models."""

import pathlib
import xml.etree.ElementTree as element_tree

from lit_card_tray.pcb import kicad, models

_XML_FORMAT: str = "kicadxml"
_UNCONNECTED_PREFIX: str = "unconnected-("
_STANDARD_FIELDS: frozenset[str] = frozenset({"Reference", "Value", "Footprint", "Datasheet", "Description"})


def export_netlist(schematic_path: pathlib.Path, netlist_path: pathlib.Path) -> models.Netlist:
    """Export the netlist of a schematic as XML and parse it."""
    kicad.run_cli(
        ["sch", "export", "netlist", "--format", _XML_FORMAT, "--output", str(netlist_path), str(schematic_path)]
    )
    return parse_netlist(netlist_path)


def parse_netlist(netlist_path: pathlib.Path) -> models.Netlist:
    """Parse a KiCad XML netlist."""
    root = element_tree.parse(netlist_path).getroot()
    components = [_component(element) for element in root.iterfind("./components/comp")]
    nets = [_net(element) for element in root.iterfind("./nets/net")]
    return models.Netlist(components=components, nets=nets)


###### PRIVATE ######


def _component(element: element_tree.Element) -> models.NetlistComponent:
    fields = [
        models.FieldSpec(name=field.get("name", ""), value=field.text or "")
        for field in element.iterfind("./fields/field")
        if field.get("name", "") not in _STANDARD_FIELDS
    ]
    return models.NetlistComponent(
        reference=element.get("ref", ""),
        value=element.findtext("value", ""),
        footprint=element.findtext("footprint", ""),
        symbol_uuid=element.findtext("tstamps", "").strip(),
        fields=fields,
    )


def _net(element: element_tree.Element) -> models.NetlistNet:
    nodes = [
        models.NetlistNode(reference=node.get("ref", ""), pin=node.get("pin", ""))
        for node in element.iterfind("node")
    ]
    name = element.get("name", "")
    if name.startswith(_UNCONNECTED_PREFIX):
        name = name.replace("/", "{slash}")  # the board file and DRC write a slash in this generated name that way
    return models.NetlistNet(name=name, nodes=nodes)
