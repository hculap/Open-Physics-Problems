# Slice: site (Workstream B). Branch `slice/site`

Build `tools/build_site.py`, the static site generated from `main` and the index. It renders and never judges. Follow `_common.md`. Requirement slice: `site`. Brief section 7 belongs to the landing slice; build everything except `landing.html`.

## Read
- PRD: "Landing and problem pages", "Downloads, scripts and agent instructions", "Leaderboard", "How the list is organized", "What a result certifies".
- BUILD_BRIEF section 6, checks S1, S3 and S4, and section 7 for the shared look: light theme, two font families at most, the budgets.
- RULES sections 1.2 and 7.
- PLAN section 2.6.
- contracts/schemas/problems-index and leaderboard.

## You own
- `tools/build_site.py`
- `site/templates/**` except `landing.html`
- `site/assets/site.css`, `site/assets/tables.js`, `site/assets/fonts/**`
- `tests/site/**`
- bundle building inside build_site

## Must hold
- **Inputs and outputs.**
  - Inputs: `--main DIR --index DIR --out DIR [--base-url URL]`. It imports no judge module: S1 runs it with `judge_numeric` and `judge_lean` made unavailable, and a full build must finish in under 5 minutes.
  - Pages: `/`, a placeholder landing until the landing slice merges; `/problems/`, grouped; a page per problem and per instance; `/catalog/`; `/drafts/`, the labeled draft queue, never linked from counters; `/leaderboard/`, the contribution views as the main ones, with model and agent data labeled self-reported; `/lean/`, the Lean track page, which says browse-only when `tracks.formal` is browse-only; `/pending/`, the review list; `/join.txt`, byte-identical to `AGENTS.md` from main (S4).
  - Data files: `problems.json`, `leaderboard.json`, `feed.xml` and `pending.json`, copied from the index, plus one bundle `.zip` per published problem with deterministic zip timestamps.
- **On every published entry:**
  - a source link;
  - a "report an error" link, a prefilled issue URL;
  - the claims exactly as the index states them, never stronger (RULES 1.2).
- **Consistency.** Drafts sit outside every counter. Every internal link resolves (S4). There are no third-party requests: fonts are self-hosted, with a subset under `site/assets/fonts/` and their licenses.
- **Tests.**
  - `tests/site/`: S4 (link check over the built site, join.txt equality, JSON schema validation, feed validation, drafts outside counters) and S1 (build time, with judges unavailable via an import blocker). Mark S1 and S4.
  - Build from the fixture repos in `tests/fixtures/step0/` plus a temp index.
