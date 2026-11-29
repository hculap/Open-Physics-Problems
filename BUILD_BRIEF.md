# Build brief: Open Physics Problems

This file tells the implementing agent how to build and verify the product specified in `docs/PRD.md`. The PRD says what to build. This brief says how to work, what "done" means and how to prove it.

## 0. Launch (for the human)

1. Put the PRD in the repository as `docs/PRD.md` and this file as `docs/BUILD_BRIEF.md`. Commit and push both.
2. Check the tools: Claude Code v2.1.139 or later, `git`, `uv`, and `gh` signed in with admin rights on the repository and the `workflow` scope.
3. Optional and worth it: export `OPP_E2E_OUTSIDE_TOKEN` with a token of a second GitHub account. With it the agent runs the fork tests itself. Without it they stay on your list.
4. Start `claude` in the repository root, switch to auto mode (a goal does not change the permission mode), and paste the goal below as one line.

```text
/goal Build and verify the product specified in docs/PRD.md by following docs/BUILD_BRIEF.md: its rules, phases, subagent roster and reporting contract. The goal is met only when all of the following are shown in this conversation. (1) A verifier subagent with a fresh context ran `uv run tools/dev/accept.py --all` on a fresh clone of the final commit of main, and its complete output is shown: every check from section 6 of the brief is listed, each is PASS, or HUMAN for a gate on the closed list in section 8 of the brief, or FALLBACK for the Lean judge under the PRD's own fallback, the last line is `ACCEPTANCE: PASS` and the exit code is 0. (2) `git status --short` prints nothing and `git log origin/main -1 --oneline` matches the commit that was verified. (3) docs/build/REVIEW.md is shown with no open blocker or major finding. (4) docs/build/HANDOVER.md is shown: the PRD's launch gates with status and evidence, exact steps for every HUMAN gate, every deviation from the PRD, and the landing variants to choose from. These constraints hold all the way: auto-merge is never enabled; no workflow uses pull_request_target; no job that executes submission code holds write or publish permission; no check is PASS without an executed command or a GitHub run URL stored under docs/build/evidence/; no acceptance check is removed, weakened or moved to HUMAN outside the closed list; no scientific content is invented and nothing is marked published or reviewed by an agent. End every turn with the STATUS block from section 9 of the brief. If the only work left needs a person, print `BLOCKED: <what and why>`, write the handover and stop. Otherwise stop after 300 turns.
```

To run it headless instead, pass the same line to `claude -p` and add `--output-format stream-json --verbose` so progress is visible.

## 1. Mission

Build the launchable MVP of Open Physics Problems exactly as the PRD scopes it, verify it empirically end to end, lock the repository down and hand over a report a person can act on in the morning. Publishing is the human's decision and not yours.

What matters, in order:

1. **Verification integrity.** A wrong result is never accepted, a stale verdict never authorizes a changed file, and no job that runs submission code can write or publish.
2. **One complete loop on the numeric track**, proven on real GitHub infrastructure.
3. **The site**, with a landing page that makes a physicist stop scrolling.
4. **The formal (Lean) track**, as far as its launch gate allows.
5. **Breadth**: more instances and catalog drafts.

If time runs short, cut from the bottom of this list and say so in the handover. Item 1 is never traded for anything.

## 2. Sources of truth

- `docs/PRD.md` defines product behaviour, data contracts, workflows, launch scope and launch gates. Read all of it before anything else. Its Plan section (Step 0, Step 1, three workstreams, launch gates) is the backbone of the phases below.
- This brief defines the process, the evidence and the visual direction of the landing page.
- Where the two disagree on product behaviour, the PRD wins.
- Where the PRD is silent or ambiguous, choose the reading that keeps verification strict, record it in `docs/build/DECISIONS.md` (decision, reason, PRD section) and continue. The human is asleep. Do not stop for a question that a reversible choice can settle.
- Lean's `lake comparator`, GitHub Actions and GitHub Pages changed recently. Read the references the PRD links before writing code against them, and trust a real run over your memory.

## 3. Rules that hold all the way

