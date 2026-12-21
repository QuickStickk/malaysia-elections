"""Ballot-reconciliation and candidate-count checks (audit_rows).

Each fixture is a small CSV run through the real parser, so the header aliases
and the blank / malformed / valid distinctions are tested end to end.
"""
import unittest

from build_data import audit_rows, finalise_ids, new_coverage, parse_csv_text

CANDIDATES = (
    "BN,BN CANDIDATE,BN VOTE,PH,PH CANDIDATE,PH VOTE,"
    "INDEPENDENT (1),INDEPENDENT (1) CANDIDATE,INDEPENDENT (1) VOTE"
)


def make_rows(extra_headers, extra_cells, bn="UMNO,AAA,60", ph="PKR,BBB,30", ind=",,", valid="90"):
    header = (
        "STATE,STATE CONSTITUENCY CODE,STATE CONSTITUENCY NAME,WINNING PARTY,TOTAL VALID VOTES,"
        + (extra_headers + "," if extra_headers else "")
        + CANDIDATES
        + "\n"
    )
    line = (
        f"JOHOR,N.1,SEAT,BN - UMNO,{valid},"
        + (extra_cells + "," if extra_headers else "")
        + f"{bn},{ph},{ind}\n"
    )
    rows = parse_csv_text(header + line, 2020, "state")
    finalise_ids(rows)
    return rows


def run(rows, source="fixture"):
    warnings, coverage = {}, new_coverage()
    audit_rows(rows, source, warnings, coverage)
    return warnings, coverage


BALLOT_HEADERS = "TOTAL BALLOTS ISSUED,TOTAL UNRETURNED BALLOTS,TOTAL REJECTED VOTES"


