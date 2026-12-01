# N5: Determinism and purity (identical bytes, network off, writes nothing)

- status: **PASS**
- detail: 12 tests marked N5 passed; 3 required present
- where: local
- subject: `sha256:38b707de3b6866938e26d9a861eaa2d6c3a7d2360b48fdcf008b4be0918c6d37`
- raw log with commit and timestamp: [run.log](run.log)

## Commands

- `uv run pytest -m N5 -p no:cacheprovider --junitxml=<tmp> -q tests/judge problems/thomson/tests problems/selftest/tests tests/contracts/test_step0_fixtures.py` → exit 0

## GitHub runs

- none

## Evidence

    PASS problems.thomson.tests.test_verifier::test_purity_scan_catches_what_it_should
    PASS problems.thomson.tests.test_verifier::test_same_input_same_bytes_in_process
    PASS problems.thomson.tests.test_verifier::test_static_purity_scan
    PASS tests.judge.test_purity_sandbox::test_judge_output_is_reproducible_apart_from_the_clock
    PASS tests.judge.test_purity_sandbox::test_same_input_gives_identical_bytes[duplicate]
    PASS tests.judge.test_purity_sandbox::test_same_input_gives_identical_bytes[exact-n4]
    PASS tests.judge.test_purity_sandbox::test_same_input_gives_identical_bytes[f2-inconclusive]
    PASS tests.judge.test_purity_sandbox::test_same_input_gives_identical_bytes[f2b-rung2]
    PASS tests.judge.test_purity_sandbox::test_same_input_gives_identical_bytes[scaled-n6]
    PASS tests.judge.test_purity_sandbox::test_static_scan_finds_no_clock_randomness_environment_files_or_network[selftest]
    PASS tests.judge.test_purity_sandbox::test_static_scan_finds_no_clock_randomness_environment_files_or_network[thomson]
    PASS tests.judge.test_purity_sandbox::test_verifier_runs_with_network_off_and_read_only_filesystem_and_writes_nothing
