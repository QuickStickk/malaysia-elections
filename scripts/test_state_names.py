import json
import re
import unittest
from pathlib import Path

import build_boundaries
import build_data

LIB_JS = (Path(__file__).resolve().parents[1] / "js" / "lib.js").read_text(encoding="utf-8")

CASES = {
    "Johore": "JOHOR",
    "  negri   sembilan ": "NEGERI SEMBILAN",
    "MALACCA (SETTLEMENT OF)": "MELAKA",
    "TRENGGANU (STATE OF)": "TERENGGANU",
    "WILAYAH PERSEKUTUAN LABUAN": "LABUAN",
    "W.P. Kuala Lumpur": "KUALA LUMPUR",
    "SABAH": "SABAH",
    "": "",
}


class CanonicalStateTests(unittest.TestCase):
    def test_both_build_scripts_agree_on_every_spelling(self):
        for module in (build_data, build_boundaries):
            for raw, expected in CASES.items():
                with self.subTest(module=module.__name__, raw=raw):
                    self.assertEqual(module.canonical_state(raw), expected)

    def test_browser_aliases_match_the_build_aliases(self):
        import state_names

        block = re.search(r"const STATE_ALIASES = \{(.*?)\};", LIB_JS, re.S).group(1)
        pairs = re.findall(r'(?:"([^"]+)"|([A-Z]+)):\s*"([^"]+)"', block)
        browser = {quoted or bare: target for quoted, bare, target in pairs}
        self.assertEqual(browser, state_names.STATE_ALIASES)


if __name__ == "__main__":
    unittest.main()
