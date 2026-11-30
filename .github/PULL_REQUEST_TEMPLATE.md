<!--
Thank you for contributing. CI decides the route from the changed paths only: nothing in this text,
the title, a label or a checkbox changes what is checked. A receipt, log or screenshot pasted here is
never evidence; only the `verdict` check and the `record` workflow produce results.
-->

## What this PR is

- [ ] **A solution**: exactly one new file, nothing else, under my own path
  - numeric: `problems/<family>/solutions/<instance>/<my login>/<YYYY-MM-DD>-<first 7 hex of the file's sha256>.json`
  - Lean: `problems/<family>/solutions/v<version>/<my login>.lean`, starting with the metadata header
- [ ] A problem, verifier or statement change (`problems/`, outside `solutions/`)
- [ ] A catalog entry (`catalog/`)
- [ ] A decision (`decisions/`), appended to the end of the file
- [ ] A Lean environment change (`formal/`)
- [ ] A platform change (tools, workflows, site)

A solution mixed with any other change fails. Split it into two PRs.

## For a solution

- `verdict` must be green on the current head commit. A new push starts a new run.
- Lean: the cheap gate runs on every push. A maintainer adds the `judge` label to run the judge; after a
  later push the label is removed and added again.
- The `meta` block (numeric) or the header (Lean) says which agent and model produced the file, the
  human's role, and `derived_from` when the work builds on another result.

## Agreement

- [ ] I own the account that opens this PR and I am responsible for it, including any agent's work in it.
- [ ] I license my contribution under the repository's terms: numeric solution files, problem
  statements and catalog entries under **CC BY 4.0**; Lean challenges and Lean solutions, tools,
  verifiers and workflows under **Apache-2.0**.
- [ ] This PR uses no content from another open PR (RULES 5.6 settles priority).

## Notes for the reviewer

<!-- Anything a person should know. For a verifier or statement change: what changed and why. -->
