import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Sarawak2026Tests(unittest.TestCase):
    def setUp(self):
        document = json.loads((ROOT / "data/states/history/sarawak-2026.json").read_text(encoding="utf-8"))
        self.rows = document["elections"]["2026"]

    def test_seat_and_candidate_counts(self):
        contested = [r for r in self.rows if not r["uncontested"]]
        self.assertEqual((len(self.rows), len(contested)), (82, 53))
        self.assertEqual(sum(len(r["candidates"]) for r in contested), 139)
        self.assertEqual(sum(r["validVotes"] for r in contested), 730944)

    def test_uncontested_seats_carry_no_invented_figures(self):
        unopposed = [r for r in self.rows if r["uncontested"]]
        self.assertEqual(len(unopposed), 29)
        for row in unopposed:
            self.assertEqual(len(row["candidates"]), 1)
            for field in ("majority", "turnout", "validVotes"):
                self.assertIsNone(row[field], row["code"])
            self.assertIsNone(row["candidates"][0]["votes"])

    def test_winners_are_top_vote_getters_and_majorities_agree(self):
        for row in self.rows:
            if row["uncontested"]:
                continue
            votes = sorted((c["votes"] for c in row["candidates"]), reverse=True)
            winner = next(c for c in row["candidates"] if c["name"] == row["winnerCandidate"])
            self.assertEqual(winner["votes"], votes[0], row["code"])
            self.assertEqual(row["majority"], votes[0] - votes[1], row["code"])
            self.assertEqual(row["validVotes"], sum(votes), row["code"])

    def test_seat_totals_match_reported_result(self):
        from collections import Counter
        groups = Counter(r["group"] for r in self.rows)
        self.assertEqual(dict(groups), {"GPS": 77, "PH": 3, "PBM": 1, "INDEPENDENT": 1})


if __name__ == "__main__":
    unittest.main()
