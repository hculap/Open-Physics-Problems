# Requirements

Total requirement rows: 1220.

One row per testable requirement, merged from six parallel analysts (Phase 1). Each slice file keeps its table and its list of untested assumptions; this file concatenates them (regenerate with `uv run tools/dev/merge_requirements.py`). Columns: id, PRD section, requirement, kind, acceptance check (a brief check id N1–S5, `unit:<test>` for a unit-level test bound by `@pytest.mark.req`, or `HUMAN-<gate>` for the closed list), owning slice, needs a person.

Slices: [R-A](requirements/R-A.md), [R-B](requirements/R-B.md), [R-C](requirements/R-C.md), [R-D](requirements/R-D.md), [R-E](requirements/R-E.md), [R-F](requirements/R-F.md)

Ambiguities found here are settled in DECISIONS (D-007 onward) and contracts/RULES.md. Phase 1 exit: coverage confirmed by a fresh-context analyst; its six mapping findings are fixed per DECISIONS D-013.

<!-- begin R-A.md -->
## Requirements slice A: summary, list, claims, verification model

| id | PRD section | requirement (one checkable sentence) | kind | acceptance check | owning slice | needs a person |
| --- | --- | --- | --- | --- | --- | --- |
| R-A-01 | Summary L13 | The README, `AGENTS.md`/`join.txt` and every site page title use the product name "Open Physics Problems". | content | unit:name-consistency | docs | no |
| R-A-02 | Summary L13 | The custom domain openphysicsproblems.com is attached to the static host (Netlify per D-001; the PRD says Pages) only after a person registers it. Until then every link and the agent line use the host's default address. | behaviour | HUMAN-6 | site | yes |
| R-A-03 | Summary L9; Goals L64 | At launch, no solution file under `problems/*/solutions/` and no record on `records` for a real (non-self-test) instance is authored by the team or a build agent ("We do not solve the problems"). | content | unit:no-team-solutions | record-pipeline | no |
| R-A-04 | Summary L7 | Before a maintainer can merge it, every solution PR is checked by a script (the numeric `verifier.py`) or by the Lean kernel through comparator. | behaviour | W1 | workflows | no |
| R-A-05 | Summary L20 | Merging is never automatic: auto-merge is off and every solution PR needs an approving code-owner (maintainer) review. The fallback is HUMAN-2 when admin rights are missing. | security | W10 | workflows | no |
| R-A-06 | Summary L18 | A solution submission is a PR that adds exactly one file. A solution combined with any other change fails `verdict` with the split message. | contract | W3 | workflows | no |
| R-A-07 | Summary L17 | The numeric track accepts results only after its judge passes its launch gate. "A track accepts results once its judge passes its launch gate"; for numeric that is gate 2. | behaviour | unit:track-gate-switch | workflows | no |
| R-A-08 | Summary L17 | Both tracks are present from day one. The formal track stays browse-only (challenges listed, solution PRs not accepted) until the Lean judge passes Step 1 on the runner (gate 4). That is the brief's FALLBACK state. | behaviour | W7 | lean | no |
| R-A-09 | Summary L21 | All four record types are files in the repository: the specification (`problems/`), the submission (solution file on `main`), the verification result (`records` branch) and the review decision (acceptance in the record, the rest in `decisions/`). | contract | W5 | record-pipeline | no |
| R-A-10 | Summary L22; Goals L65, L68 | The MVP has no backend: no server process, accounts, database, write API, or compute or agent hosting for participants. Judging runs on GitHub Actions and the site is static (Netlify per D-001; the PRD says Pages). | contract | unit:no-backend-scan | site | no |
| R-A-11 | Summary L23 | The shared contracts (outcomes, claim labels, identifiers, formats, comparison policy, routes, index format, publication states, scientific statuses) are frozen as files with executable fixtures before any workstream code depends on them. | contract | unit:contracts-frozen-with-fixtures | contracts | no |
| R-A-12 | Summary L23 | Only what clears the launch gates is published, and publishing is a person's decision. | behaviour | HUMAN-8 | docs | yes |
| R-A-13 | Summary L24 | All repository text and all site text are in English. | content | unit:english-only | docs | no |
| R-A-14 | Problem L37 | A problem accepts solution PRs only once it has a deterministic, cheap verifier (a numeric `verifier.py` or a Lean challenge). A solution PR for a problem without one fails `verdict`. | behaviour | unit:check-pr-rejects-unjudged-target | workflows | no |
| R-A-15 | Problem L39 | Grand questions that cannot be submitted against (dark matter, quantum gravity) appear on the list as catalog entries in the group "Open · not yet verifiable". | content | unit:group-derivation | catalog | no |
| R-A-16 | Problem L39–43 | The problem `kind` enum covers the three judgeable classes (`record`, `object`, `theorem`) plus `formalize` and `warmup`, and catalog entries carry a separate non-judgeable kind. | contract | unit:problem-schema | contracts | no |
| R-A-17 | Problem L45; Goals L67 | A submission that cannot be run (prose, paper, PDF, Markdown) has no accepting path: `check-pr` rejects any solution file that is not a schema-valid JSON payload or a `.lean` file for a live problem. | security | unit:check-pr-file-type | workflows | no |
| R-A-18 | Problem L47; List L139 | There are no problem leases and no write API: an open PR on an instance never blocks another solver's PR on the same instance ("two people can work on the same problem"). | behaviour | unit:no-lease | workflows | no |
| R-A-19 | Goals L51 | A submission travels from `join.txt` to a reviewed and recorded result: fork, PR, verdict, review, merge, record, site. The fallback is HUMAN-1 without an outside token. | behaviour | W9 | workflows | no |
| R-A-20 | Goals L55 | Every live problem can be downloaded, verified locally and prepared for submission without a person's involvement. | behaviour | C1 | cli | no |
| R-A-21 | Goals L56 | Every claim the site shows for a result states what was checked and by whom: the judge run link, `spec_id` and `env_id`, and the reviewer or decision file. | content | unit:claim-provenance-render | site | no |
| R-A-22 | Goals L57 | Proxy for "finds a problem that fits their tools in under a minute": every list view can be narrowed by group, track and field. The time target itself is a post-launch metric. | design | unit:list-filters | site | no |
| R-A-23 | Goals L58 | The leaderboard and the record history rebuild entirely from repository files (`main` + `records`), with identical tables for the same two commits. Conflict: L139 reads Activity "from the GitHub API at build time". The strict reading keeps Activity out of the I1-compared tables. | behaviour | I1 | index | no |
| R-A-24 | Goals L59; List L114 | Every published track has at least one warm-up instance, so a first session can end with a finished warm-up. | content | unit:warmups-present | numeric-judge | no |
| R-A-25 | Goals L59, L76 | A baseline reproduction is a valid result with no record and is shown as a reproduction, not an improvement. This also makes the week-1 metric "baseline reproductions" countable. | behaviour | N6 | index | no |
| R-A-26 | Goals L59 | An attempt can be logged without a submission: the problem page links its discussion Issue (mechanism from L272, "one Issue per problem"). | behaviour | unit:problem-page-issue-link | site | no |
| R-A-27 | Goals L60; List L141 | Adding a problem is one PR that adds one file from a template, and that PR passes on its own route. | behaviour | W3 | docs | no |
| R-A-28 | Goals L66 | Nothing is hidden: the verifier, tests, schema and baselines of every live problem are public in the repository. | content | unit:no-hidden-data | numeric-judge | no |
| R-A-29 | Goals L69 | The platform holds and pays out no prizes: `prize` only points to the poser's own announcement. | content | DECISIONS D-030 (prize stays shapeless until a poser announces one; no entry has one) | contracts | no |
| R-A-30 | Goals L75 | Launch-day metric: one outside account completes the full loop on each published track. The fallback is HUMAN-1 without an outside token. | behaviour | W9 | workflows | no |
| R-A-31 | Goals L75 | Launch-day metric: every launch gate (1–7) that applies holds for whatever is published. | behaviour | W9 (HUMAN-1 without the outside token); N1; N2; N3; N4; N6; N8; W2; W3; W4; W6; W7; W10; HUMAN-3; S4 | docs | yes |
| R-A-32 | Goals L76 | Week-1 metric "newcomers who finish onboarding without a maintainer's help". Proxy at build time: the solver loop works from an empty directory with no person involved. | behaviour | C1 | cli | no |
| R-A-33 | Goals L76 | Week-1 metric "reviewer minutes per submission type". Proxy: every PR is classified into exactly one route (solution, catalog, decision, verifier, `formal/`, platform). | behaviour | W3 | workflows | no |
| R-A-34 | Goals L76 | Week-1 target "median time from PR to review under 24 hours" is post-launch. Proxy: a second maintainer and reviewers are named. | behaviour | HUMAN-8 | docs | yes |
| R-A-35 | Goals L77 | Month-1 metric "share of judge failures that turn out to be environment failures". Proxy: judge or infrastructure failures are recorded as `error`, distinct from `rejected` and `inconclusive`, and shown. | contract | W8 | record-pipeline | no |
| R-A-36 | Goals L78 | "A reported verifier bug fixed within 72 hours" is post-launch. Proxy: a verifier-bug report path exists (the verifier-bug issue template, L358). | content | unit:issue-templates | docs | no |
| R-A-37 | Goals L78 | No infrastructure cost beyond the domain: every job runs on GitHub-hosted standard runners and the site is on a free static host (Netlify per D-001; the PRD says GitHub Pages). | contract | unit:runs-on-standard | workflows | no |
| R-A-38 | Users L84, L88 | `/join.txt` is served and is byte-identical to `AGENTS.md`. | content | S4 | docs | no |
| R-A-39 | Users L88 | `problems.json` is published and validates against its schema. | contract | S4 | index | no |
| R-A-40 | Users L88 | The judge reports its outcome as an exit code: 0 accepted, 1 rejected, 2 error, 3 inconclusive (values from L491). | contract | C1 | cli | no |
| R-A-41 | Users L88, L96, L98 | `opp submit` opens a PR from the solver's fork that adds exactly one file. The fallback is HUMAN-1 without an outside token. | behaviour | W9 | cli | no |
| R-A-42 | Users L89, L95 | The landing page carries the one line to paste, `Read https://<domain>/join.txt and follow it.`, and `<domain>` is the address that actually serves `/join.txt`. | content | unit:landing-agent-line | landing | no |
| R-A-43 | Users L89; Goals L77 | A result is credited to the submitting PR author's GitHub login, which must equal the login in the solution path (L555). This also feeds the month-1 returning-contributor and outside-contribution metrics. | security | unit:credit-to-pr-author | workflows | no |
| R-A-44 | Users L90 | A problem template for problem authors exists in the repository. | content | unit:templates-present | docs | no |
| R-A-45 | Users L90 | A verifier checklist for problem authors exists in the repository. | content | unit:verifier-checklist-present | docs | no |
| R-A-46 | Users L90; Catalog L257 | Problem authors, verifier authors and statement authors (including those who write the verifier or Lean statement for a catalog entry) are credited as contributions on the leaderboard. | behaviour | unit:contribution-credit | index | no |
| R-A-47 | Users L91 | The reviewer sees a CI verdict bound to the PR's current head revision, and a new commit voids the earlier verdict. | behaviour | W2 | workflows | no |
| R-A-48 | Users L91 | A short reviewer checklist exists in the repository (PR template or reviewer checklist). | content | unit:reviewer-checklist-present | docs | no |
| R-A-49 | Users L91; Runs L182 | The audit workflow has a schedule trigger. | behaviour | unit:audit-schedule-trigger | workflows | no |
| R-A-50 | Users L96 | `opp list` filters by kind (group), field and track: `opp list --kind record --field quantum-information` returns only matching problems. | behaviour | unit:opp-list-filters | cli | no |
| R-A-51 | Users L97 | On the numeric track `opp verify` runs the problem's verifier locally and can be called after every attempt in a loop. | behaviour | C1 | cli | no |
| R-A-52 | Users L97 | On the formal track `opp verify` runs the Lean judge locally, and only inside the sandbox. | security | C2 | cli | no |
| R-A-53 | Users L97; Runs L175 | Every local receipt, numeric or formal, is labeled as a diagnostic. | content | unit:receipt-labeled-diagnostic | cli | no |
| R-A-54 | Users L98; Runs L175 | A receipt attached to a PR is never read as evidence by `check-pr`, `record` or the index, so a hand-written receipt changes no outcome or claim. | security | unit:receipt-not-evidence | record-pipeline | no |
| R-A-55 | Users L99 | CI checks the PR's current head commit. | behaviour | W1 | workflows | no |
| R-A-56 | Users L99 | After the merge, a separate trusted run (`record`) writes the result and hands `build-deploy` both commit ids. | behaviour | W5 | record-pipeline | no |
| R-A-57 | Users L99 | The site rebuilds from stored records "within minutes": a full build finishes in under 5 minutes and runs no judge. | behaviour | S1 | site | no |
| R-A-58 | Users L101 | A one-file YAML PR that adds a catalog entry passes on the catalog route. The PRD says it "puts it in the catalog". The strict reading is that the entry stays `draft` until a maintainer publishes it (R-A-82), so a contributor's file cannot publish itself. | behaviour | W3 | catalog | no |
| R-A-59 | Users L101 | Once a verifier or a Lean statement is added for a catalog entry, the next index build places the problem in a live group. | behaviour | unit:group-derivation | index | no |
| R-A-60 | List L105–107 | Every problem and catalog entry falls in exactly one of six groups derived from its kind: Open · record, Open · object, Open · theorem, Known result · formalize, Open · not yet verifiable, Warm-up. | contract | unit:group-derivation | contracts | no |
| R-A-61 | List L109 | Open · record (a best known value that can be improved) is on the numeric track and accepts submissions. | behaviour | W1 | index | no |
| R-A-62 | List L110 | Open · object (construct an object with exactly checkable properties) is on the numeric track and accepts submissions. There is no launch family, so this is proven on a fixture. | behaviour | unit:group-derivation | index | no |
| R-A-63 | List L111 | Open · theorem (stated in Lean, no proof known) is on the formal track and accepts submissions once gate 4 holds. | behaviour | W7 | lean | no |
| R-A-64 | List L112 | Known result · formalize (known physics whose proof is missing in Lean) is on the formal track and accepts submissions once gate 4 holds. | behaviour | W7 | lean | no |
| R-A-65 | List L113; VM L171 | Open · not yet verifiable (the catalog) has no track, no judge and no outcome. A solution PR against it fails `verdict`, and its page names the verifier or Lean statement as the contribution. | behaviour | unit:check-pr-rejects-unjudged-target | workflows | no |
| R-A-66 | List L114 | Warm-up instances (answer known) accept submissions on both tracks, and their results appear in no ranking ("yes, unranked"). | behaviour | unit:warmup-unranked | index | no |
| R-A-67 | List L105 | List views group entries by the kind of work first, then by field and source. | design | unit:list-grouping | site | no |
| R-A-68 | List L116 | A record problem can carry a proven bound (`bound`), and the problem page shows it. | contract | unit:problem-schema | contracts | no |
| R-A-69 | List L118, L120 | Every list view has a Field filter with exactly these values: classical mechanics, electromagnetism, statistical physics, condensed and soft matter, quantum mechanics, quantum information, relativity, cosmology, particles and fields, mathematical physics. Conflict: L705 gives `/problems/` only "group, field, track, status and difficulty filters". The strict reading applies all six L118 filters ("on every list view") plus group and track. | contract | unit:list-filters | site | no |
| R-A-70 | List L121 | Every list view has a Source filter with the values CCD, Physlib, published problem lists, community. | contract | unit:list-filters | site | no |
| R-A-71 | List L122 | Every list view has a Difficulty filter with the values 1 to 5. | contract | unit:list-filters | site | no |
| R-A-72 | List L122 | `difficulty` is an integer from 1 to 5 set by the curator, and the schema rejects any other value. | contract | unit:problem-schema | contracts | no |
| R-A-73 | List L123 | Every list view has an Activity filter with the values untouched, attempted, pending review, has results. | contract | unit:list-filters | site | no |
| R-A-74 | List L139 | Activity is derived at build time from open PRs and issue comments read from the GitHub API. Conflict with I1 (R-A-23): the strict reading keeps it out of the reproducible tables or records the API snapshot it used. | behaviour | unit:activity-derivation | index | no |
| R-A-75 | List L124 | Every list view has a Scientific status filter with the values open, claimed resolution awaiting review, resolved, needs a status refresh. | contract | unit:list-filters | site | no |
| R-A-76 | List L125 | Every list view has a Prize filter showing whether the poser offers a prize. | contract | unit:list-filters | site | no |
| R-A-77 | List L127 | Counts appear as families and as instances, separately, and one verifier that serves many sizes counts as one family. | content | unit:counts-families-instances | site | no |
| R-A-78 | List L129–135 | Every entry has exactly one publication state: `draft`, `published` or `reviewed`. | contract | unit:state-enum | contracts | no |
| R-A-79 | List L133 | Draft entries appear only in the draft queue, labeled as drafts, and are outside every counter. | behaviour | S4 | site | no |
| R-A-80 | List L134 | Published entries appear in the list and in the catalog. | behaviour | unit:published-visible | site | no |
| R-A-81 | List L135 | An entry in state `reviewed` (a person who knows the field confirmed its status) is shown like a published entry, plus a badge. | design | unit:reviewed-badge | site | no |
| R-A-82 | List L133–134, L141 | Entries researched by an agent or proposed by contributors stay `draft` until a maintainer has checked the sources and wording and moves them to `published`. | behaviour | HUMAN-4 | catalog | yes |
| R-A-83 | List L135 | No agent ever sets an entry's publication state to `reviewed`. That move is not on the closed gate list, so the build proves only that agents never make it. | behaviour | unit:no-agent-reviewed | catalog | no |
| R-A-84 | List L137 | Scientific status is a separate field on every entry (`status`, its note and its check date), apart from sources and dates. | contract | unit:catalog-schema | contracts | no |
| R-A-85 | List L137 | The entry for mutually unbiased bases in dimension 6 has status "claimed resolution awaiting review". Its note cites the Lean upper bound of five and the unformalized claim of three in the preprint dated 24 September 2026. | content | unit:catalog-content-mub6 | catalog | no |
| R-A-86 | List L141 | Entries researched before launch enter as `draft`, each with its sources. | content | unit:catalog-drafts | catalog | no |
| R-A-87 | List L141 | Every entry page shows its sources and a "report an error" link. | content | unit:entry-source-and-report-links | site | no |
| R-A-88 | Certifies L145, L155 | A result carries five separate claim fields: valid, platform record, improvement over literature, formalized, resolved. | contract | unit:result-claims-schema | contracts | no |
| R-A-89 | Certifies L145 | The site renders each claim only from its own field and evidence, and never shows a stronger claim than the evidence on record. | behaviour | unit:claims-render | site | no |
| R-A-90 | Certifies L149 | "Valid submission" is set only by an authoritative judge run of kind `record` or `reverify`, under the current `spec_id`, that returned `accepted`. | behaviour | W5 | index | no |
| R-A-91 | Certifies L150 | "Platform record" is computed only by the index, replaying accepted results under the comparison policy. It is never stored and never set by a reviewer. | behaviour | I2 | index | no |
| R-A-92 | Certifies L151 | "Improvement over cited literature" appears only with a reviewer's literature-check decision (source checked, scoped novelty claim). Without one the claim is pending or absent. | behaviour | unit:literature-claim-requires-decision | index | no |
| R-A-93 | Certifies L152 | "Known result formalized" appears only when the proof passes the judge and the statement's semantic review is complete (`reviewed`). | behaviour | unit:formalized-claim-gate | index | no |
| R-A-94 | Certifies L153 | "Open problem resolved" appears only with a domain reviewer's resolved-problem decision that covers the scope and the scientific status. | behaviour | unit:resolved-claim-gate | index | no |
| R-A-95 | Certifies L155 | One submission can be valid, hold the platform record and have its literature check pending, all at once. | contract | unit:claims-combination | index | no |
| R-A-96 | Certifies L159 | The activity stream is titled "Recent results". | content | unit:wording-lint | site | no |
| R-A-97 | Certifies L159 | The word "Settled" is used only for a resolved open problem. | content | unit:wording-lint | site | no |
| R-A-98 | Certifies L160 | A better Thomson or Lennard-Jones configuration is worded as an improved value, and no page claims or implies global optimality. | content | unit:wording-lint | site | no |
| R-A-99 | Certifies L161; List L116 | On a record problem with a proven bound, a result that beats the record without meeting the bound is shown as improving the bound (a Kochen–Specker set of 30 improves the upper bound from 31), never as settling it. "Settled only when a construction meets the current proven lower bound" (24). The strict reading also requires the resolved decision of R-A-94. | behaviour | unit:bounded-record-claims | index | no |
| R-A-100 | VM L165 | A problem accepts submissions only after its verifier or statement has passed its automated gate (the family's tests are green; for Lean, Step 1). | behaviour | unit:problem-live-gate | workflows | no |
| R-A-101 | VM L165; gate 6 | A problem becomes live only after a person has read its verifier or its Lean statement. | behaviour | HUMAN-3 | numeric-judge | yes |
| R-A-102 | VM L169 | A numeric submission is a JSON file holding the object. It is judged by the problem's `verifier.py`, and the outcome is accepted with a score enclosure, rejected, or inconclusive. | contract | N1 | numeric-judge | no |
| R-A-103 | VM L170 | A formal submission is a `.lean` proof file judged by `lake comparator --paranoid`, with the outcome accepted or rejected. Conflict: L185 says "every judge run returns one of four outcomes". The strict reading: a Lean timeout or memory exhaustion is `inconclusive`, an infrastructure failure is `error`, and neither is ever accepted. | contract | W7 | lean | no |
| R-A-104 | Runs L175 | Only an evaluation produced in a pinned, isolated CI job is stored as evidence. There is no path to record a result produced locally. | security | unit:evidence-only-from-ci | record-pipeline | no |
| R-A-105 | Runs L179 | A local run with `opp verify` works natively through `uv run`. | behaviour | C1 | cli | no |
| R-A-106 | Runs L179 | A local run can also use the pinned environment, as a cross-check for the reviewer. | behaviour | unit:opp-verify-pinned-env | cli | no |
| R-A-107 | Runs L180 | The PR check runs in the pinned environment with a read-only token and writes no record, so it is advice to the reviewer only. | security | W6 | workflows | no |
| R-A-108 | Runs L181 | The record run executes on `main` after the merge, in the pinned environment, in an isolated job, and it is the run that writes the verification result. | security | W5 | record-pipeline | no |
| R-A-109 | Runs L182 | A scheduled audit adds a new evaluation beside the stored ones and never overwrites or revokes them. | behaviour | W8 | workflows | no |
| R-A-110 | Runs L182 | An audit flags any disagreement between its outcome and the stored evaluations. | behaviour | unit:audit-flags-disagreement | workflows | no |
| R-A-111 | Runs L183 | The judge runs unchanged outside GitHub Actions in the same pinned environment (L303: "no GitHub-specific logic"), so dedicated workers can replace the CI runs. | contract | unit:judge-portable | numeric-judge | no |
| R-A-112 | Runs L185 | Every judge run returns exactly one of `accepted`, `rejected`, `inconclusive`, `error`. | contract | unit:outcome-enum | contracts | no |
| R-A-113 | Runs L187 | `accepted` is returned only when the object or the proof passes. | behaviour | N1 | numeric-judge | no |
| R-A-114 | Runs L188 | `rejected` always carries a concrete reason. | behaviour | N2 | numeric-judge | no |
| R-A-115 | Runs L189 | `inconclusive` is returned when the precision or the budget runs out before a decision. | behaviour | N3 | numeric-judge | no |
| R-A-116 | Runs L189 | `inconclusive` is never treated or shown as a rejection or as a statement about the object, and an audit that ends `inconclusive` leaves an earlier acceptance in effect. | behaviour | W8 | index | no |
| R-A-117 | Runs L190 | `error` (exit code 2) is returned when the judge or the infrastructure fails. | behaviour | C1 | numeric-judge | no |
| R-A-118 | Runs L185 | Record eligibility is evaluated separately from validity: judge output contains no record claim. | contract | unit:judge-output-no-claim | contracts | no |
| R-A-119 | Numeric L194 | A verifier is a pure function from `(params, payload)` to an outcome and a score. | contract | N5 | numeric-judge | no |
| R-A-120 | Numeric L194 | Every numeric family has a description, a solution schema, an optimization direction and a Python verifier, in the EinsteinArena layout. | contract | unit:family-layout | numeric-judge | no |
| R-A-121 | Numeric pt 1 L198 | Determinism: the verifier returns identical bytes for the same input on repeated runs. | behaviour | N5 | numeric-judge | no |
| R-A-122 | Numeric pt 1 L198 | The verifier uses no network. | security | N5 | numeric-judge | no |
| R-A-123 | Numeric pt 1 L198 | The verifier writes nothing to disk. | security | N5 | numeric-judge | no |
| R-A-124 | Numeric pt 1 L198 | The verifier reads no clock and uses no randomness. | behaviour | unit:verifier-static-scan | numeric-judge | no |
| R-A-125 | Numeric pt 2 L199 | Each family's specification states what the input represents, which inputs are equivalent and which number formats are accepted. | content | unit:statement-sections | numeric-judge | no |
| R-A-126 | Numeric pt 2 L199 | Thomson inputs are non-zero vectors read as directions, so a positive multiple of another point (`(1, 0, 0)` and `(2, 0, 0)`) is rejected as a duplicate. | behaviour | N2 | numeric-judge | no |
| R-A-127 | Numeric pt 2 L199 | The antipodal Thomson points `(1, 0, 0)` and `(-1, 0, 0)` count as two distinct points. | behaviour | N3 | numeric-judge | no |
| R-A-128 | Numeric pt 2 L199 | Equivalence is decided exactly on the decimal inputs read as rationals, never on floats or on intervals. | behaviour | N2 | numeric-judge | no |
| R-A-129 | Numeric pt 3 L200 | Every accepted score is exact (integers, fractions) or a rigorous enclosure `[lo, hi]` from interval or ball arithmetic that contains the true value. | behaviour | N1 | numeric-judge | no |
| R-A-130 | Numeric pt 3 L200, L207 | A working-precision setting is never relied on alone, and a second interval library confirms every enclosure. | behaviour | N7 | numeric-judge | no |
| R-A-131 | Numeric pt 4 L201 | Constraints by construction: the verifier projects input points onto the sphere itself and accepts non-unit inputs. It never tests `abs(x) = 1` with a tolerance, and where projection is impossible it uses exact arithmetic. | behaviour | N1 | numeric-judge | no |
| R-A-132 | Numeric pt 5 L202 | The input is validated against the schema before any numerics. | security | N4 | numeric-judge | no |
| R-A-133 | Numeric pt 5 L202 | A file over the size limit is rejected before any numerics. | security | N4 | numeric-judge | no |
| R-A-134 | Numeric pt 5 L202 | A number literal over the length limit is rejected before any numerics. | security | N4 | numeric-judge | no |
| R-A-135 | Numeric pt 5 L202 | Non-finite values (NaN, Infinity) are rejected before any numerics. | security | N4 | numeric-judge | no |
| R-A-136 | Numeric pt 6 L203 | A verifier run is limited to 5 minutes on a standard runner, and running out returns `inconclusive`. | behaviour | unit:budget-time | numeric-judge | no |
| R-A-137 | Numeric pt 6 L203 | A verifier run is limited to 2 GB of RAM, and running out returns `inconclusive`. | behaviour | unit:budget-memory | numeric-judge | no |
| R-A-138 | Numeric pt 7 L204 | The family's tests show that the baseline passes. Conflict: the recomputed configuration may not be redistributed (L226, brief rule 8), so a fresh clone may not hold it. The strict reading: the test runs where the file is held, records its SHA-256, and is never reported as passed when skipped. | behaviour | unit:family-tests-baseline | numeric-judge | no |
| R-A-139 | Numeric pt 7 L204 | The family's tests include a set of deliberately invalid submissions, and every one is rejected. | behaviour | N2 | numeric-judge | no |
| R-A-140 | Numeric pt 7 L204 | The family's tests show that an exact duplicate is rejected. | behaviour | N2 | numeric-judge | no |
| R-A-141 | Numeric pt 7 L204 | The family's tests show that a close-but-distinct pair is not rejected as a duplicate. | behaviour | N3 | numeric-judge | no |
| R-A-142 | Numeric pt 7 L204 | The family's tests place comparisons just inside and just outside the record margin, and both come out right. | behaviour | N6 | index | no |
| R-A-143 | Numeric pt 8 L205 | A verifier or specification change without a `version` bump fails its PR route. | contract | unit:version-bump-required | workflows | no |
| R-A-144 | Numeric pt 8 L205 | A version change produces a new `spec_id`. | contract | I3 | contracts | no |
| R-A-145 | Numeric pt 8 L205 | A specification change triggers re-verification of the affected results. They show as pending until re-accepted, and their old evaluations are kept. | behaviour | I3 | record-pipeline | no |
| R-A-146 | Numeric L209 | A distance enclosure that contains zero never leads to a duplicate rejection: only exact rational coincidence is rejected. | behaviour | N3 | numeric-judge | no |
| R-A-147 | Numeric L209 | While an interval test cannot certify the inequality it needs, the verifier raises the precision along the specification's precision ladder. | behaviour | unit:precision-ladder | numeric-judge | no |
| R-A-148 | Numeric L209 | When the precision ladder ends without certification, the verifier returns `inconclusive`. | behaviour | N3 | numeric-judge | no |
| R-A-149 | Numeric L211 | Only assurance `certified` is admitted: a problem that declares `reproducible` fails validation, and every launch family is `certified`. | contract | unit:assurance-certified-only | contracts | no |
| R-A-150 | Comparison L215–221 | For a minimization problem, a candidate sets a record only if `U_candidate + δ < L_incumbent` holds strictly, with δ = `min_improvement` and both bounds taken from enclosures, never from point values. Not stated, inferred: the maximize mirror `L_candidate − δ > U_incumbent`. The strict reading applies it to `objective: maximize`. | behaviour | N6 | index | no |
| R-A-151 | Comparison L221 | When the enclosures are closer than δ, the result is valid with no certified improvement. | behaviour | N6 | index | no |
| R-A-152 | Comparison L225 | The published part of a baseline holds the value as printed (decimal text), its number of decimals, the source and URL, the retrieval date and an uncertainty basis. | content | N8 | numeric-judge | no |
| R-A-153 | Comparison L225 | Each published value matches its source page when fetched again. | content | N8 | numeric-judge | no |
| R-A-154 | Comparison L225 | The uncertainty basis is `stated` when the source gives an error bound. Otherwise it is a named assumption; for rounding to nearest that is half a unit of the last printed digit (7 decimals give 5e-8). | contract | unit:uncertainty-basis | contracts | no |
| R-A-155 | Comparison L225 | The interval built from a published value is never presented as a certified bound. | content | unit:wording-lint | site | no |
| R-A-156 | Comparison L226 | The recomputed part of a baseline is the enclosure our judge returns on the configuration we hold, stored with that file's SHA-256. The same conflict as R-A-138 applies: it is reproduced where the file is held, and the hash is the link. | contract | unit:recomputed-baseline-provenance | numeric-judge | no |
| R-A-157 | Comparison L226 | The recomputed enclosure is the reference for platform comparisons, also where its configuration is not redistributed. | behaviour | N6 | index | no |
| R-A-158 | Comparison L226 | A configuration file with open reuse terms is not committed, and its baseline says `redistributed: false`. | security | unit:no-unlicensed-configs | numeric-judge | no |
| R-A-159 | Comparison L226 | Redistributing a source's configuration file requires that source's permission. | behaviour | HUMAN-5 | numeric-judge | yes |
| R-A-160 | Comparison L228 | The Thomson N=282 baseline holds the CCD value 37147.2944184, printed to 7 decimals. | content | N8 | numeric-judge | no |
| R-A-161 | Comparison L228 | With δ = 0.000001, reproducing the published N=282 configuration is not a record. The EinsteinArena figure 37147.29442 is 0.0000016 higher and would make it one, so comparison uses the recomputed reference and never a rounded printed value. | behaviour | N6 | index | no |
| R-A-162 | Comparison L230 | A platform record needs a certified gap to the best enclosure on record, in a sequence that starts at the recomputed reference. | behaviour | I2 | index | no |
| R-A-163 | Comparison L230 | An improvement over literature needs a certified gap both to the published interval and to the recomputed reference, plus the reviewer's check (R-A-92). The PRD does not say whether δ applies to the published-interval gap; the strict reading applies δ to both gaps. | behaviour | N6 | index | no |
| R-A-164 | Comparison L232 | Minimization fixture: a source prints 100.000, its rounded coordinates recompute to 100.010, and a candidate scores 100.005. The candidate holds the platform record and makes no literature claim. | behaviour | N6 | index | no |
| R-A-165 | Comparison L232 | Where the published interval and the recomputed enclosure do not overlap, literature claims on that instance stay pending until a maintainer records `discrepancy_note` in the baseline file. | behaviour | unit:discrepancy-note-gate | index | no |
| R-A-166 | Formal L236 | A formal challenge is a `Challenge.lean` whose theorem ends in `sorry`. | contract | unit:challenge-lint | lean | no |
| R-A-167 | Formal L236, L250 | Every challenge and every formal result names its environment (`env_id`), pinned to one Lean and Physlib environment. | contract | unit:env-id-named | lean | no |
| R-A-168 | Formal L236 | A solution is a `.lean` file with the same theorem and a full proof, and a known valid one is accepted. | behaviour | W7 | lean | no |
| R-A-169 | Formal L238 | The pinned toolchain provides `lake comparator` (Lean 4.35 or later). | contract | unit:toolchain-comparator | lean | no |
| R-A-170 | Formal L238 | A solution whose statement differs from the challenge is rejected. | security | W7 | lean | no |
| R-A-171 | Formal L238 | A proof must be accepted by every configured kernel, and an incomplete proof is rejected. | security | W7 | lean | no |
| R-A-172 | Formal L238 | Only the axioms `propext`, `Quot.sound` and `Classical.choice` are permitted, and a proof using any other axiom is rejected. | security | W7 | lean | no |
| R-A-173 | Formal L242 | Authoritative Lean runs happen on a Linux runner, inside the Bubblewrap sandbox, with `--paranoid`. | security | W7 | lean | no |
| R-A-174 | Formal L243 | No workflow ever passes `--inadvisably-no-sandbox`. | security | unit:no-unsandboxed-in-ci | workflows | no |
| R-A-175 | Formal L243 | The CLI never chooses unsandboxed mode itself: where the sandbox cannot start, `opp verify` refuses with a clear message naming what is missing. | security | C2 | cli | no |
| R-A-176 | Formal L243 | Unsandboxed mode runs only on the solver's explicit request (`--unsandboxed`), and its receipt is labeled unsandboxed. | security | C2 | cli | no |
| R-A-177 | Formal L243 | The agent instructions allow `--unsandboxed` only for code the solver trusts (L990: files the agent wrote). | content | unit:agents-md-unsandboxed-rule | docs | no |
| R-A-178 | Formal L244 | Every authoritative Lean run starts from a clean checkout with no existing `.lake` directory. | security | W7 | lean | no |
| R-A-179 | Formal L244 | Every authoritative Lean run executes as an unprivileged user. | security | W7 | lean | no |
| R-A-180 | Formal L244 | No authoritative run reuses build state written by an earlier untrusted run (L297: caches are written only by trusted workflows on `main`). | security | unit:no-untrusted-build-state | workflows | no |
| R-A-181 | Formal L245 | Lean checking is limited to 30 minutes. | behaviour | unit:lean-limits | lean | no |
| R-A-182 | Formal L245 | Lean checking is limited to "about 7 GB" of memory. The strict reading is a hard cap of at most 7 GB, and a run that exceeds it is never accepted. | behaviour | unit:lean-limits | lean | no |
| R-A-183 | Formal L249 | Theorems only: challenges contain no definition holes, and the comparator configuration permits theorem holes only. | security | unit:challenge-lint | lean | no |
| R-A-184 | Formal L250 | Exactly one immutable Lean environment is active at a time. | contract | unit:single-formal-env | lean | no |
| R-A-185 | Formal L250 | A Physlib update creates a new environment (new `env_id`) through a `formal/` change on its own route, and challenges move to it explicitly. | behaviour | W3 | lean | no |
| R-A-186 | Formal L251 | Statements are immutable and versioned: a released `Challenge.lean` version is never edited, a fix creates a new version, and solutions live under `solutions/v<version>/`. | contract | unit:statement-immutable | lean | no |
| R-A-187 | Formal L252 | A Lean statement is `provisional` until its semantic review is complete, and only a person moves it to `reviewed`. | behaviour | HUMAN-3 | lean | yes |
| R-A-188 | Formal L252, L238 | A proof of a provisional statement is recorded and shown as valid only, never as formalized or resolved, because a judge pass "cannot establish that the statement says what the physics means". | behaviour | unit:formal-claims-provisional | index | no |
| R-A-189 | Formal L253 | Formal challenges are physics on Physlib only, and none duplicates a formal-conjectures entry. | content | unit:formal-conjectures-overlap | lean | no |
| R-A-190 | Catalog L257 | A catalog entry requires a title, a summary, sources, a scientific status and a "what a verifiable slice would be" field. | contract | unit:catalog-schema | catalog | no |
| R-A-191 | Catalog L257 | Every published catalog entry has its own static page, complete without JavaScript, so search engines can reach it. | design | unit:catalog-pages-static | site | no |
| R-A-192 | Catalog L257 | The catalog view shows each entry's verifiable slice, so it serves as a work queue for verifier authors. | content | unit:catalog-view | site | no |

### Untested assumptions

1. **Prebuilt Lean and Physlib dependencies under the clean-start rule** (L244: "Step 1 confirms how prebuilt dependencies are supplied under that rule, with lean-eval as the reference"). The Lean setup time is also unmeasured (L289). Rows: R-A-178, R-A-180, R-A-181.
   - Spike: the Phase 3 Lean-judge spike on a push-triggered spike branch on a GitHub-hosted runner. It does a fresh checkout with no `.lake`, supplies dependencies only from a trusted source, measures setup time and saves the evidence under W7.
   - If it fails: FALLBACK, and the formal track is browse-only (L649, L965).
2. **Bubblewrap starts on the hosted Ubuntu 24.04 runner**, although unprivileged user namespaces are restricted by default (L242, L965, L1021). Rows: R-A-08, R-A-63, R-A-64, R-A-173.
   - Spike: the same Phase 3 Lean spike, run as W7. `lake comparator --paranoid` must accept the valid proof and reject a changed statement, a forbidden axiom and an incomplete proof. The credential fixture must be unreadable and trusted inputs unmodifiable.
   - If it fails: FALLBACK, with gate 4 open.
3. **Bubblewrap starts under WSL2 for local use** (L1021; L1043 says "from general knowledge"). Rows: R-A-52, R-A-175.
   - This Linux build host cannot settle it. The outside-account test (L768, gate 1, W9 or HUMAN-1) on a Windows machine settles it.
   - Until then, the Lean track page must not promise WSL2, and C2's refusal path covers the failure.
4. **Containers block Bubblewrap** (L1043, "from project reports"). Rows: R-A-173, R-A-175.
   - Spike: the Phase 3 Lean spike runs the judge on the bare runner with no `container:` job.
   - C2 shows the refusal message in an environment where the sandbox cannot start.
5. **CODEOWNERS and labels behave as described on fork PRs** (L1043, "from general knowledge"; gate 3, L1021). Rows: R-A-05, R-A-47.
   - Spike: the gate 3 fork tests: W2 (verdict voided and label re-applied per revision), W4, W10 (HUMAN-2 without admin) and W9 (HUMAN-1 without an outside token).
6. **The Actions API gives the creation time of a fork PR's first `check-pr` run** (L1021, L1043, "from general knowledge"), including for a first-time contributor whose run awaits approval. This decides the replay order behind the platform record. Rows: R-A-91, R-A-162.
   - Spike: the Phase 3 GitHub-plumbing spike, proven by W5 (`first_seen` equals the API timestamp) and I2.
<!-- end R-A.md -->

<!-- begin R-B.md -->
## Requirements slice B: architecture and data contracts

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

### Untested assumptions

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
<!-- end R-B.md -->

<!-- begin R-C.md -->
## Requirements slice C: submission by PR, CI, priority, leaderboard

| id | PRD section | requirement (one checkable sentence) | kind | acceptance check | owning slice | needs a person |
| --- | --- | --- | --- | --- | --- | --- |
| R-C-01 | Submission by PR (L561) | A solution PR adds exactly one file, under the PR author's own path. A PR that adds two solution files fails `verdict`. | behaviour | unit:gate-one-file | workflows | no |
| R-C-02 | Submission by PR (L561) | CI judges the PR's current head commit, and `verdict` reports on that commit. | behaviour | W1 | workflows | no |
| R-C-03 | Submission by PR (L561); Why this is safe (L623) | Auto-merge is disabled for the repository (`allow_auto_merge` false), so a PR merges only when a maintainer merges it by hand. | security | W10 | workflows | no |
| R-C-04 | Submission by PR (L561, L565) | Only the post-merge `record` run writes a verification result. No `check-pr` outcome is ever written to `records` or credited. | security | W5 | record-pipeline | no |
| R-C-05 | Workflows: `check-pr` (L571) | `check-pr` triggers on `pull_request` with the activity types opened, synchronize ("updated") and labeled. | contract | unit:workflow-triggers | workflows | no |
| R-C-06 | Workflows: `check-pr` (L571) | `check-pr` has a `workflow_dispatch` trigger, so a solver can run it by hand in their own fork. The PRD does not say what the dispatch inputs are (which file, which track) → DECISIONS. | contract | unit:workflow-triggers | workflows | no |
| R-C-07 | Workflows: `gate` (L571) | `gate` classifies the PR by its changed paths and runs exactly that route's cheap checks. | behaviour | W3 | workflows | no |
| R-C-08 | Workflows: `numeric-judge` (L571) | `numeric-judge` runs the problem's verifier on the PR head, and only when the route is a numeric solution. | behaviour | W1 | workflows | no |
| R-C-09 | Workflows: `lean-judge` (L571) | `lean-judge` runs `lake comparator` on a Lean solution only on a manual run in a fork or on the `labeled` event that adds `judge`. The PRD says "on the event that adds the judge label". Strict reading: the condition tests that event's own label name, so `opened`, `synchronize` or another label's event never starts the judge, even when `judge` is already on the PR. | security | W2 | workflows | no |
| R-C-10 | Workflows: `verdict` (L571) | `verdict` runs on every `check-pr` run, whatever `gate` and the judges concluded. | behaviour | W4 | workflows | no |
| R-C-11 | Workflows (L571); traps (L630) | Every `check-pr` job declares read-only permissions explicitly, with no `contents`, `pull-requests` or `issues` write, and there is no commenting bot. | security | W6 | workflows | no |
| R-C-12 | Workflows (L571) | No `check-pr` job references a repository or environment secret. | security | unit:workflow-no-secrets | workflows | no |
| R-C-13 | Workflows: `record` (L572) | `record` triggers only on `push` to `main`. | contract | unit:workflow-triggers | workflows | no |
| R-C-14 | Workflows: `record` `judge` (L572) | `record`'s `judge` is a separate job with a read-only token and no secrets. | security | W5 | record-pipeline | no |
| R-C-15 | Workflows: `record` `judge` (L572, L624) | After a merge, `judge` re-runs the authoritative check on the merged solution file as it is on `main` and emits an evaluation of kind `record`. | behaviour | W5 | record-pipeline | no |
| R-C-16 | Workflows: `record` `judge` (L572) | When a push changes a specification, `judge` re-verifies every result the change affects and emits `reverify` evaluations under the new `spec_id`. | behaviour | I3 | record-pipeline | no |
| R-C-17 | Workflows: `record` `write` (L572, L625) | `write` executes no submission code: no verifier, no `lake`, nothing taken from the submission file. | security | W6 | record-pipeline | no |
| R-C-18 | Workflows: `write`, `report` (L572, L574, L625) | `write` and audit `report` validate the judge output against a schema, as data, before using it, and reject it if it does not validate. | security | unit:write-validates-judge-output | record-pipeline | no |
| R-C-19 | Why this is safe #5 (L625) | `write` and `report` reject judge output whose submission hash or `spec_id` differs from the submission and specification they expected. | security | unit:write-rejects-hash-spec-mismatch | record-pipeline | no |
| R-C-20 | Workflows: `write` (L572) | `write` adds the PR metadata (PR number, author login, head commit) to the record. | contract | W5 | record-pipeline | no |
| R-C-21 | Workflows: `write` (L572) | `write` adds `first_seen` to the record. | contract | W5 | record-pipeline | no |
| R-C-22 | Workflows: `write` (L572; Record L514) | `write` adds the acceptance (approving maintainer, merge time) to the record. | contract | W5 | record-pipeline | no |
| R-C-23 | Workflows: `write` (L572) | `write` commits the record as a new file on the `records` branch at `records/<family>/<instance>/<submission sha256>/<spec_id>.<run_id>.<p12>.json` (DECISIONS D-022). | contract | W5 | record-pipeline | no |
| R-C-24 | Workflows: `write` (L572) | The first time a `spec_id` is used, `write` also commits its manifest `specs/<spec_id>.json` to `records`. | contract | I3 | record-pipeline | no |
| R-C-25 | Workflows: `publish` (L572, L633) | `publish` calls `build-deploy` as a reusable workflow, with `main_sha` set to the pushed `main` commit and `records_sha` set to the `records` commit that `write` just produced. The PRD does not say which `records_sha` to pass when `write` committed nothing. Strict reading: the current `records` head → DECISIONS. | behaviour | W5 | workflows | no |
| R-C-26 | Workflows: `build-deploy` (L573, L633) | `build-deploy` has exactly three triggers: `workflow_call` (inputs `main_sha`, `records_sha`), an hourly `schedule` and `workflow_dispatch`. It has no `push` trigger. | contract | unit:workflow-triggers | workflows | no |
| R-C-27 | Workflows: `build` (L573) | `build` holds read-only permissions. | security | unit:workflow-permissions | workflows | no |
| R-C-28 | Workflows: `build` (L573) | Given two commit ids, `build` checks out exactly those commits of `main` and `records`, not the branch heads. | behaviour | W5 | workflows | no |
| R-C-29 | Workflows: `build` (L573) | A scheduled run first resolves the current heads of `main` and `records`, then builds from those pinned ids. The PRD says "a scheduled run pins the current heads first" and is silent on a manual run without inputs. Strict reading: pin the same way → DECISIONS. | behaviour | unit:build-deploy-pins-heads | workflows | no |
| R-C-30 | Workflows: `build` (L573) | `build` renders the site from stored records and runs no judge. | behaviour | S1 | site | no |
| R-C-31 | Workflows: `build` (L573) | `build` lists the PRs pending review and passes the list to the site. That list comes from the API, outside both commits (CONFLICT, see R-C-154). | behaviour | unit:pending-review-list | index | no |
| R-C-32 | Workflows: `deploy` (L573; D-001) | `deploy` publishes the built site to Netlify with the Netlify CLI. D-001 replaces the PRD's "Pages write". | behaviour | S5 | workflows | no |
| R-C-33 | Workflows: `deploy` (L573; D-001) | `deploy` holds the only publish credential: the Netlify token secret is referenced by no other job. | security | unit:workflow-secret-scope | workflows | no |
| R-C-34 | Workflows: `deploy` (L573; D-001) | `deploy` receives only the built-site artifact. It checks out no repository code and runs no submission code. | security | unit:workflow-deploy-artifact-only | workflows | no |
| R-C-35 | Workflows: `audit` (L574) | `audit` triggers on `schedule`. Brief W8 needs "a dispatched audit", but the PRD does not list `workflow_dispatch`; adding it → DECISIONS. | contract | unit:workflow-triggers | workflows | no |
| R-C-36 | Workflows: `rejudge` (L574) | `rejudge` is an isolated job with a read-only token and no secrets. | security | W6 | record-pipeline | no |
| R-C-37 | Workflows: `rejudge` (L574) | `rejudge` runs in partitions, each one judging a subset of the results. The partition key is not stated → DECISIONS. | behaviour | unit:audit-partitions | record-pipeline | no |
| R-C-38 | Workflows: `report` (L574) | `report` executes no submission code. | security | W6 | record-pipeline | no |
| R-C-39 | Workflows: `report` (L574) | `report` adds every audit result as a new `audit` evaluation file on `records`, beside the earlier ones. | behaviour | W8 | record-pipeline | no |
| R-C-40 | Workflows: `report` (L574) | `report` opens an issue built only from validated failure data. The PRD says "from validated failure data". Strict reading: no unvalidated string from judge output reaches the issue title or body. | security | unit:audit-issue-from-validated-data | record-pipeline | no |
| R-C-41 | One required check (L578) | `verdict` is the only required status check on `main`. | security | unit:protection-settings | workflows | no |
| R-C-42 | One required check (L578) | `verdict` never ends as skipped or neutral. It concludes success or failure on every run, including when `gate` fails or a judge was skipped. | security | W4 | workflows | no |
| R-C-43 | One required check (L578) | `verdict` succeeds only if every check on the PR's route has a successful run on the PR's current head commit. Strict reading: compare against the head SHA read when `verdict` runs, not the SHA its own run started on. A judge success from another `check-pr` run counts only on that same SHA. | security | W1 | workflows | no |
| R-C-44 | One required check (L580) | After a new push, `verdict` fails until the route's judge has succeeded on the new head commit. | security | W2 | workflows | no |
| R-C-45 | One required check (L580); Why this is safe (L623) | Branch protection dismisses stale approvals when new commits arrive. | security | W10 | workflows | no |
| R-C-46 | One required check (L581) | The `judge` label authorizes one revision. After a push to a labeled Lean PR, `verdict` fails until a maintainer removes and re-adds `judge` and the Lean judge succeeds on the new head. | security | W2 | workflows | no |
| R-C-47 | One required check (L582) | A cancelled judge run fails `verdict`. | security | W4 | workflows | no |
| R-C-48 | One required check (L582) | A skipped judge run fails `verdict`. | security | W4 | workflows | no |
| R-C-49 | One required check (L582) | A judge run on any commit other than the current head fails `verdict`. | security | W4 | workflows | no |
| R-C-50 | Routes (L586) | `gate` picks the route from the PR's changed paths and nothing else. Two cases have no row: a path that no row covers (for example `docs/`), and a PR spanning two non-solution routes. Strict reading: an unlisted path fails `verdict`, and a multi-route PR needs the union of the routes' checks and reviews → DECISIONS. | security | W3 | workflows | no |
| R-C-51 | Routes (L586) | `gate` reads the path policy from `main`, not from the PR head. The PRD says "under a path policy kept on main". Strict reading: load it from the base commit, so a PR that edits the policy cannot reroute itself. | security | unit:gate-policy-from-main | workflows | no |
| R-C-52 | Routes (L586) | No label, title or checkbox changes the route. | security | unit:gate-ignores-pr-metadata | workflows | no |
| R-C-53 | Routes: solution (L590) | A PR whose only change is one added file under a `solutions/` folder takes the solution route. | behaviour | W1 | workflows | no |
| R-C-54 | Routes: solution (L590) | Only an added file qualifies ("one new file"). Read literally, a modified, renamed or deleted solution file falls under "anything else under `problems/`". Strict reading: solutions are immutable, so such a PR fails `verdict` → DECISIONS. | security | unit:gate-route-classification | workflows | no |
| R-C-55 | Routes: solution (L590; L555) | Path rule: the file's path matches the track's solution-path contract, and the login in the path equals the PR author. | security | unit:gate-path-rule | workflows | no |
| R-C-56 | Routes: solution (L590) | Size rule: a file above the size limit fails `gate` before any judge runs. The limit is not given in this slice → DECISIONS. | security | unit:gate-size-rule | workflows | no |
| R-C-57 | Routes: solution (L590; L613) | Schema rule: a numeric file validates against the solution-file contract and the family's `schema.json`, and a Lean file carries the metadata header. | contract | unit:gate-schema-rule | workflows | no |
| R-C-58 | Routes: solution (L590) | Once the cheap rules pass, the track's judge must succeed on this revision. Strict reading of "then": the judge does not start when a cheap rule fails. | behaviour | W1 | workflows | no |
| R-C-59 | Routes: solution review (L590) | A solution PR cannot merge without a maintainer's (code owner's) approval. | security | W10 | workflows | no |
| R-C-60 | Routes: problem (L591) | For any other change under `problems/`, `verdict` requires the specification to validate. | behaviour | W3 | workflows | no |
| R-C-61 | Routes: problem (L591) | For a problem, verifier or statement PR, `verdict` requires the family's tests and fixtures to pass. | behaviour | W3 | workflows | no |
| R-C-62 | Routes: problem (L591) | A problem, verifier or statement PR publishes the list of results the change will re-verify. Strict reading: every instance whose `spec_id` changes is on the list. | behaviour | unit:gate-reverify-list | workflows | no |
| R-C-63 | Routes: problem review (L591) | A problem, verifier or statement PR needs a maintainer and a scientific reviewer, through CODEOWNERS for `problems/`. | security | unit:problem-route-approvals; W10 (code-owner review required) | workflows | yes |
| R-C-64 | Routes: Lean environment (L592) | For a `formal/` change, `verdict` requires the Lean environment to build. | behaviour | W3 | lean | no |
| R-C-65 | Routes: Lean environment (L592) | For a `formal/` change, the judge fixtures pass in the new environment: the valid proof is accepted and the known bad ones (changed statement, forbidden axiom, incomplete proof; Step 1, L938) are rejected. | behaviour | W3 | lean | no |
| R-C-66 | Routes: Lean environment (L592) | A `formal/` PR publishes the list of results the change will re-verify. | behaviour | unit:gate-reverify-list | workflows | no |
| R-C-67 | Routes: Lean environment review (L592) | A `formal/` PR needs a maintainer and a Lean reviewer. | security | unit:formal-env-route-approvals; W10 (code-owner review required) | workflows | yes |
| R-C-68 | Routes: catalog or decision (L593) | For a `catalog/` or `decisions/` change, `verdict` requires the data to validate. | behaviour | W3 | catalog | no |
| R-C-69 | Routes: catalog or decision (L593) | For a catalog or decision PR, `verdict` requires every reference to resolve. The PRD says "references that resolve". Strict reading: every internal reference (problem id, submission hash, record path, decision target) exists in the repository. Whether external URLs are fetched → DECISIONS. | behaviour | unit:validate-references | catalog | no |
| R-C-70 | Routes: catalog or decision review (L593) | A catalog or decision PR needs a maintainer's approval. | security | W10 | workflows | no |
| R-C-71 | Routes: decision review (L593) | A decision PR also needs the reviewer the decision names. The PRD does not say how this is enforced. Strict reading: the decision schema requires a named-reviewer field; the merge-time enforcement → DECISIONS. | security | unit:decision-names-reviewer | catalog | no |
| R-C-72 | Routes: platform (L594) | For a change to `tools/`, `site/`, `.github/` or root files, `verdict` requires lint to pass. | behaviour | W3 | workflows | no |
| R-C-73 | Routes: platform (L594) | For a platform change, `verdict` requires the unit tests to pass. | behaviour | W3 | workflows | no |
| R-C-74 | Routes: platform (L594) | For a platform change, `verdict` requires the site to build. | behaviour | W3 | workflows | no |
| R-C-75 | Routes: platform review (L594) | A platform PR needs a code owner's approval. | security | W10 | workflows | no |
| R-C-76 | Routes: mixed (L595, L597) | A solution together with any other change fails `verdict` with a note to split the PR, so a verifier change never travels with a solution. | security | W3 | workflows | no |
| R-C-77 | What the reviewer checks (L603–609) | The repository carries the five-item numeric review checklist: one file under the author's own path; `verdict` green on the head commit; physically sensible and no verifier exploit; literature check pending or recorded in `decisions/`, and `derived_from` set; `meta` filled in and the license box ticked. | content | unit:docs-reviewer-checklist | docs | no |
| R-C-78 | What the reviewer checks (L611–615) | The repository carries the three-item Lean review checklist: one file with the metadata header; cheap gate passed, then the `judge` label; judge green on the current head and the current statement version. | content | unit:docs-reviewer-checklist | docs | no |
| R-C-79 | What the reviewer checks (L607) | The `numeric-judge` job summary shows a rendered picture of the object and summary numbers that reveal coincident points, degenerate cells and absurd scales. Which numbers is not stated → DECISIONS. | behaviour | unit:judge-summary-render | numeric-judge | no |
| R-C-80 | What the reviewer checks (L609) | The PR template has a license checkbox and asks for the `meta` fields. | content | unit:pr-template | docs | no |
| R-C-81 | What the reviewer checks (L608) | A result's literature claim stays `pending` until a `decisions/` file records the check. | behaviour | unit:index-literature-claim | index | no |
| R-C-82 | What the reviewer checks (L608) | No reviewer action or decision field can set the platform record; only the index computes it. | contract | unit:index-platform-record-derived | index | no |
| R-C-83 | What the reviewer checks (L614; L293) | The Lean cheap gate (one file, header, size limit, banned tokens) runs on open and update without the `judge` label, and its result is visible before a maintainer adds the label. | behaviour | unit:lean-cheap-gate | workflows | no |
| R-C-84 | What the reviewer checks (L615) | A Lean `verdict` requires the judge to have succeeded against the statement version current on `main`. A proof judged against a superseded version fails. | security | unit:verdict-lean-statement-version | lean | no |
| R-C-85 | What the reviewer checks (L615) | Merging a Lean proof gives no credit by itself: "formalized" or "resolved" credit starts only once the statement is `reviewed`. | behaviour | unit:index-formal-credit-reviewed | index | no |
| R-C-86 | What the reviewer checks (L617) | The contributor docs state the 24-hour review target. | content | unit:docs-review-target | docs | no |
| R-C-87 | What the reviewer checks (L617) | The site shows a "pending review" list of open solution PRs, so a solver sees their claim right away. | behaviour | unit:site-pending-review | site | no |
| R-C-88 | Why this is safe #1 (L621; D-002) | A `check-pr` run for a fork PR gets a read-only `GITHUB_TOKEN` and no secrets. Same-repository self-test PRs cannot show this (D-002). | security | W9 | workflows | yes |
| R-C-89 | Why this is safe #3 (L623) | Branch protection on `main` requires an approving code-owner review on every PR. | security | W10 | workflows | no |
| R-C-90 | Why this is safe #3 (L623) | Every record names the `main` commit, the `spec_id` and the `env_id` its judge used. | contract | W5 | record-pipeline | no |
| R-C-91 | Why this is safe #4 (L624) | A mismatch from the record run keeps the result off the leaderboard. "A mismatch" is not defined. Strict reading: any record-run outcome other than `accepted` (rejected, inconclusive or error) gives no acceptance → DECISIONS. | security | unit:record-mismatch-offboard | record-pipeline | no |
| R-C-92 | Why this is safe #4 (L624) | A mismatch from the record run opens an issue. | behaviour | unit:record-mismatch-issue | record-pipeline | no |
| R-C-93 | Why this is safe #5 (L625; launch gate 5) | No job that executes submission code (the `check-pr` jobs, `record` `judge`, `audit` `rejudge`) holds write or publish permission. | security | W6 | workflows | no |
| R-C-94 | Platform settings and traps (L629) | No workflow uses `pull_request_target`. | security | W6 | workflows | no |
| R-C-95 | Platform settings and traps (L630) | `verdict` writes its route and each required check's outcome to the job summary, which the PR shows without anyone needing write access. | behaviour | unit:verdict-summary | workflows | no |
| R-C-96 | Platform settings and traps (L631; D-002) | A new contributor's first PR runs no workflow until a maintainer approves the run. This can only be observed after the move to a public organization repository (D-002). | security | W9 | workflows | yes |
| R-C-97 | Platform settings and traps (L632) | Only squash merges are allowed: merge commits and rebase merges are off. | security | W10 | workflows | no |
| R-C-98 | Platform settings and traps (L634; D-005) | No job runs on a self-hosted runner. Every job uses the GitHub-hosted `ubuntu-24.04`. | security | unit:workflow-runners | workflows | no |
| R-C-99 | Priority and attribution (L638) | Priority goes to the earliest submitted revision that contains the qualifying file. A PR opened early with other content reserves nothing. | behaviour | unit:first-seen-early-open | record-pipeline | no |
| R-C-100 | Priority and attribution (L639) | `first_seen` is the `created_at` of a `check-pr` workflow run as the GitHub API returns it. Strict reading: only `pull_request` runs for this PR in the upstream repository count, not a solver's manual runs in their fork. With no qualifying run, no record is written and no other timestamp is substituted → DECISIONS. | contract | W5 | record-pipeline | no |
| R-C-101 | Priority and attribution (L639) | A run counts only if its head commit is still part of the merged PR, so history that was force-pushed away earns nothing. | security | unit:first-seen-force-push | record-pipeline | no |
| R-C-102 | Priority and attribution (L639) | A run counts only if its head commit contains the submission file with the merged hash. | behaviour | unit:first-seen-hash-match | record-pipeline | no |
| R-C-103 | Priority and attribution (L639) | Of the qualifying runs, the one with the earliest `created_at` sets `first_seen`. | behaviour | unit:first-seen-earliest | record-pipeline | no |
| R-C-104 | Priority and attribution (L639) | The `write` job reads `first_seen` from the API, never from the PR body, a commit or the submission. | security | W5 | record-pipeline | no |
| R-C-105 | Priority and attribution (L639) | Author and committer dates have no effect on `first_seen`. | security | unit:first-seen-commit-dates | record-pipeline | no |
| R-C-106 | Priority and attribution (L640) | When `first_seen` is equal, the lower PR number wins. | behaviour | I2 | index | no |
| R-C-107 | Priority and attribution (L640) | When `first_seen` and PR number are both equal, the smaller submission hash wins. Strict reading: compare lowercase hex SHA-256 strings → DECISIONS. | behaviour | unit:priority-tiebreak-hash | index | no |
| R-C-108 | Priority and attribution (L641; Record L518) | Record credit is never stored: the record and decision schemas have no platform-record or record-holder field. | contract | unit:schema-no-stored-credit | contracts | no |
| R-C-109 | Priority and attribution (L641) | The index replays an instance's accepted results in `first_seen` order, with the tie-break. Strict reading: only results in effect under the current `spec_id` and not revoked enter the replay. | behaviour | I2 | index | no |
| R-C-110 | Priority and attribution (L641) | The replay starts from the recomputed reference enclosure, not from the published value. | behaviour | unit:replay-starts-recomputed | index | no |
| R-C-111 | Priority and attribution (L641; L218) | A result sets a record only if it beats the best earlier one by the certified margin. For minimization that is `U_candidate + δ < L_best`, with δ = `min_improvement`; maximization is the mirror. The PRD says "the best earlier one". Strict reading: the best bound among the reference and every earlier accepted result, whether or not it set a record → DECISIONS. | behaviour | unit:replay-margin | index | no |
| R-C-112 | Priority and attribution (L641) | A result that does not clear that margin stays valid and holds no record. | behaviour | unit:replay-valid-no-record | index | no |
| R-C-113 | Priority and attribution (L642) | Record credit depends only on `first_seen` order, never on merge or recording order. | behaviour | I2 | index | no |
| R-C-114 | Priority and attribution (L642; Step 0 fixture L929) | Fixture, minimization with the reference at 100: A scores 98 and has the earlier `first_seen`; B scores 99 and is merged and recorded first. Built with only B accepted and A's PR open, B holds the record with `provisional: true`. Built after A is accepted, the sequence is 100, 98, 99: A holds the record, B is valid with no record, and the history shows the change of credit with its reason. Every rebuild from the same commits gives the same output. | behaviour | I2 | index | no |
| R-C-115 | Priority and attribution (L642) | A record is `provisional` while an earlier-submitted PR on the same instance is still open. For an open PR, "earlier-submitted" is undefined because its qualifying revision is not final. Strict reading: use the `created_at` of its earliest `check-pr` run → DECISIONS. CONFLICT: open-PR state is in neither commit (R-C-154). | behaviour | unit:index-provisional | index | no |
| R-C-116 | Priority and attribution (L642) | A change of credit appears in the instance history with its reason. | behaviour | unit:index-history-credit-change | index | no |
| R-C-117 | Priority and attribution (L643) | A solution that builds on a merged result declares it in `meta.derived_from`. No value format is given. Strict reading: when set, it resolves to a merged submission → DECISIONS. | contract | unit:schema-derived-from | contracts | no |
| R-C-118 | Priority and attribution (L643) | The site shows original discovery and later improvement separately. | design | unit:site-original-vs-improvement | site | no |
| R-C-119 | Priority and attribution (L643) | The participant rules (CONTRIBUTING, `AGENTS.md`) say that content from someone else's open PR is off limits until it is merged. | content | unit:docs-participant-rules | docs | no |
| R-C-120 | Lean in CI (L647) | Every job that runs the Lean judge (`lean-judge`, `record` `judge`, `audit` `rejudge`) runs directly on the runner, with no `container:`. | security | unit:workflow-lean-no-container | lean | no |
| R-C-121 | Lean in CI (L647) | The Lean judge job installs Bubblewrap and enables unprivileged user namespaces (lifting the AppArmor restriction) before it judges. | behaviour | W7 | lean | no |
| R-C-122 | Lean in CI (L647) | The challenge comes from trusted `main`, not from the PR, and submission code cannot modify it. | security | W7 | lean | no |
| R-C-123 | Lean in CI (L647) | Prebuilt dependency caches are mounted read-only for the judged build. | security | W7 | lean | no |
| R-C-124 | Lean in CI (L647) | The Lean toolchain is installed outside every directory the submission can write to. | security | W7 | lean | no |
| R-C-125 | Lean in CI (L647) | The authoritative Lean judge is `lake comparator --paranoid` under Bubblewrap on a GitHub-hosted Linux runner. | security | W7 | lean | no |
| R-C-126 | Lean in CI (L649) | If the sandbox cannot be validated on the runner by launch, formal challenges stay browsable and formal acceptance waits: no Lean result is accepted, and the acceptance run reports W7 as FALLBACK. | behaviour | W7 | lean | no |
| R-C-127 | Lean in CI (L649) | The docs say a maintainer's own machine may be used as a fallback only if it gives the same isolation, with none of the maintainer's credentials or files in reach. | content | unit:docs-lean-fallback-policy | docs | no |
| R-C-128 | Leaderboard (L653) | The leaderboard has one view per kind of contribution and no ranking across views, in `leaderboard.json` or on the page. | design | unit:index-no-overall-ranking | index | no |
| R-C-129 | Leaderboard (L653) | Every view shows counts only, with no points or weights. | design | unit:index-counts-only | index | no |
| R-C-130 | Leaderboard: Numerical records (L657) | Numerical records shows records held now and instances with a record set, per family and per instance. CONFLICT (views vs JSON): no index key holds per-family counts. Strict reading: derive them from `instances[]` → DECISIONS. | behaviour | unit:index-numerical-view | index | no |
| R-C-131 | Leaderboard: Numerical records (L657) | A Numerical records row requires an accepting record. | behaviour | unit:index-row-requires-acceptance | index | no |
| R-C-132 | Leaderboard: Numerical records (L657) | "Improvement over literature" is shown only after the literature check is recorded. | design | unit:site-literature-label | site | no |
| R-C-133 | Leaderboard: Formalizations (L658) | Formalizations counts known results formalized, and a row requires an accepted proof of a `reviewed` statement. | behaviour | unit:index-formal-credit-reviewed | index | no |
| R-C-134 | Leaderboard: Open challenges resolved (L659) | Open challenges resolved counts objects constructed, open theorems proved and bounds met, and a row requires a domain reviewer's confirmation in `decisions/`. | behaviour | unit:index-open-resolved-decision | index | no |
| R-C-135 | Leaderboard: Curation and infrastructure (L660) | Curation and infrastructure counts problems, verifiers, Lean statements, published catalog entries and reported bugs, and a row requires a merged contribution. CONFLICT (views vs JSON): `people[]` has no key for catalog entries. The PRD also does not say which file attributes these contributions to a login, although the index reads files only → DECISIONS. | behaviour | unit:index-curation-counts | index | no |
| R-C-136 | Leaderboard: Models and agents (L661) | Models and agents shows "the same counts" per agent and model pair. CONFLICT (views vs JSON): `agents[]` shows only `records_held` and `formalized`; which counts to carry → DECISIONS. | behaviour | unit:index-agents-view | index | no |
| R-C-137 | Leaderboard: Models and agents (L661) | The Models and agents view is labeled as self-reported. | content | unit:site-self-reported-label | site | no |
| R-C-138 | Leaderboard: Recent results (L662) | Recent results lists new records, formalizations, resolved challenges, new problems and revoked results, with no further requirement. Only the `record` event type is shown in the example; the type vocabulary → DECISIONS. | behaviour | unit:index-events | index | no |
| R-C-139 | Leaderboard (L666) | Records are shown per family next to per instance. | design | unit:site-records-per-family | site | no |
| R-C-140 | Counting rules (L670) | Only a submission with an `accepted` evaluation under the instance's current `spec_id` counts. | behaviour | I3 | index | no |
| R-C-141 | Counting rules (L670) | A merged file with no evaluation counts for nothing and is shown as awaiting its record. | behaviour | unit:index-awaiting-record | index | no |
| R-C-142 | Counting rules (L670) | A merged file accepted only under an older `spec_id` counts for nothing and is shown as awaiting re-verification. | behaviour | I3 | index | no |
| R-C-143 | Counting rules (L671) | "Records held" counts the instances where the person holds the record now, after the replay. Strict reading: the holder is the last record-setter in the replay, not whoever has the lowest enclosure. | behaviour | unit:index-records-held | index | no |
| R-C-144 | Counting rules (L671) | Improving your own record does not raise your records held. | behaviour | unit:index-records-held-self | index | no |
| R-C-145 | Counting rules (L672) | "Records set" counts distinct instances where the person set a record, not the number of improvements. | behaviour | unit:index-records-set-distinct | index | no |
| R-C-146 | Counting rules (L672) | Records held and records set come only from the priority-order replay, and no stored flag is read. | behaviour | unit:index-no-stored-flag | index | no |
| R-C-147 | Counting rules (L673) | A result built on another shows its `derived_from` chain. | design | unit:site-derived-chain | site | no |
| R-C-148 | Counting rules (L673) | Original discovery is counted separately from later improvement. CONFLICT (views vs JSON): no index key carries the split → DECISIONS. | behaviour | unit:index-original-vs-improvement | index | no |
| R-C-149 | Counting rules (L674) | Warm-ups and baseline reproductions count in no ranking. The PRD does not say how either one is marked (`instances[].kind` or something else) → DECISIONS. | behaviour | unit:index-warmups-excluded | index | no |
| R-C-150 | Counting rules (L674) | Until person profiles exist, warm-ups and baseline reproductions appear in Recent results and among the results on the problem page. | behaviour | unit:site-warmups-shown | site | no |
| R-C-151 | Counting rules (L675) | A revoked result stays in the history, marked as revoked, and counts for nothing. | behaviour | unit:index-revoked | index | no |
| R-C-152 | Counting rules (L675) | An audit that ends in an environment failure revokes nothing. | behaviour | W8 | index | no |
| R-C-153 | Counting rules (L676) | The baseline appears in the instance history as "literature". | behaviour | unit:index-history-literature | index | no |
| R-C-154 | build_index (L678) | `build_index.py` reads only the specifications, solutions and decisions at the given `main` commit and the verification records at the given `records` commit. CONFLICT: `provisional` (L642) and the pending-review list (L573, L617) depend on open-PR state from the API, which is in neither commit. Strict reading: the open-PR list is a separate input file, named in the index, and the tables depend only on the two commits plus that file. Needs a DECISIONS entry before the Phase 2 freeze. | contract | I1 | index | no |
| R-C-155 | build_index (L678) | `build_index.py` runs no judge. | behaviour | S1 | index | no |
| R-C-156 | build_index (L678) | Every index names the `main` and `records` commits it was built from. | contract | I1 | index | no |
| R-C-157 | build_index (L678) | Two builds from the same two commits produce identical tables. Strict reading: everything except `generated` is byte-identical. | behaviour | I1 | index | no |
| R-C-158 | build_index (L678) | The docs give the one command that rebuilds the index from a clone and the two commit ids, and say how to re-run the judges separately to audit it. | content | unit:docs-reproduce-index | docs | no |
| R-C-159 | build_index (L678) | `build_index.py` never reads its own earlier output (`leaderboard.json`, `problems.json`, `feed.xml`) or any derived claim as input. | contract | unit:index-no-readback | index | no |
| R-C-160 | Index JSON (L680–695) | The index has exactly these top-level keys: `generated`, `main_sha`, `records_sha`, `people`, `agents`, `instances`, `events`. | contract | S4 | contracts | no |
| R-C-161 | Index JSON (L682) | `generated` is an ISO 8601 UTC timestamp ending in `Z`. | contract | S4 | contracts | no |
| R-C-162 | Index JSON (L683) | `main_sha` and `records_sha` are the full commit ids the build used, and the deployed `leaderboard.json` carries them. | contract | W5 | index | no |
| R-C-163 | Index JSON (L684–685) | Each `people[]` entry has `login` plus the integer counts `records_held`, `records_set`, `formalized`, `open_resolved`, `problems`, `verifiers`, `statements` and `bugs`. | contract | S4 | contracts | no |
| R-C-164 | Index JSON (L686) | Each `agents[]` entry has `agent`, `model`, `records_held` and `formalized`. | contract | S4 | contracts | no |
| R-C-165 | Index JSON (L687) | Each `instances[]` entry has `id` (`<family>/<instance>`), `family` and `kind`. Only `"record"` is shown; other values (formal, warm-up) are unstated → DECISIONS. | contract | S4 | contracts | no |
| R-C-166 | Index JSON (L688) | `instances[].spec_id` and `instances[].policy_id` have the form `sha256:<hash>` and equal the instance's current specification and comparison ids. | contract | S4 | contracts | no |
| R-C-167 | Index JSON (L689) | `instances[].baseline` has `published` and `recomputed` `{lo, hi}`, all as decimal strings. | contract | S4 | contracts | no |
| R-C-168 | Index JSON (L690–692) | `instances[].record` has `score` `{lo, hi}` as decimal strings, `login`, `first_seen`, a boolean `provisional`, and `claims` with a boolean `platform_record` and `literature`. Only `"pending"` is shown for `literature`; its other values and the shape when an instance has no record are unstated → DECISIONS. | contract | S4 | contracts | no |
| R-C-169 | Index JSON (L693) | Each `instances[]` entry carries the arrays `history`, `pending` and `pending_reverification`. Item shapes are not given, and `pending` is undefined (merged and awaiting its record, or an open PR pending review). Strict reading: these are distinct states and none of them counts → DECISIONS. | contract | S4 | contracts | no |
| R-C-170 | Index JSON (L694) | Each `events[]` entry has `type`, `id`, `login` and `date`. | contract | S4 | contracts | no |

