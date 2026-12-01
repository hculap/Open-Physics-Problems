# I3: Specification changes behave (version bump on self-test: old kept, new spec_id, pending then re-verified; manifest rebuild; site-only change)

- status: **PASS**
- detail: a version bump kept the old evaluations, made new spec_ids, left results pending until the reverify run, and its manifest rebuilds; a site-only commit changed no spec_id
- where: mixed
- subject: `sha256:38b707de3b6866938e26d9a861eaa2d6c3a7d2360b48fdcf008b4be0918c6d37`
- raw log with commit and timestamp: [run.log](run.log)

## Commands

- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/runs/46518668201/attempts/1 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46518668201/attempts/1/jobs?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/runs/46518873353/attempts/1 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46518873353/attempts/1/jobs?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/pulls/89 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `git fetch -q origin +refs/heads/records:refs/remotes/origin/records +refs/heads/main:refs/remotes/origin/main` → exit 0
- `git ls-tree -r refs/remotes/origin/records -- records/selftest` → exit 0
- `git worktree add -q --detach <tmp> 331a6759b25c99507386727e4f0e585055f04a74` → exit 0
- `uv run tools/dev/e2e.py spec-ids --main <tmp>` → exit 0
- `git worktree add -q --detach <tmp> 8570ab0924cea783720c22fa81f234d2bb01f51b` → exit 0
- `uv run tools/dev/e2e.py spec-ids --main <tmp>` → exit 0
- `git show refs/remotes/origin/records:specs/601f1a2cd989b749d8f2665b2424abfdb17b4019c5fba3a4f63f45c82e9b0cf5.json` → exit 0
- `git worktree add -q --detach <tmp> 8570ab0924cea783720c22fa81f234d2bb01f51b` → exit 0
- `uv run tools/dev/e2e.py spec-ids --main <tmp>` → exit 0
- `git worktree add -q --detach <tmp> b4a8288d3b259cb7ddf8eb64793ce2bfb40f9a3b` → exit 0
- `uv run <tmp> --main <tmp> --records <tmp> --out <tmp>` → exit 0
- `git worktree add -q --detach <tmp> cd9b29c2b4ac3182207eee9aff1a9770c51e7b53` → exit 0
- `uv run <tmp> --main <tmp> --records <tmp> --out <tmp>` → exit 0
- `git worktree add -q --detach <tmp> ae9083e090d1a8e09255747f1a97b68dc441ee4c` → exit 0
- `uv run tools/dev/e2e.py spec-ids --main <tmp>` → exit 0
- `git worktree add -q --detach <tmp> b43ec0588c3b1322d9c94c1d1c7d8c1b0ba0dff8` → exit 0
- `uv run tools/dev/e2e.py spec-ids --main <tmp>` → exit 0
- `git worktree remove --force <tmp>` → exit 0
- `git worktree remove --force <tmp>` → exit 0
- `git worktree remove --force <tmp>` → exit 0
- `git worktree remove --force <tmp>` → exit 0
- `git worktree remove --force <tmp>` → exit 0
- `git worktree remove --force <tmp>` → exit 0
- `git worktree remove --force <tmp>` → exit 0
- `git worktree prune` → exit 0
- `uv run pytest -m I3 -p no:cacheprovider --junitxml=<tmp> -q tests/index tests/contracts/test_step0_fixtures.py tests/fixtures/step0 tests/ci` → exit 0

## GitHub runs

- https://github.com/hculap/Open-Physics-Problems/actions/runs/46518668201
- https://github.com/hculap/Open-Physics-Problems/actions/runs/46518873353

## Evidence

    i3: evidence bound to main 8570ab0924cea783720c22fa81f234d2bb01f51b, trusted_sha256 equals the current tree
    run 46518668201/1 (pr-opened): .github/workflows/check-pr.yml pull_request on 873038806cd704521b4194a0491f9b83271f3534 concluded failure (recorded failure)
    run 46518873353/1 (record): .github/workflows/record.yml push on 8570ab0924cea783720c22fa81f234d2bb01f51b concluded success (recorded success)
    i3: re-fetched 2 run(s) and 22 job(s) by id
    version bump PR #89 merged as 8570ab0924cea783720c22fa81f234d2bb01f51b
    record run on the bump: plan success, judge success, write success
    34 earlier self-test evaluation(s) kept on `records`
    4 reverify evaluation(s) under the new spec_id on `records`
    4 self-test spec_id(s) changed; the other 13 did not
    selftest/n-0002: manifest sha256:601f1a2cd989... rebuilds from its main_sha 8570ab0924ce
    index at (bump, records before re-verification): 4 result(s) pending re-verification
    index at (bump, records after re-verification): ['in-effect', 'in-effect', 'in-effect', 'in-effect']
    site-only commit ae9083e090d1 (1 file(s) under site/): 17 spec_ids unchanged
    unit: PASS tests.contracts.test_step0_fixtures::test_f4_two_spec_versions_both_kept
    unit: PASS tests.contracts.test_step0_fixtures::test_f7_site_only_change_keeps_every_spec_id
    unit: PASS tests.fixtures.step0.test_fixture_data::test_each_manifest_rebuilds_from_its_main_commit
    unit: PASS tests.index.test_status::test_a_verifier_bump_leaves_results_pending_reverification_until_reverified
