#!/usr/bin/env python3
"""Build the Atlas's browser-ready JSON from its preserved source files.

Uses only the Python standard library. Source CSVs and migrated Sabah/Sarawak
JSON remain untouched; generated files are disposable build artefacts.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any, Callable
from io import StringIO

from state_names import canonical_state

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "data" / "build"


def read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8-sig") as handle:
        return json.load(handle)


def mark_unopposed_history_rows(rows: list[dict[str, Any]]) -> int:
    """A migrated seat with exactly one candidate and no vote count was won unopposed.

    The migrated Sarawak history marks none of its unopposed seats as such. Marking them
    lets the interface treat them as the 2026 import does: no votes, majority or turnout.
    Sarawak 2006 N.37 Daro and N.50 Dalat also carry a placeholder 0 for turnout and valid
    votes, which would show as "0.0% turnout"; a zero there is not a measurement, so it
    becomes empty, as for every other seat without figures. Nothing else changes.
    """
    changed = 0
    for row in rows:
        candidates = row.get("candidates") or []
        if len(candidates) != 1 or candidates[0].get("votes") is not None:
            continue
        if not row.get("uncontested"):
            row["uncontested"] = True
            changed += 1
        if row.get("turnout") == 0 and row.get("validVotes") == 0:
            row["turnout"] = None
            row["validVotes"] = None
    return changed


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",   # the committed build is LF; Windows would otherwise rewrite every file
    )


def norm_header(value: str) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip().upper()).rstrip(".")


def header_key(value: str) -> str:
    """Normalize known spelling drift in source column headings."""
    value = norm_header(value)
    return value.replace("INDEPDENDENT", "INDEPENDENT")


def find_header(headers: list[str], choices: tuple[str, ...]) -> str | None:
    indexed = {header_key(header): header for header in headers}
    for choice in choices:
        match = indexed.get(header_key(choice))
        if match is not None:
            return match
    return None


def cell(row: dict[str, str | None], header: str | None) -> str:
    if not header:
        return ""
    value = row.get(header)
    return str(value or "").strip()


# Markers that mean "the source deliberately has no figure here". They are
# treated like an empty cell, not as malformed data.
UNAVAILABLE_MARKERS = {"-", "--", "\u2013", "\u2014", "N/A", "NA", "N.A.", "NIL", "NULL", "NONE"}


def parse_number(value: Any) -> tuple[int | float | None, str]:
    """Parse a source numeric cell and say what kind of cell it was.

    Returns (value, status) where status is one of:
      "empty"       the cell was blank or held an explicit unavailable marker
      "ok"          the cell held a finite number
      "malformed"   the cell held something that is not a finite number
    A malformed cell yields None like an empty one, but callers must record the
    difference (see the malformed_numeric_value audit flag).
    """
    if value is None:
        return None, "empty"
    original = str(value).strip()
    if not original or original.upper() in UNAVAILABLE_MARKERS:
        return None, "empty"
    text = original
    # At most one "%", and only as the final character: "80%%" and "8%0" are malformed.
    if text.endswith("%"):
        text = text[:-1].rstrip()
    if "%" in text:
        return None, "malformed"
    # Thousands separators must be well formed ("1,234" or "12,345,678"); "1,23" is
    # malformed, not 123.
    if "," in text:
        if not re.fullmatch(r"[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?", text):
            return None, "malformed"
        text = text.replace(",", "")
    try:
        result = float(text)
    except ValueError:
        return None, "malformed"
    if result != result or result in (float("inf"), float("-inf")):
        return None, "malformed"
    return (int(result) if result.is_integer() else result), "ok"


def parse_count(value: Any) -> tuple[int | None, str]:
    """Parse a cell that must hold a whole count (votes, electorate, majority, ballots).

    Same statuses as parse_number, but stricter: a percent sign ("1,234%") or a
    fractional value ("12.5") is "malformed", never a valid count. An integral
    value written with a decimal point ("5.0") is accepted as 5. Negative counts
    still parse; the audit reports them under their own warnings.
    """
    original = "" if value is None else str(value)
    if "%" in original:
        return None, "malformed"
    parsed, status = parse_number(value)
    if status == "ok" and not isinstance(parsed, int):
        return None, "malformed"
    return parsed, status


def number(value: Any) -> int | float | None:
    """Numeric value of a cell, or None when blank or malformed (see parse_number)."""
    return parse_number(value)[0]


def group_party(value: str) -> str:
    text = str(value or "Not recorded").strip() or "Not recorded"
    return text.split(" - ", 1)[0].strip()


def normalize_party_name(value: str) -> str:
    text = str(value or "").strip()
    if not text:
        return "Not recorded"
    if text.upper() == "DIRECT":
        return "Direct (no party)"
    if re.match(r"^(INDEPENDENT|BEBAS)(?:\s*\(\d+\))?(?:\s*-.*)?$", text, re.I):
        return "Independent"
    return text


def winning_party_name(winner: str, candidate: dict[str, Any] | None) -> str:
    label = str(winner or "").strip()
    if re.match(r"^(INDEPENDENT|BEBAS)(?:\s*-|$)", label, re.I):
        return "Independent"
    parts = re.split(r"\s+-\s+", label)
    if len(parts) > 1:
        return normalize_party_name(" - ".join(parts[1:]))
    candidate_party = normalize_party_name(
        str(candidate.get("party", "")) if candidate else ""
    )
    coalition_labels = {"BN", "PH", "PN", "GPS", "GRS", "PR", "SABAH ALLIANCE"}
    if candidate_party != "Not recorded" and candidate_party.upper() not in coalition_labels:
        return candidate_party
    if label.upper() in coalition_labels:
        return "Not recorded"
    return normalize_party_name(label)


def match_winner_candidate(
    winner_label: str, candidates: list[dict[str, Any]]
) -> tuple[dict[str, Any] | None, str | None]:
    """Find the candidate the source's winning-party label points at.

    Only source labels are used. Vote totals are never consulted, so a source
    whose recorded winner is not the top vote-getter stays visible to the
    winner_is_not_top_vote_getter audit instead of being "repaired".

    Returns (candidate, None) for exactly one match, otherwise (None, reason)
    with reason "no_match" or "ambiguous". Tiers, most specific first:
      1. the candidate's own source party label equals the winning label
      2. the label's party part ("SF - LPM" -> LPM) names one candidate, narrowed by
         its coalition prefix if several share the party
      3. the label's group (coalition or party) names one candidate
    A tier that matches several candidates is ambiguous and is not widened.
    """
    label = re.sub(r"\s+", " ", str(winner_label or "")).strip().upper()
    if not label or not candidates:
        return None, "no_match"
    if label in {"INDEPENDENT", "BEBAS"} or re.match(r"^(INDEPENDENT|BEBAS)\s*-", label):
        independents_exact = [
            c for c in candidates
            if re.sub(r"\s+", " ", str(c.get("sourcePartyLabel") or "")).strip().upper() == label
        ]
        if len(independents_exact) == 1:
            return independents_exact[0], None
        if len(independents_exact) > 1:
            return None, "ambiguous"
        independents = [c for c in candidates if str(c.get("party") or "").upper() == "INDEPENDENT"]
        if len(independents) == 1:
            return independents[0], None
        return None, "ambiguous" if independents else "no_match"

    exact = [
        c for c in candidates
        if re.sub(r"\s+", " ", str(c.get("sourcePartyLabel") or "")).strip().upper() == label
    ]
    if len(exact) == 1:
        return exact[0], None
    if len(exact) > 1:
        return None, "ambiguous"

    group = group_party(label).upper()
    parts = re.split(r"\s+-\s+", label)
    if len(parts) > 1:
        party_part = normalize_party_name(" - ".join(parts[1:])).upper()
        by_party = [c for c in candidates if str(c.get("party") or "").upper() == party_part]
        if len(by_party) == 1:
            return by_party[0], None
        if len(by_party) > 1:
            narrowed = [c for c in by_party if str(c.get("coalition") or "").upper() == group]
            if len(narrowed) == 1:
                return narrowed[0], None
            return None, "ambiguous"

    by_group = [
        c for c in candidates
        if str(c.get("party") or "").upper() == group
        or str(c.get("coalition") or "").upper() == group
    ]
    if len(by_group) == 1:
        return by_group[0], None
    return None, "ambiguous" if by_group else "no_match"


def assign_internal_ids(rows: list[dict[str, Any]]) -> None:
    """Give every row an id that is unique within its dataset.

    A row with a unique source code keeps that code as its id, which keeps
    existing #sel=<code> links working. A row with a missing or repeated code
    gets "row-<n>", where n is its 1-based position among the source rows. That
    form can never be mistaken for a source code and is stable for a given file.
    """
    taken: set[str] = set()
    for row in rows:
        code = row.get("code")
        if code and code not in taken:
            taken.add(code)
            row["id"] = code
    for row in rows:
        if row.get("id") is not None:
            continue
        candidate = f"row-{row.pop('_position')}"
        while candidate in taken:
            candidate += "x"
        taken.add(candidate)
        row["id"] = candidate
    for row in rows:
        row.pop("_position", None)


def finalise_ids(rows: list[dict[str, Any]]) -> None:
    """Assign ids once a dataset's rows are final (one election, one state).

    Must run after rows are filtered to a single dataset: national state CSVs hold
    every state, and each state restarts its codes at N.01, so assigning over the
    whole file would treat the second state's valid codes as duplicates.
    """
    for position, row in enumerate(rows, start=1):
        row["_position"] = position
        row.pop("id", None)
    assign_internal_ids(rows)


BALLOT_HEADERS = {
    "issued": ("TOTAL BALLOTS ISSUED", "TOTAL BALLOT ISSUED"),
    "unreturned": ("TOTAL UNRETURNED BALLOTS", "TOTAL UNRETURNED VOTES"),
    "rejected": ("TOTAL REJECTED VOTES", "TOTAL REJECTED BALLOTS"),
}


def _figure(
    raw: dict[str, str | None],
    header: str | None,
    label: str | None,
    numeric_issues: list[dict[str, str]] | None,
) -> dict[str, Any]:
    """Read one validation input, keeping blank, malformed and valid distinct.

    status is "absent" (the source file has no such column), "empty" (the column
    exists but this cell is blank), "malformed" or "ok". Blank never becomes 0.
    A malformed cell is reported under malformed_numeric_value when the caller
    passes a label (TOTAL VALID VOTES is already reported by its own read).
    """
    if header is None:
        return {"value": None, "status": "absent"}
    text = cell(raw, header)
    value, status = parse_count(text)
    if status == "malformed" and label and numeric_issues is not None:
        numeric_issues.append({"field": label, "sourceValue": text})
    return {"value": value, "status": status}


COALITION_LABELS = {"BN", "ALLIANCE", "GPS", "GRS", "PH", "PN", "PR", "SABAH ALLIANCE"}


def _find_columns(headers: list[str], year: int, kind: str) -> dict[str, str | None]:
    """Locate each column, failing when a required one is missing."""
    is_state = kind == "state"
    code_header = find_header(
        headers,
        (
            ("STATE CONSTITUENCY CODE", "DUN CONSTITUENCY CODE", "UNIQUE CODE")
            if is_state
            else (
                "PARLIAMENTARY CONSTITUENCY CODE",
                "FEDERAL LEGISLATIVE CONSTITUENCY CODE",
                "UNIQUE CODE",
            )
        ),
    )
    name_header = find_header(
        headers,
        (
            ("STATE CONSTITUENCY NAME", "DUN CONSTITUENCY NAME", "STATE CONSTITUENCY")
            if is_state
            else (
                "PARLIAMENTARY CONSTITUENCY NAME",
                "FEDERAL LEGISLATIVE COUNCIL CONSTITUENCY NAME",
            )
        ),
    )
    if not find_header(headers, ("STATE",)):
        raise ValueError(f"{year} {kind}: required STATE column is missing")
    if not find_header(headers, ("WINNING PARTY",)):
        raise ValueError(f"{year} {kind}: required WINNING PARTY column is missing")
    if not code_header or not name_header:
        raise ValueError(f"{year} {kind}: constituency code/name columns are missing")

    parent_code_header = find_header(
        headers, ("PARLIAMENTARY CONSTITUENCY CODE", "PARLIAMENTARY CODE")
    )
    parent_name_header = find_header(
        headers,
        ("PARLIAMENTARY CONSTITUENCY NAME", "PARLIAMENTARY NAME", "PARLIAMENTARY SEAT"),
    )
    winner_header = find_header(headers, ("WINNING PARTY",))
    majority_header = find_header(headers, ("WINNING MAJORITY",))
    turnout_header = find_header(headers, ("TURNOUT (%)", "TURNOUT"))
    electorate_header = find_header(headers, ("TOTAL ELECTORATE",))
    valid_header = find_header(headers, ("TOTAL VALID VOTES",))
    uncontested_header = find_header(headers, ("UNCONTESTED VICTORY",))
    # Ballot-reconciliation inputs. The source files spell these several ways
    # ("BALLOT" / "BALLOTS", "UNRETURNED VOTES" / "UNRETURNED BALLOTS",
    # "REJECTED VOTES" / "REJECTED BALLOTS"); each pair is the same quantity.
    issued_header = find_header(headers, BALLOT_HEADERS["issued"])
    unreturned_header = find_header(headers, BALLOT_HEADERS["unreturned"])
    rejected_header = find_header(headers, BALLOT_HEADERS["rejected"])
    declared_header = find_header(headers, ("NUMBER OF CANDIDATES",))
    return {
        "code": code_header,
        "name": name_header,
        "parent_code": parent_code_header,
        "parent_name": parent_name_header,
        "winner": winner_header,
        "majority": majority_header,
        "turnout": turnout_header,
        "electorate": electorate_header,
        "valid": valid_header,
        "uncontested": uncontested_header,
        "issued": issued_header,
        "unreturned": unreturned_header,
        "rejected": rejected_header,
        "declared": declared_header,
    }


def _count_orphan_vote_cells(
    raw: dict[str, str], candidate_headers: list[str], normalized_headers: dict[str, str]
) -> int:
    """Count vote figures that have no candidate name beside them.

    Such a row's candidate list is incomplete, so a declared count cannot be tested.
    """
    orphan_vote_cells = 0
    for candidate_header in candidate_headers:
        if cell(raw, candidate_header):
            continue
        orphan_key = header_key(
            re.sub(r" CANDIDATE(?: NAME)?$", "", candidate_header, flags=re.I)
        )
        orphan_vote = normalized_headers.get(orphan_key + " VOTE") or normalized_headers.get(
            orphan_key + " CANDIDATE VOTE"
        )
        if cell(raw, orphan_vote):
            orphan_vote_cells += 1
    return orphan_vote_cells


def _parse_candidates(
    raw: dict[str, str],
    headers: list[str],
    candidate_headers: list[str],
    normalized_headers: dict[str, str],
    read_number: Callable[..., int | float | None],
) -> list[dict[str, Any]]:
    """Turn a row's per-party columns into candidate records."""
    candidates: list[dict[str, Any]] = []
    for candidate_header in candidate_headers:
        candidate_name = cell(raw, candidate_header)
        if not candidate_name:
            continue
        header_group = re.sub(
            r" CANDIDATE(?: NAME)?$", "", candidate_header, flags=re.I
        ).strip()
        party_key = header_key(header_group)
        vote_header = normalized_headers.get(party_key + " VOTE")
        if vote_header is None:
            vote_header = normalized_headers.get(party_key + " CANDIDATE VOTE")

        party_header = find_header(headers, (header_group,))
        source_party_label = cell(raw, party_header)
        coalition: str | None = None
        if re.match(r"^(INDEPENDENT|BEBAS)(?:\s*\(\d+\))?$", header_group, re.I):
            party = "Independent"
        elif source_party_label:
            label = source_party_label.strip()
            prefixed_coalition = re.match(
                r"^(BN|ALLIANCE|GPS|GRS|PH|PN|PR)\s*-\s*(.+)$",
                label,
                re.I,
            )
            if prefixed_coalition:
                coalition = prefixed_coalition.group(1).upper()
                label = prefixed_coalition.group(2).strip()
            elif header_group.upper() in COALITION_LABELS:
                coalition = header_group.upper()
            party = normalize_party_name(label)
        elif header_group.upper() in COALITION_LABELS:
            party = "Not recorded"
            coalition = header_group.upper()
        else:
            party = normalize_party_name(header_group)

        candidate = {
            "name": candidate_name,
            "party": party,
            "votes": read_number(f"{candidate_name} votes", vote_header),
        }
        if coalition:
            candidate["coalition"] = coalition
        if source_party_label:
            candidate["sourcePartyLabel"] = source_party_label
        candidates.append(candidate)
    return candidates


