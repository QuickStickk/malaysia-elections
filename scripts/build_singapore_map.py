#!/usr/bin/env python3
"""Build the ESTIMATED Singapore 1963 layers from committed sources (no network).

Seat shapes: data/boundaries/local/singapore-1963-source.svg, "Map of the results of the
1963 Singaporean general election" by FelipeRev (Wikimedia Commons), CC BY-SA 4.0.
The drawing is not georeferenced: the main island is stretched to the bounding box of the
Natural Earth outline (public domain), and the city-centre seats, drawn in an enlarged
inset, are scaled back into the gap left for them. Positions are approximate.
"""
from __future__ import annotations

import csv
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / "data" / "boundaries" / "local"
ALIASES = {"CHUA CHU KANG": "CHOA CHU KANG"}  # drawing spelling -> results spelling
TOKEN = re.compile(r"[a-zA-Z]|[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?")


def transform(text):
    """Affine (a, b, c, d, e, f) for the only two transform forms the drawing uses."""
    if not text:
        return (1, 0, 0, 1, 0, 0)
    kind, body = re.fullmatch(r"\s*(matrix|translate)\(([^)]*)\)\s*", text).groups()
    n = [float(v) for v in re.split(r"[ ,]+", body.strip())]
    return tuple(n) if kind == "matrix" else (1, 0, 0, 1, n[0], n[1] if len(n) > 1 else 0)


def apply(m, p):
    a, b, c, d, e, f = m
    return (a * p[0] + c * p[1] + e, b * p[0] + d * p[1] + f)


def rings(d):
    """Flatten SVG path data (M L H V C Z, either case) into closed rings."""
    tokens, i = TOKEN.findall(d), 0
    out, ring, pos, start, cmd = [], [], (0.0, 0.0), (0.0, 0.0), ""

    def num():
        nonlocal i
        i += 1
        return float(tokens[i - 1])

    def point(rel):
        x, y = num(), num()
        return (pos[0] + x, pos[1] + y) if rel else (x, y)

    while i < len(tokens):
        if tokens[i].isalpha():
            cmd, i = tokens[i], i + 1
        rel, op = cmd.islower(), cmd.upper()
        if op == "Z":
            if ring:
                out.append(ring)
            ring, pos, cmd = [], start, ""
            continue
        if op != "M" and not ring:
            ring = [pos]
        if op == "M":
            pos = start = point(rel)
            if ring:
                out.append(ring)
            ring, cmd = [pos], "l" if rel else "L"
        elif op == "L":
            pos = point(rel)
            ring.append(pos)
        elif op == "H":
            x = num()
            pos = (pos[0] + x if rel else x, pos[1])
            ring.append(pos)
        elif op == "V":
            y = num()
            pos = (pos[0], pos[1] + y if rel else y)
            ring.append(pos)
        elif op == "C":
            c1, c2, end = point(rel), point(rel), point(rel)
            for k in range(1, 5):
                t = k / 4
                ring.append(tuple(
                    (1 - t) ** 3 * pos[j] + 3 * (1 - t) ** 2 * t * c1[j] + 3 * (1 - t) * t * t * c2[j] + t ** 3 * end[j]
                    for j in (0, 1)))
            pos = end
        else:
            raise SystemExit(f"Unsupported path command {cmd!r}")
    if ring:
        out.append(ring)
    return [r for r in out if len(r) >= 3]


def bbox(points):
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return min(xs), min(ys), max(xs), max(ys)


def fit(src, dst):
    """Map bounding box src onto dst."""
    sx, sy = (dst[2] - dst[0]) / (src[2] - src[0]), (dst[3] - dst[1]) / (src[3] - src[1])
    return lambda p: (dst[0] + (p[0] - src[0]) * sx, dst[1] + (p[1] - src[1]) * sy)


