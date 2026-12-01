# W8: Audits add and never overwrite (error/inconclusive keep acceptance, shown; nothing revoked)

- status: **PASS**
- detail: a dispatched audit added evaluations and changed nothing; the results stay in effect on their record evaluations; error/inconclusive audits keep the acceptance (unit, fixtures F5/F6)
- where: mixed
- subject: `sha256:38b707de3b6866938e26d9a861eaa2d6c3a7d2360b48fdcf008b4be0918c6d37`
- raw log with commit and timestamp: [run.log](run.log)

## Commands

- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/runs/46535426487/attempts/1 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46535426487/attempts/1/jobs?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/runs/46535560431/attempts/1 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46535560431/attempts/1/jobs?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/runs/46535688748/attempts/1 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46535688748/attempts/1/jobs?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `git fetch -q origin +refs/heads/records:refs/remotes/origin/records +refs/heads/main:refs/remotes/origin/main` → exit 0
- `git show refs/remotes/origin/records:records/selftest/n-0002/18d4430e07ea2d7bb872c2ea5139c45972558d5a1f3217ac05ea9ad26deefb5b/601f1a2cd989b749d8f2665b2424abfdb17b4019c5fba3a4f63f45c82e9b0cf5.gh-46535426487-1.a628149d7266.json` → exit 0
- `uv run tools/dev/e2e.py validate-record <tmp>` → exit 0
- `git show refs/remotes/origin/records:records/selftest/n-0002/2b15bf9bec7e628e0ae8137520499e14f47a2641ecc97c2fd3fce17f0cdb76b2/601f1a2cd989b749d8f2665b2424abfdb17b4019c5fba3a4f63f45c82e9b0cf5.gh-46535426487-1.8f22cc53d4b6.json` → exit 0
- `uv run tools/dev/e2e.py validate-record <tmp>` → exit 0
- `git show refs/remotes/origin/records:records/selftest/n-0002/5162205ab3fde5ec1c7b8c8932f7e3098dc92407c929875c3e432833cc6ab78a/601f1a2cd989b749d8f2665b2424abfdb17b4019c5fba3a4f63f45c82e9b0cf5.gh-46535426487-1.5b2569befee5.json` → exit 0
- `uv run tools/dev/e2e.py validate-record <tmp>` → exit 0
- `git show refs/remotes/origin/records:records/selftest/n-0002/9bebb9fb1dfcee01fb5245883f89ef1c8b0ecefb2d3c97931e3c079e6c58d5ae/601f1a2cd989b749d8f2665b2424abfdb17b4019c5fba3a4f63f45c82e9b0cf5.gh-46535426487-1.d3658314f9fc.json` → exit 0
- `uv run tools/dev/e2e.py validate-record <tmp>` → exit 0
- `git show refs/remotes/origin/records:records/selftest/n-0002/c4dc79b8942d919d881d2db8513a84281bf9efc7a6eb4829a3b2f17a005fb114/601f1a2cd989b749d8f2665b2424abfdb17b4019c5fba3a4f63f45c82e9b0cf5.gh-46535426487-1.a0dfef921f14.json` → exit 0
- `uv run tools/dev/e2e.py validate-record <tmp>` → exit 0
- `git diff --no-renames --name-status 4d71c76913767f498bc2075a24e86e06989525b3 c9f86817009f3d0748e3d7171b0e88b469509940` → exit 0
- `git worktree add -q --detach <tmp> c91775122c279bcf3bfd649d15e3835d3f26e679` → exit 0
- `git rev-parse refs/remotes/origin/records` → exit 0
- `git worktree add -q --detach <tmp> a7ef00219a4551efa972a91a2c4d3b0cad71a247` → exit 0
- `uv run <tmp> --main <tmp> --records <tmp> --out <tmp>` → exit 0
- `git worktree remove --force <tmp>` → exit 0
- `git worktree remove --force <tmp>` → exit 0
- `git worktree prune` → exit 0
- `uv run pytest -m W8 -p no:cacheprovider --junitxml=<tmp> -q tests/index tests/contracts/test_step0_fixtures.py tests/fixtures/step0 tests/ci` → exit 0

## GitHub runs

- https://github.com/hculap/Open-Physics-Problems/actions/runs/46535426487
- https://github.com/hculap/Open-Physics-Problems/actions/runs/46535560431
- https://github.com/hculap/Open-Physics-Problems/actions/runs/46535688748

