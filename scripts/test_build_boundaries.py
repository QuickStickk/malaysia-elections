import unittest

import build_boundaries

from build_boundaries import (
    REGION_STATES,
    audit_join,
    build_thresholds,
    canonical_state,
    check_key,
    normalize_code,
    source_lock_issues,
    threshold_issues,
    validate_topology,
)

SQUARE_TOPOLOGY = {
    "type": "Topology",
    "transform": {"scale": [1, 1], "translate": [0, 0]},
    # delta-encoded closed square: (0,0) (2,0) (2,2) (0,2) (0,0)
    "arcs": [[[0, 0], [2, 0], [0, 2], [-2, 0], [0, -2]]],
    "objects": {"seats": {"type": "GeometryCollection", "geometries": []}},
}


def topology_with(geometry):
    topology = {**SQUARE_TOPOLOGY, "objects": {"seats": {"type": "GeometryCollection", "geometries": [geometry]}}}
    return topology


def seat(geometry_type="Polygon", arcs=None, code="N.01"):
    return {"type": geometry_type, "arcs": [[0]] if arcs is None else arcs, "properties": {"code_dun": code, "state": "Perlis"}}


class BoundaryAuditTests(unittest.TestCase):
    def test_boundary_code_normalization(self):
        self.assertEqual(normalize_code("N. 1"), "N.01")
        self.assertEqual(normalize_code("P.1"), "P.001")
        self.assertEqual(normalize_code("S. 01"), "S1")

    def test_topology_requires_unique_constituency_codes(self):
        topology = {
            "type": "Topology",
            "transform": {"scale": [1, 1], "translate": [0, 0]},
            "arcs": [[[0, 0], [2, 0], [0, 2], [-2, 0], [0, -2]]],
            "objects": {"seats": {"type": "GeometryCollection", "geometries": [
                {"type": "Polygon", "arcs": [[0]], "properties": {"code_dun": "N.01", "state": "Perlis"}},
                {"type": "Polygon", "arcs": [[0]], "properties": {"code_dun": "N.02", "state": "Perlis"}},
            ]}},
        }
        _, features = validate_topology(topology, "dun", "fixture")
        self.assertEqual(len(features), 2)
        topology["objects"]["seats"]["geometries"][1]["properties"]["code_dun"] = "N. 1"
        with self.assertRaisesRegex(ValueError, "duplicate constituency identifier"):
            validate_topology(topology, "dun", "fixture")

    def test_sabah_1967_exact_name_match_is_unique_and_state_scoped(self):
        rows = [{"code": "S.1", "name": "TONGOD", "state": "Sabah"}]
        features = [{"properties": {"code_dun": "N.01", "dun": "N.01 TONGOD", "state": "Sabah"}}]
        check = audit_join(rows, features, "dun", 1967, "sabah", "Sabah")
        self.assertEqual(check["matchedRows"], 1)
        self.assertEqual(check["documentedExactNameMatches"], 1)

    def test_sabah_fallback_refuses_ambiguous_names(self):
        rows = [{"code": "S.1", "name": "TONGOD", "state": "Sabah"}]
        features = [
            {"properties": {"code_dun": "N.01", "dun": "N.01 TONGOD", "state": "Sabah"}},
            {"properties": {"code_dun": "N.02", "dun": "N.02 TONGOD", "state": "Sabah"}},
        ]
        check = audit_join(rows, features, "dun", 1967, "sabah", "Sabah")
        self.assertEqual(check["matchedRows"], 0)
        self.assertEqual(check["unmatchedRows"], 1)

    def test_source_lock_accepts_exact_hashes_and_feature_counts(self):
        current = {"map.topojson": {"sha256": "abc123", "featureCount": 10}}
        lock = {"schemaVersion": 1, "assets": {"map.topojson": {"sha256": "abc123", "featureCount": 10}}}
        self.assertEqual(source_lock_issues(current, lock), [])

    def test_source_lock_rejects_changed_or_unpinned_assets(self):
        current = {
            "map.topojson": {"sha256": "new-hash", "featureCount": 11},
            "new-map.topojson": {"sha256": "xyz", "featureCount": 2},
        }
        lock = {"schemaVersion": 1, "assets": {
            "map.topojson": {"sha256": "old-hash", "featureCount": 10},
            "retired.topojson": {"sha256": "gone", "featureCount": 5},
        }}
        issues = source_lock_issues(current, lock)
        self.assertTrue(any("SHA-256 changed" in issue for issue in issues))
        self.assertTrue(any("feature count changed" in issue for issue in issues))
        self.assertTrue(any("not pinned" in issue for issue in issues))
        self.assertTrue(any("is missing" in issue for issue in issues))

    def test_source_lock_rejects_unknown_schema(self):
        self.assertTrue(source_lock_issues({}, {"schemaVersion": 2, "assets": {}}))

    def test_documented_legacy_join_normalizes_punctuation_only(self):
        rows = [{"code": "NO. 7", "name": "KANGKONG BUKIT RAYA", "state": "Kedah"}]
        features = [{
            "properties": {
                "code_dun": "N.11",
                "dun": "N.11 Kangkong-Bukit Raya",
                "state": "Kedah",
            }
        }]
        check = audit_join(rows, features, "dun", 1959, "peninsular", "Kedah")
        self.assertEqual(check["matchedRows"], 1)
        self.assertEqual(check["documentedExactNameMatches"], 1)

    def test_punctuation_normalized_name_join_still_rejects_ambiguous_results(self):
        rows = [
            {"code": "NO. 7", "name": "KANGKONG BUKIT RAYA", "state": "Kedah"},
            {"code": "NO. 8", "name": "Kangkong-Bukit Raya", "state": "Kedah"},
        ]
        features = [{
            "properties": {
                "code_dun": "N.11",
                "dun": "N.11 Kangkong-Bukit Raya",
                "state": "Kedah",
            }
        }]
        check = audit_join(rows, features, "dun", 1959, "peninsular", "Kedah")
        self.assertEqual(check["matchedRows"], 0)
        self.assertEqual(check["unmatchedRows"], 2)


