# N6: The comparison policy (just inside/outside margin; platform record without literature claim)

- status: **PASS**
- detail: 2 tests marked N6 passed; 2 required present
- where: local
- subject: `sha256:858632ee39903185d8e247c58a6345a404f72050e00e725335403fe2302f0925`
- raw log with commit and timestamp: [run.log](run.log)

## Commands

- `uv run pytest -m N6 -p no:cacheprovider --junitxml=<tmp> -q tests/index tests/contracts/test_step0_fixtures.py tests/fixtures/step0` → exit 0

## GitHub runs

- none

## Evidence

    PASS tests.index.test_replay::test_beats_the_recomputed_reference_not_the_published_value_platform_record_without_literature_claim
    PASS tests.index.test_replay::test_results_just_inside_and_just_outside_the_margin
