# Boundary maps and historical compatibility

## Historical boundary sources

The atlas now selects the digitised constituency boundary vintage that was in force at or before the selected election year. It uses the GeoJSON layers published in the [ElectionData.MY data catalogue](https://electiondata.my/data-catalogue/). The boundary maps are identified as **CC0 / public domain** and expose constituency identifiers such as `code_parlimen` and `code_dun`.

The upstream data lake publishes both GeoJSON and TopoJSON. The build pipeline downloads the TopoJSON variant using this endpoint convention:

```text
https://lake.electiondata.my/maps/delimitations/{region}_{year}_{type}.topojson
```

where `type` is `parlimen` or `dun`. These source maps are marked CC0 by ElectionData.MY. The generated snapshots are content-hash named under `data/boundaries/assets/` and are copied into the Pages artifact. The application decodes TopoJSON locally before passing features to Leaflet.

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

The shared explorer now handles all 13 states and loads the Peninsular, Sabah or Sarawak DUN vintage appropriate to the selected state and election year. The separate Sabah and Sarawak research pages remain available as supplementary deep dives, but no longer replace the common state-results interface.

The boundary vintage schedule is stored in `data/boundaries/catalogue.json` so that the application does not hard-code a single modern map.

## Join and historical-result rules

1. Select the most recent published boundary vintage on or before the election year.
2. Join results using normalized original constituency codes (for example, `N. 1` and `N.01` are treated as the same identifier).
3. The shared explorer joins by normalized original constituency code by default. For the narrowly documented legacy fallback years below, seat names are normalized by converting punctuation and repeated whitespace to spaces while preserving word order. This accepts presentation differences such as `Kangkong-Bukit Raya` versus `KANGKONG BUKIT RAYA`; it is not fuzzy matching, transliteration, synonym matching or a seat-number inference.
4. One documented exception applies to the 1955 Federal Legislative Council election: the source uses legacy `NO. x` constituency identifiers, while the 1954 parliamentary boundary layer uses `P.xxx` codes. For that election only, the app permits an exact, unique constituency-name match. The 52 source seat names match the 52 boundary features one-to-one; ambiguous or unmatched names remain neutral.
5. For the Peninsular state elections in 1959, 1964 and 1969, and the Sabah DUN elections in 1967 and 1971, source DUN codes do not directly correspond to the selected boundary layer's codes. For these specific years only, the app permits an exact, unique DUN-seat-name match within the same state. The match is accepted only when the boundary seat name is unique in that state's layer and the result name is unique in that state's selected results. No seat-number or fuzzy-name inference is used.
6. Colour only a polygon that has a direct code match or one of the documented exact-name matches above. Unmatched polygons remain neutral.
7. Do not add or prorate votes across predecessor constituencies to fabricate totals for later boundaries.
8. Retain predecessor-seat analysis in the detail panel. It explains how a modern seat relates to older seats, but is not a substitute for an election-year map.

### Audited legacy DUN-name joins

A comparison of the Tindak Malaysia source CSVs with the MECo 1958 Peninsular DUN boundary layer found unique exact seat-name matches for 277 of 282 seats in 1959, 276 of 282 in 1964, and 276 of 282 in the Peninsular portion of 1969. The shared explorer now uses this strict fallback only for those three election years. Seats with spelling or historical naming differences remain neutral until individually researched.

The 1969 source file also contains the first direct Sarawak DUN election's 48 source rows. Polling was staggered across 1969–1970; the shared state selector now exposes it as a single 1969–1970 dataset and uses the 1968 Sarawak DUN layer. Forty-six seat names match uniquely; the two unmatched names remain neutral and unlinked. Sabah's 1967 and 1971 source codes also require a name-based join to the 1966 DUN boundary. The build audit verifies these joins are exact and unique in both the boundary layer and selected election rows before the map is coloured.

### Earliest DUN proxy

The catalogue's earliest Peninsular DUN layer is 1958, while selected state contests in the source data date to 1954/1955. For those earlier contests, the atlas shows the 1958 layer as a **neutral approximate geography reference only**. It does not colour those polygons using 1954/1955 winners or imply that the 1958 delimitation was already in force.

### Coverage limitations

The listed vintages are digitised map layers, not proof that every feature can be joined to every results file. Historical codes, names and delimitation schedules vary. The map note reports how many polygons are directly joined; unmatched features are left neutral, and the original results remain available in the table.

## Boundary asset build and audit

`scripts/build_boundaries.py` fetches every historical vintage listed in `data/boundaries/catalogue.json` as TopoJSON. It validates the topology structure, geometry types, arc references, required constituency identifiers and uniqueness constraints. It then checks the map joins used by the frontend for every imported federal and DUN election: normalized original codes are preferred, with only the documented 1955 federal and 1959/1964/1969 state exact-name fallbacks. Pre-1958 state proxy maps are intentionally not treated as election-result joins.

The script verifies each downloaded file against the reviewed SHA-256 and feature-count entries in `data/boundaries/source-lock.json`; a new, missing or changed source asset fails the build. Use `python scripts/build_boundaries.py --update-lock` only as an intentional maintenance operation after inspecting the upstream changes. The script writes content-hash named files into `data/boundaries/assets/`, plus `assets-manifest.json` and `build-report.json`. These generated files are git-ignored, rebuilt locally with the script, and included in the deploy artifact. Consequently the browser loads geometry from the same GitHub Pages origin as the application; an upstream outage affects the next build, not visitors using an already deployed version. If the upstream source changes or is unavailable during a build, CI fails and the previous Pages deployment remains in place. The report records each source URL, SHA-256 digest, byte size, feature count, code coverage, every unmatched source seat and election-level join statistics.

## Runtime dependencies

- Leaflet 1.9.4 (BSD-2-Clause) is vendored in `app/vendor/leaflet/`; no third-party script is loaded at runtime. Map tiles come from OpenStreetMap.
- Base-map tiles are served by OpenStreetMap's standard tile service and are attributed in the map.
- ElectionData.MY is a build-time source for CC0 TopoJSON boundary snapshots, not a browser runtime dependency.
- Election result rows are precompiled into a consistent JSON schema by `scripts/build_data.py` before deployment.

## Academic citation

The ElectionData.MY catalogue recommends citing the boundary digitisation and validation work as:

Thevananthan, T., & Chacko, D. P. (2025). *The Malaysian Election Corpus (MECo): Electoral Maps and Cartograms from 1954 to 2025*. arXiv preprint arXiv:2512.24211.


## Singapore historical map coverage

The 1963 Singapore election is available in the results table, but **verified 1963 electoral-division polygons have not yet been integrated**. The Singapore entry is explicitly excluded from the boundary join audit through `boundaryStatus: not_digitised`. Its map panel displays a contemporary geographic basemap only, with a prominent notice that no 1963 electoral divisions are drawn.

A georeferenced 1963 topographical map is not an electoral-boundary dataset. Similarly, today's Singapore electoral divisions cannot be used as proxies for 1963 seats: electoral boundaries and constituency names have changed. Neither is used to colour or join historical results. A future 1963 constituency layer must be sourced from an authoritative historical delimitation or Gazette plan, digitised and independently checked before it is enabled. Until that work is complete, every Singapore constituency remains accessible through the original-name results table without a polygon join.