class GeometryValidationTests(unittest.TestCase):
    def test_closed_polygon_is_accepted(self):
        _, features = validate_topology(topology_with(seat()), "dun", "fixture")
        self.assertEqual(len(features), 1)

    def test_multipolygon_is_accepted(self):
        validate_topology(topology_with(seat("MultiPolygon", [[[0]], [[0]]])), "dun", "fixture")

    def test_reversed_arc_reference_is_accepted(self):
        validate_topology(topology_with(seat("Polygon", [[~0]])), "dun", "fixture")

    def test_non_polygon_geometry_is_rejected(self):
        for kind in ("Point", "MultiPoint", "LineString", "MultiLineString"):
            with self.subTest(kind=kind), self.assertRaisesRegex(ValueError, "unsupported geometry type"):
                validate_topology(topology_with(seat(kind, [0])), "dun", "fixture")

    def test_missing_arc_reference_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "missing arc"):
            validate_topology(topology_with(seat("Polygon", [[7]])), "dun", "fixture")

    def test_polygon_without_rings_or_arcs_is_rejected(self):
        for arcs in ([], [[]]):
            with self.subTest(arcs=arcs), self.assertRaisesRegex(ValueError, "not drawable"):
                validate_topology(topology_with(seat("Polygon", arcs)), "dun", "fixture")

    def test_unclosed_ring_is_rejected(self):
        topology = topology_with(seat())
        topology["arcs"] = [[[0, 0], [2, 0], [0, 2], [-2, 0]]]
        with self.assertRaisesRegex(ValueError, "not closed"):
            validate_topology(topology, "dun", "fixture")

    def test_degenerate_ring_is_rejected(self):
        topology = topology_with(seat())
        topology["arcs"] = [[[0, 0], [2, 0], [0, 0], [-2, 0], [0, 0]]]
        with self.assertRaisesRegex(ValueError, "zero width or height"):
            validate_topology(topology, "dun", "fixture")

    def test_ring_with_too_few_positions_is_rejected(self):
        topology = topology_with(seat())
        topology["arcs"] = [[[0, 0], [2, 0]]]
        with self.assertRaisesRegex(ValueError, "only 2 positions"):
            validate_topology(topology, "dun", "fixture")


