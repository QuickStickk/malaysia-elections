#!/usr/bin/env python3
"""Write SYNTHETIC boundary files for local UI testing only.

The real CC0 maps are fetched by scripts/build_boundaries.py. This script lays
every seat out as a square on a coarse grid inside each region's real lon/lat
extent so the map renderer, joins and pan/zoom can be exercised offline.
Output goes to data/boundaries/assets/ (git-ignored). Never deploy these.
"""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "data" / "build"
OUT = ROOT / "data" / "boundaries" / "assets"
EXTENT = {  # lon0, lon1, lat0, lat1
    "peninsular": (100.1, 104.4, 1.3, 6.6),
    "sabah": (115.2, 119.2, 4.0, 7.2),
    "sarawak": (109.7, 115.6, 0.9, 5.0),
}


def square(lon, lat, w, h):
    ring = [[lon, lat], [lon + w, lat], [lon + w, lat + h], [lon, lat + h], [lon, lat]]
    return ring


def topology(features, name):
    arcs, geoms = [], []
    for props, ring in features:
        arcs.append(ring)
        geoms.append({"type": "Polygon", "arcs": [[len(arcs) - 1]], "properties": props})
    return {"type": "Topology", "arcs": arcs, "objects": {name: {"type": "GeometryCollection", "geometries": geoms}}}


def layout(items, region):
    lon0, lon1, lat0, lat1 = EXTENT[region]
    n = len(items)
    cols = max(1, math.ceil(math.sqrt(n * (lon1 - lon0) / (lat1 - lat0))))
    rows = math.ceil(n / cols)
    w, h = (lon1 - lon0) / cols, (lat1 - lat0) / rows
    for i, item in enumerate(items):
        yield item, square(lon0 + (i % cols) * w, lat0 + (i // cols) * h, w * 0.92, h * 0.92)


def region_of(state):
    s = state.upper()
    return "sabah" if s in ("SABAH",) or "LABUAN" in s else "sarawak" if s == "SARAWAK" else "peninsular"


def main():
    catalogue = json.loads((ROOT / "data/boundaries/catalogue.json").read_text())
    fed = json.loads((BUILD / "federal/2022.json").read_text())["rows"]
    parl = {"peninsular": [], "sabah": [], "sarawak": []}
    for r in fed:
        parl[region_of(r["state"])].append(r)
    dun = {}
    for st in json.loads((BUILD / "index.json").read_text())["states"]:
        if st["slug"] == "singapore":
            continue
        latest = st["elections"][-1]["file"]
        rows = json.loads((BUILD / latest).read_text())["rows"]
        dun[st["name"]] = (region_of(st["name"]), rows)

    OUT.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for kind, regions in catalogue["kinds"].items():
        for region, info in regions.items():
            for year in info["years"]:
                feats = []
                key = f"{region}_{year}_{'parlimen' if kind == 'parliament' else 'dun'}.topojson"
                if info.get("local"):  # committed layers need no synthetic stand-in
                    raw = (ROOT / "data/boundaries/local" / info["local"]).read_text(encoding="utf-8")
                    (OUT / key).write_text(raw)
                    manifest[key] = {"file": key}
                    continue
                if kind == "parliament":
                    items = [({"code_parlimen": r["code"].replace(" ", ""), "parlimen": r["name"], "state": r["state"].upper()}) for r in parl[region]]
                    feats = [(p, ring) for p, ring in layout(items, region)]
                else:
                    items = []
                    for state, (reg, rows) in dun.items():
                        if reg == region:
                            items += [{"code_dun": r["code"].replace(" ", ""), "dun": r["name"], "state": state.upper()} for r in rows]
                    feats = [(p, ring) for p, ring in layout(items, region)]
                (OUT / key).write_text(json.dumps(topology(feats, "fixture")))
                manifest[key] = {"file": key, "featureCount": len(feats), "synthetic": True}
    (ROOT / "data/boundaries/assets-manifest.json").write_text(json.dumps({"assets": manifest}, indent=1))
    print(f"wrote {len(manifest)} synthetic layers")


if __name__ == "__main__":
    main()
