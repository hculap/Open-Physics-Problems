# Decisions

Each entry: decision, reason, PRD section. Entries marked **confirm** need a person to confirm them; they are repeated in HANDOVER.md.

## D-001 Host the site on Netlify instead of GitHub Pages — **confirm**
- **Decision:** `build-deploy` builds the static site as today's PRD describes, and its `deploy` job publishes the built directory to a Netlify site with the Netlify CLI. The deploy job holds the only publish credential (a Netlify token stored as a repository secret), runs no submission code and receives only the built site artifact. Moving to GitHub Pages later is a change to the `deploy` job only.
- **Reason:** instruction from Szymon on 2026-11-29 ("instead of Pages create static HTML right now, you can use Netlify to host them"). The repository is private, and Pages for it would need a plan change anyway.
- **PRD section:** Architecture (Site: GitHub Pages with a custom domain); Workflows (`build-deploy`: `deploy`: Pages write).

## D-002 Build in the private personal repository — **confirm**
- **Decision:** build and verify in `hculap/Open-Physics-Problems` while it is private and personal. Fork-specific behaviour (first-run approval, read-only token for fork PRs) is exercised by the human outside-account test (gate 1) after the move to a public organization repository. Same-repository self-test PRs exercise `verdict`, routes and revision binding (W1–W4).
- **Reason:** instruction from Szymon on 2026-11-29 ("start with private repo, I will move it then to public in an organization"). Changing visibility is outward-facing and belongs to him.
- **PRD section:** Open decisions (GitHub organization); Submission by PR (Why this is safe, platform settings).

## D-003 Subagent roster invocation
- **Decision:** the roster lives in `.claude/agents/`. If a newly written agent type is not callable in the running session, the lead starts a `general-purpose` agent and puts the role file's full text at the top of its task. Isolation (`worktree`) is then requested per call.
- **Reason:** agent definitions may load only at session start.
- **PRD section:** none (process; BUILD_BRIEF section 4).

## D-004 Metered Actions minutes on a private repository
- **Decision:** spike workflows run on push to spike branches only, with `concurrency` cancelling older runs and hard `timeout-minutes`. Lean runs are kept to the minimum needed for W7. Measured times are labeled with the runner class they came from.
- **Reason:** private repositories consume included minutes; standard private runners are smaller than the 4 CPU / 16 GB the PRD quotes for public repositories.
- **PRD section:** Architecture (What GitHub Actions gives us).

## D-005 Runner and architecture pinning
- **Decision:** every workflow job uses `runs-on: ubuntu-24.04` (x86_64). The local build machine is aarch64; local runs are diagnostics only, as the PRD says.
- **Reason:** reproducibility of `env_id`; the authoritative judge runs on the pinned runner image.
- **PRD section:** Verification model (Authoritative and diagnostic runs); Identifiers (`env_id`).

## D-006 Interval libraries: Arb (python-flint) primary, mpmath `iv` as the independent cross-check
- **Decision:** the launch Thomson verifier computes its certified enclosures with Arb ball arithmetic through `python-flint==0.7.1`. N7's second library is mpmath's interval context (`mpmath==1.3.0`, `iv`), restricted to addition, multiplication, division and square roots, run over every fixture; the two enclosures must overlap and each must contain the independently computed exact value where one exists.
- **Reason:** the PRD leaves this open for Step 0 ("Arb through python-flint, or mpmath's interval context kept to basic operations"). Arb is designed for rigorous error bounds; mpmath's interval context is documented as experimental, so it serves best as the independent second opinion. Both install from wheels on x86_64 and aarch64 (probe run on the build machine: `python-flint 0.7.1 sqrt3 = [1.732050807568877293527446341505872366943 +/- 1.95e-40]`, `mpmath 1.3.0` interval `sqrt(3)` enclosing the same value).
- **PRD section:** Open decisions (Interval library); Verifier ("cross-checked against a second library such as Arb").

## D-007 Paths with no named route take the platform route
- **Decision:** `docs/`, `contracts/`, `tests/` and root files, which the PRD's route table does not name, take the `platform` route (lint, unit tests, site build, code-owner review).
- **Reason:** keeps every change under the strictest non-solution route rather than failing documentation PRs outright; a code owner reviews them.
- **PRD section:** Routes of the required check.

## D-008 `first_seen` fallbacks — **confirm**
- **Decision:** when no qualifying `check-pr` run exists, `first_seen` is the PR's `merged_at` (`first_seen_basis: merged_at`); for a file that reached `main` without a PR (build mode only), the `record` run's `created_at` (`record-run`). Both are GitHub timestamps later than any qualifying check run, so a fallback can only lose priority, never gain it.
- **Reason:** writing no record at all would leave a merged, valid result permanently "awaiting record"; the fallback is labeled in the record.
- **PRD section:** Priority and attribution.

## D-009 Replay compares against every earlier valid result
- **Decision:** a result sets a record only if it beats, by the certified margin, the best bound among the recomputed reference and every earlier valid result, whether or not that earlier result set a record. The holder is the last record-setter.
- **Reason:** "beats the best earlier one" read strictly; it also stops a chain of sub-margin improvements by different people from being credited as a record that none of them earned.
- **PRD section:** Priority and attribution; Comparison policy for records.

## D-010 A track opens per family, by a person
- **Decision:** the gate accepts solution PRs only for families whose `state` is `published` or `reviewed`, plus the self-test families. All families an agent creates are `draft`, so no real instance accepts submissions until a person has read its verifier or statement and published it (launch gate 6).
- **Reason:** the PRD gives no mechanism for "a track accepts submissions once its gates hold"; this one is checkable and cannot be flipped by an agent.
- **PRD section:** Launch gates; Verification model ("A problem accepts submissions only when its verifier has passed its gate").

## D-011 Curation attribution and extra index fields
- **Decision:** curation counts come from `problem.yaml` `proposer`/`verifier_author`, catalog `added_by` and `bug-credit` decision entries (RULES section 9). `leaderboard.json` extends the PRD's example with `people[].catalog`, per-instance `results` with every evaluation, and agent `records_set`; it keeps every PRD field.
- **Reason:** the PRD lists the views and counts but not which file attributes them; the index reads files only.
- **PRD section:** Leaderboard.

