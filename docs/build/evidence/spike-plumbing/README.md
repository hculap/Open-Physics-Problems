# Phase 3 spike: GitHub plumbing

Recorded 2026-11-29 (UTC) by the lead. Spike branches: `spike/plumbing`, `spike/base`, `spike/pr-head`. Scratch records branch: `spike-records` (never `records`).

## 1. Isolated read-only job → writing job → reusable build with both commit ids

- Run: https://github.com/hculap/Open-Physics-Problems/actions/runs/46320155900 (workflow `spike-plumbing`, event push, head `a65e0284456e1f6ba681d466deb6991c5ff4df88`, conclusion **success**)
- Jobs: judge=141526146533, write=141526187082, publish / build=141526255435
- `judge` log, "GITHUB_TOKEN Permissions": `Contents: read`, `Metadata: read`. Its `git push --dry-run` with the job token printed `push refused as expected`.
- `write` log, "GITHUB_TOKEN Permissions": `Contents: write`, `Metadata: read`. It validated the judge artifact as data (contract and `main_sha` match), created the orphan branch `spike-records` and pushed commit `c3847fa8cb79d49a68911fd252deb7de923b8e20` (`records_sha` output).
- `publish / build` (reusable `spike-build.yml` via `workflow_call`) received `main_sha: a65e0284456e1f6ba681d466deb6991c5ff4df88` and `records_sha: c3847fa8cb79d49a68911fd252deb7de923b8e20`, checked out exactly those commits, and its `test "$(git -C main rev-parse HEAD)" = "$MAIN_SHA"` and the same test for records passed (job success).
- Observation for the real workflows: every job's setup log shows `Cache mode: write` on a push run; PR-triggered jobs must not run any cache-saving step (DECISIONS D-012).
- Observation: `actions/checkout` v7 with `persist-credentials: false` writes a temporary credentials include during checkout and removes it afterwards ("Removing includeIf entries pointing to credentials config files").

## 2. The Actions API returns the creation time of a pull_request run by head commit (first_seen)

- PR: https://github.com/hculap/Open-Physics-Problems/pull/1 (`spike/pr-head` → `spike/base`, same repository), PR `createdAt` 2026-11-29T22:52:19Z.
- Command: `gh api "repos/hculap/Open-Physics-Problems/actions/runs?head_sha=9e5eddda17b13895b378bad6076998d0b3fbe8a2&event=pull_request"`
- Output: `{"created_at":"2026-11-29T22:52:22Z","event":"pull_request","head_sha":"9e5eddda17b13895b378bad6076998d0b3fbe8a2","id":46320174721,"name":"spike-pr","run_attempt":1,"status":"completed"}`
- Conclusion: for a same-repository PR the API lists the run under its head SHA with a GitHub-set `created_at` (3 s after the PR was opened). The fork and first-time-contributor (run awaiting approval) cases cannot be shown in this private personal repository (DECISIONS D-002) and stay with human gate 1 (W9).

## 3. Follow-up found by the W6 scanner

`uv run tools/dev/checks/w6.py` over the three spike workflows reports one violation: `spike-plumbing.yml:judge: R4`. The judge step interpolates `${{ github.token }}` inside `run:`. The production workflows pass every value through `env:`. The spike branches are never merged to `main`.
