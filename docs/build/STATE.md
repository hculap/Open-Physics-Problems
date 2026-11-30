# Build state

Re-read this file, PLAN.md and DECISIONS.md after any context compaction.

- **Goal turn:** 5 of 300
- **Phase:** 4, parallel implementation, wave 1. Phase 2 contracts are frozen at 221b1f1, with the re-review of that commit running.
- **Mode:** build mode. Main is unprotected and the lead may push to it.

## Done
- **Phase 0:** environment report, subagent roster, settings.
- **Phase 1:** 1,220 requirement rows; coverage confirmed (D-013).
- **Phase 2:**
  - contracts, schemas, oppcore, and the Step 0 fixtures F1–F10;
  - the plan/contract review (REVIEW P2-01..P2-21);
  - fixes in 9dbc7ff, re-reviewed (12 closed, 7 partial);
  - the partial remainders and P2R-01..P2R-11 fixed in 221b1f1;
  - DECISIONS D-001..D-021.
- **Phase 3:**
  - plumbing spike PASS (`evidence/spike-plumbing/`);
  - numeric judge merged (8fdd345), with checks N1–N5 and N7 PASS locally (`evidence/N*/`);
  - Lean spike demonstrable on ubuntu-24.04 (`evidence/spike-lean/`, run 46324481685).

## Running
- **Implementers:**
  - wave 1: workflows, index, cli, thomson, lean (one worktree each);
  - step0-fixtures, rebasing onto the current contracts.
- **Reviewer:** second re-review of 221b1f1.

## Next three steps
1. Merge wave 1 in dependency order (step0-fixtures → index; cli; thomson; workflows; lean), running the fast checks after each merge.
2. Wave 2: catalog, site, then landing, and docs (README, AGENTS.md, CONTRIBUTING, LICENSE).
3. Phase 5 reviews, then the Phase 6 self-test PRs (W1–W5, W8, I3) and the Lean self-test (W7).

## Open questions for Szymon (non-blocking)
- **Netlify:** the repo secrets `NETLIFY_AUTH_TOKEN` and `NETLIFY_SITE_ID` for `build-deploy` (DECISIONS D-001). S5 stays FAIL without them.

## Known deviations (go to HANDOVER)
- **D-020:** no caches in jobs that run submission code, stricter than the PRD.
- **Spike leftovers:**
  - R-C-123 (read-only `.lake/packages`) is not built;
  - R-A-179 (judge user without sudo) is not shown, though the sandbox sets NoNewPrivs;
  - R-A-178 uses a trusted prefetch.
- **D-021:** the recomputed reference needs a backing `reference` record.
- **D-022:** record paths carry `<p12>`, and reference records live in a `reference/` folder (PRD L362).
- **D-023:** no cache in any workflow, enforced by an action allowlist.
- **D-026:** the Thomson baselines read the CCD table as truncated, not rounded (the PRD example says rounded).
- **D-027:** formal families need a Lean approval as well.
- **D-028:** `opp get` has no bundle download (R-D-86, R-D-117).
