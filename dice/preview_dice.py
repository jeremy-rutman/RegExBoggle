"""Render all six exterior faces directly from the exported STL geometry.

Run ``MPLCONFIGDIR=/tmp/regex-boggle-mpl python3 dice/preview_dice.py``.
NumPy and Matplotlib are optional preview dependencies; STL generation and
validation do not require them. Dark marks are recessed surfaces in the STL,
not a text overlay. Views use outward-facing bases, including the bottom.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

from validate_stl import read_stl


FACES = (
    ("Top (+Z)", (1, 0, 0), (0, 1, 0)),
    ("Front (−Y)", (1, 0, 0), (0, 0, 1)),
    ("Right (+X)", (0, 1, 0), (0, 0, 1)),
    ("Back (+Y)", (-1, 0, 0), (0, 0, 1)),
    ("Left (−X)", (0, -1, 0), (0, 0, 1)),
    ("Bottom (−Z)", (1, 0, 0), (0, -1, 0)),
)

DICE = (
    ("ae", "[ae]: replaces E on die 1", ("[ae]", "A", "A", "E", "G", "N")),
    ("rst", "[rst]: replaces T on die 5", ("[rst]", "A", "O", "O", "T", "W")),
)


def depth_image(triangles: np.ndarray, right, up, *, resolution: int = 400):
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
    # A depth map intentionally reveals even a straight-on recess floor.
    recess = np.zeros_like(depth)
    recess[exists] = np.clip((half_size - depth[exists]) / 0.6, 0, 1)
    surface_color = np.array([0.86, 0.91, 0.96])
    cut_color = np.array([0.12, 0.22, 0.31])
    colors = np.ones((resolution, resolution, 3))
    colors[exists] = (surface_color[None, :] * (1 - recess[exists, None])
                      + cut_color[None, :] * recess[exists, None])
    colors[exists] *= normal_shade[exists, None]
    return colors, (-extent, extent, -extent, extent)


def render_sheet(directory: Path, output: Path, *, resolution: int = 400):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11})
    figure, axes = plt.subplots(2, 6, figsize=(16, 6.4))
    figure.patch.set_facecolor("white")
    figure.subplots_adjust(left=0.035, right=0.985, top=0.77, bottom=0.13,
                           wspace=0.09, hspace=0.40)
    for row, (kind, title, labels) in enumerate(DICE):
        path = directory / f"regex_die_{kind}_16mm.stl"
        triangles = np.asarray(read_stl(path), dtype=float)
        for column, ((direction, right, up), label) in enumerate(zip(FACES, labels)):
            view, extent = depth_image(triangles, right, up, resolution=resolution)
            axis = axes[row, column]
            axis.imshow(view, origin="lower", extent=extent, interpolation="antialiased")
            axis.set_title(f"{direction}: {label}", fontsize=11, color="#24313e", pad=7)
            axis.set_axis_off()
        axes[row, 0].text(-0.02, 1.20, title, transform=axes[row, 0].transAxes,
                          color="#24313e", fontsize=15, weight="bold", ha="left")
    figure.text(0.035, 0.95, "Regex Boggle dice · six-face geometry check",
                fontsize=21, weight="bold", color="#24313e")
    figure.text(0.035, 0.885,
                "16 mm cubes · 0.8 mm rounded edges · 0.6 mm engraved lettering · millimetres",
                fontsize=12, color="#546372")
    figure.text(0.035, 0.035,
                "Orthographic exterior views of the actual STL triangles. Dark marks are recessed geometry; no surface text overlays.",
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
    args = parser.parse_args()
    if args.resolution < 32:
        parser.error("--resolution must be at least 32")
    output = args.output or args.directory / "face_layout.png"
    print(render_sheet(args.directory, output, resolution=args.resolution))


if __name__ == "__main__":
    main()