1. **Evidence before claims.** "Works" is only written next to the command output or the GitHub run URL that shows it. Evidence lives in `docs/build/evidence/<check id>/`.
2. **No mocks on the paths that matter**: the judges, the workflows, the record pipeline and the site built from real records. Unit tests are welcome and never replace an end-to-end run.
3. **Never weaken, skip or delete a check to get green.** Fix the product. If a check itself is wrong, change it through an entry in `DECISIONS.md` and have a reviewer confirm it.
4. **Nothing merges on its own.** Never enable auto-merge, never pass `--auto` to `gh pr merge`, never add a merge bot. A merge is an explicit command you run for a stated reason, in build mode only (section 4). You never merge a real solution PR.
5. **No `pull_request_target`.** Every workflow declares `permissions` explicitly and read-only by default. A job that executes submission code holds no write or publish permission and no secret.
6. **Everything a contributor controls is hostile input**: solution files, PR titles, branch names, commit messages, file paths. Never interpolate them into a shell line.
7. **Science is not generated.** Baseline values come from pages you fetched, with URL, retrieval date and printed precision. Catalog entries you research enter as `draft`. Lean statements you write stay `provisional`. You never mark anything `published`, `reviewed` or resolved. Those states belong to people.
8. **Respect the sources.** Do not commit coordinate files or other data whose reuse terms the PRD leaves open.
9. **Git discipline.** Small commits, clear messages, no force-push to `main` or `records`, no rewritten history, no secrets in the repository. `OPP_E2E_OUTSIDE_TOKEN` is read only by local test scripts.
10. **English everywhere** in the repository and on the site.
11. **Build the PRD's launch scope.** Park every extra idea in `docs/build/LATER.md`.
12. **Outward actions need the human**: contacting third parties, registering domains, announcing anything, spending money, changing the repository's visibility.

## 4. How you work

### Lead and subagents

You are the lead. You own the plan, the frozen contracts, integration and the call on each phase exit. Delegate everything verbose or parallel to subagents and keep your own context for decisions.

Create these subagents in `.claude/agents/` during Phase 0:

| Subagent | Job | Tools and isolation |
| --- | --- | --- |
| `analyst` | reads a slice of the PRD and returns testable requirements | read-only |
| `implementer` | builds one slice against the frozen contracts, with tests, and reports evidence | all tools, `isolation: worktree` |
| `reviewer` | reviews work it did not write, against the PRD and the contracts | read-only, plus running tests |
| `security-reviewer` | reviews workflows and all code that touches untrusted input | read-only |
| `red-team` | writes hostile submissions and PRs and tries to get a wrong result accepted or credited | all tools, `isolation: worktree` |
| `verifier` | runs acceptance checks on a fresh clone and on real GitHub and saves evidence; never edits product code | shell and read tools |
| `design-critic` | looks at screenshots of the site and judges them against section 7 | read-only |

Rules for the roster:

- A reviewer, the red team and the verifier always start with a fresh context and never judge their own work. Give them the PRD, the contracts and the diff. Do not give them your reasoning.
- Every task you hand out is self-contained: the goal, the PRD sections, the contract files, the paths it owns, the paths it must not touch, the checks it must run and the report format. A subagent does not see this conversation.
- An implementer reports: branch and commits, what was built, the commands it ran with exit codes and trimmed output, what is not done, risks it noticed.

### Worktrees and parallel work

- Set `"worktree": {"baseRef": "head"}` in `.claude/settings.json`. By default a subagent worktree starts from the remote default branch and would miss the contracts you just froze.
- Add `.claude/worktrees/` to `.gitignore`.
- Give each parallel slice its own paths, listed in an ownership table in `PLAN.md`. Merge slice branches yourself, in dependency order, and run the fast checks after every merge.
- Run at most about six implementers at once. Beyond that, integration becomes the bottleneck.
- Background subagents delay the goal's evaluation until they finish. Use the wait for integration work, and when you only wait, say what you are waiting for.

### State on disk

A long run gets compacted. Keep everything needed to continue in files, and re-read them after any compaction:

