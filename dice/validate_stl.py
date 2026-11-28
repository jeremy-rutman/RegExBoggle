"""Validate closed, printable dice meshes without third-party dependencies.

Usage: python3 dice/validate_stl.py dice/*.stl --output dice/mesh_validation.json
STL has no units: dimensions are interpreted as millimetres here.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import re
import struct


def read_stl(path: Path) -> list[tuple[tuple[float, float, float], ...]]:
    """Read triangle vertices from either standard binary or ASCII STL."""
    data = path.read_bytes()
    if len(data) >= 84:
        count = struct.unpack_from("<I", data, 80)[0]
        if len(data) == 84 + count * 50:
            triangles = []
            for index in range(count):
                values = struct.unpack_from("<12fH", data, 84 + 50 * index)
                if not all(math.isfinite(value) for value in values[:12]):
                    raise ValueError(f"Nonfinite STL data in triangle {index}")
                triangles.append(tuple(tuple(values[start:start + 3])
                                       for start in (3, 6, 9)))
            return triangles
    try:
        source = data.decode("ascii")
    except UnicodeDecodeError as error:
        raise ValueError("Not a standard binary or ASCII STL") from error
    vertices = [tuple(map(float, match)) for match in re.findall(
        r"(?im)^\s*vertex\s+(\S+)\s+(\S+)\s+(\S+)\s*$", source)]
    facets = len(re.findall(r"(?im)^\s*facet\s+normal\b", source))
    if not source.lstrip().lower().startswith("solid") or len(vertices) != facets * 3:
        raise ValueError("Malformed ASCII STL triangle records")
    if not all(math.isfinite(value) for vertex in vertices for value in vertex):
        raise ValueError("Nonfinite STL vertex coordinates")
    return [tuple(vertices[start:start + 3]) for start in range(0, len(vertices), 3)]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def inspect_stl(path: Path, *, size: float = 16.0,
                tolerance: float = 1e-5) -> dict:
    triangles = read_stl(path)
    if not triangles:
        raise ValueError("STL contains no triangles")
    errors = []
    vertex_ids = {}
    edge_faces = defaultdict(list)
    degenerate = 0
    signed_volume = 0.0
    minimum = [math.inf] * 3
    maximum = [-math.inf] * 3
    parent = list(range(len(triangles)))

    def find(item):
        while parent[item] != item:
            parent[item] = parent[parent[item]]
            item = parent[item]
        return item

    for face, points in enumerate(triangles):
        ids = []
        for vertex in points:
            key = tuple(round(value / tolerance) for value in vertex)
            if key not in vertex_ids:
                vertex_ids[key] = len(vertex_ids)
            ids.append(vertex_ids[key])
            for axis in range(3):
                minimum[axis] = min(minimum[axis], vertex[axis])
                maximum[axis] = max(maximum[axis], vertex[axis])
        a, b, c = points
        ab = tuple(y - x for x, y in zip(a, b))
        ac = tuple(y - x for x, y in zip(a, c))
        area_vector = cross(ab, ac)
        if len(set(ids)) != 3 or sum(value * value for value in area_vector) <= tolerance ** 4:
            degenerate += 1
        signed_volume += sum(x * y for x, y in zip(a, cross(b, c))) / 6.0
        for start, end in zip(ids, ids[1:] + ids[:1]):
            key = (min(start, end), max(start, end))
            direction = 1 if start < end else -1
            edge_faces[key].append((face, direction))

    boundary_edges = sum(len(incidences) == 1 for incidences in edge_faces.values())
    nonmanifold_edges = sum(len(incidences) > 2 for incidences in edge_faces.values())
    winding_errors = sum(len(incidences) == 2 and incidences[0][1] == incidences[1][1]
                         for incidences in edge_faces.values())
    for incidences in edge_faces.values():
        if len(incidences) > 1:
            first = find(incidences[0][0])
            for face, _ in incidences[1:]:
                root = find(face)
                parent[root] = first
    components = len({find(face) for face in range(len(triangles))})
    dimensions = [high - low for low, high in zip(minimum, maximum)]
    if degenerate:
        errors.append(f"{degenerate} degenerate triangles")
    if boundary_edges or nonmanifold_edges:
        errors.append(f"Open/nonmanifold surface: {boundary_edges} boundary edges, "
                      f"{nonmanifold_edges} edges with more than two incident faces")
    if winding_errors:
        errors.append(f"{winding_errors} inconsistently oriented shared edges")
    if components != 1:
        errors.append(f"Expected one connected surface, found {components}")
    if not (0 < signed_volume <= size ** 3 + tolerance):
        errors.append(f"Implausible or inward volume: {signed_volume:g} mm^3")
    if any(abs(dimension - size) > tolerance * 10 for dimension in dimensions):
        errors.append(f"Expected {size:g} mm cube bounds, got {dimensions}")
    if abs(minimum[2]) > tolerance * 10:
        errors.append(f"Expected print bed z=0, found z={minimum[2]:g}")
    return {
        "file": path.name,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "valid": not errors,
        "triangles": len(triangles),
        "welded_vertices": len(vertex_ids),
        "edges": len(edge_faces),
        "euler_characteristic": len(vertex_ids) - len(edge_faces) + len(triangles),
        "boundary_edges": boundary_edges,
        "nonmanifold_edges": nonmanifold_edges,
        "winding_errors": winding_errors,
        "degenerate_triangles": degenerate,
        "surface_components": components,
        "bounds_mm": [minimum, maximum],
        "dimensions_mm": dimensions,
        "signed_volume_mm3": signed_volume,
        "errors": errors,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs="+")
    parser.add_argument("--size", type=float, default=16.0)
    parser.add_argument("--tolerance", type=float, default=1e-5)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.size <= 0 or args.tolerance <= 0:
        parser.error("size and tolerance must be positive")
    results = []
    for path in args.paths:
        try:
            results.append(inspect_stl(path, size=args.size, tolerance=args.tolerance))
        except (OSError, ValueError) as error:
            results.append({"file": path.name, "valid": False, "errors": [str(error)]})
    report = {"units": "mm", "expected_size_mm": args.size,
              "vertex_weld_tolerance_mm": args.tolerance,
              "limitations": "Topology checks do not establish glyph readability, "
                             "printer fit, print settings, or statistical balance.",
              "all_valid": all(item["valid"] for item in results),
              "meshes": results}
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    for item in results:
        if item["valid"]:
            print(f"PASS {item['file']}: {item['triangles']} triangles, "
                  f"one watertight surface, volume={item['signed_volume_mm3']:.3f} mm^3")
        else:
            print(f"FAIL {item['file']}: {'; '.join(item['errors'])}")
    raise SystemExit(0 if report["all_valid"] else 1)


if __name__ == "__main__":
    main()
