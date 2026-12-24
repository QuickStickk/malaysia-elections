#!/usr/bin/env python3
"""Fill the state-election gaps from the ElectionData.MY MECo data lake (CC0).

Elections covered (all missing from the Tindak Malaysia source files):
  * 2004 and 2008 state elections of the 11 Peninsular states
  * Melaka 2021
  * Sarawak 1974

Two sub-commands, both stdlib only:

  extract  Copy the matching rows, verbatim and with the original headers, from the full
           MECo files headline_ballots.csv / headline_stats.csv into
             data/states/source/meco-state-gaps-ballots.csv
             data/states/source/meco-state-gaps-stats.csv
           usage: import_meco_state_gaps.py extract BALLOTS.csv STATS.csv

  build    Read those two preserved files and write one normalised JSON per state,
             data/states/history/meco-<slug>.json
           Every figure is taken from the source or computed from it; nothing is invented.
           Uncontested seats carry no votes, majority, turnout or valid-vote figures.
           The build stops if any seat fails a check (see validate_seat).
           usage: import_meco_state_gaps.py build

The checks per contested seat: candidate votes add up to votes_valid; the recorded
majority equals top minus runner-up; the winner is the top vote-getter; the candidate
count matches n_candidates; ballots_issued - votes_rejected - ballots_not_returned equals
votes_valid. No parliamentary parent is recorded because MECo does not supply one.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from collections import OrderedDict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "states" / "source"
HISTORY = ROOT / "data" / "states" / "history"
MANIFEST = ROOT / "data" / "states" / "manifest.json"
BALLOTS = SRC / "meco-state-gaps-ballots.csv"
STATS = SRC / "meco-state-gaps-stats.csv"

PENINSULAR = [
    "Johor", "Kedah", "Kelantan", "Melaka", "Negeri Sembilan", "Pahang",
    "Perak", "Perlis", "Pulau Pinang", "Selangor", "Terengganu",
]
# (state, year) pairs to import. Dates are the MECo polling dates; each pair has exactly one.
WANTED = sorted(
    {(state, year) for state in PENINSULAR for year in (2004, 2008)}
    | {("Melaka", 2021), ("Sarawak", 1974)}
)
SOURCE_NOTE = (
    "ElectionData.MY MECo headline_ballots / headline_stats (CC0), derived from Election "
    "Commission returns; not independently verified against the SPR gazette"
)
METHOD = (
    "scripts/import_meco_state_gaps.py build from "
    "data/states/source/meco-state-gaps-ballots.csv and meco-state-gaps-stats.csv"
)


def wanted(row: dict[str, str]) -> bool:
    return row["election"].startswith("SE-") and (row["state"], int(row["date"][:4])) in WANTED


def extract(ballots_in: Path, stats_in: Path) -> None:
    for source, target in ((ballots_in, BALLOTS), (stats_in, STATS)):
        with source.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            fields = reader.fieldnames
            rows = [row for row in reader if wanted(row)]
        with target.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        print(f"{target.relative_to(ROOT)}: {len(rows)} rows")


def read(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def party_name(party: str) -> str:
    return "INDEPENDENT" if party == "BEBAS" else party


def validate_seat(label: str, cands: list[dict[str, str]], stat: dict[str, str], winner: dict[str, str]) -> None:
    votes = [int(c["votes"]) for c in cands]
    ordered = sorted(votes, reverse=True)
    problems = []
    if sum(votes) != int(stat["votes_valid"]):
        problems.append(f"candidate votes {sum(votes)} != votes_valid {stat['votes_valid']}")
    if ordered[0] - ordered[1] != int(stat["majority"]):
        problems.append(f"majority {ordered[0] - ordered[1]} != recorded {stat['majority']}")
    if int(winner["votes"]) != ordered[0] or votes.count(ordered[0]) != 1:
        problems.append("winner is not the unique top vote-getter")
    if len(cands) != int(stat["n_candidates"]):
        problems.append(f"{len(cands)} candidates != n_candidates {stat['n_candidates']}")
    issued, rejected = int(stat["ballots_issued"]), int(stat["votes_rejected"])
    unreturned = int(stat["ballots_not_returned"])
    if issued - rejected - unreturned != int(stat["votes_valid"]):
        problems.append("ballots_issued - votes_rejected - ballots_not_returned != votes_valid")
    if int(stat["voters_total"]) <= 0:
        problems.append("no electorate")
    if problems:
        raise SystemExit(f"{label}: " + "; ".join(problems))


def build() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    slugs = {entry["name"]: entry["slug"] for entry in manifest}
    stats = {(r["state"], r["date"], r["seat"]): r for r in read(STATS)}
    grouped: "OrderedDict[tuple[str, int], OrderedDict[str, list[dict[str, str]]]]" = OrderedDict()
    dates: dict[tuple[str, int], set[str]] = {}
    for row in read(BALLOTS):
        key = (row["state"], int(row["date"][:4]))
        grouped.setdefault(key, OrderedDict()).setdefault(row["seat"], []).append(row)
        dates.setdefault(key, set()).add(row["date"])
    if sorted(grouped) != WANTED:
        raise SystemExit("source files do not contain exactly the wanted elections")
    if any(len(d) != 1 for d in dates.values()):
        raise SystemExit("an election has more than one polling date")

    documents: dict[str, dict] = {}
    for (state, year), seats in grouped.items():
        (date,) = dates[(state, year)]
        rows = []
        for seat, raw in seats.items():
            raw = sorted(raw, key=lambda c: int(c["ballot_order"]))
            match = re.match(r"N\.(\d{2,3}) (.+)$", seat)
            if not match:
                raise SystemExit(f"{state} {year}: unexpected seat label {seat!r}")
            code, name = f"N.{match.group(1)}", match.group(2).upper()
            stat = stats.get((state, date, seat))
            if stat is None:
                raise SystemExit(f"{state} {year} {seat}: no stats row")
            uncontested = len(raw) == 1 and raw[0]["result"] == "won_uncontested"
            winners = [c for c in raw if c["result"] in ("won", "won_uncontested")]
            if len(winners) != 1:
                raise SystemExit(f"{state} {year} {seat}: {len(winners)} winners")
            winner = winners[0]
            if not uncontested:
                validate_seat(f"{state} {year} {seat}", raw, stat, winner)
            candidates = [
                {
                    "name": c["name_on_ballot"].upper(),
                    "party": party_name(c["party"]),
                    "coalition": None if c["coalition"] in ("", "ALONE") else c["coalition"],
                    "votes": None if uncontested else int(c["votes"]),
                    "lostDeposit": c["result"] == "lost_deposit",
                }
                for c in raw
            ]
            win = candidates[raw.index(winner)]
            group = win["coalition"] or win["party"]
            row = {
                "code": code, "name": name, "state": state,
                "winner": f'{win["coalition"]} - {win["party"]}' if win["coalition"] else win["party"],
                "group": group, "winnerCandidate": win["name"], "winnerParty": win["party"],
                "electorate": int(stat["voters_total"]), "uncontested": uncontested,
                "candidates": candidates, "year": year, "sourceSeat": seat,
            }
            if uncontested:
                row.update({"majority": None, "turnout": None, "validVotes": None})
            else:
                issued = int(stat["ballots_issued"])
                ordered = sorted((c["votes"] for c in candidates), reverse=True)
                row.update({
                    "majority": ordered[0] - ordered[1],
                    "turnout": round(issued / row["electorate"] * 100, 2),
                    "validVotes": sum(c["votes"] for c in candidates),
                })
            rows.append(row)
        numbers = [int(r["code"][2:]) for r in rows]
        if numbers != list(range(1, len(rows) + 1)):
            raise SystemExit(f"{state} {year}: seat numbers are not 1..{len(rows)}")
        documents.setdefault(state, {
            "schemaVersion": 1, "state": state, "source": SOURCE_NOTE, "sourceMethod": METHOD, "elections": {},
        })["elections"][str(year)] = rows
        print(f"{state} {year}: {len(rows)} seats, {sum(r['uncontested'] for r in rows)} uncontested, "
              f"{sum(len(r['candidates']) for r in rows)} candidate entries")

    for state, document in documents.items():
        path = HISTORY / f"meco-{slugs[state]}.json"
        path.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        print(f"wrote {path.relative_to(ROOT)}")


def main(argv: list[str]) -> None:
    if len(argv) == 4 and argv[1] == "extract":
        extract(Path(argv[2]), Path(argv[3]))
    elif len(argv) == 2 and argv[1] == "build":
        build()
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv)