class BallotReconciliationTests(unittest.TestCase):
    def check(self, cells, headers=BALLOT_HEADERS, valid="90"):
        rows = make_rows(headers, cells, valid=valid)
        warnings, coverage = run(rows)
        return warnings, coverage["ballotReconciliation"]

    def test_passing_record_is_eligible_and_raises_no_warning(self):
        warnings, result = self.check("100,6,4")
        self.assertNotIn("ballot_totals_do_not_reconcile", warnings)
        self.assertEqual((result["eligible"], result["passed"], result["failed"]), (1, 1, 0))

    def test_failing_record_reports_every_input_and_the_difference(self):
        warnings, result = self.check("100,6,5")
        issue = warnings["ballot_totals_do_not_reconcile"]["issues"][0]
        self.assertEqual(
            (issue["ballotsIssued"], issue["unreturnedBallots"], issue["rejectedVotes"],
             issue["sourceValidVotes"], issue["calculatedValidVotes"], issue["difference"]),
            (100, 6, 5, 90, 89, 1),
        )
        self.assertEqual((result["eligible"], result["failed"]), (1, 1))

    def test_thousands_separators_are_read(self):
        warnings, result = self.check('"12,000",300,"1,200"', valid="10500")
        self.assertEqual((result["passed"], result["failed"]), (1, 0))

    def test_source_header_variants_are_all_recognised(self):
        for headers in (
            "TOTAL BALLOT ISSUED,TOTAL UNRETURNED VOTES,TOTAL REJECTED VOTES",
            "TOTAL BALLOTS ISSUED,TOTAL UNRETURNED VOTES,TOTAL REJECTED BALLOTS",
            "total  ballots issued,Total Unreturned Ballots,TOTAL REJECTED VOTES",
        ):
            with self.subTest(headers=headers):
                _, result = self.check("100,6,4", headers=headers)
                self.assertEqual(result["passed"], 1)

    def test_blank_unreturned_is_not_zero(self):
        # 100 - 0 - 4 = 96 would FAIL against 90; a blank must instead be untestable.
        warnings, result = self.check("100,,4")
        self.assertNotIn("ballot_totals_do_not_reconcile", warnings)
        self.assertEqual(result["eligible"], 0)
        self.assertEqual(result["skipped"], {"blankCell": 1})

    def test_each_blank_input_makes_the_record_untestable(self):
        for cells in (",6,4", "100,,4", "100,6,"):
            with self.subTest(cells=cells):
                warnings, result = self.check(cells)
                self.assertEqual(result["eligible"], 0)
                self.assertEqual(result["skipped"], {"blankCell": 1})
                self.assertEqual(warnings, {})

    def test_blank_valid_votes_is_untestable(self):
        warnings, result = self.check("100,6,4", valid="")
        self.assertEqual(result["skipped"], {"blankCell": 1})
        self.assertEqual(warnings, {})

    def test_unavailable_markers_are_blank_not_malformed(self):
        warnings, result = self.check("100,N/A,4")
        self.assertEqual(result["skipped"], {"blankCell": 1})
        self.assertNotIn("malformed_numeric_value", warnings)

    def test_historical_file_without_the_columns_raises_nothing(self):
        warnings, result = self.check("", headers="")
        self.assertEqual(warnings, {})
        self.assertEqual(result["eligible"], 0)
        self.assertEqual(result["skipped"], {"columnsAbsent": 1})

    def test_file_missing_one_column_is_untestable_not_zero(self):
        # Federal 1955-1986 style: issued and rejected exist, unreturned does not.
        warnings, result = self.check("100,4", headers="TOTAL BALLOTS ISSUED,TOTAL REJECTED VOTES")
        self.assertEqual(warnings, {})
        self.assertEqual(result["skipped"], {"someColumnsAbsent": 1})

    def test_malformed_value_is_reported_and_never_treated_as_valid(self):
        warnings, result = self.check("100,6,4O")
        issues = warnings["malformed_numeric_value"]["issues"]
        self.assertEqual({(i["field"], i["sourceValue"]) for i in issues}, {("total rejected votes", "4O")})
        self.assertNotIn("ballot_totals_do_not_reconcile", warnings)
        self.assertEqual(result["skipped"], {"malformed": 1})

    def test_malformed_valid_votes_is_reported_once(self):
        warnings, result = self.check("100,6,4", valid="9O")
        self.assertEqual(warnings["malformed_numeric_value"]["count"], 1)
        self.assertEqual(result["skipped"], {"malformed": 1})

    def test_negative_figures_are_reported_and_skipped(self):
        warnings, result = self.check("100,-6,4")
        issue = warnings["invalid_validation_figure"]["issues"][0]
        self.assertEqual(issue["sourceValue"], -6)
        self.assertNotIn("ballot_totals_do_not_reconcile", warnings)
        self.assertEqual(result["skipped"], {"invalidValue": 1})

    def test_fractional_and_percent_ballot_figures_are_malformed(self):
        for cells, bad in (("100.5,6,4", "100.5"), ("100,6%,4", "6%"), ('"1,000%",6,4', "1,000%")):
            with self.subTest(cells=cells):
                warnings, result = self.check(cells)
                self.assertEqual(
                    [i["sourceValue"] for i in warnings["malformed_numeric_value"]["issues"]], [bad]
                )
                self.assertNotIn("ballot_totals_do_not_reconcile", warnings)
                self.assertEqual(result["skipped"], {"malformed": 1})

    def test_zero_is_a_real_value_when_written(self):
        # An explicit 0 is a present figure (an uncontested seat reads 0/0/0/0).
        rows = make_rows(BALLOT_HEADERS, "0,0,0", bn="UMNO,AAA,", ph=",,", valid="0")
        warnings, coverage = run(rows)
        self.assertEqual(coverage["ballotReconciliation"]["passed"], 1)

    def test_rows_without_parser_figures_are_untestable(self):
        # Normalised JSON sources (Sabah, Sarawak, MECo) never carry these fields.
        rows = [{"code": "N.1", "name": "X", "validVotes": 90, "candidates": [{"votes": 90}]}]
        warnings, coverage = run(rows)
        self.assertEqual(warnings, {})
        self.assertEqual(coverage["ballotReconciliation"]["skipped"], {"columnsAbsent": 1})
        self.assertEqual(coverage["candidateCount"]["skipped"], {"columnAbsent": 1})

    def test_transient_figures_do_not_reach_the_output_rows(self):
        rows = make_rows(BALLOT_HEADERS, "100,6,4")
        run(rows)
        self.assertFalse([key for key in rows[0] if key.startswith("_")])

    def test_coverage_is_broken_down_by_source(self):
        rows = make_rows(BALLOT_HEADERS, "100,6,4")
        _, coverage = run(rows, source="states/johor/2020")
        self.assertEqual(
            coverage["ballotReconciliation"]["bySource"],
            {"states/johor/2020": {"eligible": 1, "passed": 1, "failed": 0, "skipped": {}}},
        )

    def test_a_source_whose_rows_are_all_skipped_is_still_listed(self):
        rows = make_rows(BALLOT_HEADERS, "100,,4") + make_rows(BALLOT_HEADERS, ",6,4")
        _, coverage = run(rows, source="states/old/1955")
        result = coverage["ballotReconciliation"]
        self.assertEqual(
            result["bySource"],
            {"states/old/1955": {"eligible": 0, "passed": 0, "failed": 0, "skipped": {"blankCell": 2}}},
        )
        self.assertEqual(result["skipped"], {"blankCell": 2})
        self.assertEqual(result["eligible"], 0)

    def test_a_source_with_eligible_and_skipped_rows_reports_both(self):
        rows = (
            make_rows(BALLOT_HEADERS, "100,6,4")
            + make_rows(BALLOT_HEADERS, "100,6,5")
            + make_rows(BALLOT_HEADERS, "100,,4")
            + make_rows(BALLOT_HEADERS, "100,6,4O")
        )
        _, coverage = run(rows, source="states/mixed/2020")
        result = coverage["ballotReconciliation"]
        self.assertEqual(
            result["bySource"]["states/mixed/2020"],
            {"eligible": 2, "passed": 1, "failed": 1, "skipped": {"blankCell": 1, "malformed": 1}},
        )
        self.assertEqual(result["skipped"], {"blankCell": 1, "malformed": 1})
        self.assertEqual((result["eligible"], result["passed"], result["failed"]), (2, 1, 1))

    def test_candidate_count_tracks_skipped_rows_by_source(self):
        rows = make_rows("", "") + make_rows("NUMBER OF CANDIDATES", "2")
        _, coverage = run(rows, source="states/x/2020")
        self.assertEqual(
            coverage["candidateCount"]["bySource"]["states/x/2020"],
            {"eligible": 1, "passed": 1, "failed": 0, "skipped": {"columnAbsent": 1}},
        )

    def test_malformed_value_does_not_hide_an_invalid_one(self):
        warnings, result = self.check("100,-6,4O")
        self.assertEqual(
            [i["sourceValue"] for i in warnings["invalid_validation_figure"]["issues"]], [-6]
        )
        self.assertEqual(
            [i["sourceValue"] for i in warnings["malformed_numeric_value"]["issues"]], ["4O"]
        )
        self.assertNotIn("ballot_totals_do_not_reconcile", warnings)
        self.assertEqual((result["eligible"], result["skipped"]), (0, {"malformed": 1}))

    def test_malformed_valid_votes_does_not_hide_an_invalid_ballot_figure(self):
        warnings, result = self.check("100,-6,4", valid="9O")
        self.assertIn("invalid_validation_figure", warnings)
        self.assertIn("malformed_numeric_value", warnings)
        self.assertNotIn("ballot_totals_do_not_reconcile", warnings)


