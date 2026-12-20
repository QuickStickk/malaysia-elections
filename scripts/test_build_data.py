import unittest
from pathlib import Path

from build_data import (
    parse_csv_text,
    read_csv_rows,
    finalise_ids,
    apply_source_corrections,
    match_winner_candidate,
    parse_number,
    audit_rows,
    canonical_state,
    parse_csv_text,
    warning_baseline_issues,
    read_csv_rows,
    ROOT,
    mark_unopposed_history_rows,
)



def parsed_with_ids(*args, **kwargs):
    """What build() does: parse, then assign ids once the dataset's rows are final."""
    rows = parse_csv_text(*args, **kwargs)
    finalise_ids(rows)
    return rows


def read_rows_with_ids(*args, **kwargs):
    rows = read_csv_rows(*args, **kwargs)
    finalise_ids(rows)
    return rows


class NormalizerTests(unittest.TestCase):
    def test_federal_1955_uses_federal_legislative_code(self):
        source = (
            "UNIQUE CODE,STATE,FEDERAL LEGISLATIVE CONSTITUENCY CODE,"
            "FEDERAL LEGISLATIVE COUNCIL CONSTITUENCY NAME,WINNING PARTY,"
            "TOTAL ELECTORATE,WINNING MAJORITY,TURNOUT (%),TOTAL VALID VOTES,"
            "ALLIANCE,ALLIANCE CANDIDATE,ALLIANCE VOTE,OTHER PARTY (1),"
            "OTHER PARTY (1) CANDIDATE,OTHER PARTY (1) VOTE\n"
            "NO. 1,PENANG,NO. 1,WELLESLEY NORTH,ALLIANCE - UMNO,"
            "28190,10,80,100,UMNO,WINNER,55,PMIP,OPPONENT,45\n"
        )
        rows = parsed_with_ids(source, 1955, "federal")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["code"], "NO. 1")
        self.assertEqual(rows[0]["name"], "WELLESLEY NORTH")
        self.assertEqual(rows[0]["winnerParty"], "UMNO")
        self.assertEqual(rows[0]["winnerCandidate"], "WINNER")

    def test_state_rows_keep_parent_and_support_candidate_vote_header(self):
        source = (
            "UNIQUE CODE,STATE,PARLIAMENTARY CODE,PARLIAMENTARY NAME,"
            "STATE CONSTITUENCY CODE,STATE CONSTITUENCY NAME,WINNING PARTY,"
            "TOTAL VALID VOTES,WINNING MAJORITY,PN,PN CANDIDATE,PN CANDIDATE VOTE,"
            "OTHER PARTY (1),OTHER PARTY (1) CANDIDATE,OTHER PARTY (1) VOTE\n"
            "P.1_N.1,KEDAH,P.1,LANGKAWI,N.1,KUAH,PN - PAS,100,20,"
            "PAS,WINNER,60,UMNO,OPPONENT,40\n"
        )
        rows = parsed_with_ids(source, 2023, "state")
        self.assertEqual(rows[0]["code"], "N.1")
        self.assertEqual(rows[0]["parentCode"], "P.1")
        self.assertEqual(rows[0]["parentName"], "LANGKAWI")
        self.assertEqual(rows[0]["winnerParty"], "PAS")
        self.assertEqual(rows[0]["candidates"][0]["votes"], 60)

    def test_missing_source_code_is_not_disguised_as_a_code(self):
        source = (
            "UNIQUE CODE,STATE,STATE CONSTITUENCY NAME,WINNING PARTY,"
            "TOTAL ELECTORATE\n"
            ",JOHORE,JOHORE BAHRU CENTRAL,ALLIANCE - UMNO,6224\n"
        )
        rows = parsed_with_ids(source, 1954, "state")
        self.assertIsNone(rows[0]["code"])
        self.assertEqual(rows[0]["id"], "row-1")
        self.assertEqual(rows[0]["name"], "JOHORE BAHRU CENTRAL")

    def test_independent_label_and_state_aliases(self):
        source = (
            "UNIQUE CODE,STATE,STATE CONSTITUENCY CODE,STATE CONSTITUENCY NAME,"
            "WINNING PARTY,INDEPENDENT (1),INDEPENDENT (1) CANDIDATE,"
            "INDEPENDENT (1) VOTE\n"
            "N.1,NEGRI SEMBILAN,N.1,SEREMBAN,INDEPENDENT - BEBAS,"
            "INDEPENDENT - RING,WINNER,12\n"
        )
        rows = parsed_with_ids(source, 2023, "state")
        self.assertEqual(rows[0]["winnerParty"], "Independent")
        self.assertEqual(canonical_state("NEGRI SEMBILAN"), "NEGERI SEMBILAN")

    def test_arithmetic_discrepancies_are_reported_as_warnings(self):
        warnings = {}
        rows = [{
            "code": "N.1",
            "name": "TEST",
            "majority": 5,
            "validVotes": 100,
            "candidates": [{"votes": 60}, {"votes": 35}],
        }]
        audit_rows(rows, "fixture", warnings)
        self.assertEqual(warnings["candidate_votes_do_not_sum_to_valid_votes"]["count"], 1)
        self.assertEqual(warnings["recorded_majority_differs_from_candidate_votes"]["count"], 1)
        self.assertEqual(
            {flag["type"] for flag in rows[0]["auditFlags"]},
            {
                "candidate_votes_do_not_sum_to_valid_votes",
                "recorded_majority_differs_from_candidate_votes",
            },
        )
        vote_issue = warnings["candidate_votes_do_not_sum_to_valid_votes"]["issues"][0]
        self.assertEqual(vote_issue["candidateVotesTotal"], 95)
        self.assertEqual(vote_issue["sourceValidVotes"], 100)
        self.assertEqual(len(vote_issue["fingerprint"]), 64)

    def test_new_integrity_checks_flag_bad_rows(self):
        warnings = {}
        rows = [{
            "code": "N.9", "name": "BAD", "validVotes": 300, "electorate": 200, "turnout": 120,
            "majority": -5, "winnerCandidate": "Low Votes",
            "candidates": [
                {"name": "Low Votes", "party": "A", "votes": 10},
                {"name": "High Votes", "party": "B", "votes": 290},
                {"name": "High  votes", "party": "B", "votes": -1},
            ],
        }]
        audit_rows(rows, "fixture", warnings)
        for category in (
            "negative_candidate_votes", "turnout_out_of_range", "valid_votes_exceed_electorate",
            "duplicate_candidate_record", "winner_is_not_top_vote_getter", "negative_majority",
        ):
            self.assertIn(category, warnings, category)

    def test_missing_votes_flagged_only_for_contested_seats(self):
        warnings = {}
        contested = {"code": "N.1", "name": "A", "candidates": [{"name": "X", "votes": None}, {"name": "Y", "votes": 5}]}
        uncontested = {"code": "N.2", "name": "B", "uncontested": True, "candidates": [{"name": "Z", "votes": None}]}
        audit_rows([contested, uncontested], "fixture", warnings)
        self.assertEqual(warnings["contested_candidate_votes_missing"]["count"], 1)

    def test_fingerprints_change_when_the_discrepancy_value_changes(self):
        def fingerprint(total):
            warnings = {}
            rows = [{"code": "N.1", "name": "SAME SEAT", "validVotes": 100, "candidates": [{"votes": total}, {"votes": 0}]}]
            audit_rows(rows, "fixture", warnings)
            return warnings["candidate_votes_do_not_sum_to_valid_votes"]["fingerprints"][0]
        self.assertNotEqual(fingerprint(90), fingerprint(10))
        self.assertEqual(fingerprint(90), fingerprint(90))

    def test_warning_baseline_allows_known_counts_and_reductions(self):
        baseline = {
            "schemaVersion": 1,
            "warningLimits": {
                "candidate_votes_do_not_sum_to_valid_votes": 6,
                "recorded_majority_differs_from_candidate_votes": 10,
            },
        }
        warnings = {
            "candidate_votes_do_not_sum_to_valid_votes": {"count": 5},
            "recorded_majority_differs_from_candidate_votes": {"count": 10},
        }
        self.assertEqual(warning_baseline_issues(warnings, baseline), [])

    def test_warning_baseline_rejects_new_categories_and_increases(self):
        baseline = {
            "schemaVersion": 1,
            "warningLimits": {"candidate_votes_do_not_sum_to_valid_votes": 6},
        }
        warnings = {
            "candidate_votes_do_not_sum_to_valid_votes": {"count": 7},
            "duplicate_constituency_code": {"count": 1},
        }
        issues = warning_baseline_issues(warnings, baseline)
        self.assertEqual(len(issues), 2)
        self.assertTrue(any("increased" in issue for issue in issues))
        self.assertTrue(any("new warning category" in issue for issue in issues))

    def test_warning_baseline_rejects_invalid_schema(self):
        self.assertTrue(
            warning_baseline_issues({}, {"schemaVersion": 2, "warningLimits": {}})
        )

    def test_clean_rows_receive_an_empty_audit_flag_array(self):
        warnings = {}
        rows = [{
            "code": "N.1",
            "name": "CLEAN",
            "majority": 10,
            "validVotes": 100,
            "candidates": [{"votes": 55}, {"votes": 45}],
        }]
        audit_rows(rows, "fixture", warnings)
        self.assertEqual(rows[0]["auditFlags"], [])
        self.assertEqual(warnings, {})

    def test_fingerprint_baseline_rejects_a_new_issue_at_unchanged_count(self):
        baseline = {
            "schemaVersion": 1,
            "warningLimits": {"candidate_votes_do_not_sum_to_valid_votes": 1},
            "warningFingerprints": {
                "candidate_votes_do_not_sum_to_valid_votes": ["previous-seat-hash"]
            },
        }
        warnings = {
            "candidate_votes_do_not_sum_to_valid_votes": {
                "count": 1,
                "fingerprints": ["different-seat-hash"],
            }
        }
        issues = warning_baseline_issues(warnings, baseline)
        self.assertTrue(any("new row-level warning fingerprint" in issue for issue in issues))

    def test_fingerprint_baseline_allows_resolved_or_reduced_issues(self):
        baseline = {
            "schemaVersion": 1,
            "warningLimits": {"candidate_votes_do_not_sum_to_valid_votes": 2},
            "warningFingerprints": {
                "candidate_votes_do_not_sum_to_valid_votes": ["issue-a", "issue-b"]
            },
        }
        warnings = {
            "candidate_votes_do_not_sum_to_valid_votes": {
                "count": 1,
                "fingerprints": ["issue-a"],
            }
        }
        self.assertEqual(warning_baseline_issues(warnings, baseline), [])

    def test_candidate_party_uses_source_descriptor_and_preserves_coalition(self):
        source = (
            "UNIQUE CODE,STATE,STATE CONSTITUENCY CODE,STATE CONSTITUENCY NAME,"
            "WINNING PARTY,TOTAL VALID VOTES,BN,BN CANDIDATE,BN VOTE,"
            "OTHER PARTY (1),OTHER PARTY (1) CANDIDATE,OTHER PARTY (1) VOTE,"
            "INDEPENDENT (1),INDEPENDENT (1) CANDIDATE,INDEPENDENT (1) VOTE\n"
            "P.1_N.1,PERAK,N.1,TEST,BN - MCA,180,MCA,WINNER,100,"
            "PEKEMAS,OPPONENT,50,INDEPENDENT - TABLE,THIRD,30\n"
        )
        rows = parsed_with_ids(source, 1982, "state")
        self.assertEqual(rows[0]["winnerCandidate"], "WINNER")
        self.assertEqual(rows[0]["winnerParty"], "MCA")
        self.assertEqual(rows[0]["candidates"][0]["party"], "MCA")
        self.assertEqual(rows[0]["candidates"][0]["coalition"], "BN")
        self.assertEqual(rows[0]["candidates"][1]["party"], "PEKEMAS")
        self.assertEqual(rows[0]["candidates"][2]["party"], "Independent")
        self.assertEqual(rows[0]["candidates"][2]["sourcePartyLabel"], "INDEPENDENT - TABLE")

    def test_candidate_parser_handles_numbered_independent_header_when_label_missing(self):
        source = (
            "UNIQUE CODE,STATE,STATE CONSTITUENCY CODE,STATE CONSTITUENCY NAME,"
            "WINNING PARTY,TOTAL VALID VOTES,INDEPENDENT (1),"
            "INDEPENDENT (1) CANDIDATE,INDEPENDENT (1) VOTE\n"
            "N.1,PERAK,N.1,TEST,INDEPENDENT - TABLE,10,,CANDIDATE,10\n"
        )
        rows = parsed_with_ids(source, 1982, "state")
        self.assertEqual(rows[0]["candidates"][0]["party"], "Independent")
        self.assertEqual(rows[0]["winnerCandidate"], "CANDIDATE")

    def test_source_corrections_move_candidate_with_value_guards(self):
        rows = [
            {"code": "N.20", "name": "GOPENG", "validVotes": 21339, "candidates": [
                {"name": "WINNER", "party": "MCA", "votes": 12018},
                {"name": "RUNNER", "party": "DAP", "votes": 8637},
                {"name": "PAS CANDIDATE", "party": "PAS", "votes": 684},
                {"name": "JAGANATHAN A/L NARIANASAMY", "party": "Independent", "votes": 731},
            ]},
            {"code": "N.21", "name": "GUNTONG", "validVotes": 26412, "candidates": [
                {"name": "CHIN", "party": "MCA", "votes": 16098},
                {"name": "POON", "party": "DAP", "votes": 9583},
            ]},
        ]
        correction = {
            "id": "test-move",
            "type": "move_candidate",
            "state": "Perak",
            "year": 1982,
            "from": {"code": "N.20", "name": "GOPENG"},
            "to": {"code": "N.21", "name": "GUNTONG"},
            "candidate": {"name": "JAGANATHAN A/L NARIANASAMY", "votes": 731, "party": "Independent"},
            "expectedSourceValidVotes": 21339,
            "expectedTargetValidVotes": 26412,
            "evidenceLevel": "test",
            "description": "test",
            "sources": [],
        }
        applied = apply_source_corrections(rows, "Perak", 1982, [correction])
        self.assertEqual(len(applied), 1)
        self.assertEqual(sum(c["votes"] for c in rows[0]["candidates"]), 21339)
        self.assertEqual(sum(c["votes"] for c in rows[1]["candidates"]), 26412)
        self.assertTrue(rows[0]["correctionNotes"])
        self.assertTrue(rows[1]["correctionNotes"])

    def test_source_corrections_fail_closed_when_candidate_or_guard_changes(self):
        rows = [
            {"code": "N.20", "name": "GOPENG", "validVotes": 21339, "candidates": []},
            {"code": "N.21", "name": "GUNTONG", "validVotes": 26412, "candidates": []},
        ]
        correction = {
            "id": "test-move",
            "type": "move_candidate",
            "state": "Perak",
            "year": 1982,
            "from": {"code": "N.20", "name": "GOPENG"},
            "to": {"code": "N.21", "name": "GUNTONG"},
            "candidate": {"name": "MISSING", "votes": 731, "party": "Independent"},
            "expectedSourceValidVotes": 21339,
            "expectedTargetValidVotes": 26412,
            "evidenceLevel": "test",
            "description": "test",
            "sources": [],
        }
        with self.assertRaisesRegex(ValueError, "expected one source candidate"):
            apply_source_corrections(rows, "Perak", 1982, [correction])
        rows[0]["validVotes"] = 999
        with self.assertRaisesRegex(ValueError, "source valid-vote guard failed"):
            apply_source_corrections(rows, "Perak", 1982, [correction])

    def test_field_override_requires_the_expected_old_value(self):
        rows = [{"code": "N. 72", "name": "LAMBIR", "majority": 5562}]
        correction = {
            "id": "test-majority",
            "type": "field_override",
            "state": "Sarawak",
            "year": 2021,
            "row": {"code": "N. 72", "name": "LAMBIR"},
            "field": "majority",
            "expectedValue": 5562,
            "replacementValue": 5790,
            "evidenceLevel": "test",
            "description": "test",
            "sources": [],
        }
        applied = apply_source_corrections(rows, "Sarawak", 2021, [correction])
        self.assertEqual(rows[0]["majority"], 5790)
        self.assertEqual(applied[0]["affectedSeats"][0]["name"], "LAMBIR")
        rows[0]["majority"] = 5000
        with self.assertRaisesRegex(ValueError, "value guard failed"):
            apply_source_corrections(rows, "Sarawak", 2021, [correction])



