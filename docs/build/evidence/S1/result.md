# S1: The site reads records and runs no judge (full build < 5 min, judges unavailable)

- status: **PASS**
- detail: fixture and scaled builds pass with judges blocked; the real build from main runs no judge and finishes in under 5 minutes
- where: local
- subject: `sha256:38b707de3b6866938e26d9a861eaa2d6c3a7d2360b48fdcf008b4be0918c6d37`
- raw log with commit and timestamp: [run.log](run.log)

## Commands

- `uv run pytest -m S1 -p no:cacheprovider --junitxml=<tmp> -q tests/site` → exit 0
- `git worktree add -q --detach <tmp> HEAD` → exit 0
- `git fetch -q origin +refs/heads/records:refs/remotes/origin/records` → exit 0
- `git worktree add -q --detach <tmp> origin/records` → exit 0
- `git remote get-url origin` → exit 0
- `uv run tools/ci.py pending-snapshot --base <tmp> --out <tmp>` → exit 0
- `uv run tools/build_index.py --main <tmp> --out <tmp> --records <tmp> --pending <tmp>` → exit 0
- `uv run tools/build_site.py --main <tmp> --index <tmp> --out <tmp>` → exit 0
- `git worktree prune` → exit 0

## GitHub runs

- none

## Evidence

    unit: PASS tests.site.test_chain::test_the_chained_rebuild_from_records_at_s1_scale_finishes_in_under_five_minutes
    unit: PASS tests.site.test_s1_build::test_build_from_the_fixture_records_with_judges_unavailable
    unit: PASS tests.site.test_s1_build::test_positive_control_the_harness_refuses_a_judge_module
    unit: PASS tests.site.test_s1_build::test_scaled_build_finishes_in_under_five_minutes
    real build: records branch present: True
    real build: pending-snapshot exit 0
    real build: build_site exit 0; wall time under 300 s: True
    real build: judge blocker active: True
    real build: process starts: 1 (only git rev-parse allowed)
    real build: blocked judge imports: 0
    real build: pages built: 55
