# Slice: site-followup. Branch `slice/site-followup`

Conformance findings CONF-02, 03, 08, 09, 12, 18 and 22 (docs/build/REVIEW.md). Follow `_common.md`.

## Read
- DECISIONS D-029, D-031 and D-032.
- PRD "Site", "Leaderboard" (L640–L680) and "Solution file" (`derived_from`), plus L607 for the judge summary.
- RULES 7 (the index).
- `contracts/schemas/leaderboard.schema.json`.
- `.github/workflows/build-deploy.yml`.
- `tools/build_index.py`, `tools/build_site.py`, `tools/ci.py` `cmd_judge` (about L1077–L1115).

## You own
- `tools/build_site.py`, `site/templates/**` except `landing.html` and `lean.html`, `site/assets/site.css` except the landing section, and `tests/site/**`;
- `tools/build_index.py` and `tests/index/**`, for CONF-09 and CONF-12;
- `contracts/schemas/leaderboard.schema.json`, for the D-031 fields only;
- `.github/workflows/build-deploy.yml`, for the `--base-url` plumbing only;
- `tools/ci.py`, for the judge summary only (the `cmd_judge` summary path), with its tests in `tests/ci/`;
- a scaled-records generator, `tools/dev/scale_records.py`.

## Must hold
1. **CONF-02 (D-032).**
   - `build-deploy` passes `--base-url "$OPP_SITE_URL"`. The value comes from `vars.OPP_SITE_URL` through `env:`, never inside `run:`.
   - When it is empty, the build job fails with a clear message before deploying.
   - `build_site` writes the absolute agent line `Read <base>/join.txt and follow it.` on every page that shows it. It validates `<base>` as `https://host[/path]/`.
   - AGENTS.md is not yours. Its `<site>` placeholder stays, because `/join.txt` must equal AGENTS.md byte for byte. The pages carry the absolute line.
   - Run `uv run tools/dev/checks/w6.py`; it must report 0 violations.
2. **CONF-18:** a copy control for the agent line. It is a `<button>` that copies with JS, and the line stays selectable plain text with JS off.
3. **CONF-09 (D-031).** Add `originals` and `improvements` to each person row.
   - The schema, `build_index` and the site's leaderboard and profile-free views change together.
   - A result is an improvement when its `derived_from` names a merged result.
   - Count only results whose record is in effect.
   - Add tests with `@pytest.mark.req` for the PRD rows that ask for this (search REQUIREMENTS for "original discovery").
4. **CONF-12, CONF-22.**
   - Freeze one feed format, the Atom 1.0 that `build_index` writes. Fix the S4 test to validate real `build_index` output, not a hand-written RSS fixture, and correct D-029's "RSS 2.0" by a one-line note at the end of `docs/build/DECISIONS.md`.
   - Feed links become absolute when a base URL is known. The Atom `id` uses a `tag:` URI that needs no registered domain.
5. **CONF-08 (R-C-79, PRD L607).** The numeric judge job writes to `GITHUB_STEP_SUMMARY` the outcome, the code and reason, and the report's `summary` numbers.
   - For Thomson, add an inline SVG projection of the submitted points (the bytes come from the validated solution, never from verifier output). Escape everything.
   - Test it with a real judge report.
6. **CONF-03.** `tools/dev/scale_records.py --out DIR --families F --instances I --results R` writes a synthetic `main` and `records` pair: self-test-style families with valid records, created through the record schema and `oppcore.record_path`, never by hand-formatting.
   - Add a test in `tests/site/` that chains `build_index` into `build_site` over the step-0 fixture records and over a scaled pair, and checks the pages.
   - The lead wires S1 to time that chain.

## Report
The rule 10 report, plus the exact command and its timing for a build at the scale S1 should use: 20 families × 25 instances × 5 results.
