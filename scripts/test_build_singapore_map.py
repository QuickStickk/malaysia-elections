import json
import unittest

import build_boundaries as boundaries
import build_singapore_map as singapore


class SingaporeMapTests(unittest.TestCase):
    def test_committed_layers_match_a_fresh_build(self):
        for filename, document in zip(singapore.OUTPUTS, singapore.build()):
            committed = json.loads((singapore.LOCAL / filename).read_text(encoding="utf-8"))
            self.assertEqual(committed, document, f"{filename}: rerun scripts/build_singapore_map.py")

    def test_every_result_seat_gets_one_shape_on_the_island(self):
        layer = json.loads((singapore.LOCAL / singapore.OUTPUTS[0]).read_text(encoding="utf-8"))
        _, features = boundaries.validate_topology(layer, "dun", singapore.OUTPUTS[0])
        rows = json.loads((singapore.ROOT / "data/build/states/singapore/1963.json").read_text())["rows"]
        check = boundaries.audit_join(rows, features, "dun", 1963, "singapore", "Singapore", 1963)
        self.assertEqual((len(features), check["directCodeMatches"]), (51, 51))
        for arc in layer["arcs"]:
            for lon, lat in arc:
                self.assertTrue(103.5 < lon < 104.2 and 1.1 < lat < 1.5, (lon, lat))

    def test_join_audit_includes_singapore_and_meets_its_pinned_floor(self):
        catalogue = boundaries.read_json(boundaries.BOUNDARIES / "catalogue.json")
        layer = json.loads((singapore.LOCAL / singapore.OUTPUTS[0]).read_text(encoding="utf-8"))
        _, features = boundaries.validate_topology(layer, "dun", singapore.OUTPUTS[0])
        # Only Singapore's layer is committed; the other vintages are empty stand-ins here.
        assets = {
            f"{region}_{year}_{'parlimen' if kind == 'parliament' else 'dun'}.topojson":
                {"year": year, "features": features if (kind, region) == ("dun", "singapore") else []}
            for kind, regions in catalogue["kinds"].items()
            for region, config in regions.items() for year in config["years"]
        }
        checks = [c for c in boundaries.audit_election_joins(catalogue, assets) if c["region"] == "singapore"]
        self.assertEqual([boundaries.check_key(c) for c in checks], ["dun|Singapore|1963"])
        pinned = boundaries.read_json(boundaries.JOIN_THRESHOLDS)
        pinned["checks"] = {key: value for key, value in pinned["checks"].items() if "Singapore" in key}
        self.assertEqual(boundaries.threshold_issues(checks, pinned), [])


if __name__ == "__main__":
    unittest.main()
