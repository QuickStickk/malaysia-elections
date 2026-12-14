# Known source-data discrepancies

These are the seat-level discrepancies the build currently detects and pins in `data/known-warnings.json`. They are **unresolved and unverified**: the Atlas shows source values as supplied (with an audit badge) and never silently corrects them. Each line is a verification task: compare against the SPR gazetted return, then either open a `data-correction` issue with the evidence or, if the source is right, document why.

Where the recorded majority agrees with the top-two vote counts but the named winner does not, the *winner attribution* is the likelier error; that is a lead, not proof.

Regenerate this list from `data/build/validation-report.json` after any data change.

| Category | Dataset | Seat | Details |
|---|---|---|---|
| `candidate_votes_do_not_sum_to_valid_votes` | states/perlis/1978 (source/1978.csv) | N.10 BANDAR ARAU | candidateVotesTotal=4065, sourceValidVotes=4085, difference=-20 |
| `candidate_votes_do_not_sum_to_valid_votes` | states/terengganu/1964 (source/1964.csv) | S. 20 KEMAMAN SELATAN | candidateVotesTotal=5042, sourceValidVotes=4767, difference=275 |
| `candidate_votes_do_not_sum_to_valid_votes` | states/selangor/1978 (source/1978.csv) | N.11 ASAM JAWA | candidateVotesTotal=7711, sourceValidVotes=7712, difference=-1 |
| `candidate_votes_do_not_sum_to_valid_votes` | states/johor/1954 (source/1954-johor.csv) | Seat 7 BATU PAHAT INLAND | candidateVotesTotal=10810, sourceValidVotes=9809, difference=1001 |
| `contested_candidate_votes_missing` | states/selangor/1955 (source/1955-selangor.csv) | Seat 13 SABAK BERNAM | missingCount=4, candidateCount=4 |
| `recorded_majority_differs_from_candidate_votes` | federal/1990 | P. 51 PARIT BUNTAR | calculatedMajority=739, sourceMajority=740, difference=1 |
| `recorded_majority_differs_from_candidate_votes` | states/perlis/1978 (source/1978.csv) | N.10 BANDAR ARAU | calculatedMajority=118, sourceMajority=138, difference=20 |
| `recorded_majority_differs_from_candidate_votes` | states/kelantan/1982 (source/1982.csv) | N.25 PULAI CHONDONG | calculatedMajority=1138, sourceMajority=1137, difference=-1 |
| `recorded_majority_differs_from_candidate_votes` | states/selangor/1978 (source/1978.csv) | N.11 ASAM JAWA | calculatedMajority=2689, sourceMajority=2688, difference=-1 |
| `recorded_majority_differs_from_candidate_votes` | states/negeri-sembilan/1978 (source/1978.csv) | N.13 SERI MENANTI | calculatedMajority=998, sourceMajority=1669, difference=671 |
| `recorded_majority_differs_from_candidate_votes` | states/negeri-sembilan/1986 (source/1986.csv) | N. 14 JOHOL | calculatedMajority=997, sourceMajority=977, difference=-20 |
| `recorded_majority_differs_from_candidate_votes` | states/pahang/1986 (source/1986.csv) | N. 27 PELANGAI | calculatedMajority=4164, sourceMajority=4154, difference=-10 |
| `recorded_majority_differs_from_candidate_votes` | states/sarawak/1996 (history/sarawak.json) | N. 6 SATOK | calculatedMajority=5820, sourceMajority=5830, difference=10 |
| `recorded_majority_differs_from_candidate_votes` | states/sarawak/1996 (history/sarawak.json) | N. 14 BENGOH | calculatedMajority=1447, sourceMajority=1627, difference=180 |
| `winner_is_not_top_vote_getter` | federal/1969 | P. 138 KANOWIT | winnerVotes=787, topVotes=2020 |
| `winner_is_not_top_vote_getter` | federal/1978 | P.124 KINABATANGAN | winnerVotes=2766, topVotes=4935 |
| `winner_is_not_top_vote_getter` | federal/1986 | P. 133 LABUAN | winnerVotes=780, topVotes=2448 |
| `winner_is_not_top_vote_getter` | federal/2018 | P. 115 BATU | winnerVotes=383, topVotes=38125 |
| `winner_is_not_top_vote_getter` | states/terengganu/1974 (source/1974.csv) | N.20 BATU BUROK | winnerVotes=196, topVotes=1706 |

Total: 19 flagged seat-level issues.
