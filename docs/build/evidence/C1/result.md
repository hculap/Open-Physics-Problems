# C1: The solver loop works from nothing (clone, list, show, get, new, verify exit 0/1/2/3, check-pr)

- status: **PASS**
- detail: 2 tests marked C1 passed; 2 required present
- where: local
- subject: `sha256:38b707de3b6866938e26d9a861eaa2d6c3a7d2360b48fdcf008b4be0918c6d37`
- raw log with commit and timestamp: [run.log](run.log)

## Commands

- `uv run pytest -m C1 -p no:cacheprovider --junitxml=<tmp> -q tests/cli` → exit 0

## GitHub runs

- none

## Evidence

    PASS tests.cli.test_c1_solver_loop::test_check_pr_exit_code_reports_a_failing_gate
    PASS tests.cli.test_c1_solver_loop::test_solver_loop_from_an_empty_directory
