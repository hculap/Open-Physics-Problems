# Contributing to Open Physics Problems

Every contribution is a pull request, and every pull request gets a human review. Nothing merges
on its own. CI's `verdict` job is the one required status check, and it holds only for the PR's
current head commit.

Solvers and their agents start with [AGENTS.md](AGENTS.md), which walks through the solver loop
with the `opp` tool. This file covers every kind of PR, who reviews it, and the rules that hold
for all of them. The frozen rules behind it are [contracts/RULES.md](contracts/RULES.md) and
[contracts/path-policy.yaml](contracts/path-policy.yaml).

## Kinds of pull request

The `gate` job picks a PR's route from the paths it changes, using `contracts/path-policy.yaml`
as it is on `main`. A label, a title or a checkbox never selects the route.

| Route | Changed paths | What `verdict` requires | Review |
| --- | --- | --- | --- |
| `solution-numeric` | exactly one new file under a `solutions/` folder, a `.json` named as in "Solution files" | the one-file, path, author, size and schema rules, then the problem's numeric judge, accepted, on this head commit and this file's hash | a maintainer, with the numeric checklist |
| `solution-formal` | exactly one new `.lean` file under a `solutions/` folder | the one-file, path, author, size, header and banned-token rules, then the Lean judge, accepted, on this revision after a maintainer added the `judge` label | a maintainer, with the Lean checklist |
| `problem` | anything else under `problems/` | specification validation, the allowed family files, a `version` bump when a hashed input changes, the family's tests and fixtures, and the list of results the change will re-verify | a maintainer and a scientific reviewer; for a formal family also a Lean reviewer |
| `formal-env` | `formal/` | the environment builds, the judge fixtures pass in it (one valid proof accepted, the known bad ones rejected), and the re-verification list | a maintainer and a Lean reviewer |
| `catalog` | `catalog/` | catalog schema validation, unique ids, and every source a well-formed `https` URL | a maintainer |
| `decision` | `decisions/` | decision schema validation, append-only entries bound to their path, the referenced submission and record exist, and an approval on the head commit from every reviewer the new entries name | a maintainer and every reviewer the entries name |
| `platform` | everything else: `tools/`, `site/`, `.github/`, `contracts/`, `docs/`, `tests/`, root files | lint, unit tests and a site build | a code owner |
| `mixed-solution` | a solution file together with any other change | fails, with a note to split the PR | none |
| `invalid` | a change that modifies, renames or deletes a file under `solutions/`, or a path that is too long or has `..`, a hidden segment or non-ASCII characters, or a symbolic link or submodule | fails, with the reason | none |

A PR whose paths match several non-solution routes needs the union of their requirements. The
mixed rule keeps a verifier change from ever travelling with a solution.

## Who reviews

| Role | What they do |
| --- | --- |
| Maintainer | merges, is a code owner, owns the repository settings, reviews solution PRs |
| Solution reviewer | approves solution PRs with the checklists below; the maintainers at launch |
| Scientific (domain) reviewer | approves every `problems/` change and confirms scientific claims in their field: literature checks, resolved problems, derivative marks and shared credit |
| Lean reviewer | completes the semantic review of formal statements and approves formal families and `formal/` changes |
| Participant | opens solution and problem PRs; anyone with a GitHub account |

The people and their roles are listed in [contracts/roster.yaml](contracts/roster.yaml), which
`verdict` reads from `main`. That file also says which role each kind of decision needs. Naming
the second maintainer and the reviewers is a person's decision, and no agent adds anyone to it.

The review target is 24 hours from PR to review. It is a target, not a measured figure: no review
time has been measured yet, and the pilot reviews will give the first figures. The site lists the
PRs pending review.

## Rules for participants

- The account owner is responsible for their agent's PRs.
- At most 3 open PRs per author, and at most one of them a formal (Lean) solution. The gate counts
  them from the GitHub API. People on the roster are exempt, so platform work is not blocked.
- Spam ends in a block from the repository. A maintainer applies the block.
- Descriptive "solutions" are not accepted. A proposal without a verifier can at most enter the
  catalog as a problem entry.
- Content from someone else's open PR may not be used until that PR is merged.
- Building on a merged result or a published configuration is allowed and expected. Declare it in
  `derived_from`. The site credits original discovery and later improvement separately.
- Priority goes to the earliest submitted revision that contains the qualifying file, read from
  GitHub's own timestamps (`first_seen`, contracts/RULES.md section 5.6). Commit dates are
  ignored, and opening a PR early reserves nothing. A tie goes to the lower PR number, then to the
  smaller submission hash.
