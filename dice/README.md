# Printable regex dice

Four replacements for **different** standard dice in the repository. Each
special face takes the place of one `E` or one `T`, the two most frequent
faces across the 96 faces of `STANDARD_DIES` (`E` 11 times, `T` 9, then `O`
7), and every modified die keeps another copy of the letter it lost.

| Model | Standard die | Replaced face | New six faces |
| --- | --- | --- | --- |
| `[AE]` | Die 1: `A A E E G N` | One `E` | `A A E [AE] G N` |
| `[RST]` | Die 5: `A O O T T W` | One `T` | `A O O T [RST] W` |
| `+` | Die 11: `E E I N S U` | One `E` | `E + I N S U` |
| `*` | Die 9: `D I S T T Y` | One `T` | `D I S T * Y` |

`+` and `*` are postfix operators: they repeat the tile visited just before
them, one or more times for `+` and zero or more times for `*`, with the exact
semantics in the main README's rules table. The same table lives in
`generate_words.PRINTED_FACES`; the unit tests check it against the OpenSCAD
source, and `--dice printed` rolls it in simulations.

- [Download the [AE] die](regex_die_ae_16mm.stl)
- [Download the [RST] die](regex_die_rst_16mm.stl)
- [Download the + die](regex_die_plus_16mm.stl)
- [Download the * die](regex_die_star_16mm.stl)

All models are **16 × 16 × 16 mm** cubes with **2.5 mm rounded edges and
corners**, the pillow shape of ordinary Boggle dice, and **0.6 mm recessed
lettering**. The recess depth is measured normal to the surface, so a glyph
that reaches onto the rounding is still cut to full depth. The special face is
engraved on the top. Ordinary letters are **DejaVu Sans Bold** with an 8.6 mm
cap height. `[AE]` and `[RST]` use the same typeface with letter spacing
tightened to 0.85 of the font default; each spans 13.5 mm of the 16 mm face,
with brackets 6.4 mm tall on `[AE]` and 4.9 mm on `[RST]`. `+` and `*` are
built from 2.2 mm bars, the stem width of the bold letters, 9 mm tip to tip;
`*` has six arms, so both operators read the same from every side of the
table. STL coordinates use millimetres. The bottom face is at Z=0 within STL
float precision, ready to place on a slicer's build plate.

| Face | `[AE]` die | `[RST]` die | `+` die | `*` die |
| --- | --- | --- | --- | --- |
| Top (+Z) | `[AE]` | `[RST]` | `+` | `*` |
| Front (−Y) | A | A | E | D |
| Right (+X) | A | O | I | I |
| Back (+Y) | E | O | N | S |
| Left (−X) | G | T | S | T |
| Bottom (−Z) | N | W | U | Y |

These designs put the special face on **one of six faces** of each die, rather
than guaranteeing a special tile on every board. Used together they replace
standard dice 1, 5, 9, and 11.

![All six exterior views of each actual STL](face_layout.png)

The dark lettering in the preview represents recessed geometry. Color is not
stored in STL; the print will use your chosen material. The recesses can be
paint-filled for contrast.

## Measured effect of the four-die set

A paired run of 1,000 rolls with seed `20261128` uses the same rolls for the
ordinary dice and the printed set, so a board changes only where a special
face comes up. `python3 generate_words.py --boards 1000 --seed 20261128
--dice printed` reproduces the printed-set counts (and `--dice standard` the
ordinary ones). Counts are distinct dictionary words of three or more letters.

| Rolls | Boards | Ordinary mean | Printed mean | Ratio |
| --- | ---: | ---: | ---: | ---: |
| All rolls | 1,000 | 98.9 | 124.1 | 1.25× |
| No special face showing | 474 | 101.1 | 101.1 | 1.00× |
| Exactly one special face | 402 | 97.0 | 129.1 | 1.33× |
| `[AE]` alone | 107 | 99.4 | 129.4 | 1.30× |
| `[RST]` alone | 113 | 82.2 | 129.4 | 1.57× |
| `+` alone | 87 | 110.9 | 116.3 | 1.05× |
| `*` alone | 95 | 99.1 | 140.1 | 1.41× |
| Two or three special faces | 124 | 96.8 | 195.8 | 2.02× |

The medians are 91 (ordinary) and 107 (printed); the 90th percentiles 165 and
211; the richest boards 373 and 665. Thirty-five printed-set boards exceed
300 words against two ordinary boards. Half the rolls are unchanged, a third
get one special face, and one roll in eight gets two or more, which is where
the large boards come from. The single-face rows have only about 100 boards
each, so their ratios are rough; the main README's guaranteed-tile study
measures each rule on 1,000 boards. Word count measures opportunity, not
difficulty; timed play is still the real test.

## Regenerating the files

The editable [OpenSCAD source](regex_dice.scad) sets the cube size, rounding,
engraving depth, font, glyph sizes, and the face table. Generate the supplied
files using OpenSCAD and the **DejaVu Sans Bold** font:

```bash
openscad --hardwarnings --export-format binstl -o dice/regex_die_ae_16mm.stl dice/regex_dice.scad
openscad --hardwarnings --export-format binstl -D 'wildcard="[RST]"' -o dice/regex_die_rst_16mm.stl dice/regex_dice.scad
openscad --hardwarnings --export-format binstl -D 'wildcard="+"' -o dice/regex_die_plus_16mm.stl dice/regex_dice.scad
openscad --hardwarnings --export-format binstl -D 'wildcard="*"' -o dice/regex_die_star_16mm.stl dice/regex_dice.scad
```

For another size, set `die_size` in the source or add `-D 'die_size=18'` to
the export command. Lettering scales with die size; rounding and engraving
depth stay at their specified millimetre values. Match the die size to the
clearance in your actual tray. Glyphs must stay clear of the corner spheres,
where the uniform-depth engraving floor does not exist; the preview sheet
shows any glyph that reaches too far.

All four final STLs pass the independent [mesh validator](validate_stl.py):
one connected watertight surface, consistent triangle winding, positive
volume, no degenerate triangles, and 16 mm bounds within export precision. The
[validation report](mesh_validation.json) includes hashes of the checked files.
The six-face preview is rasterized directly from the exported triangles; it
marks as dark any surface recessed below the ideal rounded body, and all
inscriptions were visually checked from outside the cube.

```bash
python3 dice/validate_stl.py dice/regex_die_*_16mm.stl --output dice/mesh_validation.json
python3 dice/preview_dice.py
```

Validation uses Python's standard library. Preview generation additionally
uses NumPy and Matplotlib, and reads the size parameters from the OpenSCAD
source. No physical print has been tested.
