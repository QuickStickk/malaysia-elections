import unittest

from build_data import (
    apply_source_corrections,
    audit_rows,
    canonical_state,
    parse_csv_text,
    warning_baseline_issues,
    read_csv_rows,
    ROOT,
)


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
        rows = parse_csv_text(source, 1955, "federal")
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
        rows = parse_csv_text(source, 2023, "state")
        self.assertEqual(rows[0]["code"], "N.1")
        self.assertEqual(rows[0]["parentCode"], "P.1")
        self.assertEqual(rows[0]["parentName"], "LANGKAWI")
        self.assertEqual(rows[0]["winnerParty"], "PAS")
        self.assertEqual(rows[0]["candidates"][0]["votes"], 60)

    def test_missing_early_constituency_code_gets_stable_fallback(self):
        source = (
            "UNIQUE CODE,STATE,STATE CONSTITUENCY NAME,WINNING PARTY,"
            "TOTAL ELECTORATE\n"
            ",JOHORE,JOHORE BAHRU CENTRAL,ALLIANCE - UMNO,6224\n"
        )
        rows = parse_csv_text(source, 1954, "state")
        self.assertEqual(rows[0]["code"], "Seat 1")
        self.assertEqual(rows[0]["name"], "JOHORE BAHRU CENTRAL")

    def test_independent_label_and_state_aliases(self):
        source = (
            "UNIQUE CODE,STATE,STATE CONSTITUENCY CODE,STATE CONSTITUENCY NAME,"
            "WINNING PARTY,INDEPENDENT (1),INDEPENDENT (1) CANDIDATE,"
            "INDEPENDENT (1) VOTE\n"
            "N.1,NEGRI SEMBILAN,N.1,SEREMBAN,INDEPENDENT - BEBAS,"
            "INDEPENDENT - RING,WINNER,12\n"
        )
        rows = parse_csv_text(source, 2023, "state")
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
        rows = parse_csv_text(source, 1982, "state")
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
        rows = parse_csv_text(source, 1982, "state")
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
        rows = read_csv_rows(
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
