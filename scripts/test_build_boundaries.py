import unittest

from build_boundaries import audit_join, normalize_code, source_lock_issues, validate_topology


class BoundaryAuditTests(unittest.TestCase):
    def test_boundary_code_normalization(self):
        self.assertEqual(normalize_code("N. 1"), "N.01")
        self.assertEqual(normalize_code("P.1"), "P.001")
        self.assertEqual(normalize_code("S. 01"), "S1")

    def test_topology_requires_unique_constituency_codes(self):
        topology = {
            "type": "Topology",
            "arcs": [[[0, 0], [1, 1]]],
            "objects": {"seats": {"type": "GeometryCollection", "geometries": [
                {"type": "LineString", "arcs": [0], "properties": {"code_dun": "N.01", "state": "Perlis"}},
                {"type": "LineString", "arcs": [0], "properties": {"code_dun": "N.02", "state": "Perlis"}},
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


if __name__ == "__main__":
    unittest.main()