class Singapore1963SourceTests(unittest.TestCase):
    def test_official_1963_transcription_is_complete_and_arithmetically_consistent(self):
        rows = read_rows_with_ids(
            ROOT / "data" / "states" / "source" / "singapore-1963.csv",
            1963,
            "state",
        )
        self.assertEqual(len(rows), 51)
        self.assertEqual(sum(len(row["candidates"]) for row in rows), 210)
        self.assertEqual({row["state"] for row in rows}, {"SINGAPORE"})
        self.assertEqual(len({row["code"] for row in rows}), 51)
        for row in rows:
            votes = sorted(
                (candidate["votes"] for candidate in row["candidates"]),
                reverse=True,
            )
            self.assertTrue(all(vote is not None for vote in votes))
            self.assertEqual(row["validVotes"], sum(votes))
            self.assertEqual(row["majority"], votes[0] - votes[1])
            self.assertIsNone(row["turnout"])
        winners = {}
        for row in rows:
            winners[row["winnerParty"]] = winners.get(row["winnerParty"], 0) + 1
        self.assertEqual(winners, {"PAP": 37, "BS": 13, "UPP": 1})


if __name__ == "__main__":
    unittest.main()


HEADER = (
    "UNIQUE CODE,STATE,STATE CONSTITUENCY CODE,STATE CONSTITUENCY NAME,WINNING PARTY,"
    "TOTAL VALID VOTES,WINNING MAJORITY,TURNOUT (%),TOTAL ELECTORATE,"
    "BN,BN CANDIDATE,BN VOTE,PH,PH CANDIDATE,PH VOTE,"
    "INDEPENDENT (1),INDEPENDENT (1) CANDIDATE,INDEPENDENT (1) VOTE,"
    "INDEPENDENT (2),INDEPENDENT (2) CANDIDATE,INDEPENDENT (2) VOTE\n"
)


