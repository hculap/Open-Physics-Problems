# Slice: lean-env-route. Branch `slice/lean-env-route`

Start only after `slice/sec-fixes` is merged into main. Both slices own `tools/ci.py` and the workflows. Follow `_common.md`. Each fix comes with a test that fails before it and passes after.

## Findings to close
- **E2E-03 (major).** The formal-env route can never pass. `cmd_formal_env_checks` (tools/ci.py) is a stub that always fails, so no `formal/` change, such as a Physlib bump, can ever merge.
- **D-039(f).**
  - Formal bundles ship the shared `formal/comparator.json`. It names the warm-up theorem (`hoLengthSq`), so bundles for every other formal family carry the wrong theorem name.
  - An unpacked bundle is not a buildable lake project: `<family>/formal/lakefile.toml` sits beside `<family>/Challenge.lean`, while the lakefile expects the Challenge and Solution modules next to it.
- **Prefetch scope (lead's contract question).** The judge job builds every formal family's challenge, not only the targeted ones.
- **Judge reason (HANDOVER known gap).** A wrong proof's reason is only `error: Child exited with 1`, without Lean's own message.

## Read
- PRD "Routes of the required check" (the `formal/` row, L592), "Lean track" (L236-L300) and L763-L770.
- RULES 6 (gate, verdict), 9 (Lean) and 12 (CI).
- DECISIONS D-010, D-020, D-023, D-024, D-027, D-030, D-035 and D-039.
- REVIEW rows E2E-03 and SEC-01..03, and the sec-fixes changes on main: the closed-world W6 rules, the job classes, and verdict's use of `needs` outputs.
- `tools/ci.py` (`cmd_formal_env_checks`, `formal_reverify`, `_role_approval`), `.github/workflows/check-pr.yml`, `.github/workflows/lean-judge.yml`, `tools/judge_lean.py`, `tools/build_site.py` (formal bundle, `o.FORMAL_ENV_FILES`), `tools/dev/checks/w6.py`, and `tools/dev/e2e.py` (W3 route cases and the `formal-env` allowlist lines).
- `docs/build/evidence/spike-lean/README.md` and `docs/build/evidence/W7/`.

## You own
- In `tools/ci.py`: the formal-env route (`cmd_formal_env_checks` and any new subcommand it needs) and the Lean judge reason path.
- In `.github/workflows/check-pr.yml`: the formal-env jobs only.
- `.github/workflows/lean-judge.yml`.
- `tools/judge_lean.py`.
- The formal part of the bundle code in `tools/build_site.py`, and `tests/site/test_bundles.py` formal cases.
- `tests/lean_judge/**`, and the formal-env tests in `tests/ci/**`.
- In `tools/dev/checks/w6.py`: the hash list only, for scripts you change.
- In `tools/dev/e2e.py`: the `formal-env` lines of the W3 red-line allowlist only. Remove the stub line.
- `contracts/runners.json` (re-pin when a runner file changes), with a D-024 note in your report.

## Must hold
1. **E2E-03: the formal-env route checks what the PRD names.** The environment builds, the judge fixtures pass in it (the valid proof accepted, the known bad ones rejected), and the re-verification list is produced (PRD L592).
   - The environment is the PR head's `formal/` files: `lean-toolchain`, `lake-manifest.json`, `lakefile.toml` and `comparator.json`. The judge code and the fixtures come from the trusted checkout of main.
   - **Validation before any build.** A trusted step, which runs no PR code, validates the head's environment files and fails closed. The toolchain must be an official `leanprover/lean4:v<semver>` release string. Every manifest package must have its git URL on a fixed allowlist kept in trusted code: Physlib and its pinned upstream dependencies at the URLs on main's manifest. Every `rev` must be a 40-hex commit. No `file:`, local path or extra package is allowed. Test hostile manifests: an unknown host, a path package, a branch name in place of a commit, and an added package.
   - **The build.** The job that builds the environment and runs the fixtures executes PR-named content. It holds `contents: read` only, no secrets and no cache, and its uploads never authorize anything (SEC-01).
   - **The result.** Verdict takes the outcome only from GitHub's `needs.<job>.result`, or from a `needs.<job>.outputs` value that is set by a trusted step *after* the executing steps. An artifact or file that the executing job wrote never authorizes anything.
   - **Approval.** A `lean` roster approval on the head commit is still required (D-027).
   - **Time.** The whole route fits the 30-minute job limit on a hosted runner. Record the measured time.
2. **W3, live.** After your change, the e2e W3 `formal-env` PR shows the environment build and fixtures green. It is red only on the missing `lean` approval. Remove the stub allowlist line in `tools/dev/e2e.py`.
   - Run `uv run tools/dev/e2e.py w3` on your branch's hosted runs if the scenario supports a branch. Otherwise say so and the lead runs it after the merge.
3. **D-039(f): per-family comparator in bundles.**
   - A formal bundle's `comparator.json` is the one the judge would use for that family. Build it through the same function as `judge_lean.py`, single-sourced, not a copy of the shared file.
   - The unpacked bundle is a buildable layout: the files sit where the lakefile expects them, the same layout the judge assembles in its work directory.
   - **Tests:** for each real formal family, the bundle's comparator names that family's theorem. The unpacked layout equals the judge's work-directory layout, compared file by file through the shared function.
4. **Prefetch scope.**
   - In call mode, the Lean judge builds only the challenges of the families in the targets artifact.
   - In fixtures mode, it builds only the fixture families.
   - An untargeted family's `Challenge.lean` is never compiled in that job. Test it.
5. **The judge reason carries Lean's message.**
   - A rejected proof's reason includes the first Lean error lines, at most 20 lines and 2,000 bytes. ANSI codes and control characters are stripped. Paths are relative to the work directory. The reason is escaped for Markdown and HTML wherever it is rendered (step summary, site).
   - The message is solution-controlled text. Test a proof whose error text contains Markdown, HTML, a fake `verdict:` line and 10,000 characters.
6. **Static and suite checks.**
   - W6 reports 0 violations, and every changed multi-line script is in the hash list with its jobs.
   - The full suite passes with `--basetemp` in your scratchpad.
   - `uv run tools/dev/accept.py --only W6,W7,C2` passes locally where the host allows it. Report what it printed.

## Report
Use the format in `_common.md`. Include the hosted run URLs for the formal-env PR and for the W7 fixtures run on your branch, the measured route time, every runner fingerprint you re-pinned, and every question about the contract.
