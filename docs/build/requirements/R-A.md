# Requirements slice A: summary, list, claims, verification model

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

## Untested assumptions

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
