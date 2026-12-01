# W5: The record pipeline (squash-merge, read-only judge token, record at contract path, first_seen, both commit ids deployed)

- status: **PASS**
- detail: merged, recorded at the contract path, validated, first_seen from the API, both commit ids built and deployed
- where: remote
- subject: `sha256:38b707de3b6866938e26d9a861eaa2d6c3a7d2360b48fdcf008b4be0918c6d37`
- raw log with commit and timestamp: [run.log](run.log)

## Commands

- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/runs/46531746547/attempts/1 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46531746547/attempts/1/jobs?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/runs/46531920561/attempts/1 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46531920561/attempts/1/jobs?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/pulls/106 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/jobs/142247887415/logs -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `git fetch -q origin +refs/heads/records:refs/remotes/origin/records +refs/heads/main:refs/remotes/origin/main` → exit 0
- `git show refs/remotes/origin/records:records/selftest/n-0002/9bebb9fb1dfcee01fb5245883f89ef1c8b0ecefb2d3c97931e3c079e6c58d5ae/601f1a2cd989b749d8f2665b2424abfdb17b4019c5fba3a4f63f45c82e9b0cf5.gh-46531920561-1.d3658314f9fc.json` → exit 0
- `uv run tools/dev/e2e.py validate-record <tmp>` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/pulls/106/commits?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/contents/problems/selftest/solutions/n-0002/hculap/2026-11-30-9bebb9f.json?ref=b17a00da972e98d20510bfedbd37e85643902bc8' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/contents/problems/selftest/solutions/n-0002/hculap/2026-11-30-9bebb9f.json?ref=b17a00da972e98d20510bfedbd37e85643902bc8' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs?head_sha=b17a00da972e98d20510bfedbd37e85643902bc8&event=pull_request&per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `git log --format=%H --grep=gh-46531920561-1 refs/remotes/origin/records` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/jobs/142248321914/logs -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46531920561/artifacts?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/artifacts/15431172792/zip -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/compare/c91775122c279bcf3bfd649d15e3835d3f26e679...a5ea46171acfedffd32bc529e59f7e35ad477559 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/compare/4d71c76913767f498bc2075a24e86e06989525b3...a7ef00219a4551efa972a91a2c4d3b0cad71a247 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0

## GitHub runs

- https://github.com/hculap/Open-Physics-Problems/actions/runs/46531746547
- https://github.com/hculap/Open-Physics-Problems/actions/runs/46531920561

## Evidence

    w5: evidence bound to main c91775122c279bcf3bfd649d15e3835d3f26e679, trusted_sha256 equals the current tree
    run 46531746547/1 (pr-opened): .github/workflows/check-pr.yml pull_request on b17a00da972e98d20510bfedbd37e85643902bc8 concluded success (recorded success)
    run 46531920561/1 (record): .github/workflows/record.yml push on c91775122c279bcf3bfd649d15e3835d3f26e679 concluded success (recorded success)
    w5: re-fetched 2 run(s) and 22 job(s) by id
    PR #106 squash-merged as c91775122c279bcf3bfd649d15e3835d3f26e679
    the PR's verdict succeeded
    record run on the merge commit: plan, judge, write ['success', 'success', 'success']
    judge job log, GITHUB_TOKEN Permissions: Contents: read, Metadata: read
    record at the contract path records/selftest/n-0002/9bebb9fb1dfcee01fb5245883f89ef1c8b0ecefb2d3c97931e3c079e6c58d5ae/601f1a2cd989b749d8f2665b2424abfdb17b4019c5fba3a4f63f45c82e9b0cf5.gh-46531920561-1.d3658314f9fc.json
    the record validates against contracts/schemas/record.schema.json
    the record names the path, hash, PR #106 and run gh-46531920561-1
    first_seen 2026-11-30T22:55:07Z equals the API's earliest check-pr run 2026-11-30T22:55:07Z
    build-deploy inputs: main_sha c91775122c279bcf3bfd649d15e3835d3f26e679, records_sha 4d71c76913767f498bc2075a24e86e06989525b3 (records commit of gh-46531920561-1: 4d71c76913767f498bc2075a24e86e06989525b3)
    the built site's leaderboard.json names main_sha c91775122c279bcf3bfd649d15e3835d3f26e679 and records_sha 4d71c76913767f498bc2075a24e86e06989525b3
    right after deploy job 142248463122, https://open-physics-problems.netlify.app/leaderboard.json (2026-11-30T22:58:13Z) named main_sha c91775122c279bcf3bfd649d15e3835d3f26e679 and records_sha 4d71c76913767f498bc2075a24e86e06989525b3
    live https://open-physics-problems.netlify.app/leaderboard.json (2026-11-30T23:52:27Z) names main_sha a5ea46171acfedffd32bc529e59f7e35ad477559 and records_sha a7ef00219a4551efa972a91a2c4d3b0cad71a247: at or after the merge commit True, at or after the run's records commit True
