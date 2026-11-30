# Slice: trace-coverage. Branch `slice/trace-coverage`

Conformance findings CONF-11, 13, 14, 20 and 21 (docs/build/REVIEW.md). Follow `_common.md`.

## Read
- `tools/dev/trace.py` and `docs/build/REQUIREMENTS.md` with `requirements/*.md`.
- PLAN section 4 (trace is the Phase 5 tool).
- DECISIONS D-013, D-028 and D-029.
- The conformance report's lists, quoted in REVIEW rows CONF-11 to CONF-14.

## You own
- `tools/dev/trace.py`;
- `tests/contracts/**`;
- `@pytest.mark.req` marks in any test file (marks only; never change a test's logic outside `tests/contracts`);
- `docs/build/REQUIREMENTS.md` and `requirements/*.md` (the check column only);
- `tools/dev/baselines.py` (CONF-21 only).

## Must hold
1. **CONF-11.** For each of the 232 unmarked rows that `uv run tools/dev/trace.py --strict` lists, do one of these:
   - (a) find the existing test that proves the row's wording and add the mark;
   - (b) write the missing test in `tests/contracts/` if the row is a contract rule;
   - (c) remap the row's check, to a brief check id, to HUMAN-n only where brief section 8 lists that gate, or to a DECISIONS id that records the deviation.
   
   Never mark a test that proves something weaker; that is how R-B-159 went wrong (it was mapped to `test_oppcore.py:80`, which tests `published_interval`). Fix R-B-159.
2. **The `no-agent-reviewed` check (D-013 c).** Add a test that fails if any tracked file marks a problem family, instance, statement or catalog entry `published` or `reviewed`, or marks a catalog status `resolved`, unless a decision file records a named human reviewer for it. Today no such decision exists, so every state must be draft or provisional.
3. **CONF-13.** Tighten the tests behind R-E-32, R-D-108, R-A-22, R-B-120 and R-C-149, which prove less than their rows, but only where the test is in a path you own; otherwise list the row in your report for its owner. For the rest, narrow the mapping: R-B-88 and R-B-54 are proven only live, so map them to their W checks.
4. **CONF-14.** Remap:
   - R-D-197 and R-D-201 to HUMAN-4 or HUMAN-8, as the PRD's wording fits;
   - R-C-63 and R-C-67 to the unit tests that enforce them (`tests/ci/test_routes.py`);
   - R-D-228 and R-E-129 to W7, because their hosted test is not collected locally;
   - every row that says "(HUMAN-2 without admin)": the account has admin (`docs/build/evidence/env/`), so map it to W10.
5. **CONF-20.** `trace.py --list` prints every row with its check and status; `--strict` exits 1 on any unmarked unit row.
6. **CONF-21.** `baselines.py --recompute` reports baselines without `reference_config` as skipped, not failed.
7. At the end, `uv run tools/dev/trace.py --strict` exits 0, or every remaining row is listed in your report with the reason it cannot be closed in your paths.

## Report
The rule 10 report, plus `trace.py` totals before and after.
