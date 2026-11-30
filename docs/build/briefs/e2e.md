# Slice: e2e (Phase 6 driver). Branch `slice/e2e`

Build the live end-to-end driver and the acceptance checks that run against GitHub: W1, W2, W3, W4, W5, W7, W8, I3, and W9 and W10 in their HUMAN form. Follow `_common.md`.

## Read
- **BUILD_BRIEF section 6:** the exact wording of W1–W10 and I1–I4, plus the evidence rule ("for remote checks add the run URL and the job ids"; "a hand-written verified note is not evidence"). Also section 8 (human gates) and section 9.
- **`.github/workflows/*.yml` and `tools/ci.py`:** read only. You never change product code. If something does not work, report it with the run URL and the log line.
- **The self-test families:**
  - `problems/selftest/`: numeric, N = 2, 3, 4, 6; draft, excluded from rankings.
  - `problems/selftest-lean/`: formal.
  - Brief section 6 says: "Real Thomson instances get no results from you."
- **Harness:** `tools/dev/accept.py` and `tools/dev/checks/__init__.py`, for how checks run (`ctx.sh`, `Outcome`, `pytest_marker`, evidence under `docs/build/evidence/<id>/`).
- **DECISIONS:** D-001 (Netlify), D-022 (record paths), D-023 (no caches) and D-030.

## You own
`tools/dev/e2e.py`, `tools/dev/checks/e2e_checks.py`, `tests/dev/test_e2e_*.py` and `docs/build/evidence/{W1,W2,W3,W4,W5,W7,W8,I3}/e2e*.json`. Add one line in `tools/dev/checks/__init__.py` that imports and registers your checks; that line is the only edit you make outside your paths.

## Design (must hold)
1. **`uv run tools/dev/e2e.py <scenario> [--keep]`** drives one scenario for real on `hculap/Open-Physics-Problems`.
   - It uses `gh` with the user's existing login and never prints a token.
   - It runs from branches in this repository, which do not count as forks; forks are W9.
   - It opens PRs titled `selftest: <scenario> <timestamp>`.
   - It waits for the runs, polling at most once every 15 s, with a 30-minute cap per run.
   - It collects:
     - the run URLs and job ids;
     - each job's conclusion;
     - the head SHA;
     - the check suite of the head commit;
     - for W5, the record path on `records`, its validation and the API timestamp, plus the build-deploy inputs.
   - It writes `docs/build/evidence/<id>/e2e.json`.
   - It closes or deletes what it opened unless `--keep` is given. Merged self-test results stay, because they are the canary.
2. **The scenarios:**
   - **W1:** a self-test solution PR for `selftest/n-0002` (or another self-test instance). `check-pr` runs and `verdict` succeeds on the head commit.
   - **W2:** push a second commit to that PR. The required check on the new head must not be satisfied by the old verdict. For a Lean PR, the `judge` label has to be applied again.
   - **W3:** one PR per route: a catalog entry, a decision file, a verifier change on the self-test family, a `formal/` change and a platform change. Each takes its own route. A mixed PR (a solution plus anything else) fails with the split message. Use draft-state content only, and close the PRs without merging.
   - **W4:** a skipped, a cancelled and a wrong-revision judge run each fail `verdict`. Find how to cause each without changing product code: cancel a run, re-run on an old SHA, or use the label flow. If one cannot be caused live, say so and test it through `tools/ci.py verdict` on the real artifacts of a real run.
   - **W5:**
     - Squash-merge a self-test solution PR.
     - The judge job's token is read-only; quote the job log's "GITHUB_TOKEN Permissions" block.
     - The record lands at the contract path on `records` and validates against `contracts/schemas/record.schema.json`.
     - `first_seen` equals the API timestamp.
     - `build-deploy` receives both commit ids, and the deployed `leaderboard.json` carries them.
     - The deploy needs the Netlify secrets. Without them, record that part as FAIL and never fake it.
   - **W7:** dispatch `lean-judge.yml` on main (`workflow_dispatch`, fixtures mode) and collect the W7 test output from the log. Also run one self-test formal PR with the `judge` label, so the `workflow_call` path runs once.
   - **W8:** dispatch `audit.yml` once records exist. The audit adds an evaluation. An audit that ends as `error` or `inconclusive` leaves the earlier acceptance in effect, and nothing is revoked. Use the self-test canary.
   - **I3:** a verifier version bump on the self-test family, merged.
     - Old evaluations are kept.
     - The `spec_id` is new.
     - Results are pending and then re-verified.
     - The manifest's commit rebuilds the same `spec_id`.
     - A commit that changes only `site/` changes no `spec_id`.
     - You may merge the bump PR. It needs the routes' approvals; the lead is the only maintainer.
3. **Fingerprints, so evidence is never stale:** every `e2e.json` records the main SHA it ran against and `trusted_sha256`, a sha256 over the bytes of `.github/workflows/*`, `tools/*.py`, `contracts/**` and `problems/selftest*/**` at that SHA.
4. **`e2e_checks.py`:** the accept checks W1, W2, W3, W4, W5, W7, W8 and I3. Each one:
   - reads its `e2e.json`;
   - re-fetches every run and job by id through the API (`ctx.sh(["gh", "api", ...])`) and checks its conclusion and head SHA;
   - checks `trusted_sha256` against the current tree. If they differ, it FAILs with "stale: rerun tools/dev/e2e.py <scenario>".
   - Without `e2e.json` it FAILs with that same instruction.
5. **W9:** with `OPP_E2E_OUTSIDE_TOKEN` set, run the fork flow. Without it, return HUMAN with the exact steps. W9 is on the closed list as gate 1.
6. **W10:** read the settings back through the API (`tools/dev/lockdown.py` has a read-back) and PASS only if auto-merge is off, only squash merges are allowed, `verdict` is required, code-owner review is required and stale approvals are dismissed. If branch protection is unavailable (a private repository on a free plan returns 403 or 404), return HUMAN with the exact steps. That is gate 2 on the closed list. The check never applies settings itself; Phase 7 does.
7. **Unit tests** for the parsing and the fingerprint logic, using recorded API JSON. These are offline.
8. **Run every scenario once for real** and commit the `e2e.json` files and checks. Report each run URL.

## Never
- Results on real Thomson instances.
- Enabling auto-merge, or merging anything other than self-test content.
- Force-pushing.
- Touching `main` except by squash-merging self-test PRs through the API, which mirrors the real flow.
- Writing to `records` by hand.
- Printing the environment.

## Report
The rule 10 report, plus a table: scenario | run URLs | result | what could not be shown live and why.
