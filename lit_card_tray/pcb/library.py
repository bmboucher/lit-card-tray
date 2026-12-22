"""
The project symbol and footprint libraries shared by every board.

``pcb/lib/lit_card_tray.kicad_sym`` and ``pcb/lib/lit_card_tray.pretty`` hold
copies of the KiCad standard parts a design uses (so the projects open the
same way on any machine) plus the project's custom footprints. Building is
additive: each board adds its parts and leaves the parts of other boards in
place.
"""

import pathlib
import re

from lit_card_tray import constants
from lit_card_tray.pcb import kicad, models, sexpr

SYMBOL_FILE_SUFFIX: str = ".kicad_sym"
FOOTPRINT_DIR_SUFFIX: str = ".pretty"
FOOTPRINT_FILE_SUFFIX: str = ".kicad_mod"

_TOP_LEVEL_SYMBOL = re.compile(r'\n\t\(symbol "([^"]+)"')
_EXTENDS = re.compile(r'\s*\(extends "([^"]+)"\)')
_PIN_HEADER = re.compile(r"\(pin (\w+)")
_UNIT_SUFFIXES: tuple[str, ...] = ("0_1", "1_1", "0_0", "1_0")
"""Unit and body style suffixes of the sub-symbols that carry graphics and pins."""

MODEL_DIR_VARIABLE: str = "${KICAD10_3DMODEL_DIR}"
"""Path variable that the standard footprints use for the KiCad 3D model directory."""

MODEL_OVERRIDES: dict[str, str | None] = {
    "HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.46x2.31mm": (
        f"{MODEL_DIR_VARIABLE}/Package_SO.3dshapes/HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm.step"
    ),
    "PinHeader_1x03_P2.54mm_Vertical": None,
    "C_Rect_L4.6mm_W3.8mm_P2.50mm_MKS02_FKP02": f"{MODEL_DIR_VARIABLE}/Capacitor_THT.3dshapes/C_Disc_D5.0mm_W2.5mm_P2.50mm.step",
    "C_Rect_L4.0mm_W2.5mm_P2.50mm": f"{MODEL_DIR_VARIABLE}/Capacitor_THT.3dshapes/C_Disc_D3.8mm_W2.6mm_P2.50mm.step",
}
"""3D model of a standard footprint (by footprint name) that replaces the one KiCad references. A path replaces
the model file (the KiCad 10 library has no model for the DRV8833 package); ``None`` removes the model, for a
part that is left unpopulated (the UPDI header). The two C_Rect footprints of the test jig keep their courtyards, which
enclose the real KEMET ceramics, but their stock models are red film-capacitor boxes and those parts are dipped
ceramic discs, so they get the disc models."""

_GRAPHIC_BLOCK = re.compile(r"\n\t\(fp_\w+(?:\n\t\t[^\n]*)*\n\t\)")
_SILKSCREEN_LAYER: str = '(layer "F.SilkS")'

_MODEL_BLOCK = re.compile(r'\n\t\(model "[^"]*"(?:\n\t\t[^\n]*)*\n\t\)')
_MODEL_PATH = re.compile(r'(\(model ")[^"]*(")')


def symbol_library_path(library_root: pathlib.Path) -> pathlib.Path:
    """Path of the project symbol library file."""
    return library_root / f"{constants.PCB_LIBRARY_NAME}{SYMBOL_FILE_SUFFIX}"


def footprint_library_dir(library_root: pathlib.Path) -> pathlib.Path:
    """Path of the project footprint library directory."""
    return library_root / f"{constants.PCB_LIBRARY_NAME}{FOOTPRINT_DIR_SUFFIX}"


def build_library(library_root: pathlib.Path, parts: models.LibraryParts) -> None:
    """Add the given parts to the project library, creating it if needed."""
    footprint_dir = footprint_library_dir(library_root)
    footprint_dir.mkdir(parents=True, exist_ok=True)
    _merge_symbols(symbol_library_path(library_root), parts.symbols)
    for source in parts.footprints:
        _copy_footprint(source, footprint_dir)
    if parts.custom_footprints:
        kicad.run_worker(
            models.WriteFootprintsRequest(
                output_path="", library_dir=str(footprint_dir), footprints=parts.custom_footprints
            ),
            models.WorkerReceipt,
        )
    kicad.run_cli(["sym", "upgrade", str(symbol_library_path(library_root))])


