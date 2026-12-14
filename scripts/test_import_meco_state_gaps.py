import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import import_meco_state_gaps as imp  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def stat(**override):
    base = {"votes_valid": "100", "majority": "20", "n_candidates": "2", "ballots_issued": "112",
            "votes_rejected": "5", "ballots_not_returned": "7", "voters_total": "200"}
    base.update(override)
    return base


def cands(votes):
    return [{"votes": str(v)} for v in votes]


class ValidateSeatTests(unittest.TestCase):
    def check(self, votes, **override):
        c = cands(votes)
        imp.validate_seat("seat", c, stat(**override), max(c, key=lambda x: int(x["votes"])))

    def test_consistent_seat_passes(self):
        self.check([60, 40])

    def test_votes_must_add_up(self):
        with self.assertRaisesRegex(SystemExit, "votes_valid"):
            self.check([60, 41])

    def test_majority_must_match(self):
        with self.assertRaisesRegex(SystemExit, "majority"):
            self.check([60, 40], majority="21")

    def test_candidate_count_must_match(self):
        with self.assertRaisesRegex(SystemExit, "n_candidates"):
            self.check([60, 40], n_candidates="3")

    def test_ballots_must_reconcile(self):
        with self.assertRaisesRegex(SystemExit, "ballots_issued"):
            self.check([60, 40], ballots_issued="150")

    def test_tied_top_is_rejected(self):
        with self.assertRaisesRegex(SystemExit, "top vote-getter"):
            self.check([50, 50], majority="0")

    def test_independent_label(self):
        self.assertEqual(imp.party_name("BEBAS"), "INDEPENDENT")
        self.assertEqual(imp.party_name("DAP"), "DAP")


class BuiltDataTests(unittest.TestCase):
    """Invariants of the committed normalised files."""

    @classmethod
    def setUpClass(cls):
        cls.docs = {p.stem: json.loads(p.read_text(encoding="utf-8"))
                    for p in sorted((ROOT / "data/states/history").glob("meco-*.json"))}

    def test_expected_elections_present(self):
        got = {(d["state"], int(y)) for d in self.docs.values() for y in d["elections"]}
        self.assertEqual(got, set(imp.WANTED))
        self.assertEqual(len(got), 24)

    def test_peninsular_seat_totals(self):
        for year in ("2004", "2008"):
            seats = sum(len(d["elections"][year]) for d in self.docs.values() if year in d["elections"])
            self.assertEqual(seats, 445, year)

    def test_rows_are_internally_consistent(self):
        for doc in self.docs.values():
            for year, rows in doc["elections"].items():
                self.assertEqual([int(r["code"][2:]) for r in rows], list(range(1, len(rows) + 1)))
                for r in rows:
                    names = [c["name"] for c in r["candidates"]]
                    self.assertIn(r["winnerCandidate"], names)
                    if r["uncontested"]:
                        self.assertEqual(len(names), 1)
                        self.assertIsNone(r["validVotes"])
                        self.assertIsNone(r["majority"])
                        self.assertIsNone(r["turnout"])
                        self.assertIsNone(r["candidates"][0]["votes"])
                    else:
                        votes = [c["votes"] for c in r["candidates"]]
                        self.assertEqual(sum(votes), r["validVotes"])
                        top = max(r["candidates"], key=lambda c: c["votes"])
                        self.assertEqual(top["name"], r["winnerCandidate"])
                        self.assertEqual(r["majority"], sorted(votes)[-1] - sorted(votes)[-2])
                        self.assertTrue(0 < r["turnout"] <= 100)

    def test_every_dataset_is_in_the_manifest(self):
        manifest = json.loads((ROOT / "data/states/manifest.json").read_text(encoding="utf-8"))
        listed = {(s["name"], int(d["year"])) for s in manifest for d in s["datasets"]
                  if d["file"].startswith("history/meco-")}
        self.assertEqual(listed, set(imp.WANTED))


if __name__ == "__main__":
    unittest.main()
