# Slice: cli (Workstream A). Branch `slice/cli`

Build `tools/opp.py`, the one command-line tool a solver's agent uses, from a fresh clone with only `uv` installed. Follow `_common.md`. Requirement slice: `cli`.

## Read
- PRD: "Downloads, scripts and agent instructions" (Lean support at launch, Agent protocol), "Users and scenarios", "Solution file", "Verification model" (authoritative and diagnostic runs).
- BUILD_BRIEF section 6, checks C1 and C2.
- RULES sections 1.1 (exit codes 0/1/2/3), 2, 3.1, 6 and 8.
- PLAN sections 2.2 and 2.3.
- contracts/schemas/receipt.schema.json.

## You own
`tools/opp.py`, `tests/cli/**`.

## Commands
- `opp list`: the grouped list from the problems on the clone. Drafts are excluded unless `--drafts`; self-tests never appear.
- `opp show <id>`
- `opp get <id> [--dir D]`: writes the statement, schema, starter and verifier copy.
- `opp setup [--lean]`
- `opp new <id> --agent A --model M --human-role R [--derived-from X]`: creates a solution file at the exact contract path, with the date, login from `--login` or `gh api user`, and h7 computed after writing.
- `opp verify <file> [--unsandboxed]`:
  - **Numeric:** runs `judge_numeric.run_numeric` locally with kind `pr-check`, writes a receipt valid against receipt.schema.json with `run_id: local-<16 hex>`, and exits 0 accepted, 1 rejected, 2 error, 3 inconclusive.
  - **Lean:** always inside the sandbox. Where Bubblewrap cannot start, refuse with a clear message and exit 2. `--unsandboxed` labels the receipt `unsandboxed: true` and prints a warning that the agent protocol forbids it for files the agent did not write.
- `opp submit <file>`: prints the exact `gh` commands to fork, branch, add the one file and open the PR, with a title that is safe (no interpolation). Running them is `--run`, and that is never the default.
- `opp check-pr [--base main]`: runs the gate locally on the working tree's diff with `oppcore.classify` and the base's path policy, and prints the route and the message.

## Interfaces you call
`judge_numeric.run_numeric` (slice numeric-judge; it may land after you, so code against PLAN 2.2) and `judge_lean.run_lean` (slice lean, later). When either is missing, `opp verify` exits 2 with "this judge is not installed yet". It never fakes an outcome.

## Tests
`tests/cli/`:
- C1 at unit level: in a temp dir, clone this repo with `git clone --no-hardlinks <repo>`, then run every command, with exit codes 0, 1, 2 and 3 each shown on self-test fixtures. Mark C1.
- C2: sandbox refusal, simulated by pointing the bwrap path at a missing binary through an env var that only tests use; the `--unsandboxed` label. Mark C2.
