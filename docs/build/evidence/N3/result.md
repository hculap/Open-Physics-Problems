# N3: Closeness is not equality (antipodal, close-but-distinct, one real inconclusive)

- status: **PASS**
- detail: 17 tests marked N3 passed; 7 required present
- where: local
- subject: `sha256:38b707de3b6866938e26d9a861eaa2d6c3a7d2360b48fdcf008b4be0918c6d37`
- raw log with commit and timestamp: [run.log](run.log)

## Commands

- `uv run pytest -m N3 -p no:cacheprovider --junitxml=<tmp> -q tests/judge problems/thomson/tests problems/selftest/tests tests/contracts/test_step0_fixtures.py` → exit 0

## GitHub runs

- none

## Evidence

    PASS problems.thomson.tests.test_verifier::test_antipodal_pair_inside_a_larger_configuration
    PASS problems.thomson.tests.test_verifier::test_antipodal_pair_is_two_points[axis]
    PASS problems.thomson.tests.test_verifier::test_antipodal_pair_is_two_points[extreme-scale]
    PASS problems.thomson.tests.test_verifier::test_antipodal_pair_is_two_points[scaled]
    PASS problems.thomson.tests.test_verifier::test_close_but_distinct_pair_accepted_at_a_higher_rung[1e-70-rung3]
    PASS problems.thomson.tests.test_verifier::test_close_but_distinct_pair_accepted_at_a_higher_rung[f2b-1e-50-rung2]
    PASS problems.thomson.tests.test_verifier::test_ladder_is_a_module_constant_that_places_the_fixtures_on_their_rungs
    PASS problems.thomson.tests.test_verifier::test_pair_below_the_last_rung_is_inconclusive_never_a_duplicate[1e-118-longest]
    PASS problems.thomson.tests.test_verifier::test_pair_below_the_last_rung_is_inconclusive_never_a_duplicate[1e-78]
    PASS problems.thomson.tests.test_verifier::test_pair_below_the_last_rung_is_inconclusive_never_a_duplicate[1e-80]
    PASS problems.thomson.tests.test_verifier::test_pair_below_the_last_rung_is_inconclusive_never_a_duplicate[f2-1e-100]
    PASS problems.thomson.tests.test_verifier::test_pair_below_the_last_rung_is_inconclusive_never_a_duplicate[f2-scaled-first]
    PASS tests.contracts.test_step0_fixtures::test_f2_close_distinct_directions_inconclusive
    PASS tests.contracts.test_step0_fixtures::test_f2b_ladder_step_then_accepted
    PASS tests.judge.test_judge_numeric::test_close_pair_accepted_at_a_higher_rung_through_the_runner[1e-70]
    PASS tests.judge.test_judge_numeric::test_close_pair_accepted_at_a_higher_rung_through_the_runner[f2b-1e-50]
    PASS tests.judge.test_judge_numeric::test_f2_close_pair_inconclusive_through_the_runner
