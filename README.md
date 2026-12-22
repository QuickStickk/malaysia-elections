# Malaysia Election Atlas

Browse Malaysian federal and state election results from 1955 onward: a seat map, a coalition builder, a searchable seat list with candidate-level results, comparisons between elections, and seat-count history.

Same data as the earlier Atlas, with a new interface:

- **Seats won** bars with a majority line. Select bars (or drag one onto another) to see what a coalition would hold and where its seats are.
- **Map** drawn as SVG from historical boundary files, with pan and zoom. For federal elections Peninsular Malaysia is moved closer to Borneo (switchable). Where no boundary exists, or none can be joined honestly, it falls back to a **seat grid**: one numbered tile per seat.
- **Compare with** any other election: seat change per coalition and the seats won by a different party. Where a coalition was renamed (BN to GPS in Sarawak, Alliance to BN), a switch counts the old name under the new one and says why.
- **Seat card**: winner, majority, turnout, every candidate's votes and share, and any source-data flags.
- **Over time**: stacked seat counts for every election in the dataset.
- Everything is in the URL, so any view can be shared.

## Run locally

```bash
python3 -m http.server 8000      # then open http://localhost:8000
```

The compiled results in `data/build/` are committed, so the site works straight away with the **seat grid**. The boundary maps are CC0 files fetched from ElectionData.MY (Singapore's estimated borders are committed, under CC BY-SA 4.0; see [DATA_LICENSE.md](DATA_LICENSE.md)). Get them with:

```bash
python3 scripts/build_boundaries.py     # needs internet; writes data/boundaries/assets/ (git-ignored)
```

## Data pipeline

| Step | Command | Output |
|---|---|---|
| Compile results | `python3 scripts/build_data.py` | `data/build/federal/*.json`, `data/build/states/<state>/*.json`, `validation-report.json` |
| Catalogue for the pickers | `python3 scripts/build_index.py` | `data/build/index.json` |
| Boundaries | `python3 scripts/build_boundaries.py` | `data/boundaries/assets/*.topojson` (git-ignored); audits geometry and per-election joins against `data/boundaries/join-thresholds.json` |
| Stage for Pages | `python3 scripts/assemble_site.py` | `_site/` (docs rendered to HTML) |

Source CSVs and migrated JSON live under `data/federal/source`, `data/states/source` and `data/states/history`. Field documentation: [methodology/data-schema.md](methodology/data-schema.md). Provenance: [methodology/data-sources.md](methodology/data-sources.md). Join rules between results and map shapes: [methodology/map-boundaries.md](methodology/map-boundaries.md).

To add an election: add its source file, register it in `data/federal/elections.json` or `data/states/manifest.json`, then run the first two commands and commit `data/build/`. CI fails if the committed output does not match the sources.

## Tests

```bash
python3 -B -m unittest discover -s scripts -p "test_*.py"    # data pipeline
node --test test/*.test.mjs                                   # joins, tallies, comparison, TopoJSON
python3 test/make_fixture_boundaries.py                       # SYNTHETIC shapes for offline UI work only
pip install -r requirements-dev.txt && python3 test/smoke.py _site   # headless-browser check (needs playwright and a Chromium)
```

## Honest limits

- Results are **source imports, not audited official returns**. Seats the build flags show a visible warning on the seat card; nothing is silently corrected.
- Boundaries changed between elections. Results are only drawn on a boundary layer in force at the time, by code, or by a documented exact-name rule for a few early years. Everything else stays grey, and the seat is still in the list.
- "Won by a different party" compares seats whose name appears once in both elections; coalition renames do not count. A seat held by a party that changed its name will show as changed. This is a guide, not a count.
- The 2004 and 2008 Peninsular state elections, Melaka 2021 and Sarawak 1974 come from the same MECo tables and are likewise not checked against the SPR gazette; they have no parliamentary-parent link. See `methodology/data-sources.md`.
- By-elections are not included. The 13th Sarawak state election (12 December 2026) is included from the ElectionData.MY MECo tables (CC0), reconciled to published totals but not checked against the SPR gazette; see `methodology/data-sources.md`.
- Licensing of the source results is unresolved for some datasets; read [DATA_LICENSE.md](DATA_LICENSE.md) before reusing them.
