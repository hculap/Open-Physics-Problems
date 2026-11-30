# Slice: index (Workstream B). Branch `slice/index`

Build `tools/build_index.py`, which turns `main` and `records` into the published tables. It runs no judge. Follow `_common.md`. Requirement slice: `index`.

## Read
- PRD: "Leaderboard" (all of it), "Priority and attribution", "What a result certifies", "Comparison policy for records", "How the list is organized".
- BUILD_BRIEF section 6: I1, I2, I3, I4, N6.
- RULES sections 1–5, 7 and 9.
- PLAN section 2.4.
- contracts/schemas/leaderboard, problems-index, pending, defs.
- Step 0 fixtures F3–F10 in tests/contracts/test_step0_fixtures.py, and tests/fixtures/step0/, the frozen fixture repositories (`repos.make_repos`).

## You own
`tools/build_index.py`, `tests/index/**`.

## Must hold
- Outputs validate against their schemas. `main_sha` and `records_sha` come from `git -C <dir> rev-parse HEAD`. `generated` is the committer time of `records_sha`. The output is byte-identical across rebuilds from the same commits and the same `pending.json` (I1). Use `oppcore.canonical_json` or sorted-key JSON with a fixed layout, and RSS/Atom XML with a fixed order.
- **Claims and replay** (frozen API after re-review, commit message "fix: close the Phase 2 re-review findings"):
  - in effect, state and the deciding evaluation via `oppcore.reconcile(record_dicts, current_spec)`. It takes record files exactly as `record.schema.json` defines them, grouped per (path, sha256). It returns `{deciding, state, audit_flag, failed_attempts}`;
  - `oppcore.reference_state(baseline, current_spec, reference_records)`, with the instance's `reference` records read from `records/<f>/<i>/reference/`. It returns `current`, `stale`, `unverified` or `none`;
  - `replay(objective, results, reference, delta, reference_state=...)` for minimize/maximize, `first_wins` for formal/satisfy. `Result.path` carries the solution path;
  - `literature_claim(..., reference_current=state == "current")`;
  - history items use the typed kinds (`literature`, `record`, `revoked`, `reinstated`, `credit-change`, `reference-stale`), with `reason` and the `decision` path where one caused the entry;
  - every result identified per (path, sha) with `duplicate_of`;
  - revocations from `decisions/`;
  - provisional from pending.json under RULES 5.4.7;
  - awaiting record, pending re-verification and record failed;
  - curation counts per RULES 9.
- Drafts and self-tests are excluded from every list, counter and ranking unless `--include-selftest`.
- A record that fails to parse is reported on its result, and the build does not crash.
- `feed.xml` holds Recent results (new records, formalizations, resolved, new problems, revoked).
- Make F3–F10 in tests/contracts pass, apart from F1, F2 and F2b, which belong to numeric-judge.

## Tests
`tests/index/`:
- review order (I2);
- the tie-break;
- a stale reference;
- a contradicted audit;
- duplicate content;
- a confirmed claim → below-literature after a baseline change;
- the formal first-wins rule;
- the pending/provisional rule;
- curation counts.

Mark I1, I2, I3, N6 where they apply.