def parse_csv_text(text: str, year: int, kind: str) -> list[dict[str, Any]]:
    """Mirror the existing Atlas row shape while moving parsing to build time."""
    reader = csv.DictReader(StringIO(text.lstrip("\ufeff")))
    if not reader.fieldnames:
        raise ValueError(f"{year} {kind}: CSV has no header row")
    headers = [str(header or "").strip() for header in reader.fieldnames]

    columns = _find_columns(headers, year, kind)
    candidate_headers = [
        header
        for header in headers
        if re.search(r" CANDIDATE(?: NAME)?$", header, re.I)
        and norm_header(header) not in {"CANDIDATE", "CANDIDATE NAME", "WINNING CANDIDATE"}
    ]
    normalized_headers = {header_key(header): header for header in headers}
    rows: list[dict[str, Any]] = []

    for row_index, raw in enumerate(reader, start=1):
        if not any(str(value or "").strip() for value in raw.values()):
            continue
        winner = cell(raw, columns["winner"])
        numeric_issues: list[dict[str, str]] = []

        def read_number(field: str, header: str | None, parser=parse_count) -> int | float | None:
            # Counts use parse_count; only percentages (turnout) may use parse_number.
            text = cell(raw, header)
            value, status = parser(text)
            if status == "malformed":
                numeric_issues.append({"field": field, "sourceValue": text})
            return value

        orphan_vote_cells = _count_orphan_vote_cells(raw, candidate_headers, normalized_headers)
        candidates = _parse_candidates(
            raw, headers, candidate_headers, normalized_headers, read_number
        )

        winner_candidate, winner_problem = match_winner_candidate(winner, candidates)
        if winner_candidate is None and not candidates:
            winner_problem = None  # nothing to attribute: no candidate records exist

        source_code = cell(raw, columns["code"])
        name = cell(raw, columns["name"]) or source_code
        uncontested_value = cell(raw, columns["uncontested"])
        majority = read_number("winning majority", columns["majority"])
        turnout = read_number("turnout", columns["turnout"], parse_number)
        electorate = read_number("total electorate", columns["electorate"])
        valid_votes = read_number("total valid votes", columns["valid"])
        ballot_figures = {
            field: _figure(raw, header, label, numeric_issues)
            for field, header, label in (
                ("issued", columns["issued"], "total ballots issued"),
                ("unreturned", columns["unreturned"], "total unreturned ballots"),
                ("rejected", columns["rejected"], "total rejected votes"),
                ("declaredCandidates", columns["declared"], "number of candidates"),
            )
        }
        ballot_figures["validVotes"] = _figure(raw, columns["valid"], None, None)
        row_out: dict[str, Any] = {
            "_position": row_index,
            "id": None,
            # The source's own constituency code, exactly as written, or None
            # when the source row has none. Never a generated placeholder.
            "code": source_code or None,
            "name": name,
            "state": cell(raw, find_header(headers, ("STATE",))),
            "parentCode": cell(raw, columns["parent_code"]),
            "parentName": cell(raw, columns["parent_name"]),
            "winner": winner,
            "group": group_party(winner),
            "winnerCandidate": winner_candidate["name"] if winner_candidate else "",
            "winnerParty": winning_party_name(winner, winner_candidate),
            "majority": majority,
            "turnout": turnout,
            "electorate": electorate,
            "validVotes": valid_votes,
            "uncontested": uncontested_value.upper() in {"Y", "YES", "TRUE", "1"},
            "candidates": candidates,
            "year": year,
        }
        row_out["_ballotFigures"] = ballot_figures
        row_out["_orphanVoteCells"] = orphan_vote_cells
        if winner_problem:
            row_out["_winnerProblem"] = winner_problem
        if numeric_issues:
            row_out["_numericIssues"] = numeric_issues
        rows.append(row_out)
    return rows