- `docs/build/STATE.md`: the current phase, what is done, what is running, the next three steps. Update it at the end of every phase and before starting background work.
- `docs/build/REQUIREMENTS.md`, `PLAN.md`, `DECISIONS.md`, `REVIEW.md`, `LATER.md`, `HANDOVER.md` and `evidence/`.

### Build mode and locked mode

Until Phase 7 the repository is in build mode: `main` is unprotected, you may push to it, and you may squash-merge your own platform PRs and the self-test PRs of section 6. Keep `main` working: the fast local checks pass before every push. In Phase 7 you apply the protections the PRD specifies. From then on you merge nothing.

## 5. Phases

Each phase ends with its artifacts committed, its exit check passed and `STATE.md` updated. A phase starts only when the previous exit check holds. The one exception: Phase 3 spikes may start as soon as the contracts they need are frozen.

### Phase 0: Bootstrap

Verify the environment and record it in `docs/build/evidence/env/`: tool versions, `gh auth status`, your permission level on the repository, its visibility, whether Pages can be enabled, the local OS and whether Bubblewrap can start. Create the subagents, the settings file and the `docs/build/` skeleton. Read the PRD in full yourself, once.

**Exit:** the environment report is committed, and every missing capability is listed with its consequence.

### Phase 1: Analysis

Split the PRD among analysts running in parallel. Merge their output into `REQUIREMENTS.md`, one row per testable requirement: an id, the PRD section, the requirement as one checkable sentence, its kind (contract, behaviour, security, content, design), the acceptance check that will prove it, the slice that owns it, and whether it needs a person. List separately every assumption the PRD marks as untested, each with the spike that will settle it.

**Exit:** a second analyst with a fresh context confirms coverage. Every PRD section, launch gate, Step 0 fixture and Step 1 demonstration maps to at least one requirement, and every requirement maps to a check or to a human gate.

### Phase 2: Planning and contract freeze

This is the PRD's Step 0.

- Write `PLAN.md`: slices, path ownership, interfaces between slices, order, spikes.
- Freeze the contracts as files: JSON Schemas for every format the PRD defines, the identifiers, the comparison and priority rules, the `verdict` routes with their path policy, the index format.
- Write the fixtures listed in the PRD's Step 0 as executable tests that fail for the right reason.
- Write the acceptance runner `tools/dev/accept.py`, with every check from section 6 registered and reporting NOT-RUN.

**Exit:** `uv run tools/dev/accept.py --list` prints the full inventory, and a reviewer with a fresh context has checked the plan and the contracts against the PRD with no blocker open. From here a contract changes only through `DECISIONS.md`, and every slice that depends on it is re-run.

### Phase 3: Hard paths first

This is the PRD's Step 1. Before any breadth, prove three things in parallel:

- **The numeric judge** on its fixtures, including the duplicate, the close-but-distinct pair and the near-threshold comparisons, with a second interval library agreeing.
- **The Lean judge on a real GitHub-hosted runner**: Bubblewrap starts, `lake comparator --paranoid` accepts one known valid proof and rejects a changed statement, a forbidden axiom and an incomplete proof, submission code cannot read a credential fixture or modify trusted inputs, and the setup time is measured.
- **The GitHub plumbing**: `record` writes to `records` and hands `build-deploy` both commit ids, and the Actions API returns the timestamp the PRD's `first_seen` rule needs.

Use push-triggered workflows on spike branches, so nothing has to be on `main` yet.

**Exit:** evidence for each path. If the Lean judge cannot be validated, apply the PRD's fallback (the formal track is browse-only), record it and move on. Do not fake it and do not stall on it.

### Phase 4: Parallel implementation

Run the PRD's three workstreams as slices in worktrees:

- **Platform**: the CLI, `check-pr` with its routes and `verdict`, `record`, `build-deploy`, `audit`, templates.
- **List and site**: the Thomson family, baselines, the index and site builders, pages, `join.txt`, bundles, feeds, catalog drafts. The landing design of section 7 is its own slice.
- **Lean**: the pinned environment, the challenges, the judge job, the Lean track page.

Integrate continuously.

**Exit:** every slice is merged, its own tests are green on `main`, and its report is filed.

### Phase 5: Review

