# Build state

Re-read this file, PLAN.md and DECISIONS.md after any context compaction.

- **Goal turn:** 11 of 300
- **Phase:** 4, parallel implementation, closing. Every wave 1 and 2 slice is merged except landing (running) and the cli follow-up. Phase 5 reviews come next.
- **Mode:** build mode. Main is unprotected and the lead may push to it.

## Done
- **Phase 0:** environment report, subagent roster, settings.
- **Phase 1:** 1,220 requirement rows; coverage confirmed (D-013).
- **Phase 2:**
  - contracts, schemas, oppcore, the Step 0 fixtures F1–F10;
  - four re-review rounds (REVIEW P2*, P2R*, P2R2*, P2R3*, P2R4*);
  - the W6 scan is closed-world since 18e854f;
  - DECISIONS D-001..D-030.
- **Phase 3:**
  - plumbing spike PASS;
  - numeric judge;
  - Lean spike (run 46324481685).
- **Phase 4, merged:**
  - step0-fixtures, index, thomson, cli, site, docs, catalog;
  - lean (hosted W7 run 46333436457, 11 passed);
  - workflows (smoke runs 46335407107, 46335407162 and 46335407170).

## Running
- Implementers: landing, cli-followup.
- Phase 5: conformance reviewer, security reviewer (including the W6 grammar), red team.

## Next three steps
1. The cli follow-up slice, then Phase 5 reviews: conformance, security, red team and the fifth contract re-review.
2. Phase 6 self-test PRs (W1–W5, W8, I3), the reference job for the Thomson baselines, and the Lean self-test (W7) from main.
3. Phase 7 lock-down, HANDOVER.md, and the final fresh-clone verifier run.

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