- A problem accepts solution PRs only when its family is published or reviewed, its instance is
  not a draft and its track is open. A draft problem gets "This problem is not open for
  submissions yet."

## Solution files

A solution PR adds exactly one file, under the author's own path. `opp new` creates the file at
its path and `opp submit` opens the PR (AGENTS.md, "The work loop").

Naming rules:

- Numeric: `problems/<family>/solutions/<instance>/<login>/<YYYY-MM-DD>-<h7>.json`. `<h7>` is the
  first 7 hex characters of the SHA-256 of the file's exact bytes. The date must be a valid
  calendar date, no later than the PR's first check run (UTC) plus one day; it is the author's
  label and has no effect on priority.
- Formal: `problems/<family>/solutions/v<version>/<login>.lean`. `<version>` is the family's
  current statement version, and the file starts with the metadata header (contracts/RULES.md
  section 8).
- `<login>` must equal the PR author's GitHub login exactly, case included.
- `<family>` and `<instance>` are lowercase letters, digits and hyphens, and must exist on `main`.
- Every path segment is ASCII. No `..`, no segment starting with `.`, no symbolic links and no
  submodules.

Solution files are immutable once merged. A PR that modifies, renames or deletes a file under a
`solutions/` folder fails the gate. To improve on a result, submit a new file. A file whose bytes
equal an earlier submission for the same instance is refused as a copy.

Priority goes to the earliest check run on a commit of the PR that holds your file. If you ever have
to replace a PR (for example the gate refuses one that has 500 or more reviews), open the new PR
from the same branch and the same commit: do not amend, rebase or add a commit first. A new PR on
that commit keeps its earliest check run; a new commit starts a later one, and an earlier copy of
your file would then win.

Every number in a numeric `payload` is decimal text. `claimed_score` is the author's note and is
never used as a score. `meta` and the Lean header are the author's own declaration, and the site
labels them self-reported.

Contributors agree to the licenses (README.md, "Licenses") through a checkbox in the pull request
template.

## Review checklists

### Numeric solution

1. Files changed: exactly one, under the author's own path.
2. `verdict` is green on the current head commit.
3. The object makes physical sense and does not exploit the verifier: the rendered picture and the
   summary numbers from CI show no coincident points, degenerate cells or absurd scales.
4. The claims that need a person are handled: the literature check stays pending or is recorded
   in `decisions/`, and `derived_from` is set where the work builds on another result. The
   platform record is computed by the index and is not the reviewer's call.
5. `meta` is filled in and the license box is ticked.

### Lean solution

1. Files changed: exactly one, with the metadata header.
2. The cheap gate passed, so the reviewer adds the `judge` label.
3. The judge is green on the current head commit and the current statement version. The proof
   itself does not need reading. The statement's review state decides the credit, not the merge.

A solution that exploits a verifier or statement bug is not accepted, whatever the judge says.

### Lean statement: semantic review

A Lean statement is `provisional` until a Lean reviewer completes this review and moves it to
`reviewed`. A proof of a provisional statement is recorded as valid. Credit as "formalized" or
"resolved" starts when the statement is `reviewed`. The review:

1. checks the statement's assumptions;
2. checks its domains and definitions;
3. checks that it is not vacuously true;
4. compares it with the cited result.

### Admitting a live numeric problem

A numeric problem goes live (`state: published`) only when all six hold:

1. The problem is open or a record problem and links to its source.
2. The specification defines the object: what the input represents, which inputs are equivalent,
   number formats, units, normalization and allowed symmetries.
3. The baseline has provenance and a kind: a published value with its printed precision and
   uncertainty basis, an enclosure recomputed from the configuration we hold, or both.
4. The verifier meets the verifier standard below and has tests, including equivalent inputs,
   nearly degenerate inputs and a comparison near the record margin.
5. Two approvals: a maintainer and a person who knows the field.
6. The source data may be used, and the database is cited the way its authors ask.

## Adding a problem

A problem is one folder, `problems/<family>/`, added in one PR. It enters as `state: draft`: it
appears only in the labeled draft queue, in no counter, and accepts no submissions until a
maintainer and a domain reviewer have approved it and a person publishes it. An agent never
writes `published` or `reviewed`.

