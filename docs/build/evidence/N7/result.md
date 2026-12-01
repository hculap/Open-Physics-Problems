# N7: Enclosures can be trusted (second interval library agrees on every fixture)

- status: **PASS**
- detail: 20 tests marked N7 passed; 3 required present
- where: local
- subject: `sha256:38b707de3b6866938e26d9a861eaa2d6c3a7d2360b48fdcf008b4be0918c6d37`
- raw log with commit and timestamp: [run.log](run.log)

## Commands

- `uv run pytest -m N7 -p no:cacheprovider --junitxml=<tmp> -q tests/judge problems/thomson/tests problems/selftest/tests tests/contracts/test_step0_fixtures.py` → exit 0

## GitHub runs

- none

## Evidence

    PASS tests.judge.test_mpmath_crosscheck::test_both_libraries_certify_a_ladder_step_case_on_the_same_rung[close-rung3]
    PASS tests.judge.test_mpmath_crosscheck::test_both_libraries_certify_a_ladder_step_case_on_the_same_rung[f2b-rung2]
    PASS tests.judge.test_mpmath_crosscheck::test_crosscheck_ladder_is_the_verifier_ladder
    PASS tests.judge.test_mpmath_crosscheck::test_crosscheck_uses_only_basic_interval_operations
    PASS tests.judge.test_mpmath_crosscheck::test_interval_library_decision_is_recorded_and_pinned
    PASS tests.judge.test_mpmath_crosscheck::test_mpmath_cannot_separate_what_arb_leaves_inconclusive[1e-118-longest]
    PASS tests.judge.test_mpmath_crosscheck::test_mpmath_cannot_separate_what_arb_leaves_inconclusive[f2-scaled-first]
    PASS tests.judge.test_mpmath_crosscheck::test_mpmath_cannot_separate_what_arb_leaves_inconclusive[f2]
    PASS tests.judge.test_mpmath_crosscheck::test_mpmath_enclosure_overlaps_arb_and_both_contain_the_exact_value[antipodal-n2]
    PASS tests.judge.test_mpmath_crosscheck::test_mpmath_enclosure_overlaps_arb_and_both_contain_the_exact_value[antipodal-n4]
    PASS tests.judge.test_mpmath_crosscheck::test_mpmath_enclosure_overlaps_arb_and_both_contain_the_exact_value[close-rung3]
    PASS tests.judge.test_mpmath_crosscheck::test_mpmath_enclosure_overlaps_arb_and_both_contain_the_exact_value[exact-n2]
    PASS tests.judge.test_mpmath_crosscheck::test_mpmath_enclosure_overlaps_arb_and_both_contain_the_exact_value[exact-n3]
    PASS tests.judge.test_mpmath_crosscheck::test_mpmath_enclosure_overlaps_arb_and_both_contain_the_exact_value[exact-n4]
    PASS tests.judge.test_mpmath_crosscheck::test_mpmath_enclosure_overlaps_arb_and_both_contain_the_exact_value[exact-n6]
    PASS tests.judge.test_mpmath_crosscheck::test_mpmath_enclosure_overlaps_arb_and_both_contain_the_exact_value[f2b-rung2]
    PASS tests.judge.test_mpmath_crosscheck::test_mpmath_enclosure_overlaps_arb_and_both_contain_the_exact_value[scaled-n2]
    PASS tests.judge.test_mpmath_crosscheck::test_mpmath_enclosure_overlaps_arb_and_both_contain_the_exact_value[scaled-n3]
    PASS tests.judge.test_mpmath_crosscheck::test_mpmath_enclosure_overlaps_arb_and_both_contain_the_exact_value[scaled-n4]
    PASS tests.judge.test_mpmath_crosscheck::test_mpmath_enclosure_overlaps_arb_and_both_contain_the_exact_value[scaled-n6]
