"""
KiCad worker: runs under KiCad's bundled Python and is the only code that touches ``pcbnew``.

Usage: ``python worker.py request.json``. The request is the JSON form of one
of the ``WorkerRequest`` models in ``lit_card_tray.pcb.models``; the answer is
written as JSON to the request's ``output_path``. This file deliberately
uses only the standard library and ``pcbnew`` and never imports the
``lit_card_tray`` package, because KiCad's interpreter has neither pydantic nor
the project on its path. It is excluded from pyright (see pyproject.toml)
because ``pcbnew`` has no type stubs.

Frames: requests use the board frame (y up, counter-clockwise rotation
positive). The page position of a board point (x, y) is (origin_x + x,
origin_y - y). Footprint-local coordinates are y up as well.
"""

import json
import re
import sys
import typing
import uuid

import pcbnew

UUID_NAMESPACE = uuid.UUID("5d0c1a4e-7a52-4e6c-9a53-0d0a1e5e0b01")
LAYER_IDS = {
    "F.Cu": pcbnew.F_Cu,
    "B.Cu": pcbnew.B_Cu,
    "F.Mask": pcbnew.F_Mask,
    "B.Mask": pcbnew.B_Mask,
    "F.Paste": pcbnew.F_Paste,
    "B.Paste": pcbnew.B_Paste,
    "F.SilkS": pcbnew.F_SilkS,
    "B.SilkS": pcbnew.B_SilkS,
    "F.Fab": pcbnew.F_Fab,
    "B.Fab": pcbnew.B_Fab,
    "F.CrtYd": pcbnew.F_CrtYd,
    "B.CrtYd": pcbnew.B_CrtYd,
    "Edge.Cuts": pcbnew.Edge_Cuts,
    "Dwgs.User": pcbnew.Dwgs_User,
    "Cmts.User": pcbnew.Cmts_User,
}
LAYER_NAMES = {layer_id: name for name, layer_id in LAYER_IDS.items()}
PAD_SHAPES = {
    "rect": pcbnew.PAD_SHAPE_RECT,
    "roundrect": pcbnew.PAD_SHAPE_ROUNDRECT,
    "circle": pcbnew.PAD_SHAPE_CIRCLE,
    "oval": pcbnew.PAD_SHAPE_OVAL,
}
PAD_KINDS = {
    "smd": pcbnew.PAD_ATTRIB_SMD,
    "through_hole": pcbnew.PAD_ATTRIB_PTH,
    "non_plated_hole": pcbnew.PAD_ATTRIB_NPTH,
}
PAD_SHAPE_NAMES = {shape: name for name, shape in PAD_SHAPES.items()}
PAD_KIND_NAMES = {kind: name for name, kind in PAD_KINDS.items()}
HORIZONTAL = {
    "left": pcbnew.GR_TEXT_H_ALIGN_LEFT,
    "center": pcbnew.GR_TEXT_H_ALIGN_CENTER,
    "right": pcbnew.GR_TEXT_H_ALIGN_RIGHT,
}
VERTICAL = {
    "top": pcbnew.GR_TEXT_V_ALIGN_TOP,
    "center": pcbnew.GR_TEXT_V_ALIGN_CENTER,
    "bottom": pcbnew.GR_TEXT_V_ALIGN_BOTTOM,
}
FOOTPRINT_ATTRIBUTES = {
    "smd": pcbnew.FP_SMD,
    "through_hole": pcbnew.FP_THROUGH_HOLE,
    "other": 0,
}
ZONE_CONNECTIONS = {
    "thermal": pcbnew.ZONE_CONNECTION_THERMAL,
    "solid": pcbnew.ZONE_CONNECTION_FULL,
    "none": pcbnew.ZONE_CONNECTION_NONE,
}
MASK_THICKNESS_MM = 0.01
COPPER_FINISH = "HAL lead-free"
DIELECTRIC_NAME = "dielectric 1"


###### COMMANDS ######


def main() -> None:
    """Run the command named in the request file given as the first argument."""
    with open(sys.argv[1], encoding="utf-8") as request_file:
        request = json.load(request_file)
    handlers = {
        "describe": describe,
        "write_footprints": write_footprints,
        "build_board": build_board,
        "inspect": inspect,
    }
    answer = handlers[request["command"]](request)
    with open(request["output_path"], "w", encoding="utf-8") as answer_file:
        json.dump(answer, answer_file, indent=2)


