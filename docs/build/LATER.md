# Later

Ideas and work outside the PRD's launch scope, and items deferred from this run. Nothing here is built during this run. Each line names where it was deferred.

## Deferred from the build (2026-11-30)
- **Lean error text in the judge reason.** A wrong proof's reason is only `error: Child exited with 1` (D-046(2)).
- **A prefetch scoped to the targeted families** in the formal-env and lean-judge jobs (D-046(3)).
- **An upstream-reachability check** for each changed revision in `formal-env-approvals`. Until it exists, no formal-env PR is merged before a `lean` reviewer is on the roster (D-046(5) amendment, SR2-04).
- **A public formal warm-up** (D-048; steps there).
- **Showing a baseline reproduction as "reproduction"** and counting the week-1 metric (R-A-25 display half, D-047).
- **`generated` as the later of the main and records commit times.** Needs a RULES 7 amendment (note to RULES 7, CONF2-09).
- **`read_by_person` in `problems.json`,** so the CLI label matches the site's for an item a person read (CONF2-10).
- **Landing polish** DC2-01 to DC2-14 and timed ripples in `tracks` and `orbits` (REVIEW DC2 rows, DC-06(e)).
- **Review times on the site** (R-E-167, CONF-17; `tools/dev/review_times.py` measures them).
- **Routes for a machine without Linux** (WSL2, a VM, `check-pr` in a fork): not confirmed (AGENTS.md item 3).
- **KaTeX vendoring and EinsteinArena links** (D-029).
- **An organization, a CODEOWNERS team and a push restriction on `records`** (note to D-041; HANDOVER gate 2).
- **Digest-bound report artifacts** (SR3-03): export each report upload's `artifact-digest` as a job output, check it before `write` reads the report, and bind each artifact name to one job in W6 R15.
- **W6 text rules R9 and R11 are advisory** (SR3-06): R13, the hashed-script rule, is what holds. Document it, and require a second reviewer for any `HASHED_SCRIPTS` change.
- **Snapshot fairness across accounts (SR3-02):** give every open solution PR a cheap pass (file listing, blob, head-only lookup) before walking path histories, so several accounts cannot leave another PR's earliest_run null in the hourly snapshot. Display only; a null is never earlier.
- **Cheaper scan of other authors' copies (SR4-02):** a lower path-history cap for copies whose path names another author (over the cap stays unknown, never earlier), and the refusal names the copy PRs, so a few copy PRs cannot take a victim's gate to the call budget.
- **Tie W5's stored fetch to the deploy artifact (CONF5-05):** the e2e driver fetches the deployed leaderboard.json until its sha256 equals the record run's site artifact's (Netlify serves it byte for byte; an hourly rebuild can replace it in between), and W5 requires that equality while the artifact lasts.
- **Formal credit history after a statement review (CONF5-01):** drop credit-change entries for proofs recorded before the dated `statement-reviewed` decision, so the history never says credit was withdrawn from a proof that never held it (D-051). Unreachable while every statement is provisional.
- **No credit wording on a reviewed self-test or warm-up formal page (CONF5-02):** keep "Credit held by" and the record badge off those pages once their statement is reviewed. Unreachable while selftest-lean is provisional and there is no public formal warm-up (D-048).
- **No failure annotations on a green platform-checks job:** passing tests' captured output (printed by `-rA`) echoes ci.py's `##[error]` lines, and the runner turns them into failure annotations on a successful job (W3 job 142005519620: 10 annotations). Wrap the pytest step in `::stop-commands::` or print the summary without passing tests' output.
- **A complete `approved_by` under late-submitted drafts (SR7-02):** the writer stops reading reviews at the first page holding a review submitted after the merge, so a draft created early and submitted after the merge can push a pre-merge approval out of `approved_by`. Reading on reopens the instance freeze (SR8-01). A fix needs a reviews source that lists by submission time, or a roster-only approval read (for example GraphQL `reviews(author:)`). Nothing that decides acceptance or credit reads `approved_by`.
- **The gate's 500-review message names the same commit (SR9-02):** "close it and open a new pull request from the same branch and commit, without a new commit, so it keeps its earliest check run".
- **A review in the merge's own second ends the writer's read (SR9-01):** set `after` on `submitted_at >= merged_at` while still counting a review at exactly `merged_at`; or write the record with the approvals read so far when the review read hits its limit, since `approved_by` decides nothing.

- **E2E-13 (W8 evidence wording).** The w8 driver calls any cancel "while the judge was in progress", even when the rejudge jobs were cancelled in "Set up job"; it should read the steps and say which step was running. Its `changes` should list only the cancelled run's own records, and `report_lines` should skip the artifact-download lines.
- **E2E-12 (live source probe in platform-checks).** `test_live_every_source_resolves` makes a platform PR depend on third-party pages being up; a longer backoff, or moving the live probe to the scheduled audit, would keep a 503 from turning a platform PR red.
