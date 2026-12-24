"""One spelling per state, shared by the data and boundary builds.

js/lib.js keeps a browser copy of this table; test_state_names.py holds the two together.
"""
from __future__ import annotations

import re
from typing import Any

STATE_ALIASES = {
    "JOHORE": "JOHOR",
    "PENANG": "PULAU PINANG",
    "PENANG (SETTLEMENT OF)": "PULAU PINANG",
    "PULAU PINANG (SETTLEMENT OF)": "PULAU PINANG",
    "TRENGGANU": "TERENGGANU",
    "TRENGGANU (STATE OF)": "TERENGGANU",
    "NEGRI SEMBILAN": "NEGERI SEMBILAN",
    "MALACCA": "MELAKA",
    "MALACCA (SETTLEMENT OF MALACCA)": "MELAKA",
    "MALACCA (SETTLEMENT OF)": "MELAKA",
}


def canonical_state(value: Any) -> str:
    state = re.sub(r"\s+", " ", str(value or "").strip().upper())
    if state in STATE_ALIASES:
        return STATE_ALIASES[state]
    # "WILAYAH PERSEKUTUAN KUALA LUMPUR", "W.P. KUALA LUMPUR", "WP LABUAN" -> "KUALA LUMPUR", "LABUAN"
    territory = re.fullmatch(r"(?:WILAYAH PERSEKUTUAN|W\.?\s?P\.?)\s+(.+)", state)
    if territory:
        return territory.group(1).strip()
    return state
