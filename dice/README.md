# Printable regex dice

Two replacements for **different** standard dice in the repository:

| Model | Standard die | Replaced face | New six faces |
| --- | --- | --- | --- |
| `[AE]` | Die 1: `A A E E G N` | One `E` | `A A E [AE] G N` |
| `[RST]` | Die 5: `A O O T T W` | One `T` | `A O O T [RST] W` |

Across all 96 faces of `STANDARD_DIES`, `R` appears **5** times, `S` **6**
times, and `T` **9** times. Thus the `[RST]` wildcard replaces `T`, the most
common of those three letters. Both classes include the letter they replace.

- [Download the [AE] die](regex_die_ae_16mm.stl)
- [Download the [RST] die](regex_die_rst_16mm.stl)

Both models are **16 × 16 × 16 mm**, with nominal **0.8 mm rounded edges** and
**0.6 mm recessed lettering**. The wildcard is engraved on the top face. The
wildcard labels are **`[AE]` and `[RST]` in small uppercase letters**, using
the same bold typeface as the five ordinary uppercase letters. STL coordinates
use millimetres. The bottom face is positioned at Z=0 within STL float precision,
ready to place on a slicer's build plate.

| Face | `[AE]` die | `[RST]` die |
| --- | --- | --- |
| Top (+Z) | `[AE]` | `[RST]` |
| Front (−Y) | A | A |
| Right (+X) | A | O |
| Back (+Y) | E | O |
| Left (−X) | G | T |
| Bottom (−Z) | N | W |

These designs put the wildcard on **one of six faces** of each die, rather
than guaranteeing a wildcard on every board. They can replace standard dice
1 and 5 together. The earlier word-count tables do not measure this exact
two-die configuration.

![All six exterior views of each actual STL](face_layout.png)

The dark lettering in the preview represents recessed geometry. Color is not
stored in STL; the print will use your chosen material. The recesses can be
paint-filled for contrast.

The editable [OpenSCAD source](regex_dice.scad) sets the cube size, rounding,
engraving depth, font, and wildcard. Generate the supplied files using
OpenSCAD and the **DejaVu Sans Bold** font:

```bash
openscad --hardwarnings --export-format binstl -o dice/regex_die_ae_16mm.stl dice/regex_dice.scad
openscad --hardwarnings --export-format binstl -D 'wildcard="[RST]"' -o dice/regex_die_rst_16mm.stl dice/regex_dice.scad
```

For another size, set `die_size` in the source or add `-D 'die_size=18'` to
the export command. Lettering scales with die size; rounding and engraving
depth stay at their specified millimetre values. Match the die size to the
clearance in your actual tray.

Both final STLs pass the independent [mesh validator](validate_stl.py): one
connected watertight surface, consistent triangle winding, positive volume,
no degenerate triangles, and 16 mm bounds within export precision. The
[validation report](mesh_validation.json) includes hashes of the checked files.
The six-face preview is rasterized directly from the exported triangles, and
all inscriptions were visually checked from outside the cube.

```bash
python3 dice/validate_stl.py dice/regex_die_ae_16mm.stl dice/regex_die_rst_16mm.stl --output dice/mesh_validation.json
python3 dice/preview_dice.py
```

Validation uses Python's standard library. Preview generation additionally
uses NumPy and Matplotlib. No physical print has been tested.
