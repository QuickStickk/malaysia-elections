# Data sources and attribution

## Reproducible browser-data build

The source imports are preserved and treated as inputs, not edited in place. The standard-library script `scripts/build_data.py` compiles federal CSVs, Peninsular state CSVs and the existing normalized Sabah/Sarawak JSON into one browser-facing row schema. Generated files are written to `data/build/`, which **is committed** so the site works without a build step, with separate JSON datasets for each federal election and each configured state election, per-state seat-count trends and a validation report.

The shared frontend reads only these precompiled JSON files. It no longer parses the original CSV variants at runtime. GitHub Actions rebuilds the data, fails if the committed `data/build/` or `data/known-warnings.json` differs from the rebuild (checked with `git status --porcelain`, which also catches generated files that were never committed), runs the unit tests and a headless-browser smoke test, and only then deploys. Local development uses the same commands documented in the root README.

The build checks source-file availability, minimum column compatibility, non-empty configured datasets, duplicate and missing constituency codes, malformed numeric cells, winner attribution, candidate-vote sums and recorded majorities where enough source values exist. Discrepancies are reported in `data/build/validation-report.json` as non-fatal warnings with representative examples. No source values are changed to make a check pass. The report describes automated consistency checks only; it is not an independent verification against SPR gazetted returns, and map joins are audited separately by `scripts/build_boundaries.py` (see [map-boundaries.md](map-boundaries.md)).

## Federal parliamentary results

The first Federal dataset imports source CSV files from [Tindak Malaysia — HISTORICAL-ELECTION-RESULTS](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS), covering the 1955 Federal Legislative Council election and general elections from 1959 through 2022.

Files are stored in `data/federal/source/` in the source repository's original column layout. The browser interprets common constituency, party, candidate, vote, turnout and majority fields for the explorer. Column conventions differ across election years; parser smoke tests have been run across all 16 election files, but the import has not been independently audited against all SPR gazetted returns.

`data/federal/coverage.json` records the row and candidate-entry counts produced by the current parser. These are imported-source counts, not assertions about the total number of seats legally in existence at each date. Some election years used different seat totals, polling schedules, and territorial coverage.

## Peninsular state DUN results

The shared state results files are stored in `data/states/source/`. They originate from the Tindak Malaysia repository and include:

- Separate 1954 Johor and Terengganu state election tables.
- Selected 1955 state election tables for Kedah, Kelantan, Melaka, Negeri Sembilan, Pahang, Perak, Perlis, Pulau Pinang and Selangor.
- National state-election CSVs from 1959, 1964, 1969, 1974, 1978, 1982, 1986, 1990, 1995 and 1999, with state-by-state differences in coverage.
- A separate 1978 Kelantan DUN results file.
- 2013 and 2018 national DUN results.
- 2022 state results for selected states, plus a dedicated Johor 2022 file.
- The 2023 PRN6 results for Kedah, Kelantan, Negeri Sembilan, Pulau Pinang, Selangor and Terengganu.
- Separate 2026 result files for Johor, Melaka and Negeri Sembilan.

The 2026 files each come from their own upstream folder, with the upstream metadata that exists:

- Johor: [`2026-JOHOR-STATE-ELECTIONS`](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/tree/main/2026-JOHOR-STATE-ELECTIONS), results file [`2026_JOHOR_DUN_RESULTS.csv`](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/blob/main/2026-JOHOR-STATE-ELECTIONS/2026_JOHOR_DUN_RESULTS.csv); results metadata in [`METADATA`](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/tree/main/2026-JOHOR-STATE-ELECTIONS/METADATA) ([CSV](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/blob/main/2026-JOHOR-STATE-ELECTIONS/METADATA/JOHOR_2026_ELECTION_RESULTS_METADATA.csv), [PDF](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/blob/main/2026-JOHOR-STATE-ELECTIONS/METADATA/JOHOR_2026_ELECTION_RESULTS_METADATA.pdf)).
- Negeri Sembilan: [`2026-NEGERI-SEMBILAN-STATE-ELECTIONS`](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/tree/main/2026-NEGERI-SEMBILAN-STATE-ELECTIONS), results file [`2026_NEGERI_SEMBILAN_DUN_RESULTS.csv`](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/blob/main/2026-NEGERI-SEMBILAN-STATE-ELECTIONS/2026_NEGERI_SEMBILAN_DUN_RESULTS.csv); results metadata in [`METADATA`](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/tree/main/2026-NEGERI-SEMBILAN-STATE-ELECTIONS/METADATA) ([CSV](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/blob/main/2026-NEGERI-SEMBILAN-STATE-ELECTIONS/METADATA/2026_NEGERI_SEMBILAN_DUN_RESULTS_METADATA.csv), [PDF](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/blob/main/2026-NEGERI-SEMBILAN-STATE-ELECTIONS/METADATA/2026_NEGERI_SEMBILAN_RESULTS_METADATA.pdf)).
- Melaka: [`2026-MELAKA-STATE-ELECTIONS`](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/tree/main/2026-MELAKA-STATE-ELECTIONS), results file [`2026_MELAKA_DUN_RESULTS.csv`](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/blob/main/2026-MELAKA-STATE-ELECTIONS/2026_MELAKA_DUN_RESULTS.csv). Its [`METADATA`](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/tree/main/2026-MELAKA-STATE-ELECTIONS/METADATA) folder has only the DUN composition metadata and a Readme; there is no results metadata file, so the Melaka results carry no upstream source list.

