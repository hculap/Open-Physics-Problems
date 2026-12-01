# N1: Scoring is right (exact configurations N=2,3,4,6; enclosures contain 1/2, sqrt3, 3sqrt6/2, 6sqrt2+3/2)

- status: **PASS**
- detail: 14 tests marked N1 passed; 6 required present
- where: local
- subject: `sha256:38b707de3b6866938e26d9a861eaa2d6c3a7d2360b48fdcf008b4be0918c6d37`
- raw log with commit and timestamp: [run.log](run.log)

## Commands

- `uv run pytest -m N1 -p no:cacheprovider --junitxml=<tmp> -q tests/judge problems/thomson/tests problems/selftest/tests tests/contracts/test_step0_fixtures.py` → exit 0

## GitHub runs

- none

## Evidence

    PASS problems.thomson.tests.test_verifier::test_closed_forms_agree_with_the_independent_bracket_engine
    PASS problems.thomson.tests.test_verifier::test_exact_configuration_enclosure_contains_exact_energy[2]
    PASS problems.thomson.tests.test_verifier::test_exact_configuration_enclosure_contains_exact_energy[3]
    PASS problems.thomson.tests.test_verifier::test_exact_configuration_enclosure_contains_exact_energy[4]
    PASS problems.thomson.tests.test_verifier::test_exact_configuration_enclosure_contains_exact_energy[6]
    PASS problems.thomson.tests.test_verifier::test_scaled_non_unit_inputs_give_the_same_enclosure[2]
    PASS problems.thomson.tests.test_verifier::test_scaled_non_unit_inputs_give_the_same_enclosure[3]
    PASS problems.thomson.tests.test_verifier::test_scaled_non_unit_inputs_give_the_same_enclosure[4]
    PASS problems.thomson.tests.test_verifier::test_scaled_non_unit_inputs_give_the_same_enclosure[6]
    PASS problems.thomson.tests.test_verifier::test_score_strings_round_outward_with_30_fraction_digits
    PASS tests.judge.test_judge_numeric::test_starter_example_accepted_with_the_exact_energy[2]
    PASS tests.judge.test_judge_numeric::test_starter_example_accepted_with_the_exact_energy[3]
    PASS tests.judge.test_judge_numeric::test_starter_example_accepted_with_the_exact_energy[4]
    PASS tests.judge.test_judge_numeric::test_starter_example_accepted_with_the_exact_energy[6]
