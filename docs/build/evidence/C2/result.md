# C2: Lean never runs unsandboxed by accident (sandboxed verify, refusal, --unsandboxed receipt)

- status: **PASS**
- detail: 5 tests marked C2 passed; 3 required present
- where: local
- subject: `sha256:38b707de3b6866938e26d9a861eaa2d6c3a7d2360b48fdcf008b4be0918c6d37`
- raw log with commit and timestamp: [run.log](run.log)

## Commands

- `uv run pytest -m C2 -p no:cacheprovider --junitxml=<tmp> -q tests/cli` → exit 0

## GitHub runs

- none

## Evidence

    PASS tests.cli.test_c2_lean_sandbox::test_lean_verify_refuses_where_the_sandbox_cannot_start[cannot-start]
    PASS tests.cli.test_c2_lean_sandbox::test_lean_verify_refuses_where_the_sandbox_cannot_start[missing-binary]
    PASS tests.cli.test_c2_lean_sandbox::test_sandboxed_lean_verify_passes_the_probe_and_hands_over_to_the_lean_judge
    PASS tests.cli.test_c2_lean_sandbox::test_unsandboxed_is_explicit_warned_and_labeled
    PASS tests.cli.test_c2_lean_sandbox::test_unsandboxed_is_refused_for_numeric_files
