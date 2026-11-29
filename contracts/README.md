# Contracts

Frozen at Phase 2 (PRD Step 0). Change only through `docs/build/DECISIONS.md` plus a reviewer's confirmation, then re-run every dependent slice.

| File | What it fixes |
| --- | --- |
| `RULES.md` | outcomes, claims, publication states, scientific statuses, identities (`spec_id`, `policy_id`, `env_id`, `run_id`, submission hash), file paths, records layout, in-effect and pending rules, comparison policy, priority and `first_seen`, routes and `verdict`, index rules, Lean header |
| `path-policy.yaml` | the machine-readable route policy the gate reads from `main` |
| `schemas/problem.schema.json` | `problem.yaml` |
| `schemas/baseline.schema.json` | baseline files (published and recomputed kept apart) |
| `schemas/catalog.schema.json` | catalog entries |
| `schemas/solution.schema.json` | numeric solution file envelope |
| `schemas/judge-output.schema.json` | the data an isolated judge job hands to a writing job |
| `schemas/record.schema.json` | verification records on `records` |
| `schemas/manifest.schema.json` | `specs/<spec hex>.json` on `records` |
| `schemas/decision.schema.json` | `decisions/` files |
| `schemas/receipt.schema.json` | local diagnostic receipts |
| `schemas/leaderboard.schema.json` | `leaderboard.json` |
| `schemas/problems-index.schema.json` | `problems.json` |

Reference implementation of the identity and policy rules: `tools/oppcore.py`. Executable fixtures: `tests/contracts/`.
