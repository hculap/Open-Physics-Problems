# Build state

Re-read this file, PLAN.md and DECISIONS.md after any context compaction.

- **Goal turn:** 2 of 300
- **Phase:** 1 Analysis (exit check running) overlapping 2 Planning/contract freeze and 3 Hard paths.
- **Mode:** build mode (main unprotected; lead may push to main).

## Done
- Phase 0: environment report (`evidence/env/`), subagent roster (`.claude/agents/`), `.claude/settings.json`, `.gitignore`.
- Phase 1: six analyst slices `requirements/R-A..R-F.md` (1,220 rows) merged into `REQUIREMENTS.md`.
- Phase 2 (draft, not yet frozen): `contracts/` (RULES, path policy, schemas), `tools/oppcore.py` + 48 unit tests, Step 0 fixtures F1–F10 (`tests/contracts/test_step0_fixtures.py`), `tools/dev/accept.py --list` (29 checks), PLAN.md, DECISIONS D-001..D-012.
- Phase 3: GitHub plumbing spike PASS on same-repo PR (`evidence/spike-plumbing/README.md`; run 46320155900, PR #1).

## Running
- Coverage analyst (Phase 1 exit check).
- Numeric-judge implementer (worktree, branch `slice/numeric-judge`).
- Lean comparator research agent (recipe for the Lean spike).

## Next three steps
1. Phase 1 exit: act on coverage gaps; Phase 2 exit: fresh-context review of PLAN + contracts, freeze.
2. Lean spike on a hosted runner (`spike/lean`) from the research recipe.
3. Merge numeric-judge after review; start Phase 4 slices.

## Open questions for Szymon (non-blocking)
- Netlify deploy token and site id for `build-deploy` (DECISIONS D-001), as repo secrets `NETLIFY_AUTH_TOKEN` and `NETLIFY_SITE_ID`.