## D-012 Pinned action versions
- **Decision:** workflows pin `actions/checkout` v7.0.1 `3d3c42e5aac5ba805825da76410c181273ba90b1`, `actions/upload-artifact` v7.0.2 `cf430e030ddbb5b0abf93d22962f4752f3646cd9`, `actions/download-artifact` v8.0.2 `9000827ccba6bdab643e8b6fd33ac0654aef8333`, `astral-sh/setup-uv` v10.4.0 `1db35dd8eee11c5894872e0b383ae6c406cf738d`, `actions/cache` v6.1.0 `55cc8345863c7cc4c66a329aec7e433d2d1c52a9` (resolved from each repository's latest release tag through the API on 2026-11-29). `setup-uv` runs with `enable-cache: false` in every job. `actions/cache` is pinned for the record only: D-023 forbids caches in every workflow.
- **Reason:** brief W6 requires SHA pinning; the PRD requires caches written only by trusted workflows on `main`.
- **PRD section:** Keeping the Lean judge from eating that capacity; brief section 6 W6.

## D-013 Requirement mappings settled at the Phase 1 exit
- **Decision:**
  - (a) Gate 6 ("the custom domain on Pages; enabling Pages if you cannot") is read, under D-001, as the domain and DNS plus creating the Netlify site and its deploy token. The user replaced Pages with Netlify, and the handover flags this reading.
  - (b) Row R-F-03, which says to load a `frontend-design` skill if one is available, is not applicable: this build has no such skill. The landing slice follows brief section 7 directly.
  - (c) No agent moves a problem to `reviewed` (scientific review). That move is not on the closed list, so the handover names it, and a unit check shows no agent made it.
  - (d) Asking EinsteinArena about the shared format is not a gate 5 data-source permission. The handover lists it as an open contact.
- **Reason:** the Phase 1 coverage check found six HUMAN or n/a mappings whose subject did not match the closed list (brief section 8). Each is fixed in its row, and no acceptance check moves to HUMAN.
- **PRD section:** Launch gates; Open decisions; Pages.

## D-014 The record holder is the last record-setter — **confirm**
- **Decision:** "records held" counts the instance for the last result that set a record (it beat every earlier valid result by the certified margin). A later result whose enclosure is better by less than the margin is valid and holds nothing.
- **Reason:** PRD Leaderboard: "the best certified result now". A sub-margin improvement isn't a certified improvement, so the last certified one is the best certified result.
- **PRD section:** Leaderboard, Counting rules.

## D-015 With no recomputed reference, the first result seeds the frontier
- **Decision:** an instance with no recomputed reference (for example the self-test family) has no "literature" row in its history. Its first in-effect result seeds the frontier without setting a record. A later result sets one only by beating it by the margin.
- **Reason:** a result can't be credited with beating a reference that doesn't exist. The PRD's "the baseline appears in history as literature" assumes there is one.
- **PRD section:** Leaderboard, Counting rules; Comparison policy for records.

## D-016 Participant PR limit
- **Decision:** at most 3 open PRs per author who is not on `contracts/roster.yaml`, at most one of them a formal solution. The gate enforces it from the API.
- **Reason:** PRD Rules for participants: "3 open PRs per author, one of them Lean." The roster (maintainers and reviewers) is exempt, so platform work is not blocked. The PRD names no mechanism, and a limit nobody enforces can't be tested.
- **PRD section:** Rules for participants; Risks (flood of PRs).

## D-017 Filename date, instance state, formal track switch
- **Decision:**
  - (a) The date in a numeric solution's filename must be a valid date no later than the PR's first check run plus one day. It is the author's label and has no effect on priority.
  - (b) `instances[].state` in problem.yaml (draft/published) hides an instance inside a published family until a person publishes it. Only a published instance accepts solutions.
  - (c) `contracts/path-policy.yaml` `tracks.formal` is `browse-only` until check W7 has passed on the hosted runner. Self-test families are exempt, so the label flow can be tested.
- **Reason:** review P2-20. Each one closes an unstated choice.
- **PRD section:** Solution file; problem.yaml; Launch gates (gate 4) and Most likely to slip.

## D-018 Contract changes from the Phase 2 review
- **Decision:** the review's 21 findings are answered in contracts/RULES.md (sections 2.1, 2.2, 2.3, 3.1–3.3, 4, 5.3–5.7, 6, 7, 8, 11, 12), the schemas (`defs`, `pending`, typed index items, the `head_sha` and runner fields in judge output), `tools/oppcore.py` (`reconcile`, `reference_state`, `first_wins`, `same_content_paths`, hardened parsing) and the Step 0 fixtures. They are listed with fix commits in REVIEW.md.
- **Reason:** brief Phase 2 exit.
- **PRD section:** Repository structure and data contracts; Workflows.

## D-019 A latency wrapper around the real uv is not a mock
- **Decision:** the numeric-judge budget test (P2-15) wraps the real `uv` binary in a script that sleeps 4 s before running it. The test shows that a slow environment resolution never counts against the verifier's time budget. The judge and the verifier run for real, and only the delay is added. A wrapper that faked a sync result was removed.
- **Reason:** the implementer rule "no mocks on the paths that matter" forbids faking outcomes. Adding latency to a real dependency is the only way to test the budget split deterministically.
- **PRD section:** Verification model (budgets).

## D-020 No cache in jobs that run submission code (stricter than the PRD)
- **Decision:** no job that executes submission code saves or restores an Actions cache, whatever its trigger. These jobs may use only checkout, the artifact actions, and setup-uv with caching off. Dependencies arrive as pinned downloads (RULES 12).
- **Reason:** the `record` judge and the audit rejudge run contributor code on `main` triggers. Push runs log "Cache mode: write", so a cache those jobs could write is a poisoning path into later runs. The Lean spike showed that a clean prefetch takes about 2 min 40 s, which is affordable. Requirement rows R-B-49 ("PR runs read them") and R-C-123 (read-only dependency caches during the Solution build, not built) are deviations, listed in the handover.
- **PRD section:** Keeping the Lean judge from eating that capacity; Risks (privileged job).

## D-021 In effect per the PRD, with contradictions flagged, and references backed by records
- **Decision:**
  - (a) A result is in effect once it has an accepted record or reverify evaluation under the current spec, as the PRD says. The earliest accepted one supplies the score. A decisive disagreement (accepted and rejected both present, or two accepted enclosures that do not overlap) flags `contradicted` and opens an issue. Only a decision revokes.
  - (b) A recomputed reference counts only if a `reference` record on `records` backs it. A trusted job writes that record after downloading the configuration from `reference_config.source` and checking its hash. Without the record the reference is `unverified` and sets no record.
- **Reason:** re-review P2R-08 (PRD wording) and P2R-02 (a spec id in a baseline file is a label nobody checks).
- **PRD section:** Verification model (Authoritative and diagnostic runs); Baseline; Comparison policy for records.

## D-022 Record paths carry a path discriminator, and reference records have their own folder
- **Decision:**
  - A submission record is stored at `records/<family>/<instance>/<submission hex>/<spec hex>.<run_id>.<p12>.json`, where `<p12>` is the first 12 hex of the sha256 of the solution path.
  - A reference record is stored at `records/<family>/<instance>/reference/<spec hex>.<run_id>.json`.
  - The converter that turns a reference configuration into a payload (`tools/reference_convert.py`) is a runner file of `opp-judge-numeric/1`.
- **Reason:** two paths with the same bytes judged in one run must not collide (re-review P2R-05). A reference run has no submission (D-021). This departs from PRD L362 and from rows R-B-84 and R-C-23, which are updated.
- **PRD section:** Repository layout (records); Baseline.

## D-023 No cache in any workflow
- **Decision:** no job in any workflow saves or restores an Actions cache, and no step uses a local action. This supersedes the cache allowance in D-012 and extends D-020 from jobs that run submission code to every job.
- **Reason:** re-review P2R2-01/02. Code that escapes the Lean sandbox in a `main`-scope job could write a cache entry, which a job holding write permission or the Netlify secret would then restore. A scan cannot see inside local actions.
- **PRD section:** Keeping the Lean judge from eating that capacity; Risks.

## D-024 Runner fingerprint confirmations without a runner-id bump (**confirm**)
- **Decision:** commits 221b1f1, 8f91504, fb1905f, 9cc19e4 (the converter's first content), 1bdc2eb and the P2R4 fix commit changed runner files and moved the fingerprints, with the runner ids still `/1`. The lead confirms that no recorded outcome can change:
  - No records exist yet.
  - The numeric runner already enforced a score on accepted and a code and reason on rejected (`judge_numeric._check_verifier_result`).
  - Both current verifiers return only codes RULES 1.5 lists, so the new code allowlist changes no outcome.
  - The oppcore changes touch the index-side functions (`replay`, `reference_state`, `reconcile`, `literature_claim`), YAML loading (non-string keys, bytes and sets rejected; decoding errors as `ContractError`), the `_PIN` full match and the root dot-entry path hygiene. None of these is reached by a numeric submission's bytes. The judge-output schema gained conditions the runner already met.
  - The Lean header change (`/-` banned) has no Lean runner and no Lean records yet.
  - 9cc19e4 added `tools/reference_convert.py`, which only the `reference` kind runs; no reference record exists.
  - 1bdc2eb added the `source` argument (reference kind only), the reference disagreement branch of `reference_state` (index side) and the judge-output `path` limit 300→520, above every solution path the path policy allows (about 210 characters).
  - The P2R4 fix scopes that disagreement branch to the configuration in force (index side only).
  - The lean merge (2e18fbd) gave `opp-judge-lean/1` its first runner content (`tools/judge_lean.py`); no Lean record exists.
  - The wave-2 follow-up maps a `RecursionError` in YAML loading to `ContractError`. Solutions are JSON, so no submission reaches it.
  - **9158490 (sec-fixes, SEC-02/SEC-04, D-044(7)).** Numeric `sha256:22235e8a…` → `sha256:db4045c3…`. `judge_numeric.py` gained only the PEP 723 `exclude-newer` line and reads its contract id from `oppcore.CONTRACT_JUDGE_OUTPUT`, which has the same value `opp-judge-output/1`; `oppcore.py` only names the four contract ids. No numeric outcome can change.
    Lean `sha256:9d3659a9…` → `sha256:401c15c4…`: each target carries its own `record` or `reverify` kind, and a target the Lean judge cannot run now gets an `error` report instead of none. An `error` changes no accepted or rejected outcome and revokes nothing (RULES 1).
  - **c46533c (lean-env-route, D-046(1)).** Lean `sha256:401c15c4…` → `sha256:f40693ca…`: `stage_project` and `comparator_config` moved to `tools/lean_project.py`, which `judge_lean.py` pins by sha256. For all five formal families, the comparator config and every staged project file are byte-identical before and after (`docs/build/evidence/repin/c46533c-lean-stage-equal.txt`), so no Lean outcome can change.
- **Reason:** RULES 11 requires this confirmation when a fingerprint moves without a bump (re-review P2R2-10).
- **PRD section:** Verification model (spec identity).

## D-025 Custom subagent types are callable
- **Decision:** the roster types in `.claude/agents/` (analyst, implementer, reviewer, security-reviewer, red-team, verifier, design-critic) became callable on 2026-11-30 and are used directly from then on. This supersedes the D-003 fallback.
- **Reason:** the session loaded the agent definitions.
- **PRD section:** none (process).

## D-026 Thomson baselines read the CCD table as truncated (**confirm**)
- **Decision:** the Thomson baselines use `uncertainty.basis: assumed-truncation` with `half_width` 1e-7, where the PRD's example uses `assumed-rounding` (5e-8).
- **Reason:** the thomson slice's evidence (`problems/thomson/README.md`, "Uncertainty basis") shows truncation:
  - CCD's own `10.xyz` prints 32.7169494601, against the table's 32.7169494.
  - Across sizes, the table matches truncation of longer published values far more often than rounding.
  - Our diagnostic enclosure for N=282, 37147.29441846…, lies outside the rounding interval and inside the truncation interval.
  Under rounding, the instances whose values match truncation only (n-0010, n-0032 and n-0282, per the README's item 2) would start as `blocked-discrepancy`. This is a reading of the source, not a new number. It goes to the handover for gate 4.
- **PRD section:** Baseline (example); Launch problem set (Thomson).

## D-027 Formal families need a Lean reviewer as well as a scientific one
- **Decision:** a `problem` PR on a formal family needs a roster `scientific` approval (PRD route table) plus a `lean` approval. A `formal-env` PR needs a `lean` approval.
- **Reason:** the PRD makes reading a Lean statement a human gate (brief gate 3) and assigns Lean reviewers to statements. The extra approval enforces that.
- **PRD section:** Admitting a problem; Lean track.

## D-028 CLI receipt fields and the bundle download (**confirm**)
- **Decision:**
  - A local `run_id` goes in `receipt.host.run_id` (`local-<16 hex>`).
  - An unsandboxed Lean run is labelled `sandbox: "unsandboxed"` with a notice.
  - `opp verify` accepts both `<file>` and `<id> <file>`.
  - `list --open` means "accepts submissions".
  - The PR title is the constant "Add a solution for " plus the validated problem id.
  - `opp get` copies from a clone. The bundle download from `<site>/bundles/<family>.zip` (R-D-86, R-D-117; PRD L752) is assigned to the cli follow-up slice. R-D-117 is mapped to its own unit check, not to C1, until that lands; if it does not, it is a deviation in the handover.
- **Reason:** the brief's wording (`run_id`, `unsandboxed: true`) does not fit the frozen receipt schema, so the cli slice used the schema's own fields.
- **PRD section:** Downloads, scripts and agent instructions; Agent protocol.

## D-029 Site contract points settled at the site merge
- **Decision:**
  - **Math (R-D-50):** formulas are emitted as escaped TeX in `span.math` / `div.math-display`, with no KaTeX bundle. Vendoring KaTeX needs a second stylesheet and more font families, which conflicts with the single-CSS, two-family budget in brief section 7. This is a deviation, listed in the handover.
  - **EinsteinArena links (R-D-218):** not built, because no contract field carries external results per instance. Listed in the handover.
  - **Repository name:** the site takes it from `pending.json` (always present in `build-deploy`), and the index uses the constant `REPOSITORY` in `tools/build_index.py`. Both change when the repository moves to an organization; this is a handover step.
  - **Feed and self-tests:** the feed is RSS 2.0. The deployed index is built without `--include-selftest`; self-test instances still appear in `leaderboard.json` (RULES 7), so the self-test page shows the W5 record without being linked.
  - **Lean page:** the site's `lean.html` serves `/lean/` and says browse-only while `tracks.formal` is browse-only. `lean-track.html` is dropped from the lean slice's paths.
- **Reason:** the site slice's contract questions 1–11. The rest (prize shape, problems.json `url`/`bundle`, evaluation `env_id`, `issue` null, warm-up counts) are rendered as the frozen schemas give them.
- **PRD section:** Site; Leaderboard.

Note to D-029 (CONF-12): the feed is Atom 1.0 as `tools/build_index.py` writes it, not RSS 2.0; `build_site` accepts Atom only, and its ids are `tag:` URIs that need no registered domain.

## D-030 Answers to the workflows, lean and catalog slices' contract questions
- **Decision:**
  - **Decision route (RULES 3.3, 4):** a path-bound entry needs a record for its own path, and the audit excludes revoked results. These readings stand.
  - **Record dispatch:** a dispatch runs only the reference chain; the record chain runs only on push to main (R-C-13).
  - **Secrets:** only `NETLIFY_AUTH_TOKEN` and `NETLIFY_SITE_ID`, only in `deploy` (D-001); W6 R12 lists exactly these.
  - **Audit partitions:** at most 8, because R11 downloads take a literal name.
  - **PLAN 2.7 hand-off:** a per-target `kind` in `targets.json` and a separate `plan` artifact (`targets.json` only), so writer jobs never download `targets`.
  - **API JSON:** `ci.py load_api_json` keeps its own size-capped strict loader rather than `oppcore.load_untrusted_json`. Open PR text may hold control characters, and refusing it there would let any PR break every gate.
  - **Catalog:**
    - `added_by: agent` is a reserved marker and is never credited as a login.
    - The brief's `scientific_status` is the schema's `status`.
    - `prize` stays shapeless until a poser announces one (no entry has one).
    - `catalog/README.md` routes as a platform file, not a catalog entry (cli follow-up).
  - **Deeply nested YAML:** a `RecursionError` while loading is a `ContractError` (oppcore).
- **Reason:** answers to the slices' reports at the wave-2 merge (workflows questions 1–9, catalog 1–4, lean 1–2).
- **PRD section:** Workflows; Curation and rules; Lean track.

## D-031 Original discovery and later improvement are credited separately
- **Decision:**
  - Each person row in `leaderboard.json` carries `originals` and `improvements`. A result counts as an improvement when its `derived_from` names a merged result; otherwise it is an original. Both count only results whose record is in effect.
  - The site shows the two counts side by side.
  - This extends the frozen leaderboard schema; the schema and the index change together.
- **Reason:** PRD L643, L673 and L865, and conformance finding CONF-09.
- **PRD section:** Leaderboard; Rules for participants.

## D-032 The agent line uses the deployed address
- **Decision:**
  - `build-deploy` passes `--base-url` from the repository variable `OPP_SITE_URL`, so every page and `/join.txt` give an absolute `https://…/join.txt` line.
  - When the variable is unset, the build refuses to deploy. It never publishes a line an agent cannot use.
  - Until gate 6 picks a domain, the variable holds the Netlify default address.
- **Reason:** conformance finding CONF-02; PRD L95, L715 and L724.
- **PRD section:** Site; Downloads, scripts and agent instructions.

## D-033 A later copy never blocks the original, and a copy is never credited
- **Decision:**
  - RULES 2.1 contradicted itself whenever the copy on the base commit was the later one by priority: it said the gate rejects a file whose bytes are already on base, and also that a later copy never blocks the original (red team RT-01).
  - The base-commit clause now compares priorities. It rejects only when the base file's record `first_seen` is not later than this PR's `earliest_run`.
  - A base file with no record yet fails the gate with a re-run message. The gate never guesses its priority.
  - A copy (`duplicate_of` set) never sets or holds a record and is never credited, not even as an original or improvement under D-031, also after the earlier result is revoked by path (RT-03). It stays visible as an evaluation.
  - Closed, unmerged PRs are not searched for copies, because the API cost is unbounded (SEC-03). Priority still goes to the first check run (5.6), so a copy merged first loses the record once the original is merged.
- **Reason:** red team findings RT-01 and RT-03. The PRD credits original discovery (L643, L865).
- **PRD section:** Rules for participants; Leaderboard.

## D-034 Landing contract questions
- **Decision:**
  - (a) Two scripts exist: `tables.js` on the inner pages, and `field.js` as the landing's one script (R-F-57). Any copy control on the inner pages lives in `tables.js`, never in a third script.
  - (b) R-F-07 (chip border ≥ 3:1) conflicts with R-F-08 (every border is a hairline in `--line`, 1.24:1 on paper). R-F-08 wins: chips and the copy button have no border. Non-text contrast ≥ 3:1 is met by the accent focus rings and the controls' accent text or fill; the landing test walks every focusable element.
  - (c) The landing's per-variant screenshots and recordings live in `docs/build/evidence/landing/<variant>/`. `docs/build/evidence/S2/` and `S3/` hold the accept runs and point there. R-F-51's path is read that way.
  - (d) The landing lists pending pull requests from `pending.json`, through the same rows as `/pending/` (R-D-39). site-followup passes them to `landing_ctx`.
  - (e) R-F-09 (links and actions in `--accent`) applies on every page; the inner pages follow in site-followup.
- **Reason:** contract questions 1 to 6 in the landing slice report.
- **PRD section:** Site, landing; BUILD_BRIEF section 7.

## D-035 What the platform-checks job runs, and what the e2e checks accept
- **Decision:**
  - (a) The `platform-checks` job runs the PR's tests with `-m "not host_sandbox" -rA`. The two tests that need a host Bubblewrap carry that marker: the sandboxed C2 verify, and the N5 purity sandbox. The job prints the deselected node ids and lists them in its step summary. Accept still runs them in C2 and N5 on a host with Bubblewrap, where a skip is a FAIL. A PR-time job without a sandbox is not the place to prove the sandbox; the Lean judge job proves it on the hosted runner (W7).
  - (b) `platform-checks` builds the site from an empty pending snapshot with the run's repository, because the job holds no token.
  - (c) W3 checks that each PR takes its own route and that a mixed PR fails with the split message. Lines that fail because no person exists to give an approval (no `scientific` or `lean` reviewer; GitHub forbids self-approval) are expected and listed in `W3/e2e.json`. So is the self-test family's byte-copy test failing on the scenario's own verifier edit. Gate 8 supplies the reviewers.
  - (d) The e2e fingerprint excludes `problems/selftest*/solutions/**`, so canary merges do not make every record stale. Everything else under the trusted paths counts.
  - (e) Two self-test version bumps (PRs #4 and #22) were merged with `verdict` red on the missing scientific approval only. That happened before lock-down, and the PRs held self-test content only. After Phase 7 such a merge is impossible without a reviewer (gate 8).
- **Reason:** e2e findings E2E-01 and E2E-05, and the W3 allowlist question.
- **PRD section:** Workflows; Launch gates 3 and 8.

## D-036 Hosting is gate 6: S5, and the deploy step of W5, may be HUMAN only while the hosting account is not connected
- **Decision:**
  - Brief section 8 gate 6 is "the domain, DNS and the custom domain on Pages; enabling Pages if you cannot". D-001 replaces Pages with Netlify, on Szymon's instruction. Connecting the hosting account means creating a site under Szymon's Netlify account and storing its token as a repository secret. That is outward-facing, and the lead may not lift Szymon's local Netlify login into the repository without his say-so (constraint recorded in STATE).
  - So S5 returns HUMAN (gate 6) exactly when `OPP_SITE_URL` is unset, with the steps.
  - W5 returns HUMAN (gate 6) exactly when every claim before the deploy holds and the deploy job's only error is the "production environment has no secret(s)" message. Any other failure is FAIL.
  - Once Szymon connects the hosting account (option A or B in STATE), both run in full and must PASS.
  - `accept.py` `HUMAN_ALLOWED` lists both with that condition.
- **Reason:** the hosting decision is Szymon's (asked 2026-11-30, unanswered). The checks must neither fake a deploy nor fail on a step only a person may take.
- **PRD section:** Hosting; BUILD_BRIEF section 8 gate 6.

## D-037 Gate 7: the landing background is `tracks`
- **Decision:** Szymon chose `tracks` on 2026-11-30, in this session: "wybieram tracks". The design critic ranked it first (critic.yaml). `orbits` and `lensing` stay selectable with `?bg=`. The landing-polish slice sets `DEFAULT_VARIANT` to `tracks`.
- **Reason:** human gate 7 (brief section 8).
- **PRD section:** Site, landing.

## D-038 Who reviews what during testing
- **Decision:**
  - Szymon clarified on 2026-11-30, in Polish, that the agent's reviewer role means reviewing pull requests that submit results: new physics discoveries and proofs. It does not mean reviewing the project's own content.
  - During the build and testing period the lead agent acts as the maintainer who reviews solution PRs: the self-test PRs and an outside account's PR under W9. It works through Szymon's account. GitHub forbids approving one's own PR, so a PR that the same account opened is merged without an approval and is never counted as reviewed.
  - The agent never reviews the project's content: verifiers, statements, Lean challenges, baselines and catalog entries. It never moves anything to `reviewed`, `published` or `resolved`. Those stay human gates 3, 4 and 8.
  - In production, people review solution PRs (gate 8).
- **Reason:** Szymon's instruction; the goal's constraint that an agent marks nothing published or reviewed.
- **PRD section:** Review; Launch gates; BUILD_BRIEF section 8.

## D-039 Site follow-up contract answers (amends D-031)
- **Decision:**
  - (a) **Originals and improvements, amending D-031.** PRD L864 calls building on "a merged result or a published configuration" derivative work. So a result counts as an *original* only when `derived_from` is `none` and no `derivative` decision replaced it. Every declared derivation counts as an *improvement*: a merged result, `literature:<family>/<instance>`, or a hash with no file on main. The last of these breaks the open-PR rule, but the result still declared that it built on something. A byte copy is neither (D-033).
  - (b) **`problems.json` URLs.** `url` is the absolute page address under the build's `--base-url`: `<base>p/<family>/<instance>/` for an instance and `<base>catalog/<id>/` for a catalog entry. The old `/problems/<family>/<instance>/` matched no route in the PRD's table and gave 404 on the deployed site.
  - (c) **`/submit/`.** The submission guide page is kept as an addition to the PRD route table. It renders AGENTS.md word for word, so it adds no rule of its own, and `join.txt` remains the protocol.
  - (d) **Feed ids.** The `tag:` authority is the fixed constant `hculap.github.io,2026-11-30`, not a value derived from the repository owner. A repository transfer would otherwise change every entry id. RFC 4151 pins the authority to the date the minter held it.
  - (e) **Base URL.** It must be https with a DNS host name. IP-address hosts, userinfo, query and fragment are refused.
  - (f) **Formal bundles.** The per-family `comparator.json` and a buildable lake layout go to the lean-env-route slice. The shared `formal/comparator.json` names the warm-up theorem, so bundles for the other families would carry the wrong theorem name.
- **Reason:** contract questions from the site-followup slice, checked against PRD L643, L673, L706 and L864 and against the deployed site.
- **PRD section:** Derivative work; Landing and problem pages; Leaderboard.

Note to D-036: the hosting account was connected on 2026-11-30 with Szymon's OK (site `open-physics-problems`, run 46371253161). S5 and W5 were removed from `HUMAN_ALLOWED`, so both must PASS. A missing deploy now reports FAIL.

## D-040 Szymon publishes the project content without a person's read, and launches today
- **Szymon's words (2026-11-30, in this session, in Polish, verbatim with his typos):**
  1. "ok prczytlam co jes potrbz do wypuszcz za duzo oczekuj ode i zepolu kotreog nei mam, chce zeby poskoczni prayc agnew i zamknie wsyzki bylo to do wypuszcz z danymi cyzli z problemami z researchu z braki itp  i nie bed sma teog przgld nawej jelsi inaczj interpretujsz rules to rbz o zmini o demnie mozesz odstc nowa orgnaizajc i miejsc w repo ale ma to poleciec naprodukcje dzisiaj"
  2. "ale nie myl prac na d profjtem i reiv prjektu (w tym dnaych pic\tkowych katlogu) od zgloszn problmow przez ludzi"
- **Plain English:** "I have read what the launch needs. It expects too much from me and from a team I do not have. When the agents have finished and closed everything, the project should be ready to release with its data: the researched problems, gaps included. I will not review it myself. Even if you read the rules differently, make the change on my authority. You may get a new organization and a new place for the repository, but it goes to production today." And: "Do not confuse the work on the project and the review of the project, the catalog's seed data included, with problem submissions by people."
- **What changes:**
  - (a) **Project content may be published without a person's read.** This covers:
    - the Thomson family and its instances;
    - the four formal families (`lorentz-restricted-connected`, `solid-sphere-inertia-tensor`, `qho-hamiltonian-essentially-self-adjoint`, `qho-number-operators-essentially-self-adjoint`);
    - the catalog's seed entries.

    Each moves `draft → published` on Szymon's decision as maintainer. The lead writes the change on his recorded instruction. This amends RULES 1.3 ("agents write only `draft`") for these files and this decision only. Brief gates 3, 4 and 8 (PRD launch gates 6 and the review half of 2) are waived by Szymon for this content. They are not passed.
  - (b) **The record of that decision lives in the file that holds the state:**
    ```yaml
    state: published
    published_by:
      login: hculap            # a roster maintainer
      decision: D-040          # this entry
      read_by_person: false    # no person read this content before it was published
      agent_check: docs/build/evidence/content-check/<file>.yaml   # the fresh agents' source check
    ```
    The guard test changes from "nothing is published" to:
    - every `published` item has `published_by` with a roster maintainer, an existing DECISIONS id and an existing agent-check file;
    - nothing is `reviewed`;
    - no Lean statement is `review: reviewed`;
    - nothing is `resolved` without a decision file.
  - (c) **Honest labels.** Every published item with `read_by_person: false` shows a visible label on its page and its list row: "Not reviewed by a person. Published by the maintainer without expert review (D-040); checked by agents against its sources. Report an error." `problems.json` carries the same fact. Gaps found by the agent check are shown on the page and never filled in.
  - (d) **An agent check comes before any publication.** Reviewer agents that wrote none of the content re-fetch every source and compare each claim. An item that fails stays `draft` and is listed in HANDOVER. Lean statements stay `provisional`, so the formal claim is `valid-provisional-statement` (RULES 1.2).
  - (e) **Tracks.** On Szymon's decision the formal track switch goes `browse-only → open`. The Lean judge passed on the hosted runner (W7; PRD gate 4). The numeric track is already open.
- **What does not change:**
  - **People's solution submissions.** The judge verdict, the routes, the review of each solution PR before merge (D-038), the priority and record rules are all as they were.
  - **Person-only states.** `reviewed`, Lean `review: reviewed` and `resolved` stay person-only, with no agent and no waiver.
  - **Science.** None is invented.
  - **Security and integrity rules.** Every one stays, and every acceptance check stays as strict. The checks that encoded "nothing is published" are converted to the checks in (b) and (c), never deleted.
- **Open, for Szymon:**
  - repository visibility, or the organization to transfer to;
  - the W9 outside-account token;
  - the lock-down profile for a single maintainer.
- **Reason:** Szymon's instruction. The brief's closed gate list assumed a team he does not have.
- **PRD section:** Launch gates; Launch problem set; Roles. RULES 1.3. BUILD_BRIEF section 8 gates 3, 4 and 8.

## D-041 Launch on `hculap/Open-Physics-Problems`, without the outside-account test, with the single-maintainer lock-down
- **Szymon's words (2026-11-30, in this session, verbatim):** "1. ok to moz ebyc na hculap 2. b.. startujemy bez drugiego kont jak cos sie bediz sypac bedizmy patrzyc i naprawic na beirzvo 3. a) profil singl maintainer"
- **Plain English:** "1. OK, it can be on hculap. 2. We start without a second account; if something breaks, we will look and fix it as we go. 3. The single-maintainer profile."
- **Decision:**
  - (a) **Repository.** It stays at `hculap/Open-Physics-Problems` and is made public at launch, after the final fresh-clone acceptance run and a fresh secret scan of every ref. An organization can come later; a transfer keeps redirects. The 374 commits carrying Szymon's address become public, as he was told.
  - (b) **W9 (gate 1).** It stays HUMAN at launch. No outside-account token is provided, so the fork path has not run live. PRD launch gate 1 does not hold, and both tracks open anyway on Szymon's decision. The first outside PRs are watched, and a failure is fixed as found. HANDOVER keeps the W9 steps.
  - (c) **Lock-down profile `single-maintainer`.** `tools/dev/lockdown.py --profile single-maintainer` is the strict profile with `enforce_admins: false`. Everything else stays:
    - required code-owner review and stale-approval dismissal;
    - `verdict` as a required check;
    - squash-only merges, with auto-merge off;
    - `records` protected;
    - `production` limited to main;
    - private vulnerability reporting;
    - first-run approval for outside contributors.

    The admin can merge platform fixes without a second person. Outside PRs still need a code-owner approval. W10 accepts this profile only because this entry names it.
- **Reason:** Szymon is the only maintainer. With the strict profile, no change of his could ever land.
- **PRD section:** Launch gates 1 and 3; Roles; Workflows (branch protection).

## D-042 Landing section 00: the idea and how it works
- **Szymon's words (2026-11-30, verbatim):** "na landigngo prze dskecj 01 brkauje mi 00 ktor wyjani misje / idee teog prjektu i jak to dziala". In plain English: "on the landing, before section 01, I am missing a 00 that explains the mission and idea of this project and how it works."
- **Decision:**
  - The landing gets a section `00 The idea` between the hero and `01 The list`. This adds to the PRD's list of landing sections (PRD "Landing and problem pages").
  - Its text is drawn only from the PRD's Summary and "Problem and thesis": the missing place for problem, verifier and results; the one rule ("a problem accepts submissions only once it has a deterministic, cheap verifier"); the three judgeable classes; the five separate claims a result certifies; and "we do not solve the problems".
  - It also gives a one-line overview of the flow: list → your agent → judge → review → record. Section `02` keeps the details.
  - It carries the D-040 beta note: no person has reviewed the content yet.
- **Reason:** Szymon's request.
- **PRD section:** Landing and problem pages; Summary; Problem and thesis.

## D-043 The "Not reviewed by a person" label applies only to `state: published`
- **Decision:**
  - The label, and `reviewed_by_person: false` in `problems.json`, apply only to an item whose state is `published` and whose `published_by.read_by_person` is false.
  - `state: reviewed` is set only through a person's review decision (RULES 1.3, D-040). It always means `reviewed_by_person: true` and no label, whatever an older `published_by` block says.
  - So a page never carries both the "Scientifically reviewed" badge and "Not reviewed by a person".
- **Reason:** contract question from the site-followup slice. Leaving the old block in place would put both statements on one page.
- **PRD section:** Landing and problem pages. D-040(c).

Note to D-041 (2026-11-30, from the lock-down dry run on 9158490):
- **What a user-owned repository cannot have.** Because the repository stays user-owned (D-041(a)), two settings do not exist on it:
  - CODEOWNERS cannot name a team (R-E-196), so it names `@hculap`;
  - pushes to `records` cannot be limited to the automation (R-E-202).

  `records` keeps branch protection: no force-push, no deletion, and `enforce_admins` true. Only the record job holds `contents: write`. These two are deviations that follow from Szymon's choice, and they are listed in HANDOVER. W10 does not check them: the brief's W10 row names auto-merge, squash-only merges, `verdict`, code-owner review and stale-approval dismissal. An organization later closes both gaps.
- **Order of the last steps.** Private vulnerability reporting and the first-run approval policy can be read and set only on a public repository (both return 404 or 422 while private). So the order is: secret scan of every ref → make the repository public → `lockdown.py --apply --profile single-maintainer` → W10 read-back → the final fresh-clone acceptance run. This replaces "public after the final acceptance run" in D-041(a).

## D-044 Answers to the sec-fixes slice's contract questions
- **Decision:**
  1. A version decrease is refused. It would bring back an earlier `spec_id`. RULES 6 is read as "a version only ever increases".
  2. The problem route's requirements are the union of what `problem-approvals` (token, no PR code) and `problem-tests` (PR code, no token) check, and `verdict` needs both. That is RULES 6's "union of their requirements", split across two jobs for SEC-01.
  3. The duplicate-content message follows RULES 2.1's wording, "this exact file was already submitted at <path>". Where `path-policy.yaml` differs, the RULES wording wins, and the message is aligned when that file is next touched.
  4. A PR left out of the pending snapshot (SEC-03: unreadable, or over the call cap) is reported in the job summary and log. It gets no field in `pending.json`, which lists only the PRs it could read.
  5. Playwright's Chromium and the `--with-deps` apt packages are a download channel without a hash pin, unlike Bubblewrap. Accepted for launch. They run only in `platform-checks`, in a job of the executing class with a read-only token and no secret, and never in a job that writes or deploys. This is recorded in HANDOVER as a known risk.
  6. PLAN 2.5's subcommand list gains `browser-setup` and the `--no-tests` and `--no-approvals` options.
  7. D-024 confirmation by the lead: targets the Lean judge cannot run now get an `error` report where before they got none. That changes no accepted or rejected outcome, and an `error` revokes nothing (RULES 1). The re-pinned fingerprints are numeric `sha256:db4045c3…` and lean `sha256:401c15c4…`.
  8. `records` keeps `enforce_admins: true` under the single-maintainer profile. Only `main` relaxes it.
- **Reason:** contract questions from the sec-fixes slice.
- **PRD section:** Workflows; RULES 2.1, 6 and 12.

## D-045 The contracts-followup amendments to the frozen contracts
- **Decision:** the contracts-followup slice's changes to `contracts/` stand as amendments to the contracts frozen at 3a8773f. `tests/contracts/test_git_order.py` names this entry for them.
  1. **Problem fields** (RULES 1.4 and 1.6, `problem.schema.json`; commit 817230f).
     - `bound` is null or `{kind: lower | upper, value, source}`, and `value` is exact decimal text (PRD L400, R-B-150).
     - `proposer` and `verifier_author` are GitHub logins or null, and every `reviewers` item is a login (PRD L401 and L402, R-B-151, R-B-152).
     - An instance's `kind` is its family's kind or `warmup`, so an `object` family's instances may be `object` (PRD L410, R-B-158).
     - The family id `catalog` is reserved for the catalog's decision files.
     - A family carries `scientific_status` and `status_checked` together or neither. RULES 1.4 also states what `catalog.schema.json` already required at the freeze: a catalog entry carries `status` and `status_checked`, and may carry `status_note` (PRD L137, R-A-84).
  2. **Record score and review** (RULES 3.2, `record.schema.json`; commits 09a01a7 and 36ddb60).
     - A record has a score only on an `accepted` evaluation, never on a formal one, and always on an accepted `reference` evaluation. An accepted `satisfy` result has none (RULES 5.1).
     - A `rejected` result carries a `code` and a `reason`.
     - `review` names logins (`approved_by`, `merged_by`) and a UTC `merged_at`. It is null on a `reference` record and when no PR exists. It is allowed on `reverify` and `audit`, which repeat the review of the file's merge (PRD L512 and L514, R-B-224, R-B-225).
     - The record does not name its objective, so the record schema cannot require a score on an accepted `minimize` or `maximize` result. The judge-output schema requires it there.
  3. **A person's review decisions** (RULES 1.3, 1.4 and 3.3, `decision.schema.json`; commits 61507c9 and 5b460fd).
     - `reviewed` on a family, an instance or a catalog entry lives in `decisions/<family>/family.yaml` or `decisions/catalog/<entry>.yaml`. So do a catalog `resolved` and `statement-reviewed`, which names the reviewed `statement.version`.
     - Every such entry names the reviewer's login and the roster role it is made in: `scientific`, or `lean` for `statement-reviewed`.
     - Publication is not a decision kind. `published_by` records it in the file that holds the state (D-040).
     - PRD L135, L252, L392, L520, L851 and L875; R-A-83, R-B-143, R-B-229.
  4. **`derived_from`** (RULES 8; commit 61507c9). The gate checks only its format. The index resolves it on `main` at index time (D-031). An unresolved value never fails the gate or the index (R-B-239, R-C-117).
  5. **The index rules** (RULES 3.3 and 7; commit 7b225b7, from the index slice, which no entry named).
     - An `instance.yaml` decision entry has `path: null`.
     - `problems.json` never lists a draft family. `leaderboard.json` carries self-test instances, flagged `selftest: true`.
     - A build without a `records` checkout has `records_sha: null`.
     - A record that fails to parse or validate shows as an `error` evaluation with code `unparseable-record`.
- **Reason:** the contracts-followup brief (`docs/build/briefs/contracts-followup.md`) asks for these rows, and the lead records the amendment list. The brief planned that entry as D-035, but D-035 to D-044 went to other decisions.
- **PRD section:** problem.yaml (L392 to L410); Record (L512 to L520); List (L135, L137); Lean statements (L252, L851, L875).

## D-046 The formal-env route (E2E-03): answers to the lean-env-route slice's questions
- **Decision:**
  1. **`tools/lean_project.py` and the runner fingerprint.** `judge_lean.py` pins `lean_project.py` by sha256 at import (`LEAN_PROJECT_SHA256`). Any change to it therefore changes `judge_lean.py`, and so the `opp-judge-lean/1` fingerprint. `RUNNER_FILES` stays as it is. The re-pin `sha256:401c15c4…` → `sha256:f40693ca…` is listed under D-024.
  2. **Lean error text in the judge reason (brief item 5) is deferred.** `judge-output.schema.json` caps `reason` at 200 characters. The 2,000-byte message needs a contract change, which is not worth making on launch day. It is listed in HANDOVER and LATER.
  3. **Prefetch scope (brief item 4) is deferred.** In call mode the prefetch still builds every formal challenge (about 9 minutes on a hosted runner). Scoping it would weaken `tests/lean_judge/test_workflow.py` or change W6's `CALLS`. Listed in LATER.
  4. **Other files under `formal/` stay unmergeable.** The route accepts only in-place changes to the four environment files. `README.md` and `SHORTLIST.yaml` keep their own routes. Every other change under `formal/` is refused, which fails closed.
  5. **Accepted risk, recorded for the security re-review.** The `formal-env-checks` job runs PR-named code: the prefetch, `lake exe cache get` and the dependency lakefiles at PR-chosen commits. That code can run with sudo on the runner and could forge the job's own result. Containment:
     - the job holds `contents: read` only, with no token, secret, cache or artifact;
     - every package URL is on main's allowlist, with 40-hex revs and closed shapes;
     - a person must still give the `lean` approval (D-027), and with it a code-owner review of the PR before merge.

     A green `formal-env-checks` is evidence for that person, never an authorization by itself.

  Amendment (2026-11-30, security re-review SR2-04): the containment above holds at PR time only. After a merge the PR-chosen revisions become `main`'s Lean environment, and the authoritative lean-judge prefetch builds them with sudo. The URL allowlist does not bound content: a 40-hex rev can name a commit that exists only in a fork. `contracts/roster.yaml` has no `lean` holder yet, so `formal-env-approvals` fails on every formal-env PR. **Policy until a `lean` reviewer is on the roster:** no formal-env PR is merged, and the maintainer never bypasses a red `verdict` on that route, even under the single-maintainer profile. A later change can add an upstream-reachability check of each changed rev in `formal-env-approvals` (LATER).
- **Reason:** contract questions from the lean-env-route slice.
- **PRD section:** Workflows; Lean judge; RULES 6 and 11.

Note to D-043 (2026-11-30, from the site-followup slice): `reviewed_by_person` is true exactly for `state: reviewed`. A `published` item is false whatever its `published_by` says: `read_by_person: true`, or no `published_by` at all, still records no person's review decision, so it shows no "Scientifically reviewed" claim. The "Not reviewed by a person" label appears exactly on a `published` item whose `published_by.read_by_person` is false. The problems-index schema descriptions say the same (d454363).

## D-047 A baseline reproduction counts in no ranking (amends D-039(a))
- **Decision:**
  - On a record instance (objective `minimize` or `maximize`), a result counts as an *original* or an *improvement* only if it set a record in the priority-order replay: at its priority time it was certified better than the frontier (RULES 5.2).
  - An accepted result that set no record counts in no ranking. This covers a baseline reproduction and any result not certified better than the frontier at its time. It still appears in Recent results and on the problem page.
  - On `satisfy`, theorem and formalize instances, every accepted result in effect counts, as before. There is no baseline to reproduce there. **Amended below (CONF3-01): this bullet contradicted RULES 5.7.**
  - Warm-ups count in no ranking, as before.
  - `derived_from` still decides between original and improvement, as D-039(a) says.
  - Consequences, accepted: on an instance with no baseline, the first result seeds the frontier without a record (D-015), so it counts in no ranking. While an instance's reference is stale or unverified, no result sets a record (RULES 5.3), so none counts until the reference is recomputed. Every published record instance (Thomson) has a current reference.
  - The site labels such a result "Not counted in any ranking. Set no record, so it counts as neither an original discovery nor an improvement" (`data-origin="unranked"`, reason `no-record`; wording after CONF3-02). The index cannot tell a baseline reproduction from a near miss, so the label does not say "reproduction" (R-A-25's display half stays open, LATER).
- **Reason:** PRD L674 ("Warm-ups and baseline reproductions are counted in no ranking") and R-A-25 ("shown as a reproduction, not an improvement"). The conformance re-review (CONF-13, R-C-149) found that D-039(a) counted a reproduction as an original or an improvement. The PRD leaves open how a reproduction is marked (R-C-149). This entry marks it by the replay, which needs no new field.
- **PRD section:** Leaderboard, counting rules (L674); Goals (L59, L76).

Note to RULES 7 (2026-11-30, CONF2-09): `generated` and the feed's `<updated>` stay the records commit time, as RULES 7 and PLAN 2 fix them, even when `main` is newer. The conformance nit that asked for the later of the two is declined; a change needs a contract amendment (LATER).

Amendment to D-047 (2026-11-30, conformance finding CONF3-01): its third bullet contradicted the frozen RULES 5.7 and PRD L252, which win. On a `satisfy`, theorem or formalize instance, only the first-wins holder (RULES 5.7, `oppcore.first_wins`) can count as an original or an improvement; later valid results count in no ranking. On the formal track the holder counts only once the statement is `reviewed`: a proof of a `provisional` statement is valid and counts in no ranking (PRD L252, RULES 1.2, R-A-188). The site's origin label shows exactly what the index counts; every other result gets a neutral label (CONF3-02).

## D-048 The formal track launches without a public warm-up
- **Decision:** the formal track launches with its four published challenges and no public warm-up. The self-test `selftest-lean` stays a hidden self-test. AGENTS.md item 4 says so, and HANDOVER section 8 lists the cut with the steps to add one.
- **Reason:** PRD L797 asks for "3 to 5 reviewed challenges and a warm-up". A public warm-up would be new project content. D-040 lets the lead publish only the content it names: the Thomson family, four named formal families and the catalog's seed entries. Publishing a fifth formal family needs Szymon's own word. The conformance re-review (CONF3-03) found that the R-D-195 test passed only by counting the hidden self-test.
- **To add one:** pick a short, proven Physlib theorem at the pinned commit, in a module an existing formal family already imports; make a `kind: warmup` formal family from the template; build it with the Lean judge on the hosted runner; run a fresh agent source check; publish it on Szymon's word, as D-040 does.
- **PRD section:** Launch set (L797); Agent protocol item 4 (L779).

## D-049 The gate's read limits and the publication record on the routes (security re-review SR3)
- **Decision:**
  - **Read limits fail closed.** The gate runs under a call budget (`GATE_CALLS`). A solution PR may have at most 20 commits (`PR_COMMIT_CAP`). The duplicate check reads one page per other open PR and refuses when more than `OPEN_PR_SCAN` (40) PRs are open. A 403 or 429 on the original's lookup, the 50-page listing limit and the budget all refuse the gate with "the gate stopped at a read limit before it finished". None of them is read as "unknown, never earlier". SEC-03's narrower rule stays: another PR's own history that is unreadable or over `PATH_COMMIT_CAP` is unknown and never makes that PR earlier.
  - **The writer** reads a merged PR's origin under `ORIGIN_CALLS`. Over the cap or the budget, that target is stuck: nothing is written for it or for any other target on its instance in that run (so no later result on the instance takes its credit), every other instance is written, the job fails and opens an alert issue naming the PR and commit, and the next run retries (RULES 5.6; SR5-01).
  - **No D-016 filter in the duplicate check.** Skipping the PRs of an author over the limit would depart from RULES 2.1(b).
  - **Accepted availability risk.** Anyone can open more than 40 PRs, and every solution gate then refuses until a maintainer closes them. The gate fails closed and never accepts wrongly.
  - **Run listings (SR4-01).** GitHub returns at most 1,000 runs for a filtered run listing. A listing that reaches 1,000 runs, or is shorter than the largest total_count any of its pages reported, is a read limit and refuses, like the 50-page limit on other listings. Anyone can pile 1,000 runs on a commit; that PR's gate then refuses, and once merged its instance gets no new record or reverify until a maintainer deletes the runs (fails closed; HANDOVER names the step). A result recorded on that instance in an earlier run still shows as holder meanwhile, as for any merged file awaiting its record. The verdict's look-up of an earlier lean-judge run reads at most 40 calls and the newest 5 runs, and only when nothing else fails the verdict (SR5-02).
  - **Review listings and the verdict's look-up (SR6-03, SR6-04).** Route checks read at most 10 pages (1,000) of a PR's reviews; anyone can post reviews and none can be deleted, so a flooded problem, formal-env or decision PR fails its approval check for good and is replaced by a new PR. The verdict reuses an earlier lean-judge run only from the newest 5 candidate runs on the head; five PRs opened from the same head evict it, and the verdict then fails until a maintainer re-applies `judge` after approving. Both fail closed.
  - **Correction (security re-review 4, SR4-02).** A refusal can also be targeted at one PR with far fewer: about 7 copy PRs from one account, each with a 10-commit path history, take a 1-commit original's gate to `GATE_CALLS` and it refuses at the read limit. It still fails closed, the victim keeps its runs, and it lasts until a maintainer closes the copies; a cheaper scan of other authors' copies is in LATER.
  - **RULES 6, catalog row.** "Publication state is a reviewer's call, not the gate's" stands for the decision to publish. The catalog and problem routes check only that the publication record is valid (D-040(b)), and they read the roster, DECISIONS and the check files from the base commit.
- **Reason:** security re-review SR3 (SR3-01, SR3-04) and the sec-fixes round 4 questions.
- **PRD section:** Rules for participants; Risks (flood of PRs); RULES 2.1, 5.6, 6.

## D-050 W5 checks the deployed site at the time of its run, and live only that it has not gone back
- **Decision:** The W5 scenario fetches the deployed `leaderboard.json` right after its own record run's deploy job succeeds, and stores the URL, the time, the curl exit code, the body's sha256 and both commit ids in its evidence. The W5 check requires that fetch to name the canary's merge commit and the records commit of the run, re-reads the deploy job's conclusion from the API, and fetches the live site again. The live `main_sha` and `records_sha` must be those commits or descendants of them (GitHub's compare: identical or ahead). The site address comes from `OPP_SITE_URL` in the environment, else the repository variable.
- **Reason:** The brief's W5 row ("the deployed `leaderboard.json` carries them") is a property of the record run. The check compared the live site with the canary merge, and every later push to main redeploys the site, so the check could never pass in the final acceptance run, which goal (5) requires to run on a site built from the final commit (finding E2E-09). The exact-id claim is now checked on the fetch made at the time of the run, and the live check still fails if the site goes back before the canary. No part of the row is dropped.
- **PRD section:** Launch gates (the loop works); brief section 6, W5.

## D-051 Before its statement is reviewed, a formal instance has no credit holder (CONF4-02)
- **Decision:** On a formal instance whose statement is not `reviewed`, the index names no record holder: `record` is null, `sets_record` and `holds_record` are false, and the history has no `record` or `credit-change` items. The instance page shows the first valid proof by priority as "Valid proof by <login>; credit starts when the statement is reviewed." (on a self-test or warm-up page only "Valid proof by <login>."). Once the statement is reviewed, the first proof by priority (RULES 5.7) holds the credit, as before. leaderboard.json keeps its shape; `record` and `holds_record` mean "credit held".
- **Reason:** PRD L252: credit "starts when the statement is reviewed"; R-A-188: a provisional statement's result is "shown as valid only". The page said "Credit held by" before review (conformance re-review 4). This sharpens the D-047 amendment, whose "the holder counts only once reviewed" now reads: there is no holder until then.
- **PRD section:** Formal track (credit and review); R-A-188.


## D-052 Szymon accepts the availability risks of outside floods (2026-11-30)
- **Decision (Szymon, 2026-11-30, in this conversation: "akceptuj ryzyka dostepnosci", "I accept the availability risks").** A security finding whose only effect is that an outsider can stop or slow the platform is an accepted risk: it fails closed, no wrong result is accepted, no credit goes to the wrong holder, and no stale verdict authorizes a changed file. Examples: floods of PRs, runs or reviews that make gates refuse, verdicts fail, or record writes stop. Such a finding is recorded in REVIEW.md as "accepted (D-052)", with its remedy in HANDOVER.md, and is not fixed before launch. The security re-review rounds stop after sec-fixes-8. One integrity-only check of that slice runs alongside the final e2e re-record.
- **Not covered:** a finding that lets a wrong result in, moves credit (including one that lets an incumbent keep credit by freezing an instance, as SR7-01 could), lets a stale verdict authorize a change, or gives PR code write permission or secrets. Those are still fixed before launch.
- **Reason:** six rounds of security re-review (SR2 to SR7) each found a new variant of the same availability class. Each fix in `tools/ci.py` invalidates the e2e evidence, at about two hours a round. Szymon wants production today.
- **PRD section:** Security and abuse; launch gates. This decision weakens no acceptance check.