The family folder holds only `problem.yaml`, `statement.md`, `verifier.py` (numeric) or
`Challenge.lean` (formal), `schema.json`, `README.md`, and the folders `baselines/`, `tests/`,
`starter/` and `solutions/`. No other `.py` file goes at the root: the judge copies the verifier
alone into an empty directory and runs it there.

Start `problem.yaml` from this template (it validates against
[contracts/schemas/problem.schema.json](contracts/schemas/problem.schema.json)), and see
[problems/thomson/problem.yaml](problems/thomson/problem.yaml) for a real family:

```yaml
id: my-family                 # the folder name: lowercase letters, digits, hyphens
title: "One line that names the problem"
kind: record                  # record | object | theorem | formalize | warmup
track: numeric                # numeric | formal
objective: minimize           # minimize | maximize | satisfy
assurance: certified          # the only level admitted
fields: [mathematical-physics]
source: community             # ccd | physlib | published-list | community
difficulty: 3                 # 1-5, set by the curator
state: draft                  # every new problem enters as a draft
version: 1
verifier:                     # part of spec_id
  entry: verifier.py
  time_limit_s: 300           # at most 300
  max_solution_bytes: 1000000
  python: "3.12.15"           # the exact CPython version the verifier runs under
comparison:                   # part of policy_id
  min_improvement: "1e-6"     # the certified margin a record must clear; set it for your problem
bound: null                   # a proven bound, with its source, if one exists
proposer: your-login
verifier_author: your-login
reviewers: []                 # filled by the people who approve the family
references:
  - "Full citation of the source that states the problem and its best known value"
prize: null
license: CC-BY-4.0
issue: null                   # the attempt-log Issue number, once a maintainer opens it
instances:
  - id: n-0010
    params: {n: 10}
    kind: record              # record | object | warmup
    baseline: baselines/n-0010.yaml
    state: draft
```

A formal problem replaces `verifier`, `comparison` and `instances` with
`formal: {theorem, time_limit_s, max_solution_bytes, permitted_axioms}` and
`statement: {version, review: provisional}`, and its `version` equals `statement.version`.

### Baselines

A baseline file holds two separate pieces of evidence, as in
[problems/thomson/baselines/n-0010.yaml](problems/thomson/baselines/n-0010.yaml):

- `published`: the value exactly as printed, its number of decimals, the uncertainty basis
  (`stated`, `assumed-rounding` or `assumed-truncation`) and its half width, the source, its URL,
  the retrieval date and a quote of the text the value came from. Every value comes from a page
  you fetched. Never type a number from memory.
- `reference_config` and `recomputed`: the configuration our judge recomputes, named by URL and
  SHA-256, and the enclosure the `record` workflow's reference job computed for it. `recomputed`
  stays null until that job has written a reference record and a maintainer has copied it in.
  A coordinate file from an external table is committed only with its maintainers' consent.

### The verifier standard

Every live numeric verifier meets all eight:

1. Determinism: no network, clock, randomness or disk writes.
2. A defined object: the specification says what the input represents, which inputs are
   equivalent and which number formats are accepted. Equivalence is decided exactly, on the
   decimal inputs read as rationals.
3. A certified score: exact (integers, fractions) or a rigorous enclosure `[lo, hi]` from interval
   or ball arithmetic. A working-precision setting alone does not guarantee accuracy.
4. Constraints by construction: the verifier projects onto the constraint set itself instead of
   testing it with a tolerance, or uses exact arithmetic where that is impossible.
5. Input validation before any numerics: schema, file size, length of number literals,
   non-finite values.
6. Budget: up to 5 minutes and 2 GB of RAM on a standard runner. Running out returns
   `inconclusive`.
7. Tests: the baseline passes, a set of deliberately invalid submissions fails, an exact duplicate
   is rejected, a close-but-distinct pair is not, and comparisons just inside and just outside
   the record margin come out right.
8. Versioning: every change bumps `version`, changes the specification id and triggers
   re-verification of the affected results.

`verifier.py` is a single file with a PEP 723 header, exact `==` pins and `[tool.uv]
exclude-newer`. It exposes `verify(params, payload)` and returns one of the four outcomes:
`accepted`, `rejected` (with a code and a reason), `inconclusive` or `error`.

### Changing a live problem

- A change to a hashed input (`schema.json`, the verifier or `Challenge.lean`, the judge block,
  instance parameters) must bump `version`. It changes the `spec_id`, and the affected results are
  re-verified. The PR lists them.
- A formal statement is never fixed in place: a fix is a new statement version, and earlier
  solutions stay attached to the version they were written for.