def describe(request):
    """Geometry of the requested library footprints."""
    libraries = {entry["nickname"]: entry["path"] for entry in request["libraries"]}
    footprints = []
    for lib_id in request["lib_ids"]:
        footprint = load_footprint(libraries, lib_id)
        footprints.append(
            {
                "lib_id": lib_id,
                "pads": [describe_pad(pad) for pad in footprint.Pads()],
                "courtyard": layer_bounds(footprint, "F.CrtYd"),
                "fabrication": layer_bounds(footprint, "F.Fab"),
                "silkscreen": layer_bounds(footprint, "F.SilkS"),
                "exclude_from_bom": bool(footprint.GetAttributes() & pcbnew.FP_EXCLUDE_FROM_BOM),
                "exclude_from_pos_files": bool(footprint.GetAttributes() & pcbnew.FP_EXCLUDE_FROM_POS_FILES),
                "board_only": bool(footprint.GetAttributes() & pcbnew.FP_BOARD_ONLY),
            }
        )
    return {"footprints": footprints}


def write_footprints(request):
    """Create custom footprints in a ``.pretty`` directory."""
    scratch = pcbnew.BOARD()
    for spec in request["footprints"]:
        footprint = pcbnew.FOOTPRINT(scratch)
        footprint.SetFPID(pcbnew.LIB_ID("", spec["name"]))
        footprint.SetLibDescription(spec["description"])
        footprint.SetKeywords(spec["tags"])
        footprint.SetAttributes(footprint_attributes(spec))
        for pad_spec in spec["pads"]:
            footprint.Add(make_pad(footprint, pad_spec))
        for shape in spec["shapes"]:
            footprint.Add(make_shape(footprint, shape, local_point))
        for text in spec["texts"]:
            footprint.Add(make_text(footprint, text, local_point))
        place_footprint_fields(footprint, spec)
        if spec["model_path"]:
            footprint.Add3DModel(make_model(spec["model_path"]))
        assign_deterministic_uuids(footprint, "library:" + spec["name"])
        pcbnew.FootprintSave(request["library_dir"], footprint)
    return {"items": [spec["name"] for spec in request["footprints"]]}


def build_board(request):
    """Create, populate, fill and save a board from a ``BoardSpec``."""
    spec = request["board"]
    frame = Frame(spec["origin"]["x"], spec["origin"]["y"])
    board = pcbnew.NewBoard(spec["pcb_path"])
    libraries = {entry["nickname"]: entry["path"] for entry in spec["libraries"]}
    configure_board(board, spec, frame)
    nets = {}
    for name in spec["nets"]:
        net = pcbnew.NETINFO_ITEM(board, name)
        board.Add(net)
        nets[name] = net
    for index, instance in enumerate(spec["footprints"]):
        make_instance(board, libraries, instance, nets, frame)
    add_board_items(board, spec, nets, frame)
    if spec["fill_zones"]:
        board.BuildConnectivity()
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    save_with_stackup(board, spec)
    return {"items": [spec["pcb_path"]]}


def inspect(request):
    """Dump a board file in board frame coordinates."""
    board = pcbnew.LoadBoard(request["pcb_path"])
    frame = Frame(request["origin"]["x"], request["origin"]["y"])
    aux = board.GetDesignSettings().GetAuxOrigin()
    return {
        "thickness": pcbnew.ToMM(board.GetDesignSettings().GetBoardThickness()),
        "drill_origin": frame.from_page(aux),
        "outline": outline_bounds(board, frame),
        "footprints": [dump_footprint(footprint, frame) for footprint in board.GetFootprints()],
        "tracks": [dump_track(track, frame) for track in board.GetTracks() if track.GetClass() == "PCB_TRACK"],
        "vias": [dump_via(via, frame) for via in board.GetTracks() if via.GetClass() == "PCB_VIA"],
        "zones": [dump_zone(zone, frame) for zone in board.Zones()],
        "texts": [dump_text(item, frame) for item in board.GetDrawings() if item.GetClass() == "PCB_TEXT"],
        "shapes": [dump_shape(item, frame) for item in board.GetDrawings() if item.GetClass() == "PCB_SHAPE"],
    }


###### PRIVATE ######

#### Coordinates and primitives ####


