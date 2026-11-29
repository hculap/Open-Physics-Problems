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
- **Decision:** workflows pin `actions/checkout` v7.0.1 `3d3c42e5aac5ba805825da76410c181273ba90b1`, `actions/upload-artifact` v7.0.2 `cf430e030ddbb5b0abf93d22962f4752f3646cd9`, `actions/download-artifact` v8.0.2 `9000827ccba6bdab643e8b6fd33ac0654aef8333`, `astral-sh/setup-uv` v10.4.0 `1db35dd8eee11c5894872e0b383ae6c406cf738d`, `actions/cache` v6.1.0 `55cc8345863c7cc4c66a329aec7e433d2d1c52a9` (resolved from each repository's latest release tag through the API on 2026-11-29). `setup-uv` runs with `enable-cache: false` in every PR-triggered job, so no PR run writes a cache.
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
