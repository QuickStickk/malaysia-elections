import tempfile
import unittest
from pathlib import Path

import build_boundaries
import build_data


class ReportPathTests(unittest.TestCase):
    def test_baseline_path_is_written_the_same_way_on_every_system(self):
        report, _ = build_data._check_baseline({}, update_baseline=False)
        self.assertEqual(report["file"], "data/known-warnings.json")

    def test_local_boundary_layer_source_path_is_written_the_same_way_on_every_system(self):
        task = ("singapore", 1963, "dun", "dun")
        item = build_boundaries.load_local(task, "singapore_1963_dun.topojson")
        self.assertEqual(item["url"], "data/boundaries/local/singapore_1963_dun.topojson")


class GeneratedFileTests(unittest.TestCase):
    def test_json_is_written_with_the_same_line_endings_on_every_system(self):
        for module in (build_data, build_boundaries):
            with self.subTest(module=module.__name__), tempfile.TemporaryDirectory() as folder:
                target = Path(folder) / "out.json"
                module.write_json(target, {"a": 1})
                self.assertEqual(target.read_bytes(), b'{\n  "a": 1\n}\n')


if __name__ == "__main__":
    unittest.main()
