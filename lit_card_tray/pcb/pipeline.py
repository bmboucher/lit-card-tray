"""Pieces shared by the board build modules: file locations, error type, rule report checks, JSON outputs."""

import json
import pathlib

from lit_card_tray.pcb import models, project

BOM_NAME: str = "bom_jlcpcb.csv"
CPL_NAME: str = "cpl_jlcpcb.csv"
NOTES_NAME: str = "fabrication_notes.txt"
PLACEMENT_NAME: str = "placement.json"
REPORT_DIR_NAME: str = "reports"
RENDER_DIR_NAME: str = "renders"


class BuildError(RuntimeError):
    """A build step produced violations or failed a check."""


class Paths:
    """File locations of a board project."""

    def __init__(self, board_dir: pathlib.Path, board_name: str) -> None:
        self.directory = board_dir
        self.name = board_name
        self.schematic = board_dir / f"{board_name}{project.SCHEMATIC_SUFFIX}"
        self.board = board_dir / f"{board_name}{project.BOARD_SUFFIX}"
        self.renders = board_dir / RENDER_DIR_NAME

    def report(self, name: str) -> pathlib.Path:
        """Path of a report file; its directory is created."""
        directory = self.directory / REPORT_DIR_NAME
        directory.mkdir(parents=True, exist_ok=True)
        return directory / name


def project_root() -> pathlib.Path:
    """Root directory of the lit_card_tray project (the parent of the ``lit_card_tray`` package)."""
    return pathlib.Path(__file__).resolve().parents[2]


def require_clean(report: models.RuleReport, label: str, *, allow_unconnected: bool = False, hint: str = "") -> None:
    """Raise ``BuildError`` if the ERC or DRC report has findings (unconnected items may be allowed).

    A non-empty ``hint`` is added on its own line to the message.
    """
    findings = [*report.violations, *report.parity] + ([] if allow_unconnected else report.unconnected)
    if findings:
        details = "\n".join(f"  {item.severity} {item.type}: {item.description}" for item in findings)
        raise BuildError(f"{label} reported {len(findings)} finding(s):\n{details}" + (f"\n{hint}" if hint else ""))


def write_json(model: models.PlacementFile, path: pathlib.Path) -> None:
    """Write a pydantic model as indented JSON."""
    path.write_text(json.dumps(model.model_dump(mode="json"), indent=2) + "\n", encoding="utf-8")