class CandidateCountTests(unittest.TestCase):
    def check(self, declared, **kwargs):
        rows = make_rows("NUMBER OF CANDIDATES", declared, **kwargs)
        warnings, coverage = run(rows)
        return warnings, coverage["candidateCount"]

    def test_matching_count_passes(self):
        warnings, result = self.check("2")
        self.assertEqual((result["eligible"], result["passed"]), (1, 1))
        self.assertNotIn("candidate_count_mismatch", warnings)

    def test_mismatch_is_reported_with_both_counts(self):
        warnings, result = self.check("3")
        issue = warnings["candidate_count_mismatch"]["issues"][0]
        self.assertEqual((issue["declaredCandidates"], issue["parsedCandidates"], issue["difference"]), (3, 2, -1))
        self.assertEqual(result["failed"], 1)

    def test_independents_count_as_candidates(self):
        _, result = self.check("3", ind="IND,CCC,5")
        self.assertEqual(result["passed"], 1)

    def test_blank_declared_count_is_untestable_not_zero(self):
        warnings, result = self.check("")
        self.assertEqual(warnings, {})
        self.assertEqual(result["skipped"], {"blankCell": 1})

    def test_missing_column_is_untestable(self):
        rows = make_rows("", "")
        warnings, coverage = run(rows)
        self.assertEqual(warnings, {})
        self.assertEqual(coverage["candidateCount"]["skipped"], {"columnAbsent": 1})

    def test_malformed_count_is_reported_and_not_compared(self):
        warnings, result = self.check("t2")
        self.assertEqual(warnings["malformed_numeric_value"]["issues"][0]["sourceValue"], "t2")
        self.assertNotIn("candidate_count_mismatch", warnings)
        self.assertEqual(result["skipped"], {"malformed": 1})

    def test_zero_or_negative_count_is_invalid(self):
        for declared in ("0", "-2"):
            with self.subTest(declared=declared):
                warnings, result = self.check(declared)
                self.assertIn("invalid_validation_figure", warnings)
                self.assertNotIn("candidate_count_mismatch", warnings)
                self.assertEqual(result["skipped"], {"invalidValue": 1})

    def test_fractional_or_percent_count_is_malformed(self):
        for declared in ("2.5", "2%"):
            with self.subTest(declared=declared):
                warnings, result = self.check(declared)
                self.assertIn("malformed_numeric_value", warnings)
                self.assertNotIn("candidate_count_mismatch", warnings)
                self.assertEqual(result["skipped"], {"malformed": 1})

    def test_row_with_no_candidate_records_is_incomplete_not_a_mismatch(self):
        warnings, result = self.check("2", bn=",,", ph=",,")
        self.assertNotIn("candidate_count_mismatch", warnings)
        self.assertEqual(result["skipped"], {"incompleteCandidateRecords": 1})

    def test_votes_without_a_candidate_name_make_the_row_incomplete(self):
        warnings, result = self.check("3", ph="PKR,,30")
        self.assertNotIn("candidate_count_mismatch", warnings)
        self.assertEqual(result["skipped"], {"incompleteCandidateRecords": 1})


if __name__ == "__main__":
    unittest.main()
