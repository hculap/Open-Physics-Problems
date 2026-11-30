# Slice: thomson (Workstream B). Branch `slice/thomson`

Build the Thomson family's problem files around the verifier the numeric-judge slice built. Follow `_common.md`. Requirement slice: `numeric-judge` (problem.yaml, baseline and launch-inventory rows only).

## Read
- PRD: "Launch problem set" (Families, Thomson), "problem.yaml", "Baseline", "Admitting a problem", "Comparison policy for records", "Licenses and prizes", and the Open decisions on Thomson sizes and on contacting the sources.
- BUILD_BRIEF section 6, N8, and the human gates 4 and 5 in section 8.
- RULES sections 5.3 and 2.3.
- contracts/schemas/problem and baseline.

## You own
`problems/thomson/problem.yaml`, `statement.md`, `baselines/**`, `starter/**`, `README.md`, and `tools/dev/baselines.py`. Do not edit `verifier.py`, `schema.json` or `tests/`; those belong to numeric-judge.

## Must hold
1. **The family.** `state: draft`. The instances are the 5–10 sizes you propose under the PRD's launch criteria. Each instance has `state: draft` and a short written reason, because confirming the sizes is human gate 4.
2. **Baselines: published.**
   - The published value comes from the source the PRD names, fetched now with WebFetch or the web-fetch agent: URL, retrieval date, decimals as printed, and the uncertainty basis RULES 5.3 dictates, with the matching half_width.
   - Add a quote of the table row.
   - Never type a value from memory. If a value cannot be fetched, leave that size out and say so.
3. **Baselines: reference configuration and recomputed** (RULES 5.3, DECISIONS D-021).
   - Set `reference_config` from the fetched source: the https URL of the configuration file, its sha256, its format, `redistributed: false` and `path: null`. Never commit coordinate files: their reuse terms are open (human gate 5).
   - `tools/dev/baselines.py --recompute` downloads each configuration into a git-ignored cache (`.opp/`), checks the hash and runs the verifier locally. This is a diagnostic only: it prints the enclosure and the spec_id and writes nothing into baselines.
   - `recomputed` stays `null`. It is filled only by copying a `reference` record that the `record` workflow's reference job writes on `records`, and the lead does that in Phase 6. Report the diagnostic enclosures in your summary.
4. **Re-fetch.** `tools/dev/baselines.py --verify` re-fetches every published value and checks it matches. It exits non-zero on any mismatch or fetch failure. This is check N8: mark its test N8, and give it a cached-response mode only for unit tests.
5. **Statement.** `statement.md` gives the PRD's statement of the problem, the scoring, the size limits and the claims a result can make. Every reference is a fetched source.