def read_drawing():
    """{element id: rings} in drawing coordinates, plus the seat labels."""
    shapes, labels = {}, {}

    def walk(node, matrices):
        matrices = [*matrices, transform(node.get("transform"))]
        if node.tag.endswith("}path"):
            pts = []
            for ring in rings(node.get("d")):
                for m in reversed(matrices):
                    ring = [apply(m, p) for p in ring]
                pts.append(ring)
            shapes[node.get("id")] = pts
            label = node.get("{http://www.inkscape.org/namespaces/inkscape}label")
            if label:
                labels[node.get("id")] = label
        for child in node:
            walk(child, matrices)

    walk(ET.parse(LOCAL / "singapore-1963-source.svg").getroot(), [])
    return shapes, labels


def normalize(name):
    return re.sub(r"\s+", " ", str(name).strip().upper())


def area(ring):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1])) / 2


def topology(features):
    """Minimal unquantised TopoJSON: one arc per ring, no shared arcs."""
    arcs, geometries = [], []
    for properties, polygons in features:
        refs = []
        for ring in polygons:
            refs.append([[len(arcs)]])
            arcs.append([[round(x, 6), round(y, 6)] for x, y in [*ring, ring[0]]])
        geometries.append({"type": "MultiPolygon", "properties": properties, "arcs": refs})
    return {"type": "Topology", "objects": {"singapore": {"type": "GeometryCollection", "geometries": geometries}},
            "arcs": arcs}


def build():
    """(seat layer, outline layer) as TopoJSON objects."""
    shapes, labels = read_drawing()
    with (ROOT / "data" / "states" / "source" / "singapore-1963.csv").open(encoding="utf-8-sig", newline="") as handle:
        codes = {normalize(row["STATE CONSTITUENCY NAME"]): row["UNIQUE CODE"] for row in csv.DictReader(handle)}
    seats = {ALIASES.get(normalize(label), normalize(label)): shapes[key] for key, label in labels.items()}
    if set(seats) != set(codes):
        raise SystemExit(f"Seat names differ: {sorted(set(seats) ^ set(codes))}")

    frame = bbox(shapes["path1884"][0])  # the inset frame
    inset = {name for name, polys in seats.items()
             if bbox(polys[0])[0] >= frame[0] and bbox(polys[0])[3] <= frame[3]}
    unscale = fit(bbox([p for n in inset for r in seats[n] for p in r]),
                  bbox([p for r in shapes["path1886"] for p in r]))  # the gap left on the main map
    for name in inset:
        seats[name] = [[unscale(p) for p in ring] for ring in seats[name]]

    outline = json.loads((LOCAL / "singapore-outline.json").read_text(encoding="utf-8"))["ring"]
    west, south, east, north = bbox(outline)
    # Main island = the largest ring of every seat except the offshore-only Southern Islands.
    island = [p for n, polys in seats.items() if n != "SOUTHERN ISLANDS"
              for p in max(polys, key=lambda r: abs(area(r)))]
    island_box = bbox(island)
    place = fit(island_box, (west, north, east, south))  # drawing y grows southwards

    names = {ALIASES.get(normalize(v), normalize(v)): v for v in labels.values()}
    features = []
    for name, code in sorted(codes.items(), key=lambda item: item[1]):
        polygons = [[place(p) for p in ring] for ring in seats[name]]
        title = "Choa Chu Kang" if name == "CHOA CHU KANG" else names[name]
        features.append(({"state": "SINGAPORE", "code_dun": code, "dun": title}, polygons))
    island_only = [({"state": "SINGAPORE", "code_parlimen": "SG", "parlimen": "Singapore"}, [outline[:-1]])]
    return topology(features), topology(island_only)


OUTPUTS = ("singapore_1963_dun.topojson", "singapore_1964_parlimen.topojson")


def main():
    for filename, document in zip(OUTPUTS, build()):
        (LOCAL / filename).write_text(json.dumps(document, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
        print(f"Wrote {filename}")


if __name__ == "__main__":
    main()
