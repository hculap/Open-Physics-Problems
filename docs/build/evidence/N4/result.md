# N4: Hostile input is safe (size, huge literal, NaN/Infinity, nesting, duplicate keys, encoding)

- status: **PASS**
- detail: 26 tests marked N4 passed; 9 required present
- where: local
- subject: `sha256:38b707de3b6866938e26d9a861eaa2d6c3a7d2360b48fdcf008b4be0918c6d37`
- raw log with commit and timestamp: [run.log](run.log)

## Commands

- `uv run pytest -m N4 -p no:cacheprovider --junitxml=<tmp> -q tests/judge problems/thomson/tests problems/selftest/tests tests/contracts/test_step0_fixtures.py` → exit 0

## GitHub runs

- none

## Evidence

    PASS tests.judge.test_judge_numeric::test_a_directory_or_missing_file_is_a_caller_error_not_a_crash
    PASS tests.judge.test_judge_numeric::test_hostile_input_rejected_quickly_without_traceback[-Infinity]
    PASS tests.judge.test_judge_numeric::test_hostile_input_rejected_quickly_without_traceback[10000-digit-literal]
    PASS tests.judge.test_judge_numeric::test_hostile_input_rejected_quickly_without_traceback[10000-digit-string]
    PASS tests.judge.test_judge_numeric::test_hostile_input_rejected_quickly_without_traceback[Infinity]
    PASS tests.judge.test_judge_numeric::test_hostile_input_rejected_quickly_without_traceback[NaN]
    PASS tests.judge.test_judge_numeric::test_hostile_input_rejected_quickly_without_traceback[bare-floats]
    PASS tests.judge.test_judge_numeric::test_hostile_input_rejected_quickly_without_traceback[bare-integers]
    PASS tests.judge.test_judge_numeric::test_hostile_input_rejected_quickly_without_traceback[bidi-override]
    PASS tests.judge.test_judge_numeric::test_hostile_input_rejected_quickly_without_traceback[bom]
    PASS tests.judge.test_judge_numeric::test_hostile_input_rejected_quickly_without_traceback[control-character]
    PASS tests.judge.test_judge_numeric::test_hostile_input_rejected_quickly_without_traceback[deep-nesting]
    PASS tests.judge.test_judge_numeric::test_hostile_input_rejected_quickly_without_traceback[duplicate-keys]
    PASS tests.judge.test_judge_numeric::test_hostile_input_rejected_quickly_without_traceback[empty-file]
    PASS tests.judge.test_judge_numeric::test_hostile_input_rejected_quickly_without_traceback[extra-envelope-key]
    PASS tests.judge.test_judge_numeric::test_hostile_input_rejected_quickly_without_traceback[extra-payload-key]
    PASS tests.judge.test_judge_numeric::test_hostile_input_rejected_quickly_without_traceback[invalid-utf8]
    PASS tests.judge.test_judge_numeric::test_hostile_input_rejected_quickly_without_traceback[lone-surrogate]
    PASS tests.judge.test_judge_numeric::test_hostile_input_rejected_quickly_without_traceback[not-json]
    PASS tests.judge.test_judge_numeric::test_hostile_input_rejected_quickly_without_traceback[oversized-valid-json]
    PASS tests.judge.test_judge_numeric::test_hostile_input_rejected_quickly_without_traceback[oversized]
    PASS tests.judge.test_judge_numeric::test_hostile_input_rejected_quickly_without_traceback[problem-mismatch]
    PASS tests.judge.test_judge_numeric::test_hostile_input_rejected_quickly_without_traceback[raw-control-byte]
    PASS tests.judge.test_judge_numeric::test_hostile_input_rejected_quickly_without_traceback[top-level-array]
    PASS tests.judge.test_judge_numeric::test_hostile_input_rejected_quickly_without_traceback[trailing-newline]
    PASS tests.judge.test_judge_numeric::test_hostile_values_are_not_echoed_in_schema_reasons
