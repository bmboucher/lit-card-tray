# Fabrication notes: Card tray driver board test jig, revision A

## Bare board order (no assembly)

- Layers: 2 (the front is the component side and faces up; the back has the ground pour and carries the feet)
- Ground pour: thermal reliefs on every ground pad, 0.5 mm spokes and 0.3 mm gap (no pad is connected solid)
- Size: 100 x 100 mm, corner radius 1 mm
- Thickness: 1.6 mm FR4, copper 1 oz, finish HASL, any solder mask colour
- Quantity: 5 boards, no assembly (every part is through-hole and hand soldered)
- Upload `test_jig_gerbers.zip` from this folder; do not order the pick-and-place or BOM files (there are none)
- Minimum clearance 0.2 mm, minimum track 0.25 mm, vias 0.3 / 0.6 mm

## Parts order

`bom_digikey.csv` is the Digi-Key list: one row per part, the pogo pins as 4 spares more than the 32 fitted, the sockets and the rubber feet as extra rows. The Pico 2 W is not in it.

## Also needed

- One Raspberry Pi Pico 2 W with two 1x20 male headers soldered on (a Pico 2 WH has them already); it plugs into the two 1x20 sockets of U1
- 10 M2 heat-set inserts, 3.0 mm long, for a 3.2 mm hole (the same as the tray's): six pressed into the underside of the spacer (the four corner holes and the two centre holes) for the screws that come up through the jig board, and four pressed into the corner holes from the pocket side for the screws that hold the board under test
- 10 M2 x 4 mm screws, pan or button head: six hold the spacer to the jig board, four hold the board under test
- The printed spacer, `jig/test_jig_spacer.stl` (printed underside down, no supports)

## Assembly order

1. Press the ten inserts into the spacer with a soldering iron, flush with the faces.
2. Put the 32 pogo pins into their holes from the front of the bare board, then screw the spacer on with six M2 x 4 screws from the back. The pin flanges sit in the counterbores under the spacer.
3. Lay the board spacer-down on a flat surface so the pin tips press the pins onto the board. Prop up the part of the board that overhangs the spacer, then solder the 32 tails from the back.
4. Unscrew the spacer. Solder the low parts first: resistors and diodes, then capacitors and transistors.
5. Solder the sockets (U2, U3, U4 and the two for the Pico), the switch, the LEDs, C1 and J1. Observe the polarity of D1 to D3 and C1.
6. Fit U2 and U3 (74HC4051) and U4 (74AHC541) in their sockets, observing pin 1. Plug in the Pico with its USB end at the left.
7. Stick the four rubber feet on the back inside the printed circles, then screw the spacer back on.

## Use

Apply 5 V to J1 (+5V is pin 1, GND pin 2). The board under test goes in back-down with its J4 edge at the edge marked J4 EDGE. Four M2 x 4 screws
through its mounting holes into the pocket-floor inserts hold it. `jig_pinout.md` lists the Pico pins and the channel table of each multiplexer.