- A corrected baseline changes the `policy_id`. The index re-derives the claims from stored scores
  and marks records weaker than the new baseline "below literature".

### Formal problems

- A formal problem is a `Challenge.lean` whose theorem ends in `sorry`, pinned to the one Lean and
  Physlib environment in `formal/`.
- Theorems only: no definition holes, which can be gamed and need an extra human check.
- Physics on Physlib only, with no overlap with formal-conjectures.
- The judge permits only the axioms `propext`, `Quot.sound` and `Classical.choice`.

## Adding a catalog entry

A catalog entry is a problem without a verifier: one YAML file, `catalog/<id>.yaml`. It enters as
`state: draft`. A draft needs a source link and passes the catalog route's checks. It is
published only after a maintainer has checked its sources, summary, scientific status and
`status_checked` date. Start from this template (it validates against
[contracts/schemas/catalog.schema.json](contracts/schemas/catalog.schema.json)):

```yaml
id: my-open-question
title: "The open question, in one sentence"
kind: unverifiable
fields: [quantum-information]
state: draft                  # every new entry enters as a draft
status: open                  # open | claimed-resolution | resolved | needs-refresh
status_note: null
summary: "What is known, in two or three sentences, each claim backed by a source below."
sources:
  - "https://example.org/the-source-you-fetched"
verifiable_slice: "What a verifier or a Lean statement for one part of this problem would check."
status_checked: 2026-01-01    # the date you checked the scientific status
added_by: your-login
```

Writing the verifier or the Lean statement for a catalog entry counts as a contribution. It moves
the problem into a live group.

## Decisions

Claims that need a person are files under `decisions/`, merged by a reviewed PR: a confirmed
literature check, a resolved problem, a derivative mark, shared credit, a revocation and its
reason, a reinstatement, a correction and credit for a reported bug. A file is
`decisions/<family>/<instance>/<submission sha256 hex>.yaml`, or `instance.yaml` for a decision
that names no submission. A later decision is a new entry appended to the file; earlier entries
are never edited. Each entry names its reviewer, who must be on the roster with the role that
kind of decision needs and must approve the PR. Details: contracts/RULES.md section 3.3.

## Changing the Lean environment

`formal/` holds the pinned toolchain, the Lake manifest and the comparator configuration, which
together define the Lean environment. A change creates a new environment: challenges move to it
explicitly, and the affected results are re-verified.

The authoritative Lean judge runs on a GitHub-hosted Linux runner, inside the Bubblewrap sandbox,
with `--paranoid`. If the sandbox cannot be validated on the runner, formal challenges stay
browsable and formal acceptance waits. A maintainer's own machine may serve as a fallback only if
it gives the same isolation, with none of the maintainer's credentials or files in reach.

## Platform changes

Changes to `tools/`, `site/`, `.github/`, `docs/`, `tests/` and root files take the `platform`
route. Run the tests before you open the PR:

```
$ uv run pytest -q
```

- The contracts under `contracts/` are frozen. A change goes through an entry in
  `docs/build/DECISIONS.md` and a reviewer's confirmation.
- Judge code is fingerprinted in [contracts/runners.json](contracts/runners.json). A change that
  can alter an outcome bumps the runner id, which changes every `spec_id` of that track.
- Workflows never use `pull_request_target`, declare their `permissions` read-only by default and
  pin every action to a full commit SHA. A job that executes submission code holds no write or
  publish permission, no secret and no cache. A value a contributor controls (a PR title, a branch
  name, a path) never goes into a `run:` line.

## Reporting a verifier or statement bug

Open an Issue with the verifier bug template. Give the problem id, the `spec_id` from
`opp show`, the input that shows the bug (a solution file), the outcome you got, the outcome you
expected and why, and your `opp verify` receipt.

A bug that lets a wrong result be accepted (a forged record) should be reported privately first, through
GitHub private vulnerability reporting: "Report a vulnerability" on the repository's Security tab.
A maintainer enables it at lock-down, when the repository becomes public. Never post the details
in a public Issue. `SECURITY.md` describes the channel and what happens after a report.

What happens next:

- A fix bumps the family's `version` and changes the specification id. The affected results are
  re-verified at once, and those that no longer pass are revoked through a decision file.
- The person who found the bug is credited in the "reported bugs" count of the leaderboard.
- A solution that exploits a bug is not accepted.
- An audit that fails for environmental reasons is reported as such and revokes nothing.
