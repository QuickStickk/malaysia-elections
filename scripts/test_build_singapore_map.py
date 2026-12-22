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


if __name__ == "__main__":
    unittest.main()