def one_row(code="N.1", winner="BN - UMNO", bn="UMNO,BN-MAN,50", ph="PKR,PH-MAN,40",
            ind1=",,", ind2=",,", valid="90", majority="10", turnout="80", electorate="200"):
    return parsed_with_ids(
        HEADER + f"X,JOHOR,{code},SEAT ONE,{winner},{valid},{majority},{turnout},{electorate},"
        f"{bn},{ph},{ind1},{ind2}\n",
        2020, "state",
    )


class WinnerAttributionTests(unittest.TestCase):
    def audit(self, rows):
        warnings = {}
        audit_rows(rows, "test", warnings)
        return warnings

    def test_unique_label_match_assigns_the_candidate(self):
        rows = one_row()
        self.assertEqual(rows[0]["winnerCandidate"], "BN-MAN")
        self.assertNotIn("winner_candidate_unresolved", self.audit(rows))

    def test_no_match_leaves_candidate_blank_and_flags_it(self):
        rows = one_row(winner="PAS - PAS")
        self.assertEqual(rows[0]["winnerCandidate"], "")
        self.assertEqual(rows[0]["winner"], "PAS - PAS")
        warnings = self.audit(rows)
        self.assertEqual(warnings["winner_candidate_unresolved"]["issues"][0]["reason"], "no_match")

    def test_candidate_with_most_votes_is_never_chosen_by_default(self):
        # PH has more votes, but the source says the winner is PAS: no inference.
        rows = one_row(winner="PAS - PAS", bn="UMNO,A,10", ph="PKR,B,80", valid="90")
        self.assertEqual(rows[0]["winnerCandidate"], "")

    def test_ambiguous_independents_are_not_resolved(self):
        rows = one_row(winner="INDEPENDENT", bn="UMNO,A,10", ph="PKR,B,10",
                       ind1="Independent,I-ONE,60", ind2="Independent,I-TWO,20", valid="100")
        self.assertEqual(rows[0]["winnerCandidate"], "")
        self.assertEqual(rows[0]["winnerParty"], "Independent")
        warnings = self.audit(rows)
        self.assertEqual(warnings["winner_candidate_unresolved"]["issues"][0]["reason"], "ambiguous")

    def test_single_independent_matches(self):
        rows = one_row(winner="INDEPENDENT", bn="UMNO,A,10", ph="PKR,B,10",
                       ind1="Independent,I-ONE,60", valid="80")
        self.assertEqual(rows[0]["winnerCandidate"], "I-ONE")

    def test_party_part_of_label_picks_candidate_when_no_coalition_header(self):
        winner, problem = match_winner_candidate(
            "SF - LPM",
            [{"name": "A", "party": "MCA", "coalition": "ALLIANCE", "votes": 5},
             {"name": "B", "party": "LPM", "votes": 3}],
        )
        self.assertEqual(winner["name"], "B")
        self.assertIsNone(problem)

    def test_two_candidates_for_one_party_are_ambiguous(self):
        winner, problem = match_winner_candidate(
            "BN - UMNO",
            [{"name": "A", "party": "UMNO", "coalition": "BN", "votes": 5},
             {"name": "B", "party": "UMNO", "coalition": "BN", "votes": 3}],
        )
        self.assertIsNone(winner)
        self.assertEqual(problem, "ambiguous")

    def test_coalition_only_label_matches_the_one_coalition_candidate(self):
        winner, problem = match_winner_candidate(
            "BN", [{"name": "A", "party": "Not recorded", "coalition": "BN", "votes": 5},
                   {"name": "B", "party": "PKR", "coalition": "PH", "votes": 3}])
        self.assertEqual(winner["name"], "A")

    def test_recorded_winner_with_fewer_votes_stays_visible(self):
        rows = one_row(winner="BN - UMNO", bn="UMNO,BN-MAN,30", ph="PKR,PH-MAN,60", valid="90", majority="30")
        self.assertEqual(rows[0]["winnerCandidate"], "BN-MAN")
        warnings = self.audit(rows)
        self.assertIn("winner_is_not_top_vote_getter", warnings)
        self.assertNotIn("winner_candidate_unresolved", warnings)


