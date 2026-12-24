#!/usr/bin/env python3
"""Fetch, validate and stage the Atlas's CC0 historical boundary snapshots.

The browser receives local TopoJSON files. No external geometry request is made
by the published application. This build step deliberately fails closed: a
missing or malformed source vintage prevents a new deployment.
"""
from __future__ import annotations

import concurrent.futures
import difflib
import hashlib
import json
import math
import os
import re
import shutil
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any

from state_names import canonical_state

ROOT = Path(__file__).resolve().parents[1]
BOUNDARIES = ROOT / "data" / "boundaries"
SIMILAR_NAME_RATIO = 0.6
ASSETS = BOUNDARIES / "assets"
ASSET_MANIFEST = BOUNDARIES / "assets-manifest.json"
BUILD_REPORT = BOUNDARIES / "build-report.json"
MAX_ASSET_BYTES = 30 * 1024 * 1024
TIMEOUT_SECONDS = 60
RETRIES = 3
USER_AGENT = "MalaysiaElectionAtlas/1.0 (+https://github.com/QuickStickk/malaysia-elections)"
JOIN_THRESHOLDS = BOUNDARIES / "join-thresholds.json"

REGION_STATES = {
    "peninsular": {
        "PERLIS", "KEDAH", "KELANTAN", "TERENGGANU", "PULAU PINANG",
        "PERAK", "SELANGOR", "NEGERI SEMBILAN", "MELAKA", "JOHOR", "PAHANG",
        # Federal Territories: the source files write them "WILAYAH PERSEKUTUAN <name>".
        "KUALA LUMPUR", "PUTRAJAYA",
    },
    "sabah": {"SABAH", "LABUAN"},   # Labuan votes with Sabah here; its shape is in the Peninsular files (see labuan_features)
    "sarawak": {"SARAWAK"},
}


def read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8-sig") as handle:
        return json.load(handle)


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def normalize_code(value: Any) -> str:
    raw = re.sub(r"\s+", "", str(value or "").strip().upper())
    match = re.fullmatch(r"P\.?0*(\d+)", raw)
    if match:
        return "P." + str(int(match.group(1))).zfill(3)
    match = re.fullmatch(r"N\.?0*(\d+)", raw)
    if match:
        return "N." + str(int(match.group(1))).zfill(2)
    match = re.fullmatch(r"S\.?0*(\d+)", raw)
    if match:
        return "S" + str(int(match.group(1)))
    return raw


def bare_seat_name(value: Any) -> str:
    """Return a seat-name key; punctuation differences do not change word order."""
    text = str(value or "").strip()
    text = re.sub(r"^(?:NO\.?\s*\d+|[A-Z]\.?\s*\d+)\s*", "", text, flags=re.I)
    text = re.sub(r"[^\w]+", " ", text, flags=re.UNICODE)
    return re.sub(r"\s+", " ", text).strip().upper()


def similar_names(first: str, second: str) -> bool:
    """True when two seat names are plausibly spellings of one name (Kemasik / Kemasek)."""
    a, b = first.replace(" ", ""), second.replace(" ", "")
    return not a or not b or difflib.SequenceMatcher(None, a, b).ratio() >= SIMILAR_NAME_RATIO


def select_vintage(region_config: dict[str, Any], election_year: int) -> tuple[int, bool]:
    years = sorted(int(year) for year in region_config.get("years", []))
    if not years:
        raise ValueError("Boundary region has no published vintages")
    override = region_config.get("vintageFor", {}).get(str(election_year))
    if override:
        return int(override), False
    eligible = [year for year in years if year <= election_year]
    if eligible:
        return eligible[-1], False
    return years[0], True


def geometry_objects(obj: dict[str, Any]) -> list[dict[str, Any]]:
    if obj.get("type") != "GeometryCollection":
        return [obj]
    result: list[dict[str, Any]] = []
    for geometry in obj.get("geometries", []):
        result.extend(geometry_objects(geometry))
    return result


def arc_indices(value: Any):
    if isinstance(value, bool):
        raise ValueError("Boolean found where a TopoJSON arc index was expected")
    if isinstance(value, int):
        yield value
    elif isinstance(value, list):
        for child in value:
            yield from arc_indices(child)
    else:
        raise ValueError("Malformed TopoJSON arc index sequence")


