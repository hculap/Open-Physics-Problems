# Slice: lean (Workstream C). Branch `slice/lean`

Build the production Lean judge from the spike recipe, the Lean self-test family and the reusable judge workflow. Follow `_common.md`. Requirement slice: `lean`, plus `lean-judge` and `formal` rows if `trace.py` lists them.

## Read
- PRD:
  - "Verification model" (the Lean track);
  - "Keeping the Lean judge from eating that capacity";
  - "Downloads, scripts and agent instructions" (Lean support at launch);
  - "Launch problem set" (Physlib to-do theorems);
  - "Solution file" (the Lean header);
  - Risks.
- BUILD_BRIEF section 6, W7, and section 8, gate 3 (reading Lean statements is human).
- RULES 1.5 (Lean codes), 2.3, 8 (Lean header), 11 (runner id `opp-judge-lean/1`), 12 (no cache).
- PLAN 2.3, 2.7 (judge hand-off) and 4 (`problems/selftest-lean/`).
- DECISIONS D-017 (track switch), D-020.
- **The spike:**
  - `docs/build/evidence/spike-lean/README.md`, including its "What a production lean-judge job must copy" list and its problems found;
  - `spike-lean.yml.txt`, the spike workflow;
  - `formal/` and `tests/lean/` as committed on main.

## You own
`tools/judge_lean.py`, `tests/lean_judge/**`, `tests/lean/**`, `formal/**`, `problems/selftest-lean/**`, `.github/workflows/lean-judge.yml`.

## Must hold
1. **`run_lean(repo, problem_id, solution_path, kind, sandbox=True, *, head_sha=None) -> dict`** returns a judge-output dict valid against the schema, with runner `opp-judge-lean/1`. Steps:
   - The cheap gate (PLAN 2.3 banned tokens, plus everything the spike showed the comparator accepts, such as `#eval`, `run_cmd` and IO). It returns `rejected`/`gate` with the token named.
   - The header (`oppcore.parse_lean_header` with family and version). It returns `rejected`/`header`.
   - `lake comparator --paranoid` inside Bubblewrap. Exit 0 is the only acceptance. Otherwise the result is `rejected`/`comparator` with the comparator's `error:` line, never inferred from text the solution can print. A sandbox that cannot start gives `error`/`sandbox`. A timeout gives `inconclusive`/`budget`.
   - `sandbox=False` exists only for `opp verify --unsandboxed`, and its receipt says so.
   - The runner copies exactly one `Solution.lean` into a fresh copy of the trusted project and never reuses `.lake` between submissions.
2. **`problems/selftest-lean/`**: the warm-up challenge (`hoLengthSq`) as a formal self-test family. It has `selftest: true`, `state: draft` and `review: provisional`, its `problem.yaml` validates, and `Challenge.lean` is the formal project's challenge. Keep one source of truth for the Lean version and assert agreement everywhere it appears (`formal/lean-toolchain`, the workflow, the tarball sha256).
3. **`.github/workflows/lean-judge.yml`**, per PLAN 2.7:
   - `permissions: {}` at the top and `contents: read` on the job; no secrets; `persist-credentials: false`; actions pinned by SHA (reuse the spike's pins); `timeout-minutes`; and only the actions W6 rule R11 allows. Run `uv run tools/dev/checks/w6.py .github/workflows` and show 0 violations for your file.
   - From the spike: free disk before the prefetch; bubblewrap 0.12.0 from the sha256-pinned source tarball, with the per-binary AppArmor userns profile and the before/after smoke test as a hard gate, never lowering the sysctl; the root-owned pinned Lean tarball; a trusted `lake exe cache get` before any solution file exists; a trusted `COMPARATOR_BWRAP` wrapper that logs each sandbox command line; and `--paranoid` on every comparator call.
   - `workflow_dispatch` (no inputs that reach a shell) judges the five `tests/lean/` fixtures through `run_lean` and asserts their outcomes. This is the W7 evidence on the production path. Push at most 4 times that trigger hosted runs, and record every run URL.
4. **Tests.** Unit tests in `tests/lean_judge/` for the cheap gate (every banned token, and evasions such as comments, strings, unicode escapes and `set_option`), the header and the outcome mapping, using recorded comparator exits from the spike logs, never a fake acceptance. Mark W7 only on tests that execute the real comparator. The local machine is aarch64 with apt bwrap 0.9.0, so a local comparator run is diagnostic, not evidence.
5. **No science.** Do not add any Physlib to-do theorem as a family in this slice. Report a shortlist of candidates, each with its fetched URL and declaration, in your report only. Admitting them is gate 3.

## Not yours
`check-pr.yml`, `record.yml` and `audit.yml` call your reusable workflow; the workflows slice builds them. `tools/opp.py` Lean parts: send a patch description in your report.