class ConstituencyIdentityTests(unittest.TestCase):
    def two_rows(self, code_a, code_b):
        body = ""
        for index, code in enumerate((code_a, code_b), start=1):
            body += (f"X,JOHOR,{code},SEAT {index},BN - UMNO,90,10,80,200,"
                     "UMNO,A,50,PKR,B,40,,,,,,\n")
        return parsed_with_ids(HEADER + body, 1955, "state")

    def test_real_codes_are_kept_and_used_as_ids(self):
        rows = self.two_rows("N.1", "N.2")
        self.assertEqual([r["code"] for r in rows], ["N.1", "N.2"])
        self.assertEqual([r["id"] for r in rows], ["N.1", "N.2"])

    def test_several_missing_codes_get_distinct_internal_ids_and_one_flag_each(self):
        rows = self.two_rows("", "")
        self.assertEqual([r["code"] for r in rows], [None, None])
        self.assertEqual(len({r["id"] for r in rows}), 2)
        warnings = {}
        audit_rows(rows, "test", warnings)
        self.assertEqual(warnings["missing_constituency_code"]["count"], 2)

    def test_duplicate_source_codes_keep_the_code_but_get_unique_ids(self):
        rows = self.two_rows("N.1", "N.1")
        self.assertEqual([r["code"] for r in rows], ["N.1", "N.1"])
        self.assertEqual(rows[0]["id"], "N.1")
        self.assertNotEqual(rows[1]["id"], "N.1")
        warnings = {}
        audit_rows(rows, "test", warnings)
        self.assertEqual(warnings["duplicate_constituency_code"]["count"], 1)

    def test_internal_id_never_collides_with_a_real_code(self):
        rows = self.two_rows("row-2", "")
        self.assertEqual(len({r["id"] for r in rows}), 2)

    def test_real_historical_files_keep_unique_ids_and_null_codes(self):
        for name, year in (("1954-johor.csv", 1954), ("1955-selangor.csv", 1955)):
            rows = read_rows_with_ids(ROOT / "data" / "states" / "source" / name, year, "state")
            self.assertTrue(rows)
            self.assertEqual(len({r["id"] for r in rows}), len(rows))
            self.assertTrue(all(r["code"] is None for r in rows))
            self.assertFalse(any(str(r["id"]).startswith("Seat ") for r in rows))


