"""The realistic case: the driver board routed by the router from the frozen request in ``tests/data/router/request.json``.

The file is the router request of the driver board (``pcb/driver_board/reports/router_request.json``, written by
every ``python -m lit_card_tray.pcb.build driver_board``). Refresh it by copying that report after a design change;
``test_frozen_request_is_current`` in ``tests/test_pcb_driver_board.py`` fails when it is stale.

The routing takes several minutes, so the test is skipped unless the environment variable ``LIT_CARD_TRAY_ROUTER_FULL`` is
set to ``1``::

    $env:LIT_CARD_TRAY_ROUTER_FULL = "1"; .venv\\Scripts\\python.exe -m pytest tests/test_pcb_router_board.py
"""

import os
import pathlib

import pytest

from lit_card_tray.pcb.router import checker, engine
from lit_card_tray.pcb.router import models as router_models

REQUEST_PATH = pathlib.Path(__file__).parent / "data" / "router" / "request.json"
"""The frozen router request of the driver board."""

FULL_RUN_VARIABLE = "LIT_CARD_TRAY_ROUTER_FULL"
"""Set to ``1`` to route the whole driver board."""


def test_frozen_request_describes_the_driver_board() -> None:
    """The frozen request loads and holds the board's nets, pads and keep-outs."""
    request = router_models.RouterRequest.model_validate_json(REQUEST_PATH.read_text(encoding="utf-8"))
    assert len(request.nets) == 48
    assert len(request.pads) == 216
    assert request.plane_area is not None
    assert request.keepouts
    assert sorted(net.name for net in request.nets if net.kind == router_models.NetKind.PLANE) == ["GND", "VBUS"]


@pytest.mark.skipif(os.environ.get(FULL_RUN_VARIABLE) != "1", reason=f"set {FULL_RUN_VARIABLE}=1 to route the whole board")
def test_driver_board_is_fully_routed_and_clean() -> None:
    """Every net of the driver board is routed and the independent checker finds nothing."""
    request = router_models.RouterRequest.model_validate_json(REQUEST_PATH.read_text(encoding="utf-8"))
    result = engine.route(request)
    assert [failure.model_dump() for failure in result.failures] == []
    assert [problem.message for problem in checker.check(request, result)] == []