def finite_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def decode_arc(arcs: list[Any], index: int, quantized: bool, cache: dict[int, list[tuple[float, float]]]):
    """Absolute coordinates of one arc (delta-decoded when the topology is quantized)."""
    if index not in cache:
        points: list[tuple[float, float]] = []
        x = y = 0.0
        for point in arcs[index]:
            if quantized:
                x += point[0]
                y += point[1]
            else:
                x, y = point[0], point[1]
            points.append((x, y))
        cache[index] = points
    return cache[index]


def ring_problem(ring: Any, arcs: list[Any], quantized: bool, cache: dict[int, list[tuple[float, float]]]) -> str | None:
    """Why a TopoJSON ring cannot be drawn as a closed, non-degenerate polygon outline, or None."""
    if not isinstance(ring, list) or not ring:
        return "a ring has no arcs"
    points: list[tuple[float, float]] = []
    for encoded in ring:
        if isinstance(encoded, bool) or not isinstance(encoded, int):
            return "a ring references a non-integer arc"
        arc_points = decode_arc(arcs, encoded if encoded >= 0 else ~encoded, quantized, cache)
        if encoded < 0:
            arc_points = arc_points[::-1]
        points.extend(arc_points if not points else arc_points[1:])
    if len(points) < 4:
        return f"a ring has only {len(points)} positions (a closed ring needs 4)"
    if points[0] != points[-1]:
        return "a ring is not closed"
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    if max(xs) == min(xs) or max(ys) == min(ys):
        return "a ring has zero width or height"
    return None


def polygon_problem(
    geometry_type: str, refs: Any, arcs: list[Any], quantized: bool, cache: dict[int, list[tuple[float, float]]]
) -> str | None:
    """None when the geometry yields at least one drawable ring, otherwise the reason it does not."""
    if geometry_type == "Polygon":
        polygons = [refs]
    elif geometry_type == "MultiPolygon":
        polygons = refs
    else:
        return f"unsupported geometry type {geometry_type!r}"
    if not isinstance(polygons, list) or not polygons:
        return "it has no polygons"
    for polygon in polygons:
        if not isinstance(polygon, list) or not polygon:
            return "a polygon has no rings"
        for ring in polygon:
            problem = ring_problem(ring, arcs, quantized, cache)
            if problem:
                return problem
    return None


def validate_topology(topology: Any, kind: str, label: str) -> tuple[str, list[dict[str, Any]]]:
    if not isinstance(topology, dict) or topology.get("type") != "Topology":
        raise ValueError(f"{label}: response is not a Topology object")
    objects = topology.get("objects")
    if not isinstance(objects, dict) or len(objects) != 1:
        raise ValueError(f"{label}: expected exactly one named TopoJSON object")
    object_name, obj = next(iter(objects.items()))
    geometries = geometry_objects(obj)
    if not geometries:
        raise ValueError(f"{label}: topology contains no geometries")

    arcs = topology.get("arcs")
    if not isinstance(arcs, list):
        raise ValueError(f"{label}: topology has no arcs array")
    transform = topology.get("transform")
    if transform is not None:
        if not isinstance(transform, dict):
            raise ValueError(f"{label}: malformed transform")
        scale, translate = transform.get("scale"), transform.get("translate")
        if (
            not isinstance(scale, list) or len(scale) < 2
            or not isinstance(translate, list) or len(translate) < 2
            or not all(finite_number(x) for x in scale[:2] + translate[:2])
        ):
            raise ValueError(f"{label}: transform scale/translate must contain finite coordinate pairs")

    for arc_number, arc in enumerate(arcs):
        if not isinstance(arc, list) or len(arc) < 2:
            raise ValueError(f"{label}: arc {arc_number} has fewer than two coordinates")
        for point in arc:
            if not isinstance(point, list) or len(point) < 2 or not all(finite_number(x) for x in point[:2]):
                raise ValueError(f"{label}: arc {arc_number} contains an invalid coordinate")

    code_field = "code_parlimen" if kind == "parliament" else "code_dun"
    seen: set[tuple[str, str]] = set()
    features: list[dict[str, Any]] = []
    # The map renderer (js/map.js) draws only polygons, so a constituency
    # boundary layer may contain nothing else.
    accepted_geometry_types = {"Polygon", "MultiPolygon"}
    quantized = transform is not None
    decoded: dict[int, list[tuple[float, float]]] = {}

    for index, geometry in enumerate(geometries, start=1):
        if geometry.get("type") not in accepted_geometry_types:
            raise ValueError(f"{label}: feature {index} has unsupported geometry type {geometry.get('type')!r}")
        properties = geometry.get("properties")
        if not isinstance(properties, dict):
            raise ValueError(f"{label}: feature {index} has no properties object")
        code = normalize_code(properties.get(code_field))
        if not code:
            raise ValueError(f"{label}: feature {index} has no {code_field}")
        if kind == "dun":
            state = canonical_state(properties.get("state"))
            if not state:
                raise ValueError(f"{label}: DUN feature {index} has no state property")
        else:
            state = ""
        identity = (state, code)
        if identity in seen:
            raise ValueError(f"{label}: duplicate constituency identifier {identity!r}")
        seen.add(identity)

        refs = geometry.get("arcs")
        if refs is None:
            raise ValueError(f"{label}: feature {index} has no arcs")
        for encoded in arc_indices(refs):
            arc_index = encoded if encoded >= 0 else ~encoded
            if arc_index < 0 or arc_index >= len(arcs):
                raise ValueError(f"{label}: feature {index} references missing arc {encoded}")
        problem = polygon_problem(geometry["type"], refs, arcs, quantized, decoded)
        if problem:
            raise ValueError(f"{label}: feature {index} ({code}) is not drawable: {problem}")
        features.append({"properties": properties, "type": geometry["type"]})

    return object_name, features


