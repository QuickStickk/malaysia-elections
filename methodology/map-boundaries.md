# Boundary maps and historical compatibility

## Historical boundary sources

The atlas now selects the digitised constituency boundary vintage that was in force at or before the selected election year. It uses the GeoJSON layers published in the [ElectionData.MY data catalogue](https://electiondata.my/data-catalogue/). The boundary maps are identified as **CC0 / public domain** and expose constituency identifiers such as `code_parlimen` and `code_dun`.

The upstream data lake publishes both GeoJSON and TopoJSON. The build pipeline downloads the TopoJSON variant using this endpoint convention:

```text
https://lake.electiondata.my/maps/delimitations/{region}_{year}_{type}.topojson
```

where `type` is `parlimen` or `dun`. These source maps are marked CC0 by ElectionData.MY. The generated snapshots are content-hash named under `data/boundaries/assets/` and are copied into the Pages artifact. The application decodes TopoJSON locally (`js/topojson.js`) and draws it as SVG; there is no mapping library and no tile server.

### Parliamentary boundaries

| Region | Digitised vintages |
|---|---|
| Peninsular Malaysia | 1954, 1958, 1974, 1984, 1994, 2003, 2018 |
| Sabah | 1966, 1974, 1984, 1994, 2003, 2019 |
| Sarawak | 1968, 1977, 1987, 1996, 2005, 2015 |

The Federal map combines the relevant regional layers for the selected general-election year. For example, GE14 (2018) uses Peninsular 2018, Sabah 2003 and Sarawak 2015; GE15 (2022) uses Peninsular 2018, Sabah 2019 and Sarawak 2015.

### State DUN boundaries

| Region | Digitised vintages |
|---|---|
| Peninsular Malaysia | 1958, 1974, 1984, 1994, 2003, 2018 |
| Sabah | 1966, 1974, 1984, 1994, 2003, 2019 |
| Sarawak | 1968, 1977, 1987, 1996, 2005, 2015 |

The shared explorer handles all 13 states and loads the Peninsular, Sabah or Sarawak DUN vintage appropriate to the selected state and election year.

The boundary vintage schedule is stored in `data/boundaries/catalogue.json` so that the application does not hard-code a single modern map.

## Regions and the Federal Territories

Parliamentary results are joined per region. Kuala Lumpur and Putrajaya (written `WILAYAH PERSEKUTUAN <name>` in the sources) are audited with Peninsular Malaysia, and Labuan with Sabah. Earlier versions of the audit skipped these 118 federal rows. Kuala Lumpur and Putrajaya join cleanly. **Labuan's shape is not in the Sabah layers: upstream ships it in the Peninsular parliamentary files from 1984 on.** The browser and the audit both take it from there, join it only to Labuan's own row by seat code, and lay it out with Borneo. It matches in all nine elections it appears in.

## Join and historical-result rules

1. Select the most recent published boundary vintage on or before the election year.
2. Join results using normalized original constituency codes (for example, `N. 1` and `N.01` are treated as the same identifier).
3. The shared explorer joins by normalized original constituency code by default. For the narrowly documented legacy fallback years below, seat names are normalized by converting punctuation and repeated whitespace to spaces while preserving word order. This accepts presentation differences such as `Kangkong-Bukit Raya` versus `KANGKONG BUKIT RAYA`; it is not fuzzy matching, transliteration, synonym matching or a seat-number inference.
4. One documented exception applies to the 1955 Federal Legislative Council election: the source uses legacy `NO. x` constituency identifiers, while the 1954 parliamentary boundary layer uses `P.xxx` codes. For that election only, the app permits an exact, unique constituency-name match. The 52 source seat names match the 52 boundary features one-to-one; ambiguous or unmatched names remain neutral.
5. For the Peninsular state elections in 1959, 1964 and 1969, and the Sabah DUN elections in 1967 and 1971, source DUN codes do not directly correspond to the selected boundary layer's codes. For these specific years only, the app permits an exact, unique DUN-seat-name match within the same state. The match is accepted only when the boundary seat name is unique in that state's layer and the result name is unique in that state's selected results. No seat-number or fuzzy-name inference is used.
6. Colour only a polygon that has a direct code match or one of the documented exact-name matches above. Unmatched polygons are hatched, not coloured.
7. Do not add or prorate votes across predecessor constituencies to fabricate totals for later boundaries.
8. Successor links (for example BN to GPS in Sarawak) are used only to relabel coalitions when two elections are compared. The app does not show predecessor-seat lineage for individual constituencies.

### Audited legacy DUN-name joins

The current build audit (see `data/boundaries/join-thresholds.json`) finds unique exact seat-name matches for 281 of 282 Peninsular seats in 1959 and 282 of 282 in each of 1964 and 1969; the one unmatched seat is Perlis 1959 `NO. 4`, which stays neutral until individually researched. The shared explorer uses this strict fallback only for those three election years, plus the Sarawak 1969 and Sabah 1967/1971 cases below.

The 1969 source file also contains the first direct Sarawak DUN election's 48 source rows. Polling was staggered across 1969–1970; the shared state selector now exposes it as a single 1969–1970 dataset and uses the 1968 Sarawak DUN layer. All 48 seat names match uniquely in the current audit. Sabah's 1967 and 1971 source codes also require a name-based join to the 1966 DUN boundary (32 of 32 in each). The build audit verifies these joins are exact and unique in both the boundary layer and selected election rows before the map is coloured.

### Earliest DUN proxy

The catalogue's earliest Peninsular DUN layer is 1958, while selected state contests in the source data date to 1954/1955. For those earlier contests, the atlas shows the 1958 layer as a **neutral approximate geography reference only**. It does not colour those polygons using 1954/1955 winners or imply that the 1958 delimitation was already in force.

### Coverage limitations

The listed vintages are digitised map layers, not proof that every feature can be joined to every results file. Historical codes, names and delimitation schedules vary. The map note reports how many polygons are directly joined; unmatched features are left neutral, and the original results remain available in the table.

### Catalogue exceptions

Seat numbers in the results do not always agree with the numbers in the digitised layer, even when every number exists on both sides. Joining by number then colours the wrong seat. These elections are listed in `data/boundaries/catalogue.json`, which the browser and the build audit both read:

| Election | Problem | Rule |
|---|---|---|
| Federal 1959, Peninsular | Results and the 1958 layer number all 104 seats differently | `joinByName` |
| Federal 1974, 1986, 1995, 2004, Sarawak | The layer for that year numbers the seats differently | `joinByName` |
| Sabah state 1994 | Fought on the 1984 seats; the 1994 layer does not apply until later | `vintageFor` |
| Sarawak state 1987 | Fought on the 1977 seats | `vintageFor` |
| Selangor state 1982 | N.17 Kajang and N.18 Semenyih are numbered the other way round in the layer | `swapCodes` |

`joinByName` uses unique exact seat names only and ignores seat numbers. Each of these was confirmed by every seat name matching exactly one shape.

The build fails if a seat number joins a result to a shape with a clearly different name. Spelling variants such as "Kemasik" and "Kemasek" are allowed.

The join audit makes the real gaps visible. As of the last review (239 election/vintage checks, 9,977 result rows, 9,976 matched, 1 unmatched), the only unmatched seat is Perlis 1959 `NO. 4`. It is pinned in `data/boundaries/join-thresholds.json` so the gaps cannot grow unnoticed.

## Boundary asset build and audit

`scripts/build_boundaries.py` fetches every historical vintage listed in `data/boundaries/catalogue.json` as TopoJSON. It validates the topology structure, arc references, required constituency identifiers and uniqueness constraints. Constituency layers may contain **only Polygon or MultiPolygon** geometry (the renderer draws nothing else); every ring must resolve its arcs, close, have at least four positions and a non-zero extent. Points and lines are rejected. It then checks the map joins used by the frontend for every imported federal and DUN election: normalized original codes are preferred, with only the documented exact-name fallbacks: the 1955 federal election, the 1959, 1964 and 1969 DUN elections, and the Sabah 1967 and 1971 DUN elections; the catalogue exceptions above are applied too. Pre-1958 state proxy maps are intentionally not treated as election-result joins.

### Election-specific join thresholds

A single "at least one match" test would let a join collapse unnoticed, so every election/boundary-vintage combination is pinned in `data/boundaries/join-thresholds.json`: the vintage, the number of result rows, the minimum direct code matches and exact-name matches, and every result seat that has no shape, with a machine-generated category (`no_source_code`, `code_absent_from_boundary_vintage`, `code_shared_by_several_boundary_features`). The build fails when a combination is missing, a floor is breached, the vintage or row count changed without review, or a new seat goes unmatched. Improvements pass. Proxy layers are never counted as matches. The per-election table is printed on every run. The file is regenerated only with `--update-join-thresholds`, and its diff must be reviewed and explained like the warning baseline; the listed exceptions are observed gaps, not a claim that those seats are correctly unmatched.

### Source lock

The script verifies each downloaded file against the reviewed SHA-256 and feature-count entries in `data/boundaries/source-lock.json`; a new, missing or changed source asset fails the build. Use `python scripts/build_boundaries.py --update-lock` only as an intentional maintenance operation after inspecting the upstream changes. The script writes content-hash named files into `data/boundaries/assets/`, plus `assets-manifest.json` and `build-report.json`. These generated files are git-ignored, rebuilt locally with the script, and included in the deploy artifact. Consequently the browser loads geometry from the same GitHub Pages origin as the application; an upstream outage affects the next build, not visitors using an already deployed version. If the upstream source changes or is unavailable during a build, CI fails and the previous Pages deployment remains in place. The report records each source URL, SHA-256 digest, byte size, feature count, code coverage, every unmatched source seat and election-level join statistics.

## Runtime dependencies

- There are none: the site loads no third-party script, font, tile or CDN resource. Maps are drawn by a small SVG renderer in `js/map.js` from the locally decoded boundary files.
- ElectionData.MY is a build-time source for CC0 TopoJSON boundary snapshots, not a browser runtime dependency.
- Election result rows are precompiled into a consistent JSON schema by `scripts/build_data.py` before deployment.

## Academic citation

The ElectionData.MY catalogue recommends citing the boundary digitisation and validation work as:

Thevananthan, T., & Chacko, D. P. (2025). *The Malaysian Election Corpus (MECo): Electoral Maps and Cartograms from 1954 to 2025*. arXiv preprint arXiv:2512.24211.


## Singapore: estimated borders

No authoritative geodata for the 1963 electoral divisions was found, so the Atlas draws **estimates**, and labels them as such under the map.

- **1963 state election (51 seats).** Shapes are traced from [Map of the results of the 1963 Singaporean general election](https://commons.wikimedia.org/wiki/File:Map_of_the_results_of_the_1963_Singaporean_general_election.svg) by FelipeRev on Wikimedia Commons, licensed [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The drawing is not georeferenced, and its accuracy has not been checked against a Gazette or survey plan.
- **1964 federal election.** A plain Singapore outline (Natural Earth, public domain) is shown for context. Singapore was part of Malaysia but did not vote in April 1964, so the shape carries no result. No other federal election shows it.

`scripts/build_singapore_map.py` regenerates both layers in `data/boundaries/local/` from committed sources. It changes the drawing in these ways: paths are flattened to polygons; the main island is stretched to the bounding box of the Natural Earth outline; the city-centre seats, drawn in an enlarged inset, are scaled back into the gap left for them; and each seat takes the identifier of the result row with the same name (the drawing's "Chua Chu Kang" is the results' "Choa Chu Kang").

Expect errors of position and shape, especially among the small city seats. Today's electoral divisions are not used. Replace these layers if the 1963 divisions are digitised from an authoritative plan, for example the Survey Department maps held by the National Archives of Singapore.
