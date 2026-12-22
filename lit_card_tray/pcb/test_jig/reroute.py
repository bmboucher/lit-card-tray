"""
Refreshing the stored routes of the jig board (the explicit ``--reroute`` and ``--unrouted`` commands).

Every build writes the router request (``reports/router_request.json``, see ``write_request``); ``--reroute`` runs the router
(``lit_card_tray.pcb.router``) and stores its tracks and vias in ``routes.json``; the set is marked incomplete
when some nets could not be routed. ``--unrouted`` stores an empty, incomplete route set.
"""

import pathlib

from lit_card_tray import constants
from lit_card_tray.pcb import pipeline
from lit_card_tray.pcb.driver_board import junctions
from lit_card_tray.pcb.driver_board import models as driver_models
from lit_card_tray.pcb.router import engine
from lit_card_tray.pcb.router import models as router_models
from lit_card_tray.pcb.test_jig import design, parts, router_input, routes

REQUEST_NAME: str = "router_request.json"


def refresh(*, run_router: bool, root: pathlib.Path | None = None) -> None:
    """Store new routes (an empty incomplete set, or the router's) and write the router request. The library and the
    request are written under ``root`` (the project root unless given); the stored routes (``routes.json``) and the
    footprint catalog are always written into the source tree, whatever ``root`` is."""
    output_root = (root or pipeline.project_root()) / constants.PCB_OUTPUT_ROOT
    board_dir = output_root / design.BOARD_NAME
    parts.refresh_catalog(output_root / "lib")
    request = write_request(pipeline.Paths(board_dir, design.BOARD_NAME))
    if not run_router:
        routes.store(routes.unrouted())
        return
    result = engine.route(
        request,
        max_expansions=constants.TEST_JIG_ROUTER_EXPANSIONS,
        repair_expansions=constants.TEST_JIG_ROUTER_REPAIR_EXPANSIONS,
    )
    for failure in result.failures:
        print(f"not routed: {failure.net}: {failure.reason}")
    print(
        f"router: {len(result.tracks)} tracks, {len(result.vias)} vias, {result.statistics.total_length:.1f} mm, "
        f"{result.statistics.runtime_seconds:.0f} s"
    )
    tracks = junctions.split_at_junctions(result.tracks)
    if len(tracks) != len(result.tracks):
        print(f"junctions: the router's {len(result.tracks)} tracks became {len(tracks)}")
    routes.store(
        driver_models.StoredRoutes(input_hash=routes.input_hash(), complete=not result.failures, tracks=tracks, vias=result.vias)
    )


def write_request(paths: pipeline.Paths) -> router_models.RouterRequest:
    """Write the router request of the current design to ``reports/router_request.json`` and return it."""
    request = router_input.router_request()
    paths.report(REQUEST_NAME).write_text(request.model_dump_json(indent=1) + "\n", encoding="utf-8")
    return request


