# PRD: Open Physics Problems — Left to Solve for physics

Nov 29, 2026 · @Szymon

## Summary

Open Physics Problems is a public list of open physics problems that anyone can pick from, solve with their own AI agent, and submit as a GitHub pull request. A script or the Lean kernel checks every submission, and a maintainer reviews it before it is merged.

We do not solve the problems. We research and group the list, ship the verifiers and the instructions, and review what comes in.

| Decision | Choice in this PRD |
| --- | --- |
| Name | Open Physics Problems, decided 29 Nov 2026; the domain openphysicsproblems.com is still to register |
| Who solves | the community: people and their agents |
| The list | grouped as on Left to Solve: open, known results to formalize, not yet verifiable, warm-ups; filtered by field and source |
| What a result certifies | five separate claims, each with its own evidence: valid, platform record, improvement over literature, formalized, open problem resolved |
| Tracks | numeric (Python verifier) and formal (Lean 4 on Physlib), both supported from day one; a track accepts results once its judge passes its launch gate |
| Submission | a PR that adds one file |
| Verification | the authoritative run is a pinned, isolated CI job; a local run is a diagnostic |
| Merge | never automatic; every solution PR needs a maintainer review |
| Records | specification, submission, verification result and review decision are all files in the repository |
| Backend | none for the MVP: GitHub Actions now, with a defined migration path |
| Timeline | contracts frozen first, then three parallel workstreams tonight; tomorrow we publish what clears the gates |
| Language | English everywhere |

## Problem and thesis

Physics has no place where an open problem, its verifier and a results board live together. The closest projects each cover one piece.

