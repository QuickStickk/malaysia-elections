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
| Federal 1955-2022 and Peninsular state 1954-2023, 2026 (Johor, Melaka, Negeri Sembilan) | `data/federal/source/`, `data/states/source/*.csv` (except the rows below) | Tindak Malaysia, HISTORICAL-ELECTION-RESULTS | Set per upstream folder: see [Tindak Malaysia licences by upstream folder](#tindak-malaysia-licences-by-upstream-folder) | Licences identified (checked 2026-12-20). Source-by-source citation is by link to each folder's `METADATA`; not copied here |
| 2004 and 2008 Peninsular state, Melaka 2021, Sarawak 1974 | `meco-state-gaps-*.csv`, `data/states/history/meco-*.json` | ElectionData.MY, MECo candidate-level tables | Described by this project as CC0 | Not independently confirmed here; record the dataset page that states CC0 |
| Sarawak 2026 | `2026-sarawak-meco-*.csv`, `data/states/history/sarawak-2026.json` | ElectionData.MY, MECo candidate-level tables | Described by this project as CC0 | As above |
| Sabah 1967-2025 | `data/states/history/sabah.json` | Migrated from SRonaldooo/sabah-election-atlas, itself sourced mainly from Tindak Malaysia | Derived from Tindak Malaysia data (CC BY 4.0 as above); the earlier atlas repository's own licence is not recorded here | Inherited attribution applies; repository licence **unchecked** |
| Sarawak 1979-2021 | `data/states/history/sarawak.json` | Migrated from SRonaldooo/sarawak-election-2026 | Derived from Tindak Malaysia data (CC BY 4.0 as above); the earlier atlas repository's own licence is not recorded here | Inherited attribution applies; repository licence **unchecked** |
| Sarawak 1969 | `data/states/source/1969.csv` | Tindak Malaysia file set | As the first row | Licence identified, as the first row |
| Singapore 1963 | `data/states/source/singapore-1963.csv` | Transcribed from the Singapore Elections Department results page | Reuse terms not established | **Unresolved** |
| Boundary layers | `data/boundaries/` (fetched at build time) | ElectionData.MY | Described as CC0 | Not independently confirmed here |

## Tindak Malaysia licences by upstream folder

The upstream repository ([TindakMalaysia/HISTORICAL-ELECTION-RESULTS](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS)) has a root [`General_Licence`](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/blob/main/General_Licence): Creative Commons Attribution 4.0 wherever a folder has no licence file of its own, with compulsory attribution to Tindak Malaysia and to every data source named in the metadata of each dataset used. Four folders have their own `Licence` file. Checked against the repository tree and files on 2026-12-20:

| Upstream folder | Licence file | Used here for |
|---|---|---|
| `1955-ELECTION-RESULTS` | Public Domain Mark 1.0 | Federal 1955; Johor and Terengganu 1954 and the 1955 state tables |
| `2013-ELECTION-RESULTS` | MIT, copyright 2023 TindakMalaysia Network Services PLT (the notice is reproduced below); also asks for "Mandatory Citations as per the Metadata Sources" | Federal 2013 and the 2013 state results |
| `2023-PRN6-STATE-ELECTIONS` | CC BY 4.0, "Compulsory Citation of all Sources listed in Metadata" | The 2023 state results |
| `1971-SABAH-STATE-ELECTIONS` | CC BY 4.0, same citation wording | Sabah 1971, through `data/states/history/sabah.json` |
| every other folder used here | none, so the `General_Licence` CC BY 4.0 applies | Federal 1959-1999, 2004, 2008, 2018, 2022; state 1959-1999, 2018, 2022, Kelantan 1978, Johor 2022, Johor, Melaka and Negeri Sembilan 2026; Sarawak 1969 |

Which upstream folder a file came from is inferred from its election year and file name; the repository does not record it per file. Each folder holds a `METADATA` folder (`METADATA_NEW` for 1955) listing the sources of its results, candidate ages and other fields, for example [`2022-ELECTION-RESULTS/METADATA`](https://github.com/TindakMalaysia/HISTORICAL-ELECTION-RESULTS/tree/main/2022-ELECTION-RESULTS/METADATA). Those source lists are credited here by link, as CC BY 4.0 section 3(a)(2) allows, and are not reproduced. The Sabah and Sarawak files migrated from the earlier atlases (`sabah.json`, `sarawak.json`) are likely Tindak-derived for the same years, but the earlier repositories do not record which; their own licences are unchecked.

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
