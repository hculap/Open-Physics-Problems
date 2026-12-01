# N2: Invalid objects are rejected, with the reason

- status: **PASS**
- detail: 61 tests marked N2 passed; 6 required present
- where: local
- subject: `sha256:38b707de3b6866938e26d9a861eaa2d6c3a7d2360b48fdcf008b4be0918c6d37`
- raw log with commit and timestamp: [run.log](run.log)

## Commands

- `uv run pytest -m N2 -p no:cacheprovider --junitxml=<tmp> -q tests/judge problems/thomson/tests problems/selftest/tests tests/contracts/test_step0_fixtures.py` → exit 0

## GitHub runs

- none

## Evidence

    PASS problems.thomson.tests.test_verifier::test_bad_number_format_rejected[' 1']
    PASS problems.thomson.tests.test_verifier::test_bad_number_format_rejected['']
    PASS problems.thomson.tests.test_verifier::test_bad_number_format_rejected['+1']
    PASS problems.thomson.tests.test_verifier::test_bad_number_format_rejected['--1']
    PASS problems.thomson.tests.test_verifier::test_bad_number_format_rejected['-Infinity']
    PASS problems.thomson.tests.test_verifier::test_bad_number_format_rejected['.5']
    PASS problems.thomson.tests.test_verifier::test_bad_number_format_rejected['01']
    PASS problems.thomson.tests.test_verifier::test_bad_number_format_rejected['0x10']
    PASS problems.thomson.tests.test_verifier::test_bad_number_format_rejected['1 ']
    PASS problems.thomson.tests.test_verifier::test_bad_number_format_rejected['1,5']
    PASS problems.thomson.tests.test_verifier::test_bad_number_format_rejected['1.']
    PASS problems.thomson.tests.test_verifier::test_bad_number_format_rejected['1/3']
    PASS problems.thomson.tests.test_verifier::test_bad_number_format_rejected['1\\n']
    PASS problems.thomson.tests.test_verifier::test_bad_number_format_rejected['1_0']
    PASS problems.thomson.tests.test_verifier::test_bad_number_format_rejected['1e']
    PASS problems.thomson.tests.test_verifier::test_bad_number_format_rejected['1e+1000']
    PASS problems.thomson.tests.test_verifier::test_bad_number_format_rejected['1e-0x']
    PASS problems.thomson.tests.test_verifier::test_bad_number_format_rejected['1e1000']
    PASS problems.thomson.tests.test_verifier::test_bad_number_format_rejected['NaN']
    PASS problems.thomson.tests.test_verifier::test_bad_number_format_rejected['\\t1']
    PASS problems.thomson.tests.test_verifier::test_bad_number_format_rejected['\\u0661']
    PASS problems.thomson.tests.test_verifier::test_bad_number_format_rejected['\\uff11']
    PASS problems.thomson.tests.test_verifier::test_bad_number_format_rejected['inf']
    PASS problems.thomson.tests.test_verifier::test_bad_number_format_rejected['nan']
    PASS problems.thomson.tests.test_verifier::test_bad_number_format_rejected[0.5]
    PASS problems.thomson.tests.test_verifier::test_bad_number_format_rejected[1]
    PASS problems.thomson.tests.test_verifier::test_bad_number_format_rejected[None]
    PASS problems.thomson.tests.test_verifier::test_bad_number_format_rejected[True]
    PASS problems.thomson.tests.test_verifier::test_bad_number_format_rejected[['1']]
    PASS problems.thomson.tests.test_verifier::test_bad_number_format_rejected[str-121-chars0]
    PASS problems.thomson.tests.test_verifier::test_bad_number_format_rejected[str-121-chars1]
    PASS problems.thomson.tests.test_verifier::test_check_order_shape_then_count_then_format_then_zero_then_duplicate
    PASS problems.thomson.tests.test_verifier::test_longest_allowed_coordinate_is_accepted
    PASS problems.thomson.tests.test_verifier::test_payload_shape_rejected[None]
    PASS problems.thomson.tests.test_verifier::test_payload_shape_rejected[payload1]
    PASS problems.thomson.tests.test_verifier::test_payload_shape_rejected[payload3]
    PASS problems.thomson.tests.test_verifier::test_payload_shape_rejected[payload4]
    PASS problems.thomson.tests.test_verifier::test_payload_shape_rejected[payload5]
    PASS problems.thomson.tests.test_verifier::test_payload_shape_rejected[payload6]
    PASS problems.thomson.tests.test_verifier::test_payload_shape_rejected[payload7]
    PASS problems.thomson.tests.test_verifier::test_payload_shape_rejected[payload8]
    PASS problems.thomson.tests.test_verifier::test_payload_shape_rejected[payload9]
    PASS problems.thomson.tests.test_verifier::test_payload_shape_rejected[points]
    PASS problems.thomson.tests.test_verifier::test_same_direction_rejected_and_reason_names_both_points[exact]
    PASS problems.thomson.tests.test_verifier::test_same_direction_rejected_and_reason_names_both_points[exponents]
    PASS problems.thomson.tests.test_verifier::test_same_direction_rejected_and_reason_names_both_points[extreme-scale]
    PASS problems.thomson.tests.test_verifier::test_same_direction_rejected_and_reason_names_both_points[halves]
    PASS problems.thomson.tests.test_verifier::test_same_direction_rejected_and_reason_names_both_points[large-scale]
    PASS problems.thomson.tests.test_verifier::test_same_direction_rejected_and_reason_names_both_points[negative-axis]
    PASS problems.thomson.tests.test_verifier::test_same_direction_rejected_and_reason_names_both_points[positive-multiple]
    PASS problems.thomson.tests.test_verifier::test_wrong_count_rejected[1-for-2]
    PASS problems.thomson.tests.test_verifier::test_wrong_count_rejected[2-for-3]
    PASS problems.thomson.tests.test_verifier::test_wrong_count_rejected[6-for-4]
    PASS problems.thomson.tests.test_verifier::test_zero_vector_rejected[zero-exponents]
    PASS problems.thomson.tests.test_verifier::test_zero_vector_rejected[zero-spellings]
    PASS problems.thomson.tests.test_verifier::test_zero_vector_rejected[zeros]
    PASS tests.contracts.test_step0_fixtures::test_f1_duplicate_direction_positive_multiple_rejected
    PASS tests.judge.test_judge_numeric::test_invalid_objects_rejected_through_the_runner[exact-duplicate]
    PASS tests.judge.test_judge_numeric::test_invalid_objects_rejected_through_the_runner[positive-multiple]
    PASS tests.judge.test_judge_numeric::test_invalid_objects_rejected_through_the_runner[wrong-count]
    PASS tests.judge.test_judge_numeric::test_invalid_objects_rejected_through_the_runner[zero-vector]
