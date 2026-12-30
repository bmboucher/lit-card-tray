"""
Generates ``mechanical/cad/dimensions.scad`` from ``constants`` and ``layout``.

The OpenSCAD sources never contain a dimension of their own: every number and
every derived list (outlines, boxes, rods, LED sites, ...) comes from this
generated file. Run ``python -m lit_card_tray.mechanical.export`` to regenerate it.
"""

import ast
import pathlib
import re

from lit_card_tray import constants
from lit_card_tray.mechanical import models as mech_models
from lit_card_tray.mechanical import scad_derived

DIMENSIONS_FILE_NAME: str = "dimensions.scad"
"""File name of the generated OpenSCAD dimensions file."""

REGENERATE_COMMAND: str = r".venv\Scripts\python.exe -m lit_card_tray.mechanical.export"
"""Command printed in the generated file's header."""

_SECTION_PATTERN: re.Pattern[str] = re.compile(r"^###### (.+?) ######$")
_EXCLUDED_SECTION_PREFIXES: tuple[str, ...] = (
    "PCB ", "3D PRINTING", "TEST JIG", "INSERT FIT COUPON", "SOLDER JIG",
    "BEVEL SANDING JIG")
"""Sections of constants.py that the tray's OpenSCAD sources never use. The test jig spacer writes its own
self-contained OpenSCAD file, so its constants stay out of dimensions.scad (and out of the tray's export hash); the
insert fit coupon, the solder jig and the bevel sanding jig do the same."""
_PYTHON_ONLY_NAMES: frozenset[str] = frozenset(
    {
        "PETG_DENSITY_G_PER_CM3",
        "INTERFERENCE_TOLERANCE_MM3",
        "OPENSCAD_ENV_VAR",
        "OPENSCAD_DEFAULT_PATH",
        "VIEW_ANGLE_FRONT",
        "MAX_GAP_SEARCH_LENGTH",
        "MIN_COMPONENT_MARGIN",
    }
)
_DERIVED_SECTION_TITLE: str = "DERIVED FROM layout"
_INDENT: str = "    "
_MAX_INLINE_LIST_WIDTH: int = 100
_DECIMAL_PLACES: int = 9
"""Floating-point noise below this many decimals is dropped from the generated numbers."""


def render_dimensions(pcb_dir: pathlib.Path) -> str:
    """The full text of dimensions.scad; the driver board components are read from the PCB folder ``pcb_dir``."""
    lines = _header_lines()
    for section in _constant_sections():
        lines.extend(_section_lines(section))
    lines.extend(_derived_lines(pcb_dir))
    return "\n".join(lines) + "\n"


def write_dimensions(path: pathlib.Path, pcb_dir: pathlib.Path) -> None:
    """Write dimensions.scad to the given path (always with LF line endings)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(render_dimensions(pcb_dir).encode("utf-8"))


###### PRIVATE ######

#### Header and constants ####


def _header_lines() -> list[str]:
    return [
        "// dimensions.scad - GENERATED FILE, DO NOT EDIT BY HAND.",
        "//",
        "// Every dimension used by the OpenSCAD models, taken from lit_card_tray/constants.py",
        "// lit_card_tray/layout and the PCB placement files. To change a dimension, edit constants.py and regenerate:",
        f"//     {REGENERATE_COMMAND}",
        "//",
        "// Lengths are millimetres. Spans are [start, end]; points are [first, second] coordinates.",
        "// Frames: row (X, Y, Z), LED board (x, y), driver board (x, y);",
        "// see the docstring of constants.py for their definitions.",
        "",
    ]


def _constant_sections() -> list[mech_models.ConstantSection]:
    source = pathlib.Path(constants.__file__).read_text(encoding="utf-8")
    source_lines = source.splitlines()
    headers = [
        mech_models.SectionHeader(line=index + 1, title=match.group(1))
        for index, line in enumerate(source_lines)
        if (match := _SECTION_PATTERN.match(line))
    ]
    sections: dict[str, mech_models.ConstantSection] = {}
    tree = ast.parse(source)
    for index, node in enumerate(tree.body):
        if not isinstance(node, ast.AnnAssign) or not isinstance(node.target, ast.Name):
            continue
        name = node.target.id
        title = _section_title(headers, node.lineno)
        if title is None or title.startswith(_EXCLUDED_SECTION_PREFIXES) or name in _PYTHON_ONLY_NAMES:
            continue
        entry = mech_models.ConstantEntry(
            name=name, value=getattr(constants, name), doc=_docstring_after(tree.body, index)
        )
        sections.setdefault(title, mech_models.ConstantSection(title=title, entries=[])).entries.append(entry)
    return list(sections.values())


def _section_title(headers: list[mech_models.SectionHeader], line_number: int) -> str | None:
    preceding = [header.title for header in headers if header.line < line_number]
    return preceding[-1] if preceding else None


def _docstring_after(body: list[ast.stmt], index: int) -> str:
    if index + 1 < len(body):
        following = body[index + 1]
        if isinstance(following, ast.Expr) and isinstance(following.value, ast.Constant):
            if isinstance(following.value.value, str):
                return following.value.value.strip()
    return ""


def _section_lines(section: mech_models.ConstantSection) -> list[str]:
    lines = [f"// ===== {section.title} =====", ""]
    for entry in section.entries:
        lines.extend(f"// {text}" for text in entry.doc.splitlines())
        lines.append(f"{entry.name} = {_scad_value(entry.value)};")
        lines.append("")
    return lines


#### Derived lists ####


def _derived_lines(pcb_dir: pathlib.Path) -> list[str]:
    lines = [f"// ===== {_DERIVED_SECTION_TITLE} =====", ""]
    for derived in scad_derived.derived_values(pcb_dir):
        lines.append(f"// {derived.comment}")
        lines.append(f"{derived.name} = {_scad_value(derived.value)};")
        lines.append("")
    return lines


#### Value formatting ####


def _scad_value(value: mech_models.ScadValue) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        return repr(round(value, _DECIMAL_PLACES))
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str):
        return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return _format_list([_scad_value(item) for item in value])


def _format_list(items: list[str]) -> str:
    inline = "[" + ", ".join(items) + "]"
    if len(inline) <= _MAX_INLINE_LIST_WIDTH and "\n" not in inline:
        return inline
    inner = ",\n".join(_INDENT + item.replace("\n", "\n" + _INDENT) for item in items)
    return "[\n" + inner + "\n]"
