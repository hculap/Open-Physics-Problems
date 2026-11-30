# N3: Closeness is not equality (antipodal, close-but-distinct, one real inconclusive)

- status: **PASS**
- detail: 15 tests marked N3 passed; 5 required present
- where: local
- subject: `sha256:57e24f1fa16d23f63dcafd94469c6ddf16256d387e5cf25af8ffcd5b1485bf5b`
- raw log with commit and timestamp: [run.log](run.log)

## Commands

- `uv run pytest -m N3 -p no:cacheprovider --junitxml=<tmp> -q tests/judge problems/thomson/tests problems/selftest/tests` → exit 0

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
    PASS tests.judge.test_judge_numeric::test_close_pair_accepted_at_a_higher_rung_through_the_runner[1e-70]
    PASS tests.judge.test_judge_numeric::test_close_pair_accepted_at_a_higher_rung_through_the_runner[f2b-1e-50]
    PASS tests.judge.test_judge_numeric::test_f2_close_pair_inconclusive_through_the_runner