def read_csv_rows(path: Path, year: int, kind: str) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return parse_csv_text(handle.read(), year, kind)


def add_warning(
    warnings: dict[str, dict[str, Any]],
    code: str,
    source: str,
    detail: str,
    issue: dict[str, Any],
) -> None:
    entry = warnings.setdefault(
        code, {"count": 0, "examples": [], "issues": [], "fingerprints": []}
    )
    entry["count"] += 1
    entry["issues"].append(issue)
    entry["fingerprints"].append(issue["fingerprint"])
    if len(entry["examples"]) < 8:
        entry["examples"].append({"source": source, "detail": detail})


BALLOT_FIELDS = (
    ("issued", "total ballots issued"),
    ("unreturned", "total unreturned ballots"),
    ("rejected", "total rejected votes"),
    ("validVotes", "total valid votes"),
)


def new_coverage() -> dict[str, Any]:
    return {
        "ballotReconciliation": {"eligible": 0, "passed": 0, "failed": 0, "skipped": {}, "bySource": {}},
        "candidateCount": {"eligible": 0, "passed": 0, "failed": 0, "skipped": {}, "bySource": {}},
    }


def _count(coverage: dict[str, Any] | None, check: str, source: str, outcome: str) -> None:
    """Tally one row for one check. outcome is passed, failed or a skip reason."""
    if coverage is None:
        return
    entry = coverage[check]
    # Every audited row creates its source entry, so a source whose rows were all
    # skipped is still listed (with eligible 0).
    per_source = entry["bySource"].setdefault(
        source, {"eligible": 0, "passed": 0, "failed": 0, "skipped": {}}
    )
    if outcome in ("passed", "failed"):
        entry["eligible"] += 1
        entry[outcome] += 1
        per_source["eligible"] += 1
        per_source[outcome] += 1
    else:
        entry["skipped"][outcome] = entry["skipped"].get(outcome, 0) + 1
        per_source["skipped"][outcome] = per_source["skipped"].get(outcome, 0) + 1


