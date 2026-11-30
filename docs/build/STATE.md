# Build state

Re-read this file, PLAN.md, DECISIONS.md, REVIEW.md and HANDOVER.md after any context compaction.

- **Phase:** 7 (launch), final. The build is done; what is left needs a person (HANDOVER section 2).
- **Mode:** production. The repository `hculap/Open-Physics-Problems` is public and under the single-maintainer lock-down (D-041): `main` requires the `verdict` check and a code-owner review for everyone but the administrator; `records` takes no force push and no deletion, for everyone.
- **Site:** https://open-physics-problems.netlify.app/ (Netlify site `open-physics-problems`, D-001, D-036), redeployed by `record` and `build-deploy` on every push to `main` and hourly.

## Done
- **Phases 0–3:** requirements (1,220 rows), contracts frozen at the Phase 2 exit and amended only under D-024, D-030, D-033 and the RULES 5.6 amendment (021ffba), plumbing and Lean spikes.
- **Phase 4:** every slice merged (step0-fixtures, index, thomson, cli, site, docs, catalog, lean, workflows, landing, e2e, formal-shortlist and their follow-ups).
- **Phase 5:** conformance rounds 1–5, security review and re-reviews SR2–SR9 (then integrity checks only, D-052), red team (fixtures in `tests/redteam`), design critic (tracks chosen, D-037). REVIEW.md has no open blocker or major finding.
- **Publication (D-040):** Thomson (8 instances), 4 formal families and 23 catalog entries published with `published_by` naming hculap and D-040, after the agent source check in `docs/build/evidence/content-check/`; 2 catalog entries stay draft (HANDOVER section 6). Nothing is `reviewed` or `resolved`; every Lean statement is `provisional`.
- **Phase 6:** the final e2e record ran on main 8570ab0 to c917751 (2026-11-30, 21:37–23:21 UTC): I3, W3, W1, W2, lean, W4, W5, W7, W8 all pass; `trusted_sha256` sha256:8ee52f08…e30f on all nine files; `accept --only W1,W2,W3,W4,W5,W7,W8,I3` 8 PASS. Run URLs are in `docs/build/evidence/<check>/e2e*.json` and HANDOVER section 1.
- **Phase 7:**
  - secret scan of every ref (gitleaks v8.28.0, 641 commits with text and the PRD text: no leaks) and of the issue, PR, review and comment text (no leaks, no private markers): `docs/build/evidence/phase7/`;
  - the repository made public; `lockdown.py --apply --profile single-maintainer` with read-back; W10;
  - the final fresh-clone `accept.py --all` by a verifier with a fresh context.

## Left for a person (HANDOVER section 2)
- Gate 1 (W9): an outside account opens a solution PR from a fork and it goes through the loop.
- Gate 2: an organization, a CODEOWNERS team and a second maintainer (a user-owned repository cannot have them).
- Gates 3, 4, 8: a person reads the verifiers, the Lean statements and the catalog; reviewers are named.
- Gate 5: permissions from the data sources.
- Announcing the launch.

## Watch after launch
- An alert issue `record write stopped: …` means a record run held back an instance (D-049, SR5-01); HANDOVER section 3 has the recovery.
- A platform PR can go red when a cited source page is down (E2E-12, D-052); re-run it.