The state year selector is based on the source-file coverage for the selected state. A missing year does not mean that no state election occurred; it means a suitable source file has not yet been integrated into this shared explorer. Sabah and Sarawak are loaded through the same shared interface using normalized files in `data/states/history/`. The upstream repository notes that some derived figures may contain discrepancies and can be updated; imports should therefore be independently audited before formal use.

## Gap fill from ElectionData.MY (24 state elections)

The Tindak Malaysia state files stop at 1999 and resume in 2013, and omit Melaka 2021. A coverage audit against the ElectionData.MY MECo candidate-level tables (CC0, derived from Election Commission returns) found exactly 24 state elections missing from the Atlas, and no others:

- the **2004** (21 March) and **2008** (8 March) state elections of all 11 Peninsular states (445 seats each year);
- the **Melaka 2021** state election (20 November 2021, 28 seats);
- the **Sarawak 1974** state election (24 August 1974, 48 seats).

Sabah, Singapore and every other Sarawak year already matched MECo's list. For every pre-existing election the seat and candidate counts match MECo, with one difference: Sabah 2008 N.59 Tanjong Batu has a fourth candidate with zero votes in the existing file that MECo omits (the three other candidates' votes add up to the valid total). It is left as it is in the existing source.

The matching rows of `headline_ballots.csv` and `headline_stats.csv` are kept verbatim in `data/states/source/meco-state-gaps-ballots.csv` and `meco-state-gaps-stats.csv`. `scripts/import_meco_state_gaps.py build` writes one normalised file per state, `data/states/history/meco-<state>.json`. The script stops unless, for every contested seat, candidate votes add up to the valid votes, the recorded majority equals the top-two difference, the winner is the unique top vote-getter, the candidate count equals the recorded count, and ballots issued minus rejected minus unreturned equals the valid votes. All 24 elections pass. Uncontested seats (Johor 2004 two, Perak 2004 one, Selangor 2004 and 2008 one each, Kelantan 2008 one) carry no votes, majority, turnout or valid-vote figures. Turnout is ballots issued divided by electorate. A party with no coalition is its own group (DAP in 2004, independents), and coalitions are as MECo labels them (BA in 2004, PR in 2008, PH and PN in 2021).

These files carry **no parliamentary parent** (MECo does not give one) and are **not independently verified against the SPR gazette**. Maps for 2004 and 2008 use the 2003 Peninsular DUN layer and Melaka 2021 the 2018 layer, selected by the usual rule (latest vintage not after the election year); see `data/boundaries/join-thresholds.json` for the reviewed join results.

## Sabah and Sarawak normalized results

`data/states/history/sabah.json` contains 15 DUN election years from 1967 to 2025, normalized from the earlier Sabah atlas's candidate records (the preserved normalized file is the only copy kept in this repository). Each row preserves the original seat code/name, parent parliamentary seat, winning label, candidate list, votes, turnout and source candidate party/coalition fields.

`data/states/source/1969.csv` contains 48 Sarawak DUN source rows for the first direct state election, with unique source seat codes, names and recorded winners. Polling began in 1969 and was suspended during the emergency, with the remaining contests completed in 1970; the shared selector labels it 1969–1970 and uses the 1968 Sarawak boundary vintage. All 48 seat names match the boundary layer through the documented exact-name fallback (no direct code matches), as recorded in `data/boundaries/join-thresholds.json`.

`data/states/history/sarawak.json` contains the later 10 DUN election years from 1979 to 2021, flattened from the earlier Sarawak atlas's history file. Records are deduplicated per election by original unique constituency code, so the same predecessor result appearing in multiple later-seat histories is counted only once. Older constituencies remain separate source-seat rows; their predecessor links are retained as metadata.

## Coalition and individual-party interpretation