Three independent passes over the integrated code. Findings go to `REVIEW.md` with a severity and a status.

- **Conformance**: each requirement row is met, checked by reading the code and by running it.
- **Security**: workflow triggers and permissions, action pinning, script injection, the handling of untrusted files and metadata.
- **Integrity**: the red team tries to get a wrong object accepted, a duplicate past the verifier, a record credited to the wrong submission, a stale verdict to authorize a changed file, a PR to force its own green check, and a judge job to write anywhere.

**Exit:** no open blocker or major finding. Every fix is re-reviewed by a subagent that did not write it, and every red-team success becomes a regression fixture.

### Phase 6: Empirical verification

The verifier runs section 6 in full. Every failure goes back to Phases 4 and 5. This phase decides whether the work is done. Treat it as the main event.

**Exit:** the acceptance run passes on a fresh clone of `main`.

### Phase 7: Lock-down and handover

Apply the repository settings from the PRD by script and verify them through the API. Write `HANDOVER.md`. Run the acceptance suite one last time and print the final report.

**Exit:** the completion condition of the goal.

## 6. Empirical verification

### The runner

`tools/dev/accept.py` is the single entry point. It runs the local checks, validates the remote ones through the GitHub API, writes `docs/build/ACCEPTANCE.md` and prints one line per check and a final line.

