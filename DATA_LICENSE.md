# Data licensing and attribution

The repository contains application code, original or migrated election source data, and generated browser assets. These components do not automatically share one licence.

## Application code

The top-level LICENSE file (MIT, copyright QuickStickk) applies to the Atlas application code. It should not be interpreted as relicensing third-party election datasets or map sources.

## Historical boundary maps

The boundary layers are sourced from the ElectionData.MY data catalogue. The catalogue identifies the relevant electoral map datasets as **CC0 / public domain**. The build process downloads TopoJSON versions, records their source URLs and SHA-256 hashes, and serves generated snapshots from the Atlas Pages site.

See the ElectionData.MY data catalogue, the boundary methodology, data/boundaries/catalogue.json and data/boundaries/source-lock.json.

### Singapore layers (not CC0)

`data/boundaries/local/singapore-1963-source.svg` is [Map of the results of the 1963 Singaporean general election](https://commons.wikimedia.org/wiki/File:Map_of_the_results_of_the_1963_Singaporean_general_election.svg) by FelipeRev, Wikimedia Commons, licensed [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) (checked on the file page on 2026-12-22). `singapore_1963_dun.topojson` in the same folder is adapted from it and is licensed CC BY-SA 4.0 too. The changes are listed in [the boundary methodology](methodology/map-boundaries.md#singapore-estimated-borders). Keep the credit, the licence link and the note of changes when reusing either file.

The outline used to scale it, and shown on the 1964 federal map (`singapore-outline.json`, `singapore_1964_parlimen.topojson`), comes from [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/), public domain.

## Election results and candidate data

Federal and Peninsular state source tables are attributed to Tindak Malaysia — Historical Election Results. Sabah and Sarawak research material was migrated from the earlier Atlas repositories identified in the data-source register.

The Atlas preserves attribution and source provenance, but this repository does not assert that all imported datasets are relicensed under MIT or CC0. Users must consult the original publisher and applicable licence or reuse terms before redistributing a source dataset or using it in a product. Where a source does not clearly state its reuse terms, treat the terms as unresolved and seek clarification from the publisher rather than assuming unrestricted reuse.

## Source inventory

Every result dataset in the repository, by origin. "Status" is what the repository can show; it is not legal advice, and none of these terms have been confirmed with the publishers. The Singapore Elections Department table is the one dataset whose published reuse terms are unknown; the earlier Sabah and Sarawak atlas repositories are a separate gap (their licences have not been looked up, but they mainly pass on Tindak-derived data).

| Dataset | Files | Publisher / origin | Stated terms | Status |
|---|---|---|---|---|
| Federal 1955-2022 and Peninsular state 1954-2023, 2026 (Johor, Melaka, Negeri Sembilan) | `data/federal/source/`, `data/states/source/*.csv` (except the rows below) | Tindak Malaysia, HISTORICAL-ELECTION-RESULTS | Set per upstream folder: see [Tindak Malaysia licences by upstream folder](#tindak-malaysia-licences-by-upstream-folder) | Licences identified (checked 2026-12-20). Source citation is by link to each folder's metadata: see [Source citations by upstream folder](#source-citations-by-upstream-folder); not copied here |
| 2004 and 2008 Peninsular state, Melaka 2021, Sarawak 1974 | `meco-state-gaps-*.csv`, `data/states/history/meco-*.json` | ElectionData.MY, MECo candidate-level tables | Described by this project as CC0 | Not independently confirmed here; record the dataset page that states CC0 |
| Sarawak 2026 | `2026-sarawak-meco-*.csv`, `data/states/history/sarawak-2026.json` | ElectionData.MY, MECo candidate-level tables | Described by this project as CC0 | As above |
| Sabah 1967-2025 | `data/states/history/sabah.json` | Migrated from SRonaldooo/sabah-election-atlas, itself sourced mainly from Tindak Malaysia | Derived from Tindak Malaysia data (CC BY 4.0 as above); the earlier atlas repository's own licence is not recorded here | Inherited attribution applies; repository licence **unchecked** |
| Sarawak 1979-2021 | `data/states/history/sarawak.json` | Migrated from SRonaldooo/sarawak-election-2026 | Derived from Tindak Malaysia data (CC BY 4.0 as above); the earlier atlas repository's own licence is not recorded here | Inherited attribution applies; repository licence **unchecked** |
| Sarawak 1969 | `data/states/source/1969.csv` | Tindak Malaysia file set | As the first row | Licence identified, as the first row |
| Singapore 1963 | `data/states/source/singapore-1963.csv` | Transcribed from the Singapore Elections Department results page | Reuse terms not established | **Unresolved** |
| Boundary layers | `data/boundaries/` (fetched at build time) | ElectionData.MY | Described as CC0 | Not independently confirmed here |
| Singapore 1963 estimated borders | `data/boundaries/local/` | FelipeRev, Wikimedia Commons | CC BY-SA 4.0 | Stated on the file page (checked 2026-12-22) |
| 1964 unelected MPs | `data/federal/unelected-1964.json` | [Wikipedia member list](https://en.wikipedia.org/wiki/Members_of_the_Dewan_Rakyat,_2nd_Malaysian_Parliament) | CC BY-SA 4.0 | Names, parties and dates only; not checked against Hansard or a gazette |

## Tindak Malaysia licences by upstream folder

The upstream repository ([TindakMalaysia/HISTORICAL-ELECTION-RESULTS](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS)) has a root [`General_Licence`](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/blob/main/General_Licence): Creative Commons Attribution 4.0 wherever a folder has no licence file of its own, with compulsory attribution to Tindak Malaysia and to every data source named in the metadata of each dataset used. Four folders have their own `Licence` file. Checked against the repository tree and files on 2026-12-20:

| Upstream folder | Licence file | Used here for |
|---|---|---|
| `1955-ELECTION-RESULTS` | Public Domain Mark 1.0 | Federal 1955; Johor and Terengganu 1954 and the 1955 state tables |
| `2013-ELECTION-RESULTS` | MIT, copyright 2023 TindakMalaysia Network Services PLT (the notice is reproduced below); also asks for "Mandatory Citations as per the Metadata Sources" | Federal 2013 and the 2013 state results |
| `2023-PRN6-STATE-ELECTIONS` | CC BY 4.0, "Compulsory Citation of all Sources listed in Metadata" | The 2023 state results |
| `1971-SABAH-STATE-ELECTIONS` | CC BY 4.0, same citation wording | Sabah 1971, through `data/states/history/sabah.json` |
| every other folder used here | none, so the `General_Licence` CC BY 4.0 applies | Federal 1959-1999, 2004, 2008, 2018, 2022; state 1959-1999, 2018, 2022, Kelantan 1978, Johor 2022, Johor, Melaka and Negeri Sembilan 2026; Sarawak 1969 |

Which upstream folder a file came from is inferred from its election year and file name; the repository does not record it per file. The Sabah and Sarawak files migrated from the earlier atlases (`sabah.json`, `sarawak.json`) are likely Tindak-derived for the same years, but the earlier repositories do not record which; their own licences are unchecked.

### Source citations by upstream folder

Tindak's licences ask for citation of the sources listed in each dataset's metadata. This project credits those sources by link, which CC BY 4.0 section 3(a)(2) allows, rather than copying them. The metadata folder to follow for each upstream folder:

| Upstream folder | Used here for | Metadata (sources of the results) | Citation required by |
|---|---|---|---|
| `1955-ELECTION-RESULTS` | Federal 1955; 1954-55 state tables | [`METADATA_NEW`](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/tree/main/1955-ELECTION-RESULTS/METADATA_NEW) | Public domain; no citation required, given as a courtesy |
| `2013-ELECTION-RESULTS` | Federal 2013; 2013 state results | [`METADATA`](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/tree/main/2013-ELECTION-RESULTS/METADATA) | Its `Licence` ("Mandatory Citations as per the Metadata Sources") |
| `2023-PRN6-STATE-ELECTIONS` | 2023 state results | [`METADATA`](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/tree/main/2023-PRN6-STATE-ELECTIONS/METADATA) | Its `Licence` ("Compulsory Citation of all Sources listed in Metadata") |
| `1971-SABAH-STATE-ELECTIONS` | Sabah 1971 | [`METADATA`](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/tree/main/1971-SABAH-STATE-ELECTIONS/METADATA) | Its `Licence` (same wording) |
| `2022-ELECTION-RESULTS` | Federal and state 2022 | [`METADATA`](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/tree/main/2022-ELECTION-RESULTS/METADATA) | `General_Licence` |
| [`2026-JOHOR-STATE-ELECTIONS`](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/tree/main/2026-JOHOR-STATE-ELECTIONS) | Johor 2026 (`data/states/source/2026-johor.csv`) | [`METADATA`](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/tree/main/2026-JOHOR-STATE-ELECTIONS/METADATA): results metadata as [CSV](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/blob/main/2026-JOHOR-STATE-ELECTIONS/METADATA/JOHOR_2026_ELECTION_RESULTS_METADATA.csv) and [PDF](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/blob/main/2026-JOHOR-STATE-ELECTIONS/METADATA/JOHOR_2026_ELECTION_RESULTS_METADATA.pdf), plus [other sources](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/blob/main/2026-JOHOR-STATE-ELECTIONS/METADATA/2026_JOHOR_DUN_Other_Sources.csv) | `General_Licence` (no `Licence` file in the folder) |
| [`2026-NEGERI-SEMBILAN-STATE-ELECTIONS`](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/tree/main/2026-NEGERI-SEMBILAN-STATE-ELECTIONS) | Negeri Sembilan 2026 (`data/states/source/2026-negeri-sembilan.csv`) | [`METADATA`](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/tree/main/2026-NEGERI-SEMBILAN-STATE-ELECTIONS/METADATA): results metadata as [CSV](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/blob/main/2026-NEGERI-SEMBILAN-STATE-ELECTIONS/METADATA/2026_NEGERI_SEMBILAN_DUN_RESULTS_METADATA.csv) and [PDF](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/blob/main/2026-NEGERI-SEMBILAN-STATE-ELECTIONS/METADATA/2026_NEGERI_SEMBILAN_RESULTS_METADATA.pdf) | `General_Licence` (no `Licence` file in the folder) |
| [`2026-MELAKA-STATE-ELECTIONS`](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/tree/main/2026-MELAKA-STATE-ELECTIONS) | Melaka 2026 (`data/states/source/2026-melaka.csv`) | [`METADATA`](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/tree/main/2026-MELAKA-STATE-ELECTIONS/METADATA) holds only the [DUN composition metadata](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/blob/main/2026-MELAKA-STATE-ELECTIONS/METADATA/MELAKA_2026_DUN_COMPOSITION_METADATA.csv) and a Readme. **No results metadata file is present for Melaka**, so the sources of the Melaka results are not listed upstream | `General_Licence` (no `Licence` file in the folder) |
| Other `YYYY-ELECTION-RESULTS` folders (1959, 1964, 1969, 1974, 1978, 1982, 1986, 1990, 1995, 1999, 2004, 2008, 2018) | Federal and state results for those years | Each folder's `METADATA` directory: [1959](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/tree/main/1959-ELECTION-RESULTS/METADATA), [1964](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/tree/main/1964-ELECTION-RESULTS/METADATA), [1969](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/tree/main/1969-ELECTION-RESULTS/METADATA), [1974](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/tree/main/1974-ELECTION-RESULTS/METADATA), [1978](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/tree/main/1978-ELECTION-RESULTS/METADATA), [1982](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/tree/main/1982-ELECTION-RESULTS/METADATA), [1986](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/tree/main/1986-ELECTION-RESULTS/METADATA), [1990](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/tree/main/1990-ELECTION-RESULTS/METADATA), [1995](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/tree/main/1995-ELECTION-RESULTS/METADATA), [1999](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/tree/main/1999-ELECTION-RESULTS/METADATA), [2004](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/tree/main/2004-ELECTION-RESULTS/METADATA), [2008](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/tree/main/2008-ELECTION-RESULTS/METADATA), [2018](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/tree/main/2018-ELECTION-RESULTS/METADATA) | `General_Licence` |

The metadata directory paths in this table were checked against the upstream directory listings on 2026-12-20 (1955, 2013, 2023 and 1971 by the author; the 1959-2018 folders by an independent reviewer; the 2022 link was already in this file). That the paths exist is verified. The contents of each metadata directory have not all been individually reconciled against the files imported here. The three 2026 folders were checked against the upstream listings on 2026-12-20 and the three imported 2026 CSVs were byte-for-byte identical to the upstream results files that day (line endings aside). For Melaka, the missing results metadata is an upstream gap that this project cannot fill: no source citation is invented for it, and the Melaka 2026 results should be read as published by Tindak Malaysia without a listed source. Asking Tindak Malaysia for that file is the way to close it.

Suggested citation, in the form Tindak Malaysia gives: TindakMalaysia. (2026). GitHub - TindakMalaysia/HISTORICAL-ELECTION-RESULTS: Repository for historical election results of Malaysia at the DUN and federal level. GitHub. https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS

### Notice for the MIT-licensed 2013 material

Applies to the 2013 federal and state source files (`data/federal/source/2013.csv`, `data/states/source/2013.csv`) and the build files derived from them.

> MIT License
>
> Copyright (c) 2023 TindakMalaysia Network Services PLT
>
> Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:
>
> The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

## Generated datasets

Files under data/build/ and data/boundaries/assets/ are generated from the preserved sources and the boundary catalogue. Their generated status does not change the licensing terms of the material they contain.

## Corrections

If you identify missing or inaccurate attribution, open an issue with the source URL, file or dataset name, and the relevant licence text. Please do not remove attribution from a source import.
