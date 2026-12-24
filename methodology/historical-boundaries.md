# Historical constituency boundaries

Election results belong to the constituency definitions used at that election.

## Rules

1. Preserve the original constituency code and name for every election.
2. Use published redelineation-impact tables or documented lineage to associate predecessor constituencies with successor seats.
3. Show predecessor results as predecessor results. Do not duplicate, combine or prorate old vote totals to fabricate a result for a modern seat.
4. Where predecessor mappings are ambiguous or absent, show the gap explicitly.
5. Compare vote share or swing only when constituency geography and party/candidate definitions are genuinely comparable, or label the method as an estimate.

## Current implementation

- Predecessor-seat relationships exist only as coalition successor links used when comparing two elections (`data/successors.json`). Per-constituency predecessor lineage and delimitation crosswalks are **not** implemented; elections whose seat numbers differ from the map are joined by name instead (see the catalogue exceptions in `map-boundaries.md`).
- Federal and state maps use published historical boundary vintages. The 1955 Federal Legislative Council election uses an exact, unique seat-name join to its 1954 parliamentary boundary layer because its source codes predate the later P.xxx identifiers.
- The 1959, 1964 and 1969 Peninsular DUN elections use exact, unique same-state seat-name joins where their legacy source codes do not match the boundary codes; unmatched names remain neutral.
- The first direct Sarawak state election (1969–1970) is available in the shared selector from the preserved 1969 source CSV; its 1968 DUN boundary vintage is used, and all 48 seats join by exact name.
- Selected 1954/1955 state DUN results remain table-only for electoral colouring: the earliest published Peninsular DUN boundary layer is 1958 and is shown only as a neutral geography reference.