def library_symbol_text(library_root: pathlib.Path, name: str) -> str:
    """The text of one symbol of the project library, with its name as stored (without nickname)."""
    text = symbol_library_path(library_root).read_text(encoding="utf-8")
    return sexpr.extract_block(text, f'(symbol "{name}"')


###### PRIVATE ######


def _standard_symbol_text(source: models.PartSource) -> str:
    """Text of a standard symbol; a symbol that extends another is flattened into a self-contained symbol."""
    path = kicad.share_dir() / "symbols" / f"{source.library}{SYMBOL_FILE_SUFFIX}"
    text = path.read_text(encoding="utf-8")
    block = sexpr.extract_block(text, f'\n\t(symbol "{source.name}"').strip()
    match = _EXTENDS.search(block)
    if match is None:
        return _make_passive(block, source.passive_pins)
    parent_name = match.group(1)
    parent = _standard_symbol_text(models.PartSource(library=source.library, name=parent_name))
    own = _EXTENDS.sub("", block, count=1)
    header = parent[parent.index("\n") : parent.index("(property")]
    units = "".join(
        "\n\t\t" + sexpr.extract_block(parent, f'(symbol "{parent_name}_{suffix}"').replace(parent_name, source.name, 1)
        for suffix in _UNIT_SUFFIXES
        if f'(symbol "{parent_name}_{suffix}"' in parent
    )
    first_line, body = own.split("\n", 1)
    return _make_passive(f"{first_line}{header}{body.rstrip()[:-1].rstrip()}{units}\n\t)", source.passive_pins)


def _make_passive(symbol_text: str, pin_numbers: tuple[str, ...]) -> str:
    """Change the electrical type of the given pins to passive (so that ERC does not flag grounded pins)."""
    result = symbol_text
    for number in pin_numbers:
        number_at = result.index(f'(number "{number}"')
        header_at = result.rindex("(pin ", 0, number_at)
        header = _PIN_HEADER.match(result, header_at)
        if header is None:
            raise ValueError(f"pin {number} has no header")
        result = f"{result[:header.start(1)]}passive{result[header.end(1):]}"
    return result


def _library_header(source: models.PartSource) -> str:
    path = kicad.share_dir() / "symbols" / f"{source.library}{SYMBOL_FILE_SUFFIX}"
    text = path.read_text(encoding="utf-8")
    match = _TOP_LEVEL_SYMBOL.search(text)
    if match is None:
        raise ValueError(f"{path} contains no symbols")
    return text[: match.start()]


def _existing_symbols(path: pathlib.Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    text = path.read_text(encoding="utf-8")
    return {
        match.group(1): sexpr.extract_block(text, f'(symbol "{match.group(1)}"')
        for match in _TOP_LEVEL_SYMBOL.finditer(text)
    }


def _merge_symbols(path: pathlib.Path, sources: list[models.PartSource]) -> None:
    symbols = _existing_symbols(path)
    for source in sources:
        symbols[source.name] = _standard_symbol_text(source)
    header = _library_header(sources[0]) if sources else "(kicad_symbol_lib\n"
    body = "".join(f"\n\t{symbols[name]}" for name in sorted(symbols))
    path.write_text(f"{header}{body}\n)\n", encoding="utf-8", newline="\n")


def _copy_footprint(source: models.PartSource, footprint_dir: pathlib.Path) -> None:
    standard = kicad.share_dir() / "footprints" / f"{source.library}{FOOTPRINT_DIR_SUFFIX}"
    text = (standard / f"{source.name}{FOOTPRINT_FILE_SUFFIX}").read_text(encoding="utf-8")
    if source.name in MODEL_OVERRIDES:
        text = _override_model(text, MODEL_OVERRIDES[source.name])
    if source.model_path is not None:
        text = _override_model(text, source.model_path)
    if source.alias is not None:
        text = text.replace(f'(footprint "{source.name}"', f'(footprint "{source.alias}"', 1)
    if source.drop_silkscreen:
        text = _GRAPHIC_BLOCK.sub(lambda match: "" if _SILKSCREEN_LAYER in match.group(0) else match.group(0), text)
    (footprint_dir / f"{source.alias or source.name}{FOOTPRINT_FILE_SUFFIX}").write_text(text, encoding="utf-8", newline="\n")


def _override_model(footprint_text: str, model_path: str | None) -> str:
    """Point the 3D model reference of a footprint at ``model_path``, or remove it when that is ``None``."""
    if model_path is None:
        return _MODEL_BLOCK.sub("", footprint_text)
    return _MODEL_PATH.sub(lambda match: f"{match.group(1)}{model_path}{match.group(2)}", footprint_text)
