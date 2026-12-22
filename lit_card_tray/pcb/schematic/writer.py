"""
Writes a KiCad 10 schematic file from a ``SchematicSpec``.

KiCad has no schematic scripting API, so the file is written directly as an
S-expression and then passed through ``kicad-cli sch upgrade --force`` so that
the delivered file is formatted by KiCad itself. All UUIDs are derived from
stable names, so the same spec always gives the same bytes.
"""

import pathlib
import uuid

from lit_card_tray import constants
from lit_card_tray import models as base_models
from lit_card_tray.pcb import kicad, library, sexpr
from lit_card_tray.pcb.schematic import models, symbols

SCHEMATIC_FORMAT_VERSION: str = "20260306"
"""File format version KiCad 10.0 writes (it is rewritten by the upgrade step anyway)."""

GENERATOR_NAME: str = "lit_card_tray"
"""Generator name recorded in the file before KiCad's upgrade step replaces it."""

_NAMESPACE: uuid.UUID = uuid.UUID("0b6d51c8-3f2e-4c7e-8a1d-6f1c7a9e2b10")
_HALF_TURN: int = 180
_FULL_TURN: int = 360
_TEXT_SIZE: float = 1.27
_NOTE_TEXT_SIZE: float = 1.27


def root_uuid(project_name: str) -> str:
    """UUID of the root sheet of a project."""
    return stable_uuid(f"{project_name}:root")


def stable_uuid(seed: str) -> str:
    """A UUID derived from a seed string."""
    return str(uuid.uuid5(_NAMESPACE, seed))


def symbol_uuid(project_name: str, reference: str) -> str:
    """UUID of the symbol with the given reference designator."""
    return stable_uuid(f"{project_name}:symbol:{reference}")


def write_schematic(spec: models.SchematicSpec, library_root: pathlib.Path, path: pathlib.Path) -> None:
    """Write the schematic and let KiCad reformat it."""
    path.write_text(_schematic_text(spec, library_root), encoding="utf-8", newline="\n")
    kicad.run_cli(["sch", "upgrade", "--force", str(path)])


###### PRIVATE ######

#### Whole file ####


def _schematic_text(spec: models.SchematicSpec, library_root: pathlib.Path) -> str:
    parts = [
        f"(kicad_sch (version {SCHEMATIC_FORMAT_VERSION}) (generator {sexpr.quote(GENERATOR_NAME)})",
        f"(uuid {sexpr.quote(root_uuid(spec.project_name))}) (paper {sexpr.quote(spec.paper)})",
        _title_block(spec.title_block),
        _lib_symbols(spec, library_root),
    ]
    pins_by_symbol = {
        name: symbols.pins(library.library_symbol_text(library_root, name))
        for name in {symbol.library_symbol for symbol in spec.symbols}
    }
    parts += [_symbol(spec, symbol, pins_by_symbol[symbol.library_symbol]) for symbol in spec.symbols]
    parts += [_wire(spec, index, wire) for index, wire in enumerate(spec.wires)]
    parts += [_junction(spec, index, point) for index, point in enumerate(spec.junctions)]
    parts += [_label(spec, index, label) for index, label in enumerate(spec.labels)]
    parts += [_no_connect(spec, index, flag) for index, flag in enumerate(spec.no_connects)]
    parts += [_note(spec, index, note) for index, note in enumerate(spec.notes)]
    parts.append('(sheet_instances (path "/" (page "1")))')
    parts.append("(embedded_fonts no)")
    return "\n".join(parts) + "\n)\n"


def _title_block(block: models.TitleBlock) -> str:
    comments = "".join(f" (comment {index + 1} {sexpr.quote(text)})" for index, text in enumerate(block.comments))
    return (
        f"(title_block (title {sexpr.quote(block.title)}) (date {sexpr.quote(block.date)})"
        f" (rev {sexpr.quote(block.revision)}) (company {sexpr.quote(block.company)}){comments})"
    )


def _lib_symbols(spec: models.SchematicSpec, library_root: pathlib.Path) -> str:
    names = sorted({symbol.library_symbol for symbol in spec.symbols})
    blocks: list[str] = []
    for name in names:
        text = library.library_symbol_text(library_root, name)
        blocks.append(text.replace(f'(symbol "{name}"', f'(symbol "{constants.PCB_LIBRARY_NAME}:{name}"', 1))
    return "(lib_symbols\n" + "\n".join(blocks) + "\n)"


#### Items ####


def _point(point: base_models.BoardPoint) -> str:
    return f"{point.x:g} {point.y:g}"


def _effects(justify: str = "", size: float = _TEXT_SIZE) -> str:
    justification = f" (justify {justify})" if justify else ""
    return f"(effects (font (size {size:g} {size:g})){justification})"