### Untested assumptions

Group 1: what the PRD itself marks as untested, "from general knowledge" or reported (L647, L939, L1021, L1043).

1. **Branch protection and `verdict` behave as described when tested from a fork** (L1021; PRD launch gate 3, which is brief gate HUMAN-1). Same-repository self-test PRs in Phase 3 and Phase 6 settle only the `verdict` logic (W1–W4). The fork half is W9: the verifier runs it if `OPP_E2E_OUTSIDE_TOKEN` is set, otherwise it is HUMAN-1 after the move to a public organization repository (D-002). It is settled when, from a second account, a fork PR cannot merge without a code-owner approval, a push dismisses that approval, a skipped, cancelled or wrong-revision judge leaves `verdict` red, and a catalog or decision PR passes on its own route.
2. **CODEOWNERS on fork PRs** (L1043, "from general knowledge"). Settled only by W9 or HUMAN-1; W10 just reads the setting. It holds when a fork PR touching `problems/` both requests and requires the code owner's review. Under D-002, a personal repository cannot name a team in CODEOWNERS (HUMAN-2).
3. **Labels on fork PRs** (L1043). The assumption is that a maintainer adding `judge` to a fork PR fires `pull_request: labeled` in the base repository, on the PR head, with a read-only token, and that a contributor cannot add the label. A same-repository label spike for W2 settles the event half: the event fires, the judge runs on the head SHA, and after a push `verdict` stays red until the label is re-added. The fork half (read-only token on a labeled fork run, contributor unable to label) needs W9 or HUMAN-1.
4. **The timestamp the Actions API gives for a fork PR's first run**, including a first-time contributor's run that awaits approval (L939, L1021, L1043). The Phase 3 GitHub-plumbing spike, push-triggered on a spike branch, records `created_at` for runs filtered by `head_sha` on same-repository PRs (W5). The fork and awaiting-approval half needs a second account: W9 or HUMAN-1 (D-002). It is settled when a run awaiting approval is listed under its head SHA and its `created_at` is the event time and does not change on approval.
5. **Bubblewrap starts on the hosted runner** once Ubuntu 24.04's AppArmor user-namespace restriction is lifted (L647, L965, L1021). Settled by the Phase 3 Lean spike on `ubuntu-24.04` (D-005), recorded as W7 evidence. If it fails, the PRD's fallback applies (formal track browse-only, L649) and W7 reports FALLBACK.
6. **The reported public run of `lake comparator --paranoid` on GitHub's Linux machines, with lean-eval as the reference setup** (L647). This includes how prebuilt dependencies reach a build that starts clean (L244) and the setup time, which the PRD says is unmeasured (L289). The same Phase 3 Lean spike settles it: valid proof accepted, the three bad ones rejected, the credential fixture unreadable, trusted inputs and caches unmodifiable, and the times recorded (W7). Under D-004 the times are labeled with the private runner class.
7. **"Containers commonly block Bubblewrap", taken from project reports** (L647, L1043). No spike is needed for launch, because the design runs on the bare runner (R-C-120). The claim stays unconfirmed unless the Lean spike adds one containerized attempt.
8. **Bubblewrap under WSL2** (L1021). Outside this slice (CLI, C2); listed only for coverage.

