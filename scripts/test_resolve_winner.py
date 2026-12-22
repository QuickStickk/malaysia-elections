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

    def test_refuses_missing_votes_wrong_labels_and_wrong_seats(self):
        def with_vote(votes):
            row = copy.deepcopy(ROW)
            row["candidates"][1]["votes"] = votes
            return row
        cases = {
            "missing votes": (with_vote(None), FIX),
            "no recorded majority": ({**copy.deepcopy(ROW), "majority": None}, FIX),
            "source winner is a party": ({**copy.deepcopy(ROW), "winner": "USNO"}, FIX),
            "candidate is not an independent": ({**copy.deepcopy(ROW), "majority": 10, "candidates": [
                {"name": "A", "party": "USNO", "votes": 30}, {"name": "C", "party": "Independent", "votes": 20}]}, FIX),
            "wrong seat name": (copy.deepcopy(ROW), {**FIX, "row": {"code": "P. 1", "name": "LABUAN"}}),
            "wrong seat code": (copy.deepcopy(ROW), {**FIX, "row": {"code": "P. 2", "name": "SILAM"}}),
        }
        for label, (row, fix) in cases.items():
            with self.subTest(label), self.assertRaises(ValueError):
                self.apply(row, fix=fix)

    def test_exactly_ten_named_seats_are_corrected_and_each_says_it_is_unverified(self):
        document = json.loads((ROOT / "data/source-corrections.json").read_text(encoding="utf-8"))
        fixes = [c for c in document["corrections"] if c["type"] == "resolve_winner"]
        self.assertEqual(len(fixes), 10)
        self.assertEqual(len({(c["level"], c["year"], c["state"], c["row"]["name"]) for c in fixes}), 10)
        for fix in fixes:
            self.assertIn("not been checked against the SPR gazette", fix["description"])
        applied = json.loads((ROOT / "data/build/validation-report.json").read_text(encoding="utf-8"))
        self.assertEqual({c["id"] for c in applied["sourceCorrections"]["applied"]},
                         {c["id"] for c in document["corrections"]})

    def test_no_winner_is_left_unresolved_in_the_compiled_data(self):
        report = json.loads((ROOT / "data/build/validation-report.json").read_text(encoding="utf-8"))
        self.assertNotIn("winner_candidate_unresolved", report["warnings"])


if __name__ == "__main__":
    unittest.main()
