# Review

Findings from the conformance, security and integrity passes (Phase 5), and from plan/contract reviews.

| id | pass | severity | finding | file | status | fix commit | re-reviewed by |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P2-01 | phase2-plan-contracts | blocker | Byte-identical solution files from different authors share one submission id. A copy merged first could take the original's evaluation and priority. | contracts/RULES.md 2.1, 3.2, 4 | closed | 9dbc7ff | phase2-rereview |
| P2-02 | phase2-plan-contracts | major | Jobs on `main` that run submission code (`record` judge, audit rejudge) run in a scope that can write caches; a poisoned cache would reach later runs. | docs/build/PLAN.md 2.7; D-012 | partial at 1bdc2eb; remainder fixed by the closed-world scan, awaiting re-review | 1bdc2eb, 18e854f | rereview-4 |
| P2-03 | phase2-plan-contracts | major | Code that decides outcomes (runner pre-checks, untrusted-JSON limits, solution schema, Lean banned tokens, sibling imports of `verifier.py`) is outside `spec_id`. | contracts/RULES.md 2.3 | closed | 9dbc7ff | phase2-rereview |
| P2-04 | phase2-plan-contracts | major | Several evaluations under one `spec_id` are never reconciled; a disjoint accepted audit raises no flag. | contracts/RULES.md 4 | closed | 9dbc7ff | phase2-rereview |
| P2-05 | phase2-plan-contracts | major | A recomputed reference from an older spec still anchors the replay. | contracts/RULES.md 5.4 | closed | 9dbc7ff, 221b1f1 | rereview-2 |
| P2-06 | phase2-plan-contracts | major | The truncation interval is chosen by objective instead of by the sign of the value; `half_width` and `decimals` are not checked against `value`. | tools/oppcore.py published_interval | closed | 9dbc7ff | phase2-rereview |
| P2-07 | phase2-plan-contracts | major | `literature_claim` returns `confirmed` before checking for a discrepancy; `below-literature` is never produced. | tools/oppcore.py literature_claim | closed | 9dbc7ff | phase2-rereview |
| P2-08 | phase2-plan-contracts | major | The reviewer a decision names, and the role each route needs, are not enforced. | contracts/RULES.md routes | closed | 9dbc7ff, 221b1f1 | rereview-2 |
| P2-09 | phase2-plan-contracts | major | The formal track and `satisfy` problems have no credit rule ("the first correct submission wins"). | contracts/RULES.md 5 | closed | 9dbc7ff | phase2-rereview |
| P2-10 | phase2-plan-contracts | major | Formats shared between slices are not frozen: `pending.json` has no schema, and leaderboard and problems-index items are bare objects. | contracts/schemas/leaderboard.schema.json | closed | 9dbc7ff | phase2-rereview |
| P2-11 | phase2-plan-contracts | major | F2's outcome depends on the interval library, and it needs a 403-character literal; `precision_steps` is in no schema. | tests/contracts/test_step0_fixtures.py F2 | closed | 9dbc7ff (fixture; verifier in slice/numeric-judge) | phase2-rereview |
| P2-12 | phase2-plan-contracts | major | F4–F6, F8 and F10 have no frozen fixture data. Commit ids come from the enclosing repo, and the fixture hashes are not real hashes. | tests/contracts/test_step0_fixtures.py | fixed, awaiting re-review | b02bcb9 (merge of 759e4aa) |  |
| P2-13 | phase2-plan-contracts | minor | Score decimals in the schemas are looser than `dec()`, so a schema-valid record could break the index for good. | contracts/schemas/record.schema.json | closed | 9dbc7ff, 221b1f1 | rereview-2 |
| P2-14 | phase2-plan-contracts | minor | The stored-manifest rules (unhashed `env`, sorted axioms, recompute check) contradict the code. | contracts/RULES.md 2.3, 3.2 | closed | 9dbc7ff | phase2-rereview |
| P2-15 | phase2-plan-contracts | minor | A failed record run is never retried, and dependency setup counts against the time budget. | docs/build/PLAN.md 2.2, 2.7 | closed | 9dbc7ff | phase2-rereview |
| P2-16 | phase2-plan-contracts | minor | `first_seen` and `provisional` are under-specified; an API error must not fall back to `merged_at`. | contracts/RULES.md 5.4, 5.6 | closed | 9dbc7ff | phase2-rereview |
| P2-17 | phase2-plan-contracts | minor | Decision files are not checked as append-only; "latest" and the path binding are undefined. | contracts/RULES.md 3.3 | closed | 9dbc7ff | phase2-rereview |
| P2-18 | phase2-plan-contracts | minor | Hostile-input gaps: surrogates, controls and bidi characters; the `.github/..` exemption; `record_path` ids; `$` vs `\Z`; YAML duplicates and aliases; Lean header fields; login case; decimal length. | tools/oppcore.py | closed | 9dbc7ff, 221b1f1 | rereview-2 |
| P2-19 | phase2-plan-contracts | minor | Revision binding is under-specified: `head_sha` is optional, and a non-`judge` label event can cancel or replace a verdict. | docs/build/PLAN.md 2.5, 2.7 | closed | 9dbc7ff | phase2-rereview |
| P2-20 | phase2-plan-contracts | minor | Silent decisions without a DECISIONS entry: the record holder, seeding without a reference, the PR-limit scope, the filename date bound, instance state, the formal-track switch. | contracts/RULES.md | closed | 9dbc7ff, 221b1f1 | rereview-2 |
| P2-21 | phase2-plan-contracts | minor | `derived_from` cannot name a published configuration; transitive dependency resolution is not frozen; the `records` push restriction; `test_oppcore` has no `req` marks. | contracts/schemas/solution.schema.json; RULES 2.2 | partial: `req` marks on test_oppcore still sparse (trace 3/119); open, minor | 9dbc7ff, 221b1f1 | rereview-2 |
| P2R-01 | phase2-rereview | major | `reconcile` read a flattened shape; a schema-valid record file raised `KeyError`. | tools/oppcore.py reconcile | closed | 221b1f1 | rereview-2 |
| P2R-02 | phase2-rereview | major | The stale-reference guard rested on an unchecked `spec_id` label in the baseline file. | contracts/RULES.md 5.3; baseline.schema.json | closed | 221b1f1 | rereview-2 |
| P2R-03 | phase2-rereview | major | The typed `history_item` could not carry credit changes, reasons or revocations. | leaderboard.schema.json | closed | 221b1f1 | rereview-2 |
| P2R-04 | phase2-rereview | minor | Duplicate-content checks against open PRs had no order, so a copy PR could block the original. | contracts/RULES.md 2.1 | closed | 221b1f1 | rereview-2 |
| P2R-05 | phase2-rereview | minor | Same-byte paths shared decisions and could collide in record filenames; `priority_key` read the path from self-reported meta. | RULES 2.1, 3.2, 3.3; oppcore Result | closed | 221b1f1, fb1905f | rereview-3 |
| P2R-06 | phase2-rereview | minor | RULES 12 departed from the PRD (PR runs read caches) without a DECISIONS entry, and claimed `env_id` covers Lean prebuilt files. | contracts/RULES.md 12 | closed | 221b1f1 | rereview-2 |
| P2R-07 | phase2-rereview | minor | Non-rejected outcome codes were missing from RULES 1.5; `rejected` code/reason and numeric `accepted` score were not required; the fingerprint left out schemas. | RULES 1.5, 11; schemas; RUNNER_FILES | closed | 1bdc2eb | rereview-4 |
| P2R-08 | phase2-rereview | minor | The earliest-decisive rule departed from the PRD's "in effect once it has an accepted record or reverify evaluation". | contracts/RULES.md 4 | closed | 221b1f1 | rereview-2 |
| P2R-09 | phase2-rereview | minor | `pending_snapshot`, `groups` items, `generated`, `spec_id`, `group` and `kind` were untyped. | leaderboard / problems-index schemas | closed | 221b1f1 | rereview-2 |
| P2R-10 | phase2-rereview | minor | `_hygienic` rejected tracked root dot-files (`.gitignore`, `.python-version`, `.claude/**`). | tools/oppcore.py _hygienic | closed | 221b1f1 | rereview-2 |
| P2R-11 | phase2-rereview | nit | `-0.000` truncated to the positive side; the Lean header allowed `/-` in a field. | oppcore published_interval, LEAN_HEADER | closed | 221b1f1, fb1905f | rereview-3 |
| P2R2-01 | phase2-rereview-2 | major | The R11 allowlist could be bypassed through local actions, cross-run artifact downloads, and executing jobs not named as such. | tools/dev/checks/w6.py | partial at 1bdc2eb; remainder fixed by the closed-world scan, awaiting re-review | 1bdc2eb, 18e854f | rereview-4 |
| P2R2-02 | phase2-rereview-2 | major | Jobs holding write permission or secrets could still restore caches written in the `main` scope. | RULES 12; D-012; w6.py | partial at 1bdc2eb; remainder fixed by the closed-world scan, awaiting re-review | 1bdc2eb, 18e854f | rereview-4 |
| P2R2-03 | phase2-rereview-2 | major | `reference_state` returned `none` when `reference_config` was set and `recomputed` null, so a published instance would seed platform records against no reference. | tools/oppcore.py reference_state | closed | fb1905f | rereview-3 |
| P2R2-04 | phase2-rereview-2 | minor | The reference API failed open: optional `reference_records`, default `reference_current`/`reference_state`, no tie between `recomputed` and `reference_config`, loose baseline schema. | tools/oppcore.py; baseline.schema.json | closed | fb1905f | rereview-3 |
| P2R2-05 | phase2-rereview-2 | minor | `rejected` code/reason not required by the schemas; emitted codes missing from RULES 1.5; any verifier code passed. | schemas; RULES 1.5; judge_numeric.py | closed | fb1905f | rereview-3 |
| P2R2-06 | phase2-rereview-2 | minor | Decision `path` unvalidated and its combination rule undefined; `bug-credit` without `login`. | decision.schema.json; RULES 3.3 | closed | 1bdc2eb | rereview-4 |
| P2R2-07 | phase2-rereview-2 | minor | The problem route required only `lean` for formal families, where the PRD needs a scientific reviewer for every `problems/` change. | RULES 6; roster.yaml | closed | fb1905f | rereview-3 |
| P2R2-08 | phase2-rereview-2 | minor | The reference pipeline had no judge kind, no defined judge-output fields, and no fingerprinted converter. | judge_numeric.py; RULES 3.2; PLAN | closed | 1bdc2eb | rereview-4 |
| P2R2-09 | phase2-rereview-2 | minor | `<p12>` and the `reference/` folder departed from PRD L362 and rows R-B-84, R-C-23 without a DECISIONS entry. | RULES 3.2; DECISIONS | closed | fb1905f | rereview-3 |
| P2R2-10 | phase2-rereview-2 | nit | Fingerprints moved without a recorded RULES 11 confirmation. | contracts/runners.json | closed | fb1905f | rereview-3 |
| P2R2-11 | phase2-rereview-2 | nit | `reconcile` counted reference records and pre-deciding audits. | tools/oppcore.py reconcile | closed | fb1905f | rereview-3 |
| P2R2-12 | phase2-rereview-2 | nit | `load_yaml` raised UnicodeDecodeError; no `reference-unverified` history kind. | tools/oppcore.py; leaderboard.schema.json | closed | fb1905f | rereview-3 |
| P2R3-01 | phase2-rereview-3 | major | RULES 12 (own-run artifacts only) contradicted RULES 6 (verdict accepts an earlier run's lean-judge report). | contracts/RULES.md 6, 12; w6.py | closed | 1bdc2eb | rereview-4 |
| P2R3-02 | phase2-rereview-3 | minor | The workflows and thomson briefs were stale for the reference pipeline. | docs/build/briefs/ | closed (moot: the thomson slice merged at 9cc19e4 before its brief could change; the workflows brief carries the reference pipeline) | 1bdc2eb | rereview-4 |
| P2R3-03 | phase2-rereview-3 | minor | `payload_sha256` was never checked independently of the job that ran the judge. | contracts/RULES.md 3.2 | closed | 1bdc2eb | rereview-4 |
| P2R3-04 | phase2-rereview-3 | minor | Disagreeing current-spec reference records still gave `current`. | tools/oppcore.py reference_state | closed | 1bdc2eb | rereview-4 |
| P2R3-05 | phase2-rereview-3 | nit | RULES 11's numeric runner file list omitted the converter. | contracts/RULES.md 11 | closed | 1bdc2eb | rereview-4 |
| P2R3-06 | phase2-rereview-3 | nit | RULES 5.3(b) did not state the source match that the code requires. | contracts/RULES.md 5.3 | closed | 1bdc2eb | rereview-4 |
| P2R3-07 | phase2-rereview-3 | nit | The baseline `reference_config.path` accepted dot names. | baseline.schema.json | closed | 1bdc2eb | rereview-4 |
| P2R3-08 | phase2-rereview-3 | nit | D-024 was not marked **confirm** and its scope sentence was incomplete. | DECISIONS D-024 | partial at 1bdc2eb; remainder fixed by the closed-world scan, awaiting re-review | 1bdc2eb, 18e854f | rereview-4 |
| P2R3-09 | phase2-rereview-3 | nit | PLAN 2.7, W6 R10 text, STATE deviations, R-B-85 and the Lean-approval decision were stale or missing. | PLAN, STATE, REQUIREMENTS, w6.py | closed | 1bdc2eb | rereview-4 |
| P2R3-10 | phase2-rereview-3 | nit | R9 matched the no-sandbox flag anywhere in the file text, including check labels. | tools/dev/checks/w6.py R9 | partial at 1bdc2eb; remainder fixed by the closed-world scan, awaiting re-review | 1bdc2eb, 18e854f | rereview-4 |
| P2R4-01 | phase2-rereview-4 | major | R11 allowlisted action names, not commits; any 40-hex SHA under an allowed name passed. | tools/dev/checks/w6.py | fixed, awaiting re-review | 18e854f |  |
| P2R4-02 | phase2-rereview-4 | major | The R9 fix traded false positives for false negatives (flag in variables, continuations, env, other shells, absolute lake paths, `--unsandboxed`). | tools/dev/checks/w6.py | fixed, awaiting re-review | 18e854f |  |
| P2R4-03 | phase2-rereview-4 | major | `targets` download detection bypassed by a padded or expression `name`. | tools/dev/checks/w6.py | fixed, awaiting re-review | 18e854f |  |
| P2R4-04 | phase2-rereview-4 | major | `reference_state` disagreement was not scoped to the configuration in force, so an old configuration's record wedged the instance after a baseline correction. | tools/oppcore.py; RULES 5.3(b) | fixed, awaiting re-review | 18e854f |  |
| P2R4-05 | phase2-rereview-4 | major | Cross-run reads were seen only in literal run text (URL in env, `gh api .../jobs`). | tools/dev/checks/w6.py | fixed, awaiting re-review | 18e854f |  |
| P2R4-06 | phase2-rereview-4 | minor | Job `container:` and `services:` were unseen. | tools/dev/checks/w6.py | fixed, awaiting re-review | 18e854f |  |
| P2R4-07 | phase2-rereview-4 | minor | The scanner failed open on unmodelled shapes and exited 0 on a missing directory. | tools/dev/checks/w6.py | fixed, awaiting re-review | 18e854f |  |
| P2R4-08 | phase2-rereview-4 | minor | D-024 did not cover 1bdc2eb and 9cc19e4. | DECISIONS D-024 | fixed, awaiting re-review | 18e854f + wave-2 follow-up |  |
| P2R4-09 | phase2-rereview-4 | minor | R-D-117 counted under C1 though the bundle download is not built. | REQUIREMENTS R-D-117; D-028 | fixed, awaiting re-review | wave-2 follow-up |  |
| P2R4-10 | phase2-rereview-4 | nit | D-026 and D-028 not marked confirm; D-026 overstated its evidence. | DECISIONS | fixed, awaiting re-review | wave-2 follow-up |  |
| P2R4-11 | phase2-rereview-4 | nit | build_index re-implemented RULES 3.3 instead of calling oppcore. | tools/build_index.py | fixed, awaiting re-review | wave-2 follow-up |  |
| P2R4-12 | phase2-rereview-4 | nit | `opp show` printed `recomputed` without its reference state. | tools/opp.py | fixed, awaiting re-review | wave-2 follow-up |  |
| P2R4-13 | phase2-rereview-4 | nit | RULES 12 did not list the earlier-run lookup checks. | contracts/RULES.md 12 | fixed, awaiting re-review | 18e854f |  |
| P2R4-14 | phase2-rereview-4 | nit | Cache and runtime service names passed the scan. | tools/dev/checks/w6.py | fixed, awaiting re-review | 18e854f |  |
| P2R4-15 | phase2-rereview-4 | nit | STATE.md header stale. | docs/build/STATE.md | fixed, awaiting re-review | wave-2 follow-up |  |
| CONF-01 | phase5-conformance | major | Landing not merged; placeholder served (64 landing rows, S2/S3). | site/templates | open | slice landing (running) |  |
| CONF-02 | phase5-conformance | major | The deployed agent line cannot be pasted: build-deploy passes no --base-url; AGENTS.md keeps `<site>`. | build-deploy.yml:112; build_site.py:740 | open | slice site-followup |  |
| CONF-03 | phase5-conformance | major | S1 times build_site only, over a hand-written index; no scaled build_index+build_site over records. | tools/dev/checks/__init__.py; tests/site | open | slice site-followup (fixture) + lead (S1) |  |
| CONF-04 | phase5-conformance | major | Workstream C shortlist and draft provisional challenges are not in the repository. | formal/; docs/build/briefs/lean.md | open | slice formal-shortlist |  |
| CONF-05 | phase5-conformance | major | `opp setup --lean` installs nothing while the Lean page says it does. | tools/opp.py:1226; lean.html:19 | open | slice cli-followup |  |
| CONF-06 | phase5-conformance | major | Lean page lacks banned constructs, common judge errors, elan and disk need (R-D-146, 147, 158). | site/templates/lean.html | open | slice cli-followup |  |
| CONF-07 | phase5-conformance | major | Every Thomson baseline has recomputed: null, so no Thomson result can set a record. | problems/thomson/baselines | open | lead, Phase 6 reference chain |  |
| CONF-08 | phase5-conformance | major | The numeric judge summary shows no picture and no summary numbers (R-C-79). | tools/ci.py:1087 | open | slice site-followup |  |
| CONF-09 | phase5-conformance | major | Original discovery and later improvement are not counted separately (PRD L643, L673, L865). | build_index.py; leaderboard.schema.json; build_site.py | open | slice site-followup (D-031) |  |
| CONF-10 | phase5-conformance | major | 14 acceptance checks not implemented (C2 local; W*, I3, S2, S3, S5 remote). | tools/dev/checks | open | lead (C2) + slice e2e + slice landing |  |
| CONF-11 | phase5-conformance | major | trace --strict fails with 232 unmarked rows; R-B-159 mapped to an unrelated test; no no-agent-reviewed check (D-013 c). | tests/**; tools/dev/trace.py | open | slice trace-coverage |  |
| CONF-12 | phase5-conformance | minor | Two feed formats in play (D-029 says RSS, build_index writes Atom). | DECISIONS D-029; tests/site | open | slice site-followup |  |
| CONF-13 | phase5-conformance | minor | 12 sampled tests prove less than their rows. | various | open | slice trace-coverage |  |
| CONF-14 | phase5-conformance | minor | Rows mapped wrongly (R-D-197, R-D-201, R-C-63, R-C-67, HUMAN-2-without-admin rows, R-D-228, R-E-129). | REQUIREMENTS | open | slice trace-coverage |  |
| CONF-15 | phase5-conformance | minor | AGENTS.md says public beta although nothing is published. | AGENTS.md:16 | open | slice cli-followup |  |
| CONF-16 | phase5-conformance | minor | `opp list`/`show` show records only with a hand-downloaded problems.json. | tools/opp.py:250 | open | slice cli-followup |  |
| CONF-17 | phase5-conformance | minor | No review-time measurement (R-E-167). | — | open | handover (needs real reviews) |  |
| CONF-18 | phase5-conformance | minor | No copy control for the agent line. | site/templates/instance.html:26 | open | slice site-followup |  |
| CONF-19 | phase5-conformance | nit | check-pr prints the not-open line twice. | tools/opp.py:891 | open | slice cli-followup |  |
| CONF-20 | phase5-conformance | nit | trace.py has no --list. | tools/dev/trace.py | open | slice trace-coverage |  |
| CONF-21 | phase5-conformance | nit | baselines.py --recompute counts self-test baselines as failed. | tools/dev/baselines.py | open | slice trace-coverage |  |
| CONF-22 | phase5-conformance | nit | Feed link relative; namespace on an unregistered domain. | build_index.py feed | open | slice site-followup |  |