class FederalTerritoryTests(unittest.TestCase):
    def test_source_territory_names_map_to_audited_regions(self):
        for raw, expected in (
            ("WILAYAH PERSEKUTUAN KUALA LUMPUR", "KUALA LUMPUR"),
            ("WILAYAH PERSEKUTUAN PUTRAJAYA", "PUTRAJAYA"),
            ("WILAYAH PERSEKUTUAN LABUAN", "LABUAN"),
            ("W.P. KUALA LUMPUR", "KUALA LUMPUR"),
            ("W.P. LABUAN", "LABUAN"),
            ("Putrajaya", "PUTRAJAYA"),
        ):
            with self.subTest(raw=raw):
                self.assertEqual(canonical_state(raw), expected)
        self.assertIn("KUALA LUMPUR", REGION_STATES["peninsular"])
        self.assertIn("PUTRAJAYA", REGION_STATES["peninsular"])
        self.assertIn("LABUAN", REGION_STATES["sabah"])

    def test_every_federal_state_label_in_the_data_lands_in_a_region(self):
        import json
        from pathlib import Path

        root = Path(__file__).resolve().parents[1]
        regions = set().union(*REGION_STATES.values())
        unaudited = set()
        for path in (root / "data" / "build" / "federal").glob("[0-9]*.json"):
            for row in json.loads(path.read_text(encoding="utf-8"))["rows"]:
                if canonical_state(row["state"]) not in regions:
                    unaudited.add(row["state"])
        self.assertEqual(unaudited, set())


def make_check(direct=8, names=1, unmatched=(), rows=None, vintage=2018, year=2022):
    rows = rows if rows is not None else direct + names + len(unmatched)
    return {
        "kind": "parliament", "region": "peninsular", "state": None, "electionYear": year,
        "boundaryVintage": vintage, "resultRowCount": rows, "directCodeMatches": direct,
        "documentedExactNameMatches": names, "matchedRows": direct + names,
        "unmatchedRows": len(unmatched),
        "unmatchedSeats": [
            {"code": c, "name": n, "category": "code_absent_from_boundary_vintage", "reason": "x"} for c, n in unmatched
        ],
        "matchRate": 100.0,
    }


class JoinThresholdTests(unittest.TestCase):
    def pinned(self, *checks):
        return build_thresholds(list(checks))

    def test_a_matching_run_passes(self):
        check = make_check(unmatched=[("P.9", "NEW SEAT")])
        self.assertEqual(threshold_issues([check], self.pinned(check)), [])

    def test_one_match_out_of_hundreds_no_longer_passes(self):
        reviewed = make_check(direct=200, names=0)
        collapsed = make_check(direct=1, names=0, rows=200, unmatched=[(f"P.{i}", f"SEAT {i}") for i in range(199)])
        issues = threshold_issues([collapsed], self.pinned(reviewed))
        self.assertTrue(any("direct code matches fell to 1" in issue for issue in issues))
        self.assertTrue(any("not a documented exception" in issue for issue in issues))

    def test_name_match_floor_is_enforced_separately(self):
        reviewed = make_check(direct=5, names=4)
        current = make_check(direct=9, names=0)
        issues = threshold_issues([current], self.pinned(reviewed))
        self.assertTrue(any("exact-name matches fell to 0" in issue for issue in issues))

    def test_new_unmatched_seat_must_be_documented(self):
        reviewed = make_check(unmatched=[("P.9", "OLD GAP")])
        current = make_check(direct=8, names=0, rows=10, unmatched=[("P.9", "OLD GAP"), ("P.10", "FRESH GAP")])
        issues = threshold_issues([current], self.pinned(reviewed))
        self.assertTrue(any("FRESH GAP" in issue for issue in issues))
        self.assertFalse(any("OLD GAP" in issue for issue in issues))

    def test_unlisted_election_combination_is_rejected(self):
        issues = threshold_issues([make_check(year=2030)], self.pinned(make_check()))
        self.assertTrue(any("no reviewed join threshold" in issue for issue in issues))
        self.assertTrue(any("no longer corresponds" in issue for issue in issues))

    def test_changed_vintage_or_row_count_needs_review(self):
        reviewed = self.pinned(make_check())
        self.assertTrue(any("boundary vintage" in i for i in threshold_issues([make_check(vintage=2003)], reviewed)))
        self.assertTrue(any("result rows" in i for i in threshold_issues([make_check(direct=9)], reviewed)))

    def test_improvements_are_allowed(self):
        reviewed = make_check(direct=7, unmatched=[("P.9", "GAP")], names=1)
        better = make_check(direct=8, names=1, rows=9)
        better["resultRowCount"] = 9
        self.assertEqual(threshold_issues([better], self.pinned(reviewed)), [])

    def test_notes_survive_regeneration_and_schema_is_checked(self):
        check = make_check(unmatched=[("P.9", "GAP")])
        first = build_thresholds([check])
        first["checks"][check_key(check)]["exceptions"][0]["note"] = "reviewed by a human"
        again = build_thresholds([check], first)
        self.assertEqual(again["checks"][check_key(check)]["exceptions"][0]["note"], "reviewed by a human")
        self.assertTrue(threshold_issues([check], {"schemaVersion": 9, "checks": {}}))