The interface offers two distinct counts. Coalition view groups seats by the coalition prefix in the recorded winner label (or the source's group field for migrated Sabah/Sarawak records). Party view counts seats by the winning candidate's party as normalized at build time (the named party after a coalition separator when the source supplies it, otherwise the recorded winning-party identity). The two views are separate tallies; party counts are not nested under coalitions. Independent labels are normalized to `Independent`. Source labels such as `DIRECT` are shown as `Direct (no party)` rather than treated as a party. This is a presentation-level normalization and does not attempt to harmonize party names across different eras.

## Candidate vote-share calculation

The Federal and State explorers calculate each candidate's vote share as candidate votes divided by the constituency's source-reported total valid votes, multiplied by 100. The seat card shows each candidate's original vote count and calculated percentage, to two decimal places.

A percentage is not calculated when candidate votes are missing, the source-reported valid-vote denominator is missing or zero. The interface shows an em dash rather than estimating a figure. Candidate-vote totals can differ from source-reported valid votes in some imported records; the build audit reports these as warnings, and resulting candidate shares may therefore fail to total 100%. The source values are not adjusted.

## By-elections

Federal and state by-elections (PRK) are not yet imported into the unified explorer. The source catalogues include by-election results from 1957 onwards; integrating these is a planned phase.

## Sabah

Sabah candidate-level DUN election files are migrated from [SRonaldooo/sabah-election-atlas](https://github.com/SRonaldooo/sabah-election-atlas), sourced primarily from Tindak Malaysia. The original map uses ElectionData.MY's 2019 Sabah DUN delimitation.

## Sarawak

Sarawak normalized historical results and predecessor-seat links are migrated from [SRonaldooo/sarawak-election-2026](https://github.com/SRonaldooo/sarawak-election-2026).

**13th Sarawak state election (12 December 2026).** Imported from the [ElectionData.MY](https://electiondata.my/data-catalogue/headline-ballots/) MECo candidate-level tables (CC0), which are derived from Election Commission returns. The two source extracts are kept verbatim in `data/states/source/2026-sarawak-meco-ballots.csv` (every row of `headline_ballots.csv` for this election) and `2026-sarawak-meco-stats.csv` (electorate, ballots issued and rejected per seat from `headline_stats.csv`); `scripts/import_sarawak_2026.py` builds `data/states/history/sarawak-2026.json` from them. It is **not independently verified against the SPR gazette.**

What was checked at import: 82 seats; 29 seats won uncontested on nomination day; 53 contested seats with 139 candidates; candidate votes sum to the source's valid votes in every contested seat (730,944 in total, matching the TVS Sarawak portal's published total); the recorded majority equals the top-two difference; the recorded winner is the top vote-getter; winners are GPS 77, DAP 3, PBM 1 and one independent, as reported by Bernama and Malay Mail. Turnout is calculated as ballots issued divided by electorate. Uncontested seats have **no** votes, majority, turnout or valid-vote figures; they are left empty, not zero. Parent parliamentary seats are copied from the 2021 file only where the constituency code and name are unchanged. The map uses the 2015 Sarawak DUN boundary layer (the latest published); the 82 seats and codes join one-to-one, and the 17 additional seats approved by the Sarawak assembly were not in force for this election. One unreconciled difference: an election-day report quoted 1,392,826 eligible voters and 50.55% turnout for the 53 contested seats, whereas the MECo electorate for those seats is 1,426,632 and the calculated turnout is 51.98%; the earlier figure was an interim figure and the difference has not been resolved.

## Additional source catalogue

[**ElectionData.MY Data Catalogue**](https://electiondata.my/data-catalogue/) lists candidate-level and constituency-level results for federal elections, the 13 states and by-elections from 1955 onwards, plus boundary datasets for multiple delimitation periods.

## Constituency identity, corrections and derived values

- **Source code vs internal id.** Each row has an `id` (used in URLs and selection) and a `code` (the constituency code *as the source gives it*). Where the source has a unique code the id is that code. Where a source row has no code (124 rows in the 1954/55 state tables) `code` is empty, the interface shows "no code", and the id is `row-<n>` from the row's 1-based position within that election's rows for the state. Nothing is presented as an official code unless the source supplied it. Older share links of the form `Seat N` are migrated to `row-N`.
- **Winner attribution.** The winning candidate is identified by the source's party/coalition label, matched against candidate labels in three tiers (exact source label, party part of `GROUP - PARTY`, group). If the label fits more than one candidate (typically several independents) no candidate is marked as the winner and the seat is flagged `winner_candidate_unresolved`. The build never uses vote totals to pick a winner. Where only Independents are confused with each other, a documented `resolve_winner` overlay in `data/source-corrections.json` may name one, and only if that candidate is the sole top vote-getter and the lead equals the majority the source records; the seat card shows the note.
- **Unopposed seats in migrated history.** The migrated Sarawak history gives a seat won on nomination day one candidate with no vote count and does not mark it as unopposed; two such rows (2006 N.37 Daro and N.50 Dalat) also carry 0 for turnout and valid votes. `scripts/build_data.py` (`mark_unopposed_history_rows`) sets `uncontested: true` on every migrated row with exactly one candidate and no votes, and empties those two placeholder zeros so they do not show as 0.0% turnout. That Daro and Dalat were unopposed in 2006 is confirmed by Malaysiakini and Wikipedia; the other marked rows follow from the same structure and have not been checked one by one. The preserved source file is unchanged.
- **Malformed numbers.** Empty cells and documented "unavailable" markers become `null`. Any other unparseable numeric text becomes `null` **and** raises a `malformed_numeric_value` flag; it is never silently read as zero.
- **Original, derived and corrected values.** Original values are as the source gives them. Derived values (vote share, a margin or valid-vote total calculated from candidate votes, as for Singapore 1963) are labelled as calculated. Corrected values come only from `data/source-corrections.json` overlays, each with evidence, and are marked on the seat card.
- **Baseline.** `data/known-warnings.json` pins the accepted warnings by count and by a value-sensitive fingerprint; the build fails on any new or changed warning. Changing it requires a documented `revisions[]` entry. The accepted list is in [known-discrepancies.md](known-discrepancies.md).

## Data quality statement

Importing a source file is not the same as independently validating it. Coverage, turnout, candidate counts, party labels and winning majorities should be cross-checked against primary Election Commission publications or corroborated high-quality sources before a dataset is marked verified. Original party and coalition labels are retained where possible; political alignments should not be treated as constant across decades.


## Non-destructive source corrections

The Atlas preserves the imported CSV and migrated JSON source files exactly as received. A small number of later corrections are maintained in `data/source-corrections.json` and applied by `scripts/build_data.py` before the audit. Each entry has a stable ID, exact row/candidate selectors, expected old values, source references and an evidence level. The build fails closed if an expected value changes or a correction no longer uniquely matches. Corrected seat profiles expose the correction note and source links.

Current overlays:

- **Perak 1982, Gopeng/Guntong:** move the 731-vote Jaganathan a/l Narianasamy Independent candidacy from Gopeng to Guntong. This is supported by a seat-by-seat secondary archive cross-check and arithmetic reconciliation, but has not yet been independently verified against the original SPR gazette.
- **Sarawak 2021, N.72 Lambir:** correct the majority from 5,562 to 5,790 under the official P.U. (B) 1/2022 corrigendum. The candidate totals in the preserved source already reflect the corrigendum.


## Singapore: historical Malaysian jurisdiction

Singapore was a state of Malaysia from **16 September 1963 until 9 August 1965**. The National Archives of Singapore describes its admission to the Federation on 16 September 1963, while the Republic of Singapore Independence Act 1965 took effect on 9 August 1965 ([National Archives of Singapore](https://corporate.nas.gov.sg/discover-archives/media/lawoftheland/); [Singapore Statutes Online](https://sso.agc.gov.sg/Act/RSIA1965)). Singapore's Elections Department states that the **21 September 1963 Legislative Assembly election was the only Legislative Assembly election held while Singapore was part of the Federation of Malaysia** ([ELD election milestones](https://www.eld.gov.sg/70th_milestones.html)).

The Atlas includes the candidate results published by the Elections Department for all 51 constituencies. The official page provides candidate names, party labels, vote totals, candidate vote percentages and the number of electors for each constituency ([ELD — 1963 Legislative Assembly General Election Results](https://www.eld.gov.sg/elections_past_parliamentary1963.html)). The transcription contains 210 candidate entries. Party labels are retained as the abbreviations published by ELD; the Atlas does not infer coalition groupings.

**Derived fields and limitations:**

- The ELD page does not provide a constituency-level valid-vote total in the displayed table. The Atlas calculates valid votes as the sum of the listed candidate vote totals.
- The Atlas calculates the winning margin as the highest candidate vote total minus the second-highest candidate vote total. This is explicitly a calculated field, not a transcribed ELD majority figure. Winner and candidate vote shares in the Atlas are recalculated and rounded to two decimal places; ELD's displayed percentages may differ by 0.01 percentage points because of its own percentage formatting.
- The page lists electors but does not provide turnout percentages in this results table. Turnout is left unavailable; it is not estimated from candidate votes.
- Constituency identifiers such as `SG-1963-001` are stable Atlas-assigned IDs. They are not presented as official historical constituency codes.
- The 1963 election produced 37 PAP, 13 Barisan Sosialis (BS) and 1 United People's Party (UPP) constituency wins, based on the transcribed candidate vote totals.

This import is a historical state-assembly election record. It does not extend the Atlas's Malaysian election scope to Singapore's post-independence elections. The official ELD milestone is the basis for limiting Singapore Legislative Assembly coverage during the Federation period to the 1963 election. As with other source imports, the transcription is not a substitute for independent verification against the original gazetted return.
