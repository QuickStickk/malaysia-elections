#!/usr/bin/env python3
"""Build data/states/history/sarawak-2026.json from the preserved MECo files.

Inputs (kept verbatim in data/states/source/):
  2026-sarawak-meco-ballots.csv  rows of ElectionData.MY headline_ballots.csv for
                                 2026-12-12 SE-13 Sarawak (CC0, MECo).
  2026-sarawak-meco-stats.csv    per-seat voters_total, ballots_issued and
                                 votes_rejected from headline_stats.csv for the same election.

Everything is computed from those two files and cross-checked (candidate votes
vs valid votes, majorities, uncontested seats). Uncontested seats carry no votes,
majority, turnout or valid-vote figures: none exist and none are invented.
Stdlib only. Run: python3 scripts/import_sarawak_2026.py
"""
from __future__ import annotations

import csv
import json
import re
from collections import OrderedDict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "states" / "source"
OUT = ROOT / "data" / "states" / "history" / "sarawak-2026.json"
HISTORY = ROOT / "data" / "states" / "history" / "sarawak.json"


def clean_party(party: str) -> str:
    return "INDEPENDENT" if party == "BEBAS" else party


def norm(text: str) -> str:
    return re.sub(r"[^A-Z0-9]+", " ", text.upper().replace("`", "'")).strip()


def main() -> None:
    ballots = list(csv.DictReader((SRC / "2026-sarawak-meco-ballots.csv").open(encoding="utf-8")))
    stats = {int(r["seat_no"]): r for r in csv.DictReader((SRC / "2026-sarawak-meco-stats.csv").open(encoding="utf-8"))}
    seats: "OrderedDict[str, list[dict]]" = OrderedDict()
    for row in ballots:
        seats.setdefault(row["seat"], []).append(row)
    if len(seats) != 82 or len(stats) != 82:
        raise SystemExit(f"expected 82 seats, got {len(seats)} ballots / {len(stats)} stats")

    prior = {r["code"]: r for r in json.loads(HISTORY.read_text(encoding="utf-8"))["elections"]["2021"]}
    rows = []
    for seat, cands in seats.items():
        match = re.match(r"N\.(\d{2}) (.+)$", seat)
        number, name = int(match.group(1)), match.group(2).upper()
        code = f"N. {number:02d}"
        st = stats[number]
        voters = int(st["voters_total"])
        uncontested = len(cands) == 1 and cands[0]["result"] == "won_uncontested"
        candidates = []
        for c in sorted(cands, key=lambda c: int(c["ballot_order"])):
            candidates.append({
                "name": c["name_on_ballot"].upper(),
                "party": clean_party(c["party"]),
                "coalition": None if c["coalition"] in ("", "ALONE") else c["coalition"],
                "votes": None if uncontested else int(c["votes"]),
                "lostDeposit": c["result"] == "lost_deposit",
            })
        winners = [c for c, raw in zip(candidates, sorted(cands, key=lambda c: int(c["ballot_order"])))
                   if raw["result"] in ("won", "won_uncontested")]
        if len(winners) != 1:
            raise SystemExit(f"{seat}: {len(winners)} winners")
        w = winners[0]
        label = f'{w["coalition"]} - {w["party"]}' if w["coalition"] else w["party"]
        group = w["coalition"] or w["party"]
        row = {
            "code": code, "name": name, "state": "Sarawak",
            "winner": label, "group": group,
            "winnerCandidate": w["name"], "winnerParty": w["party"],
            "electorate": voters, "uncontested": uncontested,
            "candidates": candidates, "year": 2026, "sourceSeat": seat,
        }
        before = prior.get(code)
        if before and norm(before["name"]) == norm(name):
            row["parentCode"], row["parentName"] = before["parentCode"], before["parentName"]
        if uncontested:
            row.update({"majority": None, "turnout": None, "validVotes": None})
        else:
            issued, rejected = int(st["ballots_issued"]), int(st["votes_rejected"])
            valid = sum(c["votes"] for c in candidates)
            ordered = sorted((c["votes"] for c in candidates), reverse=True)
            if not 0 <= issued - rejected - valid <= 200:
                raise SystemExit(f"{seat}: issued/rejected/valid do not reconcile")
            if max(candidates, key=lambda c: c["votes"]) is not w:
                raise SystemExit(f"{seat}: recorded winner is not the top vote-getter")
            row.update({"majority": ordered[0] - ordered[1], "turnout": round(issued / voters * 100, 2), "validVotes": valid})
        rows.append(row)

    contested = [r for r in rows if not r["uncontested"]]
    assert len(rows) == 82 and len(contested) == 53 and sum(len(r["candidates"]) for r in contested) == 139
    document = {
        "schemaVersion": 1,
        "state": "Sarawak",
        "source": "ElectionData.MY MECo headline_ballots / headline_stats (CC0), derived from Election Commission returns; not independently verified against the SPR gazette",
        "sourceMethod": "scripts/import_sarawak_2026.py from data/states/source/2026-sarawak-meco-*.csv",
        "elections": {"2026": rows},
    }
    OUT.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"Wrote {OUT.relative_to(ROOT)}: {len(rows)} seats, {len(contested)} contested, "
          f"{sum(len(r['candidates']) for r in contested)} contested candidates, "
          f"{sum(r['validVotes'] for r in contested)} valid votes")


if __name__ == "__main__":
    main()
