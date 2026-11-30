# Slice: sec-fixes. Branch `slice/sec-fixes`

Phase 5 security findings SEC-01 to SEC-12 (docs/build/REVIEW.md). Follow `_common.md`. Each fix comes with a test that fails before it and passes after; it becomes a permanent regression fixture.

## Read
- REVIEW rows SEC-01..12 and P2R4-*.
- RULES 6 (gate, verdict) and 12 (CI).
- DECISIONS D-012, D-023, D-024 and D-030.
- The workflows, `tools/ci.py`, `tools/dev/checks/w6.py` with `tests/dev/test_w6_scan.py`, `tools/judge_lean.py`, `tools/dev/lockdown.py`.
- The reviewer's probes in the lead's scratchpad: `probes/test_sec_verdict.py`, `probes/test_sec_pending.py`, `w6probe/probe*.py`. The paths are in the lead's message. Turn each one into a test in your paths.

## You own
- `tools/ci.py`, except the `cmd_judge` step-summary path (slice site-followup);
- `.github/workflows/check-pr.yml`, `record.yml`, `audit.yml` and `lean-judge.yml`;
- `.github/workflows/build-deploy.yml`, the digest check only (site-followup owns the `--base-url` lines);
- `tools/dev/checks/w6.py` and `tests/dev/test_w6_scan.py`;
- `tools/judge_lean.py`, `tools/dev/lockdown.py` and `tests/ci/**`, `tests/lean_judge/**`, `tests/dev/test_lockdown*.py`;
- `contracts/runners.json` (re-pin), with a D-024 note in your report.

## Must hold
1. **SEC-01.**
   - The gate job exports `routes`, `judge`, `problem_id`, `path` and `sha256` as job outputs.
   - `verdict` takes every one of them from `OPP_NEEDS` (`needs.gate.outputs`) and FAILs if `gate.json` differs in any field.
   - Split `problem-checks` into `problem-approvals` (the token step, no PR code) and `problem-tests` (PR code, no token). `verdict` requires both when the problem route is set.
   - A PR that mixes `decision` or `formal-env` with `platform` fails the gate with the split message.
   - Any artifact uploaded by a job that ran PR code is untrusted, and no authorizing step reads it. Check every consumer of `reverify`.
2. **SEC-02: make W6 closed-world for run scripts.**
   - A `run` is either:
     - (a) exactly one line matching `uv run <p>/tools/ci.py <sub> <args>`. `<p>` is a checkout of a trusted ref in the same job, and `<sub>` is in a per-job-class allowlist: the subcommands that run submission or PR code (`judge`, `platform-checks`, `problem-checks --no-approvals`) are banned in token, write and secret jobs. Arguments are plain words or `"$VAR"`, matched on shlex tokens after unquoting.
     - (b) a multi-line script whose sha256 of the exact text is listed in `w6.py` with the jobs where it may appear.
   - Everything else is a violation. The multi-line hashes cover the build-deploy and lean-judge scripts as they are.
   - **Reusable calls** form a fixed map: check-pr→lean-judge (`kind: pr-check`), record→lean-judge (`record`), audit→lean-judge (`audit`) and record→build-deploy. Apply R1 and R5 to call jobs: the permissions of a call to an executing callee are read-only. `secrets:` is banned on call jobs.
   - **Env keys** on token steps come from an allowlist: `GH_TOKEN`, `OPP_*`, `MAIN_SHA` and `RECORDS_SHA`, plus whatever the real workflows need.
   - **Upload names** are bound to job classes: `gate` only from the gate job, `plan` and `targets` only from plan jobs, `site` only from build.
   - `verdict` must carry exactly `if: always()`.
   - `judge_lean.py` sets `allow_abbrev=False`. R9 still flags any `--u…` token inside hashed scripts. Ask the lead to pass the `opp.py` change to cli-followup.
3. **SEC-03.**
   - `pending-snapshot` isolates errors per PR: it records `earliest_run: null` and an `error` flag, and never fails the file.
   - In duplicate checks, an error on another PR means "not earlier".
   - Cap the API calls per PR. Use the PR files API to find the solution path, then read only the commits that change that path, with a hard cap. Past the cap, the earliest run is "unknown", never earlier.
4. **SEC-04.** `judge_lean.py targets` accepts an optional per-target `kind` in {record, reverify}, uses it, and has a record-mode test. A target it cannot judge produces an error report, so the write job's attempt cap applies.
5. **SEC-05.** `lean-judge.yml` takes a required `main_sha` input. Callers pass the plan's or the base's SHA, and it checks out exactly that ref. Pin `setup-uv` `version: "0.13.4"`.
6. **SEC-06.** Every PEP 723 block of a tool a workflow runs gets `[tool.uv] exclude-newer` equal to the date the verifiers use. Re-pin runner fingerprints.
7. **SEC-07.** `lockdown.py` sets a deployment-branch policy restricting `production` to `main` and verifies it in the read-back. Dry-run only; Phase 7 applies.
8. **SEC-08.** `earlier_lean_report` requires the earlier run's `gate.json` `base_sha` to be an ancestor of the current main. The lead deletes the stale branches in Phase 7.
9. **SEC-09.** Records are written with `allow_nan=False`, and `meta` is copied only after it validates.
10. **SEC-10.** Actor logins may match `^[A-Za-z0-9-]{1,39}\[bot\]$`. Bots are never credited and never count as reviewers.
11. **SEC-11.**
    - `GitHub._request` uses a no-redirect opener. It may follow a redirect only for the artifact-zip download, and then without `Authorization`, to the hosts GitHub uses for blobs.
    - build-deploy exports `artifact-digest` from the build job's upload, and deploy checks it before zipping.
12. **SEC-12.** Allowlist only what is safe and needed. Do not widen anything for convenience.
13. **The real workflows** pass W6 with 0 violations. Every earlier probe in `tests/dev/test_w6_scan.py` still trips its rule. `uv run pytest tests/ci tests/dev tests/lean_judge` passes.

## Report
The rule 10 report, plus a table: finding | fix | test that fails before.
