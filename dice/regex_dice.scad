// Regex Boggle replacement die. Dimensions are millimetres.
// Change wildcard to "[RST]", or override with openscad -D.
// [AE] replaces one E on standard die 1 (AAEEGN).
// [RST] replaces one T on standard die 5 (AOOTTW), a different physical die.
// Across STANDARD_DIES the face frequencies are R=5, S=6, T=9.

wildcard = "[AE]";
die_size = 16;
edge_radius = 0.8;
engraving_depth = 0.6;
letter_size = 8.5;
wildcard_width = 11.5;
letter_font = "DejaVu Sans:style=Bold";
$fn = 40;

// Keep earlier lowercase selector arguments working, but always engrave
// uppercase glyphs in the same bold typeface as the ordinary Boggle letters.
is_ae = wildcard == "[AE]" || wildcard == "[ae]";
is_rst = wildcard == "[RST]" || wildcard == "[rst]";
wildcard_label = is_ae ? "[AE]" : "[RST]";

// In order: front (-Y), right (+X), back (+Y), left (-X), bottom (-Z).
// The wildcard is always on top (+Z).
ordinary_faces = is_ae
    ? ["A", "A", "E", "G", "N"]
    : ["A", "O", "O", "T", "W"];

assert(die_size >= 12, "Use a die at least 12 mm across for readable lettering");
assert(edge_radius > 0 && edge_radius < die_size / 4);
assert(engraving_depth > 0 && engraving_depth < edge_radius);
assert(is_ae || is_rst);

module rounded_body() {
    minkowski() {
        cube(die_size - 2 * edge_radius, center = true);
        // Normalize the tessellated sphere's bounding box: OpenSCAD's sampled
        // sphere otherwise makes the final die slightly undersized and floats
        // its base a few microns above the build plate.
        resize([2 * edge_radius, 2 * edge_radius, 2 * edge_radius])
            sphere(r = edge_radius);
    }
}

module face_cut(label, rotation, is_wildcard = false) {
    // Local +Z points OUT of the face. Only proper rotations are used, so
    // every inscription reads correctly from outside, including the bottom.
    rotate(rotation)
        translate([0, 0, die_size / 2 - engraving_depth])
            linear_extrude(height = engraving_depth + 0.2, convexity = 10)
                if (is_wildcard)
                    resize([wildcard_width * die_size / 16, 0], auto = true)
                        text(label, size = 5, font = letter_font,
                             halign = "center", valign = "center", spacing = 1.05);
                else
                    text(label, size = letter_size * die_size / 16,
                         font = letter_font, halign = "center", valign = "center");
}

module regex_die() {
    // Positive Z sits on the top; the final translation puts the base at Z=0.
    translate([0, 0, die_size / 2])
        difference() {
            rounded_body();
            face_cut(wildcard_label, [0, 0, 0], true);    // top
            face_cut(ordinary_faces[4], [180, 0, 0]);    // bottom
            face_cut(ordinary_faces[0], [90, 0, 0]);     // front (-Y)
            face_cut(ordinary_faces[1], [90, 0, 90]);    // right (+X)
            face_cut(ordinary_faces[2], [90, 0, 180]);   // back (+Y)
            face_cut(ordinary_faces[3], [90, 0, 270]);   // left (-X)
        }
}

regex_die();