class Frame:
    """Maps board frame coordinates (y up) to KiCad page coordinates (y down)."""

    def __init__(self, origin_x, origin_y):
        self.origin_x = origin_x
        self.origin_y = origin_y

    def to_page(self, point):
        """Page vector of a board frame point given as a dict with x and y."""
        return pcbnew.VECTOR2I(
            pcbnew.FromMM(self.origin_x + point["x"]), pcbnew.FromMM(self.origin_y - point["y"])
        )

    def from_page(self, vector):
        """Board frame point (dict with x and y, in millimetres) of a page vector."""
        return {
            "x": round(pcbnew.ToMM(vector.x) - self.origin_x, 6),
            "y": round(self.origin_y - pcbnew.ToMM(vector.y), 6),
        }


def local_point(point):
    """Footprint-local vector of a y-up point."""
    return pcbnew.VECTOR2I(pcbnew.FromMM(point["x"]), pcbnew.FromMM(-point["y"]))


def local_dict(vector):
    """Footprint-local y-up point (dict) of a vector."""
    return {"x": round(pcbnew.ToMM(vector.x), 6), "y": round(-pcbnew.ToMM(vector.y), 6)}


def size_vector(size):
    """Vector holding a width and height."""
    return pcbnew.VECTOR2I(pcbnew.FromMM(size["x"]), pcbnew.FromMM(size["y"]))


def layer_set(names):
    """Layer set of the named layers; ``*.Cu`` and ``*.Mask`` select both sides."""
    result = pcbnew.LSET()
    for name in names:
        if name == "*.Cu":
            result.AddLayer(pcbnew.F_Cu)
            result.AddLayer(pcbnew.B_Cu)
        elif name == "*.Mask":
            result.AddLayer(pcbnew.F_Mask)
            result.AddLayer(pcbnew.B_Mask)
        else:
            result.AddLayer(LAYER_IDS[name])
    return result


def deterministic_uuid(seed):
    """KIID derived from a stable seed string."""
    return pcbnew.KIID(str(uuid.uuid5(UUID_NAMESPACE, seed)))


def make_shape(parent, shape, convert):
    """A PCB_SHAPE for one shape request; ``convert`` maps request points to vectors."""
    item = pcbnew.PCB_SHAPE(parent)
    kind = shape["kind"]
    if kind == "line":
        item.SetShape(pcbnew.SHAPE_T_SEGMENT)
        item.SetStart(convert(shape["start"]))
        item.SetEnd(convert(shape["end"]))
    elif kind == "arc":
        item.SetShape(pcbnew.SHAPE_T_ARC)
        item.SetArcGeometry(convert(shape["start"]), convert(shape["mid"]), convert(shape["end"]))
    elif kind == "circle":
        item.SetShape(pcbnew.SHAPE_T_CIRCLE)
        center = convert(shape["center"])
        item.SetCenter(center)
        item.SetEnd(pcbnew.VECTOR2I(center.x + pcbnew.FromMM(shape["radius"]), center.y))
        item.SetFilled(shape["filled"])
    elif kind == "rect":
        item.SetShape(pcbnew.SHAPE_T_RECT)
        item.SetStart(convert(shape["corner_a"]))
        item.SetEnd(convert(shape["corner_b"]))
        item.SetFilled(shape["filled"])
    else:
        item.SetShape(pcbnew.SHAPE_T_POLY)
        item.SetPolyPoints([convert(point) for point in shape["points"]])
        item.SetFilled(shape["filled"])
    item.SetLayer(LAYER_IDS[shape["layer"]])
    item.SetWidth(pcbnew.FromMM(shape["width"]))
    return item


def make_text(parent, text, convert):
    """A PCB_TEXT for one text request."""
    item = pcbnew.PCB_TEXT(parent)
    item.SetText(text["text"])
    item.SetLayer(LAYER_IDS[text["layer"]])
    item.SetPosition(convert(text["position"]))
    configure_text(item, text)
    return item


def configure_text(item, text):
    """Apply size, thickness, rotation, justification and mirroring to a text item."""
    height = pcbnew.FromMM(text["height"])
    item.SetTextSize(pcbnew.VECTOR2I(height, height))
    item.SetTextThickness(pcbnew.FromMM(text["thickness"]))
    item.SetTextAngleDegrees(text["rotation"])
    item.SetHorizJustify(HORIZONTAL[text["horizontal"]])
    item.SetVertJustify(VERTICAL[text["vertical"]])
    item.SetMirrored(text["mirrored"])
    item.SetKeepUpright(False)