Group 2: not marked by the PRD. These are consequences of D-001 and D-002, and the platform behaviour behind items 9 and 10 is general knowledge, not checked on an opened page.

9. **D-002, fork-PR token and secrets in a private repository.** The PRD wrote claim #1 (L621) for a public repository. In a private one, fork PRs get a read-only token and no secrets only while the repository's fork-PR settings (sending write tokens, sending secrets) are off. In Phase 7, read those settings through the API as part of the W10 evidence. The behavioural proof remains W9 or HUMAN-1 after the move.
10. **D-002, first-run approval** (L631). The approval policy for fork PR workflows works differently in private repositories, so the "brake on spam" can only be observed after the move to a public repository: W9 or HUMAN-1.
11. **D-002, a single personal account.** A required code-owner review cannot come from the PR author, so after the Phase 7 lock-down every PR needs a second account or an admin bypass. The settings are checked by W10 in Phase 7; naming the second maintainer is HUMAN-8, and the CODEOWNERS team is HUMAN-2.
12. **D-001, the Netlify deploy.** `deploy` needs the Netlify token. A reusable `build-deploy` called from `record` receives secrets only if the caller passes them, and the Netlify CLI has to deploy from the downloaded artifact with no checkout (R-C-32 to R-C-34). Settle it by extending the Phase 3 GitHub-plumbing spike through a real Netlify deploy on the spike branch (W5, S5 evidence), with a static scan confirming that only `deploy` references the secret.
<!-- end R-C.md -->

