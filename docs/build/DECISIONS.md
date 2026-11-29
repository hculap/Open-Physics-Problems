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
