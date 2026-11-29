# Build state

Re-read this file, PLAN.md and DECISIONS.md after any context compaction.

- **Goal turn:** 1 of 300
- **Phase:** 0 Bootstrap — exit check: environment report committed with missing capabilities listed.
- **Mode:** build mode (main unprotected; lead may push to main).

## Done
- Phase 0: environment report (`evidence/env/`), subagent roster (`.claude/agents/`), `.claude/settings.json` (`worktree.baseRef: head`), `.gitignore`, this skeleton.

## Running
- none

## Next three steps
1. Phase 1: split the PRD among parallel analysts; merge into REQUIREMENTS.md.
2. Phase 1 exit: fresh-context analyst confirms coverage.
3. Phase 2: PLAN.md, frozen contracts under `contracts/`, Step 0 fixtures, `tools/dev/accept.py --list`.

## Open questions for Szymon (non-blocking)
- Netlify deploy token for `build-deploy` (see DECISIONS D-001).
