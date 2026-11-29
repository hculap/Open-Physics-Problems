# Slice: catalog (Workstream B). Branch `slice/catalog`

Build the catalog of open physics problems that have no verifier yet. Every entry stays a draft. Follow `_common.md`. Requirement slice: `catalog`.

## Read
- PRD: "How the list is organized", "Catalog", "Catalog entry", "Curation and rules", "Admitting a problem", and Risks (catalog errors).
- BUILD_BRIEF section 8, human gate 4.
- contracts/schemas/catalog.

## You own
`catalog/*.yaml`, `catalog/README.md`, `tools/dev/catalog_check.py`, `tests/catalog/**`.

## Must hold
- **Entries.** Every entry is `state: draft`, with `added_by: agent` (or the field the schema names), `scientific_status` and `status_checked: <today>`.
- **Sources.** Every `sources` URL was fetched in this session. Keep a list of fetched URLs with their HTTP status in `catalog/README.md`, under "Sources fetched for the draft queue".
- **Content.** Titles and one-paragraph summaries are your own words from the fetched pages. Make no claim the source does not make, and mark "claimed resolution" where a source says so.
- **Size.** 15–30 entries across fields. Fewer and correct is better than many.
- **Scope.** Do not move anything to `published`. That is human gate 4.
- **The check.** `tools/dev/catalog_check.py`:
  - validates every entry against the schema;
  - checks that ids are unique and match file names;
  - checks that sources are well-formed `https` URLs;
  - with `--online`, checks that each source resolves (2xx/3xx).

  Unit tests cover all of it.
