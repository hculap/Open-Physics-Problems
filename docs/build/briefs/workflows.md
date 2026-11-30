# Slice: workflows (Workstream A). Branch `slice/workflows`

Build the GitHub plumbing: the four production workflows and the trusted CI entry point behind them. Follow `_common.md`. Requirement slices: `workflows` and `record-pipeline`.

## Read
- PRD: "Submission by PR: CI, review and security" (all of it), "Architecture" (Three operations, What GitHub Actions gives us, Keeping the Lean judge from eating that capacity), "Priority and attribution", "Lean in CI".
- BUILD_BRIEF section 6: W1–W10, I3, I4, S5.
- RULES sections 3, 4, 5.6, 6, 7, 11 and 12.
- PLAN sections 2.2 (judge runner), 2.4 (index), 2.5 (`tools/ci.py`), 2.6 (site builder) and 2.7 (workflow shapes).
- DECISIONS D-001 (Netlify), D-005, D-008, D-010, D-012, D-016 and D-017.
- `docs/build/evidence/spike-plumbing/README.md`: what was proven, including the "Cache mode: write" observation.
- The W6 scanner, `tools/dev/checks/w6.py`. All workflows must pass it with 0 violations; run `uv run tools/dev/checks/w6.py .github/workflows`.

## You own
- `.github/workflows/check-pr.yml`, `record.yml`, `build-deploy.yml`, `audit.yml`
- `tools/ci.py`, `tests/ci/**`
- `.github/PULL_REQUEST_TEMPLATE.md`, `.github/ISSUE_TEMPLATE/**` (problem proposal, verifier bug, catalog error report)
- `CODEOWNERS`
- `tools/dev/lockdown.py` (the Phase 7 script: branch protection on `main` and `records`, required check `verdict`, squash only, auto-merge off, code-owner review, stale approvals dismissed, first-run approval for outside contributors; it prints the API read-back)

## Interfaces you call, not build
- `tools/judge_numeric.py` `run_numeric(...)` (slice numeric-judge, may land after you; code against PLAN 2.2)
- `tools/judge_lean.py` `run_lean(...)` (slice lean, later; the `lean-judge` job calls it only when `tracks.formal` is `open` or for a self-test family)
- `tools/build_index.py` and `tools/build_site.py` CLIs (PLAN 2.4 and 2.6)

## Must hold
- Every rule in RULES 6.
  - `verdict` uses `if: always()`, is bound to the head SHA, fails closed on a missing, skipped, cancelled or neutral requirement, and fails closed on any judge report whose `head_sha` or file hash differs.
  - The gate reads path-policy, tracks and roster from the base commit, with the PR head checked out separately as data and never executed. It enforces the participant limits, duplicate content, draft families, the track switch, the header-path match and the decision-route approvals (roster).
- `record.yml`:
  - **plan → judge → write → publish.** `judge` is read-only, holds no secrets and uses no cache. `write` validates the judge output as data, parses `Enclosure.of`, computes `first_seen` from the API (failing on API errors), writes manifests and records at the contract paths on `records` (creating the orphan branch on first use), never modifies a file, and retries the push with a rebase.
  - **Targets and retries.** The target set is per (path, current spec). It retries `record failed` results at most 3 times. It opens an issue on a contradiction (RULES 4).
  - **Record paths.** Use `oppcore.record_path(problem_id, sha, spec, run_id, solution_path)`. The filename carries a 12-hex path discriminator (RULES 3.2).
  - **Reference job** (RULES 3.2 as of fb1905f and its follow-up).
    - A `workflow_dispatch` input `reference: <family>/<instance>`, maintainers only. It reaches scripts through `env:`, full-matched against `[a-z0-9][a-z0-9-]{0,62}/[a-z0-9][a-z0-9-]{0,62}`.
    - It runs plan → judge → write.
    - **Plan** (read-only, no secrets) downloads `reference_config.source`, checks its sha256, runs `tools/reference_convert.py` `convert` and `document_bytes`, and uploads the payload as the `targets` artifact.
    - **Judge** (read-only, no cache) calls `judge_numeric.run_numeric(..., "reference", source=<url>)`.
    - **Write** re-downloads the configuration, checks its hash, re-converts, and requires `submission_sha256` to equal the recomputed payload hash. Only then does it store a `reference` record (`submission: null`, `reference: {config_sha256, config_source, payload_sha256}`) at `oppcore.reference_record_path`. It never edits a baseline file.
  - **Earlier-run lookup.** `verdict`'s acceptance of an earlier `lean-judge` report (RULES 6) lives only in `tools/ci.py verdict`. It goes through the API, checks the run's workflow, PR, head SHA and gate file hash, and fails closed. No workflow step reads another run's artifacts (W6 R11).
  - **Actions.** Only checkout, upload-artifact, download-artifact (inputs `name` and `path` only) and setup-uv (`enable-cache: false`), in every job (W6 R11 allowlist).
- `build-deploy.yml`: `snapshot` (pending.json, read-only) → `build` (read-only, exact commit ids) → `deploy` (environment `production`).
  - `deploy` uses secrets `NETLIFY_AUTH_TOKEN` and `NETLIFY_SITE_ID` through `env:` only, and the Netlify deploy API with curl.
  - When the secrets are absent, `deploy` must fail with a clear message and must never pretend success. The build artifact still uploads.
  - Publish `pending.json` next to the data files.
- `audit.yml`: `rejudge`, a read-only matrix with no cache, then `report`, which writes `audit` evaluations and issues and runs no submission code.
- No `pull_request_target`, no `workflow_run`, no auto-merge, all actions pinned by SHA (DECISIONS D-012 lists them; resolve anything else with `gh api` and say so), and `runs-on: ubuntu-24.04`.
- `tools/ci.py` subcommands (PLAN 2.5) take contributor data only from files and the API, never from argv built in a shell. `verdict_decision(routes, jobs, head_sha, gate_file_sha256, judge_reports=None)` must make F9 in tests/contracts pass.

## Tests
- `tests/ci/`: unit tests for every `ci.py` subcommand against fixtures, using fake API JSON (no network), covering:
  - each route and the mixed and invalid messages;
  - the limits, duplicate content, a draft family, a browse-only track, the header mismatch;
  - decision append-only;
  - verdict fail-closed cases (W4 at unit level: skipped, cancelled, missing, wrong head);
  - `first_seen` from the API, including the error case;
  - the record target set and retries.
- Mark them W3, W4, W5, W6 and I4 where they apply.
- No live PRs: the lead runs W1–W5 and W8 on the real repository in Phase 6.

## Judge hand-off
Follow PLAN 2.7 "Judge hand-off". `numeric-judge` is a job in each workflow. `lean-judge` calls `./.github/workflows/lean-judge.yml`, which the lean slice owns. Until that file exists on main, keep a `lean-judge` job that fails closed with "formal track browse-only". Self-test formal families (`problems/selftest-lean/`) are exempt from the track switch.

## Lean spike results
If `docs/build/evidence/spike-lean/README.md` exists on main when you start, the `lean-judge` job copies its recipe. Otherwise leave a clearly marked job that fails closed with "formal track browse-only".