def make_model(path):
    """A 3D model reference at the identity transform."""
    model = pcbnew.FP_3DMODEL()
    model.m_Filename = path
    return model


#### Custom footprints ####


def footprint_attributes(spec):
    """Attribute bit mask of a custom footprint."""
    flags = FOOTPRINT_ATTRIBUTES[spec["kind"]]
    if spec["exclude_from_bom"]:
        flags |= pcbnew.FP_EXCLUDE_FROM_BOM
    if spec["exclude_from_pos_files"]:
        flags |= pcbnew.FP_EXCLUDE_FROM_POS_FILES
    if spec["board_only"]:
        flags |= pcbnew.FP_BOARD_ONLY
    return flags


def make_pad(footprint, spec):
    """A pad of a custom footprint."""
    pad = pcbnew.PAD(footprint)
    pad.SetNumber(spec["name"])
    pad.SetAttribute(PAD_KINDS[spec["kind"]])
    pad.SetShape(PAD_SHAPES[spec["shape"]])
    pad.SetPosition(local_point(spec["position"]))
    pad.SetSize(size_vector(spec["size"]))
    pad.SetLayerSet(layer_set(spec["layers"]))
    pad.SetOrientationDegrees(spec["rotation"])
    if spec["shape"] == "roundrect":
        pad.SetRoundRectRadiusRatio(spec["corner_ratio"])
    if spec["drill"] is not None:
        diameter = pcbnew.FromMM(spec["drill"])
        pad.SetDrillSize(pcbnew.VECTOR2I(diameter, diameter))
    return pad


def place_footprint_fields(footprint, spec):
    """Position and style the Reference and Value fields of a custom footprint."""
    height = pcbnew.FromMM(spec["text_height"])
    for field, position, layer in (
        (footprint.Reference(), spec["reference_position"], spec["reference_layer"]),
        (footprint.Value(), spec["value_position"], spec["value_layer"]),
    ):
        field.SetPosition(local_point(position))
        field.SetLayer(LAYER_IDS[layer])
        field.SetTextSize(pcbnew.VECTOR2I(height, height))
        field.SetTextThickness(pcbnew.FromMM(spec["text_thickness"]))
    footprint.Reference().SetText("REF**")
    footprint.Value().SetText(spec["name"])


def assign_deterministic_uuids(footprint, seed):
    """Give the footprint and everything inside it stable UUIDs derived from ``seed``."""
    footprint.SetUuid(deterministic_uuid(seed))
    for index, pad in enumerate(footprint.Pads()):
        pad.SetUuid(deterministic_uuid(f"{seed}:pad:{pad.GetNumber()}:{index}"))
    for index, item in enumerate(footprint.GraphicalItems()):
        item.SetUuid(deterministic_uuid(f"{seed}:graphic:{index}"))
    for index, field in enumerate(footprint.GetFields()):
        field.SetUuid(deterministic_uuid(f"{seed}:field:{index}"))


#### Board construction ####


def load_footprint(libraries, lib_id):
    """Load ``nickname:name`` from the library directories."""
    nickname, name = lib_id.split(":", 1)
    footprint = pcbnew.FootprintLoad(libraries[nickname], name)
    if footprint is None:
        raise RuntimeError(f"footprint {lib_id} not found in {libraries[nickname]}")
    footprint.SetFPID(pcbnew.LIB_ID(nickname, name))
    return footprint


def configure_board(board, spec, frame):
    """Layer count, thickness, drill origin, page size and global flags."""
    settings = board.GetDesignSettings()
    settings.SetCopperLayerCount(spec["stackup"]["copper_layers"])
    settings.SetBoardThickness(pcbnew.FromMM(spec["stackup"]["thickness"]))
    settings.SetAuxOrigin(frame.to_page(spec["drill_origin"]))
    settings.m_TentViasFront = True
    settings.m_TentViasBack = True