def fetch_one(task: tuple[str, int, str, str]) -> dict[str, Any]:
    region, year, kind, endpoint_type = task
    filename = f"{region}_{year}_{endpoint_type}.topojson"
    url = f"https://lake.electiondata.my/maps/delimitations/{filename}"
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    last_error: Exception | None = None
    for attempt in range(RETRIES):
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
                raw = response.read(MAX_ASSET_BYTES + 1)
            if len(raw) > MAX_ASSET_BYTES:
                raise ValueError(f"{filename}: response exceeds {MAX_ASSET_BYTES} bytes")
            topology = json.loads(raw.decode("utf-8-sig"))
            object_name, features = validate_topology(topology, kind, filename)
            return {
                "key": filename,
                "url": url,
                "raw": raw,
                "topology": topology,
                "object": object_name,
                "features": features,
                "sha256": hashlib.sha256(raw).hexdigest(),
                "bytes": len(raw),
                "featureCount": len(features),
                "codeField": "code_parlimen" if kind == "parliament" else "code_dun",
                "kind": kind,
                "region": region,
                "year": year,
            }
        except (OSError, urllib.error.URLError, TimeoutError, json.JSONDecodeError, UnicodeDecodeError, ValueError) as error:
            last_error = error
            if attempt + 1 < RETRIES:
                time.sleep(1 + attempt * 2)
    raise RuntimeError(f"Could not fetch/validate {url}: {last_error}")


def load_local(task: tuple[str, int, str, str], filename: str) -> dict[str, Any]:
    """A layer committed under data/boundaries/local/ instead of downloaded."""
    region, year, kind, _ = task
    path = BOUNDARIES / "local" / filename
    raw = path.read_bytes()
    topology = json.loads(raw.decode("utf-8"))
    object_name, features = validate_topology(topology, kind, filename)
    return {
        "key": filename, "url": path.relative_to(ROOT).as_posix(), "raw": raw, "topology": topology,
        "object": object_name, "features": features, "sha256": hashlib.sha256(raw).hexdigest(),
        "bytes": len(raw), "featureCount": len(features),
        "codeField": "code_parlimen" if kind == "parliament" else "code_dun",
        "kind": kind, "region": region, "year": year,
    }


def feature_code(properties: dict[str, Any], kind: str) -> str:
    fields = ("code_parlimen", "parliamentary_code", "parlimen_code") if kind == "parliament" else ("code_dun", "dun_code")
    for field in fields:
        value = normalize_code(properties.get(field))
        if value:
            return value
    return ""


def feature_name(properties: dict[str, Any], kind: str) -> str:
    fields = ("parlimen", "parliamentary_name", "name") if kind == "parliament" else ("dun", "dun_name", "name")
    for field in fields:
        if properties.get(field):
            return bare_seat_name(properties[field])
    return ""


def feature_state(properties: dict[str, Any]) -> str:
    return canonical_state(properties.get("state"))


