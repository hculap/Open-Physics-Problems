# W2: A verdict belongs to one revision (new commit invalidates; Lean label re-applied)

- status: **PASS**
- detail: a new commit leaves the earlier green verdict behind (numeric and formal); the judge label had to be applied again on the new revision
- where: remote
- subject: `sha256:38b707de3b6866938e26d9a861eaa2d6c3a7d2360b48fdcf008b4be0918c6d37`
- raw log with commit and timestamp: [run.log](run.log)

## Commands

- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/runs/46525517543/attempts/1 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46525517543/attempts/1/jobs?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/runs/46525717126/attempts/1 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46525717126/attempts/1/jobs?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/runs/46525517543/attempts/2 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46525517543/attempts/2/jobs?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/commits/30d38a8aee405e053ec6f0551ceb6298361685fd/check-runs?check_name=verdict&filter=all' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/pulls/103 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/runs/46526216197/attempts/1 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46526216197/attempts/1/jobs?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/runs/46526363385/attempts/1 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46526363385/attempts/1/jobs?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/runs/46528499758/attempts/1 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46528499758/attempts/1/jobs?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/runs/46528633887/attempts/1 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46528633887/attempts/1/jobs?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/runs/46528773685/attempts/1 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46528773685/attempts/1/jobs?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/runs/46529004511/attempts/1 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46529004511/attempts/1/jobs?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/runs/46530922096/attempts/1 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46530922096/attempts/1/jobs?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0

## GitHub runs

- https://github.com/hculap/Open-Physics-Problems/actions/runs/46525517543
- https://github.com/hculap/Open-Physics-Problems/actions/runs/46525717126
- https://github.com/hculap/Open-Physics-Problems/actions/runs/46525517543
- https://github.com/hculap/Open-Physics-Problems/actions/runs/46526216197
- https://github.com/hculap/Open-Physics-Problems/actions/runs/46526363385
- https://github.com/hculap/Open-Physics-Problems/actions/runs/46528499758
- https://github.com/hculap/Open-Physics-Problems/actions/runs/46528633887
- https://github.com/hculap/Open-Physics-Problems/actions/runs/46528773685
- https://github.com/hculap/Open-Physics-Problems/actions/runs/46529004511
- https://github.com/hculap/Open-Physics-Problems/actions/runs/46530922096

## Evidence

    w2: evidence bound to main 8570ab0924cea783720c22fa81f234d2bb01f51b, trusted_sha256 equals the current tree
    run 46525517543/1 (A-opened): .github/workflows/check-pr.yml pull_request on 4b55e6f7b6f7a427eb33ae8d7c320ae3f6216277 concluded success (recorded success)
    run 46525717126/1 (B-synchronize): .github/workflows/check-pr.yml pull_request on 30d38a8aee405e053ec6f0551ceb6298361685fd concluded failure (recorded failure)
    run 46525517543/2 (A-rerun-after-B): .github/workflows/check-pr.yml pull_request on 4b55e6f7b6f7a427eb33ae8d7c320ae3f6216277 concluded success (recorded success)
    w2: re-fetched 3 run(s) and 33 job(s) by id
    revision A 4b55e6f7b6f7: verdict success
    revision B 30d38a8aee40 (a file the verifier rejects): verdict failure
    check runs `verdict` on revision B now: ['failure'] (none successful)
    re-run of revision A's run after the push: verdict success on 4b55e6f7b6f7 (attached to A, never to the PR head)
    PR #103 head is revision B
    lean: evidence bound to main 8570ab0924cea783720c22fa81f234d2bb01f51b, trusted_sha256 equals the current tree
    run 46526216197/1 (1-opened-unlabelled): .github/workflows/check-pr.yml pull_request on a5c94b24c3996fef2bf81de7dab041303aab7eab concluded failure (recorded failure)
    run 46526363385/1 (2-judge-label-rev1): .github/workflows/check-pr.yml pull_request on a5c94b24c3996fef2bf81de7dab041303aab7eab concluded success (recorded success)
    run 46528499758/1 (3-synchronize-rev2): .github/workflows/check-pr.yml pull_request on 7c49061f0c0d1a9cd261d72ae465ff6fad5002b2 concluded failure (recorded failure)
    run 46528633887/1 (4-other-label-rev2): .github/workflows/check-pr.yml pull_request on 7c49061f0c0d1a9cd261d72ae465ff6fad5002b2 concluded failure (recorded failure)
    run 46528773685/1 (5-judge-label-cancelled): .github/workflows/check-pr.yml pull_request on 7c49061f0c0d1a9cd261d72ae465ff6fad5002b2 concluded cancelled (recorded cancelled)
    run 46529004511/1 (6-judge-label-rev2): .github/workflows/check-pr.yml pull_request on 7c49061f0c0d1a9cd261d72ae465ff6fad5002b2 concluded success (recorded success)
    run 46530922096/1 (7-other-label-after-judge): .github/workflows/check-pr.yml pull_request on 7c49061f0c0d1a9cd261d72ae465ff6fad5002b2 concluded success (recorded success)
    lean: re-fetched 7 run(s) and 77 job(s) by id
    lean 2-judge-label-rev1: verdict success (want success), lean-judge success (want success) on revision_1
    lean 3-synchronize-rev2: verdict failure (want failure), lean-judge skipped (want skipped) on revision_2
    lean 6-judge-label-rev2: verdict success (want success), lean-judge success (want success) on revision_2
    lean 7-other-label-after-judge: verdict success (want success), lean-judge skipped (want skipped) on revision_2