class DuplicateResultCodeTests(unittest.TestCase):
    def test_a_code_repeated_in_results_is_not_a_direct_join(self):
        features = [{"properties": {"code_dun": "N.01", "dun": "N.01 A", "state": "Perlis"}}]
        rows = [{"code": "N. 01", "name": "A"}, {"code": "N.1", "name": "B"}]
        check = audit_join(rows, features, "dun", 2018, "peninsular", "Perlis", vintage=2018)
        self.assertEqual(check["directCodeMatches"], 0)
        self.assertEqual([s["category"] for s in check["unmatchedSeats"]], ["code_repeated_in_results"] * 2)

    def test_a_unique_code_still_joins(self):
        features = [{"properties": {"code_dun": "N.01", "dun": "N.01 A", "state": "Perlis"}}]
        check = audit_join([{"code": "N. 01", "name": "A"}], features, "dun", 2018, "peninsular", "Perlis", vintage=2018)
        self.assertEqual(check["directCodeMatches"], 1)


class JoinExceptionTests(unittest.TestCase):
    @staticmethod
    def feature(code, name):
        return {"properties": {"code_parlimen": code, "parlimen": f"{code} {name}"}}

    def test_a_vintage_override_replaces_the_newest_on_or_before_rule(self):
        config = {"years": [1977, 1987], "vintageFor": {"1987": 1977}}
        self.assertEqual(build_boundaries.select_vintage(config, 1987), (1977, False))
        self.assertEqual(build_boundaries.select_vintage(config, 1991), (1987, False))

    def test_a_renumbered_election_is_matched_by_name_not_number(self):
        features = [self.feature("P.192", "Baram"), self.feature("P.165", "Mas Gading")]
        rows = [{"code": "P.192", "name": "MAS GADING"}]
        check = audit_join(rows, features, "parliament", 2004, "sarawak", name_only=True)
        self.assertEqual((check["directCodeMatches"], check["documentedExactNameMatches"]), (0, 1))

    def test_a_documented_swap_of_two_seat_numbers_is_undone(self):
        features = [self.feature("P.17", "Semenyih"), self.feature("P.18", "Kajang")]
        rows = [{"code": "P.17", "name": "KAJANG"}, {"code": "P.18", "name": "SEMENYIH"}]
        check = audit_join(rows, features, "parliament", 1982, "peninsular", swap_codes=[["P.17", "P.18"]])
        self.assertEqual((check["directCodeMatches"], check["nameConflicts"]), (2, []))

    def test_a_conflicting_match_fails_the_threshold_check(self):
        check = audit_join([{"code": "P.192", "name": "MAS GADING"}], [self.feature("P.192", "Baram")], "parliament", 2004, "sarawak", vintage=1996)
        thresholds = build_boundaries.build_thresholds([check])
        self.assertTrue(any("MAS GADING" in issue for issue in build_boundaries.threshold_issues([check], thresholds)))

    def test_a_number_match_between_differently_named_seats_is_reported(self):
        features = [self.feature("P.192", "Baram"), self.feature("P.193", "Kemasek")]
        rows = [{"code": "P.192", "name": "MAS GADING"}, {"code": "P.193", "name": "KEMASIK"}]
        check = audit_join(rows, features, "parliament", 2004, "sarawak")
        self.assertEqual([c["code"] for c in check["nameConflicts"]], ["P.192"])


class UnmatchedCategoryTests(unittest.TestCase):
    def test_unmatched_seats_are_listed_with_a_category(self):
        rows = [{"code": "", "name": "A"}, {"code": "P.99", "name": "B"}]
        features = [{"properties": {"code_parlimen": "P.1", "parlimen": "P.1 X", "state": ""}}]
        check = audit_join(rows, features, "parliament", 2018, "peninsular", vintage=2018)
        self.assertEqual(
            sorted(seat["category"] for seat in check["unmatchedSeats"]),
            ["code_absent_from_boundary_vintage", "no_source_code"],
        )
        self.assertEqual(check["directCodeMatchRate"], 0.0)
        self.assertEqual(check["boundaryVintage"], 2018)


if __name__ == "__main__":
    unittest.main()
