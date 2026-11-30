# I1: The index is reproducible (two builds, identical tables, both commits named)

- status: **FAIL**
- detail: the `records` branch does not exist on origin yet
- where: local
- subject: `sha256:858632ee39903185d8e247c58a6345a404f72050e00e725335403fe2302f0925`
- raw log with commit and timestamp: [run.log](run.log)

## Commands

- `uv run pytest -m I1 -p no:cacheprovider --junitxml=<tmp> -q tests/index tests/contracts/test_step0_fixtures.py tests/fixtures/step0` → exit 0
- `git fetch -q origin +refs/heads/records:refs/remotes/origin/records +refs/heads/main:refs/remotes/origin/main` → exit 128

## GitHub runs

- none

## Evidence

    unit: PASS tests.contracts.test_step0_fixtures::test_f10_index_names_commits_and_is_reproducible
    unit: PASS tests.fixtures.step0.test_fixture_data::test_commit_ids_are_reproducible_and_isolated_from_the_caller
    unit: PASS tests.fixtures.step0.test_fixture_data::test_rerunning_the_generator_reproduces_every_byte
    unit: PASS tests.index.test_build::test_rebuilds_from_the_same_commits_are_byte_identical_and_name_both_commits
    unit: PASS tests.index.test_build::test_without_records_the_index_names_main_and_its_commit_time
