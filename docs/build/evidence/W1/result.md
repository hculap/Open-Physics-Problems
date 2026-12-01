# W1: A solution PR gets its verdict (self-test PR, verdict succeeds on head commit)

- status: **PASS**
- detail: PR #102: check-pr ran and verdict succeeded on the head commit 6d00e10c265d
- where: remote
- subject: `sha256:38b707de3b6866938e26d9a861eaa2d6c3a7d2360b48fdcf008b4be0918c6d37`
- raw log with commit and timestamp: [run.log](run.log)

## Commands

- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/runs/46525214729/attempts/1 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46525214729/attempts/1/jobs?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46525214729/artifacts?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/artifacts/15429925671/zip -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/commits/6d00e10c265ddd21c262080930fb6f36678ce86a/check-runs?check_name=verdict&filter=all' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0

## GitHub runs

- https://github.com/hculap/Open-Physics-Problems/actions/runs/46525214729

## Evidence

    w1: evidence bound to main 8570ab0924cea783720c22fa81f234d2bb01f51b, trusted_sha256 equals the current tree
    run 46525214729/1 (opened): .github/workflows/check-pr.yml pull_request on 6d00e10c265ddd21c262080930fb6f36678ce86a concluded success (recorded success)
    w1: re-fetched 1 run(s) and 11 job(s) by id
    verdict job 142224625513 concluded success on 6d00e10c265ddd21c262080930fb6f36678ce86a (PR head 6d00e10c265ddd21c262080930fb6f36678ce86a)
    numeric-judge succeeded on the head
    gate: route solution-numeric ok True on 6d00e10c265ddd21c262080930fb6f36678ce86a
    check run `verdict` 142224625513 on the head commit is success