- Statuses: PASS, FAIL, NOT-RUN, HUMAN (only for section 8) and FALLBACK (only for the Lean judge under the PRD's fallback).
- The final line is `ACCEPTANCE: PASS` only when nothing is FAIL or NOT-RUN. The exit code is 0 only then.
- A local check is executed again on every run.
- A remote check points at recorded GitHub runs and re-validates them every time: the run concluded as required, on the expected commit, and the files it exercised have not changed since.

### The self-test family

Pipeline tests need a problem they can merge results into without touching a real leaderboard. Create `problems/selftest/`: the Thomson verifier on N = 2, 3, 4 and 6, in state `draft`, labeled as a pipeline self-test and excluded from the list, the counters and every ranking. Its page is built and not linked. It stays in the repository as the canary for audits. The index builder gets a test-only switch that includes the family, so the ranking code runs on real records. Real Thomson instances get no results from you.

### The checks

| Id | What it proves | How it is run |
| --- | --- | --- |
| N1 | Scoring is right | Exact configurations from integer vectors: N=2 `(0,0,±1)`; N=3 `(1,-1,0)`, `(0,1,-1)`, `(-1,0,1)`; N=4 `(1,1,1)`, `(1,-1,-1)`, `(-1,1,-1)`, `(-1,-1,1)`; N=6 the axis vectors. The enclosure contains 1/2, √3, 3√6/2 and 6√2 + 3/2, each computed independently. |
| N2 | Invalid objects are rejected, with the reason | Wrong count, zero vector, exact duplicate, a positive multiple of another point. |
| N3 | Closeness is not equality | An antipodal pair and a close-but-distinct pair are never called duplicates. One fixture really ends as `inconclusive`. |
| N4 | Hostile input is safe | Oversized file, huge number literal, NaN and Infinity, deep nesting, duplicate keys, bad encoding: rejected quickly, with no traceback and no resource blow-up. |
| N5 | Determinism and purity | The same input twice gives identical bytes. The verifier runs with the network off and writes nothing. |
| N6 | The comparison policy | Results just inside and just outside the margin. A candidate that beats the recomputed reference and not the published value gets a platform record and no literature claim. |
| N7 | Enclosures can be trusted | A second interval library agrees on every fixture. |
| N8 | Baselines are real | Each baseline value is fetched again from its source URL and matches. Date, decimals and uncertainty basis are present. |
| C1 | The solver loop works from nothing | In an empty directory: clone, then `opp list`, `show`, `get`, `new`, `verify` with exit codes 0, 1, 2 and 3 each demonstrated, then `check-pr`. |
| C2 | Lean never runs unsandboxed by accident | Sandboxed `opp verify` on Linux. A refusal with a clear message where the sandbox cannot start. A receipt labeled unsandboxed under `--unsandboxed`. |
| W1 | A solution PR gets its verdict | A self-test PR: `check-pr` runs and `verdict` succeeds on the head commit. |
| W2 | A verdict belongs to one revision | After a new commit the earlier verdict no longer satisfies the required check. The Lean label has to be applied again. |
| W3 | The routes | PRs for a catalog entry, a decision, a verifier change, a `formal/` change and a platform change each take their own route. A solution mixed with anything else fails with the split message. |
| W4 | No free pass | A skipped, cancelled or wrong-revision judge run fails `verdict`. |
| W5 | The record pipeline | Squash-merge a self-test PR. The judge job's token is read-only in its log. The record lands at the contract path on `records` and validates. `first_seen` equals the API timestamp. `build-deploy` receives both commit ids, and the deployed `leaderboard.json` carries them. |
| W6 | Workflows are safe by construction | A static scan of every workflow: explicit permissions, no `pull_request_target`, actions pinned to commit SHAs, no contributor-controlled value inside a `run` line, no write permission on a job that executes submission code. |
| W7 | The Lean judge is real | On a GitHub-hosted runner: the valid proof is accepted, the three bad ones are rejected, the credential fixture is unreadable, trusted inputs cannot be modified, the times are recorded. |
| W8 | Audits add and never overwrite | A dispatched audit adds an evaluation. An audit that ends as `error` or `inconclusive` leaves the earlier acceptance in effect and is shown. Nothing is revoked. |
| W9 | An outsider can contribute | With `OPP_E2E_OUTSIDE_TOKEN`: fork, PR, first-run approval, verdict, review, merge, record, site. Without the token: HUMAN. |
| W10 | The repository is locked down | After Phase 7 the API shows auto-merge off, squash merges only, `verdict` required, code-owner review required and stale approvals dismissed. Without admin rights: HUMAN. |
| I1 | The index is reproducible | Two builds from the same `main` and `records` commits give identical tables and name both commits. |
| I2 | Credit does not depend on review order | An earlier-submitted result accepted after a later one, and the tie-break. |
| I3 | Specification changes behave | A verifier version bump on the self-test family: old evaluations are kept, the `spec_id` is new, results are pending and then re-verified. The manifest's commit rebuilds the same `spec_id`. A commit that changes only `site/` changes no `spec_id`. |
| I4 | Records are append-only | No file under `records/` or `specs/` was ever modified or deleted. |
| S1 | The site reads records and runs no judge | A full build in under 5 minutes with the judges made unavailable. |
| S2 | The landing delivers | Playwright for Python on three viewports: screenshots, the canvas animates, reduced motion gives a still frame, the page is complete with JavaScript off, no console errors, no third-party requests, text contrast at AA. |
| S3 | It is fast | Page weight and script size within the budgets of section 7, frame time measured, animation paused when hidden. |
| S4 | Published data is consistent | Every internal link resolves, `/join.txt` equals `AGENTS.md`, the JSON files and the feed validate, drafts are outside every counter. |
| S5 | It is live | The deployed site answers for `/`, `/problems/`, a problem page, `/join.txt` and the data files, and the self-test page shows the record from W5. |

### Evidence

For each check keep the exact command, the exit code, the timestamp, the commit and the trimmed output. For remote checks add the run URL and the job ids. For the site add screenshots and a short recording. A hand-written "verified" note is not evidence.

## 7. Landing design

The landing page has one job: a physicist who opens it stops scrolling, understands the offer in five seconds and trusts what they see. Light theme, quiet typography, and a background that is real physics in motion.

If a `frontend-design` skill is available, load it before designing.

### Look

- **Paper and ink.** A warm white page, near-black text, hairline rules, generous whitespace. One accent colour for links and actions, and one "energy" colour used only inside the animation. Start from `--paper: #FAFAF7`, `--ink: #0E1116`, `--muted: #5B6470`, `--line: #E4E2DC`, `--accent: #2B4BFF`, `--energy: #FF4D2E`, and adjust only if contrast stays at AA.
- **Type.** At most two self-hosted families under an open license: a grotesk for text and headings, a monospace for numbers, ids and the agent line. No third-party font requests.
- **Honest content.** Counters, recent results and the leaderboard preview show real data from the index or a plain empty state such as "No results yet". Never placeholder numbers.

### The hero

The headline, one supporting line, the agent line in a copyable monospace chip, and the counters, left-aligned over a full-width canvas. The canvas keeps a calm zone behind the text, so legibility never depends on the animation.

### The background: ink in a field

Particles are fine ink points with fading trails, moving under simple, real dynamics:

- **Gravity.** Two to four slow, invisible masses. Particles orbit them, swing past and are sometimes captured. A barely visible coordinate grid bends around each mass, like lensing.
- **Quanta.** Now and then a point splits into a pair of tracks that curl in opposite directions and fade, as in a bubble chamber. Soft circular ripples spread and interfere.
- **The visitor is a mass.** Particles bend around the pointer. A tap or click sends a ripple.

Slow and sparse beats busy: the page should feel like a detector plate, not a screensaver.

"Wow" is a person's judgement, so build three variants behind `?bg=orbits`, `?bg=tracks` and `?bg=lensing`. Let the design critic rank them from screenshots and recordings, ship its first choice as the default and present all three in the handover.

### Engineering limits

- One dependency-free script, Canvas 2D, at most 20 kB gzipped. WebGL only if 2D cannot hold the frame budget.
- The landing page loads at most 350 kB in total and no formula library.
- Frame time at the 95th percentile stays under 16.7 ms at 1440 × 900 on the build machine. Device pixel ratio is capped at 2, and the particle count scales with the area and drops under load.
- The animation pauses when the hero is off-screen or the tab is hidden.
- With `prefers-reduced-motion` the canvas shows one still, seeded frame.
- The canvas is decorative: hidden from assistive technology, no layout shift, and the page is complete with JavaScript off.
- A deterministic mode for tests: `?seed=<n>&freeze=<frame>`.

### The rest of the site

Sections in the PRD's order, in the same paper-and-ink language. Lists, problem pages and tables are calm and carry no canvas: there the content is the point.

## 8. Human gates

This list is closed. A check may be HUMAN only if it is on it. If you believe something else needs a person, say so in the handover and leave the check as FAIL.

1. The outside-account loop and the fork tests (W9), when no second token was provided.
2. Repository settings (W10), when admin rights are missing; the choice of organization, team and CODEOWNERS.
3. Reading every live verifier and every Lean statement, and moving a statement to `reviewed`.
4. Moving catalog entries from `draft` to `published`, and confirming the launch Thomson sizes you propose.
5. Permissions from data sources.
6. The domain, DNS and the custom domain on Pages; enabling Pages if you cannot.
7. Choosing the landing background variant.
8. Naming the second maintainer and the reviewers, and the decision to publish.

For every gate the handover gives the exact steps, the script to run where one exists, and what the result should look like.

## 9. Reporting

End every turn with this block. The goal's evaluator reads only this conversation, so the block and the outputs you show are your proof.

```text
STATUS
phase: <number and name>
done this turn: <one line>
evidence added: <paths or run URLs, or none>
acceptance: <n> PASS · <n> FAIL · <n> NOT-RUN · <n> HUMAN · <n> FALLBACK of <total>
background work: <running subagents, or none>
next: <one line>
turn: <n> of 300
```

The final turn shows, in full: the verifier's acceptance output, `git status --short`, `git log origin/main -1 --oneline`, `REVIEW.md` and `HANDOVER.md`.

`HANDOVER.md` contains: the PRD's launch gates with status and links to evidence; the human gates with their steps; every deviation from the PRD and every entry of `DECISIONS.md` a person should confirm; measured numbers (Lean setup and check times, site build time, page weight, frame time); the three landing variants; known risks; what was cut and why.

## 10. Stopping

- Stop when the goal's condition holds.
- Stop with `BLOCKED: <what and why>` when the only work left needs a person. Write the handover first.
- Stop after 300 turns and write the handover with the honest state.
- Never stop because a problem is hard, and never loop on the same failure: after the second failed attempt at the same fix, write down what you learned, change the approach or hand the problem to a fresh subagent.
