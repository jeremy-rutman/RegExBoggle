"""Render all six exterior faces directly from the exported STL geometry.

Run ``MPLCONFIGDIR=/tmp/regex-boggle-mpl python3 dice/preview_dice.py``.
NumPy and Matplotlib are optional preview dependencies; STL generation and
validation do not require them. Dark marks are surfaces recessed below the
ideal rounded body, not a text overlay, so a glyph that reaches onto the
rounded edge still shows. Views use outward-facing bases, including the bottom.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

import numpy as np

from validate_stl import read_stl

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from generate_words import PRINTED_FACES, STANDARD_DIES  # noqa: E402


FACES = (
    ("Top (+Z)", (1, 0, 0), (0, 1, 0)),
    ("Front (−Y)", (1, 0, 0), (0, 0, 1)),
    ("Right (+X)", (0, 1, 0), (0, 0, 1)),
    ("Back (+Y)", (-1, 0, 0), (0, 0, 1)),
    ("Left (−X)", (0, -1, 0), (0, 0, 1)),
    ("Bottom (−Z)", (1, 0, 0), (0, -1, 0)),
)

STL_NAMES = {"[AE]": "ae", "[RST]": "rst", "+": "plus", "*": "star"}
SCAD_PARAMETERS = {"die_size": 16.0, "edge_radius": 2.5, "engraving_depth": 0.6}


def printed_dice() -> list[tuple[str, str, tuple[str, ...]]]:
    """(STL name, row title, six face labels) for each printable die.

    Face order matches regex_dice.scad: the special face on top, then the
    remaining standard faces in die order on front, right, back, left, bottom.
    """
    rows = []
    for special, (index, removed) in PRINTED_FACES.items():
        remaining = list(STANDARD_DIES[index])
        remaining.remove(removed)
        title = f"{special}: replaces {removed} on die {index + 1} ({''.join(STANDARD_DIES[index])})"
        rows.append((STL_NAMES[special], title, (special, *remaining)))
    return rows


def scad_parameters(path: Path) -> dict[str, float]:
    """Read the numeric size parameters from the OpenSCAD source, if present."""
    values = dict(SCAD_PARAMETERS)
    if path.is_file():
        source = path.read_text(encoding="utf-8")
        for name in values:
            match = re.search(rf"^{name}\s*=\s*([0-9.]+)\s*;", source, re.MULTILINE)
            if match:
                values[name] = float(match.group(1))
    return values


def rounded_surface_height(x, y, *, size: float, radius: float):
    """Height of the ideal rounded cube above the view plane at (x, y).

    Returns -inf outside the silhouette. The second value is the squared
    distance from the edge/corner sphere centres as a fraction of radius²,
    which is zero on the flat and one at the silhouette.
    """
    core = size / 2 - radius
    dx = np.maximum(np.abs(x) - core, 0)
    dy = np.maximum(np.abs(y) - core, 0)
    fraction = (dx ** 2 + dy ** 2) / radius ** 2
    height = core + np.sqrt(np.clip(1 - fraction, 0, None)) * radius
    return np.where(fraction < 1, height, -np.inf), fraction


def depth_image(triangles: np.ndarray, right, up, *, size: float, radius: float,
                depth_mm: float, resolution: int = 400):
    """Orthographic z-buffer of the nearest outward-facing triangle surfaces."""
    center = (triangles.min(axis=(0, 1)) + triangles.max(axis=(0, 1))) / 2
    vertices = triangles - center
    right, up = np.asarray(right, dtype=float), np.asarray(up, dtype=float)
    normal = np.cross(right, up)
    basis = np.column_stack((right, up, normal))
    projected = vertices @ basis
    face_normals = np.cross(projected[:, 1] - projected[:, 0],
                            projected[:, 2] - projected[:, 0])
    visible = face_normals[:, 2] > 1e-9
    projected, face_normals = projected[visible], face_normals[visible]
    half_size = np.max(np.abs(vertices))
    extent = half_size * 1.075
    scale = (resolution - 1) / (2 * extent)
    pixel_triangles = projected.copy()
    pixel_triangles[:, :, :2] = (projected[:, :, :2] + extent) * scale
    depth = np.full((resolution, resolution), -np.inf)
    normal_shade = np.zeros_like(depth)
    light = np.array([-0.25, 0.40, 1.0])
    light /= np.linalg.norm(light)

    for triangle, face_normal in zip(pixel_triangles, face_normals):
        low = np.maximum(np.floor(triangle[:, :2].min(axis=0)).astype(int), 0)
        high = np.minimum(np.ceil(triangle[:, :2].max(axis=0)).astype(int), resolution - 1)
        if np.any(low > high):
            continue
        x0, y0 = low
        x1, y1 = high
        yy, xx = np.mgrid[y0:y1 + 1, x0:x1 + 1]
        a, b, c = triangle
        denominator = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(denominator) < 1e-12:
            continue
        wa = ((b[1] - c[1]) * (xx - c[0]) + (c[0] - b[0]) * (yy - c[1])) / denominator
        wb = ((c[1] - a[1]) * (xx - c[0]) + (a[0] - c[0]) * (yy - c[1])) / denominator
        wc = 1 - wa - wb
        inside = (wa >= -1e-8) & (wb >= -1e-8) & (wc >= -1e-8)
        surface = wa * a[2] + wb * b[2] + wc * c[2]
        window = depth[y0:y1 + 1, x0:x1 + 1]
        nearer = inside & (surface > window)
        window[nearer] = surface[nearer]
        unit_normal = face_normal / np.linalg.norm(face_normal)
        shade = 0.6 + 0.4 * max(0, np.dot(unit_normal, light))
        normal_shade[y0:y1 + 1, x0:x1 + 1][nearer] = shade

    exists = np.isfinite(depth)
    # Compare the measured depth with the ideal rounded body rather than a flat
    # plane, so the rounded border stays light and engraving on it stays dark.
    coordinates = np.arange(resolution) / scale - extent
    xx, yy = np.meshgrid(coordinates, coordinates)
    ideal, fraction = rounded_surface_height(xx, yy, size=size, radius=radius)
    gentle = fraction < 0.85  # Ignore the near-vertical silhouette band.
    recess = np.zeros_like(depth)
    measurable = exists & gentle & np.isfinite(ideal)
    tolerance = 0.05
    recess[measurable] = np.clip((ideal[measurable] - depth[measurable] - tolerance)
                                 / (depth_mm - tolerance), 0, 1)
    surface_color = np.array([0.86, 0.91, 0.96])
    cut_color = np.array([0.12, 0.22, 0.31])
    colors = np.ones((resolution, resolution, 3))
    colors[exists] = (surface_color[None, :] * (1 - recess[exists, None])
                      + cut_color[None, :] * recess[exists, None])
    colors[exists] *= normal_shade[exists, None]
    return colors, (-extent, extent, -extent, extent)


def render_sheet(directory: Path, output: Path, *, size: float, radius: float,
                 depth_mm: float, resolution: int = 400):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    dice = printed_dice()
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11})
    figure, axes = plt.subplots(len(dice), 6, figsize=(16, 2.9 * len(dice) + 1.6))
    figure.patch.set_facecolor("white")
    figure.subplots_adjust(left=0.035, right=0.985, top=0.865, bottom=0.06,
                           wspace=0.09, hspace=0.42)
    for row, (kind, title, labels) in enumerate(dice):
        path = directory / f"regex_die_{kind}_{size:g}mm.stl"
        triangles = np.asarray(read_stl(path), dtype=float)
        for column, ((direction, right, up), label) in enumerate(zip(FACES, labels)):
            view, extent = depth_image(triangles, right, up, size=size, radius=radius,
                                       depth_mm=depth_mm, resolution=resolution)
            axis = axes[row, column]
            axis.imshow(view, origin="lower", extent=extent, interpolation="antialiased")
            axis.set_title(f"{direction}: {label}", fontsize=11, color="#24313e", pad=7)
            axis.set_axis_off()
        axes[row, 0].text(-0.02, 1.20, title, transform=axes[row, 0].transAxes,
                          color="#24313e", fontsize=15, weight="bold", ha="left")
    figure.text(0.035, 0.965, "Regex Boggle dice · six-face geometry check",
                fontsize=21, weight="bold", color="#24313e")
    figure.text(0.035, 0.93,
                f"{size:g} mm cubes · {radius:g} mm rounded edges and corners · "
                f"{depth_mm:g} mm engraved lettering · millimetres",
                fontsize=12, color="#546372")
    figure.text(0.035, 0.018,
                "Orthographic exterior views of the actual STL triangles. Dark marks are "
                "geometry recessed below the ideal rounded body; no surface text overlays.",
                fontsize=10, color="#546372")
    output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output, dpi=180, facecolor="white")
    plt.close(figure)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--resolution", type=int, default=400)
    parser.add_argument("--size", type=float, help="die size in mm; default from regex_dice.scad")
    parser.add_argument("--edge-radius", type=float, help="default from regex_dice.scad")
    parser.add_argument("--engraving-depth", type=float, help="default from regex_dice.scad")
    args = parser.parse_args()
    if args.resolution < 32:
        parser.error("--resolution must be at least 32")
    defaults = scad_parameters(args.directory / "regex_dice.scad")
    size = args.size if args.size is not None else defaults["die_size"]
    radius = args.edge_radius if args.edge_radius is not None else defaults["edge_radius"]
    depth_mm = (args.engraving_depth if args.engraving_depth is not None
                else defaults["engraving_depth"])
    if size <= 0 or not 0 < radius < size / 2 or not 0 < depth_mm < radius:
        parser.error("need 0 < engraving depth < edge radius < half the die size")
    output = args.output or args.directory / "face_layout.png"
    print(render_sheet(args.directory, output, size=size, radius=radius,
                       depth_mm=depth_mm, resolution=args.resolution))


if __name__ == "__main__":
    main()
