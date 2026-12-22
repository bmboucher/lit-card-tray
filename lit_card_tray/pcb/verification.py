"""Runs KiCad's ERC and DRC through ``kicad-cli`` with every severity and parses the JSON reports."""

import pathlib

from lit_card_tray.pcb import kicad, models


def run_erc(schematic_path: pathlib.Path, report_path: pathlib.Path) -> models.RuleReport:
    """ERC with all severities; the JSON report is saved at ``report_path``."""
    kicad.run_cli(
        ["sch", "erc", "--severity-all", "--format", "json", "--output", str(report_path), str(schematic_path)]
    )
    report = models.ErcFile.model_validate_json(report_path.read_text(encoding="utf-8"))
    findings = [item for sheet in report.sheets for item in sheet.violations]
    return models.RuleReport(violations=findings, unconnected=[], parity=[])


def run_drc(pcb_path: pathlib.Path, report_path: pathlib.Path, *, with_parity: bool = True) -> models.RuleReport:
    """DRC with all severities, zone refill and (by default) the schematic parity check."""
    arguments = ["pcb", "drc", "--refill-zones", "--severity-all", "--format", "json", "--output", str(report_path)]
    if with_parity:
        arguments.append("--schematic-parity")
    kicad.run_cli([*arguments, str(pcb_path)])
    report = models.DrcFile.model_validate_json(report_path.read_text(encoding="utf-8"))
    return models.RuleReport(
        violations=report.violations, unconnected=report.unconnected_items, parity=report.schematic_parity
    )