## Evidence

    w8: evidence bound to main c91775122c279bcf3bfd649d15e3835d3f26e679, trusted_sha256 equals the current tree
    run 46535426487/1 (audit): .github/workflows/audit.yml workflow_dispatch on c91775122c279bcf3bfd649d15e3835d3f26e679 concluded success (recorded success)
    run 46535560431/1 (audit-cancel-missed): .github/workflows/audit.yml workflow_dispatch on c91775122c279bcf3bfd649d15e3835d3f26e679 concluded success (recorded success)
    run 46535688748/1 (audit-cancelled): .github/workflows/audit.yml workflow_dispatch on c91775122c279bcf3bfd649d15e3835d3f26e679 concluded cancelled (recorded cancelled)
    w8: re-fetched 3 run(s) and 15 job(s) by id
    audit dispatched on main: plan success, report success
    audit evaluation records/selftest/n-0002/18d4430e07ea2d7bb872c2ea5139c45972558d5a1f3217ac05ea9ad26deefb5b/601f1a2cd989b749d8f2665b2424abfdb17b4019c5fba3a4f63f45c82e9b0cf5.gh-46535426487-1.a628149d7266.json (accepted) is on `records` and validates
    audit evaluation records/selftest/n-0002/2b15bf9bec7e628e0ae8137520499e14f47a2641ecc97c2fd3fce17f0cdb76b2/601f1a2cd989b749d8f2665b2424abfdb17b4019c5fba3a4f63f45c82e9b0cf5.gh-46535426487-1.8f22cc53d4b6.json (accepted) is on `records` and validates
    audit evaluation records/selftest/n-0002/5162205ab3fde5ec1c7b8c8932f7e3098dc92407c929875c3e432833cc6ab78a/601f1a2cd989b749d8f2665b2424abfdb17b4019c5fba3a4f63f45c82e9b0cf5.gh-46535426487-1.5b2569befee5.json (accepted) is on `records` and validates
    audit evaluation records/selftest/n-0002/9bebb9fb1dfcee01fb5245883f89ef1c8b0ecefb2d3c97931e3c079e6c58d5ae/601f1a2cd989b749d8f2665b2424abfdb17b4019c5fba3a4f63f45c82e9b0cf5.gh-46535426487-1.d3658314f9fc.json (accepted) is on `records` and validates
    audit evaluation records/selftest/n-0002/c4dc79b8942d919d881d2db8513a84281bf9efc7a6eb4829a3b2f17a005fb114/601f1a2cd989b749d8f2665b2424abfdb17b4019c5fba3a4f63f45c82e9b0cf5.gh-46535426487-1.a0dfef921f14.json (accepted) is on `records` and validates
    the audit added 5 evaluation(s)
    records 4d71c7691376..c9f86817009f: only additions
    cancelled audit run 46535688748: cancelled while the judge was in progress (rejudge (0), rejudge (1) cancelled); jobs [('lean-rejudge', 'skipped'), ('plan', 'success'), ('rejudge (0)', 'cancelled'), ('rejudge (1)', 'cancelled'), ('report', 'failure')]
    selftest/n-0002 problems/selftest/solutions/n-0002/hculap/2026-11-30-18d4430.json: in-effect, score from the reverify evaluation gh-46518873353-1, evaluations ['audit', 'record', 'reverify'], audit_flag None
    selftest/n-0002 problems/selftest/solutions/n-0002/hculap/2026-11-30-2b15bf9.json: in-effect, score from the reverify evaluation gh-46518873353-1, evaluations ['audit', 'record', 'reverify'], audit_flag None
    selftest/n-0002 problems/selftest/solutions/n-0002/hculap/2026-11-30-5162205.json: in-effect, score from the reverify evaluation gh-46518873353-1, evaluations ['audit', 'record', 'reverify'], audit_flag None
    selftest/n-0002 problems/selftest/solutions/n-0002/hculap/2026-11-30-9bebb9f.json: in-effect, score from the record evaluation gh-46531920561-1, evaluations ['audit', 'record'], audit_flag None
    selftest/n-0002 problems/selftest/solutions/n-0002/hculap/2026-11-30-c4dc79b.json: in-effect, score from the reverify evaluation gh-46518873353-1, evaluations ['audit', 'record', 'reverify'], audit_flag None
    unit: PASS tests.ci.test_plans::test_a_revoked_result_is_not_in_effect_and_is_not_audited
    unit: PASS tests.ci.test_plans::test_partitions_cover_every_in_effect_result_exactly_once
    unit: PASS tests.ci.test_records::test_a_contradicting_evaluation_opens_an_issue
    unit: PASS tests.ci.test_workflows::test_audit_rejudge_is_a_read_only_matrix_and_report_reads_every_partition
    unit: PASS tests.ci.test_workflows::test_audit_report_reads_the_lean_rejudge_reports
    unit: PASS tests.contracts.test_step0_fixtures::test_f5_audit_error_keeps_acceptance
    unit: PASS tests.contracts.test_step0_fixtures::test_f6_audit_inconclusive_keeps_acceptance
    unit: PASS tests.index.test_status::test_an_audit_ending_in_error_or_inconclusive_keeps_the_acceptance_and_is_shown
    unit: PASS tests.index.test_status::test_an_audit_failing_before_the_deciding_run_flags_nothing
