# Requirements slice B: architecture and data contracts

| id | PRD section | requirement (one checkable sentence) | kind | acceptance check | owning slice | needs a person |
| --- | --- | --- | --- | --- | --- | --- |
| R-B-01 | Architecture L263 | In `check-pr`, every job that executes submission code (`numeric-judge`, `lean-judge`) declares read-only `permissions` and has no write permission. | security | W6 | workflows | no |
| R-B-02 | Architecture L263 | The `record` `judge` job, which runs the merged solution and re-verifications, declares read-only `permissions`. | security | W6 | workflows | no |
| R-B-03 | Architecture L263 | On a real merge, the run log of the `record` judge job shows its token as read-only. | security | W5 | record-pipeline | no |
| R-B-04 | Architecture L263 | The `audit` `rejudge` job declares read-only `permissions`. | security | W6 | workflows | no |
| R-B-05 | Architecture L263, D-001 | No job that executes submission code references any secret, and the Netlify token is referenced only by the `build-deploy` `deploy` job (the PRD's "publishing credentials" are the Netlify token, per D-001). | security | unit:workflow-scan secret references | workflows | no |
| R-B-06 | Architecture L263, D-001 | The `deploy` job runs no submission code and receives only the built site artifact. | security | unit:workflow-scan deploy inputs | workflows | no |
| R-B-07 | Architecture L263 | Every job that executes submission code is separate from every job that holds write or publish permission, and hands it only data artifacts (strict reading of "isolated job"). | security | unit:workflow-scan job separation | workflows | no |
| R-B-08 | Architecture L263 | Every compilation of a Lean proof, including the compilations after acceptance (`record`, `reverify`, `audit`), goes through the same sandboxed judge entry point as the PR check ("an accepted Lean proof is still a program each time it is compiled"). | security | unit:workflow-scan lean entry point | lean | no |
| R-B-09 | Architecture table L267 | A submission's identity is the GitHub login of the PR author, stored as `submission.author`. | contract | W5 | record-pipeline | no |
| R-B-10 | Architecture table L268 | Specifications, solutions and decisions are files on `main`, and verification records are files on the `records` branch only. | contract | W5 | record-pipeline | no |
| R-B-11 | Architecture table L268 | The index and the site are built only from the `main` and `records` commits they are given, and no other datastore exists. | behaviour | I1 | index | no |
| R-B-12 | Architecture table L269 | A solution arrives as a pull request from a fork. | behaviour | W9 | workflows | yes |
| R-B-13 | Architecture table L270 | Judge jobs run on GitHub-hosted standard runners (`runs-on: ubuntu-24.04` per D-005) and never on self-hosted runners. | security | unit:workflow-scan runs-on | workflows | no |
| R-B-14 | Architecture table L271 | Maintainers review and merge by hand, so repository auto-merge is off. | security | W10 | workflows | no |
| R-B-15 | Architecture table L272 | Each problem has exactly one GitHub Issue for discussion and its attempt log (the PRD does not say where the issue reference is stored; strict reading: one issue per problem, and its link resolves). | content | unit:index issue-per-problem | site | no |
| R-B-16 | Architecture table L273 | The read API consists of static `problems.json`, `leaderboard.json` and `feed.xml`, and each file validates. | contract | S4 | index | no |
| R-B-17 | Architecture table L273, D-001 | The deployed Netlify site serves `problems.json`, `leaderboard.json` and `feed.xml`. | behaviour | S5 | site | no |
| R-B-18 | Architecture table L274, D-001 | `build-deploy` publishes the site as static files to Netlify (GitHub Pages in the PRD, Netlify per D-001; blocked until the Netlify token secret exists). | behaviour | S5 | site | no |
| R-B-19 | Architecture table L274, D-001 | The custom domain serves the Netlify site (the PRD's custom domain on Pages, Netlify per D-001). | behaviour | HUMAN-6 (domain and DNS; DECISIONS D-013 reads gate 6's Pages setup as the Netlify site and deploy token) | site | yes |
| R-B-20 | Architecture table L275, D-001 | CI builds ZIP bundles, they are deployed with the site on Netlify, and every bundle link resolves. | behaviour | S4 | site | no |
| R-B-21 | Architecture table L275 | The site's raw-file download links point at the file's path in the repository (they need authentication while the repository is private, D-002). | behaviour | unit:site raw links | site | no |
| R-B-22 | Architecture L261, L303 | The numeric judge has no GitHub-specific logic: it gives the same result with every `GITHUB_*` variable unset and makes no GitHub API call. | design | unit:numeric-judge runs outside Actions | numeric-judge | no |
| R-B-23 | Architecture L261, L303 | The Lean judge has no GitHub-specific logic: it gives the same result with every `GITHUB_*` variable unset and makes no GitHub API call. | design | unit:lean-judge runs outside Actions | lean | no |
| R-B-24 | Architecture L261, D-001 | At launch, nothing outside GitHub is used except the Netlify deploy target: there is no server, queue or database. | design | unit:workflow-scan external services | workflows | no |
| R-B-25 | Three operations L281 | The site rebuild renders from stored records and executes no submission code. | security | S1 | site | no |
| R-B-26 | Three operations L281 | A full site rebuild finishes in under 5 minutes. | behaviour | S1 | site | no |
| R-B-27 | Three operations L282 | `record` judges every newly merged submission. | behaviour | W5 | record-pipeline | no |
| R-B-28 | Three operations L282 | `record` re-judges every result that a specification change affects, as kind `reverify`. | behaviour | I3 | record-pipeline | no |
| R-B-29 | Three operations L282 | The numeric judge stops a submission at its time limit, which is at most 5 minutes (`time_limit_s` ≤ 300). | behaviour | unit:numeric-judge time limit | numeric-judge | no |
| R-B-30 | Three operations L282, L296 | Every Lean judge job sets `timeout-minutes: 30`. | behaviour | unit:workflow-scan lean timeout | lean | no |
| R-B-31 | Three operations L283 | The audit runs on its own schedule, off the publication path: `record` and `build-deploy` neither call it nor wait for it. | design | unit:workflow-scan audit triggers | workflows | no |
| R-B-32 | Three operations L283 | The audit re-runs every applicable check in partitions that together cover every in-effect result exactly once. | behaviour | unit:audit partitions | workflows | no |
| R-B-33 | Three operations L285 | An audit that cannot finish records an environment failure (`error`) and revokes nothing on its own. | behaviour | W8 | record-pipeline | no |
| R-B-34 | GitHub Actions L289 | Lean setup time and Lean check time are measured on the GitHub-hosted runner and recorded with the runner class (D-004). | content | W7 | lean | no |
| R-B-35 | GitHub Actions L289 | No Lean throughput figure appears on the site or in the docs until that measurement exists ("no throughput is promised before the validation step"). | content | unit:docs grep throughput | docs | no |
| R-B-36 | Lean capacity L293 | `gate` runs before any judge job (`needs: gate`). | behaviour | unit:workflow-scan gate first | workflows | no |
| R-B-37 | Lean capacity L293 | `gate` finishes in seconds on a solution PR. | behaviour | unit:gate timing | workflows | no |
| R-B-38 | Lean capacity L293 | `gate` rejects a Lean solution PR that changes more than one file. | security | unit:gate one file | workflows | no |
| R-B-39 | Lean capacity L293 | `gate` rejects a Lean file above a size limit (the PRD gives no Lean value; strict reading: a fixed limit in the judge configuration, and so inside the `spec_id` manifest). | security | unit:gate lean size | lean | no |
| R-B-40 | Lean capacity L293 | `gate` rejects a Lean file containing `sorry`, `axiom`, `native_decide` or `unsafe` (strict reading: any occurrence, comments included). | security | unit:gate banned tokens | lean | no |
| R-B-41 | Lean capacity L294 | On a PR, `lean-judge` runs only on the `labeled` event that adds `judge` (or on a manual run in a fork), never on open or push. | security | unit:workflow-scan lean-judge trigger | workflows | no |
| R-B-42 | Lean capacity L294 | The `judge` label authorizes one revision: after a push, `verdict` fails until the label is removed and re-added and the judge passes on the new head. | behaviour | W2 | workflows | no |
| R-B-43 | Lean capacity L294 | A contributor without triage rights cannot add the `judge` label. | security | W9 | workflows | yes |
| R-B-44 | Lean capacity L295 | A solver can run the same Lean judge locally with `opp verify`, sandboxed, using the pinned comparator configuration. | behaviour | C2 | cli | no |
| R-B-45 | Lean capacity L295 | `check-pr` can be started by hand in a solver's own fork, and it then runs the track's judge. | behaviour | W9 | workflows | yes |
| R-B-46 | Lean capacity L296 | A Lean solution PR fails when its author already has another open Lean solution PR. | behaviour | unit:gate open Lean PR limit | workflows | no |
| R-B-47 | Lean capacity L296 | A newer `check-pr` run cancels the older run on the same PR (concurrency group per PR, `cancel-in-progress: true`). | behaviour | unit:workflow-scan concurrency | workflows | no |
| R-B-48 | Lean capacity L297 | Only trusted workflows running on `main` save dependency caches. | security | unit:workflow-scan cache save | workflows | no |
| R-B-49 | Lean capacity L297 | PR runs only restore caches: no PR-triggered workflow has a save step or an action that saves a cache by itself, and no cache entry exists under a `refs/pull/*` ref (strict reading of "cannot write them"). | security | unit:actions-cache API refs | workflows | no |
| R-B-50 | Give up L307 | No problem can be leased: an instance takes results from any number of authors, and all of them are ranked. | behaviour | I2 | index | no |
| R-B-51 | Give up L307 | On a formal problem, the proof credit goes to the first correct submission, meaning the accepted proof of that statement version with the earliest `first_seen`. | behaviour | unit:index first proof wins | index | no |
| R-B-52 | Give up L308 | There is no hidden test data: the verifier, the tests and the judge configuration are public files in the repository, and the judge reads no other input. | content | unit:judge inputs | numeric-judge | no |
| R-B-53 | Give up L309, D-001 | Within minutes of a record being committed, `record` calls `build-deploy` and the Netlify site shows the result. | behaviour | W5 | record-pipeline | no |
| R-B-54 | Give up L310 | The largest live instance verifies within the per-submission budget on a GitHub-hosted runner. | behaviour | unit:numeric-judge largest-instance timing | numeric-judge | no |
| R-B-55 | Repo structure L318 | Problem specifications on `main` change only through a reviewed PR (code-owner review required). | security | W10 | workflows | no |
| R-B-56 | Repo structure L318 | `records` holds one manifest per `spec_id`, written by trusted automation. | contract | I3 | record-pipeline | no |
| R-B-57 | Repo structure L320 | Only the `record` `write` job and the `audit` `report` job push to `records`. | security | unit:workflow-scan records writers | workflows | no |
| R-B-58 | Repo structure L320 | Each evaluation is one file, and that file is never overwritten. | contract | I4 | record-pipeline | no |
| R-B-59 | Repo structure L321 | Trusted automation writes the acceptance into the record at merge. | contract | W5 | record-pipeline | no |
| R-B-60 | Repo structure L321, L520 | Claims that need a person, attribution, corrections and revocations are YAML files in `decisions/` on `main`, merged by reviewed PR. | contract | W3 | contracts | no |
| R-B-61 | Layout L348 | `decisions/` holds one YAML per submission (a resolved-problem decision has no submission; strict reading: per-submission files keyed by hash plus per-problem files keyed by problem id, fixed in Step 0). | contract | unit:schema-decision layout | contracts | no |
| R-B-62 | Layout L325–328 | The root of `main` contains `README.md`, `AGENTS.md`, `CONTRIBUTING.md` and `CODEOWNERS`. | content | unit:layout root | docs | no |
| R-B-63 | Layout L326 | `AGENTS.md` is byte-identical to the deployed `/join.txt`. | content | S4 | docs | no |
| R-B-64 | Layout L328 | `CODEOWNERS` has a rule that gives the maintainers ownership of every path. | security | unit:codeowners catch-all | workflows | no |
| R-B-65 | Layout L328 | A person chooses the owners named in `CODEOWNERS`. | security | HUMAN-2 | workflows | yes |
| R-B-66 | Layout L330–338 | Every numeric family folder contains `problem.yaml`, `statement.md`, `verifier.py`, `schema.json`, `baselines/`, `tests/`, `starter/` and `solutions/`. | contract | unit:layout numeric family (no `solutions/` placeholder: the gate routes any other file under `solutions/` to `invalid`, path-policy.yaml `solutions_area`, so the folder appears with the first merged solution) | contracts | no |
| R-B-67 | Layout L332 | `statement.md` gives the statement, the represented object, the physics context and references. | content | unit:layout statement sections (the self-test; `problems/thomson/statement.md` has no physics context section yet) | contracts | yes |
| R-B-68 | Layout L333 | `verifier.py` is a single file, and its PEP 723 header pins every dependency to an exact version. | contract | unit:verifier header pins | numeric-judge | no |
| R-B-69 | Layout L334 | `schema.json` is a JSON Schema, and the gate validates every solution payload of the family against it. | contract | unit:gate schema | contracts | no |
| R-B-70 | Layout L336 | `tests/` holds valid, invalid, duplicate, close-but-distinct and near-threshold cases, and the family's test run executes them all. | content | unit:family tests | numeric-judge | no |
| R-B-71 | Layout L337 | `starter/` holds an optimizer sketch and an example submission that validates against `schema.json`. | content | unit:starter | numeric-judge | no |
| R-B-72 | Layout L339–340 | A numeric solution lives at `problems/<family>/solutions/<instance>/<login>/<date>-<7 hash chars>.json`. | contract | unit:gate path policy numeric | contracts | no |
| R-B-73 | Layout L341–344 | A formal problem folder contains `problem.yaml`, `statement.md` and `Challenge.lean`, and the theorem in `Challenge.lean` ends in `sorry`. | contract | unit:layout formal | lean | no |
| R-B-74 | Layout L345–346 | A Lean solution lives at `problems/<id>/solutions/v<statement version>/<login>.lean`. | contract | unit:gate path policy lean | contracts | no |
| R-B-75 | Layout L347 | `catalog/` holds one YAML per problem without a verifier (strict reading: the file name equals the entry `id`). | contract | unit:schema-catalog layout | catalog | no |
| R-B-76 | Layout L349 | `formal/` holds the Lean environment: the toolchain, the Lake manifest and the comparator configuration. | contract | unit:layout formal env | lean | no |
| R-B-77 | Layout L351 | `tools/opp.py` provides the subcommands `list`, `show`, `get`, `setup`, `new`, `verify`, `submit` and `check-pr`. | contract | unit:cli subcommands | cli | no |
| R-B-78 | Layout L352 | `tools/build_index.py` writes `problems.json`, `leaderboard.json` and `feed.xml` and runs no judge. | security | S1 | index | no |
| R-B-79 | Layout L353 | `tools/build_site.py` renders static HTML from the templates in `site/`. | contract | S1 | site | no |
| R-B-80 | Layout L354 | Site JavaScript is limited to table filters, with the landing canvas of BUILD_BRIEF §7 aside, so lists and tables are complete without it ("a little JS for table filters"). | design | unit:site js scope | site | no |
| R-B-81 | Layout L356 | `.github/workflows/` contains `check-pr`, `record`, `build-deploy` and `audit`. | contract | unit:layout workflows | workflows | no |
| R-B-82 | Layout L357–358 | `.github/` holds `PULL_REQUEST_TEMPLATE.md`, plus `ISSUE_TEMPLATE/` with a problem-proposal template and a verifier-bug template. | content | unit:layout templates | docs | no |
| R-B-83 | Layout L361 | Each manifest lives at `specs/<spec_id>.json` on `records`. | contract | I3 | record-pipeline | no |
| R-B-84 | Layout L362 | Each record lives at `records/<family>/<instance>/<submission sha256>/<spec_id>.<run_id>.<p12>.json` on `records` (DECISIONS D-022: `<p12>` is 12 hex of the path hash; the record stores `sha256:<hash>`, and a colon in a path segment breaks Windows checkouts and ZIPs; strict reading: one canonical form fixed in Step 0). | contract | W5 | record-pipeline | no |
| R-B-85 | Layout L362 | The family, instance, submission hash, `spec_id` and `run_id` in a record's path equal the fields inside the file, and `<p12>` equals the first 12 hex of the sha256 of `submission.path`; a reference record's path is `reference/<spec hex>.<run_id>.json` (D-022). | contract | unit:record path-content | record-pipeline | no |
| R-B-86 | Layout L362, L414 | For a formal problem, the `<instance>` path segment and the record's `problem` field are defined (a formal problem has "no instances"; strict reading: the statement version, `v1`, as in solution paths, recorded in DECISIONS). | contract | unit:schema-record formal | contracts | no |
| R-B-87 | Layout L360, L376 | No file under `records/` or `specs/` on the `records` branch is ever modified or deleted. | contract | I4 | record-pipeline | no |
| R-B-88 | Identifiers L374 | Branch protection blocks force-push and deletion on `main` and on `records` (the PRD says "main is never force-pushed"; strict reading: the same for `records`, because rewritten history would hide a modified record from I4). | security | W10 | workflows | no |
| R-B-89 | Identifiers L367 | `spec_id` is the SHA-256 of a canonical serialization of the manifest, so identical inputs always give the same `spec_id`. | contract | unit:spec-id deterministic | contracts | no |
| R-B-90 | Identifiers L367 | The `spec_id` manifest includes the statement version. | contract | unit:spec-id manifest fields | contracts | no |
| R-B-91 | Identifiers L367 | The `spec_id` manifest includes the instance parameters. | contract | unit:spec-id manifest fields | contracts | no |
| R-B-92 | Identifiers L367 | The `spec_id` manifest includes `schema.json` with its SHA-256. | contract | unit:spec-id manifest fields | contracts | no |
| R-B-93 | Identifiers L367 | The `spec_id` manifest includes the verifier file (numeric) or `Challenge.lean` (formal) with its SHA-256. | contract | unit:spec-id manifest fields | contracts | no |
| R-B-94 | Identifiers L367 | The `spec_id` manifest includes the judge configuration: the precision ladder, the time limit and the size limit. | contract | unit:spec-id manifest fields | contracts | no |
| R-B-95 | Identifiers L367 | The `spec_id` manifest includes the `env_id`. | contract | unit:spec-id manifest fields | contracts | no |
| R-B-96 | Identifiers L367 | Changing any single manifest input from R-B-90 to R-B-95 gives a new `spec_id`. | contract | unit:spec-id sensitivity | contracts | no |
| R-B-97 | Identifiers L361, L374 | A change to non-spec metadata in `problem.yaml` (title, state, reviewers) leaves `spec_id` unchanged. "Every input path and its SHA-256" would hash the whole file; strict reading: the spec fields of `problem.yaml` enter as values (version, params, `verifier` block), not as a file hash. | contract | unit:spec-id metadata change | contracts | no |
| R-B-98 | Identifiers L367 | An evaluation is evidence only for the `spec_id` it names, and the index never counts it under any other `spec_id`. | behaviour | I3 | index | no |
| R-B-99 | Identifiers L368 | `policy_id` includes the objective direction. | contract | unit:policy-id fields | contracts | no |
| R-B-100 | Identifiers L368, L399 | `policy_id` includes `min_improvement`, including any instance-level override. | contract | unit:policy-id fields | contracts | no |
| R-B-101 | Identifiers L368 | `policy_id` includes the baseline file (its SHA-256). | contract | unit:policy-id fields | contracts | no |
| R-B-102 | Identifiers L368 | `policy_id` includes the version of the priority rule. | contract | unit:policy-id fields | contracts | no |
| R-B-103 | Identifiers L368 | The priority rule carries an explicit version number. | contract | unit:index priority-rule version | index | no |
| R-B-104 | Identifiers L368 | A `policy_id` change re-derives claims from stored scores, with no judge run and no new record file. | behaviour | unit:index policy change | index | no |
| R-B-105 | Identifiers L368 | A change that touches only the policy (baseline file, `min_improvement`, objective, rule version) leaves every `spec_id` unchanged. | contract | unit:spec-id policy independence | contracts | no |
| R-B-106 | Identifiers L369 | The numeric `env_id` is a hash over the exact Python version and the verifier's pinned dependencies (the header gives the range `>=3.12`; strict reading: the judge pins one exact interpreter version and hashes it). | contract | unit:env-id numeric | numeric-judge | no |
| R-B-107 | Identifiers L369 | Changing the Python version or any pinned dependency changes the numeric `env_id`, and with it the `spec_id`. | contract | unit:env-id numeric sensitivity | numeric-judge | no |
| R-B-108 | Identifiers L369 | The formal `env_id` is a hash over the Lean toolchain, the Lake manifest and the comparator configuration. | contract | unit:env-id formal | lean | no |
| R-B-109 | Identifiers L369 | Changing the toolchain, the Lake manifest or the comparator configuration changes the formal `env_id`, and with it the `spec_id` of every formal problem. | contract | unit:env-id formal sensitivity | lean | no |
| R-B-110 | Identifiers L370 | A submission is identified by the SHA-256 of its file's bytes as merged (strict reading: the git blob content, with no normalization). | contract | unit:submission hash | contracts | no |
| R-B-111 | Identifiers L371 | `run_id` is `gh-<GITHUB_RUN_ID>-<GITHUB_RUN_ATTEMPT>` (strict reading: the launch schema accepts only this form). | contract | W5 | record-pipeline | no |
| R-B-112 | Identifiers L372 | An evaluation is identified by the submission hash, the `spec_id` and the `run_id` together, and no two record files share that triple. | contract | unit:record identity uniqueness | record-pipeline | no |
| R-B-113 | Identifiers L374 | The `record` `write` job writes `specs/<spec_id>.json` on `records` the first time a `spec_id` is used. | behaviour | I3 | record-pipeline | no |
| R-B-114 | Identifiers L374 | The manifest lists every hashed input path with its SHA-256. | contract | unit:schema-manifest | contracts | no |
| R-B-115 | Identifiers L374 | The manifest records the `main` commit the judge ran from as a pointer, and that pointer is excluded from the `spec_id` hash. | contract | unit:spec-id excludes main_sha | contracts | no |
| R-B-116 | Identifiers L374 | A fresh clone checked out at the manifest's `main` commit rebuilds the same input hashes and the same `spec_id`. | behaviour | I3 | contracts | no |
| R-B-117 | Identifiers L374 | A commit that changes none of the hashed inputs, for example one that touches only `site/`, leaves every `spec_id` unchanged. | behaviour | I3 | contracts | no |
| R-B-118 | Identifiers L374, L376 | An existing manifest is never rewritten (strict reading: the `write` job compares the stored manifest with the recomputed one and fails on any difference). | contract | I4 | record-pipeline | no |
| R-B-119 | Identifiers L376 | A re-verification after a specification change adds a new record file beside the earlier ones. | behaviour | I3 | record-pipeline | no |
| R-B-120 | Identifiers L376 | A run in a migrated environment (new `env_id`) adds a new record file beside the earlier ones. | behaviour | unit:record-pipeline env change | record-pipeline | no |
| R-B-121 | Identifiers L376 | An audit adds a new record file beside the earlier ones. | behaviour | W8 | record-pipeline | no |
| R-B-122 | Identifiers L376 | A result is in effect under a `spec_id` once it has an `accepted` evaluation of kind `record` or `reverify` under that `spec_id`. | behaviour | unit:index in-effect | index | no |
| R-B-123 | Identifiers L376 | An `accepted` evaluation of kind `audit` does not by itself put a result in effect (strict reading of "of kind `record` or `reverify`"). | behaviour | unit:index audit not acceptance | index | no |
| R-B-124 | Identifiers L376 | A result stays in effect until a decision file in `decisions/` revokes it. | behaviour | unit:index revocation | index | no |
| R-B-125 | Identifiers L376 | An audit that ends as `error` is recorded and shown, and the earlier acceptance stays in effect. | behaviour | W8 | index | no |
| R-B-126 | Identifiers L376 | An audit that ends as `inconclusive` is recorded and shown, and the earlier acceptance stays in effect. | behaviour | W8 | index | no |
| R-B-127 | Identifiers L376 | A decisive, contradicting audit flags the result, which stays in effect (strict reading of "contradicting": a different decisive outcome, or a score enclosure that does not overlap the stored one). | behaviour | unit:index audit flag | index | no |
| R-B-128 | Identifiers L376 | A decisive, contradicting audit starts the review: the `audit` `report` job opens an issue. | behaviour | unit:audit report issue | workflows | no |
| R-B-129 | Identifiers L378 | A result under a new `spec_id` needs a new `accepted` evaluation under that `spec_id` before it is in effect again. | behaviour | I3 | index | no |
| R-B-130 | Identifiers L378 | Until that acceptance exists, the result is shown as pending re-verification. | behaviour | I3 | index | no |
| R-B-131 | Identifiers L378 | The site marks the earlier score of a pending result as historical. | content | unit:site historical label | site | no |
| R-B-132 | Identifiers L378 | A pending result holds no record and is left out of the record replay. | behaviour | I3 | index | no |
| R-B-133 | problem.yaml L383 | `id` is a string (strict reading: it equals the family folder name). | contract | unit:schema-problem-yaml | contracts | no |
| R-B-134 | problem.yaml L384 | `title` is a non-empty string. | contract | unit:schema-problem-yaml | contracts | no |
| R-B-135 | problem.yaml L385 | `kind` is one of `record`, `object`, `theorem`, `formalize`, `warmup`. | contract | unit:schema-problem-yaml | contracts | no |
| R-B-136 | problem.yaml L386 | `track` is one of `numeric`, `formal`. | contract | unit:schema-problem-yaml | contracts | no |
| R-B-137 | problem.yaml L387 | `objective` is one of `minimize`, `maximize`, `satisfy`. | contract | unit:schema-problem-yaml | contracts | no |
| R-B-138 | problem.yaml L388 | Only `assurance: certified` passes validation; `reproducible` is reserved and rejected. | contract | unit:schema-problem-yaml | contracts | no |
| R-B-139 | problem.yaml L389 | `fields` is a list of field slugs. | contract | unit:schema-problem-yaml | contracts | no |
| R-B-140 | problem.yaml L390 | `source` is a string naming the source (e.g. `ccd`). | contract | unit:schema-problem-yaml | contracts | no |
| R-B-141 | problem.yaml L391 | `difficulty` is an integer from 1 to 5, set by the curator. | contract | unit:schema-problem-yaml | contracts | yes |
| R-B-142 | problem.yaml L392 | `state` is one of `draft`, `published`, `reviewed`. | contract | unit:schema-problem-yaml | contracts | no |
| R-B-143 | problem.yaml L392 | A problem is moved to `published` only by a person, after its verifier or statement has been read (gate 3) and the publish decision is taken (gate 8). No agent ever moves a problem to `published` or `reviewed`; the scientific `reviewed` move is not on the closed list and is named in the handover. | content | HUMAN-3; HUMAN-8; unit:no-agent-reviewed | contracts | yes |
| R-B-144 | problem.yaml L393 | `version` is an integer and is the statement version that enters the `spec_id` manifest. | contract | unit:schema-problem-yaml | contracts | no |
| R-B-145 | problem.yaml L395 | `verifier.entry` names a file that exists in the family folder. | contract | unit:schema-problem-yaml | contracts | no |
| R-B-146 | problem.yaml L396 | `verifier.time_limit_s` is an integer number of seconds, at most 300 on the numeric track. | contract | unit:schema-problem-yaml | contracts | no |
| R-B-147 | problem.yaml L397 | `verifier.max_solution_bytes` is an integer, and a larger solution file is rejected before it is parsed. | security | N4 | numeric-judge | no |
| R-B-148 | problem.yaml L399 | `comparison.min_improvement` is decimal text, read exactly, and is an absolute margin. | contract | unit:schema-problem-yaml | contracts | no |
| R-B-149 | problem.yaml L399 | An instance may override `min_improvement`, and the override is used in the comparison (the PRD names no key; strict reading: the same key at instance level). | behaviour | unit:index instance override | index | no |
| R-B-150 | problem.yaml L400 | `bound` is `null` or a proven bound (format not stated; strict reading: decimal text). | contract | unit:schema-problem-yaml | contracts | no |
| R-B-151 | problem.yaml L401 | `proposer` is a GitHub login. | contract | unit:schema-problem-yaml | contracts | no |
| R-B-152 | problem.yaml L402 | `verifier_author` is a GitHub login. | contract | unit:schema-problem-yaml | contracts | no |
| R-B-153 | problem.yaml L403 | `reviewers` lists the GitHub logins of the people who reviewed the problem, and a person names them. | content | HUMAN-8 | contracts | yes |
| R-B-154 | problem.yaml L404–405 | `references` is a list of citation strings. | contract | unit:schema-problem-yaml | contracts | no |
| R-B-155 | problem.yaml L406 | `prize` is `null` or a prize description. | contract | unit:schema-problem-yaml | contracts | no |
| R-B-156 | problem.yaml L408 | Each `instances[].id` is unique within the family and is the `solutions/<instance>/` and record-path segment. | contract | unit:schema-problem-yaml | contracts | no |
| R-B-157 | problem.yaml L409 | `instances[].params` is a mapping, passed as `params` to `verify(params, payload)`. | contract | unit:schema-problem-yaml | contracts | no |
| R-B-158 | problem.yaml L410 | `instances[].kind` is `record` or `warmup` (strict reading of "small instances can be marked warmup"). | contract | unit:schema-problem-yaml | contracts | no |
| R-B-159 | problem.yaml L411, L419 | `instances[].baseline` is a path relative to the family folder that resolves to an existing file `baselines/<instance>.yaml`. | contract | unit:schema-problem-yaml | contracts | no |
| R-B-160 | problem.yaml L414 | A formal `problem.yaml` has `statement: {version, review}` and no `verifier` block and no `instances`. | contract | unit:schema-problem-yaml formal | lean | no |
| R-B-161 | problem.yaml L414 | `statement.review` is `provisional` or `reviewed`, and only a person sets `reviewed`. | content | HUMAN-3 | lean | yes |
| R-B-162 | problem.yaml L393, L414 | On a formal problem, top-level `version` equals `statement.version`, and that number is used in `v<n>` paths and `@<n>` headers (both fields exist; strict reading: equality is enforced). | contract | unit:schema-problem-yaml formal | lean | no |
| R-B-163 | Baseline L421 | `published.value` is the decimal text exactly as the source prints it, and it matches a fresh fetch. | content | N8 | numeric-judge | no |
| R-B-164 | Baseline L422 | `published.decimals` is an integer equal to the number of digits after the point in `value`. | contract | unit:schema-baseline | contracts | no |
| R-B-165 | Baseline L424 | `published.uncertainty.basis` is one of `stated`, `assumed-rounding`, `assumed-truncation`. | contract | unit:schema-baseline | contracts | no |
| R-B-166 | Baseline L425 | `published.uncertainty.half_width` is decimal text that follows from the basis: half a unit of the last digit for `assumed-rounding` (`5e-8` at 7 decimals), and the source's bound for `stated`. | contract | unit:schema-baseline | contracts | no |
| R-B-167 | Baseline L424–425 | `assumed-truncation` gives the one-sided interval [v, v + 10^-d] (a centred `half_width` cannot express it; strict reading: comparisons use the one-sided interval, and Step 0 fixes how it is written). | contract | unit:schema-baseline truncation | contracts | no |
| R-B-168 | Baseline L425 | The site labels the published interval as an assumption and never presents it as a certified bound. | content | unit:site baseline label | site | no |
| R-B-169 | Baseline L426 | `published.source` names the source. | content | N8 | numeric-judge | no |
| R-B-170 | Baseline L427 | `published.url` is the source URL that the value is fetched again from. | content | N8 | numeric-judge | no |
| R-B-171 | Baseline L428 | `published.retrieved` is the ISO date of retrieval. | content | N8 | numeric-judge | no |
| R-B-172 | Baseline L430–431 | `recomputed.lo` and `recomputed.hi` are decimal text with lo ≤ hi, the enclosure our judge returned for the held configuration. | contract | unit:schema-baseline | contracts | no |
| R-B-173 | Baseline L432 | `recomputed.config_sha256` is the SHA-256 of the configuration file, and the judge on a file with that hash reproduces `lo` and `hi`. | content | unit:baseline recompute | numeric-judge | no |
| R-B-174 | Baseline L433 | `recomputed.redistributed` is a boolean, and when it is `false` the configuration file is not in the repository. | content | unit:layout no coordinate files | numeric-judge | yes |
| R-B-175 | Baseline L429 | The record replay for an instance starts from the recomputed enclosure, so a candidate that beats it but not the published value gets a platform record and no literature claim. | behaviour | N6 | index | no |
| R-B-176 | Baseline L434 | `discrepancy_note` is `null` or text, and while the published and recomputed intervals do not overlap and the note is `null`, literature claims on the instance stay pending. | behaviour | unit:index literature pending | index | yes |
| R-B-177 | Baseline L435 | The baseline `version` is an integer. | contract | unit:schema-baseline | contracts | no |
| R-B-178 | Catalog entry L441 | `id` is a slug (strict reading: equal to the file name). | contract | unit:schema-catalog | catalog | no |
| R-B-179 | Catalog entry L442 | `title` is a non-empty string. | contract | unit:schema-catalog | catalog | no |
| R-B-180 | Catalog entry L443 | `kind` is always `unverifiable`. | contract | unit:schema-catalog | catalog | no |
| R-B-181 | Catalog entry L444 | `fields` is a list of field slugs. | contract | unit:schema-catalog | catalog | no |
| R-B-182 | Catalog entry L445 | `state` is one of `draft`, `published`, `reviewed`. | contract | unit:schema-catalog | catalog | no |
| R-B-183 | Catalog entry L445 | A person moves a catalog entry from `draft` to `published`. | content | HUMAN-4 | catalog | yes |
| R-B-184 | Catalog entry L446 | `status` is one of `open`, `claimed-resolution`, `resolved`, `needs-refresh`. | contract | unit:schema-catalog | catalog | no |
| R-B-185 | Catalog entry L447 | `status_note` is a string. | contract | unit:schema-catalog | catalog | no |
| R-B-186 | Catalog entry L448 | `summary` is a non-empty string. | contract | unit:schema-catalog | catalog | no |
| R-B-187 | Catalog entry L449–451 | `sources` is a list of URLs, and each one resolves. | content | W3 | catalog | no |
| R-B-188 | Catalog entry L452 | `verifiable_slice` is a string describing what a verifiable slice would be. | contract | unit:schema-catalog | catalog | no |
| R-B-189 | Catalog entry L453 | `status_checked` is the ISO date on which the status was last checked. | contract | unit:schema-catalog | catalog | no |
| R-B-190 | Catalog entry L454 | `added_by` is a GitHub login. | contract | unit:schema-catalog | catalog | no |
| R-B-191 | Verifier L459, L472 | Points are read exactly from decimal text as rationals, and equivalence is decided on those exact values. | behaviour | N2 | numeric-judge | no |
| R-B-192 | Verifier L473–474 | A wrong number of points is rejected with the reason "wrong number of points". | behaviour | N2 | numeric-judge | no |
| R-B-193 | Verifier L475–476 | A zero vector is rejected with the reason "zero vector". | behaviour | N2 | numeric-judge | no |
| R-B-194 | Verifier L477–478 | Two points with the same direction (exact cross product zero and dot product positive, positive multiples included) are rejected as "duplicate direction". | behaviour | N2 | numeric-judge | no |
| R-B-195 | Verifier L477 | An antipodal pair (dot product negative) is not a duplicate. | behaviour | N3 | numeric-judge | no |
| R-B-196 | Verifier L459, L479–483 | A pair that the distance intervals cannot separate from zero moves the judge to the next precision of the ladder. | behaviour | N3 | numeric-judge | no |
| R-B-197 | Verifier L459, L486 | When the ladder runs out, the outcome is `inconclusive` with a reason. | behaviour | N3 | numeric-judge | no |
| R-B-198 | Verifier L483–485 | When every pair is certified apart, the outcome is `accepted` with a score `{lo, hi}` that encloses the exact energy. | behaviour | N1 | numeric-judge | no |
| R-B-199 | Verifier L481 | The verifier normalizes each point to a direction itself, rather than testing it with a tolerance. | behaviour | unit:verifier projection | numeric-judge | no |
| R-B-200 | Verifier L489 | The launch verifier uses only addition, multiplication, division and square roots in interval arithmetic. | security | unit:verifier ops scan | numeric-judge | no |
| R-B-201 | Verifier L489 | A second interval library (for example Arb) agrees with the verifier's enclosures on every fixture. | behaviour | N7 | numeric-judge | no |
| R-B-202 | Verifier L491 | `uv run tools/opp.py verify <family>/<instance> <file>` runs the judge on a local file. | behaviour | C1 | cli | no |
| R-B-203 | Verifier L491 | `opp verify` exits 0 when the outcome is `accepted`. | behaviour | C1 | cli | no |
| R-B-204 | Verifier L491 | `opp verify` exits 1 when the outcome is `rejected`. | behaviour | C1 | cli | no |
| R-B-205 | Verifier L491 | `opp verify` exits 2 on a judge error. | behaviour | C1 | cli | no |
| R-B-206 | Verifier L491 | `opp verify` exits 3 when the outcome is `inconclusive`. | behaviour | C1 | cli | no |
| R-B-207 | Verifier L491 | The receipt `opp verify` prints says it is a diagnostic and not the authoritative result. | content | unit:cli receipt label | cli | no |
| R-B-208 | Verifier L491 | The index and site take results only from records and never from receipts. | security | unit:index inputs | index | no |
| R-B-209 | Record L497 | `problem` is `<family>/<instance>`. | contract | unit:schema-record | contracts | no |
| R-B-210 | Record L499 | `submission.sha256` equals the SHA-256 of the merged solution file. | contract | W5 | record-pipeline | no |
| R-B-211 | Record L499 | `submission.pr` is the integer PR number. | contract | unit:schema-record | contracts | no |
| R-B-212 | Record L500 | `submission.head_sha` is the submitted revision: the PR head commit that contains the merged file. | contract | unit:record head_sha | record-pipeline | no |
| R-B-213 | Record L500 | `submission.first_seen` is a UTC ISO-8601 timestamp equal to the API creation time of the earliest qualifying `check-pr` run. | contract | W5 | record-pipeline | no |
| R-B-214 | Record L503 | `spec.spec_id` has the form `sha256:<hex>`, and a manifest for it exists on `records`. | contract | unit:record manifest link | record-pipeline | no |
| R-B-215 | Record L503 | `spec.env_id` has the form `sha256:<hex>` and equals the `env_id` in that manifest. | contract | unit:record manifest link | record-pipeline | no |
| R-B-216 | Record L504 | `spec.main_sha` is the `main` commit the judge ran from. | contract | unit:record main_sha | record-pipeline | no |
| R-B-217 | Record L507 | `run.kind` is one of `record`, `reverify`, `audit`. | contract | unit:schema-record | contracts | no |
| R-B-218 | Record L518 | The run after a merge writes `run.kind: record`. | behaviour | W5 | record-pipeline | no |
| R-B-219 | Record L518 | The run after a specification change writes `run.kind: reverify`. | behaviour | I3 | record-pipeline | no |
| R-B-220 | Record L518 | A scheduled re-run writes `run.kind: audit`. | behaviour | W8 | record-pipeline | no |
| R-B-221 | Record L508 | `run.url` links to the Actions run that produced the record. | contract | W5 | record-pipeline | no |
| R-B-222 | Record L508 | `run.seconds` is the judge's wall time as a number. | contract | unit:schema-record | contracts | no |
| R-B-223 | Record L511 | `result.outcome` is one of `accepted`, `rejected`, `inconclusive`, `error`. | contract | unit:schema-record | contracts | no |
| R-B-224 | Record L512 | `result.score` is `{lo, hi}` in decimal text with lo ≤ hi on an accepted numeric result (the shape for other outcomes is not stated; strict reading: no score, and a `reason` string). | contract | unit:schema-record | contracts | no |
| R-B-225 | Record L514 | `review.approved_by` is the approving maintainer's login and `review.merged_at` is the UTC merge time (not defined for `reverify` or `audit`; strict reading: present only on kind `record`). | contract | unit:schema-record | contracts | no |
| R-B-226 | Record L518 | A record carries no claim: the schema forbids extra properties such as `platform_record`. | contract | unit:schema-record | contracts | no |
| R-B-227 | Record L518 | The index derives records set and records held by replaying accepted results, and nothing stores them. | behaviour | I2 | index | no |
| R-B-228 | Record L496–515 | Every record on `records` validates against the frozen record schema. | contract | W5 | record-pipeline | no |
| R-B-229 | Record L520 | A decision has one of the kinds: confirmed literature check, resolved-problem decision, derivative mark, shared credit, revocation, reinstatement. | contract | unit:schema-decision | contracts | no |
| R-B-230 | Record L520 | A revocation decision states its reason. | contract | unit:schema-decision | contracts | no |
| R-B-231 | Record L520 | A reinstatement decision puts a revoked result back in effect (strict reading). | behaviour | unit:index reinstatement | index | no |
| R-B-232 | Solution file L526 | The solution's `problem` equals `<family>/<instance>` taken from its path. | contract | unit:gate problem-path match | contracts | no |
| R-B-233 | Rules L554 | Every number in `payload` is decimal text, and a JSON number token in `payload` is rejected (strict reading of "numbers in payload are decimal text"). | security | unit:schema-solution decimal strings | contracts | no |
| R-B-234 | Solution file L528 | `claimed_score` is the author's claim as text and is never used as a score. | behaviour | unit:index ignores claimed_score | index | no |
| R-B-235 | Solution file L530 | `meta.agent` is a required string. | contract | unit:schema-solution | contracts | no |
| R-B-236 | Solution file L531 | `meta.model` is a required string. | contract | unit:schema-solution | contracts | no |
| R-B-237 | Solution file L532, Rules L556 | `meta.human_role` is one of `none`, `prompt-only`, `guided`, `co-author`. | contract | unit:schema-solution | contracts | no |
| R-B-238 | Solution file L533 | `meta.method` is a required string. | contract | unit:schema-solution | contracts | no |
| R-B-239 | Solution file L534 | `meta.derived_from` is `null` or a reference to the result built upon (format not stated; strict reading: the SHA-256 of a merged submission, which must resolve). | contract | unit:schema-solution | contracts | no |
| R-B-240 | Solution file L535 | `meta.notes` is optional. | contract | unit:schema-solution | contracts | no |
| R-B-241 | Rules L555 | The gate fails when the login in the solution path differs from the PR author (strict reading: exact match with the canonical login from the API). | security | unit:gate author match | workflows | no |
| R-B-242 | Rules L555 | The site labels `meta` and the Lean header as the author's own declaration. | content | unit:site self-declared label | site | no |
| R-B-243 | Rules L557 | One file is one submission, so a numeric solution PR that adds more than one solution file fails. | behaviour | unit:gate one file | workflows | no |
| R-B-244 | Rules L557 | A numeric file is named `<date>-<7 hash characters>.json` ("7 hash characters" of what is not stated; strict reading: a `YYYY-MM-DD` date and the first 7 hex digits of the file's SHA-256, checked by the gate). | contract | unit:gate filename | contracts | no |
| R-B-245 | Rules L557 | A Lean solution whose path version differs from the current statement version is rejected. | behaviour | unit:gate lean version | lean | no |
| R-B-246 | Rules L557 | After a statement revision, proofs of the old version stay attached to it and do not count for the new version. | behaviour | unit:index statement version | index | no |
| R-B-247 | Lean header L543 | A Lean solution begins with a header comment that opens with `/- open-physics-problems`, and the gate rejects a file without a valid header. | contract | unit:lean-header | lean | no |
| R-B-248 | Lean header L544 | The header field `problem` is `<id>@<statement version>` and matches the solution path. | contract | unit:lean-header | lean | no |
| R-B-249 | Lean header L545 | The header has an `agent` field. | contract | unit:lean-header | lean | no |
| R-B-250 | Lean header L546 | The header has a `model` field. | contract | unit:lean-header | lean | no |
| R-B-251 | Lean header L547, Rules L556 | The header field `human_role` is one of `none`, `prompt-only`, `guided`, `co-author`. | contract | unit:lean-header | lean | no |
| R-B-252 | Lean header L548 | The header field `derived_from` is `none` or a reference to the result built upon. | contract | unit:lean-header | lean | no |

## Untested assumptions

Marked by the PRD and inside this slice:

1. **Lean environment setup time is unknown** (L289: "Setup time for the Lean environment is unmeasured … no throughput is promised before the validation step").
   - Spike: the Step 1 Lean run on a GitHub-hosted `ubuntu-24.04` runner, starting from a clean checkout. Time the toolchain install, the supply of prebuilt dependencies, enabling Bubblewrap and one `lake comparator --paranoid` check. Label the numbers with the private-repo runner class (D-004).
   - Settles: W7 and R-B-34/35. No throughput figure may appear before this exists.
2. **mpmath's interval context is "experimental"** (L489).
   - Spike: run the Thomson verifier with mpmath `iv` and with python-flint Arb on every N1/N3 fixture and compare the enclosures (N7).
   - The interval-library choice is an open Step 0 decision and goes into DECISIONS.
3. **Contributors cannot add labels, and the `judge` label event behaves as described on fork PRs** (L294; L1043 says label behaviour on fork PRs is "described from general knowledge").
   - Spike: an outside account opens a fork PR and tries to add `judge` (403 expected). A maintainer then adds it, and `lean-judge` should run on the `labeled` event with a read-only token.
   - Settles: W9 and gate 3. This is HUMAN-1 because `OPP_E2E_OUTSIDE_TOKEN` is not set and the repository is private (D-002).
4. **CODEOWNERS ownership of every path holds on fork PRs** (L328; L1043 says this is from general knowledge).
   - Spike: a fork PR without code-owner approval cannot merge, and a new commit dismisses an earlier approval.
   - The settings are read by W10. The fork behaviour needs W9 / HUMAN-1.
5. **The Actions API supplies `first_seen` for fork PRs, including a first-time contributor whose run awaits approval** (record field L500; L1021, L1043).
   - Spike: the Step 1 GitHub plumbing test. Read `created_at` from `GET /repos/{o}/{r}/actions/runs?event=pull_request&head_sha=<sha>` and compare it with the record.
   - The same-repo case is covered by W5. The fork and approval-pending cases are HUMAN-1: first-run approval returns 422 on private repositories (Phase 0 environment report).
6. **Bubblewrap starts on the hosted runner** (L1021; L1043 cites project reports that containers block it). The isolation rule for every Lean compilation (L263, R-B-08) depends on it.
   - Spike: W7 on `ubuntu-24.04`. Lift the AppArmor userns restriction, run `bwrap --unshare-all true`, then `lake comparator --paranoid` on the four fixtures, plus the credential-read and trusted-input-write attempts.
   - If it fails, the PRD's fallback applies: the formal track is browse-only (FALLBACK).
7. **How prebuilt dependencies reach a clean `.lake` build from caches that only `main` writes and PR runs only read** (L244 says "Step 1 confirms"; this slice's rule is L297).
   - Spike: a cache saved by a `main` workflow is restored read-only in a PR run that starts with no `.lake`. Afterwards, list caches through the API and confirm none exists under `refs/pull/*`.

Not marked by the PRD, but this slice depends on them (my additions):

- **Runner class and capacity.** L289's figures (4 CPU, 16 GB RAM, 14 GB disk, 20 concurrent jobs, 6 h per job, unlimited minutes) are cited for public repositories. The build repository is private, with metered minutes and smaller runners (D-004). Spike: a probe job that prints `nproc`, `free -g` and `df -h`, and every measured time labeled with its runner class.
- **Caches saved implicitly.** Some actions save caches on their own (a `cache:` input on setup-python, Lean setup actions), which would break R-B-49 without anyone writing a save step. Spike: after a self-test PR run, list caches through the API and require zero entries under `refs/pull/*`.
- **Netlify credential (D-001).** This needs no spike, but R-B-18, R-B-17, R-B-53 and S5 stay blocked until a Netlify token exists as a secret available only to the `deploy` job. If the agent cannot create it, it falls under HUMAN-6, by D-001's mapping of "enabling Pages if you cannot" onto Netlify.

Open decision with no spike, for a person to decide:

- **Migration triggers** (L301: median queue wait above 15 min for a day, more than 200 Lean checks a day, a change in GitHub's rules). Open decisions L1020 calls these numbers proposals. Nothing at launch implements or measures them, so they have no table row.
