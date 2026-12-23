# KiCad library data

These are the symbols and footprints that the three boards use. Most of them are copied from the
[official KiCad libraries](https://www.kicad.org/libraries/), copyright the KiCad library contributors, and are
licensed under the [Creative Commons Attribution-ShareAlike 4.0 International license](../../LICENSES/CC-BY-SA-4.0.txt)
(CC BY-SA 4.0) with this exception:

> To the extent that the creation of electronic designs that use 'Licensed Material' can be considered to be
> 'Adapted Material', then the copyright holder waives article 3 of the license with respect to these designs and any
> generated files which use data provided as part of the 'Licensed Material'.

The exception covers the board designs in `pcb/`, not this folder, which redistributes library parts as a collection.
The license text and its explanation are at <https://www.kicad.org/libraries/license/>.

**Changes.** `lit_card_tray/pcb/library.py` copies the parts and modifies some of them: symbols that extend another
symbol are merged with it, the electrical type of some pins is changed to passive, and in some footprints the 3D model
or the silkscreen is replaced or removed.

**Parts made for this project** (not from KiCad): the footprints `Edge_Pads_*`, `LinkHoles_1x08_P2.54mm`,
`Mounting_Hole_2.6mm`, `PogoPads_1x03_P2.54mm`, `PogoPin_D1.5mm_L9.0mm` and `R_Axial_P10.16mm_Open`, and the 3D model in
`lit_card_tray.3dshapes/`. They are under CC BY-SA 4.0 too, so that the whole folder has one license.