def make_instance(board, libraries, instance, nets, frame):
    """Place one footprint on the board with its nets, fields and deterministic UUIDs."""
    footprint = load_footprint(libraries, instance["lib_id"])
    footprint.SetPosition(frame.to_page(instance["position"]))
    board.Add(footprint)  # flipping a footprint that is not on a board crashes KiCad
    if instance["side"] == "back":
        footprint.Flip(footprint.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    footprint.SetOrientationDegrees(instance["rotation"])
    footprint.SetReference(instance["reference"])
    footprint.SetValue(instance["value"])
    configure_instance_text(footprint, instance)
    configure_instance_attributes(footprint, instance)
    for field in instance["fields"]:
        add_field(footprint, field["name"], field["value"])
    for pad_net in instance["pad_nets"]:
        matching = [pad for pad in footprint.Pads() if pad.GetNumber() == pad_net["pad"]]
        if not matching:
            raise RuntimeError(f"{instance['reference']} has no pad {pad_net['pad']}")
        for pad in matching:
            pad.SetNet(nets[pad_net["net"]])
    if instance["symbol_uuid"]:
        footprint.SetPath(pcbnew.KIID_PATH("/" + instance["symbol_uuid"]))
    assign_deterministic_uuids(footprint, "footprint:" + instance["reference"])
    return footprint


def configure_instance_text(footprint, instance):
    """Move the reference to its layer and hide reference or value as requested."""
    reference = footprint.Reference()
    reference.SetLayer(LAYER_IDS[instance["reference_layer"]])
    reference.SetVisible(instance["reference_visible"])
    footprint.Value().SetVisible(instance["value_visible"])


def configure_instance_attributes(footprint, instance):
    """Apply per-instance overrides of the BOM, position-file and board-only flags."""
    flags = footprint.GetAttributes()
    for key, bit in (
        ("exclude_from_bom", pcbnew.FP_EXCLUDE_FROM_BOM),
        ("exclude_from_pos_files", pcbnew.FP_EXCLUDE_FROM_POS_FILES),
        ("board_only", pcbnew.FP_BOARD_ONLY),
        ("dnp", pcbnew.FP_DNP),
    ):
        if instance[key] is True:
            flags |= bit
        elif instance[key] is False:
            flags &= ~bit
    footprint.SetAttributes(flags)


def add_field(footprint, name, value):
    """Add a hidden text property to a footprint."""
    field = pcbnew.PCB_FIELD(footprint, footprint.GetNextFieldOrdinal(), name)
    field.SetText(value)
    field.SetVisible(False)
    field.SetLayer(pcbnew.F_Fab)
    footprint.Add(field)


def add_board_items(board, spec, nets, frame):
    """Tracks, vias, zones, shapes and texts."""
    for index, track in enumerate(spec["tracks"]):
        item = pcbnew.PCB_TRACK(board)
        item.SetStart(frame.to_page(track["start"]))
        item.SetEnd(frame.to_page(track["end"]))
        item.SetWidth(pcbnew.FromMM(track["width"]))
        item.SetLayer(LAYER_IDS[track["layer"]])
        item.SetNet(nets[track["net"]])
        item.SetUuid(deterministic_uuid(f"track:{index}"))
        board.Add(item)
    for index, via in enumerate(spec["vias"]):
        board.Add(make_via(board, via, nets, frame, index))
    for index, zone in enumerate(spec["zones"]):
        board.Add(make_zone(board, zone, nets, frame, index))
    for index, shape in enumerate(spec["shapes"]):
        item = make_shape(board, shape, frame.to_page)
        item.SetUuid(deterministic_uuid(f"shape:{index}"))
        board.Add(item)
    for index, text in enumerate(spec["texts"]):
        item = make_text(board, text, frame.to_page)
        item.SetUuid(deterministic_uuid(f"text:{index}"))
        board.Add(item)


def make_via(board, via, nets, frame, index):
    """A through via, tented on both sides if requested."""
    item = pcbnew.PCB_VIA(board)
    item.SetPosition(frame.to_page(via["position"]))
    item.SetWidth(pcbnew.FromMM(via["diameter"]))
    item.SetDrill(pcbnew.FromMM(via["drill"]))
    item.SetViaType(pcbnew.VIATYPE_THROUGH)
    item.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    item.SetNet(nets[via["net"]])
    mode = pcbnew.TENTING_MODE_TENTED if via["tented"] else pcbnew.TENTING_MODE_NOT_TENTED
    item.SetFrontTentingMode(mode)
    item.SetBackTentingMode(mode)
    item.SetUuid(deterministic_uuid(f"via:{index}"))
    return item


def make_zone(board, zone, nets, frame, index):
    """A copper pour or keep-out zone."""
    item = pcbnew.ZONE(board)
    item.SetLayerSet(layer_set(zone["layers"]))
    outline = pcbnew.VECTOR_VECTOR2I([frame.to_page(point) for point in zone["outline"]])
    item.AddPolygon(outline)
    item.SetZoneName(zone["name"])
    item.SetAssignedPriority(zone["priority"])
    if zone["keepout"] is not None:
        configure_keepout(item, zone["keepout"])
    else:
        item.SetNet(nets[zone["net"]])
        item.SetLocalClearance(pcbnew.FromMM(zone["clearance"]))
        item.SetMinThickness(pcbnew.FromMM(zone["min_width"]))
        item.SetPadConnection(ZONE_CONNECTIONS[zone["connection"]])
        item.SetThermalReliefGap(pcbnew.FromMM(zone["thermal_gap"]))
        item.SetThermalReliefSpokeWidth(pcbnew.FromMM(zone["thermal_spoke_width"]))
    item.SetUuid(deterministic_uuid(f"zone:{index}"))
    return item


def configure_keepout(item, keepout):
    """Turn a zone into a rule area with the requested restrictions."""
    item.SetIsRuleArea(True)
    item.SetDoNotAllowTracks(keepout["no_tracks"])
    item.SetDoNotAllowVias(keepout["no_vias"])
    item.SetDoNotAllowZoneFills(keepout["no_pour"])
    item.SetDoNotAllowPads(keepout["no_pads"])
    item.SetDoNotAllowFootprints(keepout["no_footprints"])


def save_with_stackup(board, spec):
    """Save, inject the stack-up block (not scriptable through pcbnew), reload and save again."""
    path = spec["pcb_path"]
    pcbnew.SaveBoard(path, board)
    with open(path, encoding="utf-8") as board_file:
        text = board_file.read()
    text = replace_stackup(text, spec["stackup"])
    with open(path, "w", encoding="utf-8", newline="\n") as board_file:
        board_file.write(text)
    reloaded = pcbnew.LoadBoard(path)
    pcbnew.SaveBoard(path, reloaded)


def replace_stackup(text, stackup):
    """Insert or replace the ``(stackup ...)`` block inside ``(setup ...)``."""
    block = stackup_block(stackup)
    existing = re.search(r"\n\t\t\(stackup\n.*?\n\t\t\)\n", text, flags=re.DOTALL)
    if existing:
        return text[: existing.start()] + "\n" + block + text[existing.end() :]
    marker = "\t(setup\n"
    index = text.index(marker) + len(marker)
    return text[:index] + block + text[index:]


def stackup_block(stackup):
    """The stack-up text for a two-layer board; other counts are not generated yet."""
    if stackup["copper_layers"] != 2:
        raise NotImplementedError("the worker only writes two-layer stack-ups")
    copper = stackup["copper_thickness"]
    core = round(stackup["thickness"] - 2 * copper, 6)
    silk = stackup["silk_color"]
    mask = stackup["mask_color"]
    rows = [
        f'(layer "F.SilkS" (type "Top Silk Screen") (color "{silk}"))',
        '(layer "F.Paste" (type "Top Solder Paste"))',
        f'(layer "F.Mask" (type "Top Solder Mask") (color "{mask}") (thickness {MASK_THICKNESS_MM}))',
        f'(layer "F.Cu" (type "copper") (thickness {copper}))',
        f'(layer "{DIELECTRIC_NAME}" (type "core") (thickness {core}) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))',
        f'(layer "B.Cu" (type "copper") (thickness {copper}))',
        f'(layer "B.Mask" (type "Bottom Solder Mask") (color "{mask}") (thickness {MASK_THICKNESS_MM}))',
        '(layer "B.Paste" (type "Bottom Solder Paste"))',
        f'(layer "B.SilkS" (type "Bottom Silk Screen") (color "{silk}"))',
        f'(copper_finish "{COPPER_FINISH}")',
        "(dielectric_constraints no)",
    ]
    return "\t\t(stackup\n" + "".join(f"\t\t\t{row}\n" for row in rows) + "\t\t)\n"


#### Inspection ####


def describe_pad(pad):
    """Local geometry of one pad of an unplaced footprint; a custom shaped pad is described by its bounding rectangle."""
    drill = pad.GetDrillSize()
    custom = pad.GetShape(0) not in PAD_SHAPE_NAMES
    box = pad.GetBoundingBox()
    return {
        "name": pad.GetNumber(),
        "kind": PAD_KIND_NAMES.get(pad.GetAttribute(), "smd"),
        "shape": PAD_SHAPE_NAMES.get(pad.GetShape(0), "rect"),
        "position": local_dict(box.GetCenter() if custom else pad.GetPosition()),
        "size": (
            {"x": pcbnew.ToMM(box.GetWidth()), "y": pcbnew.ToMM(box.GetHeight())}
            if custom
            else {"x": pcbnew.ToMM(pad.GetSize(0).x), "y": pcbnew.ToMM(pad.GetSize(0).y)}
        ),
        "rotation": 0.0 if custom else pad.GetOrientationDegrees(),
        "layers": [LAYER_NAMES[layer] for layer in pad.GetLayerSet().Seq() if layer in LAYER_NAMES],
        "drill": pcbnew.ToMM(drill.x) if drill.x > 0 else None,
    }


def layer_bounds(footprint, layer_name):
    """Local y-up bounding box of the graphic shapes of a footprint on one layer, or None."""
    boxes = [
        item.GetBoundingBox()
        for item in footprint.GraphicalItems()
        if item.GetLayer() == LAYER_IDS[layer_name] and item.GetClass() == "PCB_SHAPE"
    ]
    if not boxes:
        return None
    return {
        "min_x": pcbnew.ToMM(min(box.GetLeft() for box in boxes)),
        "min_y": -pcbnew.ToMM(max(box.GetBottom() for box in boxes)),
        "max_x": pcbnew.ToMM(max(box.GetRight() for box in boxes)),
        "max_y": -pcbnew.ToMM(min(box.GetTop() for box in boxes)),
    }


def bounds_dict(frame, box):
    """Board frame bounding box (dict) of a page-frame box."""
    low = frame.from_page(pcbnew.VECTOR2I(box.GetLeft(), box.GetBottom()))
    high = frame.from_page(pcbnew.VECTOR2I(box.GetRight(), box.GetTop()))
    return {"min_x": low["x"], "min_y": low["y"], "max_x": high["x"], "max_y": high["y"]}


def outline_bounds(board, frame):
    """Bounding box of everything on Edge.Cuts, or None."""
    boxes = [item.GetBoundingBox() for item in board.GetDrawings() if item.GetLayer() == pcbnew.Edge_Cuts]
    if not boxes:
        return None
    merged = boxes[0]
    for box in boxes[1:]:
        merged.Merge(box)
    return bounds_dict(frame, merged)


def footprint_layer_bounds(footprint, layer_name, frame):
    """Board frame bounding box of a placed footprint's shapes on one layer, or None."""
    boxes = [
        item.GetBoundingBox()
        for item in footprint.GraphicalItems()
        if item.GetLayer() == LAYER_IDS[layer_name] and item.GetClass() == "PCB_SHAPE"
    ]
    if not boxes:
        return None
    merged = boxes[0]
    for box in boxes[1:]:
        merged.Merge(box)
    return bounds_dict(frame, merged)


def dump_footprint(footprint, frame):
    """A placed footprint in board frame coordinates."""
    flipped = footprint.IsFlipped()
    side_prefix = "B" if flipped else "F"
    return {
        "reference": footprint.GetReference(),
        "value": footprint.GetValue(),
        "lib_id": footprint.GetFPID().GetUniStringLibId(),
        "position": frame.from_page(footprint.GetPosition()),
        "rotation": footprint.GetOrientationDegrees(),
        "side": "back" if flipped else "front",
        "path": footprint.GetPath().AsString(),
        "fields": [
            {"name": field.GetName(), "value": field.GetText()}
            for field in footprint.GetFields()
            if field.GetName() not in ("Reference", "Value")
        ],
        "pads": [dump_pad(pad, frame) for pad in footprint.Pads()],
        "fabrication": footprint_layer_bounds(footprint, f"{side_prefix}.Fab", frame),
        "courtyard": footprint_layer_bounds(footprint, f"{side_prefix}.CrtYd", frame),
        "silkscreen": footprint_layer_bounds(footprint, f"{side_prefix}.SilkS", frame),
        "reference_layer": LAYER_NAMES[footprint.Reference().GetLayer()],
        "value_layer": LAYER_NAMES[footprint.Value().GetLayer()],
        "board_only": bool(footprint.GetAttributes() & pcbnew.FP_BOARD_ONLY),
        "exclude_from_bom": bool(footprint.GetAttributes() & pcbnew.FP_EXCLUDE_FROM_BOM),
        "exclude_from_pos_files": bool(footprint.GetAttributes() & pcbnew.FP_EXCLUDE_FROM_POS_FILES),
        "dnp": bool(footprint.GetAttributes() & pcbnew.FP_DNP),
    }


def dump_pad(pad, frame):
    """A placed pad: net, absolute centre, size after rotation, layers, kind, shape and drill diameter (None without a hole)."""
    size = pad.GetBoundingBox()
    drill = pad.GetDrillSize()
    return {
        "name": pad.GetNumber(),
        "net": pad.GetNetname(),
        "position": frame.from_page(pad.GetPosition()),
        "size": {"x": pcbnew.ToMM(size.GetWidth()), "y": pcbnew.ToMM(size.GetHeight())},
        "layers": [LAYER_NAMES[layer] for layer in pad.GetLayerSet().Seq() if layer in LAYER_NAMES],
        "kind": PAD_KIND_NAMES.get(pad.GetAttribute(), "smd"),
        "shape": PAD_SHAPE_NAMES.get(pad.GetShape(0), "rect"),
        "drill": pcbnew.ToMM(drill.x) if drill.x > 0 else None,
    }


def dump_track(track, frame):
    """A track in board frame coordinates."""
    return {
        "net": track.GetNetname(),
        "layer": LAYER_NAMES[track.GetLayer()],
        "start": frame.from_page(track.GetStart()),
        "end": frame.from_page(track.GetEnd()),
        "width": pcbnew.ToMM(track.GetWidth()),
    }


def dump_via(via, frame):
    """A via in board frame coordinates."""
    return {
        "net": via.GetNetname(),
        "position": frame.from_page(via.GetPosition()),
        "drill": pcbnew.ToMM(via.GetDrillValue()),
        "diameter": pcbnew.ToMM(via.GetWidth(pcbnew.F_Cu)),
        "front_tented": via.GetFrontTentingMode() != pcbnew.TENTING_MODE_NOT_TENTED,
        "back_tented": via.GetBackTentingMode() != pcbnew.TENTING_MODE_NOT_TENTED,
    }


def dump_zone(zone, frame):
    """A zone in board frame coordinates: bounds, keep-out flags and, for a pour, its filled polygons."""
    is_keepout = zone.GetIsRuleArea()
    return {
        "net": zone.GetNetname(),
        "layers": [LAYER_NAMES[layer] for layer in zone.GetLayerSet().Seq() if layer in LAYER_NAMES],
        "bounds": bounds_dict(frame, zone.GetBoundingBox()),
        "filled": zone.IsFilled(),
        "is_keepout": is_keepout,
        "no_tracks": bool(is_keepout and zone.GetDoNotAllowTracks()),
        "no_vias": bool(is_keepout and zone.GetDoNotAllowVias()),
        "no_pour": bool(is_keepout and zone.GetDoNotAllowZoneFills()),
        "fill": [] if is_keepout else dump_fill(zone, frame),
    }


def dump_fill(zone: typing.Any, frame: Frame) -> list[dict[str, typing.Any]]:
    """The filled polygons of a pour, each with its layer: the outer ring and the rings of the holes."""
    polygons = []
    for layer in zone.GetLayerSet().Seq():
        filled = zone.GetFilledPolysList(layer)
        for index in range(filled.OutlineCount()):
            polygons.append(
                {
                    "layer": LAYER_NAMES[layer],
                    "outline": ring_points(filled.Outline(index), frame),
                    "holes": [ring_points(filled.Hole(index, hole), frame) for hole in range(filled.HoleCount(index))],
                }
            )
    return polygons


def ring_points(ring: typing.Any, frame: Frame) -> list[dict[str, float]]:
    """Board frame points of a closed polygon ring."""
    return [frame.from_page(ring.CPoint(point)) for point in range(ring.PointCount())]


def dump_text(item, frame):
    """A board-level text with its rendered bounding box."""
    return {
        "text": item.GetText(),
        "layer": LAYER_NAMES[item.GetLayer()],
        "bounds": bounds_dict(frame, item.GetBoundingBox()),
        "height": pcbnew.ToMM(item.GetTextHeight()),
        "thickness": pcbnew.ToMM(item.GetTextThickness()),
        "mirrored": item.IsMirrored(),
    }


def dump_shape(item, frame):
    """A board-level graphic with its bounding box."""
    return {
        "layer": LAYER_NAMES[item.GetLayer()],
        "bounds": bounds_dict(frame, item.GetBoundingBox()),
        "width": pcbnew.ToMM(item.GetWidth()),
    }


if __name__ == "__main__":
    main()