def _whole_non_negative(figure: dict[str, Any], minimum: int = 0) -> bool:
    value = figure["value"]
    return isinstance(value, int) and not isinstance(value, bool) and value >= minimum


def _check_figures(row: dict[str, Any], code: str, record_issue: Callable[..., None]) -> None:
    """Vote, turnout, electorate and candidate-record consistency for one row."""
    votes = [candidate.get("votes") for candidate in row.get("candidates", [])]
    valid_votes = row.get("validVotes")
    if valid_votes is not None and votes and all(vote is not None for vote in votes):
        total = sum(votes)
        if total != valid_votes:
            record_issue(
                "candidate_votes_do_not_sum_to_valid_votes",
                f"{code}: candidate sum {total}, source valid votes {valid_votes}",
                candidateVotesTotal=total,
                sourceValidVotes=valid_votes,
                difference=total - valid_votes,
            )

    candidates = row.get("candidates", [])
    known_votes = [vote for vote in votes if vote is not None]
    if any(vote < 0 for vote in known_votes):
        record_issue(
            "negative_candidate_votes",
            f"{code}: a candidate has a negative vote count",
            lowestVotes=min(known_votes),
        )
    if not row.get("uncontested") and len(candidates) > 1 and len(known_votes) < len(votes):
        record_issue(
            "contested_candidate_votes_missing",
            f"{code}: {len(votes) - len(known_votes)} of {len(votes)} candidate vote counts are missing",
            missingCount=len(votes) - len(known_votes),
            candidateCount=len(votes),
        )
    turnout = row.get("turnout")
    if turnout is not None and not 0 <= turnout <= 100:
        record_issue(
            "turnout_out_of_range",
            f"{code}: turnout {turnout} is outside 0-100",
            turnout=turnout,
        )
    electorate = row.get("electorate")
    if valid_votes is not None and electorate is not None and valid_votes > electorate:
        record_issue(
            "valid_votes_exceed_electorate",
            f"{code}: valid votes {valid_votes} exceed electorate {electorate}",
            validVotes=valid_votes,
            electorate=electorate,
        )
    identities = [
        (re.sub(r"\s+", " ", str(c.get("name") or "")).strip().upper(), str(c.get("party") or ""))
        for c in candidates
        if str(c.get("name") or "").strip()
    ]
    if len(set(identities)) != len(identities):
        record_issue(
            "duplicate_candidate_record",
            f"{code}: the same candidate and party appears more than once",
            candidateCount=len(identities),
            distinctCount=len(set(identities)),
        )
    winner_name = re.sub(r"\s+", " ", str(row.get("winnerCandidate") or "")).strip().upper()
    if winner_name and len(votes) > 1 and len(known_votes) == len(votes):
        winners = [
            c for c in candidates
            if re.sub(r"\s+", " ", str(c.get("name") or "")).strip().upper() == winner_name
        ]
        if len(winners) == 1 and winners[0]["votes"] < max(known_votes):
            record_issue(
                "winner_is_not_top_vote_getter",
                f"{code}: recorded winner has {winners[0]['votes']} votes but another candidate has {max(known_votes)}",
                winnerVotes=winners[0]["votes"],
                topVotes=max(known_votes),
            )


def _check_ballots(
    ballot_figures: dict[str, Any] | None, code: str, name: str, record_issue: Callable[..., None]
) -> str:
    """issued - unreturned - rejected must equal valid votes. Returns the coverage outcome.

    Blank, absent, malformed or invalid inputs make the row "not testable"; they are
    never read as zero.
    """
    ballot_outcome = "columnsAbsent"
    if ballot_figures is not None:
        needed = [ballot_figures[key] for key, _ in BALLOT_FIELDS]
        statuses = {figure["status"] for figure in needed}
        invalid = [
            (label, figure)
            for (key, label), figure in zip(BALLOT_FIELDS, needed)
            if figure["status"] == "ok" and not _whole_non_negative(figure)
        ]
        # Every invalid figure is reported, whether or not another field in the
        # row is malformed (malformed cells are reported as malformed_numeric_value).
        for label, figure in invalid:
            record_issue(
                "invalid_validation_figure",
                f"{code or name}: {label} is {figure['value']!r}; ballot figures must be whole non-negative numbers",
                field=label,
                sourceValue=figure["value"],
            )
        if "malformed" in statuses:
            ballot_outcome = "malformed"
        elif invalid:
            ballot_outcome = "invalidValue"
        elif {ballot_figures[key]["status"] for key in ("issued", "unreturned", "rejected")} == {"absent"}:
            ballot_outcome = "columnsAbsent"  # the source has no ballot columns at all
        elif "absent" in statuses:
            ballot_outcome = "someColumnsAbsent"
        elif "empty" in statuses:
            ballot_outcome = "blankCell"
        else:
            issued, unreturned, rejected, valid = (figure["value"] for figure in needed)
            expected = issued - unreturned - rejected
            if expected == valid:
                ballot_outcome = "passed"
            else:
                ballot_outcome = "failed"
                record_issue(
                    "ballot_totals_do_not_reconcile",
                    f"{code or name}: issued {issued} - unreturned {unreturned} - rejected {rejected} = {expected}, source valid votes {valid}",
                    ballotsIssued=issued,
                    unreturnedBallots=unreturned,
                    rejectedVotes=rejected,
                    sourceValidVotes=valid,
                    calculatedValidVotes=expected,
                    difference=valid - expected,
                )
    return ballot_outcome


