# I2: Credit does not depend on review order (and the tie-break)

- status: **PASS**
- detail: 4 tests marked I2 passed; 3 required present
- where: local
- subject: `sha256:38b707de3b6866938e26d9a861eaa2d6c3a7d2360b48fdcf008b4be0918c6d37`
- raw log with commit and timestamp: [run.log](run.log)

## Commands

- `uv run pytest -m I2 -p no:cacheprovider --junitxml=<tmp> -q tests/index tests/contracts/test_step0_fixtures.py tests/fixtures/step0` → exit 0

## GitHub runs

- none

## Evidence

    PASS tests.contracts.test_step0_fixtures::test_f8_review_order_does_not_change_credit
    PASS tests.index.test_replay::test_credit_is_the_same_whichever_result_was_recorded_first
    PASS tests.index.test_replay::test_review_order_does_not_change_credit
    PASS tests.index.test_replay::test_tie_break_lower_pr_number_then_smaller_submission_hash
