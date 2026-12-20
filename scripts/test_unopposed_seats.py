import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "data" / "build" / "states"

# Unopposed seats per Sarawak state election, as reviewed against secondary reports of each
# election (Malaysiakini and Wikipedia for 2006; an independent comparison with the election
# archive and Sarawak government reporting for the other years, not checked against SPR
# returns). A year not listed here has none. These numbers are pinned so that an incomplete
# or mistaken import cannot change how many seats the Atlas calls unopposed without a review.
SARAWAK_UNOPPOSED = {1979: 4, 1983: 3, 1991: 2, 1996: 19, 2001: 4, 2006: 2, 2016: 2, 2026: 29}


def load(state, year):
    return json.loads((BUILD / state / f"{year}.json").read_text(encoding="utf-8"))["rows"]


class SarawakUnopposedCountTests(unittest.TestCase):
    def test_unopposed_counts_per_election_are_pinned(self):
        found = {}
        for path in sorted((BUILD / "sarawak").glob("[0-9]*.json")):
            rows = json.loads(path.read_text(encoding="utf-8"))["rows"]
            count = sum(1 for row in rows if row["uncontested"])
            if count:
                found[int(path.stem)] = count
        self.assertEqual(found, SARAWAK_UNOPPOSED)


class UnopposedRowShapeTests(unittest.TestCase):
    def test_every_unopposed_seat_has_one_candidate_and_no_invented_figures(self):
        checked = 0
        for path in sorted(BUILD.glob("*/[0-9]*.json")):
            rows = json.loads(path.read_text(encoding="utf-8"))["rows"]
            for row in rows:
                if not row["uncontested"]:
                    continue
                checked += 1
                where = f"{path.parent.name}/{path.stem} {row['id']}"
                self.assertEqual(len(row["candidates"]), 1, where)
                for field in ("majority", "turnout", "validVotes"):
                    self.assertIn(row.get(field), (None, 0) if field == "majority" else (None,), f"{where} {field}")
        self.assertGreater(checked, 100)

    def test_no_contested_seat_shows_zero_turnout_or_valid_votes(self):
        for path in sorted(BUILD.glob("*/[0-9]*.json")):
            rows = json.loads(path.read_text(encoding="utf-8"))["rows"]
            for row in rows:
                if row["uncontested"]:
                    continue
                where = f"{path.parent.name}/{path.stem} {row['id']}"
                self.assertNotEqual(row.get("turnout"), 0, where)
                self.assertNotEqual(row.get("validVotes"), 0, where)


if __name__ == "__main__":
    unittest.main()
