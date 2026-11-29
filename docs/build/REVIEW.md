# Review

Findings from the conformance, security and integrity passes (Phase 5), and from plan/contract reviews.

| id | pass | severity | finding | file | status | fix commit | re-reviewed by |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P2-01 | phase2-plan-contracts | blocker | Byte-identical solution files from different authors share one submission id. A copy merged first could take the original's evaluation and priority. | contracts/RULES.md 2.1, 3.2, 4 | fixed, awaiting re-review | 9dbc7ff |  |
| P2-02 | phase2-plan-contracts | major | Jobs on `main` that run submission code (`record` judge, audit rejudge) run in a scope that can write caches; a poisoned cache would reach later runs. | docs/build/PLAN.md 2.7; D-012 | fixed, awaiting re-review | 9dbc7ff |  |
| P2-03 | phase2-plan-contracts | major | Code that decides outcomes (runner pre-checks, untrusted-JSON limits, solution schema, Lean banned tokens, sibling imports of `verifier.py`) is outside `spec_id`. | contracts/RULES.md 2.3 | fixed, awaiting re-review | 9dbc7ff |  |
| P2-04 | phase2-plan-contracts | major | Several evaluations under one `spec_id` are never reconciled; a disjoint accepted audit raises no flag. | contracts/RULES.md 4 | fixed, awaiting re-review | 9dbc7ff |  |
| P2-05 | phase2-plan-contracts | major | A recomputed reference from an older spec still anchors the replay. | contracts/RULES.md 5.4 | fixed, awaiting re-review | 9dbc7ff |  |
| P2-06 | phase2-plan-contracts | major | The truncation interval is chosen by objective instead of by the sign of the value; `half_width` and `decimals` are not checked against `value`. | tools/oppcore.py published_interval | fixed, awaiting re-review | 9dbc7ff |  |
| P2-07 | phase2-plan-contracts | major | `literature_claim` returns `confirmed` before checking for a discrepancy; `below-literature` is never produced. | tools/oppcore.py literature_claim | fixed, awaiting re-review | 9dbc7ff |  |
| P2-08 | phase2-plan-contracts | major | The reviewer a decision names, and the role each route needs, are not enforced. | contracts/RULES.md routes | fixed, awaiting re-review | 9dbc7ff |  |
| P2-09 | phase2-plan-contracts | major | The formal track and `satisfy` problems have no credit rule ("the first correct submission wins"). | contracts/RULES.md 5 | fixed, awaiting re-review | 9dbc7ff |  |
| P2-10 | phase2-plan-contracts | major | Formats shared between slices are not frozen: `pending.json` has no schema, and leaderboard and problems-index items are bare objects. | contracts/schemas/leaderboard.schema.json | fixed, awaiting re-review | 9dbc7ff |  |
| P2-11 | phase2-plan-contracts | major | F2's outcome depends on the interval library, and it needs a 403-character literal; `precision_steps` is in no schema. | tests/contracts/test_step0_fixtures.py F2 | fixed, awaiting re-review | 9dbc7ff (fixture; verifier in slice/numeric-judge) |  |
| P2-12 | phase2-plan-contracts | major | F4–F6, F8 and F10 have no frozen fixture data. Commit ids come from the enclosing repo, and the fixture hashes are not real hashes. | tests/contracts/test_step0_fixtures.py | in progress (slice/step0-fixtures) |  |  |
| P2-13 | phase2-plan-contracts | minor | Score decimals in the schemas are looser than `dec()`, so a schema-valid record could break the index for good. | contracts/schemas/record.schema.json | fixed, awaiting re-review | 9dbc7ff |  |
| P2-14 | phase2-plan-contracts | minor | The stored-manifest rules (unhashed `env`, sorted axioms, recompute check) contradict the code. | contracts/RULES.md 2.3, 3.2 | fixed, awaiting re-review | 9dbc7ff |  |
| P2-15 | phase2-plan-contracts | minor | A failed record run is never retried, and dependency setup counts against the time budget. | docs/build/PLAN.md 2.2, 2.7 | fixed, awaiting re-review | 9dbc7ff |  |
| P2-16 | phase2-plan-contracts | minor | `first_seen` and `provisional` are under-specified; an API error must not fall back to `merged_at`. | contracts/RULES.md 5.4, 5.6 | fixed, awaiting re-review | 9dbc7ff |  |
| P2-17 | phase2-plan-contracts | minor | Decision files are not checked as append-only; "latest" and the path binding are undefined. | contracts/RULES.md 3.3 | fixed, awaiting re-review | 9dbc7ff |  |
| P2-18 | phase2-plan-contracts | minor | Hostile-input gaps: surrogates, controls and bidi characters; the `.github/..` exemption; `record_path` ids; `$` vs `\Z`; YAML duplicates and aliases; Lean header fields; login case; decimal length. | tools/oppcore.py | fixed, awaiting re-review | 9dbc7ff |  |
| P2-19 | phase2-plan-contracts | minor | Revision binding is under-specified: `head_sha` is optional, and a non-`judge` label event can cancel or replace a verdict. | docs/build/PLAN.md 2.5, 2.7 | fixed, awaiting re-review | 9dbc7ff |  |
| P2-20 | phase2-plan-contracts | minor | Silent decisions without a DECISIONS entry: the record holder, seeding without a reference, the PR-limit scope, the filename date bound, instance state, the formal-track switch. | contracts/RULES.md | fixed, awaiting re-review | 9dbc7ff |  |
| P2-21 | phase2-plan-contracts | minor | `derived_from` cannot name a published configuration; transitive dependency resolution is not frozen; the `records` push restriction; `test_oppcore` has no `req` marks. | contracts/schemas/solution.schema.json; RULES 2.2 | fixed, awaiting re-review | 9dbc7ff |  |
