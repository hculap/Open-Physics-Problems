# Requirements slice E: plan, Step 0/1, launch gates, risks, open decisions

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
| R-E-67 | Workstream A | The repository has CODEOWNERS covering every path, and code-owner review is enforced. | security | W10 (HUMAN-2 without admin); HUMAN-2 | workflows | yes |
| R-E-68 | Workstream A | Branch protection is applied and can be read back through the API. | security | W10 (HUMAN-2 without admin) | workflows | no |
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
| R-E-108 | Gate 3 | From a fork, nothing merges without a code-owner approval. | security | W10 (HUMAN-2 without admin); W9 (HUMAN-1 without the outside token) | workflows | no |
| R-E-109 | Gate 3 | From a fork, a new commit dismisses the approval. | security | W10 (HUMAN-2 without admin); W9 (HUMAN-1 without the outside token) | workflows | no |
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
| R-E-139 | Risks: verifier bug | Every PR gets human review before it merges. | security | W10 (HUMAN-2 without admin) | workflows | no |
| R-E-140 | Risks: verifier bug | Audits run and add evaluations. | behaviour | W8 | workflows | no |
| R-E-141 | Risks: verifier bug | Reported verifier bugs earn credit for the reporter. | behaviour | unit:reported-bugs-credit | index | no |
| R-E-142 | Risks: rounded baseline | Published and recomputed baselines are kept apart as separate fields. | contract | unit:schema-baseline-split; N8 | numeric-judge | no |
| R-E-143 | Risks: rounded baseline | Comparison is done on enclosures. | behaviour | N6 | index | no |
| R-E-144 | Risks: rounded baseline | A near-threshold test exists and passes. | behaviour | N6 | numeric-judge | no |
| R-E-145 | Risks: stale check | One required check is bound to the head commit. | security | W10 (HUMAN-2 without admin); W2 | workflows | no |
| R-E-146 | Risks: stale check | The `judge` label has to be applied again for each revision. | security | W2 | workflows | no |
| R-E-147 | Risks: stale check | The gate 3 fork tests are run. | security | W9 (HUMAN-1 without the outside token) | workflows | no |
| R-E-148 | Risks: privileged job | Judge jobs hold no write or publish permission. | security | W6; W5 | workflows | no |
| R-E-149 | Risks: privileged job | Writing jobs handle judge output as data: they validate it against the schema and execute nothing from it, and a hostile judge-output fixture is rejected. | security | unit:write-job-hostile-judge-output | record-pipeline | no |
| R-E-150 | Risks: Lean sandbox escape | There is nothing to steal or publish from the Lean judge job: no secrets, a read-only token, and the credential fixture is unreadable. | security | W7; W6 | lean | no |
| R-E-151 | Risks: Lean sandbox escape | Every CI Lean run uses `--paranoid`. Not in W6 as written. | security | W7; unit:lean-paranoid-flag-scan | workflows | no |
| R-E-152 | Risks: Lean sandbox escape | Merges are manual: auto-merge is off. | security | W10 (HUMAN-2 without admin) | workflows | no |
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
| R-E-180 | Risks: flood of PRs | First runs from new contributors need approval. Only W9 exercises this; W10 does not list the setting. | security | W9 (HUMAN-1 without the outside token); unit:repo-first-run-approval-setting (HUMAN-2 without admin) | workflows | no |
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
| R-E-202 | Open decisions: where records live | Machine-written records live on the `records` branch, which only trusted automation writes. The alternative, a bot identity committing to `main`, is still open. | security | W5; I4; unit:records-branch-write-restriction (HUMAN-2 without admin) | record-pipeline | no |
| R-E-203 | Open decisions: submissions without AI | Proposal: anything that passes the judge and the review is accepted, and the `human_role` field is shown. | behaviour | unit:human-role-none-accepted-and-shown | index | no |
| R-E-204 | Open decisions: migration triggers | The migration-trigger numbers are recorded as proposals. | content | unit:docs-migration-triggers-marked-proposal | docs | no |
| R-E-205 | Open decisions: assumptions to test | Until a recorded run shows Bubblewrap starting under WSL2, no page and no `join.txt` text promises the WSL2 route. No check covers WSL2; C2 covers native Linux and the refusal. | content | unit:no-unverified-wsl2-promise; C2 | docs | no |
| R-E-206 | Sources (note) | Each general-knowledge or project-report claim (fork CODEOWNERS and labels, the fork first-run timestamp, Bubblewrap under WSL2, containers blocking Bubblewrap) has recorded Step 1 or gate 3 evidence before the build relies on it. | behaviour | W5; W7; W9 (HUMAN-1 without the outside token); W10 (HUMAN-2 without admin) | docs | no |

## Untested assumptions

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
