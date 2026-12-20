# Data licensing and attribution

The repository contains application code, original or migrated election source data, and generated browser assets. These components do not automatically share one licence.

## Application code

The top-level LICENSE file (MIT, copyright QuickStickk) applies to the Atlas application code. It should not be interpreted as relicensing third-party election datasets or map sources.

## Historical boundary maps

The boundary layers are sourced from the ElectionData.MY data catalogue. The catalogue identifies the relevant electoral map datasets as **CC0 / public domain**. The build process downloads TopoJSON versions, records their source URLs and SHA-256 hashes, and serves generated snapshots from the Atlas Pages site.

See the ElectionData.MY data catalogue, the boundary methodology, data/boundaries/catalogue.json and data/boundaries/source-lock.json.

## Election results and candidate data

Federal and Peninsular state source tables are attributed to Tindak Malaysia — Historical Election Results. Sabah and Sarawak research material was migrated from the earlier Atlas repositories identified in the data-source register.

The Atlas preserves attribution and source provenance, but this repository does not assert that all imported datasets are relicensed under MIT or CC0. Users must consult the original publisher and applicable licence or reuse terms before redistributing a source dataset or using it in a product. Where a source does not clearly state its reuse terms, treat the terms as unresolved and seek clarification from the publisher rather than assuming unrestricted reuse.

## Source inventory

Every result dataset in the repository, by origin. "Status" is what the repository can show; it is not legal advice, and none of these terms have been confirmed with the publishers. The Singapore Elections Department table is the one dataset whose reuse terms are still unknown.

| Dataset | Files | Publisher / origin | Stated terms | Status |
|---|---|---|---|---|
| Federal 1955-2022 and Peninsular state 1954-2023, 2026 (Johor, Melaka, Negeri Sembilan) | `data/federal/source/`, `data/states/source/*.csv` (except the rows below) | Tindak Malaysia, HISTORICAL-ELECTION-RESULTS | `General_Licence` in the upstream repository: CC BY 4.0 wherever a directory has no licence file of its own; attribution to Tindak Malaysia and to every data source named in each dataset's metadata is compulsory | Licence identified (checked 2026-12-20). Per-directory licence files and the metadata source lists have **not** been checked file by file; attribution to those sources is not yet reproduced here |
| 2004 and 2008 Peninsular state, Melaka 2021, Sarawak 1974 | `meco-state-gaps-*.csv`, `data/states/history/meco-*.json` | ElectionData.MY, MECo candidate-level tables | Described by this project as CC0 | Not independently confirmed here; record the dataset page that states CC0 |
| Sarawak 2026 | `2026-sarawak-meco-*.csv`, `data/states/history/sarawak-2026.json` | ElectionData.MY, MECo candidate-level tables | Described by this project as CC0 | As above |
| Sabah 1967-2025 | `data/states/history/sabah.json` | Migrated from SRonaldooo/sabah-election-atlas, itself sourced mainly from Tindak Malaysia | Derived from Tindak Malaysia data (CC BY 4.0 as above); the earlier atlas repository's own licence is not recorded here | Inherited attribution applies; repository licence **unchecked** |
| Sarawak 1979-2021 | `data/states/history/sarawak.json` | Migrated from SRonaldooo/sarawak-election-2026 | Derived from Tindak Malaysia data (CC BY 4.0 as above); the earlier atlas repository's own licence is not recorded here | Inherited attribution applies; repository licence **unchecked** |
| Sarawak 1969 | `data/states/source/1969.csv` | Tindak Malaysia file set | As the first row | Licence identified, as the first row |
| Singapore 1963 | `data/states/source/singapore-1963.csv` | Transcribed from the Singapore Elections Department results page | Reuse terms not established | **Unresolved** |
| Boundary layers | `data/boundaries/` (fetched at build time) | ElectionData.MY | Described as CC0 | Not independently confirmed here |

## Generated datasets

Files under data/build/ and data/boundaries/assets/ are generated from the preserved sources and the boundary catalogue. Their generated status does not change the licensing terms of the material they contain.

## Corrections

If you identify missing or inaccurate attribution, open an issue with the source URL, file or dataset name, and the relevant licence text. Please do not remove attribution from a source import.
