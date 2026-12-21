"""Counts are parsed strictly; only turnout may be a percentage."""
import unittest

from build_data import audit_rows, finalise_ids, parse_count, parse_csv_text, parse_number

HEADER = (
    "STATE,STATE CONSTITUENCY CODE,STATE CONSTITUENCY NAME,WINNING PARTY,TOTAL VALID VOTES,"
    "WINNING MAJORITY,TURNOUT (%),TOTAL ELECTORATE,BN,BN CANDIDATE,BN VOTE,PH,PH CANDIDATE,PH VOTE\n"
)


def one(valid="90", majority="10", turnout="80", electorate="200", bn_votes="50", ph_votes="40"):
    rows = parse_csv_text(
        HEADER + f"JOHOR,N.1,SEAT,BN - UMNO,{valid},{majority},{turnout},{electorate},"
        f"UMNO,AAA,{bn_votes},PKR,BBB,{ph_votes}\n",
        2020, "state",
    )
    finalise_ids(rows)
    warnings = {}
    audit_rows(rows, "t", warnings)
    return rows[0], warnings


class ParseCountTests(unittest.TestCase):
    def test_valid_counts(self):
        for text, expected in (("1234", 1234), ("1,234", 1234), ("12,345,678", 12345678),
                               ("0", 0), (" 42 ", 42), ("5.0", 5), ("-3", -3)):
            with self.subTest(text=text):
                self.assertEqual(parse_count(text), (expected, "ok"))

    def test_blank_and_unavailable_are_empty_not_zero(self):
        for text in ("", "  ", None, "N/A", "-", "NIL"):
            with self.subTest(text=text):
                self.assertEqual(parse_count(text), (None, "empty"))

    def test_percent_suffix_is_malformed_for_counts(self):
        for text in ("1,234%", "1234%", "50%", "%"):
            with self.subTest(text=text):
                self.assertEqual(parse_count(text), (None, "malformed"))

    def test_fractional_counts_are_malformed(self):
        for text in ("12.5", "0.5", "1,234.5", "-2.25"):
            with self.subTest(text=text):
                self.assertEqual(parse_count(text), (None, "malformed"))

    def test_other_malformed_forms_stay_malformed(self):
        for text in ("1,23", "12x4", "nan", "inf", "1,2345"):
            with self.subTest(text=text):
                self.assertEqual(parse_count(text), (None, "malformed"))

    def test_percentage_parser_is_unchanged(self):
        self.assertEqual(parse_number("85.5%"), (85.5, "ok"))
        self.assertEqual(parse_number("12.5"), (12.5, "ok"))


class FieldRoutingTests(unittest.TestCase):
    def test_turnout_may_be_a_percentage_or_fraction(self):
        for turnout, expected in (("80", 80), ("80%", 80), ("79.65", 79.65), ("79.65%", 79.65)):
            with self.subTest(turnout=turnout):
                row, warnings = one(turnout=turnout)
                self.assertEqual(row["turnout"], expected)
                self.assertNotIn("malformed_numeric_value", warnings)

    def test_valid_thousands_separated_counts_are_kept(self):
        row, warnings = one(valid='"1,000"', majority='"1,000"', electorate='"12,345"',
                            bn_votes='"1,000"', ph_votes="0")
        self.assertEqual((row["validVotes"], row["majority"], row["electorate"]), (1000, 1000, 12345))
        self.assertEqual(row["candidates"][0]["votes"], 1000)
        self.assertNotIn("malformed_numeric_value", warnings)

    def test_each_count_field_rejects_percent_and_fraction(self):
        cases = {
            "total valid votes": {"valid": "90%"},
            "winning majority": {"majority": "10.5"},
            "total electorate": {"electorate": '"1,200%"'},
            "AAA votes": {"bn_votes": "50.5"},
            "BBB votes": {"ph_votes": "40%"},
        }
        for field, kwargs in cases.items():
            with self.subTest(field=field):
                row, warnings = one(**kwargs)
                fields = [i["field"] for i in warnings["malformed_numeric_value"]["issues"]]
                self.assertEqual(fields, [field])


if __name__ == "__main__":
    unittest.main()