def _check_candidate_count(
    ballot_figures: dict[str, Any] | None,
    candidates: list[dict[str, Any]],
    orphan_vote_cells: int,
    code: str,
    name: str,
    record_issue: Callable[..., None],
) -> str:
    """Declared NUMBER OF CANDIDATES against the parsed records, only when those are complete."""
    declared = ballot_figures["declaredCandidates"] if ballot_figures is not None else None
    if declared is None or declared["status"] == "absent":
        count_outcome = "columnAbsent"
    elif declared["status"] == "malformed":
        count_outcome = "malformed"  # already reported as malformed_numeric_value
    elif declared["status"] == "empty":
        count_outcome = "blankCell"
    elif not _whole_non_negative(declared, minimum=1):
        count_outcome = "invalidValue"
        record_issue(
            "invalid_validation_figure",
            f"{code or name}: number of candidates is {declared['value']!r}; it must be a whole number of at least 1",
            field="number of candidates",
            sourceValue=declared["value"],
        )
    elif not candidates or orphan_vote_cells:
        count_outcome = "incompleteCandidateRecords"
    elif len(candidates) == declared["value"]:
        count_outcome = "passed"
    else:
        count_outcome = "failed"
        record_issue(
            "candidate_count_mismatch",
            f"{code or name}: source declares {declared['value']} candidates, {len(candidates)} parsed",
            declaredCandidates=declared["value"],
            parsedCandidates=len(candidates),
            difference=len(candidates) - declared["value"],
        )
    return count_outcome


def _check_majority(row: dict[str, Any], code: str, record_issue: Callable[..., None]) -> None:
    """The recorded majority must be non-negative and agree with the candidate votes."""
    votes = [candidate.get("votes") for candidate in row.get("candidates", [])]
    majority = row.get("majority")
    if majority is not None and majority < 0:
        record_issue(
            "negative_majority",
            f"{code}: recorded majority {majority} is negative",
            sourceMajority=majority,
        )
    if majority is not None and len(votes) >= 2 and all(vote is not None for vote in votes):
        ordered = sorted(votes, reverse=True)
        calculated = ordered[0] - ordered[1]
        if calculated != majority:
            record_issue(
                "recorded_majority_differs_from_candidate_votes",
                f"{code}: calculated {calculated}, source majority {majority}",
                calculatedMajority=calculated,
                sourceMajority=majority,
                difference=majority - calculated,
            )


def audit_rows(
    rows: list[dict[str, Any]],
    source: str,
    warnings: dict[str, dict[str, Any]],
    coverage: dict[str, Any] | None = None,
) -> None:
    seen: set[str] = set()
    for row_index, row in enumerate(rows, start=1):
        code = str(row.get("code") or "").strip()
        name = str(row.get("name") or "").strip()
        row["auditFlags"] = []
        winner_problem = row.pop("_winnerProblem", None)
        numeric_issues = row.pop("_numericIssues", [])
        ballot_figures = row.pop("_ballotFigures", None)
        orphan_vote_cells = row.pop("_orphanVoteCells", 0)

        def record_issue(category: str, detail: str, **values: Any) -> None:
            # The fingerprint is value-sensitive: if a flagged seat's discrepancy
            # changes (e.g. a larger vote gap) it no longer matches the baseline
            # and fails the build, instead of hiding behind an unchanged seat id.
            value_part = "\x1f".join(f"{key}={values[key]!r}" for key in sorted(values))
            identity = "\x1f".join((source, category, code, name, value_part))
            fingerprint = hashlib.sha256(identity.encode("utf-8")).hexdigest()
            row["auditFlags"].append({"type": category, **values})
            add_warning(
                warnings,
                category,
                source,
                detail,
                {
                    "fingerprint": fingerprint,
                    "type": category,
                    "source": source,
                    "code": code,
                    "name": name,
                    "rowPosition": row_index,
                    **values,
                },
            )

        if not code:
            record_issue(
                "missing_constituency_code",
                f"{name or 'row ' + str(row_index)}: the source row has no constituency code",
                internalId=row.get("id"),
            )
        elif code in seen:
            record_issue(
                "duplicate_constituency_code",
                f"{code}: duplicate constituency code",
            )
        seen.add(code)

        for issue in numeric_issues:
            record_issue(
                "malformed_numeric_value",
                f"{code or name}: {issue['field']} is {issue['sourceValue']!r}, which is not a number",
                field=issue["field"],
                sourceValue=issue["sourceValue"],
            )
        if winner_problem is None and row.get("winner") and not row.get("winnerCandidate") and row.get("candidates"):
            winner_problem = "not_recorded"
        if winner_problem:
            record_issue(
                "winner_candidate_unresolved",
                f"{code or name}: source winner {row.get('winner')!r} could not be matched to exactly one candidate ({winner_problem})",
                reason=winner_problem,
                sourceWinner=row.get("winner"),
                candidateCount=len(row.get("candidates", [])),
            )

        _check_figures(row, code, record_issue)
        ballot_outcome = _check_ballots(ballot_figures, code, name, record_issue)
        _count(coverage, "ballotReconciliation", source, ballot_outcome)
        count_outcome = _check_candidate_count(
            ballot_figures, row.get("candidates", []), orphan_vote_cells, code, name, record_issue
        )
        _count(coverage, "candidateCount", source, count_outcome)
        _check_majority(row, code, record_issue)


def _correction_row(rows: list[dict[str, Any]], selector: dict[str, Any], label: str) -> dict[str, Any]:
    code = str(selector.get("code", "")).strip().upper()
    name = re.sub(r"\s+", " ", str(selector.get("name", "")).strip()).upper()
    matches = [
        row for row in rows
        if str(row.get("code", "")).strip().upper() == code
        and re.sub(r"\s+", " ", str(row.get("name", "")).strip()).upper() == name
    ]
    if len(matches) != 1:
        raise ValueError(
            f"Source correction {label}: expected one row for {code} {name}, found {len(matches)}"
        )
    return matches[0]