class PerDatasetIdTests(unittest.TestCase):
    def test_ids_are_assigned_per_state_not_across_a_national_file(self):
        from build_data import finalise_ids
        perlis = [{"code": f"N.{i:02d}", "name": f"P{i}"} for i in range(1, 4)]
        kedah = [{"code": f"N.{i:02d}", "name": f"K{i}"} for i in range(1, 4)]
        for rows in (perlis, kedah):  # each state is a separate dataset, as in build()
            finalise_ids(rows)
            self.assertEqual([r["id"] for r in rows], ["N.01", "N.02", "N.03"])

    def test_every_built_row_has_a_unique_id_and_unique_codes_are_the_id(self):
        import glob, json
        root = Path(__file__).resolve().parents[1]
        paths = glob.glob(str(root / "data/build/states/*/[0-9]*.json")) + glob.glob(str(root / "data/build/federal/[0-9]*.json"))
        self.assertGreater(len(paths), 100)
        for path in paths:
            rows = json.loads(Path(path).read_text(encoding="utf-8"))["rows"]
            ids = [r["id"] for r in rows]
            self.assertEqual(len(ids), len(set(ids)), path)
            codes = [r["code"] for r in rows if r.get("code")]
            if len(codes) == len(set(codes)):
                for r in rows:
                    if r.get("code"):
                        self.assertEqual(r["id"], r["code"], path)