<!-- begin R-D.md -->
## Requirements slice D: site, downloads, CLI, agent protocol, launch set, curation

| id | PRD section | requirement (one checkable sentence) | kind | acceptance check | owning slice | needs a person |
| --- | --- | --- | --- | --- | --- | --- |
| R-D-01 | Pages L700 | The site is static HTML generated from the repository by one Python script, `tools/build_site.py`. | contract | S1 | site | no |
| R-D-02 | Pages L700 | Every page and text file the site serves is in English. | content | unit:site-language-scan | site | no |
| R-D-03 | Pages L700, L734; D-001 | The `deploy` job of `build-deploy` publishes the built site to Netlify, which D-001 puts in place of "hosted on GitHub Pages", and the deployed site answers. | contract | S5 | workflows | no |
| R-D-04 | Pages L734; D-001 | The `deploy` job receives only the built site artifact, holds the only publish credential (the Netlify token secret) and runs no submission code. | security | W6 | workflows | no |
| R-D-05 | Pages L734; D-001 | If the custom domain's DNS is not ready, the site is served at the Netlify default address. The PRD says "the default Pages address is used", read under D-001. The strict reading is that every absolute URL the build writes (agent lines, `/join.txt`, feed, link-preview tags) uses the address actually deployed. | behaviour | unit:base-url-config | site | no |
| R-D-06 | Pages L734; D-001 | A person registers the custom domain, sets its DNS and attaches it to the host. Brief gate 6 names Pages, so creating the Netlify site and its token is not literally on the closed list; flag this gap in the handover. | contract | HUMAN-6 (DECISIONS D-013) | workflows | yes |
| R-D-07 | Pages L704 | `/` serves the landing page. | contract | S5 | landing | no |
| R-D-08 | Pages L705 | `/problems/` serves the full list of published problems, with drafts and the self-test family absent. | contract | S5 | site | no |
| R-D-09 | Pages L705 | `/problems/` has a group filter over the six groups. | behaviour | unit:list-filters | site | no |
| R-D-10 | Pages L705 | `/problems/` has a field filter. | behaviour | unit:list-filters | site | no |
| R-D-11 | Pages L705 | `/problems/` has a track filter (numeric, formal). | behaviour | unit:list-filters | site | no |
| R-D-12 | Pages L705 | `/problems/` has a "status" filter. The PRD does not define "status" here. The strict reading is the scientific status values of L124 (open, claimed resolution awaiting review, resolved, needs a status refresh), because a list without drafts has no publication state to filter. | behaviour | unit:list-filters | site | no |
| R-D-13 | Pages L705 | `/problems/` has a difficulty filter over 1 to 5. | behaviour | unit:list-filters | site | no |
| R-D-14 | Pages L706 | Every published numeric instance has its own page at `/p/<family>/<instance>/`, for example `/p/thomson/n-0282/`. | contract | S5 | site | no |
| R-D-15 | Pages L706 vs L414 | Every published formal problem has a page under `/p/<family>/`. The `<instance>` segment is undefined because "A formal problem ... has no instances" (L414). The strict reading is that the contracts slice fixes the segment and a test asserts that each formal page resolves. | contract | unit:site-route-map | contracts | no |
| R-D-16 | Pages L707 | `/catalog/` lists published catalog entries (state published or reviewed) and no draft. | contract | unit:catalog-page-states | site | no |
| R-D-17 | Pages L707 | The draft queue has its own page, labeled as drafts and separate from `/catalog/`. The PRD gives no URL, so the contracts slice must fix one. | contract | unit:draft-queue-page | site | no |
| R-D-18 | Pages L708 | `/leaderboard/` shows the views of the Leaderboard section as separate tables: Numerical records, Formalizations, Open challenges resolved, Curation and infrastructure, Recent results. | content | unit:leaderboard-page-views | site | no |
| R-D-19 | Pages L708 vs L799 | The Models and agents view is not required at first public beta, because "models view" sits under "Added as reviews complete". If `/leaderboard/` shows it, it is labeled self-reported. | content | unit:leaderboard-page-views | site | no |
| R-D-20 | Pages L709 | `/join.txt` is served and holds the agent protocol for both tracks. | content | S5 | docs | no |
| R-D-21 | Pages L710 | `/problems.json` validates against its contract schema. | contract | S4 | index | no |
| R-D-22 | Pages L710 | `/leaderboard.json` validates against its contract schema. | contract | S4 | index | no |
| R-D-23 | Pages L710 | `/feed.xml` validates as a feed. The PRD names no format (RSS or Atom), so the contracts slice must name one. | contract | S4 | index | no |
| R-D-24 | Pages L710 | `/problems.json`, `/leaderboard.json` and `/feed.xml` answer on the deployed site. | contract | S5 | site | no |
| R-D-25 | Pages L711 | Person profiles at `/u/<login>/` come "after launch", so the launch build writes no `/u/` page and no internal link points to one. | contract | S4 | site | no |
| R-D-26 | Pages L713–722 | The landing sections appear top to bottom in this order: hero; browse by group; how it works; recent results; leaderboard; the two tracks; add a problem, verifier or Lean statement; footer. | design | unit:landing-section-order | landing | no |
| R-D-27 | Pages L715, L724 | The hero headline and supporting line are the proposed text verbatim: "Physics problems that are still open." then "Pick one and point your agent at it." L715 says "one sentence", but the proposal has two. The strict reading, which matches brief §7 ("headline, one supporting line"), ships both sentences unchanged unless a person replaces the proposal. | content | unit:landing-hero-text | landing | no |
| R-D-28 | Pages L715 | The hero shows a counter of families, taken from the index. | content | unit:landing-counters | landing | no |
| R-D-29 | Pages L715 | The hero shows a counter of instances, taken from the index and separate from the family counter. | content | unit:landing-counters | landing | no |
| R-D-30 | Pages L715 | The hero shows a counter of published catalog entries, taken from the index. | content | unit:landing-counters | landing | no |
| R-D-31 | Pages L715 | Drafts and the self-test family are outside every hero counter. | behaviour | S4 | landing | no |
| R-D-32 | Pages L715, L724 | The hero shows the agent line exactly as `Read https://<domain>/join.txt and follow it.`, with `<domain>` replaced by the deployed address. | content | unit:agent-line-text | landing | no |
| R-D-33 | Pages L715 | The hero agent line is present as selectable text when JavaScript is off. | design | S2 | landing | no |
| R-D-34 | Pages L716 | "Browse by group" shows six tiles, one per group: Open · record, Open · object, Open · theorem, Known result · formalize, Open · not yet verifiable, Warm-up. | content | unit:landing-group-tiles | landing | no |
| R-D-35 | Pages L716, L825 | Each group tile shows its real count from the index, including zero for groups that "start empty or nearly so", and never a placeholder. "with counts" does not say what is counted. The strict reading follows L127: families and instances shown separately. | content | unit:landing-group-tiles | landing | no |
| R-D-36 | Pages L716 | The fields follow the group tiles. The strict reading is all ten fields of L120. | content | unit:landing-fields | landing | no |
| R-D-37 | Pages L717 | "How it works" shows three steps in this order: pick a problem, verify locally, open a PR. | content | unit:landing-how-it-works | landing | no |
| R-D-38 | Pages L718 | "Recent results" lists the latest accepted results from the index. | content | unit:landing-recent-results | landing | no |
| R-D-39 | Pages L718 | "Recent results" also lists claims pending review. The strict reading covers both PRs awaiting review (as `build-deploy` lists them, L573) and claims awaiting a person's check. | content | unit:landing-recent-results | landing | no |
| R-D-40 | Pages L718 | When no accepted result exists outside the self-test family, "Recent results" shows a plain empty state and no placeholder entry. | content | unit:landing-empty-states | landing | no |
| R-D-41 | Pages L719 | The leaderboard section shows the top three rows of each contribution view. | content | unit:landing-leaderboard-preview | landing | no |
| R-D-42 | Pages L719 | Each previewed view links to its full view on `/leaderboard/`, and the link resolves. | content | unit:landing-leaderboard-preview | landing | no |
| R-D-43 | Pages L720 | The landing presents the two tracks, numeric and formal. | content | unit:landing-tracks | landing | no |
| R-D-44 | Pages L720 | The landing states the rule "no verifier, no submissions". | content | unit:landing-tracks | landing | no |
| R-D-45 | Pages L721 | The landing has a section on adding each of a problem, a verifier and a Lean statement. | content | unit:landing-add | landing | no |
| R-D-46 | Pages L722 | The footer links to the GitHub repository. | content | unit:landing-footer | landing | no |
| R-D-47 | Pages L722 | The footer names or links the licenses. | content | unit:landing-footer | landing | no |
| R-D-48 | Pages L722 | The footer states that the site is not affiliated with the problem sources. | content | unit:landing-footer | landing | no |
| R-D-49 | Pages L726 | A problem page renders the statement from the family's `statement.md`. | content | unit:problem-page-content | site | no |
| R-D-50 | Pages L726, L731 | Formulas in the statement are rendered by KaTeX in the browser. The strict reading, with brief §7, serves KaTeX from the site rather than a third-party host and never loads it on the landing. | design | DECISIONS D-029 (math is emitted as escaped TeX with no KaTeX bundle; a handover deviation) | site | no |
| R-D-51 | Pages L726 | A problem page shows its group. | content | unit:problem-page-content | site | no |
| R-D-52 | Pages L726 | A problem page shows its field. | content | unit:problem-page-content | site | no |
| R-D-53 | Pages L726 | A problem page shows its track. | content | unit:problem-page-content | site | no |
| R-D-54 | Pages L726 | A problem page shows the current record, derived from the index. A formal problem has no score, so the contract must say what its page shows here. | content | unit:problem-page-content | site | no |
| R-D-55 | Pages L726 | A problem page shows the author of the current record. | content | unit:problem-page-content | site | no |
| R-D-56 | Pages L726 | A problem page shows a chart of the record history. | content | unit:problem-page-chart | site | no |
| R-D-57 | Pages L726 | A problem page shows the baseline value with its source as a link. | content | unit:problem-page-content | site | no |
| R-D-58 | Pages L726, L846 | A problem page shows the baseline's kind: published value, recomputed enclosure, or both. | content | unit:problem-page-content | site | no |
| R-D-59 | Pages L726 | Each result on a problem page lists the claims on record for it. | content | unit:problem-page-claims | site | no |
| R-D-60 | Pages L726 | Action 1 is a download link to `/bundles/<family>.zip` that resolves. | contract | S4 | site | no |
| R-D-61 | Pages L726 | Action 2 links to the verifier (numeric) or to the `Challenge.lean` (formal). | content | unit:problem-page-actions | site | no |
| R-D-62 | Pages L726 | Action 3 opens the attempt log, which is an existing GitHub Issue. "the problem's Issue" does not say whether there is one Issue per family or per instance, so the contracts slice must fix it. | content | unit:attempt-log-issues | site | no |
| R-D-63 | Pages L726 | Action 4 copies the agent line with the instance id. The exact text is not given. The strict reading requires the `/join.txt` URL and the full id, for example `thomson/n-0282`. | content | unit:problem-page-actions | site | no |
| R-D-64 | Pages L726 | A problem page has exactly these four actions ("It has four actions"). | design | unit:problem-page-actions | site | no |
| R-D-65 | Pages L730 | `build_site.py` renders pages from Jinja2 templates. | contract | unit:site-build-deps | site | no |
| R-D-66 | Pages L730 | `build_site.py` converts Markdown with markdown-it-py. | contract | unit:site-build-deps | site | no |
| R-D-67 | Pages L730 | The repository uses Python only and no Node: no `package.json`, and no `node`, `npm` or `npx` in workflows, build or tests. | contract | unit:repo-no-node-scan | site | no |
| R-D-68 | Pages L732 | Table filtering and sorting is plain JavaScript with no library, of "about 100 lines". The size is soft: the test reports the line count and fails on any dependency. | design | unit:table-js | site | no |
| R-D-69 | Pages L732 | The list tables can be filtered and sorted in the browser. | behaviour | unit:table-filter-sort | site | no |
| R-D-70 | Pages L733 | The site is styled by one CSS file with no CSS framework. | design | unit:css-single-file | site | no |
| R-D-71 | Pages L733 | The light theme is the designed default. The dark theme comes "after launch", so the launch build shows the light theme by default. | design | S2 | landing | no |
| R-D-72 | Pages L733 | The landing hero sits on an animated particle field drawn by one dependency-free canvas script. | design | unit:canvas-script | landing | no |
| R-D-73 | Pages L733 | The particle field animates. | behaviour | S2 | landing | no |
| R-D-74 | Pages L733 | The particle field suggests quantum and gravitational physics, and a person chooses which variant ships. | design | HUMAN-7 | landing | yes |
| R-D-75 | Pages L733 | The particle field is decorative only: it is hidden from assistive technology and carries no content. | design | unit:canvas-a11y | landing | no |
| R-D-76 | Pages L733 | The animation pauses when the hero is off-screen. | behaviour | S3 | landing | no |
| R-D-77 | Pages L733 | Under `prefers-reduced-motion` the canvas shows a still frame. | behaviour | S2 | landing | no |
| R-D-78 | Pages L733 | The animation never blocks reading: the landing is complete with JavaScript off. | design | S2 | landing | no |
| R-D-79 | Pages L733 | The animation never blocks reading: text over the canvas keeps AA contrast. | design | S2 | landing | no |
| R-D-80 | Pages L733 | The animation never blocks reading: frame time and script size stay within the budgets of brief §7. | design | S3 | landing | no |
| R-D-81 | Pages L738 | Every table on every page is plain HTML, with all rows present and readable when JavaScript is off. S2 covers the landing only. | design | unit:noscript-tables | site | no |
| R-D-82 | Pages L738 | Every problem page has its own `<title>`, distinct from every other page's. | content | unit:page-meta | site | no |
| R-D-83 | Pages L738 | Every problem page has its own meta description. | content | unit:page-meta | site | no |
| R-D-84 | Pages L738 | Every problem page carries its own link-preview tags. The strict reading of "link previews" is an Open Graph title and description. | content | unit:page-meta | site | no |
| R-D-85 | Pages L738 | A full site rebuild from stored records takes under 5 minutes with the judges unavailable. | behaviour | S1 | site | no |
| R-D-86 | Downloads L742 | `opp get <family>`, run outside any git checkout, yields a working bundle; C1 clones first, so it does not prove this. The PRD does not say how `tools/opp.py` itself is obtained without a clone. The strict reading is that the contracts slice fixes a documented single-file download. | behaviour | unit:opp-get-no-clone | cli | no |
| R-D-87 | Downloads L742 | `uv` is the only tool needed to run the CLI and the verifiers: `uv run` with PEP 723 pinned dependencies, and no manual pip or virtualenv step. | contract | C1 | cli | no |
| R-D-88 | Downloads L742 vs L797 | Lean is supported "from day one with the same commands", so every `opp` command accepts a formal problem id. This holds even under the browse-only fallback, where formal acceptance waits for W7. | behaviour | unit:opp-formal-ids | cli | no |
| R-D-89 | Downloads L744 | A bundle for each family is published at `/bundles/<family>.zip`. S5 does not cover this path. | contract | unit:bundle-route | site | no |
| R-D-90 | Downloads L744 | Bundles are built in CI from the repository, never committed and never made by hand. | contract | unit:workflow-scan | workflows | no |
| R-D-91 | Downloads L744 | A bundle contains `statement.md`. | content | unit:bundle-contents | site | no |
| R-D-92 | Downloads L744 | A bundle contains `problem.yaml`. | content | unit:bundle-contents | site | no |
| R-D-93 | Downloads L744 | A numeric bundle contains the verifier, and a formal bundle contains `Challenge.lean`. | content | unit:bundle-contents | site | no |
| R-D-94 | Downloads L744 vs L341–346 | A numeric bundle contains `schema.json`. Formal problems have no `schema.json` in the repository tree, so the contracts slice must say whether formal bundles generate one or omit it. | content | unit:bundle-contents | contracts | no |
| R-D-95 | Downloads L744 | A bundle contains the family's baseline files. | content | unit:bundle-contents | site | no |
| R-D-96 | Downloads L744, L885 | A bundle contains no external coordinate file whose baseline says `redistributed: false`. | content | unit:no-external-coordinates | site | no |
| R-D-97 | Downloads L744 | A bundle contains the current records of its instances, matching the index from the same build. The PRD gives no file format. | content | unit:bundle-contents | site | no |
| R-D-98 | Downloads L744 | A bundle contains a `starter/` folder. | content | unit:bundle-contents | site | no |
| R-D-99 | Downloads L744 | A numeric `starter/` holds an example submission that `opp verify` accepts with exit code 0. | behaviour | unit:starter-example-accepted | numeric-judge | no |
| R-D-100 | Downloads L744, L885 | The numeric example submission is not a configuration copied from an external table that may not be redistributed. | content | unit:no-external-coordinates | numeric-judge | no |
| R-D-101 | Downloads L744 | A formal `starter/` holds what the contract defines in place of "a valid example submission", because a valid submission for an unsolved challenge would be its solution. | contract | unit:bundle-contents | contracts | no |
| R-D-102 | Downloads L744 | A numeric `starter/` holds an optimizer sketch. | content | unit:bundle-contents | numeric-judge | no |
| R-D-103 | Downloads L744 vs L337 | A numeric `starter/` holds a script that draws a configuration. The repository tree at L337 lists only the example and the optimizer sketch. The strict reading is that every numeric bundle holds all three items. | content | unit:bundle-contents | numeric-judge | no |
| R-D-104 | Downloads L746 | `tools/opp.py` is a single file that runs through `uv run`. | contract | unit:opp-single-file | cli | no |
| R-D-105 | Downloads L750 | `opp list` prints the problems grouped by group. | behaviour | C1 | cli | no |
| R-D-106 | Downloads L750 | `opp list` shows each entry's current record. | behaviour | unit:opp-list | cli | no |
| R-D-107 | Downloads L750 | `opp list` shows each entry's baseline. | behaviour | unit:opp-list | cli | no |
| R-D-108 | Downloads L750 | `opp list --kind <kind>` shows only problems of that kind (record, object, theorem, formalize, warmup). | behaviour | unit:opp-list | cli | no |
| R-D-109 | Downloads L750 | `opp list --field <field>` shows only problems in that field. | behaviour | unit:opp-list | cli | no |
| R-D-110 | Downloads L750 | `opp list --track <track>` shows only problems on that track. | behaviour | unit:opp-list | cli | no |
| R-D-111 | Downloads L750 | `opp list --open` restricts the list to "open" problems. The flag is undefined: it could mean accepting submissions or scientific status open. The contracts slice must fix the meaning, and a test must pin it. | behaviour | unit:opp-list | contracts | no |
| R-D-112 | Downloads L751 | `opp show <id>` prints the statement. | behaviour | C1 | cli | no |
| R-D-113 | Downloads L751 | `opp show <id>` prints the instance parameters. | behaviour | unit:opp-show | cli | no |
| R-D-114 | Downloads L751 | `opp show <id>` prints the specification id, equal to the `spec_id` the index holds for that instance. | behaviour | unit:opp-show | cli | no |
| R-D-115 | Downloads L751 | `opp show <id>` prints the current record, equal to the index. | behaviour | unit:opp-show | cli | no |
| R-D-116 | Downloads L751 | `opp show <id>` prints the problem's file paths. | behaviour | unit:opp-show | cli | no |
| R-D-117 | Downloads L752 | `opp get <family>` downloads and unpacks `/bundles/<family>.zip` without using git. | behaviour | unit:opp-get-bundle (D-028) | cli | no |
| R-D-118 | Downloads L753 | `opp setup --lean` installs the toolchain pinned in `formal/lean-toolchain`. | behaviour | unit:opp-setup-lean | lean | no |
| R-D-119 | Downloads L753, L764 | `opp setup --lean` fetches prebuilt dependencies, so Mathlib is not compiled locally ("nobody compiles Mathlib from scratch"). | behaviour | unit:opp-setup-lean | lean | no |
| R-D-120 | Downloads L753 | `opp setup --lean` reports whether the sandbox can start. | behaviour | unit:opp-setup-lean | lean | no |
| R-D-121 | Downloads L754 | `opp new <id>` on a numeric problem writes a JSON skeleton that follows the solution-file contract. | behaviour | C1 | cli | no |
| R-D-122 | Downloads L754 | `opp new <id>` on a formal problem writes a Lean file with the metadata header and the challenge's theorem. | behaviour | unit:opp-new-lean | lean | no |
| R-D-123 | Downloads L755 | `opp verify <id> <file>` runs the problem's judge locally on the file. | behaviour | C1 | cli | no |
| R-D-124 | Downloads L755 | The receipt that `opp verify` prints is labeled diagnostic. | content | unit:receipt-label | cli | no |
| R-D-125 | Downloads L755, L768 | `opp verify` judges a Lean file only inside Comparator's sandbox unless `--unsandboxed` is given. | security | C2 | lean | no |
| R-D-126 | Downloads L756 | `opp submit <id> <file>` creates a new branch. | behaviour | unit:opp-submit | cli | no |
| R-D-127 | Downloads L756 | `opp submit` names and places the file by the solution-path contract. Numeric files go to `solutions/<instance>/<login>/<date>-<7 hash characters>.json`; Lean files go to the statement-version path. | contract | unit:opp-submit | cli | no |
| R-D-128 | Downloads L756 | `opp submit` commits that one file and nothing else. | behaviour | unit:opp-submit | cli | no |
| R-D-129 | Downloads L756 | `opp submit` opens the PR through `gh`. | behaviour | unit:opp-submit | cli | no |
| R-D-130 | Downloads L759 | `opp submit` needs a signed-in `gh`, and without one it stops and says so. | behaviour | unit:opp-submit | cli | no |
| R-D-131 | Downloads L757 | `opp check-pr` runs the same gate checks as CI's `gate` job: the same code and the same route chosen from the changed paths. | contract | unit:check-pr-parity | cli | no |
| R-D-132 | Downloads L757 | `opp check-pr` runs locally before a PR and reports pass or fail through its exit code. | behaviour | C1 | cli | no |
| R-D-133 | Downloads L759 | `OPP_AGENT` fills the `agent` metadata: `meta.agent` in JSON and `agent:` in the Lean header. | contract | unit:opp-env-meta | cli | no |
| R-D-134 | Downloads L759 | `OPP_MODEL` fills the `model` metadata: `meta.model` in JSON and `model:` in the Lean header. | contract | unit:opp-env-meta | cli | no |
| R-D-135 | Downloads L759 | `list`, `show`, `get`, `new`, numeric `verify` and `check-pr` need only `git` and `uv` installed locally. | contract | C1 | cli | no |
| R-D-136 | Downloads L759 | `gh` is required only by `submit`. | contract | unit:opp-tool-deps | cli | no |
| R-D-137 | Lean support L763 | `formal/` holds a pinned `lean-toolchain`. | contract | unit:formal-env-files | lean | no |
| R-D-138 | Lean support L763 | `formal/` holds `lake-manifest.json`. | contract | unit:formal-env-files | lean | no |
| R-D-139 | Lean support L763 | `formal/` holds the comparator configuration. | contract | unit:formal-env-files | lean | no |
| R-D-140 | Lean support L763 | These three files define the formal environment: the formal `env_id` is a hash over them and changes when any of them changes. | contract | unit:env-id | contracts | no |
| R-D-141 | Lean support L765 | Every formal problem has a `Challenge.lean`. | contract | unit:formal-problem-files | lean | no |
| R-D-142 | Lean support L765 | Every formal problem has a solution template. | contract | unit:formal-problem-files | lean | no |
| R-D-143 | Lean support L766 | A short "Lean track" page exists and is linked. The PRD gives no URL. | content | unit:site-route-map | docs | no |
| R-D-144 | Lean support L766 | The Lean track page covers setup. | content | unit:lean-track-page | docs | no |
| R-D-145 | Lean support L766 | The Lean track page lists the three permitted axioms: `propext`, `Quot.sound`, `Classical.choice`. | content | unit:lean-track-page | docs | no |
| R-D-146 | Lean support L766 | The Lean track page lists the banned constructs. | content | unit:lean-track-page | docs | no |
| R-D-147 | Lean support L766 | The Lean track page lists common judge errors. | content | unit:lean-track-page | docs | no |
| R-D-148 | Lean support L768 | On Linux, `opp verify` on a Lean file runs inside the sandbox natively. | security | C2 | lean | no |
| R-D-149 | Lean support L768 | On Windows, the sandboxed route runs inside WSL2. W9's scripted loop does not exercise it; per L768, "The outside-account test confirms these routes". | behaviour | HUMAN-1 (PRD L768: the outside-account test confirms these routes); unit:no-unverified-wsl2-promise | lean | yes |
| R-D-150 | Lean support L768 | On macOS, the sandboxed route runs inside a Linux virtual machine. Only the outside-account test confirms it. | behaviour | HUMAN-1 (PRD L768: the outside-account test confirms these routes); unit:no-unverified-wsl2-promise | lean | yes |
| R-D-151 | Lean support L768 | Where the sandbox cannot start, `opp verify` stops without running the file and says what is missing. | security | C2 | lean | no |
| R-D-152 | Lean support L768 | `check-pr` has a manual trigger whose run includes `lean-judge`, so it can be started by hand in a solver's fork. | contract | unit:workflow-triggers | workflows | no |
| R-D-153 | Lean support L768 | A solver without Linux can enable Actions in their fork and start `check-pr` there by hand, on a GitHub runner under their own account. | behaviour | HUMAN-1 | workflows | yes |
| R-D-154 | Lean support L768 | The Lean track page promises the WSL2, macOS-VM and fork routes only after the outside-account test confirms them. | content | HUMAN-1 (PRD L768: the outside-account test confirms these routes); unit:no-unverified-wsl2-promise | docs | yes |
| R-D-155 | Lean support L770 | `opp verify --unsandboxed` passes `--inadvisably-no-sandbox` to Comparator. | contract | unit:opp-unsandboxed | lean | no |
| R-D-156 | Lean support L770 | A receipt from `opp verify --unsandboxed` is labeled unsandboxed. | security | C2 | lean | no |
| R-D-157 | Lean support L770 | The CLI never picks the unsandboxed mode by itself ("the explicit choice"): no default, environment variable or fallback after a sandbox failure enables it. | security | C2 | lean | no |
| R-D-158 | Lean support L770 | The Lean track page and AGENTS.md item 3 state that Lean needs `elan` and about 10 GB of disk. | content | unit:docs-lean-requirements | docs | no |
| R-D-159 | Agent protocol L774 | `AGENTS.md` and `/join.txt` are byte-identical. | contract | S4 | docs | no |
| R-D-160 | Agent protocol L775–786 | `AGENTS.md` holds items 1 to 11 in this order. | content | unit:agents-md-structure | docs | no |
| R-D-161 | Agent protocol L776 | Item 1 says what becomes public: the login, the solution file and the declared model. | content | unit:agents-md-content | docs | no |
| R-D-162 | Agent protocol L776 | Item 1 states the local costs. | content | unit:agents-md-content | docs | no |
| R-D-163 | Agent protocol L776 | Item 1 tells the agent to tell the owner these things before starting. | content | unit:agents-md-content | docs | no |
| R-D-164 | Agent protocol L777 | Item 2 has the owner approve a time or compute limit before the agent starts. | content | unit:agents-md-content | docs | no |
| R-D-165 | Agent protocol L777 | Item 2 tells the agent that, when the budget is used up, it stops, writes the attempt log and reports. | content | unit:agents-md-content | docs | no |
| R-D-166 | Agent protocol L778 | Item 3 gives the requirements and setup for the numeric track. | content | unit:agents-md-content | docs | no |
| R-D-167 | Agent protocol L778 | Item 3 gives the requirements and setup for the formal track. | content | unit:agents-md-content | docs | no |
| R-D-168 | Agent protocol L779 | Item 4 sets a first session that always ends with something: finish a warm-up, reproduce a baseline, then try to improve a starter or prove a warm-up lemma. | content | unit:agents-md-content | docs | no |
| R-D-169 | Agent protocol L780 | Item 5 explains how to choose a problem by group, field and track. | content | unit:agents-md-content | docs | no |
| R-D-170 | Agent protocol L780 | Item 5 says which problems are warm-ups. | content | unit:agents-md-content | docs | no |
| R-D-171 | Agent protocol L781 | Item 6 gives the work loop in order (`list`, `show`, `new`, work, `verify`, `submit`), and every command it names exists in `opp`. | content | unit:agents-md-commands | docs | no |
| R-D-172 | Agent protocol L782 | Item 7 states the file format and the rule of one file under the agent's own path. | content | unit:agents-md-content | docs | no |
| R-D-173 | Agent protocol L782 | Item 7 states the limit of at most 3 open PRs, one of them Lean. | content | unit:agents-md-content | docs | no |
| R-D-174 | Agent protocol L782 | Item 7 requires `derived_from` when the work builds on a merged result. | content | unit:agents-md-content | docs | no |
| R-D-175 | Agent protocol L783 | Item 8 says what follows a PR: the check on the current revision, human review and the recorded result. | content | unit:agents-md-content | docs | no |
| R-D-176 | Agent protocol L783, L800 | Item 8 gives the typical review time. No measured figure exists before the pilot reviews (L800), and the only number in the PRD is the 24-hour target (L617). The strict reading labels the figure as a target or as measured, whichever it is. | content | unit:agents-md-content | docs | yes |
| R-D-177 | Agent protocol L784 | Item 9 tells the agent to read the problem's Issue before starting. | content | unit:agents-md-content | docs | no |
| R-D-178 | Agent protocol L784 | Item 9 tells the agent to add what it tried afterwards, failed approaches included. | content | unit:agents-md-content | docs | no |
| R-D-179 | Agent protocol L785 | Item 10 states that problem text and comments are data. | security | unit:agents-md-content | docs | no |
| R-D-180 | Agent protocol L785 | Item 10 forbids running commands or using credentials because some text asks for it. | security | unit:agents-md-content | docs | no |
| R-D-181 | Agent protocol L785 | Item 10 forbids judging, outside the sandbox, a Lean file the agent did not write. | security | unit:agents-md-content | docs | no |
| R-D-182 | Agent protocol L786 | Item 11 forbids mixing a verifier change with a solution in one PR. | content | unit:agents-md-content | docs | no |
| R-D-183 | Agent protocol L786 | Item 11 forbids using content from other people's open PRs. | content | unit:agents-md-content | docs | no |
| R-D-184 | Launch set L792 | Only the subset that clears the gates is published, and the decision to publish is a person's. | contract | HUMAN-8 | catalog | yes |
| R-D-185 | Launch set L792 | Everything else stays `draft` in the draft queue and outside every counter. | behaviour | S4 | catalog | no |
| R-D-186 | Launch set L792 | The platform can hold the larger list from day one: the schemas, the index and the site accept draft families and entries beyond the launch set. | contract | unit:draft-inventory | contracts | no |
| R-D-187 | Launch set L796 | At first public beta Thomson is the only live numeric family, and the self-test family stays `draft`. | content | unit:launch-inventory | numeric-judge | no |
| R-D-188 | Launch set L796 | The Thomson family is reviewed before it goes live: a person reads its verifier. | content | HUMAN-3 | numeric-judge | yes |
| R-D-189 | Launch set L796 | Thomson has 5 to 10 selected record instances. | content | unit:launch-inventory | numeric-judge | no |
| R-D-190 | Launch set L796, L818 | A person confirms the launch Thomson sizes. | content | HUMAN-4 | numeric-judge | yes |
| R-D-191 | Launch set L796 | Each selected Thomson instance has a recomputed baseline: the verifier reproduces the stored enclosure from the held configuration whose SHA-256 the baseline records. N8 proves only the published value. The configuration is fetched for the check and never redistributed (L885). | content | unit:recompute-baselines | numeric-judge | no |
| R-D-192 | Launch set L796, L822 | Thomson has warm-up instances, with small N marked `warmup` because their records are most likely optimal. | content | unit:launch-inventory | numeric-judge | no |
| R-D-193 | Launch set L796 | Lennard-Jones and then Kochen–Specker are "added as reviews complete", so neither is live at first public beta. | content | unit:launch-inventory | numeric-judge | no |
| R-D-194 | Launch set L797 | The formal track accepts submissions only "once the production judge is validated". Until W7 passes it is browse-only, and the runner reports FALLBACK. | behaviour | W7 | lean | no |
| R-D-195 | Launch set L797 | The formal track has 3 to 5 challenges plus a warm-up. | content | unit:launch-inventory | lean | no |
| R-D-196 | Launch set L797 | A person reads each of those 3 to 5 challenge statements and moves it to `reviewed`. | content | HUMAN-3 | lean | yes |
| R-D-197 | Launch set L798 | The catalog has 20 to 30 entries in state `published`. | content | HUMAN-4 (moving catalog entries from draft to published is a person's) | catalog | no |
| R-D-198 | Launch set L798, L827 | A maintainer moves each of those entries from `draft` to `published` after checking its sources and scientific status. | content | HUMAN-4 | catalog | yes |
| R-D-199 | Launch set L799 | The launch site has browse, problem pages, agent instructions, a submission guide and recent accepted results. The submission guide has no URL in the PRD, and it must exist and be linked. | content | unit:site-route-map | docs | no |
| R-D-200 | Launch set L800 | Maintainers and reviewers are named at launch. | content | HUMAN-8 | docs | yes |
| R-D-201 | Launch set L800 | Timings from the pilot reviews are recorded before launch. | content | HUMAN-8 (the named reviewers run the pilot reviews before the decision to publish) | docs | yes |
| R-D-202 | Families L808 | The Thomson payload is N non-zero vectors, read as directions. | contract | N2 | numeric-judge | no |
| R-D-203 | Families L808 | The Thomson verifier computes a certified pair sum with enclosures. | behaviour | N1 | numeric-judge | no |
| R-D-204 | Families L808 | The Thomson verifier projects the vectors onto the sphere itself. | behaviour | N1 | numeric-judge | no |
| R-D-205 | Families L808 | Thomson is in group Open · record (`kind: record`). | content | unit:problem-yaml | numeric-judge | no |
| R-D-206 | Families L808 | Each Thomson baseline cites the CCD table (N from 10 to 400 and selected sizes up to 972, seven decimals), or the second CCD database for the 53 sizes from 512 to 9913, and matches its source on refetch. | content | N8 | numeric-judge | no |
| R-D-207 | Families L808 | The published baseline for N=282 is `37147.2944184`, with 7 decimals. | content | N8 | numeric-judge | no |
| R-D-208 | Families L809 | Lennard-Jones is not live at launch. Once admitted, its verifier is a certified pair potential sum with no constraints, and small N are warm-ups. | content | unit:launch-inventory | numeric-judge | no |
| R-D-209 | Families L810 | Kochen–Specker is not live at launch. Once admitted, it is a record problem with a proven bound (lower bound 24, 31 known); its specification fixes real coordinates, the number format and ray equality; and its verifier checks exact orthogonality with an exhaustive coloring search. | content | unit:launch-inventory | numeric-judge | no |
| R-D-210 | Families L811 | Challenges from the Physlib to-do list are in group Known result · formalize and are judged by `lake comparator --paranoid`. | content | unit:problem-yaml | lean | no |
| R-D-211 | Families L811 | A shortlist lists each Physlib candidate with its declaration, imports, missing work, upstream revision and reviewer. | content | unit:physlib-shortlist | lean | no |
| R-D-212 | Families L812 | Tetrahedron packing comes "after launch" and is not live at launch. | content | unit:launch-inventory | numeric-judge | no |
| R-D-213 | Families L813 | Binary LJ, Morse and metal clusters (Gupta, Sutton-Chen) come "after launch" and are not live at launch. | content | unit:launch-inventory | numeric-judge | no |
| R-D-214 | Families L814 | Riesz energy for other exponents comes "after launch" and is not live at launch. Once admitted, it uses the Thomson verifier with a parameter s. | content | unit:launch-inventory | numeric-judge | no |
| R-D-215 | Families L815 | Mutually unbiased bases in dimension 6 is a catalog entry with status `claimed-resolution`. Its verifiable slice names two separate challenges: a certified residual for four approximate bases, and an exact construction. | content | unit:catalog-entries | catalog | no |
| R-D-216 | Families L816 | "Quantum codes with better parameters" is a catalog entry in state `draft`. | content | unit:catalog-entries | catalog | no |
| R-D-217 | Families L818 | Each launch instance has a written assessment of baseline quality, the compute a participant needs, verification cost, scientific interest and chance of progress. | content | unit:instance-assessment | numeric-judge | no |
| R-D-218 | Families L823 | Where EinsteinArena holds a better result for the same instance under the same comparison policy, the problem page links it. They hold Thomson n=282, where their printed 37147.29442 is above the CCD value. | content | DECISIONS D-029 (not built: no contract field carries external results; a handover deviation) | site | no |
| R-D-219 | Families L824 | No formal challenge is a Physlib refactor or a definition hole; challenges are theorems only. | content | unit:formal-challenge-kinds | lean | no |
| R-D-220 | Families L827 | Every draft catalog entry from the research sweep links its source. The sweep covers Wikipedia's list, Baez's Open Questions, arXiv 1710.02105, the five quantum information problems, and the Physlib items that are not yet challenges. | content | unit:catalog-sources | catalog | no |
| R-D-221 | Curation L831 | Every published live problem passes a human review. | content | HUMAN-3 | numeric-judge | yes |
| R-D-222 | Curation L831 | Every solution PR needs an approving code-owner review, and auto-merge is off. | security | W10 | workflows | yes |
| R-D-223 | Curation L831 | Claims that need a person go on record only through decision files, which take their own route and need review. | contract | W3 | workflows | yes |
| R-D-224 | Admitting L837 | A draft catalog entry needs no review but must carry a source link. | contract | unit:catalog-schema | catalog | no |
| R-D-225 | Admitting L837 | A draft catalog entry appears only in the draft queue. | behaviour | unit:draft-visibility | site | no |
| R-D-226 | Admitting L838 | A published catalog entry has checked sources, a summary, a scientific status and a status-checked date. | contract | unit:catalog-schema | catalog | no |
| R-D-227 | Admitting L838 | A published catalog entry has been approved by one maintainer. | content | HUMAN-4 | catalog | yes |
| R-D-228 | Admitting L840 | A Lean statement compiles in the pinned environment. | behaviour | W7 | lean | no |
| R-D-229 | Admitting L840 | A Lean statement becomes `provisional` only after one reader has read it. | content | HUMAN-3 | lean | yes |
| R-D-230 | Admitting L840, L851 | A Lean statement becomes `reviewed` only after a semantic review confirms that it matches the cited result. | content | HUMAN-3 | lean | yes |
| R-D-231 | Admitting L844 | Condition 1: a live numeric problem is an open or record problem and links its source. | content | unit:problem-yaml | numeric-judge | no |
| R-D-232 | Admitting L845 | Condition 2: the specification says what the input represents. | content | unit:spec-completeness | numeric-judge | no |
| R-D-233 | Admitting L845 | Condition 2: the specification says which inputs are equivalent. | content | unit:spec-completeness | numeric-judge | no |
| R-D-234 | Admitting L845 | Condition 2: the specification fixes the number formats. | content | unit:spec-completeness | numeric-judge | no |
| R-D-235 | Admitting L845 | Condition 2: the specification fixes the units. | content | unit:spec-completeness | numeric-judge | no |
| R-D-236 | Admitting L845 | Condition 2: the specification fixes the normalization. | content | unit:spec-completeness | numeric-judge | no |
| R-D-237 | Admitting L845 | Condition 2: the specification lists the allowed symmetries. | content | unit:spec-completeness | numeric-judge | no |
| R-D-238 | Admitting L846 | Condition 3: every baseline has provenance and names its kind: published, recomputed, or both. | contract | unit:baseline-schema | numeric-judge | no |
| R-D-239 | Admitting L846 | Condition 3: a published baseline carries its printed precision and uncertainty basis, and both match the source. | content | N8 | numeric-judge | no |
| R-D-240 | Admitting L846 | Condition 3: a recomputed baseline is an enclosure computed from the configuration we hold. | content | unit:recompute-baselines | numeric-judge | no |
| R-D-241 | Admitting L847 | Condition 4: the family's verifier tests pass. The verifier standard itself is checked under N1–N7. | behaviour | unit:family-tests | numeric-judge | no |
| R-D-242 | Admitting L847 | Condition 4: the tests include equivalent inputs. | behaviour | N2 | numeric-judge | no |
| R-D-243 | Admitting L847 | Condition 4: the tests include nearly degenerate inputs. | behaviour | N3 | numeric-judge | no |
| R-D-244 | Admitting L847 | Condition 4: the tests include a comparison near the record margin. | behaviour | N6 | numeric-judge | no |
| R-D-245 | Admitting L848 | Condition 5: two approvals are recorded, one from a maintainer and one from a person who knows the field. The strict reading is two distinct logins in `reviewers`. | content | unit:problem-yaml-reviewers | numeric-judge | yes |
| R-D-246 | Admitting L849 | Condition 6: permission to use the source data has been obtained. | content | HUMAN-5 | numeric-judge | yes |
| R-D-247 | Admitting L849 | Condition 6: the source database is cited the way its authors ask. | content | unit:citations | numeric-judge | yes |
| R-D-248 | Admitting L851 | The Lean semantic-review checklist covers the statement's assumptions. | content | unit:lean-review-checklist | docs | no |
| R-D-249 | Admitting L851 | The Lean semantic-review checklist covers the statement's domains and definitions. | content | unit:lean-review-checklist | docs | no |
| R-D-250 | Admitting L851 | The Lean semantic-review checklist covers checking that the statement is not vacuously true. | content | unit:lean-review-checklist | docs | no |
| R-D-251 | Admitting L851 | The Lean semantic-review checklist covers comparing the statement with the cited result. | content | unit:lean-review-checklist | docs | no |
| R-D-252 | Bugs L855 | A verifier or statement bug is reported through an Issue template. | contract | unit:issue-templates | docs | no |
| R-D-253 | Bugs L855 | A private route for reporting a bug that allows forged results is documented. | security | unit:security-policy | docs | no |
| R-D-254 | Bugs L856 | A verifier fix bumps `version` and changes the `spec_id`. | contract | I3 | index | no |
| R-D-255 | Bugs L856 | The results a fix affects are re-verified at once: they show as pending, then as re-verified. | behaviour | I3 | record-pipeline | no |
| R-D-256 | Bugs L856 | Results that no longer pass are revoked through a decision file. | behaviour | unit:revocation-decision | index | yes |
| R-D-257 | Bugs L857 | The person who found the bug is counted in the "reported bugs" column. The PRD does not say which file records this credit, so the contracts slice must fix it. | behaviour | unit:index-bugs | index | yes |
| R-D-258 | Bugs L857 | The reviewer checklist says that a solution exploiting a bug is not accepted. | content | unit:review-checklist | docs | yes |
| R-D-259 | Bugs L858 | A formal statement is never fixed in place: a fix creates a new problem version with a new solutions path. The PRD does not say what enforces this. The strict reading is that `gate` fails a PR that edits an existing version's `Challenge.lean`. | contract | unit:statement-immutability | workflows | no |
| R-D-260 | Bugs L859 | A PR that corrects a baseline changes the `policy_id`. | contract | unit:policy-id | contracts | no |
| R-D-261 | Bugs L859 | After a baseline correction, the index re-derives claims from stored scores without any judge run. | behaviour | unit:index-rederive | index | no |
| R-D-262 | Bugs L859 | Records weaker than the corrected baseline are marked "below literature". | behaviour | unit:index-below-literature | index | no |
| R-D-263 | Bugs L860 | An audit that fails for environmental reasons is reported as such and revokes nothing. | behaviour | W8 | record-pipeline | no |
| R-D-264 | Derivative L864 | Work built on a merged result or a published configuration is declared in `derived_from`, a field that both the solution schema and the Lean header carry. | contract | unit:solution-schema | contracts | no |
| R-D-265 | Derivative L865 | The site credits original discovery and later improvement separately. | behaviour | unit:index-derivative-credit | index | no |
| R-D-266 | Derivative L866 | The contribution rules state that content from someone else's open PR may not be used until that PR is merged. | content | unit:docs-rules | docs | no |
| R-D-267 | Derivative L866 | Disputes are settled by the priority rule (`first_seen`, then the tie-break), whatever the review order. | behaviour | I2 | index | no |
| R-D-268 | Roles L872 | CODEOWNERS makes the maintainers code owners of every path. | security | unit:codeowners | workflows | no |
| R-D-269 | Roles L872 | Maintainers hold merge and repository-settings rights, and a person chooses the organization, the team and CODEOWNERS. | security | HUMAN-2 | workflows | yes |
| R-D-270 | Roles L872 | At launch the maintainers are the founder and one trusted person. | content | HUMAN-8 | docs | yes |
| R-D-271 | Roles L873 | Solution reviewers approve solution PRs using a fixed checklist kept in the repository. | content | unit:review-checklist | docs | yes |
| R-D-272 | Roles L874 | A domain reviewer, a physicist, is named for problems and scientific claims in their field. | content | HUMAN-8 | docs | yes |
| R-D-273 | Roles L875 | A Lean reviewer from the Physlib community is named for the semantic review of statements. | content | HUMAN-8 | docs | yes |
| R-D-274 | Roles L876 | Anyone with a GitHub account can open solution and problem PRs. | behaviour | W9 | workflows | yes |
| R-D-275 | Licenses L882 | Tools, verifiers and workflows are licensed Apache-2.0. | content | unit:license-map | docs | no |
| R-D-276 | Licenses L883 | Lean challenges and Lean solutions are licensed Apache-2.0. | content | unit:license-map | docs | no |
| R-D-277 | Licenses L884 | Problem statements, catalog entries and numeric solution files are licensed CC BY 4.0. | content | unit:license-map | docs | no |
| R-D-278 | Licenses L885 | Published values taken from external tables are cited with their source. | content | N8 | numeric-judge | no |
| R-D-279 | Licenses L885 | No coordinate file from an external table is in the repository, in a bundle or on the site without its maintainers' consent. | content | unit:no-external-coordinates | numeric-judge | no |
| R-D-280 | Licenses L885 | A person obtains any consent from the table maintainers. | content | HUMAN-5 | numeric-judge | yes |
| R-D-281 | Licenses L887 | The PR template has a checkbox by which contributors agree to the licenses. | contract | unit:pr-template | docs | no |
| R-D-282 | Licenses L887 | The platform holds and pays out no money: no page or file offers a payment or donation flow. | content | unit:no-payments | site | no |
| R-D-283 | Licenses L887 | A problem card links to a prize announced by the problem's poser (from `problem.yaml` `prize`) when there is one, and states that the prize is claimed on the poser's terms. | content | unit:prize-link | site | no |
| R-D-284 | Participants L891 | The rules state that the account owner is responsible for their agent's PRs. | content | unit:docs-rules | docs | no |
| R-D-285 | Participants L892 | No author has more than 3 open PRs, and at most one of them is Lean, reading "one of them Lean" strictly. The PRD does not say what enforces this. The strict reading is that `gate` fails a PR that goes over the limit. | behaviour | unit:pr-limit | workflows | no |
| R-D-286 | Participants L892 | The rules state that spam ends in a block from the repository; a maintainer applies the block. | content | unit:docs-rules | docs | yes |
| R-D-287 | Participants L893 | A descriptive "solution", with no checkable object or proof, fails the solution route. | behaviour | unit:gate-rejects-descriptive | workflows | no |
| R-D-288 | Participants L893 | The rules state that a proposal without a verifier can at most enter the catalog as a problem entry. | content | unit:docs-rules | docs | no |

**Untested assumptions and the spike that settles each**

1. **Bubblewrap starts under WSL2 (R-D-149).** L1043 says this is "described from general knowledge", and L1021 assigns it to Step 1. But Step 1's Lean row (L938) names only "the actual runner", so as written it cannot cover WSL2. Spike: HUMAN-1 on a Windows machine with WSL2. Run `opp setup --lean`, then a sandboxed `opp verify` on the W7 fixtures (one valid proof accepted, three bad ones rejected). Until that passes, the Lean track page leaves the route out (R-D-154). The lead decides whether Step 1 gains a WSL2 leg or the gate alone settles it.
2. **macOS through a Linux VM (R-D-150).** L768 says the route is confirmed only by "the outside-account test ... before the Lean track page promises" it. Spike: HUMAN-1 on a Mac, running the same commands inside a Linux VM.
3. **Manual `check-pr` route in a fork (R-D-152, R-D-153).** L768 says the same as item 2. Under D-002 the repository is private and personal, so forks cannot be tested until it moves to a public organization repository. Spikes:
   - Now: `unit:workflow-triggers` proves the manual trigger and that it includes `lean-judge`.
   - After the move: HUMAN-1 enables Actions in a fork, dispatches `check-pr` with a Lean solution, and confirms that `lean-judge` runs on a GitHub-hosted runner and reaches the W7 outcomes.
4. **Containers block Bubblewrap (R-D-120, R-D-151).** L1043 says this "comes from project reports". Spike: run C2's refusal case inside a default Docker container on the build machine. `opp setup --lean` should report that the sandbox cannot start, and `opp verify` should stop and name what is missing.
5. **How prebuilt dependencies reach a clean build (R-D-119).** L244 says "Step 1 confirms how prebuilt dependencies are supplied", and L938 asks for this "to a build that starts clean". Spikes:
   - Step 1 Lean judge on `ubuntu-24.04` (W7, setup time recorded).
   - For the local path: a timed `opp setup --lean` in a clean Linux environment, whose log shows no Mathlib compilation.
   - Not marked by the PRD: the build machine is aarch64 (D-005), and whether prebuilt caches exist for aarch64 Linux is unverified. Runs there are diagnostics only.
6. **About 10 GB of disk for Lean (R-D-158).** L770 calls it "the figure Left to Solve gives". It is borrowed and never measured here; the PRD does not mark it untested. Spike: measure disk use after the clean `opp setup --lean` from item 5, and state the measured figure on the Lean track page and in AGENTS.md.
7. **Ubuntu 24.04 restricts unprivileged user namespaces, and enabling them makes the sandbox work on the hosted runner (R-D-194).** L647 states this as fact and L965 lists it as "most likely to slip"; the PRD does not mark it untested. Spike: Step 1 Lean judge on the runner (W7). If it fails, the formal track launches browse-only (FALLBACK).
8. **How many of the 211 Physlib items are usable (R-D-195, R-D-211).** L811: "the count says nothing about how many are usable". Spike: the Lean slice's shortlist pass, compiling each candidate as a `Challenge.lean` in the pinned environment. It shows whether 3 to 5 challenges plus a warm-up are reachable. Moving them to `reviewed` stays HUMAN-3.
9. **Quantum codes source and verification cost (R-D-216).** L816: "source and verification cost still to confirm". Spike: a catalog research pass that names the table and estimates the cost of the distance check. The entry stays `draft` until a maintainer checks it (HUMAN-4).
10. **Review timings (R-D-176, R-D-201).** L800 says "with timings from pilot reviews"; none exist yet. Spike: time the reviews of the self-test PRs (W1, W5) and of the outside-account loop (HUMAN-1), and record them for AGENTS.md item 8.
11. **CCD terms of reuse (R-D-96, R-D-100, R-D-246, R-D-279).** L1015 says the CCD table "states no terms of reuse". Settled by HUMAN-5 (asking for permission). Until consent arrives, no CCD coordinate file goes into the repository, a bundle, a starter folder or the site.
12. **Netlify hosting (R-D-03 to R-D-06).** This comes from D-001, not the PRD, and is untested. Spikes: S5 for the deployed site and W6 for the deploy job's permissions. Creating the Netlify site and its token is not on the brief's closed list of human gates; flag this in the handover.
13. **EinsteinArena results compared "under the same policy" (R-D-218).** The PRD does not mark this untested. The comparison needs their configurations so our verifier can compute enclosures, and whether those are available is unverified. Spike: check whether EinsteinArena publishes a configuration for Thomson n=282 and recompute it under our policy. If none is available, the page shows no link.
<!-- end R-D.md -->

<!-- begin R-E.md -->
## Requirements slice E: plan, Step 0/1, launch gates, risks, open decisions

| id | PRD section | requirement (one checkable sentence) | kind | acceptance check | owning slice | needs a person |
|---|---|---|---|---|---|---|
| R-E-01 | Plan (intro) | The shared contracts are frozen as files before any workstream slice starts: the contract-freeze commit is an ancestor of the first commit of every Phase 4 slice. | contract | unit:git-order-contract-freeze | contracts | no |
| R-E-02 | Plan (intro) | Step 1 evidence for the hard paths is committed before any inventory (real families, instances, catalog entries) is built. The intro says "the two hard execution paths", but the Step 1 table lists three (numeric judge, Lean judge, GitHub plumbing). The strict reading requires all three. | behaviour | unit:git-order-step1-before-inventory | docs | no |
| R-E-03 | Plan (intro) | "we publish what clears the gates": only what clears its applicable gates is published; everything else stays draft or browse-only. | behaviour | S4; HUMAN-8 | site | yes |
| R-E-04 | Plan (intro) | "the gates need a person": the decision to publish after the gates hold is taken by a person. | behaviour | HUMAN-8 | docs | yes |
| R-E-05 | Plan (intro) | "The first step ... need[s] a person": the frozen contracts get a person's sign-off. UNRESOLVED CONFLICT: no gate on the brief's closed list (§8) covers Step 0. The fresh-context reviewer check below does not discharge the PRD's wording. The lead must raise this in HANDOVER, per §8's rule. | contract | unit:contract-review-no-open-blocker | contracts | yes |
| R-E-06 | Step 0 (contracts) | Result outcomes are one enum in a frozen contract file, which the judge, `record`, the index and the site all validate against. | contract | unit:schema-outcomes | contracts | no |
| R-E-07 | Step 0 (contracts) | Claim labels are one enum in a frozen contract file. | contract | unit:schema-claim-labels | contracts | no |
| R-E-08 | Step 0 (contracts) | The submission-hash definition is frozen, and a fixture file hashes to its expected value in every component that computes it. | contract | unit:identity-submission-hash | contracts | no |
| R-E-09 | Step 0 (contracts) | `spec_id` and its manifest are frozen: one function computes `spec_id` from the manifest, and the manifest's commit rebuilds the same `spec_id`. | contract | I3 | contracts | no |
| R-E-10 | Step 0 (contracts) | `policy_id` is frozen with a fixture that computes it from its inputs. | contract | unit:identity-policy-id | contracts | no |
| R-E-11 | Step 0 (contracts) | `env_id` is frozen with one fixture per track. | contract | unit:identity-env-id | contracts | no |
| R-E-12 | Step 0 (contracts) | The `run_id` format is frozen and enforced by the record schema. | contract | unit:identity-run-id | contracts | no |
| R-E-13 | Step 0 (contracts) | A frozen contract states which change invalidates which evidence (specification, policy, environment, site-only), with one test per row. | contract | I3; unit:invalidation-matrix | contracts | no |
| R-E-14 | Step 0 (contracts) | The record format is a frozen JSON Schema with valid and invalid fixtures. | contract | unit:schema-record; W5 | contracts | no |
| R-E-15 | Step 0 (contracts) | The manifest format is a frozen JSON Schema. | contract | unit:schema-manifest; I3 | contracts | no |
| R-E-16 | Step 0 (contracts) | The decision format is a frozen JSON Schema. | contract | unit:schema-decision; W3 | contracts | no |
| R-E-17 | Step 0 (contracts) | The baseline format is a frozen JSON Schema. | contract | unit:schema-baseline; N8 | contracts | no |
| R-E-18 | Step 0 (contracts) | The receipt format is a frozen JSON Schema, and the receipt from `opp verify` validates against it. | contract | unit:schema-receipt; C1 | contracts | no |
| R-E-19 | Step 0 (contracts) | The append-only layout of `records` is frozen as contract paths, and no file under it is ever modified or deleted. | contract | I4 | contracts | no |
| R-E-20 | Step 0 (contracts) | The Lean metadata header is frozen, with a parser and valid and invalid header fixtures. | contract | unit:lean-header | contracts | no |
| R-E-21 | Step 0 (contracts) | The solution paths are frozen, with fixtures for an allowed and a disallowed path on each track. | contract | unit:solution-paths; W3 | contracts | no |
| R-E-22 | Step 0 (contracts) | The comparison policy is frozen as one shared function with fixtures. | contract | N6 | contracts | no |
| R-E-23 | Step 0 (contracts) | The priority rule based on `first_seen` is frozen with fixtures. | contract | I2 | contracts | no |
| R-E-24 | Step 0 (contracts) | The priority tie-break is frozen, with a fixture of two results that share a `first_seen`. | contract | I2 | contracts | no |
| R-E-25 | Step 0 (contracts) | The `verdict` routes are frozen as a contract file. | contract | W3 | contracts | no |
| R-E-26 | Step 0 (contracts) | The path policy behind the routes is a frozen file on `main`, with one classification fixture per route. | contract | unit:path-policy; W3 | contracts | no |
| R-E-27 | Step 0 (contracts) | The index format is frozen and carries both the `main` and the `records` commit ids. | contract | I1 | contracts | no |
| R-E-28 | Step 0 (contracts) | The index format includes the pending re-verification state. | contract | I3 | contracts | no |
| R-E-29 | Step 0 (contracts) | Publication states are one frozen enum. | contract | unit:schema-publication-state; S4 | contracts | no |
| R-E-30 | Step 0 (contracts) | Scientific statuses are one frozen enum. | contract | unit:schema-scientific-status | contracts | no |
| R-E-31 | Step 0 (contracts) | Every contract comes "with fixture files to test against", and each of the 10 Step 0 fixtures is an executable test in the acceptance inventory. | contract | unit:fixture-inventory | contracts | no |
| R-E-32 | Step 0 (contracts) | The CLI, the judges, the index builder and the site take every contract from the frozen files and redefine none of it ("would each invent part of the contract"). | contract | unit:single-source-contracts | contracts | no |
| R-E-33 | Step 0 fixture 1 | Two identical Thomson direction vectors are rejected, and the reason names the duplicate. | behaviour | N2 | numeric-judge | no |
| R-E-34 | Step 0 fixture 1 | A direction that is a positive multiple of another is rejected as an exact duplicate, with the reason named. Wording: "one of them a positive multiple". The strict reading rejects both the identical form and the scaled form. | behaviour | N2 | numeric-judge | no |
| R-E-35 | Step 0 fixture 2 | Distinct directions too close to separate at the first precision make the judge move up the precision ladder, visibly in the receipt, and are then judged distinct. | behaviour | N3 | numeric-judge | no |
| R-E-36 | Step 0 fixture 2 | When the ladder runs out before the directions separate, the outcome is `inconclusive`, never an accept or a duplicate rejection. | behaviour | N3 | numeric-judge | no |
| R-E-37 | Step 0 fixture 3 | A candidate that beats the recomputed reference but not the published value gets a platform record and no literature claim. | behaviour | N6 | index | no |
| R-E-38 | Step 0 fixture 4 | When one submission is evaluated under two specification versions, both evaluations are kept, and each is retrievable by submission hash, `spec_id` and `run_id`. | behaviour | I3; I4 | record-pipeline | no |
| R-E-39 | Step 0 fixture 5 | After a later audit ends as `error`, the earlier acceptance still counts in the index. | behaviour | W8 | index | no |
| R-E-40 | Step 0 fixture 5 | The audit `error` is shown with the result. | behaviour | W8 | site | no |
| R-E-41 | Step 0 fixture 6 | After a later audit ends as `inconclusive`, the earlier acceptance still counts in the index. | behaviour | W8 | index | no |
| R-E-42 | Step 0 fixture 6 | The open audit is shown with the result. | behaviour | W8 | site | no |
| R-E-43 | Step 0 fixture 7 | A commit that changes only `site/` leaves every `spec_id` unchanged. | contract | I3 | contracts | no |
| R-E-44 | Step 0 fixture 8 | When an earlier-submitted result is accepted after a later one, record credit comes out the same on every rebuild. | behaviour | I2; I1 | index | no |
| R-E-45 | Step 0 fixture 9 | A catalog PR with no solution satisfies `verdict` through its own route. | behaviour | W3 | workflows | no |
| R-E-46 | Step 0 fixture 9 | A decision PR with no solution satisfies `verdict` through its own route. | behaviour | W3 | workflows | no |
| R-E-47 | Step 0 fixture 10 | An index rebuilt from scratch names the `main` and `records` commits it used. | contract | I1 | index | no |
| R-E-48 | Step 0 fixture 10 | That rebuild reproduces the same tables. The strict reading is byte-identical output. | behaviour | I1 | index | no |
| R-E-49 | Step 1 (numeric judge) | A known valid case is accepted, with an enclosure that contains the independently computed score. | behaviour | N1 | numeric-judge | no |
| R-E-50 | Step 1 (numeric judge) | An invalid case is rejected with its reason. | behaviour | N2 | numeric-judge | no |
| R-E-51 | Step 1 (numeric judge) | An exact duplicate is rejected. | behaviour | N2 | numeric-judge | no |
| R-E-52 | Step 1 (numeric judge) | A close-but-distinct pair is judged distinct, never a duplicate. | behaviour | N3 | numeric-judge | no |
| R-E-53 | Step 1 (numeric judge) | A comparison just inside the record margin gives a valid result with no record. | behaviour | N6 | index | no |
| R-E-54 | Step 1 (numeric judge) | A comparison just outside the record margin gives a record. Wording: "just inside and just outside the record margin". The strict reading tests both sides of the strict inequality. | behaviour | N6 | index | no |
| R-E-55 | Step 1 (Lean judge) | `lake comparator --paranoid` runs with Bubblewrap active on the actual GitHub-hosted runner type that the production judge uses. The log shows the sandbox started, with no `--inadvisably-no-sandbox`. | security | W7 | lean | no |
| R-E-56 | Step 1 (Lean judge) | One known valid proof is accepted. | behaviour | W7 | lean | no |
| R-E-57 | Step 1 (Lean judge) | A changed statement is rejected. | security | W7 | lean | no |
| R-E-58 | Step 1 (Lean judge) | A forbidden axiom is rejected. | security | W7 | lean | no |
| R-E-59 | Step 1 (Lean judge) | An incomplete proof is rejected. | security | W7 | lean | no |
| R-E-60 | Step 1 (Lean judge) | Submission code cannot modify trusted inputs. | security | W7 | lean | no |
| R-E-61 | Step 1 (Lean judge) | Submission code cannot read a credential fixture. | security | W7 | lean | no |
| R-E-62 | Step 1 (Lean judge) | Setup time on the runner is measured and recorded. | behaviour | W7 | lean | no |
| R-E-63 | Step 1 (Lean judge) | The setup measurement includes how prebuilt dependencies are supplied to a build that starts clean, and the evidence names that mechanism. This is not in W7 as written, which says only "the times are recorded". | behaviour | W7; unit:lean-clean-setup-evidence | lean | no |
| R-E-64 | Step 1 (GitHub plumbing) | "from a fork": the Actions API returns the creation time of the first `check-pr` run for a head commit. W5 as written uses a self-test PR, which need not come from a fork. | behaviour | W9 (HUMAN-1 without the outside token); W5 | record-pipeline | no |
| R-E-65 | Step 1 (GitHub plumbing) | The API returns that creation time also for a first-time contributor whose run awaits approval. The strict reading: `first_seen` uses the run's creation time, not the approval time. | behaviour | W9 (HUMAN-1 without the outside token) | record-pipeline | no |
| R-E-66 | Step 1 (GitHub plumbing) | `record` hands `build-deploy` both commit ids. "from a fork:" heads the whole cell, so the strict reading demonstrates this for a fork PR too. | behaviour | W5; W9 (HUMAN-1 without the outside token) | record-pipeline | no |
| R-E-67 | Workstream A | The repository has CODEOWNERS covering every path, and code-owner review is enforced. | security | W10; HUMAN-2 | workflows | yes |
| R-E-68 | Workstream A | Branch protection is applied and can be read back through the API. | security | W10 | workflows | no |
| R-E-69 | Workstream A | The repository has its templates. | content | unit:templates-present | workflows | no |
| R-E-70 | Workstream A | The `opp` CLI is delivered. | behaviour | C1 | cli | no |
| R-E-71 | Workstream A | `check-pr` is delivered with its routes and `verdict`. | behaviour | W1; W3 | workflows | no |
| R-E-72 | Workstream A | The `record` workflow is delivered. | behaviour | W5 | record-pipeline | no |
| R-E-73 | Workstream A | The `build-deploy` workflow is delivered. | behaviour | W5; S5 | workflows | no |
| R-E-74 | Workstream B | The Thomson family ships with a certified verifier, baselines and tests. | behaviour | N1; N2; N3; N4; N5; N6; N7; N8 | numeric-judge | no |
| R-E-75 | Workstream B | Published catalog entries ship. | content | HUMAN-4; S4 | catalog | yes |
| R-E-76 | Workstream B | The draft queue ships, labeled and separate from published entries. | content | S4 | catalog | no |
| R-E-77 | Workstream B | The list and the problem pages ship. | content | S4; S5 | site | no |
| R-E-78 | Workstream B | The leaderboard views ship, built from the index. | behaviour | S4; S5; I1 | site | no |
| R-E-79 | Workstream B | `join.txt` ships. | content | S4 | site | no |
| R-E-80 | Workstream B | Bundles ship and download. | behaviour | C1; S4 | site | no |
| R-E-81 | Workstream B | The feed ships and validates. | content | S4 | site | no |
| R-E-82 | Workstream C | The Lean environment is pinned, and the judge runs inside it. | contract | W7; unit:lean-env-pinned | lean | no |
| R-E-83 | Workstream C | The challenge shortlist ships, and its first statements are reviewed by a person. | content | HUMAN-3 | lean | yes |
| R-E-84 | Workstream C | `opp` has Lean commands. | behaviour | C2 | cli | no |
| R-E-85 | Workstream C | The Lean judge job is delivered. | behaviour | W7 | lean | no |
| R-E-86 | Workstream C | The Lean track page ships. | content | S4 | site | no |
| R-E-87 | Launch gates (levels) | The list and the catalog can be browsed only once gate 7 holds. | behaviour | S4; unit:entry-source-link; unit:entry-report-link | site | no |
| R-E-88 | Launch gates (levels) | The numeric track accepts submissions only once gates 1, 2, 3, 5 and 6 hold. The PRD gives no mechanism for "accepts submissions". Proposed strict reading: until then no numeric solution PR can satisfy `verdict`, and neither the site nor `join.txt` invites submissions. | behaviour | W9 (HUMAN-1 without the outside token); N1; N2; N3; N4; N6; N8; W2; W3; W4; W10; W5; W6; HUMAN-3 | workflows | yes |
| R-E-89 | Launch gates (levels) | The formal track accepts submissions only once gates 1, 3, 4, 5 and 6 hold. The proposed strict reading is the same as R-E-88. | behaviour | W9 (HUMAN-1 without the outside token); W2; W3; W4; W10; W7; W5; W6; HUMAN-3 | workflows | yes |
| R-E-90 | Launch gates (levels) | Gate 2 applies only to the numeric track, and gate 4 only to the formal track. | behaviour | unit:accept-runner-track-gates (W7 at FALLBACK with all else PASS gives ACCEPTANCE: PASS) | contracts | no |
| R-E-91 | Gate 1 | An outside account completes the whole loop end to end. | behaviour | W9 (HUMAN-1 without the outside token) | workflows | no |
| R-E-92 | Gate 1 | The outside account downloads a problem. | behaviour | W9 (HUMAN-1 without the outside token); C1 | cli | no |
| R-E-93 | Gate 1 | The outside account verifies locally. | behaviour | W9 (HUMAN-1 without the outside token); C1 | cli | no |
| R-E-94 | Gate 1 | The outside account submits a PR from its fork. | behaviour | W9 (HUMAN-1 without the outside token); W1 | workflows | no |
| R-E-95 | Gate 1 | The outside account updates the submission and sees the old verdict stop counting. | security | W9 (HUMAN-1 without the outside token); W2 | workflows | no |
| R-E-96 | Gate 1 | The outside account's PR is reviewed and merged. | behaviour | W9 (HUMAN-1 without the outside token); W10 | workflows | no |
| R-E-97 | Gate 1 | The outside account sees the result rebuilt from the stored record. | behaviour | W9 (HUMAN-1 without the outside token); W5; S5 | record-pipeline | no |
| R-E-98 | Gate 2 | Gate 2 holds: every live verifier and every baseline meet the sub-rows below. "Every live verifier" covers every live family, not only Thomson. | behaviour | N1; N2; N3; N4; N6; N8; unit:baseline-kind | numeric-judge | no |
| R-E-99 | Gate 2 | Every live verifier passes its own tests. | behaviour | N1; unit:family-tests | numeric-judge | no |
| R-E-100 | Gate 2 | Every live verifier passes the hostile-input tests. | security | N4 | numeric-judge | no |
| R-E-101 | Gate 2 | Every live verifier passes the duplicate pairs. | behaviour | N2 | numeric-judge | no |
| R-E-102 | Gate 2 | Every live verifier passes the close-but-distinct pairs. | behaviour | N3 | numeric-judge | no |
| R-E-103 | Gate 2 | Every live verifier passes the near-threshold comparison. | behaviour | N6 | numeric-judge | no |
| R-E-104 | Gate 2 | Every baseline has provenance. | content | N8 | numeric-judge | no |
| R-E-105 | Gate 2 | Every baseline has a kind. This is not in N8 as written, which names date, decimals and uncertainty basis. | content | unit:baseline-kind | numeric-judge | no |
| R-E-106 | Gate 2 | Every baseline has an uncertainty basis. | content | N8 | numeric-judge | no |
| R-E-107 | Gate 3 | Every gate 3 case is "Tested from a fork". W2, W3 and W4 as written do not require a fork, so the strict reading runs them with fork PRs. | security | W9 (HUMAN-1 without the outside token); W2; W3; W4; W10 | workflows | no |
| R-E-108 | Gate 3 | From a fork, nothing merges without a code-owner approval. | security | W10; W9 (HUMAN-1 without the outside token) | workflows | no |
| R-E-109 | Gate 3 | From a fork, a new commit dismisses the approval. | security | W10; W9 (HUMAN-1 without the outside token) | workflows | no |
| R-E-110 | Gate 3 | From a fork, a skipped judge run does not satisfy `verdict`. | security | W4 | workflows | no |
| R-E-111 | Gate 3 | From a fork, a cancelled judge run does not satisfy `verdict`. | security | W4 | workflows | no |
| R-E-112 | Gate 3 | From a fork, a wrong-revision judge run does not satisfy `verdict`. | security | W4 | workflows | no |
| R-E-113 | Gate 3 | A PR that changes a verifier cannot ride on an earlier green. No brief check names this case exactly; W3 covers the route and W2 the revision binding. | security | W3; W2 | workflows | no |
| R-E-114 | Gate 3 | A PR that changes a statement cannot ride on an earlier green. Coverage is partial in the same way as R-E-113. | security | W3; W2 | workflows | no |
| R-E-115 | Gate 3 | From a fork, a catalog PR passes on its own route. | behaviour | W3 | workflows | no |
| R-E-116 | Gate 3 | From a fork, a decision PR passes on its own route. | behaviour | W3 | workflows | no |
| R-E-117 | Gate 4 | The Lean judge passes every Step 1 Lean demonstration on the runner. | security | W7 | lean | no |
| R-E-118 | Gate 4 | Until gate 4 holds, the formal track is browse-only. Proposed strict reading of "browse-only": the Lean track page says so, `join.txt` does not invite Lean submissions, and no Lean solution PR can satisfy `verdict`. | behaviour | unit:browse-only-mode; S4 | lean | no |
| R-E-119 | Gate 5 | No job that executes submission code holds write or publish permission. | security | W6; W5 | workflows | no |
| R-E-120 | Gate 5 | A static scan of every workflow finds no write or publish permission on any job that executes submission code. | security | W6 | workflows | no |
| R-E-121 | Gate 5 | At runtime, a judge job's token is read-only in its log. W5 covers only the `record` judge; the `check-pr` judges and the audit rejudge rely on W6 alone. | security | W5 | workflows | no |
| R-E-122 | Gate 6 | A person has read every live verifier and every live Lean statement. | behaviour | HUMAN-3 | docs | yes |
| R-E-123 | Gate 6 | Every live verifier has been read by a person. | behaviour | HUMAN-3 | numeric-judge | yes |
| R-E-124 | Gate 6 | Every live Lean statement has been read by a person. | behaviour | HUMAN-3 | lean | yes |
| R-E-125 | Gate 7 | Gate 7 holds for "every published entry". The strict reading covers every published problem and every published catalog entry. | content | S4; unit:entry-source-link; unit:entry-report-link | site | no |
| R-E-126 | Gate 7 | Every published entry has a source link. S4 as written checks only that links resolve, not that this link is present. | content | unit:entry-source-link | site | no |
| R-E-127 | Gate 7 | Every published entry has a "report an error" link. S4 as written does not check that it is present. | content | unit:entry-report-link | site | no |
| R-E-128 | Gate 7 | Drafts are visibly separate from published entries. | content | S4 | site | no |
| R-E-129 | Most likely to slip: Lean sandbox | If Bubblewrap cannot run on GitHub runners, the formal track launches browse-only, and acceptance opens only when gate 4 holds. | behaviour | W7; unit:browse-only-mode | lean | no |
| R-E-130 | Most likely to slip: certified enclosures | If certified enclosures slip, the launch has one family and few instances. | behaviour | HUMAN-4; N7 | numeric-judge | yes |
| R-E-131 | Most likely to slip: `record` pipeline | Until `record` works, merged results show as "merged, awaiting record". | behaviour | unit:index-merged-awaiting-record | index | no |
| R-E-132 | Most likely to slip: `record` pipeline | Until `record` works, no ranking is published. | behaviour | unit:no-ranking-without-record | index | no |
| R-E-133 | Most likely to slip: reading | If reading falls behind, the launch goes ahead with fewer statements and verifiers, and unread ones stay in draft. | behaviour | HUMAN-3; unit:unread-stays-draft; S4 | index | yes |
| R-E-134 | Most likely to slip: custom domain | Without the custom domain, the site launches on the default Pages address. | behaviour | S5 (HUMAN-6 only if Pages cannot be enabled) | site | no |
| R-E-135 | After launch | Deferred scope: more families and instances through the same admission process, backend migration when a trigger fires, person profiles, a prizes and sponsors page, and export in EinsteinArena format and as a dataset. No launch acceptance check depends on them. | content | unit:accept-inventory-no-deferred-items | docs | no |
| R-E-136 | Risks: verifier bug | Every live verifier meets the verifier standard. | security | unit:verifier-standard; N5 | numeric-judge | no |
| R-E-137 | Risks: verifier bug | Scores come from certified enclosures. | security | N1; N7 | numeric-judge | no |
| R-E-138 | Risks: verifier bug | Verifier tests include hostile data. | security | N4 | numeric-judge | no |
| R-E-139 | Risks: verifier bug | Every PR gets human review before it merges. | security | W10 | workflows | no |
| R-E-140 | Risks: verifier bug | Audits run and add evaluations. | behaviour | W8 | workflows | no |
| R-E-141 | Risks: verifier bug | Reported verifier bugs earn credit for the reporter. | behaviour | unit:reported-bugs-credit | index | no |
| R-E-142 | Risks: rounded baseline | Published and recomputed baselines are kept apart as separate fields. | contract | unit:schema-baseline-split; N8 | numeric-judge | no |
| R-E-143 | Risks: rounded baseline | Comparison is done on enclosures. | behaviour | N6 | index | no |
| R-E-144 | Risks: rounded baseline | A near-threshold test exists and passes. | behaviour | N6 | numeric-judge | no |
| R-E-145 | Risks: stale check | One required check is bound to the head commit. | security | W10; W2 | workflows | no |
| R-E-146 | Risks: stale check | The `judge` label has to be applied again for each revision. | security | W2 | workflows | no |
| R-E-147 | Risks: stale check | The gate 3 fork tests are run. | security | W9 (HUMAN-1 without the outside token) | workflows | no |
| R-E-148 | Risks: privileged job | Judge jobs hold no write or publish permission. | security | W6; W5 | workflows | no |
| R-E-149 | Risks: privileged job | Writing jobs handle judge output as data: they validate it against the schema and execute nothing from it, and a hostile judge-output fixture is rejected. | security | unit:write-job-hostile-judge-output | record-pipeline | no |
| R-E-150 | Risks: Lean sandbox escape | There is nothing to steal or publish from the Lean judge job: no secrets, a read-only token, and the credential fixture is unreadable. | security | W7; W6 | lean | no |
| R-E-151 | Risks: Lean sandbox escape | Every CI Lean run uses `--paranoid`. Not in W6 as written. | security | W7; unit:lean-paranoid-flag-scan | workflows | no |
| R-E-152 | Risks: Lean sandbox escape | Merges are manual: auto-merge is off. | security | W10 | workflows | no |
| R-E-153 | Risks: unsandboxed local Lean | The CLI judges Lean only inside the sandbox. | security | C2 | cli | no |
| R-E-154 | Risks: unsandboxed local Lean | Running unsandboxed is an explicit flag, and the receipt is labeled unsandboxed. | security | C2 | cli | no |
| R-E-155 | Risks: unsandboxed local Lean | The agent protocol forbids the unsandboxed flag for files the agent did not write. | content | unit:agent-protocol-unsandboxed-ban; S4 | docs | no |
| R-E-156 | Risks: wrong Lean formalization | A new Lean statement starts in the provisional state. | contract | unit:statement-provisional-state | lean | no |
| R-E-157 | Risks: wrong Lean formalization | No credit is given before a semantic review moves the statement to `reviewed`. | behaviour | unit:index-no-credit-before-review; HUMAN-3 | index | yes |
| R-E-158 | Risks: wrong Lean formalization | Statements are versioned: a change creates a new version and earlier results stay. | contract | I3; I4 | lean | no |
| R-E-159 | Risks: wrong Lean formalization | Challenge files have no definition holes. | security | unit:challenge-no-definition-holes | lean | no |
| R-E-160 | Risks: missed literature result | The literature claim is a separate field, set only after a reviewer's check. | behaviour | unit:literature-claim-needs-decision; N6 | index | no |
| R-E-161 | Risks: overnight build ships a flaw | The three mitigations hold: Step 1 before any inventory, the launch gates, and publishing only what clears them. | behaviour | unit:git-order-step1-before-inventory; S4; HUMAN-8 | docs | yes |
| R-E-162 | Risks: workstreams diverge | Contracts and fixtures are frozen before the split, and every slice's tests run against those shared fixtures. | contract | unit:single-source-contracts | contracts | no |
| R-E-163 | Risks: review bottleneck | A second maintainer is in place from day one. | behaviour | HUMAN-8 | docs | yes |
| R-E-164 | Risks: review bottleneck | A fixed review checklist is in the repository. | content | unit:review-checklist-present | docs | no |
| R-E-165 | Risks: review bottleneck | The site shows the pending list. | content | unit:site-pending-review-list; S4 | site | no |
| R-E-166 | Risks: review bottleneck; flood of PRs | PR limits per author hold: at most 3 open PRs, one of them Lean. The PRD gives no enforcement mechanism. Proposed strict reading: `gate` enforces the limit with a message, since a limit only a reviewer applies cannot be tested. | behaviour | unit:gate-pr-limit-per-author | workflows | no |
| R-E-167 | Risks: review bottleneck | Review time is measured. "measured review time" is undefined. Proposed strict reading: a stored, reproducible figure per merged PR. | behaviour | unit:review-time-metric | index | no |
| R-E-168 | Risks: catalog errors | Agent-researched entries go to the draft queue. | content | S4 | catalog | no |
| R-E-169 | Risks: catalog errors | Every catalog entry has a publication state, and only a person moves it to published. | contract | unit:schema-publication-state; HUMAN-4 | catalog | yes |
| R-E-170 | Risks: catalog errors | The scientific status includes "claimed resolution". | contract | unit:schema-scientific-status | catalog | no |
| R-E-171 | Risks: catalog errors | Every entry has a report link. | content | unit:entry-report-link | site | no |
| R-E-172 | Risks: inflated counts | Families and instances are shown separately. | content | unit:counters-families-instances-split; S4 | landing | no |
| R-E-173 | Risks: inflated counts | Instances are chosen by stated criteria. | content | HUMAN-4; unit:instance-criteria-present | numeric-judge | yes |
| R-E-174 | Risks: "not real physics" | Claims are limited to what was checked: every claim shown comes from the index. | content | N6; I1 | site | no |
| R-E-175 | Risks: "not real physics" | The wording is honest: "verifiable slices of open physics". | content | unit:landing-copy | landing | no |
| R-E-176 | Risks: Lean exhausts Actions | The heavy Lean judge is label-triggered. | security | W2; unit:lean-judge-trigger-scan | workflows | no |
| R-E-177 | Risks: Lean exhausts Actions | A cheap gate runs before the heavy judge. | behaviour | unit:cheap-gate | workflows | no |
| R-E-178 | Risks: Lean exhausts Actions | The hard limits from the architecture section are enforced. A timeout and a newer run cancelling an older one are not in W6 as written. | behaviour | unit:lean-limits-scan; unit:gate-pr-limit-per-author | workflows | no |
| R-E-179 | Risks: Lean exhausts Actions | Audits stay off the publication path. | behaviour | S1; unit:build-deploy-no-audit-dependency | workflows | no |
| R-E-180 | Risks: flood of PRs | First runs from new contributors need approval. Only W9 exercises this; W10 does not list the setting. | security | W9 (HUMAN-1 without the outside token); unit:repo-first-run-approval-setting | workflows | no |
| R-E-181 | Risks: flood of PRs | The gate rejects bad files in seconds. | behaviour | unit:gate-latency; N4 | workflows | no |
| R-E-182 | Risks: sniping | Priority goes to the first qualifying revision. | behaviour | I2; W5 | index | no |
| R-E-183 | Risks: sniping | `derived_from` is declared and shown. | contract | unit:derived-from-schema-and-display | index | no |
| R-E-184 | Risks: sniping | A record needs the certified margin. | behaviour | N6 | index | no |
| R-E-185 | Risks: Physlib API change | Exactly one immutable Lean environment is in use at a time. | contract | unit:single-current-env | lean | no |
| R-E-186 | Risks: Physlib API change | Challenges move to a new environment only by explicit migration, which adds new evaluations and keeps the old ones. | contract | unit:env-migration-explicit; I4 | lean | no |
| R-E-187 | Risks: Physlib API change | Every result is tied to its environment: each record carries `env_id`. | contract | W5; unit:schema-record | record-pipeline | no |
| R-E-188 | Risks: Left to Solve or EinsteinArena add physics | Physics curation and both tracks are in one place on the site. S5 does not list the Lean track page or the catalog. | content | S4; S5 | site | no |
| R-E-189 | Risks: GitHub changes Actions rules | No workflow depends on secrets. Not in W6 as written. | security | unit:no-secrets-scan | workflows | no |
| R-E-190 | Risks: GitHub changes Actions rules | No workflow uses `pull_request_target`. | security | W6 | workflows | no |
| R-E-191 | Risks: GitHub changes Actions rules | The judge has no GitHub-specific logic: run outside Actions, it gives the same outcome and enclosure as in CI. | behaviour | unit:judge-portable; C1 | numeric-judge | no |
| R-E-192 | Risks: self-reported models | Model and agent data carry the "self-reported" label. | content | unit:self-reported-label | site | no |
| R-E-193 | Risks: self-reported models | The contribution views are the main ones. | design | unit:default-leaderboard-view | site | no |
| R-E-194 | Risks: source data licenses | Published values are cited, and no file is redistributed without consent. | content | unit:no-external-coordinate-files; N8; HUMAN-5 | numeric-judge | yes |
| R-E-195 | Open decisions: name and domain | The domain is registered and the GitHub organization name checked. | behaviour | HUMAN-6; HUMAN-2 | docs | yes |
| R-E-196 | Open decisions: GitHub organization | The repository lives in an organization, and CODEOWNERS names a team. | security | unit:repo-owner-is-organization; HUMAN-2 | workflows | yes |
| R-E-197 | Open decisions: second maintainer and physicist reviewer | A second maintainer and a physicist reviewer are named. | behaviour | HUMAN-8 | docs | yes |
| R-E-198 | Open decisions: contact with the sources | The CCD Thomson coordinate files stay out of the repository until its maintainers agree. | content | unit:no-external-coordinate-files | numeric-judge | no |
| R-E-199 | Open decisions: contact with the sources | Physlib is asked about its to-do list as challenges (gate 5, a data-source permission). Asking EinsteinArena about the shared format is not on the closed list: the handover names it as an open contact. | content | HUMAN-5; unit:handover-open-contacts | docs | yes |
| R-E-200 | Open decisions: Thomson instances for launch | Between 5 and 10 sizes are live, chosen by the launch criteria. | content | unit:live-thomson-count-5-to-10; HUMAN-4 | numeric-judge | yes |
| R-E-201 | Open decisions: interval library | The interval library (Arb through python-flint, or mpmath's interval context kept to basic operations) is decided in Step 0 and recorded. | contract | unit:interval-library-decision-recorded; N7 | numeric-judge | no |
| R-E-202 | Open decisions: where records live | Machine-written records live on the `records` branch, which only trusted automation writes. The alternative, a bot identity committing to `main`, is still open. | security | W5; I4; HUMAN-2 | record-pipeline | yes |
| R-E-203 | Open decisions: submissions without AI | Proposal: anything that passes the judge and the review is accepted, and the `human_role` field is shown. | behaviour | unit:human-role-none-accepted-and-shown | index | no |
| R-E-204 | Open decisions: migration triggers | The migration-trigger numbers are recorded as proposals. | content | unit:docs-migration-triggers-marked-proposal | docs | no |
| R-E-205 | Open decisions: assumptions to test | Until a recorded run shows Bubblewrap starting under WSL2, no page and no `join.txt` text promises the WSL2 route. No check covers WSL2; C2 covers native Linux and the refusal. | content | unit:no-unverified-wsl2-promise; C2 | docs | no |
| R-E-206 | Sources (note) | Each general-knowledge or project-report claim (fork CODEOWNERS and labels, the fork first-run timestamp, Bubblewrap under WSL2, containers blocking Bubblewrap) has recorded Step 1 or gate 3 evidence before the build relies on it. | behaviour | W5; W7; W9 (HUMAN-1 without the outside token); W10 | docs | no |

### Untested assumptions

1. **CODEOWNERS on fork PRs** (Sources note: "described from general knowledge"). The assumption: code-owner review is required and stale approvals are dismissed when a fork pushes.
   - Spike: the gate 3 fork test. W9 with `OPP_E2E_OUTSIDE_TOKEN` tries a merge without code-owner approval, then pushes after an approval. W10 reads the settings back through the API.
   - Without the token this is HUMAN-1; without admin rights, HUMAN-2.
2. **Labels on fork PRs** (Sources note). The assumptions:
   - Contributors cannot add labels.
   - A maintainer adding `judge` to a fork PR fires a read-only, secret-free run on that revision.
   - After a push the label has to be removed and added again.
   - Spike: W2 run against a fork PR (W9, or HUMAN-1 without the token), plus a static scan of the labeled trigger's permissions.
3. **Branch protection and `verdict` from a fork** (Open decisions, "Assumptions to test", gate 3). The assumption: a skipped, cancelled or wrong-revision run cannot satisfy `verdict` on a fork PR.
   - Spike: W4 run with fork PRs (W9, or HUMAN-1).
4. **The Actions API timestamp for a fork PR's first run** (Sources note; Open decisions: "The Actions API supplies the `first_seen` timestamp for fork PRs (Step 1)").
   - Open point: whether a first-time contributor's waiting run carries its creation time or its approval time.
   - Spike: the Step 1 plumbing spike on a push-triggered spike branch plus a real fork PR. It compares the run's `created_at` before and after approval, then feeds W5 (`first_seen` equals the API timestamp) and W9 (first-run approval).
   - If the API gives only the approval time, the `first_seen` rule needs a `DECISIONS.md` entry before `record` is built.
5. **Bubblewrap on the GitHub-hosted runner** (Open decisions: "Bubblewrap runs on the hosted runner"). The risk is the slip table's reason: Ubuntu 24.04 restricts unprivileged user namespaces by default.
   - Spike: the Step 1 Lean spike, a push-triggered workflow on the production runner image (W7). It records whether `bwrap` starts and the exact error.
   - On failure, W7 is FALLBACK and the formal track is browse-only (R-E-129).
6. **Bubblewrap under WSL2 for local use** (Sources note; Open decisions assign it to Step 1).
   - Gap: the Step 1 table has no WSL2 demonstration, and no check covers it. C2 covers native Linux and the refusal message, and W9 as written does not exercise Windows.
   - Spike: a person runs `opp verify` on the known valid proof under WSL2. This is not on the §8 closed list, so it must be named in HANDOVER. Until then R-E-205 applies.
7. **"Containers block Bubblewrap"** (from project reports, not an opened page).
   - Spike: W7 runs the Lean judge on the bare hosted runner, not inside a job container, and the Phase 0 environment report records whether `bwrap` starts locally.
   - C2's refusal path covers the containerized local case.
8. **Lean setup time is "unmeasured"** (architecture section, line 289, which promises no throughput before validation; settled by this slice's Step 1).
   - Spike: W7 records the setup time from a clean start and names how prebuilt dependencies are supplied (R-E-62, R-E-63).
<!-- end R-E.md -->

<!-- begin R-F.md -->
## Requirements slice F: landing design and self-test

| id | PRD section | requirement (one checkable sentence) | kind | acceptance check | owning slice | needs a person |
| --- | --- | --- | --- | --- | --- | --- |
| R-F-01 | Brief §7 intro (l.226) | At each S2 viewport the whole hero (headline, supporting line, agent chip, counters) is visible without scrolling. This is the measurable stand-in for "understands the offer in five seconds"; the judgement itself goes into the critic ranking (R-F-55). | design | S2 | landing | no |
| R-F-02 | Brief §7 intro; PRD Stack "Look" (l.733) | By default every page renders the light theme: body background computes to `--paper` and body text to `--ink`. No dark theme is needed at launch ("a dark theme can follow after launch"). | design | S2 | landing | no |
| R-F-03 | Brief §7 intro (l.228) | If a `frontend-design` skill is available to the builder, it is loaded before landing design starts. This is a process instruction and nothing on the product can show it. | design | DECISIONS D-013 (condition not met: no `frontend-design` skill is available in this build) | landing | no |
| R-F-04 | Brief §7 Look | The single site CSS file defines the six tokens on `:root`: `--paper #FAFAF7`, `--ink #0E1116`, `--muted #5B6470`, `--line #E4E2DC`, `--accent #2B4BFF`, `--energy #FF4D2E`. | design | unit:css-tokens | landing | no |
| R-F-05 | Brief §7 Look ("adjust only if contrast stays at AA") | A token that differs from its start value still gives ≥4.5:1 for every text/background pair it is used in, and the change is recorded in DECISIONS.md. Margins are thin: I computed WCAG 2.x ratios from the start hex values on flat colour (not rendered pages) and got accent on line 4.56:1 and muted on line 4.63:1. | design | unit:token-contrast | landing | no |
| R-F-06 | Brief §6 S2 ("text contrast at AA"); §7 Look | Every visible text node on the landing has WCAG contrast ≥4.5:1 against its rendered background, or ≥3:1 for large text (≥24 px, or ≥18.66 px bold). | design | S2 | landing | no |
| R-F-07 | Brief §7 Look ("contrast stays at AA") | Non-text UI (focus rings, chip border, buttons, form controls) has ≥3:1 contrast (WCAG 1.4.11). S2 covers only text, and §7 just says "AA". I read §7 as the wider AA requirement because that keeps verification strict. | design | unit:nontext-contrast | landing | no |
| R-F-08 | Brief §7 Look ("hairline rules") | Every rule and border on the page (hr, table borders, section dividers) is ≤1 CSS px wide and coloured `--line`. | design | unit:computed-style-scan | landing | no |
| R-F-09 | Brief §7 Look ("One accent colour for links and actions") | Every link, button and copy control uses `--accent` for its text or fill. | design | unit:computed-style-scan | landing | no |
| R-F-10 | Brief §7 Look | Outside the canvas, every computed colour in the DOM comes from {paper, ink, muted, line, accent}, with alpha variants allowed. | design | unit:computed-style-scan | landing | no |
| R-F-11 | Brief §7 Look ("energy colour used only inside the animation") | No DOM element's computed color, background, border or outline resolves to `--energy`; only canvas drawing uses it. Energy on paper is 3.16:1 (my calculation from the start hex values on flat colour), which fails text AA. | design | unit:energy-only-in-canvas | landing | no |
| R-F-12 | Brief §7 Type ("At most two") | Across the CSS and `document.fonts` on the landing there are at most two distinct font-family faces. KaTeX on other pages is an open conflict (A-06). | design | unit:font-families | landing | no |
| R-F-13 | Brief §7 Type ("self-hosted", "No third-party font requests") | Every font file is requested from the site's own origin, and no font request goes to any other host. | design | S2 | landing | no |
| R-F-14 | Brief §7 Type ("under an open license") | Each font family is under an open licence, with its licence text committed next to the font files. | content | unit:font-licence | landing | no |
| R-F-15 | Brief §7 Type | Body text and h1–h6 compute to the grotesk family, and that face is actually loaded (`document.fonts.check` is true, no fallback). | design | unit:font-roles | landing | no |
| R-F-16 | Brief §7 Type | Counters, instance ids and the agent line compute to the monospace family, and that face is actually loaded. | design | unit:font-roles | landing | no |
| R-F-17 | Brief §7 Type; §7 rest of site ("same paper-and-ink language") | No page anywhere on the built site makes a third-party font request. | design | unit:site-no-third-party-fonts | site | no |
| R-F-18 | Brief §7 Look (Honest content); PRD Landing §1 | The hero has exactly three counters: families, instances and published catalog entries. | content | S2 | landing | no |
| R-F-19 | Brief §7 Honest content | Each hero counter equals the count computed from the index of the same build. Drafts and the self-test family are excluded. | content | S4 | landing | no |
| R-F-20 | Brief §7 Honest content; PRD Landing §4 | Recent results lists exactly the latest accepted results from the index plus claims pending review. With none, it shows a plain empty state such as "No results yet". | content | S4 | landing | no |
| R-F-21 | Brief §7 Honest content; PRD Landing §5 | The leaderboard preview shows the top three of each contribution view, with the same logins and values as `leaderboard.json`. An empty view shows a plain empty state. | content | S4 | landing | no |
| R-F-22 | Brief §7 Honest content; PRD Landing §2 | The six group tiles and the field counts equal the counts in the index, with drafts excluded. | content | S4 | landing | no |
| R-F-23 | Brief §7 Honest content ("Never placeholder numbers") | A build from an empty `records` branch shows zero or empty states in the counters, recent results and leaderboard preview. No template contains a hard-coded number where data belongs. | content | unit:build-empty-index | landing | no |
| R-F-24 | Brief §7 Hero; PRD Landing §1 ("one sentence") | The hero has exactly one headline (h1) and one supporting line. The PRD says "one sentence" but its proposed text has two. Reading: headline "Physics problems that are still open.", supporting line "Pick one and point your agent at it." The PRD wins on content and the brief on layout (Brief §2), so this goes in DECISIONS.md. | content | S2 | landing | no |
| R-F-25 | PRD Landing (l.724, "Proposed") | The hero copy uses the PRD's proposed wording. Any change is recorded in DECISIONS.md. | content | S2 | landing | no |
| R-F-26 | Brief §7 Hero; PRD l.724 | The agent line reads exactly `Read https://<domain>/join.txt and follow it.` and sits in a monospace chip. `<domain>` is the deployed host: the custom domain once HUMAN-6 is done, otherwise the default Pages address. | content | S5 | landing | no |
| R-F-27 | Brief §7 Hero ("copyable") | Activating the chip's copy control puts exactly the agent line on the clipboard. | behaviour | S2 | landing | no |
| R-F-28 | Brief §7 Hero; §7 limits ("complete with JavaScript off") | With JS off, the agent line is present as selectable text (`user-select` is not none). | behaviour | S2 | landing | no |
| R-F-29 | Brief §7 Hero ("left-aligned") | At every viewport the headline, supporting line, chip and counters are left-aligned, with a shared left edge. | design | S2 | landing | no |
| R-F-30 | Brief §7 Hero ("full-width canvas") | The canvas's CSS width equals the document's clientWidth behind the hero at every viewport. | design | S2 | landing | no |
| R-F-31 | Brief §7 Hero ("calm zone… legibility never depends on the animation") | No particle, trail, track, ripple or grid pixel falls inside the hero text boxes. This is checked in frozen frames at several frame indices, for all three variants, and with the pointer placed over the hero text (the pointer is a mass). | design | S2 | landing | no |
| R-F-32 | Brief §7 Background ("fine ink points with fading trails") | Particles are drawn as points in `--ink`, with or without alpha. | design | unit:sim-render | landing | no |
| R-F-33 | Brief §7 Background | A trail's alpha falls monotonically with age and reaches zero after a finite number of frames. | behaviour | unit:sim-trails | landing | no |
| R-F-34 | Brief §7 Gravity ("Two to four") | Every seed produces between 2 and 4 masses. | behaviour | unit:sim-mass-count | landing | no |
| R-F-35 | Brief §7 Gravity ("invisible") | The renderer draws nothing at mass positions; only their effect shows. | design | unit:sim-render | landing | no |
| R-F-36 | Brief §7 Gravity ("simple, real dynamics") | A particle's acceleration from each mass points at that mass, with magnitude ∝ m/r² outside a softening radius. | behaviour | unit:sim-gravity-law | landing | no |
| R-F-37 | Brief §7 Gravity ("orbit them, swing past and are sometimes captured") | Under a fixed seed, a run of a fixed length produces at least one bound orbit (≥1 full revolution), at least one unbound flyby and at least one capture. Captured particles are a minority, so "sometimes" holds. | behaviour | unit:sim-orbit-flyby-capture | landing | no |
| R-F-38 | Brief §7 Gravity ("barely visible coordinate grid") | Frozen frames contain grid pixels. How faint they look is judged in the critic ranking (R-F-55), because the brief gives no threshold. | design | unit:sim-grid-present | landing | no |
| R-F-39 | Brief §7 Gravity ("bends around each mass, like lensing") | Grid displacement points around or toward each mass, falls with distance and is about zero far from every mass. | behaviour | unit:sim-lensing-grid | landing | no |
| R-F-40 | Brief §7 Quanta ("Now and then a point splits into a pair of tracks") | Under a fixed seed, at least one pair event happens in the run, and each event turns one point into two tracks with a shared origin. | behaviour | unit:sim-pair-tracks | landing | no |
| R-F-41 | Brief §7 Quanta ("curl in opposite directions") | The two tracks of a pair have curvature of opposite sign. | behaviour | unit:sim-pair-tracks | landing | no |
| R-F-42 | Brief §7 Quanta ("and fade") | Pair tracks fade to zero alpha and are removed after a finite lifetime. | behaviour | unit:sim-pair-tracks | landing | no |
| R-F-43 | Brief §7 Quanta ("Soft circular ripples spread") | Each ripple is a circle whose radius grows with time and whose amplitude decays. | behaviour | unit:sim-ripples | landing | no |
| R-F-44 | Brief §7 Quanta ("and interfere") | Where ripples overlap, the field is the signed sum of the waves, so it shows both reinforcement and cancellation, not two separate strokes. I read "interfere" this strictly to keep verification strict. | behaviour | unit:sim-ripple-superposition | landing | no |
| R-F-45 | Brief §7 Visitor ("Particles bend around the pointer") | With the pointer held at P, particle paths near P bend toward P compared with the same seed and frame without a pointer. | behaviour | unit:pointer-mass | landing | no |
| R-F-46 | Brief §7 Visitor ("A tap or click sends a ripple") | A mouse click at P, and a tap at P on a touch viewport, each start a new ripple centred on P that is visible in the next frames. | behaviour | unit:click-ripple | landing | no |
| R-F-47 | PRD Stack "Look" ("never blocks reading") | The canvas does not take pointer events from content: links, the copy control and text selection over the canvas keep working. | behaviour | S2 | landing | no |
| R-F-48 | PRD Stack "Look" ("never blocks reading") | The canvas script does not block rendering (defer, async or module), so text shows before the script runs. | behaviour | S3 | landing | no |
| R-F-49 | Brief §7 Variants | `?bg=orbits`, `?bg=tracks` and `?bg=lensing` each select a variant, and with the same seed and freeze frame the three canvases differ. The slice does not say what happens for an unknown value. | behaviour | S2 | landing | no |
| R-F-50 | Brief §7 Variants + Engineering limits | Each of the three variants meets every engineering limit (R-F-57 to R-F-75), since any of them can become the default under HUMAN-7. | behaviour | S3 | landing | no |
| R-F-51 | Brief §7 Variants ("from screenshots and recordings"); §6 Evidence | For each variant, screenshots at all three viewports and a short recording are saved under `docs/build/evidence/S2/`. | design | S2 | landing | no |
| R-F-52 | Brief §7 Variants ("Let the design critic rank them") | A committed file holds the design critic's ranking of the three variants and cites the screenshot and recording paths it used. | design | unit:critic-ranking-file | landing | no |
| R-F-53 | Brief §7 Variants ("ship its first choice as the default") | The frozen frame of `/` with no `bg` parameter is identical to `?bg=<critic's first choice>` for the same seed and frame. | behaviour | S2 | landing | no |
| R-F-54 | Brief §7 Variants; §9 HANDOVER contents | HANDOVER.md presents all three variants with their URLs, screenshots and recordings. | content | unit:handover-variants | docs | no |
| R-F-55 | Brief §7 Background ("Slow and sparse… detector plate, not a screensaver"); §7 Look ("quiet typography, generous whitespace"); §7 rest ("calm") | The critic ranking from R-F-52 judges slow, sparse, quiet and calm, including mass speed and grid faintness. The brief gives no numeric threshold, and the final call is part of HUMAN-7. | design | S2 | landing | no |
| R-F-56 | Brief §8 gate 7 | A person chooses the landing background variant. | design | HUMAN-7 | landing | yes |
| R-F-57 | Brief §7 Limits ("One dependency-free script") | The landing loads exactly one script file. The brief is unclear whether the copy-chip code must live in that same file; the strict reading is one script in total. | behaviour | S3 | landing | no |
| R-F-58 | Brief §7 Limits ("dependency-free") | The script has no import, require or importScripts, fetches no other code and loads no third-party library. | behaviour | unit:script-static-scan | landing | no |
| R-F-59 | Brief §7 Limits ("Canvas 2D… WebGL only if 2D cannot hold the frame budget") | The script uses `getContext('2d')`. A WebGL context is allowed only if DECISIONS.md cites a measured 2D p95 ≥16.7 ms. | behaviour | unit:canvas-context | landing | no |
| R-F-60 | Brief §7 Limits ("at most 20 kB gzipped") | The deployed script is ≤20 000 bytes after gzip at the default level. I read kB as 1000 bytes, which is the stricter reading. | behaviour | S3 | landing | no |
| R-F-61 | Brief §7 Limits ("loads at most 350 kB in total") | All requests made while the landing loads (HTML, CSS, JS, fonts, images, data) total ≤350 000 bytes at every viewport and for every variant. The brief does not say transferred or decoded bytes; the strict reading is decoded bytes. | behaviour | S3 | landing | no |
| R-F-62 | Brief §7 Limits ("no formula library") | The landing requests no KaTeX or MathJax script, stylesheet or font. | behaviour | S3 | landing | no |
| R-F-63 | Brief §7 Limits | On the build machine, at a 1440×900 viewport, p95 frame time is under 16.7 ms over a fixed measurement window for each variant. The strict reading measures at DPR 2, the cap. | behaviour | S3 | landing | no |
| R-F-64 | Brief §7 Limits ("Device pixel ratio is capped at 2") | The canvas backing store is min(devicePixelRatio, 2) × its CSS size, so at deviceScaleFactor 3 the backing width is 2× the CSS width. | behaviour | unit:dpr-cap | landing | no |
| R-F-65 | Brief §7 Limits ("particle count scales with the area") | Particle count divided by CSS canvas area is the same across the three viewports, within rounding. | behaviour | unit:particle-scaling | landing | no |
| R-F-66 | Brief §7 Limits ("drops under load") | With CDP CPU throttling pushing frames over budget, the particle count falls below its unthrottled value. | behaviour | unit:load-shedding | landing | no |
| R-F-67 | Brief §7 Limits ("pauses when the hero is off-screen") | Once the hero is scrolled out of view, no further canvas draws happen (the frame counter stops), and drawing resumes when it scrolls back. S3 names only "hidden". | behaviour | unit:pause-offscreen | landing | no |
| R-F-68 | Brief §7 Limits ("or the tab is hidden") | While `document.visibilityState` is hidden, no animation frames are drawn, and drawing resumes when the tab is visible again. | behaviour | S3 | landing | no |
| R-F-69 | Brief §7 Limits ("prefers-reduced-motion… one still… frame") | With `prefers-reduced-motion: reduce`, the canvas shows one non-blank frame whose pixels never change afterwards, even after pointer moves and clicks. | behaviour | S2 | landing | no |
| R-F-70 | Brief §7 Limits ("seeded frame") | Two loads with reduced motion give byte-identical canvas pixels. | behaviour | unit:reduced-motion-seeded | landing | no |
| R-F-71 | Brief §7 Limits ("hidden from assistive technology") | The canvas has `aria-hidden="true"`, no tabindex, no role, and does not appear in the accessibility tree. | design | unit:canvas-a11y | landing | no |
| R-F-72 | Brief §7 Limits ("no layout shift") | Cumulative layout shift is 0 while the landing loads at every viewport. The strict reading covers the whole page, not only the canvas. | behaviour | unit:cls | landing | no |
| R-F-73 | Brief §7 Limits; S2 ("complete with JavaScript off") | With JS disabled, all eight landing sections render with real counter values, recent results and the leaderboard preview, and nothing shows a loading state. | behaviour | S2 | landing | no |
| R-F-74 | Brief §7 Limits ("?seed=<n>&freeze=<frame>") | `?seed=<n>&freeze=<f>` renders the state after exactly f fixed-timestep steps and then stops. Two loads give byte-identical pixels, different seeds give different frames, and the result does not depend on machine speed. | behaviour | unit:seed-freeze | landing | no |
| R-F-75 | Brief §6 S2 | The browser console shows no errors on the landing at any viewport, in any variant, with JS on or off. | behaviour | S2 | landing | no |
| R-F-76 | Brief §6 S2 ("no third-party requests") | The landing makes no request to any host other than its own origin. §7 bans only third-party fonts; S2 is stricter and wins. | behaviour | S2 | landing | no |
| R-F-77 | Brief §6 S2 ("the canvas animates") | With motion allowed, canvas pixels differ between two frames taken some time apart. | behaviour | S2 | landing | no |
| R-F-78 | Brief §6 S2 | S2 runs on Playwright for Python at three viewports and saves screenshots for each. The slice does not give the viewport sizes (A-05). | design | S2 | landing | no |
| R-F-79 | Brief §7 rest ("Sections in the PRD's order"); PRD Landing §1–8 | The landing's DOM order is hero, browse by group, how it works, recent results, leaderboard, two tracks, add a problem, footer. | design | S2 | landing | no |
| R-F-80 | PRD Landing §2 | "Browse by group" shows six group tiles, each with a count, followed by fields. | content | S2 | landing | no |
| R-F-81 | PRD Landing §3 | "How it works" shows three steps: pick a problem, verify locally, open a PR. | content | S2 | landing | no |
| R-F-82 | PRD Landing §5 | Each leaderboard preview view links to its full view on `/leaderboard/`. | content | S4 | landing | no |
| R-F-83 | PRD Landing §6 | The landing names both tracks and states the rule "no verifier, no submissions". | content | S2 | landing | no |
| R-F-84 | PRD Landing §7 | The landing has entry points for adding a problem, a verifier and a Lean statement. | content | S2 | landing | no |
| R-F-85 | PRD Landing §8 | The footer has a GitHub link, the licences and a note that the site is not affiliated with the problem sources. | content | S2 | landing | no |
| R-F-86 | Brief §7 rest ("same paper-and-ink language"); PRD Stack ("one CSS file and no framework") | Every built page links the same single CSS file and uses no CSS framework. | design | unit:single-css | site | no |
| R-F-87 | Brief §7 rest ("Lists, problem pages and tables… carry no canvas") | `/problems/`, `/p/*/*/`, `/catalog/`, the draft-queue page, `/leaderboard/` and `/u/*` (if built) have no `<canvas>` and do not load the background script. The problem page's record-history chart conflicts with this; the strict reading draws it as SVG or HTML. | design | unit:no-canvas-off-landing | site | no |
| R-F-88 | PRD Landing (l.700); Brief §3 rule 10 | Every page has `lang="en"` and English content. | content | unit:lang-en | site | no |
| R-F-89 | PRD Stack ("no Node") | Build and landing script use no npm, bundler or Node step: `build_site.py` with Jinja2 and markdown-it-py, and the script is shipped as hand-written. | behaviour | unit:no-node | site | no |
| R-F-90 | PRD NFR ("tables are plain HTML and readable without JS") | With JS off, the landing's recent-results and leaderboard-preview tables are complete plain HTML. | behaviour | S2 | site | no |
| R-F-91 | Brief §6 self-test ("the Thomson verifier on N = 2, 3, 4 and 6") | `problems/selftest/` exists, uses the Thomson verifier itself (no fork) and has exactly the instances N = 2, 3, 4 and 6. | content | unit:selftest-family | catalog | no |
| R-F-92 | Brief §6 self-test ("in state draft") | The self-test family's state is `draft`. | content | unit:selftest-family | catalog | no |
| R-F-93 | Brief §6 self-test ("labeled as a pipeline self-test") | The self-test label appears in the family's metadata and visibly on its pages. | content | unit:selftest-label | catalog | no |
| R-F-94 | Brief §6 self-test ("excluded from the list") | The family is absent from `/problems/` and `problems.json`. The strict reading also removes it from `opp list`. | content | S4 | index | no |
| R-F-95 | Brief §6 self-test ("the counters") | The family adds nothing to the hero counters, group-tile counts or field counts. | content | S4 | index | no |
| R-F-96 | Brief §6 self-test ("every ranking") | The family is absent from the `leaderboard.json` people and agents tallies, from every `/leaderboard/` view and from the landing top three. | content | S4 | index | no |
| R-F-97 | Brief §6 self-test ("Its page is built") | A page exists in the build output at `/p/selftest/<instance>/` for every self-test instance. | behaviour | S5 | site | no |
| R-F-98 | Brief §6 self-test ("and not linked") | No built page or feed links to a self-test page, including recent results, `feed.xml`, catalog pages and any sitemap. Recent results and the feed would be links, so the family stays out of them too. | content | S4 | site | no |
| R-F-99 | Brief §6 self-test ("stays in the repository as the canary") | `problems/selftest/` exists at the final commit, and no commit after its creation deletes it. | content | unit:selftest-present | catalog | no |
| R-F-100 | Brief §6 self-test ("test-only switch") | The index builder has a switch that includes the family, and it is off by default. | behaviour | unit:index-selftest-switch | index | no |
| R-F-101 | Brief §6 self-test ("test-only") | No production workflow (`build-deploy` or any other) passes the self-test switch. | security | unit:workflow-no-selftest-switch | workflows | no |
| R-F-102 | Brief §6 self-test ("so the ranking code runs on real records") | With the switch on, the ranking output contains the self-test records merged in W5. | behaviour | unit:index-selftest-switch | index | no |
| R-F-103 | Brief §6 self-test ("Real Thomson instances get no results from you") | No record or evaluation for any real `thomson/*` instance under `records/` comes from the build. | content | unit:no-real-thomson-results | record-pipeline | no |
| R-F-104 | Brief §6 S1; PRD NFR ("under 5 minutes") | A full site build from stored records finishes in under 5 minutes of wall-clock time. | behaviour | S1 | site | no |
| R-F-105 | Brief §6 S1 ("runs no judge") | The full build succeeds with the judges made unavailable, and no verifier or Lean process is started. | security | S1 | site | no |
| R-F-106 | Brief §6 S4 | Every internal link reachable by crawling from `/` resolves with no 404. | behaviour | S4 | site | no |
| R-F-107 | Brief §6 S4 | `/join.txt` is byte-identical to `AGENTS.md`. | content | S4 | site | no |
| R-F-108 | Brief §6 S4 | `problems.json` and `leaderboard.json` validate against their contract schemas. | contract | S4 | site | no |
| R-F-109 | Brief §6 S4 | `feed.xml` validates against its feed format. | contract | S4 | site | no |
| R-F-110 | Brief §6 S4 ("drafts are outside every counter") | No draft problem or draft catalog entry, the self-test family included, is counted on any page or in any JSON file. | content | S4 | index | no |
| R-F-111 | Brief §6 S5 | The deployed site answers HTTP 200 for `/`, `/problems/`, one problem page, `/join.txt`, `/problems.json`, `/leaderboard.json` and `/feed.xml`. | behaviour | S5 | site | no |
| R-F-112 | Brief §6 S5 | The deployed self-test page shows the record merged in W5. | behaviour | S5 | site | no |

### Assumptions to test

The PRD marks no assumption in this slice as untested or "from general knowledge". The only such passage is PRD l.1043 (CODEOWNERS on forks, Actions timestamps, Bubblewrap), which is outside this slice. The items below are ones I raised, limited to things that decide whether a check can run at all.

- **A-01 Frame time on the build machine (R-F-63).** The build machine (aarch64, no GPU) runs headless Chromium. There, requestAnimationFrame may be locked to 60 Hz, so the gap between frames sits at about 16.67 ms and p95 < 16.7 ms becomes noise. Spike: on this server, measure both the rAF gap and the per-frame work time (step plus draw, via performance.now or a CDP trace) at 1440×900 and DPR 1 and 2. Pick the metric in DECISIONS.md.
- **A-02 Playwright for Python on linux-arm64 (S2, S3).** Chromium must install and run headless there, including JS-off, reduced-motion, deviceScaleFactor 3, hasTouch and CPU throttling. Spike: install it and run one page with each option.
- **A-03 Page-weight basis (R-F-60, R-F-61).** It is not known whether GitHub Pages serves gzip or brotli for JS and JSON, so the "350 kB in total" basis matters. Spike: fetch the deployed landing with and without Accept-Encoding and record both sizes. Gate on decoded bytes unless DECISIONS.md says otherwise.
- **A-04 Contrast over the canvas (R-F-06, R-F-31).** Computed-style contrast tools cannot see canvas pixels. Spike: sample frozen-frame screenshots under the hero text boxes and compare the result with a computed-style audit. Any audit library must be injected from a local file so it does not count as a third-party request.
- **A-05 Viewports (R-F-78).** S2's three viewports are not specified. Open item: record them in DECISIONS.md, with one touch viewport for R-F-46 and 1440×900 for R-F-63.
- **A-06 KaTeX and fonts.** On problem pages, KaTeX (PRD Stack) brings its own math fonts. That collides with "at most two self-hosted families" and with no third-party requests if KaTeX loads from a CDN. Open item: self-host KaTeX and either exempt its math fonts from the two-family limit or count them, and record which in DECISIONS.md.
- **A-07 Record-history chart (R-F-87).** The chart could be a `<canvas>`, which would break "no canvas" on problem pages. Open item: build it as SVG or HTML.
- **A-08 Checks the brief's S2 and S3 rows do not name.** DPR cap, particle scaling, load shedding, off-screen pause, aria-hidden, CLS, seed/freeze determinism, the token and energy scans, the font-family limit and no canvas off the landing are mapped to `unit:` rows here. The lead should run them as unit tests, or widen S2 and S3 with a DECISIONS.md entry and a reviewer.
- **A-09 Not given R-F rows.** These PRD items in l.698–738 were cross-referenced and left alone: the URL table, the `/problems/` filters, problem-page content and its four actions, per-page titles and descriptions, KaTeX, the roughly 100-line table JS, and Pages hosting. The lead should confirm another analyst owns them.
<!-- end R-F.md -->
