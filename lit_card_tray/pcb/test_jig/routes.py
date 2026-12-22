"""
Stored routes of the jig board.

The routed tracks and vias live in ``routes.json`` next to this module,
together with a hash of the router request they were made from (pads from the placement and the footprint catalog, nets
and net classes, keep-outs, pour settings, via size, board outline). The normal build only applies
them and fails with a clear message when the hash is stale; refreshing them is
the explicit ``--reroute`` command of ``python -m lit_card_tray.pcb.build``.
"""

import hashlib
import json
import pathlib

from lit_card_tray import constants
from lit_card_tray.pcb.driver_board import models
from lit_card_tray.pcb.test_jig import router_input

ROUTES_PATH: pathlib.Path = pathlib.Path(__file__).with_name("routes.json")
"""Location of the stored routes."""


class StaleRoutesError(RuntimeError):
    """The stored routes are missing or were made for a different design."""


def input_hash() -> str:
    """Hash of the router request of the current design, which is everything the routed copper depends on. The request
    is made from the cached footprint catalog: refresh it first (``parts.refresh_catalog``)."""
    description = router_input.router_request().model_dump(mode="json")
    text = json.dumps(description, sort_keys=True)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[: constants.DRIVER_ROUTE_HASH_LENGTH]


def load_current() -> models.StoredRoutes:
    """The stored routes; raises ``StaleRoutesError`` if they are missing or stale."""
    if not ROUTES_PATH.is_file():
        raise StaleRoutesError(f"{ROUTES_PATH} does not exist; run `python -m lit_card_tray.pcb.build test_jig --reroute`")
    stored = models.StoredRoutes.model_validate_json(ROUTES_PATH.read_text(encoding="utf-8"))
    if stored.input_hash != input_hash():
        raise StaleRoutesError(
            "the stored jig board routes were made for a different placement, netlist or rule set; "
            "run `python -m lit_card_tray.pcb.build test_jig --reroute`"
        )
    return stored


def store(routes: models.StoredRoutes) -> None:
    """Write the stored routes."""
    ROUTES_PATH.write_text(routes.model_dump_json(indent=1) + "\n", encoding="utf-8")


def unrouted() -> models.StoredRoutes:
    """An empty, incomplete route set for the current design."""
    return models.StoredRoutes(input_hash=input_hash(), complete=False, tracks=[], vias=[])