class NumericParsingTests(unittest.TestCase):
    def test_statuses(self):
        self.assertEqual(parse_number("1,234"), (1234, "ok"))
        self.assertEqual(parse_number("85.5%"), (85.5, "ok"))
        self.assertEqual(parse_number(""), (None, "empty"))
        self.assertEqual(parse_number("   "), (None, "empty"))
        self.assertEqual(parse_number(None), (None, "empty"))
        self.assertEqual(parse_number("N/A"), (None, "empty"))
        self.assertEqual(parse_number("80 %"), (80, "ok"))
        for bad in ("80%%", "8%0", "%80", "%", "5%5%"):
            with self.subTest(value=bad):
                self.assertEqual(parse_number(bad), (None, "malformed" if bad != "%" else "malformed"))
        self.assertEqual(parse_number("12x4"), (None, "malformed"))
        self.assertEqual(parse_number("12,345,678"), (12345678, "ok"))
        for bad in ("1,23", "1,2345", ",123", "12,34,567", "1,234,5"):
            with self.subTest(value=bad):
                self.assertEqual(parse_number(bad), (None, "malformed"))
        self.assertEqual(parse_number("nan"), (None, "malformed"))
        self.assertEqual(parse_number("inf"), (None, "malformed"))

    def test_blank_fields_are_not_flagged(self):
        rows = one_row(majority="", turnout="", electorate="")
        warnings = {}
        audit_rows(rows, "test", warnings)
        self.assertNotIn("malformed_numeric_value", warnings)

    def test_malformed_fields_are_flagged_with_field_and_original_value(self):
        rows = one_row(majority="ten", bn="UMNO,BN-MAN,5O")
        warnings = {}
        audit_rows(rows, "test", warnings)
        issues = warnings["malformed_numeric_value"]["issues"]
        self.assertEqual({(i["field"], i["sourceValue"]) for i in issues},
                         {("winning majority", "ten"), ("BN-MAN votes", "5O")})
        self.assertIsNone(rows[0]["majority"])

    def test_out_of_range_turnout_is_still_flagged(self):
        rows = one_row(turnout="140")
        warnings = {}
        audit_rows(rows, "test", warnings)
        self.assertIn("turnout_out_of_range", warnings)

    def test_transient_parser_keys_do_not_reach_output(self):
        rows = one_row(majority="ten", winner="PAS - PAS")
        audit_rows(rows, "test", {})
        self.assertFalse([k for k in rows[0] if k.startswith("_")])


class UnopposedHistoryRowTests(unittest.TestCase):
    def test_single_candidate_without_votes_is_unopposed_and_loses_placeholder_zeros(self):
        placeholder = {"candidates": [{"votes": None}], "turnout": 0, "validVotes": 0, "uncontested": False}
        plain = {"candidates": [{"votes": None}], "turnout": None, "validVotes": None, "uncontested": False}
        contested = {"candidates": [{"votes": 10}, {"votes": 5}], "turnout": 0, "validVotes": 0, "uncontested": False}
        single_with_votes = {"candidates": [{"votes": 7}], "turnout": 50, "validVotes": 7, "uncontested": False}
        rows = [placeholder, plain, contested, single_with_votes]
        self.assertEqual(mark_unopposed_history_rows(rows), 2)
        for row in (placeholder, plain):
            self.assertTrue(row["uncontested"])
            self.assertIsNone(row["turnout"])
            self.assertIsNone(row["validVotes"])
        self.assertFalse(contested["uncontested"])
        self.assertEqual(contested["turnout"], 0)
        self.assertFalse(single_with_votes["uncontested"])
        self.assertEqual(single_with_votes["turnout"], 50)
