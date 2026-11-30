# Slice: formal-shortlist (Workstream C). Branch `slice/formal-shortlist`

Conformance finding CONF-04. The PRD asks for "the challenge shortlist and its first reviewed statements" (Workstream C, L947). Reviewing is human gate 3. You deliver the shortlist and draft, `provisional` statements that a Lean reviewer can read. Follow `_common.md`.

## Read
- PRD "Lean track", the Physlib row of the family table (L811: "Each candidate goes on a shortlist with its declaration, imports, missing work, upstream revision and reviewer") and "Launch problem set" (formal: 3 to 5 challenges and a warm-up).
- `formal/` (the pinned environment: `lean-toolchain`, `lakefile`, `lake-manifest.json`, `Challenge.lean`) and `problems/selftest-lean/`, which is the shape of a formal family.
- `tools/judge_lean.py`: the gate, the banned tokens and `solution_template`.
- DECISIONS D-027.
- The lean slice's shortlist, below. It was made from a Physlib clone at `7d983883c51c3b2519026b9fff4a1d9d6bc44ad2`. Re-verify every line against the Physlib revision pinned in `formal/lake-manifest.json`, which may differ, by fetching the files at that revision through the GitHub API or a clone.

## You own
`formal/SHORTLIST.yaml`, `formal/README.md` (create or extend), `problems/<new formal families>/**`, and `tests/formal/**`.

## Must hold
1. **`formal/SHORTLIST.yaml`.** One entry per candidate, with these fields:
   - `id`;
   - `declaration`: the file, line and the TODO or statement text quoted verbatim;
   - `upstream`: the repo, revision and link with line;
   - `imports`;
   - `existing`: the related declarations that exist;
   - `missing_work`;
   - `kind`: proof or formalize;
   - `status`: candidate;
   - `reviewer: null`.
   
   Include the lean slice's seven candidates, the stale one marked `excluded` with its reason, and any more you find on the Physlib to-do list (https://physlib.io/todo) at the pin. Each must carry a fetched source. Never write a claim about the mathematics beyond what the source says.
2. **Draft formal families.** Make three to five of them, plus no new warm-up, since `selftest-lean` already covers the warm-up role. Pick only candidates whose statement exists in Physlib at the pin, or can be stated using only declarations that exist there, so the challenge is a faithful transcription and not a new conjecture.
   - Each family: `problem.yaml` (`state: draft`, `statement.review: provisional`, `track: formal`), `statement.md`, `Challenge.lean` (`theorem … := by sorry` in the challenge only) and `starter/template.lean` from `judge_lean.solution_template`.
   - Each challenge compiles against the pinned environment: run `lake build` or the judge's prefetch and gate locally, with a toolchain installed into your scratch area only. Record the build output.
   - No proofs are required, and you never mark anything reviewed.
3. **Tests in `tests/formal/`:**
   - the shortlist validates (fields, revisions, links of the form `…/blob/<40 hex>/<path>#L<n>`);
   - each family is draft and provisional;
   - each `Challenge.lean` passes the judge's header and banned-token gate in challenge mode;
   - the template is byte-identical to `solution_template`.
4. If fewer than three candidates can be transcribed faithfully at the pin, make fewer and say why. That is a deviation for the handover, not a reason to invent statements.

## Report
The rule 10 report, plus the shortlist table and, for each family, the `lake build` command, exit code and timing.