def apply_source_corrections(
    rows: list[dict[str, Any]],
    state_name: str,
    year: int,
    corrections: list[dict[str, Any]],
    level: str = "state",
) -> list[dict[str, Any]]:
    """Apply documented, value-guarded overlays without editing preserved source files."""
    applied: list[dict[str, Any]] = []
    for correction in corrections:
        if correction.get("level", "state") != level:
            continue
        if canonical_state(str(correction.get("state", ""))) != canonical_state(state_name):
            continue
        if int(correction.get("year", -1)) != int(year):
            continue

        correction_id = str(correction.get("id", "")).strip()
        if not correction_id:
            raise ValueError("Every source correction requires a stable id")
        note = {
            "id": correction_id,
            "evidenceLevel": correction.get("evidenceLevel", "unverified"),
            "description": correction.get("description", ""),
            "sources": correction.get("sources", []),
        }
        correction_type = correction.get("type")

        if correction_type == "move_candidate":
            source_row = _correction_row(rows, correction["from"], correction_id + " source")
            target_row = _correction_row(rows, correction["to"], correction_id + " target")
            expected_source_valid = correction.get("expectedSourceValidVotes")
            expected_target_valid = correction.get("expectedTargetValidVotes")
            if source_row.get("validVotes") != expected_source_valid:
                raise ValueError(
                    f"Source correction {correction_id}: source valid-vote guard failed "
                    f"({source_row.get('validVotes')} != {expected_source_valid})"
                )
            if target_row.get("validVotes") != expected_target_valid:
                raise ValueError(
                    f"Source correction {correction_id}: target valid-vote guard failed "
                    f"({target_row.get('validVotes')} != {expected_target_valid})"
                )

            candidate_spec = correction["candidate"]
            candidate_name = re.sub(
                r"\s+", " ", str(candidate_spec.get("name", "")).strip()
            ).upper()
            candidate_votes = candidate_spec.get("votes")
            candidate_party = normalize_party_name(str(candidate_spec.get("party", "")))
            candidate_matches = [
                (index, candidate)
                for index, candidate in enumerate(source_row.get("candidates", []))
                if re.sub(r"\s+", " ", str(candidate.get("name", "")).strip()).upper()
                    == candidate_name
                and candidate.get("votes") == candidate_votes
                and normalize_party_name(str(candidate.get("party", ""))) == candidate_party
            ]
            if len(candidate_matches) != 1:
                raise ValueError(
                    f"Source correction {correction_id}: expected one source candidate "
                    f"{candidate_name} with {candidate_votes} votes, found {len(candidate_matches)}"
                )
            if any(
                re.sub(r"\s+", " ", str(candidate.get("name", "")).strip()).upper()
                == candidate_name
                for candidate in target_row.get("candidates", [])
            ):
                raise ValueError(
                    f"Source correction {correction_id}: candidate already exists in target seat"
                )

            candidate_index, _candidate = candidate_matches[0]
            moved_candidate = source_row["candidates"].pop(candidate_index)
            target_row.setdefault("candidates", []).append(moved_candidate)
            source_row.setdefault("correctionNotes", []).append(note)
            target_row.setdefault("correctionNotes", []).append(note)
            affected_seats = [
                {"code": source_row["code"], "name": source_row["name"]},
                {"code": target_row["code"], "name": target_row["name"]},
            ]

        elif correction_type == "field_override":
            row = _correction_row(rows, correction["row"], correction_id + " row")
            field = str(correction.get("field", "")).strip()
            expected = correction.get("expectedValue")
            replacement = correction.get("replacementValue")
            if not field or field not in row:
                raise ValueError(f"Source correction {correction_id}: field {field!r} is missing")
            if row[field] != expected:
                raise ValueError(
                    f"Source correction {correction_id}: value guard failed for {field} "
                    f"({row[field]!r} != {expected!r})"
                )
            row[field] = replacement
            row.setdefault("correctionNotes", []).append(note)
            affected_seats = [{"code": row["code"], "name": row["name"]}]

        elif correction_type == "resolve_winner":
            row = _correction_row(rows, correction["row"], correction_id + " row")
            spec = correction["candidate"]
            matches = [
                c for c in row.get("candidates", [])
                if c.get("name") == spec.get("name") and c.get("votes") == spec.get("votes")
            ]
            if row.get("winnerCandidate") or len(matches) != 1:
                raise ValueError(
                    f"Source correction {correction_id}: expected an unattributed winner and one matching candidate"
                )
            winner = matches[0]
            label = str(row.get("winner") or "").strip().upper()
            if not re.match(r"^(INDEPENDENT|BEBAS)\b", label) or winner.get("party") != "Independent":
                raise ValueError(
                    f"Source correction {correction_id}: only an Independent win can be resolved this way"
                )
            others = [c.get("votes") for c in row["candidates"] if c is not winner]
            majority = correction.get("expectedMajority")
            # The only evidence accepted: the source's own majority is this candidate's lead over the field.
            if (
                any(votes is None for votes in others) or not others or majority is None or majority <= 0
                or row.get("majority") != majority or winner["votes"] - max(others) != majority
            ):
                raise ValueError(
                    f"Source correction {correction_id}: the recorded majority does not single out this candidate"
                )
            row["winnerCandidate"] = winner["name"]
            row["winnerParty"] = winner.get("party")
            row.pop("_winnerProblem", None)
            row.setdefault("correctionNotes", []).append(note)
            affected_seats = [{"code": row["code"], "name": row["name"]}]

        else:
            raise ValueError(
                f"Source correction {correction_id}: unsupported type {correction_type!r}"
            )

        applied.append({
            "id": correction_id,
            "type": correction_type,
            "state": state_name,
            "year": year,
            "evidenceLevel": note["evidenceLevel"],
            "description": note["description"],
            "sources": note["sources"],
            "affectedSeats": affected_seats,
            "rawSourcePreserved": True,
        })
    return applied


def warning_baseline_issues(
    warnings: dict[str, dict[str, Any]], baseline: dict[str, Any]
) -> list[str]:
    """Return new or increased audit-warning counts against the committed baseline.

    Limits are count-based ceilings, not claims that each discrepancy is verified.
    """
    if not isinstance(baseline, dict) or baseline.get("schemaVersion") != 1:
        return ["data/known-warnings.json has an unsupported or missing schemaVersion"]
    limits = baseline.get("warningLimits")
    if not isinstance(limits, dict):
        return ["data/known-warnings.json must contain a warningLimits object"]

    issues: list[str] = []
    for code, limit in limits.items():
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 0:
            issues.append(f"invalid warning limit for {code!r}: {limit!r}")
    for code, detail in sorted(warnings.items()):
        count = detail.get("count", 0)
        if not isinstance(count, int) or isinstance(count, bool) or count < 0:
            issues.append(f"invalid current warning count for {code!r}: {count!r}")
        elif code not in limits:
            issues.append(f"new warning category {code!r}: {count} occurrence(s)")
        elif isinstance(limits[code], int) and not isinstance(limits[code], bool) and count > limits[code]:
            issues.append(f"{code!r} increased from its ceiling of {limits[code]} to {count}")

    # A populated fingerprint allowlist catches a new seat-level issue even
    # when the aggregate warning count remains unchanged.
    allowed_fingerprints = baseline.get("warningFingerprints")
    if allowed_fingerprints is not None:
        if not isinstance(allowed_fingerprints, dict):
            issues.append("data/known-warnings.json warningFingerprints must be an object")
        else:
            for code, detail in sorted(warnings.items()):
                current = set(detail.get("fingerprints", []))
                allowed = allowed_fingerprints.get(code, [])
                if not isinstance(allowed, list) or not all(isinstance(value, str) for value in allowed):
                    issues.append(f"invalid fingerprint allowlist for {code!r}")
                    continue
                new_fingerprints = sorted(current - set(allowed))
                if new_fingerprints:
                    issues.append(
                        f"{code!r} has {len(new_fingerprints)} new row-level warning fingerprint(s)"
                    )
    return issues


