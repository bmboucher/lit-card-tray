"""
Derived geometry of the lit card row, computed from ``constants``.

Everything here is a pure function returning ``models`` objects. Frames are
documented in the ``constants`` module docstring: the row frame (X along the
row from the driver end, Y across, Z up) for the tray, the LED board frame
(x, y) for the LED boards and the driver board frame for the driver board.

The package is split by topic; import the submodules and qualify names through them:

* ``profile``: lean trigonometry, slots, the stations of the divider sheets, floor and end block outlines
* ``floor``: cells, ribs, LED cavities, grooves, insert holes of the LED boards
* ``compartment``: driver compartment, hollow, lugs, driver screw holes, wire window, connector notches, solder reliefs
* ``rim``: the rails of the tray, its foot on the box floor
* ``joints``: the split of the card tray into its two printed pieces and its key joint
* ``frames``: placement of the LED boards and of the driver board in the row frame
* ``board``: LED board layout, solder pads, mounting holes and seam links
* ``driver``: driver board mounting holes, J4 pads and chain connectors
* ``fasteners``: the 16 M2 screws with their heat-set inserts
* ``cards``: card positions and clearances to the lid
* ``checks``: the design invariants, enforced by ``checks.validate`` (with ``check_boards``, ``check_chain`` and ``check_support``)
"""
