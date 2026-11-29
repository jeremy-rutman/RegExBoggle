// Regex Boggle replacement dice. Dimensions are millimetres.
// Select a die with -D 'wildcard="[RST]"' (also "[AE]", "+", "*").
//
// Four different standard dice each lose one face. E and T are the most
// frequent faces in generate_words.STANDARD_DIES (11 and 9 of 96 faces), so
// every special face replaces an E or a T, on a die that keeps another copy.
// The Python table generate_words.PRINTED_FACES must match `dice` below; the
// unit tests cross-check this file against it.

wildcard = "[AE]";
die_size = 16;
edge_radius = 2.5;        // Boggle-style pillow rounding of edges and corners.
engraving_depth = 0.6;    // Measured normal to the surface, on flats and curves.
letter_size = 8.5;        // OpenSCAD text size of ordinary letters on a 16 mm die.
class_width = 13.5;       // Overall width of a bracketed class such as [RST].
class_spacing = 0.85;     // Letter advance inside a class; 1 is the font default.
operator_size = 9;        // Tip-to-tip size of a lone + or *.
operator_stroke = 2.2;    // Bar width of + and *; the stem of the bold letters.
letter_font = "DejaVu Sans:style=Bold";
$fn = 64;

// Special face, 1-based standard die, removed face, remaining faces in the
// order front (-Y), right (+X), back (+Y), left (-X), bottom (-Z).
// The special face is always on top (+Z).
dice = [
    ["[AE]",  1,  "E", ["A", "A", "E", "G", "N"]],
    ["[RST]", 5,  "T", ["A", "O", "O", "T", "W"]],
    ["+",     11, "E", ["E", "I", "N", "S", "U"]],
    ["*",     9,  "T", ["D", "I", "S", "T", "Y"]],
];

// Keep earlier lowercase selector arguments working; glyphs are uppercase.
label = wildcard == "[ae]" ? "[AE]" : wildcard == "[rst]" ? "[RST]" : wildcard;
selected = [for (row = dice) if (row[0] == label) row];
assert(len(selected) == 1, str("Unknown wildcard ", wildcard, "; use one of ",
                               [for (row = dice) row[0]]));
ordinary_faces = selected[0][3];

assert(die_size >= 12, "Use a die at least 12 mm across for readable lettering");
assert(edge_radius > 0 && edge_radius < die_size / 4);
assert(engraving_depth > 0 && engraving_depth < edge_radius);
assert(class_width < die_size && operator_size < die_size);
assert(operator_stroke > 0 && operator_stroke < operator_size / 3);

// A cube of `size` with every edge and corner rounded to `radius`.
module rounded_box(size, radius) {
    minkowski() {
        cube(size - 2 * radius, center = true);
        // Normalize the tessellated sphere's bounding box: OpenSCAD's sampled
        // sphere otherwise makes the die slightly undersized and floats its
        // base a few microns above the build plate.
        resize([2 * radius, 2 * radius, 2 * radius]) sphere(r = radius);
    }
}

module body() {
    rounded_box(die_size, edge_radius);
}

// The body offset inward by the engraving depth: same cube core, smaller
// sphere. Every engraving floor lies on this surface.
module engraving_floor() {
    rounded_box(die_size - 2 * engraving_depth, edge_radius - engraving_depth);
}

// Postfix operators are drawn from bars rather than font glyphs: the font's
// asterisk sits high in its em box, so text() centring would push it onto
// the rounded edge. Bars are exactly centred and read the same from any side
// of the table: + has four arms, * has six.
module operator_shape(symbol, size, stroke) {
    if (symbol == "+")
        for (angle = [0, 90])
            rotate(angle) square([stroke, size], center = true);
    else if (symbol == "*")
        for (angle = [0, 60, 120])
            rotate(angle) square([stroke, size], center = true);
    else
        assert(false, str("No drawing for operator ", symbol));
}

module face_shape(text_label, is_wildcard = false) {
    scale_factor = die_size / 16;
    if (is_wildcard && len(text_label) > 1)
        resize([class_width * scale_factor, 0], auto = true)
            text(text_label, size = 5, font = letter_font, halign = "center",
                 valign = "center", spacing = class_spacing);
    else if (is_wildcard)
        operator_shape(text_label, operator_size * scale_factor,
                       operator_stroke * scale_factor);
    else
        text(text_label, size = letter_size * scale_factor, font = letter_font,
             halign = "center", valign = "center");
}

// A prism of the glyph, from inside the engraving floor out past the surface.
// Local +Z points OUT of the face. Only proper rotations are used, so every
// inscription reads correctly from outside, including the bottom.
// Glyphs must stay clear of the corner spheres, where the floor is absent;
// the preview sheet shows any glyph that reaches too far.
module face_prism(text_label, rotation, is_wildcard = false) {
    rotate(rotation)
        translate([0, 0, die_size / 2 - edge_radius])
            linear_extrude(height = edge_radius + 1, convexity = 10)
                face_shape(text_label, is_wildcard);
}

module glyph_prisms() {
    face_prism(label, [0, 0, 0], true);           // top (+Z)
    face_prism(ordinary_faces[4], [180, 0, 0]);   // bottom (-Z)
    face_prism(ordinary_faces[0], [90, 0, 0]);    // front (-Y)
    face_prism(ordinary_faces[1], [90, 0, 90]);   // right (+X)
    face_prism(ordinary_faces[2], [90, 0, 180]);  // back (+Y)
    face_prism(ordinary_faces[3], [90, 0, 270]);  // left (-X)
}

module regex_die() {
    // Cutting the prisms deep and refilling with the offset body leaves every
    // glyph recessed by exactly engraving_depth, even across the rounding.
    // The final translation puts the base at Z=0 for a slicer's build plate.
    translate([0, 0, die_size / 2])
        union() {
            difference() {
                body();
                glyph_prisms();
            }
            engraving_floor();
        }
}

regex_die();