def national_trend_entry(year: int, label: str, rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Boundary-independent national seat totals for one federal election.

    Seats are counted by each winner's group exactly as imported. Vote totals are
    deliberately not aggregated: source files label candidates by coalition in
    some elections and by party in others, so cross-election vote shares would
    mix incomparable labels. No seat-level comparison is made across delimitations.
    """
    seats: dict[str, int] = {}
    contested = 0
    for row in rows:
        group = seat_group_label(row)
        if group != "Not recorded":
            seats[group] = seats.get(group, 0) + 1
        if not row.get("uncontested"):
            contested += 1
    return {
        "year": year,
        "label": label,
        "seatCount": len(rows),
        "contestedSeats": contested,
        "seatsByGroup": dict(sorted(seats.items(), key=lambda item: (-item[1], item[0]))),
    }


def seat_group_label(row: dict[str, Any]) -> str:
    """Winning group of a seat, labelled exactly as js/lib.js seatGroup() does."""
    text = str(row.get("group") or group_party(row.get("winner", ""))).strip() or "Not recorded"
    if text == "Not recorded":
        return text
    if re.match(r"^(?:independent|bebas)(?:\s*-.*)?$", text, re.I):
        return "Independent"
    if re.match(r"^direct$", text, re.I):
        return "Direct (no party)"
    return text


def state_trend_entry(year: int, label: str, rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Seats won per group for one state election.

    Mirrors what the "Over time" tab used to compute in the browser from every
    election file: seats with no recorded winner are not counted for any group.
    """
    seats: dict[str, int] = {}
    contested = 0
    for row in rows:
        group = seat_group_label(row)
        if group != "Not recorded":
            seats[group] = seats.get(group, 0) + 1
        if not row.get("uncontested"):
            contested += 1
    return {
        "year": year,
        "label": label,
        "seatCount": len(rows),
        "contestedSeats": contested,
        "seatsByGroup": dict(sorted(seats.items(), key=lambda item: (-item[1], item[0]))),
    }


def _load_corrections() -> list[dict[str, Any]]:
    correction_document = read_json(ROOT / "data" / "source-corrections.json")
    if correction_document.get("schemaVersion") != 1 or not isinstance(correction_document.get("corrections"), list):
        raise ValueError("data/source-corrections.json has an unsupported schema or missing corrections list")
    correction_specs = correction_document["corrections"]
    correction_ids = [str(item.get("id", "")).strip() for item in correction_specs]
    if not all(correction_ids) or len(set(correction_ids)) != len(correction_ids):
        raise ValueError("Source correction ids must be non-empty and unique")
    return correction_specs


def _build_federal(
    correction_specs: list[dict[str, Any]],
    warnings: dict[str, dict[str, Any]],
    coverage: dict[str, Any],
    summary: dict[str, Any],
) -> list[dict[str, Any]]:
    """Write one file per federal election plus national trends; return applied corrections."""
    federal_catalogue = read_json(ROOT / "data" / "federal" / "elections.json")
    applied_corrections: list[dict[str, Any]] = []
    national_trends: list[dict[str, Any]] = []
    for election in federal_catalogue:
        year = int(election["year"])
        source_path = ROOT / "data" / "federal" / election["dataFile"]
        if not source_path.is_file():
            raise FileNotFoundError(f"Missing federal source: {source_path.relative_to(ROOT)}")
        rows = read_csv_rows(source_path, year, "federal")
        if not rows:
            raise ValueError(f"Federal dataset {year} contains no constituency rows")
        label = f"federal/{year}"
        for state_name in sorted({str(row.get("state", "")) for row in rows}):
            applied_corrections.extend(apply_source_corrections(
                [row for row in rows if str(row.get("state", "")) == state_name],
                state_name, year, correction_specs, level="federal"))
        finalise_ids(rows)
        audit_rows(rows, label, warnings, coverage)
        output = BUILD / "federal" / f"{year}.json"
        write_json(
            output,
            {
                "schemaVersion": 1,
                "level": "federal",
                "year": year,
                "source": election.get("source", ""),
                "sourceFile": election["dataFile"],
                "rows": rows,
            },
        )
        national_trends.append(national_trend_entry(year, str(election.get("label", year)), rows))
        summary["federal"]["datasets"] += 1
        summary["federal"]["rows"] += len(rows)
        summary["federal"]["candidateEntries"] += sum(len(row["candidates"]) for row in rows)

    write_json(
        BUILD / "federal" / "trends.json",
        {
            "schemaVersion": 1,
            "note": (
                "National seat totals by winning group, computed from the imported source rows. "
                "Constituencies and boundaries changed between elections, so totals are not "
                "comparable seat-by-seat; vote shares are not aggregated because source files "
                "label candidates inconsistently (coalition vs party) across elections."
            ),
            "elections": national_trends,
        },
    )
    return applied_corrections


def _build_states(
    correction_specs: list[dict[str, Any]],
    warnings: dict[str, dict[str, Any]],
    coverage: dict[str, Any],
    summary: dict[str, Any],
) -> list[dict[str, Any]]:
    """Write every state dataset plus per-state trends; return applied corrections."""
    state_manifest = read_json(ROOT / "data" / "states" / "manifest.json")
    applied_corrections: list[dict[str, Any]] = []
    for state in state_manifest:
        state_name = state["name"]
        state_slug = state["slug"]
        state_trends: list[dict[str, Any]] = []
        for dataset in state.get("datasets", []):
            year = int(dataset["year"])
            source_path = ROOT / "data" / "states" / dataset["file"]
            if not source_path.is_file():
                raise FileNotFoundError(f"Missing state source: {source_path.relative_to(ROOT)}")

            if dataset.get("format") == "json" or source_path.suffix.lower() == ".json":
                document = read_json(source_path)
                elections = document.get("elections", {})
                source_rows = elections.get(str(year), [])
                if not isinstance(source_rows, list):
                    raise ValueError(f"{state_name} {year}: normalized JSON election rows are not an array")
                rows = [
                    row for row in source_rows
                    if canonical_state(str(row.get("state", state_name))) == canonical_state(state_name)
                ]
                mark_unopposed_history_rows(rows)
                source_description = dataset.get("source") or document.get("source", "")
                source_label = f"states/{state_slug}/{year} ({dataset['file']})"
            else:
                all_rows = read_csv_rows(source_path, year, "state")
                rows = [
                    row for row in all_rows
                    if canonical_state(str(row.get("state", ""))) == canonical_state(state_name)
                ]
                source_description = dataset.get("source", "")
                source_label = f"states/{state_slug}/{year} ({dataset['file']})"

            if not rows:
                raise ValueError(f"{state_name} {year}: source produced no rows for the selected state")
            applied_corrections.extend(
                apply_source_corrections(rows, state_name, year, correction_specs)
            )
            finalise_ids(rows)
            audit_rows(rows, source_label, warnings, coverage)
            output = BUILD / "states" / state_slug / f"{year}.json"
            write_json(
                output,
                {
                    "schemaVersion": 1,
                    "level": "state",
                    "state": state_name,
                    "year": year,
                    "source": source_description,
                    "sourceFile": dataset["file"],
                    "sourceUrl": dataset.get("sourceUrl"),
                    "rows": rows,
                },
            )
            state_trends.append(state_trend_entry(year, str(dataset.get("label", year)), rows))
            summary["states"]["datasets"] += 1
            summary["states"]["rows"] += len(rows)
            summary["states"]["candidateEntries"] += sum(len(row.get("candidates", [])) for row in rows)
            state_summary = summary["states"]["byState"].setdefault(
                state_name, {"datasets": 0, "rows": 0}
            )
            state_summary["datasets"] += 1
            state_summary["rows"] += len(rows)

        if state_trends:
            write_json(
                BUILD / "states" / state_slug / "trends.json",
                {
                    "schemaVersion": 1,
                    "state": state_name,
                    "note": (
                        "Seats won by coalition in each election in the dataset, computed from the "
                        "imported rows. Constituency boundaries and the number of seats changed over "
                        "time, so totals are not comparable seat-by-seat."
                    ),
                    "elections": sorted(state_trends, key=lambda entry: entry["year"]),
                },
            )
    return applied_corrections


def _audit_summary(warnings: dict[str, dict[str, Any]]) -> dict[str, Any]:
    all_issues = [
        issue
        for warning in warnings.values()
        for issue in warning.get("issues", [])
    ]
    flagged_rows = {
        (issue.get("source"), issue.get("code"), issue.get("name"))
        for issue in all_issues
    }
    return {
        "issueCount": len(all_issues),
        "rowsWithFlags": len(flagged_rows),
        "flagCounts": {
            code: detail["count"] for code, detail in sorted(warnings.items())
        },
    }


def _check_baseline(
    warnings: dict[str, dict[str, Any]], update_baseline: bool
) -> tuple[dict[str, Any], list[str]]:
    """Compare this run with data/known-warnings.json; return the report entry and failures."""
    baseline_path = ROOT / "data" / "known-warnings.json"
    baseline = read_json(baseline_path)
    if update_baseline:
        # Explicit, reviewable re-pin of the current audit state. Never run in CI:
        # the resulting git diff of data/known-warnings.json is the review record.
        baseline["warningLimits"] = {code: detail["count"] for code, detail in sorted(warnings.items())}
        baseline["warningFingerprints"] = {
            code: sorted(set(detail["fingerprints"])) for code, detail in sorted(warnings.items())
        }
        write_json(baseline_path, baseline)
        print(f"Updated {baseline_path.relative_to(ROOT)} from the current audit results.")
    issues = warning_baseline_issues(warnings, baseline)
    report = {
        "file": baseline_path.relative_to(ROOT).as_posix(),
        "status": "failed" if issues else "passed",
        "warningLimits": baseline.get("warningLimits", {}),
        "fingerprintCategories": len(baseline.get("warningFingerprints", {}))
        if isinstance(baseline.get("warningFingerprints"), dict) else 0,
        "fingerprintedIssues": sum(
            len(values) for values in baseline.get("warningFingerprints", {}).values()
        ) if isinstance(baseline.get("warningFingerprints"), dict) else 0,
    }
    return report, issues


def build(update_baseline: bool = False) -> dict[str, Any]:
    warnings: dict[str, dict[str, Any]] = {}
    coverage = new_coverage()
    correction_specs = _load_corrections()
    correction_ids = [str(item.get("id", "")).strip() for item in correction_specs]
    # Remove stale files if a dataset has been retired from a manifest.
    if BUILD.exists():
        shutil.rmtree(BUILD)

    summary: dict[str, Any] = {
        "schemaVersion": 1,
        "generatedBy": "scripts/build_data.py",
        "federal": {"datasets": 0, "rows": 0, "candidateEntries": 0},
        "states": {"datasets": 0, "rows": 0, "candidateEntries": 0, "byState": {}},
        "warnings": warnings,
        "validationCoverage": coverage,
        "scopeNote": (
            "Build-time structural and arithmetic checks only. Source imports are not "
            "independent verification against SPR gazetted returns."
        ),
    }

    applied_corrections = _build_federal(correction_specs, warnings, coverage, summary)
    applied_corrections += _build_states(correction_specs, warnings, coverage, summary)

    applied_ids = {item["id"] for item in applied_corrections}
    missing_corrections = sorted(set(correction_ids) - applied_ids)
    if missing_corrections:
        raise ValueError(
            "Source corrections were not applied to exactly one configured dataset: "
            + ", ".join(missing_corrections)
        )

    summary["sourceCorrections"] = {
        "file": "data/source-corrections.json",
        "appliedCount": len(applied_corrections),
        "applied": applied_corrections,
        "rawSourceFilesModified": False,
    }
    summary["audit"] = _audit_summary(warnings)
    summary["warningBaseline"], issues = _check_baseline(warnings, update_baseline)
    write_json(BUILD / "validation-report.json", summary)
    if issues:
        raise ValueError("Warning baseline failed: " + "; ".join(issues))
    return summary


def main() -> int:
    try:
        summary = build(update_baseline="--update-baseline" in sys.argv[1:])
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as error:
        print(f"DATA BUILD FAILED: {error}", file=sys.stderr)
        return 1

    print(
        "DATA BUILD PASSED — "
        f"{summary['federal']['datasets']} federal datasets / {summary['federal']['rows']:,} rows; "
        f"{summary['states']['datasets']} state/historical-jurisdiction datasets / {summary['states']['rows']:,} rows."
    )
    print("Warning regression baseline PASSED.")
    if summary["warnings"]:
        print("Non-fatal source-data audit warnings:")
        for code, detail in sorted(summary["warnings"].items()):
            print(f"  {code}: {detail['count']}")
            for example in detail["examples"][:3]:
                print(f"    - {example['source']}: {example['detail']}")
        print("See data/build/validation-report.json for the full warning summary.")
    else:
        print("No arithmetic or duplicate-code warnings were detected.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
