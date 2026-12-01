# Acceptance

Written by `uv run tools/dev/accept.py`. This file depends only on the statuses. Per check, the committed
evidence (commands, exit codes, evidence lines, GitHub run URLs) is `docs/build/evidence/<id>/result.md`;
the raw log with commit id and timestamp is `docs/build/evidence/<id>/run.log`.

| id | check | where | status | evidence |
| --- | --- | --- | --- | --- |
| N1 | Scoring is right (exact configurations N=2,3,4,6; enclosures contain 1/2, sqrt3, 3sqrt6/2, 6sqrt2+3/2) | local | PASS | [result](evidence/N1/result.md) |
| N2 | Invalid objects are rejected, with the reason | local | PASS | [result](evidence/N2/result.md) |
| N3 | Closeness is not equality (antipodal, close-but-distinct, one real inconclusive) | local | PASS | [result](evidence/N3/result.md) |
| N4 | Hostile input is safe (size, huge literal, NaN/Infinity, nesting, duplicate keys, encoding) | local | PASS | [result](evidence/N4/result.md) |
| N5 | Determinism and purity (identical bytes, network off, writes nothing) | local | PASS | [result](evidence/N5/result.md) |
| N6 | The comparison policy (just inside/outside margin; platform record without literature claim) | local | PASS | [result](evidence/N6/result.md) |
| N7 | Enclosures can be trusted (second interval library agrees on every fixture) | local | PASS | [result](evidence/N7/result.md) |
| N8 | Baselines are real (re-fetched from source; date, decimals, uncertainty basis present) | local | PASS | [result](evidence/N8/result.md) |
| C1 | The solver loop works from nothing (clone, list, show, get, new, verify exit 0/1/2/3, check-pr) | local | PASS | [result](evidence/C1/result.md) |
| C2 | Lean never runs unsandboxed by accident (sandboxed verify, refusal, --unsandboxed receipt) | local | PASS | [result](evidence/C2/result.md) |
| W1 | A solution PR gets its verdict (self-test PR, verdict succeeds on head commit) | remote | PASS | [result](evidence/W1/result.md) |
| W2 | A verdict belongs to one revision (new commit invalidates; Lean label re-applied) | remote | PASS | [result](evidence/W2/result.md) |
| W3 | The routes (catalog, decision, verifier, formal/, platform; mixed fails with split message) | remote | PASS | [result](evidence/W3/result.md) |
| W4 | No free pass (skipped, cancelled or wrong-revision judge run fails verdict) | mixed | PASS | [result](evidence/W4/result.md) |
| W5 | The record pipeline (squash-merge, read-only judge token, record at contract path, first_seen, both commit ids deployed) | remote | PASS | [result](evidence/W5/result.md) |
| W6 | Workflows are safe by construction (static scan) | local | PASS | [result](evidence/W6/result.md) |
| W7 | The Lean judge is real (hosted runner: valid accepted, 3 bad rejected, credential unreadable, trusted inputs immutable, times) | remote | PASS | [result](evidence/W7/result.md) |
| W8 | Audits add and never overwrite (error/inconclusive keep acceptance, shown; nothing revoked) | mixed | PASS | [result](evidence/W8/result.md) |
| W9 | An outsider can contribute (fork, PR, first-run approval, verdict, review, merge, record, site) | remote | HUMAN | [result](evidence/W9/result.md) |
| W10 | The repository is locked down (auto-merge off, squash only, verdict required, code-owner review, stale dismissed) | remote | PASS | [result](evidence/W10/result.md) |
| I1 | The index is reproducible (two builds, identical tables, both commits named) | local | PASS | [result](evidence/I1/result.md) |
| I2 | Credit does not depend on review order (and the tie-break) | local | PASS | [result](evidence/I2/result.md) |
| I3 | Specification changes behave (version bump on self-test: old kept, new spec_id, pending then re-verified; manifest rebuild; site-only change) | mixed | PASS | [result](evidence/I3/result.md) |
| I4 | Records are append-only (no file under records/ or specs/ ever modified or deleted) | local | PASS | [result](evidence/I4/result.md) |
| S1 | The site reads records and runs no judge (full build < 5 min, judges unavailable) | local | PASS | [result](evidence/S1/result.md) |
| S2 | The landing delivers (3 viewports, animates, reduced motion still, complete without JS, no console errors, no third-party requests, AA) | local | PASS | [result](evidence/S2/result.md) |
| S3 | It is fast (page weight, script size, frame time, paused when hidden) | local | PASS | [result](evidence/S3/result.md) |
| S4 | Published data is consistent (links resolve, join.txt == AGENTS.md, JSON and feed validate, drafts outside counters) | local | PASS | [result](evidence/S4/result.md) |
| S5 | It is live (deployed /, /problems/, a problem page, /join.txt, data files; self-test page shows W5 record) | remote | PASS | [result](evidence/S5/result.md) |

`ACCEPTANCE: PASS`
