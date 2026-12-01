# N6: The comparison policy (just inside/outside margin; platform record without literature claim)

- status: **PASS**
- detail: 3 tests marked N6 passed; 3 required present
- where: local
- subject: `sha256:38b707de3b6866938e26d9a861eaa2d6c3a7d2360b48fdcf008b4be0918c6d37`
- raw log with commit and timestamp: [run.log](run.log)

## Commands

- `uv run pytest -m N6 -p no:cacheprovider --junitxml=<tmp> -q tests/index tests/contracts/test_step0_fixtures.py tests/fixtures/step0` → exit 0

## GitHub runs

- none

## Evidence

    PASS tests.contracts.test_step0_fixtures::test_f3_platform_record_without_literature_claim
    PASS tests.index.test_replay::test_beats_the_recomputed_reference_not_the_published_value_platform_record_without_literature_claim
    PASS tests.index.test_replay::test_results_just_inside_and_just_outside_the_margin
