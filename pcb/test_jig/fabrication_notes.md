# Fabrication notes: Card tray driver board test jig, revision B

## Bare board order (no assembly)

- Layers: 2 (the front is the component side and faces up; the back has the ground pour and carries the feet)
- Ground pour: thermal reliefs on every ground pad, 0.5 mm spokes and 0.3 mm gap (no pad is connected solid)
- Size: 100 x 100 mm, corner radius 1 mm
- Thickness: 1.6 mm FR4, copper 1 oz, finish HASL, any solder mask colour
- Quantity: 5 boards, no assembly (every part is through-hole and hand soldered)
- Upload `test_jig_gerbers.zip` from this folder; do not order the pick-and-place or BOM files (there are none)
- Minimum clearance 0.2 mm, minimum track 0.25 mm, vias 0.3 / 0.6 mm

## Parts order

`bom_digikey.csv` is the Digi-Key list: one row per part, the sockets and the rubber feet as extra rows. The Pico 2 W and the pogo pins are not in it.

## Also needed

- 32 pogo pins per jig, a generic part without a maker's part number (sold in packs of 100): 9.0 mm long overall; solder tail 1.0 mm in diameter and 2.0 mm long; flange 2.0 mm in diameter; barrel 1.5 mm in diameter, its top 5.0 mm above the underside of the flange; plunger 0.9 mm in diameter, 2.0 mm exposed. The spring force and the stroke are not known.
- Measure a pin from the underside of its flange to the plunger tip before printing the spacer. The spacer is designed for 7.0 mm. If it differs, set `TEST_JIG_FLOOR_HEIGHT` in `lit_card_tray/constants.py` to the measured height minus 1.0 and build again.
- One Raspberry Pi Pico 2 W with two 1x20 male headers soldered on (a Pico 2 WH has them already); it plugs into the two 1x20 sockets of U1
- 10 M2 heat-set inserts, 3.0 mm long, for a 2.8 mm hole (as the tray's vertical holes): six pressed into the underside of the spacer (the four holes near its corners and the two centre holes) for the screws that come up through the jig board, and four pressed into the holes in the pocket floor for the screws that hold the board under test. Every hole takes one insert
- 10 M2 x 4 mm screws, pan or button head: six hold the spacer to the jig board, four hold the board under test
- The printed spacer, `mechanical/jig/test_jig_spacer.stl` (printed underside down, no supports)

## Assembly order

1. Press the ten inserts into the spacer with a soldering iron, flush with the faces: six from the underside, four from the pocket floor.
2. Put the 32 pogo pins into their holes from the front of the bare board, then screw the spacer on with six M2 x 4 screws from the back. The pin flanges sit in the counterbores under the spacer.
3. Screw a driver board (a bare one is enough) into the pocket with four M2 x 4 screws: the pins stand no higher than the rim, and the driver board presses their flanges onto the jig board. Turn the assembly over, so that it rests on the driver board, prop up the part of the jig board that overhangs the spacer, and solder the 32 tails from the back. A flange covers the pad on the front, so each tail is soldered from the back only; it stands out 0.4 mm there.
4. Remove the driver board and unscrew the spacer. Solder the low parts first: resistors and diodes, then capacitors and transistors.
5. Solder U2 and U3 (74HC4051) and U4 (74AHC541) straight into the board (no sockets), observing pin 1. Then solder the two sockets for the Pico, the switch, the LEDs, C1 and J1. Observe the polarity of D1 to D3 and C1.
6. Plug in the Pico with its USB end at the left.
7. Stick the four rubber feet on the back inside the printed circles, then screw the spacer back on.

## Use

Apply 5 V to J1 (+5V is pin 1, GND pin 2). The board under test goes in back-down with its J4 edge at the edge marked J4 EDGE. Four M2 x 4 screws
through its mounting holes into the pocket-floor inserts hold it. `jig_pinout.md` lists the Pico pins and the channel table of each multiplexer.
