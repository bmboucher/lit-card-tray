"""Writes the KiCad project file and the library tables of a board project."""

import pathlib

from lit_card_tray import constants
from lit_card_tray.pcb import library, models

PROJECT_SUFFIX: str = ".kicad_pro"
RULES_SUFFIX: str = ".kicad_dru"
SCHEMATIC_SUFFIX: str = ".kicad_sch"
BOARD_SUFFIX: str = ".kicad_pcb"

_ROOT_SHEET_NAME: str = "Root"
_LIBRARY_RELATIVE_PATH: str = "${KIPRJMOD}/../lib"
_TABLE_VERSION: int = 7


def design_rules() -> models.DesignRules:
    """JLCPCB two-layer limits (with margin) from the project constants."""
    return models.DesignRules(
        min_clearance=constants.MIN_COPPER_CLEARANCE,
        min_track_width=constants.MIN_TRACE_WIDTH,
        min_copper_edge_clearance=constants.MIN_COPPER_TO_EDGE,
        min_through_hole_diameter=constants.PCB_MIN_DRILL,
        min_via_diameter=constants.VIA_DIAMETER,
        min_via_annular_width=constants.PCB_MIN_ANNULAR_RING,
        min_hole_to_hole=constants.PCB_MIN_HOLE_SPACING,
        min_hole_clearance=constants.MIN_COPPER_CLEARANCE,
        min_silk_clearance=constants.PCB_SILK_PAD_CLEARANCE,
        min_text_height=constants.PCB_SILK_MIN_TEXT_HEIGHT,
        min_text_thickness=constants.PCB_SILK_MIN_STROKE,
    )


def default_net_class() -> models.NetClass:
    """The default net class with the project's minimum clearance and via size."""
    return models.NetClass(
        name="Default",
        clearance=constants.MIN_COPPER_CLEARANCE,
        track_width=constants.RAIL_WIDTH,
        via_diameter=constants.VIA_DIAMETER,
        via_drill=constants.VIA_DRILL,
    )


def write_project(
    project_dir: pathlib.Path,
    name: str,
    root_uuid: str,
    rules: models.DesignRules | None = None,
    net_settings: models.NetSettings | None = None,
) -> None:
    """Write ``<name>.kicad_pro``, ``sym-lib-table`` and ``fp-lib-table`` into the project directory.

    Without ``rules`` and ``net_settings`` the LED board defaults are used.
    """
    project_dir.mkdir(parents=True, exist_ok=True)
    project = models.ProjectFile(
        board=models.BoardSettings(design_settings=models.DesignSettings(rules=rules or design_rules())),
        meta=models.ProjectMeta(filename=f"{name}{PROJECT_SUFFIX}"),
        net_settings=net_settings or models.NetSettings(classes=[default_net_class()]),
        sheets=[[root_uuid, _ROOT_SHEET_NAME]],
    )
    (project_dir / f"{name}{PROJECT_SUFFIX}").write_text(project.model_dump_json(indent=2) + "\n", encoding="utf-8")
    _write_class_rules(project_dir / f"{name}{RULES_SUFFIX}", project.net_settings)
    _write_table(project_dir / "sym-lib-table", "sym_lib_table", library.SYMBOL_FILE_SUFFIX)
    _write_table(project_dir / "fp-lib-table", "fp_lib_table", library.FOOTPRINT_DIR_SUFFIX)


###### PRIVATE ######


def _write_class_rules(path: pathlib.Path, net_settings: models.NetSettings) -> None:
    """Custom DRC rules that make each assigned net class's track width a minimum (KiCad only applies the
    clearance of a class by itself; the track width of a class is a routing default, not a DRC rule)."""
    path.unlink(missing_ok=True)
    if not net_settings.netclass_patterns:
        return
    lines = ["(version 1)"]
    for net_class in net_settings.classes:
        lines.append(
            f"(rule \"Track width {net_class.name}\" (condition \"A.NetClass == '{net_class.name}'\") "
            f"(constraint track_width (min {net_class.track_width:g}mm)))"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def _write_table(path: pathlib.Path, table_name: str, suffix: str) -> None:
    uri = f"{_LIBRARY_RELATIVE_PATH}/{constants.PCB_LIBRARY_NAME}{suffix}"
    text = (
        f"({table_name}\n  (version {_TABLE_VERSION})\n"
        f'  (lib (name "{constants.PCB_LIBRARY_NAME}")(type "KiCad")(uri "{uri}")(options "")(descr ""))\n)\n'
    )
    path.write_text(text, encoding="utf-8", newline="\n")
