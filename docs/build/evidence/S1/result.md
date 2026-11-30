# S1: The site reads records and runs no judge (full build < 5 min, judges unavailable)

- status: **FAIL**
- detail: real build: build_site failed (exit 1)
- where: local
- subject: `sha256:fbc091dfb8d59eb64afc37eb629549ad0b71ee93986af355d7e1414d2884901c`
- raw log with commit and timestamp: [run.log](run.log)

## Commands

- `uv run pytest -m S1 -p no:cacheprovider --junitxml=<tmp> -q tests/site` → exit 0
- `git worktree add -q --detach <tmp> HEAD` → exit 0
- `git fetch -q origin +refs/heads/records:refs/remotes/origin/records` → exit 128
- `uv run tools/build_index.py --main <tmp> --out <tmp>` → exit 0
- `uv run tools/build_site.py --main <tmp> --index <tmp> --out <tmp>` → exit 1
- `git worktree prune` → exit 0

## GitHub runs

- none

## Evidence

    unit: PASS tests.site.test_s1_build::test_build_from_the_fixture_records_with_judges_unavailable
    unit: PASS tests.site.test_s1_build::test_positive_control_the_harness_refuses_a_judge_module
    unit: PASS tests.site.test_s1_build::test_scaled_build_finishes_in_under_five_minutes
    real build: records branch present: False
    real build: build_site exit 1; wall time under 300 s: True
    real build: stderr: build_site: AGENTS.md is missing on main: /join.txt must be byte-identical to it (check S4)
