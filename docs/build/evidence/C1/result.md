# C1: The solver loop works from nothing (clone, list, show, get, new, verify exit 0/1/2/3, check-pr)

- status: **FAIL**
- detail: pytest exit 1; 2 not passing (a skip counts as failing)
- where: local
- subject: `sha256:7b577ceacea8984b5421a7430b3a0feee550f54885e3b62a2bf0318a8d55943b`
- raw log with commit and timestamp: [run.log](run.log)

## Commands

- `uv run pytest -m C1 -p no:cacheprovider --junitxml=<tmp> -q tests/cli` → exit 1

## GitHub runs

- none

## Evidence

    FAIL tests.cli.test_c1_solver_loop::test_check_pr_exit_code_reports_a_failing_gate
    FAIL tests.cli.test_c1_solver_loop::test_solver_loop_from_an_empty_directory