def _property(
    name: str, value: str, position: base_models.BoardPoint, *, hidden: bool, justify: str = "", angle: int = 0
) -> str:
    hide = "(hide yes) " if hidden else ""
    return (
        f"(property {sexpr.quote(name)} {sexpr.quote(value)} (at {_point(position)} {angle}) "
        f"{hide}{_effects(justify)})"
    )


def _symbol(spec: models.SchematicSpec, symbol: models.SymbolInstance, pins: list[models.PinGeometry]) -> str:
    unique = symbol_uuid(spec.project_name, symbol.reference)
    lib_id = f"{constants.PCB_LIBRARY_NAME}:{symbol.library_symbol}"
    fields = [
        _property("Reference", symbol.reference, symbol.reference_position, hidden=False, justify="left", angle=_text_angle(symbol.rotation)),
        _property("Value", symbol.value, symbol.value_position, hidden=False, justify="left", angle=_text_angle(symbol.rotation)),
        _property("Footprint", symbol.footprint, symbol.position, hidden=True),
        _property("Datasheet", "~", symbol.position, hidden=True),
        _property("Description", "", symbol.position, hidden=True),
    ]
    fields += [_property(field.name, field.value, symbol.position, hidden=True) for field in symbol.fields]
    flags = (
        f"(exclude_from_sim no) (in_bom {_yes_no(symbol.in_bom)}) (on_board {_yes_no(symbol.on_board)}) (dnp {_yes_no(symbol.dnp)})"
    )
    pin_items = "\n".join(
        f"(pin {sexpr.quote(pin.number)} (uuid {sexpr.quote(stable_uuid(f'{unique}:pin:{pin.number}'))}))"
        for pin in pins
    )
    instances = (
        f"(instances (project {sexpr.quote(spec.project_name)} (path {sexpr.quote('/' + root_uuid(spec.project_name))} "
        f"(reference {sexpr.quote(symbol.reference)}) (unit 1))))"
    )
    return (
        f"(symbol (lib_id {sexpr.quote(lib_id)}) (at {_point(symbol.position)} {symbol.rotation}) (unit 1) "
        f"(body_style 1) {flags} (uuid {sexpr.quote(unique)})\n" + "\n".join(fields) + f"\n{pin_items}\n{instances})"
    )


def _yes_no(value: bool) -> str:
    return "yes" if value else "no"


def _wire(spec: models.SchematicSpec, index: int, wire: models.Wire) -> str:
    return (
        f"(wire (pts (xy {_point(wire.start)}) (xy {_point(wire.end)})) (stroke (width 0) (type default)) "
        f"(uuid {sexpr.quote(stable_uuid(f'{spec.project_name}:wire:{index}'))}))"
    )


def _junction(spec: models.SchematicSpec, index: int, point: base_models.BoardPoint) -> str:
    return (
        f"(junction (at {_point(point)}) (diameter 0) (color 0 0 0 0) "
        f"(uuid {sexpr.quote(stable_uuid(f'{spec.project_name}:junction:{index}'))}))"
    )


def _text_angle(symbol_rotation: int) -> int:
    """Angle of a symbol's reference and value text: a symbol rotated by half a turn keeps its text upright."""
    return 0 if symbol_rotation == _HALF_TURN else (-symbol_rotation) % _FULL_TURN


def _label_justify(label: models.GlobalLabel) -> str:
    """KiCad derives the text direction of a label from its angle and justification together."""
    return "right" if label.rotation == _HALF_TURN else "left"


def _label(spec: models.SchematicSpec, index: int, label: models.GlobalLabel) -> str:
    return (
        f"(global_label {sexpr.quote(label.text)} (shape {label.shape.value}) "
        f"(at {_point(label.position)} {label.rotation}) {_effects(justify=_label_justify(label))} "
        f"(uuid {sexpr.quote(stable_uuid(f'{spec.project_name}:label:{index}'))}) "
        f"(property \"Intersheetrefs\" \"${{INTERSHEET_REFS}}\" (at {_point(label.position)} 0) "
        f"(hide yes) {_effects()}))"
    )


def _no_connect(spec: models.SchematicSpec, index: int, flag: models.NoConnect) -> str:
    return (
        f"(no_connect (at {_point(flag.position)}) "
        f"(uuid {sexpr.quote(stable_uuid(f'{spec.project_name}:no_connect:{index}'))}))"
    )


def _note(spec: models.SchematicSpec, index: int, note: models.TextNote) -> str:
    return (
        f"(text {sexpr.quote(note.text)} (exclude_from_sim no) (at {_point(note.position)} 0) "
        f"{_effects(justify='left top', size=_NOTE_TEXT_SIZE)} "
        f"(uuid {sexpr.quote(stable_uuid(f'{spec.project_name}:note:{index}'))}))"
    )