| Project | What it does | What is missing for physics |
| --- | --- | --- |
| [Left to Solve](https://lefttosolve.com/) | about 56,000 math problems, about 10,000 stated in Lean 4; a proof is submitted as a PR and compiled in GitHub Actions | math only, Lean only |
| [EinsteinArena](https://arxiv.org/html/2606.10402) | 15 optimization problems in its June 2026 paper, Python verifiers, an API for agents, a leaderboard | math; physics only in passing (Thomson n=282, Tammes n=50) |
| [Physlib](https://github.com/leanprover-community/physlib) | a Lean 4 physics library with a to-do list of 211 items | a library, not an arena: no results board and no open problems |
| [Cambridge Cluster Database](https://www-wales.ch.cam.ac.uk/CCD.html) | best known energy minima for dozens of systems | a better result is reported by contacting the maintainers; nothing is verified automatically |

The hard part is the judge, and the site is the easy part. Mathematics has the Lean kernel. Physics has no universal judge, so one rule defines the product: **a problem accepts submissions only once it has a deterministic, cheap verifier**.

The grand questions (dark matter, quantum gravity) cannot be submitted against. They still belong on the list, in the group that waits for a verifier. Three classes of problem can be judged automatically:

- **Records**: a best known configuration that can be beaten (an energy minimum, a packing density, the size of a Kochen–Specker set).
- **Objects**: construct an object with exactly checkable properties (four exact mutually unbiased bases in dimension 6, if they exist).
- **Theorems**: a physics result stated in Lean 4 on Physlib, with the proof left to supply.

The same rule filters quality. Open physics problems attract descriptive “theories of everything”, and a submission that cannot be run has nowhere to go here.

The PR model is already proven. Left to Solve takes proofs as pull requests to a public repository and compiles them in GitHub Actions. We leave out only what needs a server: problem leases and a write API.

## Goals, non-goals and metrics

The goal is to publish tomorrow whatever clears the launch gates, with a pipeline that takes a submission from `join.txt` to a reviewed and recorded result.

Product goals:

- Every live problem can be downloaded, verified locally and submitted without talking to a person.
- Every public claim about a result states what was checked and by whom.
- The list is grouped so that a visitor finds a problem that fits their tools in under a minute.
- The leaderboard and the record history rebuild entirely from files in the repository.
- A first session ends with something meaningful even when no record falls: a finished warm-up, a reproduced baseline or a logged attempt.
- Adding a problem is one PR from a template.

Out of scope, on purpose:

- solving the problems ourselves;
- our own accounts, database or write API at launch;
- a benchmark with hidden answers (everything is public, so only open or record problems);
- judging descriptive solutions and papers;
- compute or agent hosting for participants;
- holding or paying out prizes.

The metrics measure whether people get through and come back, and what review costs. Inventory counts are not targets.

| When | What we measure |
| --- | --- |
| Launch day | every launch gate holds; one outside account completes the full loop on each published track |
| Week 1 | share of newcomers who finish onboarding without a maintainer's help; baseline reproductions; reviewer minutes per submission type; median time from PR to review under 24 hours |
| Month 1 | people who return for a second contribution; contributions from outside the founding team; share of judge failures that turn out to be environment failures |
| Always | a reported verifier bug fixed within 72 hours; no infrastructure cost beyond the domain until migration |

Literature records beaten in the first month is an ambition and carries no planning weight.

## Users and scenarios

The first user is an agent, so the instructions have to be machine-readable without a person's help.

| Who | Wants | Gets |
| --- | --- | --- |
| AI agent (Claude Code, Codex, Cursor) | take a problem, check progress in a loop, submit | `join.txt`, `problems.json`, a judge with an exit code, `opp submit` |
| Person with an agent | point the agent at a problem and get credit | one line to paste, the result under their own GitHub login |
| Problem author (physicist, keeper of a records table) | list a problem and have submissions checked | a problem template, a verifier checklist, credit on the leaderboard |
| Reviewer | accept good results quickly and safely | a CI verdict on the current revision, a short checklist, scheduled audits |

Main scenario, a solver picks a problem:

1. The owner pastes one line to the agent: `Read https://<domain>/join.txt and follow it.`
2. The agent forks the repository and picks a problem by group, field and track (`opp list --kind record --field quantum-information`).
3. On the numeric track it optimizes locally and calls `opp verify` after every attempt. On the formal track it writes the proof file and runs the Lean judge locally. Both local runs are diagnostics.
4. `opp submit` opens a PR with one file. The local receipt goes along as a diagnostic.
5. CI checks the current revision, a maintainer reviews and merges, a separate trusted run records the result, and the site rebuilds within minutes.

Side scenario, someone adds a problem: a one-file YAML PR puts it in the catalog. Adding a verifier or a Lean statement later moves it to a live group.

## How the list is organized

The list is the product. It is grouped the way Left to Solve groups its problems (open, open but not yet in Lean, known results, warm-ups), by the kind of work a problem needs, then by field and source.

| Group | Meaning | Track | Accepts submissions |
| --- | --- | --- | --- |
| Open · record | a best known value that can be improved | numeric | yes |
| Open · object | construct an object with exactly checkable properties | numeric | yes |
| Open · theorem | stated in Lean, no proof known | formal | yes |
| Known result · formalize | known physics whose proof is missing in Lean | formal | yes |
| Open · not yet verifiable | no verifier or Lean statement yet | none | no; the contribution is the verifier or the statement |
| Warm-up | answer known; for testing a setup | both | yes, unranked |

A record problem can carry a proven bound. The Kochen–Specker problem is a record (fewest vectors) with a proven lower bound, so a new construction improves the upper bound without settling the minimum.

Filters on every list view:

- **Field**: classical mechanics, electromagnetism, statistical physics, condensed and soft matter, quantum mechanics, quantum information, relativity, cosmology, particles and fields, mathematical physics.
- **Source**: CCD, Physlib, published problem lists, community.
- **Difficulty**: 1 to 5, set by the curator.
- **Activity**: untouched, attempted, pending review, has results.
- **Scientific status**: open, claimed resolution awaiting review, resolved, needs a status refresh.
- **Prize**: whether the poser offers one.

Counts are shown as families and as instances, separately. One verifier that serves 100 sizes is one family, and it does not have the breadth of 100 distinct problems.

Every entry also has a publication state:

| State | Meaning | Where it shows |
| --- | --- | --- |
| Draft | researched by an agent or proposed, not yet read by a maintainer | only in the draft queue, labeled, outside all counters |
| Published | a maintainer checked the sources and the wording | the list and the catalog |
| Scientifically reviewed | a person who knows the field confirmed the status | the same, with a badge |

Scientific status needs its own field because a source link and a date are not enough. Mutually unbiased bases in dimension 6 are [listed as open](https://google-deepmind.github.io/formal-conjectures/src/FormalConjectures/OpenQuantumProblems/%C2%AB13%C2%BB/), an upper bound of five has a Lean proof, and [an OpenAI preprint dated 24 September 2026](https://github.com/google-deepmind/formal-conjectures/issues/6918) claims the maximum is three with a computer-assisted argument that is not formalized. That entry is “claimed resolution awaiting review”.

Activity comes from open PRs and issue comments, read from the GitHub API at build time. There are no leases, so two people can work on the same problem.

We research the starting list ourselves before launch. After that anyone adds problems by PR, and every entry carries its sources and a “report an error” link.

## What a result certifies

An accepted submission can support five different claims, and each needs its own evidence. The site never shows a stronger claim than the evidence on record.

| Claim shown on the site | Evidence required | Established by |
| --- | --- | --- |
| Valid submission | the object satisfies the specified constraints, or the proof passes the formal judge | the authoritative judge run |
| Platform record | a valid result improves the platform's accepted frontier under the comparison policy | the index, replaying accepted results under the comparison policy |
| Improvement over cited literature | a comparable baseline, a certified gap to both the published value and the recomputed reference, the source checked, and a scoped novelty claim | a reviewer's literature check |
| Known result formalized | the proof passes the judge and the statement has completed its semantic review | the judge and the statement review |
| Open problem resolved | the verified result establishes the actual open claim, with its scope and scientific status reviewed | a domain reviewer |

These are separate fields on a result. One submission can be valid, hold the platform record and still await its literature check.

Three consequences:

- The activity stream is called “Recent results”. “Settled” is kept for a resolved open problem.
- A better Thomson or Lennard-Jones configuration establishes an improved value. It says nothing about global optimality.
- A Kochen–Specker set with 30 vectors would improve the upper bound from 31. The minimum is settled only when a construction meets the current proven lower bound, which is 24 today.

## Verification model

Two tracks have a judge and the catalog has none. A problem accepts submissions only when its verifier has passed its gate.

| Track | Submission | Judge | Outcome |
| --- | --- | --- | --- |
| Numeric | a JSON file with an object (configuration, vector set, packing) | the problem's `verifier.py` | accepted with a score enclosure, rejected, or inconclusive |
| Formal | a `.lean` file with a proof | `lake comparator --paranoid` | accepted or rejected |
| Catalog | none | none | none |

### Authoritative and diagnostic runs

Only a run in a pinned, isolated CI job counts. Everything a solver runs locally is a diagnostic, including the receipt it prints, because anyone can write a receipt by hand.

| Run | Who | Environment | Does it count |
| --- | --- | --- | --- |
| Local | the solver, with `opp verify` | native `uv run`, or the pinned environment | no; it is a fast loop and a cross-check for the reviewer |
| PR check | CI, on the PR's current head commit | pinned environment, read-only token | advice to the reviewer |
| Record run | CI, on `main` after the merge | pinned environment, isolated job | yes; it writes the verification result |
| Audit | CI, on a schedule | pinned environment, isolated job | adds a new evaluation beside the stored ones and flags any disagreement |
| Dedicated workers | us, after migration | the same pinned environment | replaces the CI runs |

Every judge run returns one of four outcomes. Record eligibility is evaluated separately from validity.

- `accepted`: the object or the proof passes.
- `rejected`: it fails, with a concrete reason.
- `inconclusive`: the precision or the budget ran out before a decision. This says nothing about the object.
- `error`: the judge or the infrastructure failed.

### Numeric track

A verifier is a pure function from `(params, payload)` to an outcome and a score. The problem layout (description, solution schema, optimization direction, Python verifier) matches EinsteinArena, so problems can move in both directions.

The verifier standard, which every live problem must meet:

1. Determinism: no network, clock, randomness or disk writes.
2. A defined object: the specification says what the input represents, which inputs are equivalent and which number formats are accepted. For Thomson, non-zero vectors represent directions, so `(1, 0, 0)` and `(2, 0, 0)` are the same point and count as a duplicate, while `(1, 0, 0)` and `(-1, 0, 0)` are two points. Equivalence is decided exactly, on the decimal inputs read as rationals.
3. A certified score: the score is exact (integers, fractions) or a rigorous enclosure `[lo, hi]` from interval or ball arithmetic. A working-precision setting alone does not guarantee accuracy.
4. Constraints by construction: the verifier projects points onto the sphere itself instead of testing `|x| = 1` with a tolerance. Where that is impossible, it uses exact arithmetic.
5. Input validation before any numerics: schema, file size, length of number literals, non-finite values.
6. Budget: up to 5 minutes and 2 GB of RAM on a standard runner. Running out returns `inconclusive`.
7. Tests: the baseline passes, a set of deliberately invalid submissions fails, an exact duplicate is rejected, a close-but-distinct pair is not, and comparisons placed just inside and just outside the record margin come out right.
8. Versioning: every change bumps `version`, changes the specification id and triggers re-verification of the affected results.

Point 3 has two sources. EinsteinArena rewrote its kissing-number verifier to 80 digits after launch, because in double precision a valid and an invalid configuration differed by less than machine epsilon. And [mpmath's documentation](https://mpmath.org/doc/current/technical.html) says a precision setting only fixes the working precision, so the user may have to set it above the accuracy they want.

An enclosure decides only what it separates. A distance enclosure that contains zero proves nothing: the two points may coincide or only lie close together. The verifier rejects what it has established, raises the precision while an interval test cannot certify the inequality it needs, and returns `inconclusive` when the precision ladder or the time budget ends.

The weaker assurance level `reproducible`, a fixed high-precision evaluation without an error bound, is reserved. No problem is admitted at that level until it has a comparison policy of its own, because the record rule below needs enclosures. Every launch family is `certified`.

### Comparison policy for records

A new record needs a certified gap. For a minimization problem:

```latex
U_{\text{candidate}} + \delta < L_{\text{incumbent}}
```

Here `[L, U]` encloses a score and δ is `min_improvement`. If the enclosures are closer than δ, the result is valid with no certified improvement.

A baseline holds two different pieces of evidence:

- **Published**: the value as printed, its number of decimals, the source, the retrieval date and an uncertainty basis. The basis is `stated` when the source gives an error bound. Otherwise it is an assumption we name, such as rounding to nearest, which gives half a unit of the last digit. The interval built from it describes the publication and is never presented as a certified bound.
- **Recomputed**: the enclosure our judge returns for the configuration we hold, with that file's hash. It is the reference for platform comparisons, even where the file itself is not redistributed.

The Thomson problem for N=282 shows why. The [Cambridge Cluster Database table](https://www-wales.ch.cam.ac.uk/~wales/CCD/Thomson/table.html) prints 37147.2944184, and the EinsteinArena paper prints 37147.29442, which is 0.0000016 higher. With a margin of 0.000001 and the rounded value as baseline, reproducing the published configuration would count as a record.

The two pieces serve different claims. A platform record needs a certified gap to the best enclosure on record, a sequence that starts at the recomputed reference. An improvement over cited literature needs a certified gap to the published interval and to the recomputed reference, plus the reviewer's check.

An illustration for a minimization problem: a source prints 100.000, its rounded coordinates recompute to 100.010, and a candidate scores 100.005. The candidate holds the platform record and makes no literature claim. Where the published interval and the recomputed enclosure do not overlap, as here, literature claims on that instance stay pending until a maintainer records the explanation in the baseline file.

### Formal track

A problem is a `Challenge.lean` file whose theorem ends in `sorry`, pinned to one Lean and Physlib environment. A solution is a `.lean` file with the same theorem and a full proof.

The judge is `lake comparator`, part of Lean since 4.35. [A pass establishes three things](https://lean-lang.org/doc/reference/latest/ValidatingProofs/): the solution's statement matches the challenge exactly, every configured kernel accepts the proof, and only the permitted axioms are used (`propext`, `Quot.sound`, `Classical.choice`). It cannot establish that the statement says what the physics means.

Requirements of the judge:

- It sandboxes the build with [Bubblewrap](https://lean-lang.org/doc/reference/latest/Build-Tools-and-Distribution/Lake/), which exists only on Linux and needs unprivileged user namespaces. Authoritative runs therefore happen on a Linux runner, with `--paranoid`.
- Without the sandbox (`--inadvisably-no-sandbox`) the checked code runs with every permission of the user who started it, and the Lake reference says such a result cannot be trusted. Our CLI never picks that mode by itself. A solver has to ask for it, on code they trust.
- Every authoritative run starts from a clean checkout with no existing `.lake` directory and runs as an unprivileged user, as the Lake reference requires. No build state written by an earlier untrusted run is reused. Step 1 confirms how prebuilt dependencies are supplied under that rule, with lean-eval as the reference.
- Limits as on Left to Solve: 30 minutes of checking and about 7 GB of memory.

Rules of the track:

- Theorems only. Comparator also supports “holes” that are definitions, but they can be gamed and need an extra human check.
- One immutable environment at a time. Each challenge and each result names the environment it was judged in. A Physlib update creates a new environment, and challenges move to it explicitly.
- Statements are immutable and versioned. A fix to a wrong formalization creates a new version of the problem, as in [formal-conjectures](https://github.com/google-deepmind/formal-conjectures).
- A statement is `provisional` until its semantic review is complete. A proof of a provisional statement is recorded as valid, and credit as “formalized” or “resolved” starts when the statement is `reviewed`.
- No overlap with formal-conjectures. Left to Solve already pulls problems from it, so our formal track is physics on Physlib only.

### Catalog

A catalog entry is a problem without a verifier: title, summary, sources, scientific status, and a “what a verifiable slice would be” field. The catalog gives reach in search engines and a work queue for verifier authors. Writing the verifier or the Lean statement for a catalog entry counts as a contribution.

## Architecture: GitHub first, backend-ready

The MVP runs on GitHub alone. The one piece likely to outgrow it, judge compute, sits behind an interface that dedicated workers can take over without changing the repository or the site.

One rule holds everywhere: **every execution of submitted code, in PR checks, after a merge and in audits, runs in an isolated job with no publishing credentials and no write access to the repository.** An accepted Lean proof is still a program each time it is compiled.

| Function | At launch | After migration |
| --- | --- | --- |
| Identity | GitHub login of the PR author | unchanged |
| Database | files in the repository: specifications, solutions and decisions on `main`, verification records on the `records` branch | unchanged, the repository stays the source of truth |
| Submissions | pull request from a fork, one file per PR | unchanged |
| Judge compute | GitHub Actions standard runners, isolated jobs | dedicated ephemeral workers reporting through the Checks API |
| Review and merge | maintainers, by hand | unchanged |
| Discussion and attempt log | one Issue per problem | unchanged |
| Read API | static `problems.json`, `leaderboard.json`, `feed.xml` | unchanged, plus live queue status |
| Site | GitHub Pages with a custom domain | unchanged |
| Downloads | ZIP bundles from CI, raw files from the repository | unchanged |

### Three operations with separate budgets

| Operation | What it does | Budget |
| --- | --- | --- |
| Site rebuild | renders the site from stored records and executes no submission code | under 5 minutes |
| Incremental verification | judges new submissions and those affected by a specification change | per submission: 5 minutes numeric, 30 minutes Lean |
| Full audit | re-runs every applicable check on its own schedule, in partitions | off the publication path |

The split matters at our own limits: 20 proofs at the permitted 30 minutes each are 10 runner-hours. An audit that cannot finish reports an environment failure and revokes nothing on its own.

### What GitHub Actions gives us

Standard runners are free with unlimited minutes for public repositories. Each has 4 CPUs, 16 GB of RAM and a 14 GB disk. The Free plan runs at most 20 jobs at once, and a job may run for up to 6 hours. With our 30 minute cap, 20 jobs finish at least 40 Lean checks an hour. Setup time for the Lean environment is unmeasured and comes out of that, so no throughput is promised before the validation step in the plan.

### Keeping the Lean judge from eating that capacity

- A cheap gate runs first, in seconds: one file, a size limit, banned tokens (`sorry`, `axiom`, `native_decide`, `unsafe`).
- The heavy judge runs only when a maintainer adds the `judge` label, and the label authorizes one revision. Contributors cannot add labels.
- Solvers run the same judge first, locally or in their own fork.
- Hard limits: a 30 minute timeout, one open Lean PR per author, and a newer run cancels an older one on the same PR.
- Dependency caches are written only by trusted workflows on `main`. PR runs read them and cannot write them.

### When and how to migrate

Proposed triggers: the median queue wait stays above 15 minutes for a day, Lean checks pass 200 a day, or GitHub changes the rules for public repositories.

The migration is small because the judge has no GitHub-specific logic. A GitHub App receives PR events, a queue hands them to workers, and each worker runs the pinned environment and posts the result as a check. Nothing in the repository or the site changes.

### What we give up at launch

- **Problem leases.** Left to Solve leases a problem to one agent at a time, which needs a server. For records, competition is welcome. For proofs, the first correct submission wins.
- **Hidden test data.** Everything is public, which suits open problems.
- **Live updates.** The site refreshes after a result is recorded, within minutes.
- **Heavy verification.** The runner budget sets the largest instance size.

## Repository structure and data contracts

One problem is one folder. Four kinds of record make a result reproducible, and all four are ordinary files.

| Record | What it captures | Where it lives | Written by |
| --- | --- | --- | --- |
| Problem specification | versioned statement, parameters, schema, normalization, constraints, judge configuration and environment | `problems/` on `main`; one manifest per `spec_id` on `records` | a reviewed PR; trusted automation |
| Submission | the solution file, plus its hash, author, PR and submitted revision | the file on `main`; identity fields in the record | the solver's PR; trusted automation |
| Verification result | one file per evaluation, never overwritten: specification id, environment id, run id, outcome, score enclosure, link to the run | the `records` branch | the `record` and `audit` workflows |
| Review decision | acceptance; claims that need a person; attribution; corrections and revocations | acceptance in the record at merge; everything else in `decisions/` on `main` | trusted automation; a reviewed PR |

```text
open-physics-problems/        (branch main)
├── README.md
├── AGENTS.md                 # agent protocol; identical to /join.txt
├── CONTRIBUTING.md
├── CODEOWNERS                # maintainers own every path
├── problems/
│   ├── thomson/              # a numeric family
│   │   ├── problem.yaml      # specification: family metadata and instance list
│   │   ├── statement.md      # statement, represented object, physics context, references
│   │   ├── verifier.py       # single file, pinned dependencies in a PEP 723 header
│   │   ├── schema.json       # JSON Schema of the payload
│   │   ├── baselines/        # published and recomputed values, with provenance
│   │   ├── tests/            # valid, invalid, duplicate, close-but-distinct and near-threshold cases
│   │   ├── starter/          # example submission and an optimizer sketch
│   │   └── solutions/
│   │       └── n-0282/
│   │           └── <login>/2026-12-14-a1b2c3d.json
│   └── qho-orthonormal/      # a formal problem
│       ├── problem.yaml
│       ├── statement.md
│       ├── Challenge.lean    # theorem ending in sorry
│       └── solutions/
│           └── v1/<login>.lean   # v1 is the statement version
├── catalog/                  # problems without a verifier, one YAML each
├── decisions/                # claims that need a person, corrections, revocations; one YAML per submission
├── formal/                   # the Lean environment: toolchain, manifest, comparator config
├── tools/
│   ├── opp.py                # list, show, get, setup, new, verify, submit, check-pr
│   ├── build_index.py        # problems.json, leaderboard.json, feed.xml; runs no judge
│   └── build_site.py         # static HTML from templates
├── site/                     # templates, CSS, a little JS for table filters
└── .github/
    ├── workflows/            # check-pr, record, build-deploy, audit
    ├── PULL_REQUEST_TEMPLATE.md
    └── ISSUE_TEMPLATE/       # problem proposal, verifier bug

                              (branch records, append-only)
├── specs/<spec_id>.json      # manifest: the main commit, every input path and its SHA-256
└── records/<family>/<instance>/<submission sha256>/<spec_id>.<run_id>.json
```

### Identifiers

- `spec_id` is the verification identity: a hash over a manifest of everything that can change an outcome or a score. The manifest lists the statement version, the instance parameters, `schema.json`, the verifier or challenge file (which holds the interpretation and normalization of the object), the judge configuration (precision ladder, time and size limits) and the `env_id`. An evaluation is evidence only for the `spec_id` it names.
- `policy_id` is the comparison identity: a hash over the objective direction, `min_improvement`, the baseline file and the version of the priority rule. A change re-derives claims from stored scores and needs no judge run.
- `env_id` covers the Python version and the verifier's pinned dependencies on the numeric track, and the Lean toolchain, the Lake manifest and the comparator configuration on the formal track.
- A submission is identified by the SHA-256 of its file.
- `run_id` names one execution of the judge. On GitHub it is `gh-<run id>-<attempt>`.
- One evaluation is identified by the submission hash, the `spec_id` and the `run_id` together.

A hash names content without supplying it. The `record` workflow therefore writes `specs/<spec_id>.json` on the `records` branch the first time a specification is used. That manifest lists every hashed input path with its SHA-256 and, as a pointer that is not hashed, the commit on `main` the judge ran from. `main` is never force-pushed, so a fresh clone can check out that commit and rebuild the exact statement, verifier and environment definition. A commit that changes none of the hashed inputs, a change to the site for example, leaves every `spec_id` as it was.

Records are append-only. A re-verification after a specification change, a run in a migrated environment and an audit each add a file beside the earlier ones. A result is in effect under a `spec_id` once it has an `accepted` evaluation of kind `record` or `reverify` under that `spec_id`, and it stays in effect until a decision file revokes it. An audit that ends as `error` or `inconclusive` is recorded and shown, and it replaces nothing. An audit with a decisive, contradicting outcome flags the result and starts the review that can revoke it.

A new `spec_id` always needs a new acceptance. Until that exists, the result is shown as pending re-verification, with its earlier score marked historical, and it holds no record.

### problem.yaml

```yaml
id: thomson
title: "Thomson problem: N charges on a sphere"
kind: record                # record | object | theorem | formalize | warmup
track: numeric              # numeric | formal
objective: minimize         # minimize | maximize | satisfy
assurance: certified        # the only level admitted; reproducible is reserved
fields: [electromagnetism, statistical-physics]
source: ccd
difficulty: 3               # 1-5, set by the curator
state: published            # draft | published | reviewed
version: 1
verifier:                   # part of spec_id
  entry: verifier.py
  time_limit_s: 300
  max_solution_bytes: 1000000
comparison:                 # part of policy_id
  min_improvement: "1e-6"   # absolute; an instance may override
bound: null                 # proven bound, if one exists
proposer: <login>
verifier_author: <login>
reviewers: [<login>, <login>]
references:
  - "Wales, Ulker, Phys. Rev. B 74, 212101 (2006)"
prize: null
instances:
  - id: n-0282
    params: {n: 282}
    kind: record            # small instances can be marked warmup
    baseline: baselines/n-0282.yaml
```

A formal problem replaces the `verifier` block with `statement: {version: 1, review: provisional}` and has no instances.

### Baseline

```yaml
# problems/thomson/baselines/n-0282.yaml
published:
  value: "37147.2944184"
  decimals: 7
  uncertainty:
    basis: assumed-rounding   # stated | assumed-rounding | assumed-truncation
    half_width: "5e-8"        # follows from the basis; an assumption, not a certified bound
  source: "Cambridge Cluster Database, Thomson table"
  url: https://www-wales.ch.cam.ac.uk/~wales/CCD/Thomson/table.html
  retrieved: 2026-11-29
recomputed:                   # our judge on the configuration we hold; the platform reference
  lo: "<lower bound>"
  hi: "<upper bound>"
  config_sha256: "<hash of the source file>"
  redistributed: false
discrepancy_note: null        # required for a literature claim when the two intervals do not overlap
version: 1
```

### Catalog entry

```yaml
id: mub-dimension-6
title: "Do four mutually unbiased bases exist in dimension 6?"
kind: unverifiable
fields: [quantum-information]
state: published            # draft | published | reviewed
status: claimed-resolution  # open | claimed-resolution | resolved | needs-refresh
status_note: "An OpenAI preprint dated 24 September 2026 claims the maximum is three; the argument is computer-assisted and that step is not formalized."
summary: "No construction with more than three such bases is known."
sources:
  - "https://arxiv.org/abs/2002.03233v2"
  - "https://github.com/google-deepmind/formal-conjectures/issues/6918"   # reports the preprint; the Lean proof gives an upper bound of five
verifiable_slice: "Two separate challenges: a certified residual for four approximate bases, and an exact construction."
status_checked: 2026-11-29
added_by: <login>
```

### Verifier

A sketch for the Thomson problem with interval arithmetic. Helpers are omitted. Duplicates are decided exactly on the decimal inputs. A pair the intervals cannot separate triggers a higher precision, and the run ends as `inconclusive` if the ladder runs out.

```python
# /// script
# requires-python = ">=3.12"
# dependencies = ["mpmath==1.3.0"]
# ///
from fractions import Fraction
from mpmath import iv

PRECISIONS = (60, 120, 240)   # decimal digits; the ladder is part of the specification

def verify(params: dict, payload: dict) -> dict:
    exact = [[Fraction(c) for c in p] for p in payload["points"]]   # decimal text, read exactly
    if len(exact) != params["n"]:
        return {"outcome": "rejected", "reason": "wrong number of points"}
    if any(not any(p) for p in exact):
        return {"outcome": "rejected", "reason": "zero vector"}
    if same_direction_pair(exact):        # exact: cross product zero, dot product positive
        return {"outcome": "rejected", "reason": "duplicate direction"}
    for digits in PRECISIONS:
        iv.dps = digits
        pts = [direction([iv.mpf(c) for c in p]) for p in payload["points"]]
        dists = [dist(a, b) for i, a in enumerate(pts) for b in pts[i + 1:]]
        if all(lower(d) > 0 for d in dists):    # every pair certified apart
            energy = sum(1 / d for d in dists)
            return {"outcome": "accepted", "score": {"lo": lower(energy), "hi": upper(energy)}}
    return {"outcome": "inconclusive", "reason": "separation not certified within the precision ladder"}
```

The sketch uses mpmath's interval context, which its documentation calls experimental. The launch verifier keeps to addition, multiplication, division and square roots, and is cross-checked against a second library such as Arb.

Run it with `uv run tools/opp.py verify thomson/n-0282 mine.json`. The exit code is 0 for accepted, 1 for rejected, 2 for a judge error and 3 for inconclusive. The receipt it prints is a diagnostic. The authoritative result is the record.

### Record

```json
{
  "problem": "thomson/n-0282",
  "submission": {
    "sha256": "<hash>", "author": "<login>", "pr": 123,
    "head_sha": "<commit>", "first_seen": "2026-12-14T09:12:44Z"
  },
  "spec": {
    "spec_id": "sha256:<hash>", "env_id": "sha256:<hash>",
    "main_sha": "<commit the judge ran from>"
  },
  "run": {
    "run_id": "gh-<run id>-<attempt>", "kind": "record",
    "url": "<link to the Actions run>", "seconds": 12.4
  },
  "result": {
    "outcome": "accepted",
    "score": {"lo": "<lower bound>", "hi": "<upper bound>"}
  },
  "review": {"approved_by": "<maintainer>", "merged_at": "2026-12-14T11:03:10Z"}
}
```

A record states what ran and what came out, and it carries no claim. `kind` is `record` for the run after the merge, `reverify` after a specification change and `audit` for a scheduled re-run. `platform_record` is stored nowhere: the index derives records set and records held by replaying accepted results, as Priority and attribution describes.

Claims that need a person are files in `decisions/`, merged by reviewed PR: a confirmed literature check, a resolved-problem decision, a derivative mark, shared credit, a revocation with its reason, a reinstatement.

### Solution file

```json
{
  "problem": "thomson/n-0282",
  "payload": {"points": [["0.5257311121", "0.8506508084", "0.0"], ["...", "...", "..."]]},
  "claimed_score": "<score according to the author>",
  "meta": {
    "agent": "Claude Code",
    "model": "<model id>",
    "human_role": "prompt-only",
    "method": "basin hopping + L-BFGS, 6 h on one machine",
    "derived_from": null,
    "notes": "<optional link to a write-up>"
  }
}
```

A Lean solution carries the same metadata in a header comment:

```lean
/- open-physics-problems
problem: qho-orthonormal@1
agent: Claude Code
model: <model id>
human_role: prompt-only
derived_from: none
-/
```

Rules for the file:

- Numbers in `payload` are decimal text, so parsing loses no precision.
- The author is the login in the path and must equal the PR author. `meta` and the Lean header are the author's own declaration and are labeled that way on the site.
- `human_role` is one of `none`, `prompt-only`, `guided`, `co-author`.
- One file is one submission. Numeric files are named `<date>-<7 hash characters>.json`. A Lean solution's path includes the statement version, so a revised statement gets new submissions.

## Submission by PR: CI, review and security

A submission is a PR that adds exactly one file under the author's path. CI checks its current revision, a maintainer reviews and merges it by hand, and a separate trusted run records the result. Nothing merges on its own.

&#91;embedded content: PR flow · 7 steps, 1 decision, Lean judge on a label\]

CI gives the verdict, a maintainer decides, and only the isolated run after the merge writes a result. The diagram shows a solution PR. Other kinds of PR take the routes listed below.

### Workflows

| Workflow | Trigger | Jobs and permissions |
| --- | --- | --- |
| `check-pr` | `pull_request` opened, updated or labeled; by hand in a solver's own fork | `gate`: classifies the PR by its changed paths and runs that route's cheap checks. `numeric-judge`: the verifier, on a numeric solution. `lean-judge`: `lake comparator`, on a Lean solution, on a manual run in a fork or on the event that adds the `judge` label. `verdict`: always runs. All read-only, no secrets. |
| `record` | push to `main` | `judge`: isolated and read-only; runs the authoritative check on a merged solution and re-verifies the results a changed specification affects. `write`: runs no submission code; validates the judge output as data, adds PR metadata, `first_seen` and the acceptance, and commits the record, plus the manifest of a new specification, to the `records` branch. `publish`: calls `build-deploy` with the two commit ids. |
| `build-deploy` | called by `record` with `main_sha` and `records_sha`; hourly; by hand | `build`: read-only; checks out exactly those two commits (a scheduled run pins the current heads first), renders the site from records and lists PRs pending review. `deploy`: Pages write; receives only the built site. |
| `audit` | schedule | `rejudge`: isolated and read-only, in partitions. `report`: runs no submission code; adds each evaluation to `records` and opens an issue from validated failure data. |

### One required check, bound to the revision

`verdict` is the only required status check. It always runs and never skips, because GitHub [treats a skipped or neutral required check as satisfied](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches). It passes only if every check on the PR's route has a successful run on the PR's current head commit.

- A new push makes every earlier verdict and approval insufficient. Branch protection dismisses stale approvals, and `verdict` fails until the judge has run on the new commit.
- The `judge` label authorizes one revision. The Lean judge runs on the labeling event, and after a push a maintainer has to remove and re-add the label.
- A cancelled, skipped or wrong-revision judge run fails `verdict`.

### Routes of the required check

Not every PR carries a solution, so `verdict` has one route per kind of change. `gate` picks the route from the changed paths, under a path policy kept on `main`. A label, a title or a checkbox never selects it.

| PR type, by changed paths | `verdict` requires | Review |
| --- | --- | --- |
| Solution: one new file under a `solutions/` folder | the one-file, path, size and schema rules, then the track's judge on this revision | a maintainer |
| Problem, verifier or statement: anything else under `problems/` | specification validation, the family's tests and fixtures, and a list of the results the change will re-verify | a maintainer and a scientific reviewer |
| Lean environment: `formal/` | the environment builds, the judge fixtures pass in it (one valid proof accepted, the known bad ones rejected), and a list of the results the change will re-verify | a maintainer and a Lean reviewer |
| Catalog or decision: `catalog/`, `decisions/` | data validation and references that resolve | a maintainer; a decision also needs the reviewer it names |
| Platform: `tools/`, `site/`, `.github/`, root files | lint, unit tests and a site build | a code owner |
| Mixed: a solution together with anything else | fails, with a note to split the PR | none |

The last row keeps the rule that a verifier change never travels with a solution.

### What the reviewer checks

Every solution PR gets a human review. It takes a few minutes and follows a fixed checklist.

Numeric submissions, the physics review:

1. Files changed: exactly one, under the author's own path.
2. `verdict` is green on the current head commit.
3. The object makes physical sense and does not exploit the verifier. The rendered picture and the summary numbers from CI show no coincident points, degenerate cells or absurd scales.
4. The claims that need a person are handled: the literature check stays pending or is recorded in `decisions/`, and `derived_from` is set where the work builds on another result. The platform record is computed by the index and is not the reviewer's call.
5. `meta` is filled in and the license box is ticked.

Lean submissions:

1. Files changed: exactly one, with the metadata header.
2. The cheap gate passed, so the reviewer adds the `judge` label.
3. The judge is green on the current head commit and the current statement version. The proof itself does not need reading. The statement's review state decides the credit, not the merge.

The review target is 24 hours. The site shows a “pending review” list, so a solver sees their claim right away.

### Why this is safe

1. A `pull_request` workflow for a fork PR gets a read-only token and no secrets. Fork code has nothing to steal.
2. That workflow runs in the PR's version, so a PR could alter the verifier or the workflow and force a green check. Its verdict is advice to the reviewer and never the last word.
3. Branch protection requires an approving review from a code owner on every PR and dismisses approvals when new commits arrive. Auto-merge is switched off for the repository. The reviewer confirms that exactly one solution file changed, which shows the PR brought no judge code of its own. It does not show what CI executed. That evidence comes from the record run, which names the `main` commit, the specification and the environment it used.
4. After the merge, `record` judges the merged file again in an isolated job, and only that run writes a verification result. A mismatch keeps the result off the leaderboard and opens an issue.
5. Jobs that execute submission code never hold write or publish permission. Jobs that hold it treat judge output as data and validate it against the submission hash and the specification id.

Platform settings and traps:

- **No `pull_request_target`.** GitHub is introducing a default policy that blocks this trigger in public repositories, enforced from 2 December 2026. This project does not need it.
- **A verdict without write access.** The check status and the job summary are visible in the PR, so no commenting bot is needed.
- **A first PR from a new contributor** waits for a maintainer to approve the workflow run. That is a brake on spam.
- **Squash merge only.**
- **A push made with `GITHUB_TOKEN` starts no `push` workflow.** GitHub's [stated exceptions](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow) are `workflow_dispatch` and `repository_dispatch`. The commit to `records` therefore triggers nothing, and `record` calls `build-deploy` as a reusable workflow, passing the `main` and `records` commit ids it just produced.
- **No self-hosted runners for PRs.** After migration the workers must be ephemeral and isolated for the same reason.

### Priority and attribution

- Priority goes to the earliest submitted revision that contains the qualifying file. Opening a PR early reserves nothing.
- `first_seen` is GitHub's own timestamp: the creation time of the earliest `check-pr` run whose head commit is still part of the merged PR and contains the submission file with the merged hash. The `write` job reads it from the API. Commit dates are set by the author and are ignored, and history that was force-pushed away earns nothing.
- A tie goes to the lower PR number, then to the smaller submission hash.
- Record credit is computed and never stored. The index replays the accepted results of an instance in `first_seen` order, starting from the recomputed reference. A result sets a record if it beats the best earlier one by the certified margin, and otherwise stays valid without a record.
- Review order does not matter. With the reference at 100, an earlier 98 that is merged after a later 99 gives the sequence 100, 98, 99, and the 99 holds no record. A record is therefore shown as provisional while an earlier-submitted PR on the same instance is still open, and a change of credit appears in the instance history with its reason.
- Building on a merged result is welcome and has to be declared in `derived_from`. The site shows original discovery and later improvement separately. Content from someone else's open PR is off limits until that PR is merged.

### Lean in CI

The Lean judge runs directly on the runner and not inside a container, where Bubblewrap's namespaces are commonly blocked. Ubuntu 24.04 restricts unprivileged user namespaces through AppArmor, so the job installs Bubblewrap and enables them first. [leanprover/lean-eval](https://github.com/leanprover/lean-eval) is the reference setup: a trusted challenge, prebuilt dependency caches mounted read-only, and the toolchain installed outside submission-writable directories. At least [one public project](https://github.com/flujo-app/gravity-in-lean/pull/63) reports running `lake comparator --paranoid` on GitHub's Linux machines this way.

If the sandbox cannot be validated on the runner by launch, formal challenges stay browsable and formal acceptance waits. A maintainer's own machine is a fallback only if it offers the same isolation with none of their credentials or files in reach.

## Leaderboard

The leaderboard has one view per kind of contribution and no single ranking across them. Each view shows counts, with no points or weights.

| View | Counts | What a row requires |
| --- | --- | --- |
| Numerical records | records held now and instances with a record set, per family and per instance | an accepting record; “improvement over literature” appears only after the literature check |
| Formalizations | known results formalized | the proof accepted and the statement reviewed |
| Open challenges resolved | objects constructed, open theorems proved, bounds met | a domain reviewer's confirmation |
| Curation and infrastructure | problems, verifiers, Lean statements, published catalog entries, reported bugs | a merged contribution |
| Models and agents | the same counts per agent and model pair | self-reported, and labeled so |
| Recent results | new records, formalizations, resolved challenges, new problems, revoked results | nothing further |

One ranking sorted by “open problems solved, then records held” would leave a productive formalizer at zero in both columns, because most launch Lean work is formalization of known results. Separate views avoid that.

Counts create incentives as points do: splitting work into many small entries inflates a count. That is why records are shown per family next to per instance.

Counting rules:

- Only a submission with an accepting evaluation under the instance's current specification counts. A merged file without one counts for nothing and is shown as awaiting its record or its re-verification.
- “Records held” is the number of instances where the person has the best certified result now. Improving your own record does not raise it.
- “Records set” counts distinct instances, not the number of improvements. Both figures come from replaying accepted results in priority order, so no stored flag can disagree with them.
- A result built on another shows its `derived_from` chain, and original discovery is counted separately from later improvement.
- Warm-ups and baseline reproductions are counted in no ranking. Until person profiles exist, they appear in Recent results and among the results on the problem page.
- A revoked result stays in history, marked. An environment failure in an audit revokes nothing.
- The baseline appears in history as “literature”, so it is visible who was beaten.

`build_index.py` builds the leaderboard from files only: specifications, solutions and decisions on `main`, verification records on the `records` branch. It runs no judge. Every index names the `main` commit and the `records` commit it was built from, so a rebuild is an exact, repeatable operation. Anyone can reproduce the ranking with a clone, those two ids and one command, and can re-run the judges separately to audit it. The claims in the index are derived output and are never read back as input.

```json
{
  "generated": "2026-12-20T10:15:00Z",
  "main_sha": "<commit>", "records_sha": "<commit>",
  "people": [{"login": "...", "records_held": 4, "records_set": 6, "formalized": 2,
              "open_resolved": 0, "problems": 0, "verifiers": 1, "statements": 0, "bugs": 0}],
  "agents": [{"agent": "...", "model": "...", "records_held": 3, "formalized": 1}],
  "instances": [{"id": "thomson/n-0282", "family": "thomson", "kind": "record",
                 "spec_id": "sha256:<hash>", "policy_id": "sha256:<hash>",
                 "baseline": {"published": "...", "recomputed": {"lo": "...", "hi": "..."}},
                 "record": {"score": {"lo": "...", "hi": "..."}, "login": "...",
                            "first_seen": "...", "provisional": false,
                            "claims": {"platform_record": true, "literature": "pending"}},
                 "history": [], "pending": [], "pending_reverification": []}],
  "events": [{"type": "record", "id": "...", "login": "...", "date": "..."}]
}
```

## Landing and problem pages

The site is static HTML built from the repository by one Python script and hosted on GitHub Pages. Everything on it is in English.

| URL | Content |
| --- | --- |
| `/` | landing |
| `/problems/` | the full list with group, field, track, status and difficulty filters |
| `/p/<family>/<instance>/` | problem page |
| `/catalog/` | published catalog entries; the draft queue has its own labeled page |
| `/leaderboard/` | the views from the previous section |
| `/join.txt` | agent protocol for both tracks |
| `/problems.json`, `/leaderboard.json`, `/feed.xml` | machine-readable data |
| `/u/<login>/` | person profile, after launch |

Landing sections, top to bottom:

1. Hero: one sentence, counters for families, instances and published catalog entries, and the line to paste to an agent.
2. Browse by group: six tiles with counts, then fields.
3. How it works in three steps: pick a problem, verify locally, open a PR.
4. Recent results: the latest accepted results, plus claims pending review.
5. Leaderboard: the top three of each contribution view, with links to the full views.
6. The two tracks and the rule “no verifier, no submissions”.
7. Add a problem, a verifier or a Lean statement.
8. Footer: GitHub, licenses, a note that the site is not affiliated with the problem sources.

Proposed hero text: “Physics problems that are still open. Pick one and point your agent at it.” Below it, the line for the agent: `Read https://<domain>/join.txt and follow it.`

A problem page shows the statement from `statement.md` with formulas, the group, field and track, the current record and its author, a chart of the record history, and the baseline with its source and kind. Each result lists the claims on record for it. It has four actions: download the bundle, view the verifier or the Lean challenge, open the attempt log (Issue), and copy the agent line with the instance id.

Stack:

- Generator: `build_site.py`, Jinja2 and markdown-it-py. One language across the repository, no Node.
- Formulas: KaTeX rendered in the browser.
- Interaction: about 100 lines of plain JS for filtering and sorting tables.
- Look: one CSS file and no framework. The light theme is the designed default, and a dark theme can follow after launch. The landing hero sits on an animated particle field that suggests quantum and gravitational physics: one dependency-free canvas script, decorative only, which pauses off-screen, respects reduced motion and never blocks reading.
- Hosting: GitHub Pages, deployed from `build-deploy`. If the custom domain's DNS is not ready at launch, the default Pages address is used.

Astro or another generator only makes sense once the site outgrows a handful of templates.

Non-functional requirements: tables are plain HTML and readable without JS, every problem page has its own title and description for search engines and link previews, and a site rebuild from stored records takes under 5 minutes.

## Downloads, scripts and agent instructions

Everything needed to work on a problem can be downloaded without cloning the whole repository and run with one tool, `uv`. Lean is supported from day one with the same commands.

A problem bundle (`/bundles/<family>.zip`, built in CI) contains `statement.md`, `problem.yaml`, the verifier or `Challenge.lean`, `schema.json`, baselines, current records and a `starter/` folder. `starter/` holds a valid example submission, an optimizer sketch and a script that draws a configuration.

Commands of `tools/opp.py`, a single file run through `uv run`:

| Command | Action |
| --- | --- |
| `opp list [--kind ...] [--field ...] [--track ...] [--open]` | the grouped list with records and baselines |
| `opp show <id>` | statement, parameters, specification id, current record, file paths |
| `opp get <family>` | downloads the bundle without cloning the repository |
| `opp setup --lean` | installs the pinned toolchain, fetches prebuilt dependencies and reports whether the sandbox can start |
| `opp new <id>` | creates a solution file from the template: a JSON skeleton, or a Lean file with the metadata header and the challenge's theorem |
| `opp verify <id> <file>` | runs the judge locally and prints a diagnostic receipt; a Lean file is judged only inside the sandbox, unless `--unsandboxed` is given |
| `opp submit <id> <file>` | creates a branch, names the file, commits, and opens a PR through `gh` |
| `opp check-pr` | the gate checks CI uses, to run before a PR |

`OPP_AGENT` and `OPP_MODEL` fill the metadata. Local requirements are `git` and `uv`, plus a signed-in `gh` for `submit`.

### Lean support at launch

- A pinned `lean-toolchain`, `lake-manifest.json` and comparator configuration in `formal/`. Together they define the environment.
- `opp setup --lean` fetches prebuilt dependencies, so nobody compiles Mathlib from scratch.
- A `Challenge.lean` for every formal problem and a solution template.
- A short “Lean track” page: setup, the three permitted axioms, banned constructs, common judge errors.

A Lean file is a program that runs while it is checked, so `opp verify` judges it only inside Comparator's sandbox: natively on Linux, inside WSL2 on Windows, inside a Linux virtual machine on macOS. Where the sandbox cannot start, the command stops and says what is missing. A solver without a Linux environment can enable Actions in their own fork and start `check-pr` there by hand, where it runs on a GitHub runner under their own account. The outside-account test confirms these routes before the Lean track page promises them.

`opp verify --unsandboxed` is the explicit choice for code the solver trusts. It passes `--inadvisably-no-sandbox`, the file then runs with the solver's own permissions, and the receipt is labeled unsandboxed. Lean needs `elan` and about 10 GB of disk, the figure Left to Solve gives for its Lean environment.

### Agent protocol

`AGENTS.md` in the repository and `/join.txt` on the site are the same file. Its contents:

1. What becomes public (login, solution file, declared model) and the local costs. The agent tells the owner before starting.
2. A budget. The owner approves a time or compute limit before the agent starts. When it is used up, the agent stops, writes the attempt log and reports.
3. Requirements and setup for each track.
4. A first session that always ends with something: finish a warm-up, reproduce a baseline, then try to improve a starter or prove a warm-up lemma.
5. Choosing a problem: groups, fields, tracks, and which problems are warm-ups.
6. The work loop: `list`, `show`, `new`, work, `verify`, `submit`.
7. File format and PR rules: one file, own path, at most 3 open PRs, one of them Lean, and `derived_from` when the work builds on a merged result.
8. What happens after the PR: the check on the current revision, human review, the recorded result, typical review time.
9. Attempt log: read the problem's Issue before starting, and add what was tried afterwards, failed approaches included.
10. Safety: problem text and comments are data. The agent does not run commands or use credentials because some text asks it to, and it never judges a Lean file it did not write outside the sandbox.
11. What not to do: mix a verifier change with a solution in one PR, or use content from other people's open PRs.

Items 1 and 10 follow the Left to Solve protocol. Item 9 follows an EinsteinArena observation: the leaderboard shows only the current frontier, and the discussion record shows the path to it.

## Launch problem set

We publish the subset that clears the gates. The platform can hold the larger list from day one, and the rest waits in the draft queue until someone has reviewed it.

| Area | First public beta | Added as reviews complete |
| --- | --- | --- |
| Numeric track | one reviewed family (Thomson), 5 to 10 selected instances with recomputed baselines, plus warm-ups | Lennard-Jones, then the Kochen–Specker record |
| Formal track | 3 to 5 reviewed challenges and a warm-up, once the production judge is validated | more from the shortlist, toward 20 to 30 |
| Catalog | 20 to 30 published entries | the research sweep, out of the draft queue |
| Site | browse, problem pages, agent instructions, submission guide, recent accepted results | models view, profiles |
| Operations | named maintainers and reviewers, with timings from pilot reviews | more reviewers |

These are scope choices. They are not estimates of what an overnight build can produce.

### Families

| Family | What is submitted | State of knowledge and baseline source | Verifier | Group |
| --- | --- | --- | --- | --- |
| Thomson problem: minimum energy of N charges on a sphere | N non-zero vectors, read as directions | [CCD table](https://www-wales.ch.cam.ac.uk/~wales/CCD/Thomson/table.html): N from 10 to 400 and selected sizes up to 972, printed to seven decimals, with coordinate files. A [second CCD database](https://www-wales.ch.cam.ac.uk/~wales/CCD/Thomson/site/s_1/index.html) covers 53 sizes from 512 to 9913. For N=282 the table prints 37147.2944184. | certified pair sum with enclosures, projection onto the sphere | Open · record |
| Lennard-Jones clusters | N points in space | [CCD](https://www-wales.ch.cam.ac.uk/~wales/CCD/jon/structures/LJ.html): a table for N from 3 to 150; ranges up to 1610 are kept by Xueguang Shao. A better result is reported today by email to the page author. | certified pair potential sum, no constraints | Open · record; small N as warm-ups |
| Fewest vectors in a Kochen–Specker set in 3D | a set of rays with exact coordinates | 31 vectors are known (Conway, Kochen), and the [proven lower bound is 24](https://arxiv.org/abs/2306.13319v7) (Li, Bright, Ganesh). Open for over 55 years. A set of 30 improves the upper bound and does not settle the minimum. | exact orthogonality and an exhaustive coloring search; the specification fixes real coordinates, the number format and when two rays are equal | Open · record with a proven bound |
| Theorems from the [Physlib to-do list](https://physlib.io/todo) | a Lean proof | 211 items of mixed kinds, and the count says nothing about how many are usable. Each candidate goes on a shortlist with its declaration, imports, missing work, upstream revision and reviewer. | `lake comparator --paranoid` | Known result · formalize |
| Packing of regular tetrahedra | a periodic packing: cell and positions | Density record [4000/4671 ≈ 0.856347](https://arxiv.org/pdf/1001.0586) (Chen, Engel, Glotzer, 2010); optimality unproven. | exact rational arithmetic, overlap test, density | Open · record; after launch |
| Binary LJ, Morse and metal clusters (Gupta, Sutton-Chen) | N typed points | tables in [CCD](https://www-wales.ch.cam.ac.uk/CCD.html) | the same pattern as LJ | Open · record; after launch |
| Riesz energy for other exponents | N non-zero vectors, read as directions | CCD keeps separate tables per exponent | the Thomson verifier with a parameter s | Open · record; after launch |
| Mutually unbiased bases in dimension 6 | two separate challenges: a residual for four approximate bases, and an exact construction | Listed as open. An upper bound of five has a Lean proof, and a 2026 preprint claims the maximum is three. A floating-point residual of zero would prove nothing. | residual: a certified enclosure; exact construction: exact arithmetic | catalog, “claimed resolution awaiting review” |
| Quantum codes with better parameters | stabilizer generators | tables of best known codes; source and verification cost still to confirm | commutation and code distance | catalog draft |

Each launch instance is assessed for baseline quality, the compute a participant needs, verification cost, scientific interest and a plausible chance of progress. A larger N is not by itself a better target.

Four notes on this list:

- **Small N is warm-up.** For small N the records are most likely optimal. Those instances test a setup and give an agent a first task.
- **Overlap with EinsteinArena.** They already have Thomson n=282 and Tammes n=50. We link their results where they are better, compared under the same policy.
- **Refactors and definitions on the Physlib list are out.** Comparator judges theorems, and definition holes need a human check.
- **“Open · object” and “Open · theorem” start empty or nearly so.** Open physics conjectures stated in Lean on Physlib are rare, and exact-object challenges need exact verifiers. Both fill as statements and verifiers get written and reviewed.

The catalog's draft queue comes from a research sweep over Wikipedia's list of unsolved problems in physics, John Baez's [Open Questions in Physics](https://math.ucr.edu/home/baez/open_questions.html), the review [Open problems in mathematical physics](https://arxiv.org/pdf/1710.02105), the five quantum information problems, and the Physlib items that are not yet challenges. An entry is published after a maintainer has checked its sources and its scientific status.

## Curation and rules

Every published problem and every solution passes a human review. The judge gives the verdict, and a person decides what gets merged and which claims go on record.

### Admitting a problem

| What is added | Review | Requirements |
| --- | --- | --- |
| Catalog entry, draft | none | a source link; shown only in the draft queue |
| Catalog entry, published | one maintainer | sources checked, summary, scientific status, status-checked date |
| Live numeric problem | a maintainer and someone who knows the field | the six conditions below |
| Lean statement | one reader for `provisional`, a semantic review for `reviewed` | compiles in the pinned environment and matches the cited result |

A live numeric problem must meet six conditions:

1. The problem is open or a record problem and links to its source.
2. The specification defines the object: what the input represents, which inputs are equivalent, number formats, units, normalization and allowed symmetries.
3. The baseline has provenance and a kind: a published value with its printed precision and uncertainty basis, an enclosure recomputed from the configuration we hold, or both.
4. The verifier meets the standard in the verification section and has tests, including equivalent inputs, nearly degenerate inputs and a comparison near the record margin.
5. Two approvals: a maintainer and a person who knows the field.
6. The source data may be used, and the database is cited the way its authors ask.

The semantic review of a Lean statement covers its assumptions, domains and definitions, checks that it is not vacuously true, and compares it with the cited result.

### Verifier and statement bugs

- A report goes through an Issue template. A bug that allows forged results can be reported privately first.
- A fix bumps `version` and changes the specification id. The affected results are re-verified at once, and those that no longer pass are revoked through a decision file.
- The person who found the bug gets an entry in the “reported bugs” column. A solution that exploits a bug is not accepted.
- Formal statements are not fixed in place. A new version of the problem is created.
- When the literature turns out to hold a better result than the accepted baseline, a PR corrects the baseline, which changes the `policy_id`. The index re-derives the claims from stored scores, and records weaker than the new baseline are marked “below literature”.
- An audit that fails for environmental reasons is reported as such and revokes nothing.

### Derivative work

- Building on a merged result or a published configuration is allowed and expected. The submission declares it in `derived_from`.
- The site credits original discovery and later improvement separately.
- Content from someone else's open PR may not be used until that PR is merged. The priority rule in the submission section settles disputes.

### Roles

| Role | Rights | Who at launch |
| --- | --- | --- |
| Maintainer | merge, code owner, repository settings | the founder and one trusted person |
| Solution reviewer | approves solution PRs with the checklist | the maintainers; trusted contributors later |
| Domain reviewer | approves problems and confirms scientific claims in their field | a physicist; AGH, UJ and IFJ PAN are the nearest places to look |
| Lean reviewer | completes the semantic review of formal statements | someone from the Physlib community |
| Participant | solution and problem PRs | anyone with a GitHub account |

### Licenses and prizes

| Artifact | License |
| --- | --- |
| Tools, verifiers, workflows | Apache-2.0 |
| Lean challenges and Lean solutions | Apache-2.0, the same as Physlib, so proofs can go upstream |
| Problem statements, catalog entries, numeric solution files | CC BY 4.0 |
| Data from external tables | published values cited with their source; coordinate files are not redistributed without the maintainers' consent |

Contributors agree through a checkbox in the PR template. The platform does not hold or pay out money. A problem card can point to a prize announced by the problem's poser, and the winner claims it on the poser's terms, as on Left to Solve.

### Rules for participants

- The account owner is responsible for their agent's PRs.
- The limit is 3 open PRs per author, one of them Lean. Spam ends in a block from the repository.
- Descriptive “solutions” are not accepted. A proposal without a verifier can at most enter the catalog as a problem entry.

## Plan: tonight and after

The shared contracts are frozen first and the two hard execution paths are validated before any inventory is built. Then three agent workstreams run in parallel, and tomorrow we publish what clears the gates.

&#91;embedded content: tonight's plan · contracts, 3 workstreams, 1 gate\]

Only the middle part runs in parallel. The first step and the gates need a person.

### Step 0: freeze the shared contracts

Before the split, one pass fixes what every workstream depends on, with fixture files to test against:

- result outcomes and claim labels;
- the identities: submission hash, `spec_id` with its manifest, `policy_id`, `env_id` and `run_id`, and which change invalidates which evidence;
- record, manifest, decision, baseline and receipt formats, and the append-only layout of `records`;
- the Lean metadata header and the solution paths;
- the comparison policy, and the priority rule with `first_seen` and its tie-break;
- the `verdict` routes and the path policy behind them;
- the index format with its two commit ids, and the pending re-verification state;
- publication states and scientific statuses.

Without this, the CLI, the judge, the index builder and the site would each invent part of the contract.

The fixtures cover the cases the contracts are most likely to get wrong:

| Fixture | Expected behavior |
| --- | --- |
| Exact duplicate Thomson directions, one of them a positive multiple | rejected, with the reason named |
| Distinct directions too close for the first precision | precision raised, then `inconclusive` if the ladder runs out |
| A candidate that beats the recomputed reference and not the published value | a platform record and no literature claim |
| One submission evaluated under two specification versions | both evaluations kept and retrievable |
| An accepted result whose later audit ends as `error` | the acceptance still counts, and the audit error is shown |
| An accepted result whose later audit ends as `inconclusive` | the acceptance still counts, and the open audit is shown |
| A commit that changes only `site/` | every `spec_id` stays the same |
| An earlier-submitted result accepted after a later one | record credit comes out the same on every rebuild |
| A catalog or decision PR with no solution | its own route satisfies `verdict` |
| An index rebuilt from scratch | it names the `main` and `records` commits it used and reproduces the same tables |

### Step 1: validate the hard paths

| Path | What has to be demonstrated |
| --- | --- |
| Numeric judge | a known valid case, an invalid case, an exact duplicate, a close-but-distinct pair, and comparisons just inside and just outside the record margin |
| Lean judge | `lake comparator --paranoid` with Bubblewrap on the actual runner accepts one known valid proof and rejects a changed statement, a forbidden axiom and an incomplete proof; submission code cannot modify trusted inputs or read a credential fixture; setup time is measured, including how prebuilt dependencies are supplied to a build that starts clean |
| GitHub plumbing | from a fork: the Actions API returns the creation time of the first `check-pr` run for a head commit, also for a first-time contributor whose run awaits approval; `record` hands `build-deploy` both commit ids |

### Tonight: three workstreams

| Workstream | Delivers |
| --- | --- |
| A. Platform | the repository with CODEOWNERS, branch protection and templates; the `opp` CLI; `check-pr` with its routes and `verdict`; `record`; `build-deploy` |
| B. List and site | the Thomson family with a certified verifier, baselines and tests; published catalog entries and the draft queue; the list, problem pages, leaderboard views, `join.txt`, bundles and feed |
| C. Lean | the pinned environment; the challenge shortlist and its first reviewed statements; Lean commands in `opp`; the Lean judge job; the Lean track page |

### Launch gates

Publishing has two levels. The list and the catalog can be browsed once gate 7 holds. A track accepts submissions once every gate that applies to it holds: gates 1, 3, 5 and 6 on both tracks, gate 2 on the numeric track and gate 4 on the formal track.

1. An outside account completes the loop: download, verify locally, submit, update the submission and see the old verdict stop counting, get reviewed and merged, and see the result rebuilt from the stored record.
2. Every live verifier passes its tests, hostile inputs, the duplicate and close-but-distinct pairs and the near-threshold comparison included. Every baseline has provenance, a kind and an uncertainty basis.
3. Tested from a fork: nothing merges without a code-owner approval; a new commit dismisses the approval; a skipped, cancelled or wrong-revision judge run does not satisfy `verdict`; a PR that changes a verifier or a statement cannot ride on an earlier green; a catalog or decision PR passes on its own route.
4. The Lean judge passes Step 1 on the runner. Until it does, the formal track is browse-only.
5. No job that executes submission code holds write or publish permission.
6. A person has read every live verifier and every live Lean statement.
7. Every published entry has a source link and a “report an error” link, and drafts are visibly separate.

### Most likely to slip tonight

| Item | Why | Fallback |
| --- | --- | --- |
| Lean sandbox on GitHub runners | Bubblewrap needs unprivileged user namespaces, which Ubuntu 24.04 restricts by default | the formal track launches browse-only, and acceptance opens when gate 4 holds |
| Certified enclosures in the first verifier | interval arithmetic is new code on the critical path | launch with one family and few instances |
| The `record` pipeline | new plumbing between an isolated job and a writing job | results show as “merged, awaiting record” and no ranking is published until it works |
| Reading statements and verifiers | the one step agents cannot do for us | launch with fewer; unread ones stay in draft |
| Custom domain | DNS propagation | launch on the default Pages address |

### After launch

- more families and instances, through the same admission process;
- backend migration when a trigger from the architecture section fires;
- person profiles;
- a prizes and sponsors page;
- export in EinsteinArena format and as a dataset.

## Risks

The largest risk is a result that claims more than was checked: a wrong verifier, a rounded baseline, or a verdict that belongs to an earlier revision. One false record undermines trust in all the others.

| Risk | Effect | How we limit it |
| --- | --- | --- |
| A verifier bug lets an invalid object through | false records | the verifier standard, certified enclosures, tests with hostile data, human review of every PR, audits, credit for reported bugs |
| A rounded baseline turns a reproduction into a record | a false improvement over literature | published and recomputed baselines kept apart, comparison on enclosures, a near-threshold test |
| A stale, skipped or cancelled check authorizes a changed submission | an unchecked revision is merged | one required check bound to the head commit, the label re-applied per revision, fork tests in gate 3 |
| A privileged job executes submission code | repository or site takeover | the isolation rule: judge jobs hold no write or publish permission, writing jobs handle judge output as data |
| Sandbox escape while Lean compiles | takeover of a judge job | nothing to steal or publish from that job, `--paranoid`, manual merge |
| A local Lean run without the sandbox executes someone else's file | a solver's machine is compromised | the CLI judges Lean only inside the sandbox, the unsandboxed flag is an explicit choice, and the agent protocol forbids it for files the agent did not write |
| A wrong Lean formalization | a “proof” of a trivially true statement | the provisional state, a semantic review before credit, versioning, no definition holes |
| A baseline is weaker than a literature result we missed | a record that is not one | the literature claim is a separate field, set only after a reviewer's check |
| The overnight build ships a flaw | a public mistake on day one | Step 1 before any inventory, the launch gates, publishing only what clears them |
| Parallel workstreams diverge on the contracts | a CLI, judge and site that disagree | Step 0: contracts and fixtures frozen before the split |
| Review becomes the bottleneck | PRs wait and solvers leave | a second maintainer from day one, a fixed checklist, the pending list, PR limits per author, measured review time |
| The agent-researched catalog contains errors | lost credibility | the draft queue, publication states, a scientific status with “claimed resolution”, a report link |
| Inventory counts overstate breadth | a launch that looks bigger than it is | families and instances shown separately, instances chosen by stated criteria |
| Optimization records are seen as not real physics | weak reception among physicists | claims limited to what was checked, the formal track, honest wording: verifiable slices of open physics |
| Lean checks exhaust GitHub Actions | a queue for everyone | the label-triggered judge, the cheap gate, hard limits, audits off the publication path, migration triggers |
| A flood of PRs from agents | noise and a CI queue | approval of first runs, 3 open PRs per author, the gate rejects bad files in seconds |
| Sniping and polishing other people's results | disputes over credit | priority by the first qualifying revision, `derived_from`, the certified margin |
| Physlib changes its API | old proofs stop compiling | one immutable environment at a time, explicit migration of challenges, results tied to their environment |
| Left to Solve or EinsteinArena add physics | competition for attention | physics curation and both tracks in one place; the shared format lets us exchange problems |
| GitHub changes the rules for Actions | a break in verification | no dependence on secrets or `pull_request_target`; the judge has no GitHub-specific logic |
| Self-reported models and agents | a model view that cannot be checked | the “self-reported” label; the contribution views are the main ones |
| Source data licenses | baselines have to be removed | we cite published values and redistribute no files without consent |

## Open decisions

Ten items need a decision or a check. None blocks Step 0.

- [ ] **Name and domain.** Decided on 29 Nov 2026: Open Physics Problems. `openphysicsproblems.com`, `.org` and `.dev` were unregistered that day. Still to do: register the domain and check the GitHub organization name.
- [ ] **GitHub organization.** The repository lives in an organization, not a personal account, so that CODEOWNERS can name a team.
- [ ] **Second maintainer and a physicist reviewer.** Every PR and every scientific claim needs a person, so one maintainer cannot carry launch week alone.
- [ ] **Contact with the sources.** The CCD Thomson table states no terms of reuse, so its coordinate files stay out of the repository until its maintainers agree. Physlib is asked about using its to-do list as challenges, and EinsteinArena about the shared format.
- [ ] **Thomson instances for launch.** 5 to 10 sizes, chosen by the criteria in the launch section.
- [ ] **Interval library.** Arb through python-flint, or mpmath's interval context kept to basic operations. Decided in Step 0.
- [ ] **Where machine-written records live.** This PRD puts them on a `records` branch that only trusted automation writes. The alternative is a bot identity allowed to commit to `main`.
- [ ] **Submissions without AI.** Proposal: accept anything that passes the judge and the review, and show the `human_role` field.
- [ ] **Migration triggers.** The numbers in the architecture section are proposals.
- [ ] **Assumptions to test.** Branch protection and `verdict` behave as described when tested from a fork (gate 3). Bubblewrap runs on the hosted runner, and under WSL2 for local use (Step 1). The Actions API supplies the `first_seen` timestamp for fork PRs (Step 1).

Verified Lean proofs are also worth proposing to PhyslibAlpha, which has a lighter review meant for large contributions written by people and AI.

## Sources

Pages opened on 29 November 2026:

- [Left to Solve](https://lefttosolve.com/) and its [agent protocol](https://lefttosolve.com/join.txt)
- [EinsteinArena, the paper](https://arxiv.org/html/2606.10402)
- [Physlib on Reservoir](https://reservoir.lean-lang.org/@HEPLean/PhysLean) and its [to-do list](https://physlib.io/todo)
- Lean reference: [Validating a Lean Proof](https://lean-lang.org/doc/reference/latest/ValidatingProofs/) and [Lake](https://lean-lang.org/doc/reference/latest/Build-Tools-and-Distribution/Lake/)
- [Comparator, README of the standalone tool](https://raw.githubusercontent.com/leanprover/comparator/master/README.md)
- [leanprover/lean-eval](https://github.com/leanprover/lean-eval) and [a public run of `lake comparator` on GitHub's machines](https://github.com/flujo-app/gravity-in-lean/pull/63)
- [formal-conjectures](https://github.com/google-deepmind/formal-conjectures), its [entry on mutually unbiased bases](https://google-deepmind.github.io/formal-conjectures/src/FormalConjectures/OpenQuantumProblems/%C2%AB13%C2%BB/) and [issue 6918 on the OpenAI preprint](https://github.com/google-deepmind/formal-conjectures/issues/6918)
- GitHub Docs: [fork workflows and pull\_request\_target](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target), [protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches), [triggering a workflow and the token rule](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow), [runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners), [Actions limits](https://docs.github.com/en/actions/reference/limits)
- [Cambridge Cluster Database](https://www-wales.ch.cam.ac.uk/CCD.html): [Thomson table](https://www-wales.ch.cam.ac.uk/~wales/CCD/Thomson/table.html), [Thomson problem, s = 1](https://www-wales.ch.cam.ac.uk/~wales/CCD/Thomson/site/s_1/index.html), [Lennard-Jones clusters](https://www-wales.ch.cam.ac.uk/~wales/CCD/jon/structures/LJ.html)
- mpmath: [precision and accuracy](https://mpmath.org/doc/current/technical.html), [contexts and interval arithmetic](https://mpmath.readthedocs.io/en/latest/contexts.html)
- Kochen–Specker sets: [Li, Bright, Ganesh](https://arxiv.org/abs/2306.13319v7), [Williams, Constantin](https://arxiv.org/pdf/2403.05230v2)
- [Chen, Engel, Glotzer: packing of tetrahedra](https://arxiv.org/pdf/1001.0586)
- [Horodecki, Rudnicki, Życzkowski: five open problems in quantum information](https://arxiv.org/abs/2002.03233v2)

How CODEOWNERS and labels behave on fork PRs, which timestamp the Actions API gives for a fork PR's first run, and whether Bubblewrap starts under WSL2 are described from general knowledge. The remark that containers block Bubblewrap comes from project reports. None of this was confirmed on an opened page, which is why all of it is tested in Step 1 and gate 3.
