# W9: An outsider can contribute (fork, PR, first-run approval, verdict, review, merge, record, site)

- status: **HUMAN**
- detail: no OPP_E2E_OUTSIDE_TOKEN: W9 needs an account outside the repository (human gate 1). Steps: (1) after the move to a public organization repository (D-002), create a fine-grained or classic token for a second GitHub account that is not a collaborator (public_repo scope; delete_repo if the driver should delete its fork); (2) export it as OPP_E2E_OUTSIDE_TOKEN in the shell, never in a file; (3) run `uv run tools/dev/e2e.py w9`: it forks, pushes a self-test solution to the fork, opens the PR, approves the first run as the maintainer, waits for verdict, reviews, squash-merges and follows the record run; (4) run `uv run tools/dev/accept.py --only W9`. Expected: the first check-pr run waits for approval (action_required), verdict succeeds after approval, the merge writes a record for the outsider's path on `records`, and the site shows it.
- where: remote
- subject: `sha256:38b707de3b6866938e26d9a861eaa2d6c3a7d2360b48fdcf008b4be0918c6d37`
- raw log with commit and timestamp: [run.log](run.log)

## Commands

- `gh api -X GET repos/hculap/Open-Physics-Problems -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0

## GitHub runs

- none

## Evidence

    repository hculap/Open-Physics-Problems: private False, owner type User
