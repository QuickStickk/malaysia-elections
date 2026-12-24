#!/usr/bin/env python3
"""Write data/build/index.json: the catalogue the browser uses to populate pickers.

Run after build_data.py. Reads only the compiled files in data/build/, so the
index always matches what is actually published.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "data" / "build"

REGION = {"sabah": "sabah", "sarawak": "sarawak", "singapore": "singapore"}


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def summarise(path: Path) -> dict:
    doc = read(path)
    rows = doc["rows"]
    return {
        "year": int(doc["year"]),
        "seats": len(rows),
        "file": path.relative_to(BUILD).as_posix(),
    }


def main() -> None:
    catalogue = {item["year"]: item for item in read(ROOT / "data" / "federal" / "elections.json")}
    federal = []
    for path in sorted((BUILD / "federal").glob("[0-9]*.json")):
        entry = summarise(path)
        entry["label"] = catalogue.get(entry["year"], {}).get("label", f"{entry['year']} federal election")
        federal.append(entry)

    states = []
    for item in read(ROOT / "data" / "states" / "manifest.json"):
        slug = item["slug"]
        folder = BUILD / "states" / slug
        if not folder.is_dir():
            continue
        labels = {int(d["year"]): d.get("label") for d in item["datasets"]}
        elections = []
        for path in sorted(folder.glob("[0-9]*.json")):
            entry = summarise(path)
            entry["label"] = labels.get(entry["year"]) or f"{entry['year']} state election"
            elections.append(entry)
        if elections:
            states.append({
                "name": item["name"],
                "slug": slug,
                "region": REGION.get(slug, "peninsular"),
                "elections": elections,
            })

    out = BUILD / "index.json"
    out.write_text(json.dumps({"schemaVersion": 1, "federal": federal, "states": states},
                              ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
    print(f"Wrote {out.relative_to(ROOT)}: {len(federal)} federal, {len(states)} states")


if __name__ == "__main__":
    main()
