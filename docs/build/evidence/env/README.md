# Environment and missing capabilities (Phase 0)

Raw report: [environment.txt](environment.txt) (home paths, host name and e-mail scrubbed).

## What is available

| Capability | State | Evidence |
| --- | --- | --- |
| Claude Code ≥ 2.1.139 | 2.1.332 | environment.txt, Tools |
| git, uv, gh | present | environment.txt, Tools |
| gh signed in, `repo` and `workflow` scopes | yes | environment.txt, GitHub auth |
| Admin rights on `hculap/Open-Physics-Problems` | yes (`viewerPermission: ADMIN`) | environment.txt, Repository |
| Branch protection API (required check, code-owner review, stale dismissal) | works on this private repo | environment.txt, protection probe |
| Auto-merge | off for the repository | environment.txt, Repository |
| Default workflow token | read-only, cannot approve PRs | environment.txt, Repository |
| Bubblewrap on the build machine | starts (`--unshare-all` exit 0; Ubuntu ships an AppArmor profile for `bwrap`) | environment.txt, Bubblewrap |
| Playwright Chromium | cached locally | environment.txt |
| Netlify CLI | installed and signed in | environment.txt, Tools |

## Missing capabilities and their consequences

| # | Missing | Consequence | Where recorded |
| --- | --- | --- | --- |
| 1 | The repository is **private** and personal (not in an organization). Szymon will move it to an organization and make it public later (instruction of 2026-11-29). | Fork-PR first-run approval cannot be configured (`422: not allowed for private repositories`). Fork workflows behave differently on private repos. The outside-contributor loop cannot be shown here. CODEOWNERS names a user, not a team. | DECISIONS D-002; human gates 1, 2 |
| 2 | `OPP_E2E_OUTSIDE_TOKEN` not set | W9 (outside account loop, fork tests) is HUMAN under gate 1 of the closed list. Gate 3's fork half is covered by same-repo self-test PRs (W1–W4) plus the human fork test. | HANDOVER, gate 1 |
| 3 | GitHub Pages not enabled; Szymon asked to host the static site on Netlify instead (2026-11-29) | `build-deploy` deploys to Netlify. The deploy job needs a Netlify token as a repository secret, held only by the deploy job, which receives only the built site. Until the secret exists, W5's deploy step and S5 cannot pass. | DECISIONS D-001 |
| 4 | Actions minutes are metered on a private repository, and private-repo standard runners are smaller than the PRD's 4 CPU / 16 GB | Lean spike runs are kept few and cache-backed. Setup and check times measured here are on the private-repo runner and are reported as such. A quota failure stops the run and is reported, not retried. | DECISIONS D-004 |
| 5 | No Lean toolchain locally; the build machine is aarch64 while runners are x86_64 | The authoritative Lean judge is validated on the GitHub-hosted runner only (W7). Local C2 runs install `elan` for aarch64 if the pinned toolchain ships it. All workflows pin `runs-on: ubuntu-24.04`. | DECISIONS D-005 |
| 6 | No second maintainer, no domain reviewer, no Lean reviewer | Nothing becomes `published` or `reviewed`; every live verifier and Lean statement waits for a person (gates 3, 4, 8). | HANDOVER |
