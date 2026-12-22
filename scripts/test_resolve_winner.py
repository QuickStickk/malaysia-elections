import copy
import json
import unittest

from build_data import ROOT, apply_source_corrections

ROW = {"code": "P. 1", "name": "SILAM", "state": "SABAH", "winner": "INDEPENDENT", "majority": 10,
       "candidates": [{"name": "A", "party": "Independent", "votes": 30},
                      {"name": "B", "party": "USNO", "votes": 20},
                      {"name": "C", "party": "Independent", "votes": 5}]}
FIX = {"id": "x", "type": "resolve_winner", "level": "federal", "state": "Sabah", "year": 1982,
       "row": {"code": "P. 1", "name": "SILAM"}, "candidate": {"name": "A", "votes": 30}, "expectedMajority": 10}


class ResolveWinnerTests(unittest.TestCase):
    def apply(self, row, level="federal", fix=FIX):
        rows = [row]
        return rows, apply_source_corrections(rows, "SABAH", 1982, [fix], level=level)

    def test_names_the_winner_and_leaves_a_note(self):
        row = copy.deepcopy(ROW)
        row["_winnerProblem"] = "ambiguous"
        rows, applied = self.apply(row)
        self.assertEqual((rows[0]["winnerCandidate"], rows[0]["winnerParty"]), ("A", "Independent"))
        self.assertNotIn("_winnerProblem", rows[0])
        self.assertEqual((len(applied), rows[0]["correctionNotes"][0]["id"]), (1, "x"))

    def test_federal_overlay_does_not_touch_a_state_dataset(self):
        rows, applied = self.apply(copy.deepcopy(ROW), level="state")
        self.assertEqual(applied, [])
        self.assertNotIn("winnerCandidate", rows[0])

    def test_refuses_when_the_evidence_does_not_hold(self):
        for change in ({"majority": 11}, {"winnerCandidate": "C"},
                       {"candidates": ROW["candidates"] + [{"name": "D", "party": "Independent", "votes": 30}]}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.apply({**copy.deepcopy(ROW), **change})
        with self.assertRaises(ValueError):  # not the top vote-getter
            self.apply(copy.deepcopy(ROW), fix={**FIX, "candidate": {"name": "C", "votes": 5}})

    def test_no_winner_is_left_unresolved_in_the_compiled_data(self):
        report = json.loads((ROOT / "data/build/validation-report.json").read_text(encoding="utf-8"))
        self.assertNotIn("winner_candidate_unresolved", report["warnings"])


if __name__ == "__main__":
    unittest.main()