def audit_join(
    rows: list[dict[str, Any]],
    features: list[dict[str, Any]],
    kind: str,
    year: int,
    region: str,
    state_name: str | None = None,
    vintage: int | None = None,
    name_only: bool = False,
    swap_codes: list[list[str]] | None = None,
) -> dict[str, Any]:
    target_state = canonical_state(state_name) if state_name else None
    candidates = [
        feature for feature in features
        if target_state is None or feature_state(feature["properties"]) == target_state
    ]
    code_index: dict[str, list[dict[str, Any]]] = {}
    name_counts: Counter[str] = Counter()
    for feature in candidates:
        properties = feature["properties"]
        code = feature_code(properties, kind)
        if code:
            code_index.setdefault(code, []).append(feature)
        name = feature_name(properties, kind)
        if name:
            name_counts[name] += 1

    row_names = Counter(bare_seat_name(row.get("name")) for row in rows)
    # The browser (js/data.js) refuses to colour a polygon when the same normalized
    # code appears on more than one result row, so the audit must not count it either.
    row_codes = Counter(normalize_code(row.get("code")) for row in rows)
    matched_codes = 0
    matched_names = 0
    unmatched: list[dict[str, str]] = []
    swapped: dict[str, str] = {}
    for first, second in swap_codes or []:
        swapped[normalize_code(first)] = normalize_code(second)
        swapped[normalize_code(second)] = normalize_code(first)
    feature_names = {
        code: bare_seat_name(feature_name(found[0]["properties"], kind))
        for code, found in code_index.items() if len(found) == 1
    }
    name_conflicts: list[dict[str, str]] = []
    fallback_allowed = name_only or (
        (kind == "parliament" and year == 1955)
        or (kind == "dun" and year in {1959, 1964, 1969})
        or (kind == "dun" and region == "sabah" and year in {1967, 1971})
    )
    for row in rows:
        code = normalize_code(row.get("code"))
        shape_code = swapped.get(code, code)
        matches = code_index.get(shape_code, []) if code and not name_only else []
        if len(matches) == 1 and row_codes[code] == 1:
            matched_codes += 1
            shape_name = feature_names[shape_code]
            if not similar_names(bare_seat_name(row.get("name")), shape_name):
                name_conflicts.append({"code": str(row.get("code") or ""), "name": str(row.get("name") or ""), "shape": shape_name})
            continue
        name = bare_seat_name(row.get("name"))
        if fallback_allowed and name and name_counts[name] == 1 and row_names[name] == 1:
            matched_names += 1
            continue
        reason = (
            "No unique punctuation-normalized name match under the documented fallback."
            if fallback_allowed
            else "No documented name fallback is enabled for this election year and boundary vintage."
        )
        if not code:
            category = "no_source_code"
        elif row_codes[code] > 1:
            category = "code_repeated_in_results"
        elif len(matches) > 1:
            category = "code_shared_by_several_boundary_features"
        else:
            category = "code_absent_from_boundary_vintage"
        unmatched.append({
            "code": str(row.get("code") or ""),
            "name": str(row.get("name") or ""),
            "category": category,
            "reason": reason,
        })

    matched = matched_codes + matched_names
    return {
        "kind": kind,
        "region": region,
        "state": state_name,
        "electionYear": year,
        "boundaryVintage": vintage,
        "nameFallbackEnabled": fallback_allowed,
        "boundaryFeatureCount": len(candidates),
        "resultRowCount": len(rows),
        "matchedRows": matched,
        "directCodeMatches": matched_codes,
        "documentedExactNameMatches": matched_names,
        "unmatchedRows": len(rows) - matched,
        "unmatchedSeats": unmatched,
        "nameConflicts": name_conflicts,
        "unmatchedExamples": unmatched[:12],
        "directCodeMatchRate": round(matched_codes / len(rows) * 100, 2) if rows else None,
        "exactNameMatchRate": round(matched_names / len(rows) * 100, 2) if rows else None,
        "matchRate": round(matched / len(rows) * 100, 2) if rows else None,
    }


def selected_asset(
    assets: dict[str, dict[str, Any]],
    kind: str,
    region: str,
    election_year: int,
    region_config: dict[str, Any],
) -> tuple[dict[str, Any], bool]:
    vintage, proxy = select_vintage(region_config, election_year)
    endpoint_type = "parlimen" if kind == "parliament" else "dun"
    key = f"{region}_{vintage}_{endpoint_type}.topojson"
    asset = assets.get(key)
    if asset is None:
        raise ValueError(f"Missing boundary asset required by {kind} {region} {election_year}: {key}")
    return asset, proxy


