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

## Generated datasets

Files under data/build/ and data/boundaries/assets/ are generated from the preserved sources and the boundary catalogue. Their generated status does not change the licensing terms of the material they contain.

## Corrections

If you identify missing or inaccurate attribution, open an issue with the source URL, file or dataset name, and the relevant licence text. Please do not remove attribution from a source import.
