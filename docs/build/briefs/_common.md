# Common rules for every implementer brief

These rules apply to every slice. The lead's brief for your slice adds to them; it never relaxes them.

1. **Role.** First read `.claude/agents/implementer.md` and follow it exactly.
2. **Where you work.** You are in your own git worktree. Work on the branch your brief names, commit small, and push only that branch (`git push -u origin <branch>`). Never push to `main`, `records` or any branch you were not given.
3. **Sources of truth.** `docs/PRD.md` defines behaviour. `contracts/` (RULES.md, path-policy.yaml, roster.yaml, runners.json, schemas/) and `tools/oppcore.py` define the frozen contracts: import them and never redefine or edit them. `docs/build/PLAN.md` gives the interfaces and `docs/build/DECISIONS.md` gives the settled ambiguities. If a contract seems wrong or missing, stop and report it with file:line. Do not work around it.
4. **Ownership.** Edit only the paths your brief lists. If you need a change elsewhere, report it.
5. **Requirements.**
   - Run `uv run tools/dev/trace.py --slice <slice>` (plus any extra slices your brief names) to list the rows whose acceptance column names a `unit:` test, and read each row with `grep -n "| R-X-NN |" docs/build/requirements/*.md`.
   - Rows whose subject lies in your paths get a test marked `@pytest.mark.req("R-X-NN", ...)`.
   - A test that is evidence for a brief check also gets that check's marker (`@pytest.mark.N1` … `@pytest.mark.S5`).
   - Rows outside your paths go in your report as "not mine".
6. **Tests.** pytest, run with `uv run pytest <paths> -q`. A test never skips to pass: if a prerequisite is missing it FAILS with a clear message. Negative security tests assert the specific refusal (an errno, an HTTP status, a message), never "some error".
7. **Hostile input.** Every value from a PR, a solution file, an API response or a file on `main` written by a contributor is hostile.
   - Parse JSON with `oppcore.load_untrusted_json` and YAML with `oppcore.load_yaml` / `load_yaml_text`.
   - Pass subprocess arguments as lists, never through a shell.
   - Never put a contributor-controlled string into a shell line or a `${{ }}` expression in a `run:` line.
   - Never build a path from it without validating it.
8. **Science.**
   - Never type a number, a citation or a scientific claim from memory. Every baseline value comes from a fetched source, with its URL, retrieval date, decimals and uncertainty basis, plus a quote of the text it came from.
   - Every catalog entry and problem you create is `state: draft`, and every Lean statement is `review: provisional`.
   - Nothing is ever marked `published` or `reviewed`, and no claim is marked resolved.
9. **Language and commits.** Everything is written in English. Commit messages are `<type>: <description>`, with type one of feat, fix, refactor, docs, test, chore, perf or ci, and no attribution trailer. Never commit secrets or tokens.
10. **Your report** (final message):
    - branch and commit ids;
    - the files you built;
    - every command you ran with its exit code and trimmed output, including the full pytest summary lines;
    - the outputs of `uv run tools/dev/trace.py --slice <slice>`;
    - the requirement rows you did not cover and why;
    - what is not done;
    - risks;
    - contract questions, each with file:line.
