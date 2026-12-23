"""
Entry point: ``python -m lit_card_tray.pcb.build <board>`` regenerates every output of a board.

``python -m lit_card_tray.pcb.build driver_board --reroute`` runs the router and refreshes the stored routes
of the driver board (likewise for ``controller_board`` and ``test_jig``); ``--unrouted`` stores an empty, incomplete route set for the current design instead
(the board is then built without tracks and the DRC reports its unconnected items).
Boards are registered in ``BOARDS``; add a module with a ``build()`` function to support another.
"""

import argparse
import sys

from lit_card_tray.pcb import kicad, pipeline
from lit_card_tray.pcb.controller_board import build as controller_board_build
from lit_card_tray.pcb.controller_board import reroute as controller_board_reroute
from lit_card_tray.pcb.driver_board import build as driver_board_build
from lit_card_tray.pcb.driver_board import reroute
from lit_card_tray.pcb.led_board import build as led_board_build
from lit_card_tray.pcb.test_jig import build as test_jig_build
from lit_card_tray.pcb.test_jig import reroute as test_jig_reroute

BOARDS = {
    "controller_board": controller_board_build.build,
    "led_board": led_board_build.build,
    "driver_board": driver_board_build.build,
    "test_jig": test_jig_build.build,
}
"""Board name to its build function."""

REROUTERS = {
    "controller_board": controller_board_reroute.refresh,
    "driver_board": reroute.refresh,
    "test_jig": test_jig_reroute.refresh,
}
"""Board name to the function that refreshes its stored routes (boards with a router)."""


def main(arguments: list[str] | None = None) -> int:
    """Build the named board; returns the process exit code."""
    parser = argparse.ArgumentParser(description="Generate KiCad projects and outputs for a board design.")
    parser.add_argument("board", choices=sorted(BOARDS), help="board to build")
    parser.add_argument("--reroute", action="store_true", help="controller_board, driver_board, test_jig: run the router and store its routes")
    parser.add_argument("--unrouted", action="store_true", help="controller_board, driver_board, test_jig: store an empty, incomplete route set")
    parsed = parser.parse_args(arguments)
    try:
        if parsed.reroute or parsed.unrouted:
            if parsed.board not in REROUTERS:
                parser.error("--reroute and --unrouted apply to controller_board, driver_board and test_jig only")
            REROUTERS[parsed.board](run_router=parsed.reroute)
        BOARDS[parsed.board]()
    except (kicad.KicadError, pipeline.BuildError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