def labuan_features(catalogue: dict[str, Any], assets_by_key: dict[str, dict[str, Any]], year: int) -> list[dict[str, Any]]:
    """Labuan's shape, which upstream ships in the Peninsular parliamentary files from 1984 on.

    js/data.js joins it to Labuan's own row and lays it out with Borneo, so the audit counts it with Sabah.
    """
    asset, proxy = selected_asset(assets_by_key, "parliament", "peninsular", year, catalogue["kinds"]["parliament"]["peninsular"])
    return [] if proxy else [f for f in asset["features"] if feature_state(f["properties"]) == "LABUAN"]


def audit_election_joins(
    catalogue: dict[str, Any],
    assets_by_key: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    federal_catalogue = read_json(ROOT / "data" / "federal" / "elections.json")
    state_manifest = read_json(ROOT / "data" / "states" / "manifest.json")

    for election in federal_catalogue:
        year = int(election["year"])
        document = read_json(ROOT / "data" / "build" / "federal" / f"{year}.json")
        rows = document.get("rows", [])
        for region, states in REGION_STATES.items():
            regional_rows = [row for row in rows if canonical_state(row.get("state")) in states]
            if not regional_rows:
                continue
            config = catalogue["kinds"]["parliament"][region]
            asset, proxy = selected_asset(assets_by_key, "parliament", region, year, config)
            if proxy:
                continue  # a proxy layer is only a neutral reference shape; it is never a result match
            features = asset["features"]
            if region == "sabah":
                features = features + labuan_features(catalogue, assets_by_key, year)
            elif region == "peninsular":
                features = [f for f in features if feature_state(f["properties"]) != "LABUAN"]
            check = audit_join(regional_rows, features, "parliament", year, region, vintage=asset["year"],
                               name_only=bool(config.get("joinByName", {}).get(str(year))))
            checks.append(check)

    for state in state_manifest:
        # Historical jurisdictions without verified boundary assets are deliberately
        # excluded from the geometry join audit; the frontend must show context only.
        if state.get("boundaryStatus") == "not_digitised" or state.get("boundaries") is False:
            continue
        state_name = state["name"]
        state_slug = state["slug"]
        region = {"SABAH": "sabah", "SARAWAK": "sarawak", "SINGAPORE": "singapore"}.get(canonical_state(state_name), "peninsular")
        config = catalogue["kinds"]["dun"][region]
        for dataset in state.get("datasets", []):
            year = int(dataset["year"])
            document = read_json(ROOT / "data" / "build" / "states" / state_slug / f"{year}.json")
            rows = document.get("rows", [])
            asset, proxy = selected_asset(assets_by_key, "dun", region, year, config)
            if proxy or not rows:
                continue
            checks.append(audit_join(
                rows, asset["features"], "dun", year, region, state_name, vintage=asset["year"],
                name_only=bool(config.get("joinByName", {}).get(str(year))),
                swap_codes=config.get("swapCodes", {}).get(str(year), {}).get(canonical_state(state_name)),
            ))

    return checks


def check_key(check: dict[str, Any]) -> str:
    """Stable identity of one election / boundary-vintage join check."""
    scope = check["state"] if check.get("state") else check["region"]
    return f"{check['kind']}|{scope}|{check['electionYear']}"


def _seat_identity(code: Any, name: Any) -> str:
    return f"{normalize_code(code)}|{bare_seat_name(name)}"


EXCEPTION_REASONS = {
    "no_source_code": "The source row has no constituency code and no documented name fallback applies.",
    "code_absent_from_boundary_vintage": (
        "The source code does not exist in the selected boundary vintage and no unique documented "
        "exact-name fallback applies. Typically a seat created or renumbered between delimitations."
    ),
    "code_repeated_in_results": "The same normalized code appears on several result rows, so no single row can own the shape (the browser refuses this join too).",
    "code_shared_by_several_boundary_features": "Several boundary features share this code, so no unique shape can be chosen.",
}


def threshold_issues(checks: list[dict[str, Any]], thresholds: Any) -> list[str]:
    """Compare every election/vintage join with its reviewed, election-specific floor.

    A check fails when it is not listed (a new combination needs review), when the
    result rows or boundary vintage no longer match what was reviewed, when direct
    code matches or documented exact-name matches fall below the pinned minimum, or
    when any seat is unmatched that is not a documented exception. Unmatched seats
    listed as exceptions that now match are fine (improvements are allowed).
    """
    if not isinstance(thresholds, dict) or thresholds.get("schemaVersion") != 1:
        return ["data/boundaries/join-thresholds.json has an unsupported or missing schemaVersion"]
    pinned = thresholds.get("checks")
    if not isinstance(pinned, dict):
        return ["data/boundaries/join-thresholds.json must contain a checks object"]
    issues: list[str] = []
    seen_keys: set[str] = set()
    for check in checks:
        key = check_key(check)
        seen_keys.add(key)
        entry = pinned.get(key)
        if entry is None:
            issues.append(f"{key}: no reviewed join threshold (new election/boundary combination)")
            continue
        if entry.get("boundaryVintage") != check.get("boundaryVintage"):
            issues.append(
                f"{key}: boundary vintage is {check.get('boundaryVintage')}, reviewed against {entry.get('boundaryVintage')}"
            )
        if entry.get("resultRows") != check["resultRowCount"]:
            issues.append(f"{key}: {check['resultRowCount']} result rows, reviewed with {entry.get('resultRows')}")
        if check["directCodeMatches"] < int(entry.get("minDirectCodeMatches", 0)):
            issues.append(
                f"{key}: direct code matches fell to {check['directCodeMatches']} (floor {entry.get('minDirectCodeMatches')})"
            )
        if check["documentedExactNameMatches"] < int(entry.get("minExactNameMatches", 0)):
            issues.append(
                f"{key}: exact-name matches fell to {check['documentedExactNameMatches']} (floor {entry.get('minExactNameMatches')})"
            )
        for seat in check.get("nameConflicts", []):
            issues.append(
                f"{key}: {seat['code']!r} {seat['name']!r} is coloured on the shape named {seat['shape']!r}"
            )
        allowed = {_seat_identity(item.get("code"), item.get("name")) for item in entry.get("exceptions", [])}
        for seat in check["unmatchedSeats"]:
            if _seat_identity(seat["code"], seat["name"]) not in allowed:
                issues.append(f"{key}: unmatched seat {seat['code']!r} {seat['name']!r} is not a documented exception")
    for key in sorted(set(pinned) - seen_keys):
        issues.append(f"{key}: reviewed join threshold no longer corresponds to any election check")
    return issues


def build_thresholds(checks: list[dict[str, Any]], previous: Any = None) -> dict[str, Any]:
    """Pin the current join results as the reviewed floors (run with --update-join-thresholds).

    Human-written `note` fields on an existing exception are carried over. The pinned
    exceptions are observed gaps, not a claim that those seats are correctly unmatched.
    """
    old_checks = previous.get("checks", {}) if isinstance(previous, dict) else {}
    result: dict[str, Any] = {}
    for check in sorted(checks, key=check_key):
        key = check_key(check)
        old_notes = {
            _seat_identity(item.get("code"), item.get("name")): item.get("note")
            for item in old_checks.get(key, {}).get("exceptions", [])
            if item.get("note")
        }
        exceptions = []
        for seat in check["unmatchedSeats"]:
            item = {
                "code": seat["code"],
                "name": seat["name"],
                "category": seat["category"],
                "reason": EXCEPTION_REASONS[seat["category"]],
            }
            note = old_notes.get(_seat_identity(seat["code"], seat["name"]))
            if note:
                item["note"] = note
            exceptions.append(item)
        result[key] = {
            "boundaryVintage": check["boundaryVintage"],
            "resultRows": check["resultRowCount"],
            "minDirectCodeMatches": check["directCodeMatches"],
            "minExactNameMatches": check["documentedExactNameMatches"],
            "exceptions": exceptions,
        }
    return {
        "schemaVersion": 1,
        "observedAt": time.strftime("%Y-%m-%d", time.gmtime()),
        "policy": (
            "Election-specific join floors. Each entry pins the boundary vintage, the number of result rows, "
            "the minimum direct code matches and documented exact-name matches, and lists every result seat "
            "that did not match a shape. The build fails if a combination is missing, a floor is breached, or "
            "a new seat goes unmatched. Exceptions are observed gaps pinned for visibility; they are not "
            "evidence that the seat is correctly unmatched. Proxy boundary layers are never audited as matches. "
            "Regenerate only with --update-join-thresholds and explain the diff."
        ),
        "checks": result,
    }


def format_join_table(checks: list[dict[str, Any]]) -> str:
    lines = ["Join audit (election / boundary vintage): rows, direct code, exact name, unmatched, match %"]
    for check in sorted(checks, key=check_key):
        lines.append(
            f"  {check_key(check)} v{check['boundaryVintage']}: {check['resultRowCount']} rows, "
            f"{check['directCodeMatches']} code, {check['documentedExactNameMatches']} name, "
            f"{check['unmatchedRows']} unmatched, {check['matchRate']}%"
        )
        for seat in check["unmatchedSeats"]:
            lines.append(f"      unmatched [{seat['category']}] {seat['code']!r} {seat['name']!r}")
    return "\n".join(lines)


def source_lock_issues(assets: dict[str, dict[str, Any]], lock: dict[str, Any]) -> list[str]:
    """Compare downloaded source files with the explicitly reviewed SHA-256 lock."""
    if not isinstance(lock, dict) or lock.get("schemaVersion") != 1:
        return ["data/boundaries/source-lock.json has an unsupported or missing schemaVersion"]
    expected = lock.get("assets")
    if not isinstance(expected, dict):
        return ["data/boundaries/source-lock.json must contain an assets object"]

    issues: list[str] = []
    expected_keys, actual_keys = set(expected), set(assets)
    for key in sorted(actual_keys - expected_keys):
        issues.append(f"new boundary source asset is not pinned: {key}")
    for key in sorted(expected_keys - actual_keys):
        issues.append(f"pinned boundary source asset is missing: {key}")
    for key in sorted(expected_keys & actual_keys):
        pinned = expected[key]
        if not isinstance(pinned, dict):
            issues.append(f"invalid source-lock entry for {key}")
            continue
        actual = assets[key]
        if pinned.get("sha256") != actual.get("sha256"):
            issues.append(f"SHA-256 changed for {key}: expected {pinned.get('sha256')}, got {actual.get('sha256')}")
        if pinned.get("featureCount") != actual.get("featureCount"):
            issues.append(f"feature count changed for {key}: expected {pinned.get('featureCount')}, got {actual.get('featureCount')}")
    return issues


def main() -> int:
    temp_assets = BOUNDARIES / ".assets-build"
    old_assets = BOUNDARIES / ".assets-old"
    try:
        if not (ROOT / "data" / "build" / "validation-report.json").is_file():
            raise FileNotFoundError("Run scripts/build_data.py before scripts/build_boundaries.py")
        catalogue = read_json(BOUNDARIES / "catalogue.json")
        tasks: list[tuple[str, int, str, str]] = []
        local_files: dict[tuple[str, int, str, str], str] = {}
        for kind, regions in catalogue.get("kinds", {}).items():
            endpoint_type = "parlimen" if kind == "parliament" else "dun"
            for region, config in regions.items():
                for year in config.get("years", []):
                    task = (region, int(year), kind, endpoint_type)
                    tasks.append(task)
                    if config.get("local"):
                        local_files[task] = config["local"]
        if not tasks:
            raise ValueError("Boundary catalogue contains no assets")

        assets: dict[str, dict[str, Any]] = {}
        failures: list[str] = []
        print(f"Loading and validating {len(tasks)} TopoJSON boundary vintages...")
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
            futures = {
                (executor.submit(load_local, task, local_files[task]) if task in local_files
                 else executor.submit(fetch_one, task)): task
                for task in tasks
            }
            for future in concurrent.futures.as_completed(futures):
                task = futures[future]
                try:
                    item = future.result()
                    assets[item["key"]] = item
                    print(
                        f"  OK {item['key']}: {item['featureCount']} features, "
                        f"{item['bytes']:,} bytes, sha256 {item['sha256']}"
                    )
                except Exception as error:
                    failures.append(str(error))
                    print(f"  FAILED {task}: {error}", file=sys.stderr)
        if failures:
            raise RuntimeError(f"{len(failures)} of {len(tasks)} boundary assets failed validation")

        lock_path = BOUNDARIES / "source-lock.json"
        if "--update-lock" in sys.argv[1:]:
            source_lock = {
                "schemaVersion": 1,
                "source": catalogue.get("source", "ElectionData.MY"),
                "observedAt": time.strftime("%Y-%m-%d", time.gmtime()),
                "assetCount": len(assets),
                "assets": {
                    key: {"sha256": item["sha256"], "featureCount": item["featureCount"], "bytes": item["bytes"]}
                    for key, item in sorted(assets.items())
                },
            }
            write_json(lock_path, source_lock)
            print("UPDATED boundary source lock. Review the diff and join report before committing it.")
        else:
            source_lock = read_json(lock_path)
            lock_issues = source_lock_issues(assets, source_lock)
            if lock_issues:
                raise ValueError("Boundary source lock failed: " + "; ".join(lock_issues[:8]))
            print("Boundary source hashes and feature counts match the committed lock.")

        checks = audit_election_joins(catalogue, assets)
        print(format_join_table(checks))
        if "--update-join-thresholds" in sys.argv[1:]:
            previous = read_json(JOIN_THRESHOLDS) if JOIN_THRESHOLDS.is_file() else None
            write_json(JOIN_THRESHOLDS, build_thresholds(checks, previous))
            print("UPDATED join thresholds. Review the diff and explain it before committing.")
        if not JOIN_THRESHOLDS.is_file():
            raise FileNotFoundError(
                "data/boundaries/join-thresholds.json is missing; review the table above and "
                "create it with --update-join-thresholds"
            )
        threshold_problems = threshold_issues(checks, read_json(JOIN_THRESHOLDS))
        if threshold_problems:
            raise ValueError(
                f"{len(threshold_problems)} join threshold failure(s): " + "; ".join(threshold_problems[:12])
            )
        print(f"Join thresholds: all {len(checks)} checks meet their reviewed floors.")
        write_summary = {
            "schemaVersion": 1,
            "source": catalogue.get("source", "ElectionData.MY"),
            "format": "TopoJSON",
            "assets": [
                {key: value for key, value in item.items() if key in {
                    "key", "url", "sha256", "bytes", "featureCount", "codeField",
                    "kind", "region", "year", "object"
                }}
                for item in sorted(assets.values(), key=lambda value: value["key"])
            ],
            "joinAudit": checks,
            "joinSummary": {
                "checks": len(checks),
                "resultRows": sum(check["resultRowCount"] for check in checks),
                "directCodeMatches": sum(check["directCodeMatches"] for check in checks),
                "documentedExactNameMatches": sum(check["documentedExactNameMatches"] for check in checks),
                "matchedRows": sum(check["matchedRows"] for check in checks),
                "unmatchedRows": sum(check["unmatchedRows"] for check in checks),
            },
            "scopeNote": (
                "Automated structural and identifier checks. A successful code/name join "
                "does not independently certify a boundary against Election Commission gazettes."
            ),
        }

        if temp_assets.exists():
            shutil.rmtree(temp_assets)
        temp_assets.mkdir(parents=True)
        manifest_assets: dict[str, dict[str, Any]] = {}
        for key, item in assets.items():
            short_hash = item["sha256"][:16]
            output_name = f"{item['region']}_{item['year']}_{'parlimen' if item['kind']=='parliament' else 'dun'}.{short_hash}.topojson"
            (temp_assets / output_name).write_bytes(item["raw"])
            manifest_assets[key] = {
                "file": output_name,
                "sha256": item["sha256"],
                "bytes": item["bytes"],
                "featureCount": item["featureCount"],
                "sourceUrl": item["url"],
            }

        manifest = {
            "schemaVersion": 1,
            "format": "TopoJSON",
            "source": catalogue.get("source", "ElectionData.MY"),
            "assetCount": len(manifest_assets),
            "assets": manifest_assets,
        }

        if old_assets.exists():
            shutil.rmtree(old_assets)
        if ASSETS.exists():
            os.replace(ASSETS, old_assets)
        os.replace(temp_assets, ASSETS)
        if old_assets.exists():
            shutil.rmtree(old_assets)
        write_json(ASSET_MANIFEST, manifest)
        write_json(BUILD_REPORT, write_summary)

        summary = write_summary["joinSummary"]
        print(
            "BOUNDARY BUILD PASSED — "
            f"{len(manifest_assets)} assets / {summary['checks']} election join checks / "
            f"{summary['matchedRows']:,} matched result rows / "
            f"{summary['unmatchedRows']:,} unmatched result rows."
        )
        print(f"Asset manifest: {ASSET_MANIFEST.relative_to(ROOT)}")
        print(f"Audit report: {BUILD_REPORT.relative_to(ROOT)}")
        return 0
    except (OSError, ValueError, KeyError, json.JSONDecodeError, RuntimeError) as error:
        print(f"BOUNDARY BUILD FAILED: {error}", file=sys.stderr)
        if temp_assets.exists():
            shutil.rmtree(temp_assets, ignore_errors=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
