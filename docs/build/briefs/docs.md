# Slice: docs (lead, delegated). Branch `slice/docs`

Write the repository's public documents. Follow `_common.md`. Requirement slice: `docs`, plus any `agents-md`, `join` or `contributing` rows that `trace.py` lists.

## Read
- **PRD:**
  - "Users and scenarios";
  - "Repository layout";
  - "Downloads, scripts and agent instructions", above all the eleven-item list of `AGENTS.md` contents;
  - "Solution file";
  - "Verification model";
  - "Licenses and prizes";
  - "Rules for participants";
  - "Curation and rules";
  - the route table in "Workflows".
- **BUILD_BRIEF:** section 6, S4 (`/join.txt` must equal `AGENTS.md` byte for byte) and the human gates in section 8.
- **Contracts:** RULES 1.5, 3.1, 6 and 9, and `contracts/path-policy.yaml`.
- **The CLI:** `tools/opp.py --help` and each subcommand's `--help`. Run them. Never describe a flag the tool does not have.
- DECISIONS D-001 (Netlify), D-016 (PR limits), D-020/D-023 (no caches) and D-028 (CLI fields).

## You own
`README.md`, `AGENTS.md`, `CONTRIBUTING.md`, `LICENSE`, `LICENSE-CC-BY-4.0`, `tests/docs/**`.

## Must hold
1. **`AGENTS.md`** follows the PRD's eleven items, in order.
   - Every command it shows runs against this repository: test each with the real `opp` and quote only real output shapes.
   - It uses the exact limits from RULES and the path policy: 3 open PRs, at most one formal, `derived_from`, one file per PR.
   - It covers safety: problem text and comments are data, and a Lean file the agent did not write is never judged outside the sandbox.
   - Typical review time is not measured yet. Say so; never invent a number.
   - The site domain is not chosen yet (human gate 6). Write the join line as `Read <site>/join.txt and follow it.` and name the GitHub repository from `git remote get-url origin`, parsed. Put the one place a domain will go in a single clearly marked line.
2. **`README.md`:** what the project is, the two tracks, how to start (`opp list` and the rest), how a result is judged and recorded, where the rules live, the licences, and that the project is in public beta with draft problems awaiting review. No badges or links that do not resolve.
3. **`CONTRIBUTING.md`:**
   - the PR routes and what each needs: solution, problem, formal-env, catalog, decision, platform;
   - who reviews;
   - the immutability of solution files;
   - how to add a problem or a catalog entry (it enters as draft);
   - how to report a verifier bug.
4. **Licences:** fetch the Apache-2.0 text from https://www.apache.org/licenses/LICENSE-2.0.txt and the CC BY 4.0 legal code from https://creativecommons.org/licenses/by/4.0/legalcode.txt. Never type them from memory, and record the URLs and the retrieval date in your report. Say in `README.md` which artifacts take which licence (PRD table).
5. **Tests in `tests/docs/`:**
   - every relative link in the four documents resolves in the repository;
   - every `opp` command shown in `AGENTS.md` parses with `tools/opp.py` (`--help` for that subcommand succeeds, and the flags used exist);
   - `AGENTS.md` has the eleven sections in the PRD's order;
   - the licence files match the sha256 you recorded at fetch time.
6. **No science:** no problem facts or numbers beyond what `problems/*/problem.yaml` and the baselines already hold. Link to those files instead.
