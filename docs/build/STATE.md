# Build state

Re-read this file, PLAN.md, DECISIONS.md and REVIEW.md after any context compaction.

- **Goal turn:** 25 of 300
- **Phase:** 5 review fixes in progress; Phase 6 live checks wired and run once (stale since). Main is green at b68db5d (61ca83c full suite: 1908 passed, 4 strict xfail).
- **Mode:** build mode. Main is unprotected and the lead may push to it.
- **PAUSED (2026-11-30 ~04:20 UTC):** the account hit its weekly usage limit; it resets **Dec 1, 7pm Europe/Warsaw**. Every running subagent stopped mid-task. Resume each by SendMessage to its agent id (it keeps its context), not a new agent.

## Done
- **Phases 0–3** as before (requirements 1,220 rows; contracts frozen at the Phase 2 exit, later amended under D-024/D-030/D-033; plumbing and Lean spikes).
- **Phase 4, merged:** step0-fixtures, index, thomson, cli, site, docs, catalog, lean, workflows, landing (b7023c4), cli-followup (0345a00), trace-coverage (05acc27), e2e (6e51a8d), formal-shortlist (4f84e21).
- **Phase 5 reviews done:** conformance (CONF-01..22), security (SEC-01..12), red team (RT-01..04, fixtures in tests/redteam as strict xfail), design critic (DC-01..07, critic.yaml: tracks > orbits > lensing).
- **Phase 6, run once live:** W1 W2 W4 W7 W8 I3 PASS at b53ba87 (e2e.json under docs/build/evidence/), W3 W5 W10 FAIL, W9 HUMAN. All stale against current main; rerun after sec-fixes in the order in the e2e report (i3, w1, w2, lean, w4, w3, w5, w8, w7).
- **Hosted Lean judge with the 4 draft formal families:** run 46350864381, success, 14 min (job limit 30).
- **Every accept check is wired**; S5 FAILs until a site is deployed (OPP_SITE_URL, Netlify secrets).

## Paused subagents (resume with SendMessage after the reset)
| slice | agent id | worktree | branch state | owns |
| --- | --- | --- | --- | --- |
| sec-fixes | ac378c1224b3e806d | .claude/worktrees/agent-ac378c1224b3e806d | 14 commits pushed to origin/slice/sec-fixes (75d28cf), 1 dirty file | SEC-01..12, RT-01/02/04, E2E-01/02/04/05, R-E-32, R-D-253 lockdown |
| site-followup | a992b8920ed0d5abe | .claude/worktrees/agent-a992b8920ed0d5abe | pushed origin/slice/site-followup (b6d2750), 3 dirty files | CONF-02/03/08/09/12/18/22, RT-03, D-034 d/e, R-F-93, R-D-199, R-A-68, R-D-94/101, R-D-69 |
| landing-polish | a8b3719b6fca6d0d4 | .claude/worktrees/agent-a8b3719b6fca6d0d4 | no commits, 7 dirty files | DC-01..07, default variant tracks, R-F-52 |
| contracts-followup | a272816d3b2728019 | .claude/worktrees/agent-a272816d3b2728019 | no commits, 3 dirty files | schema rows, human decision format, freeze commit (D-035 text), R-E-31, R-E-90, R-A-13, R-D-253 docs, R-B-66/67, R-E-167 |

## Next steps after the reset
1. Resume the four slices; merge each as it reports (suite on a committed tree, `--basetemp` in the scratchpad).
2. New slice `lean-env-route` after sec-fixes: E2E-03 (the formal-env route can never pass), and prefetch scope (build only targeted formal families).
3. Fresh re-reviewers on every fix (security, conformance, design critic on the new captures).
4. Rerun the e2e scenarios on the final main; dispatch the reference chain for the 8 Thomson instances (CONF-07; copying into baselines needs a scientific reviewer, gate 8).
5. Phase 7: lockdown.py --apply with read-back, HANDOVER.md, fresh-clone verifier run.

## Open questions for Szymon
- **Netlify: done 2026-11-30 with Szymon's OK (option A).** Site `open-physics-problems` (https://open-physics-problems.netlify.app/, site id 4aea5b88-3f83-46af-917d-6096a9d42052) on the hculap account; `production` secrets NETLIFY_AUTH_TOKEN (the CLI login token) and NETLIFY_SITE_ID; repository variable OPP_SITE_URL; `production` restricted to `main` (SEC-07, applied by API, lockdown.py must still verify it). First deploy: run 46371253161 (snapshot, build, deploy all success). S5 PASS.
- **Gate 7:** the landing variant (critic recommends tracks).
- **Gate 8:** a scientific and a Lean reviewer, needed for any problem-route merge (D-035 e).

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
