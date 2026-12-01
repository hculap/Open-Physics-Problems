# I1: The index is reproducible (two builds, identical tables, both commits named)

- status: **PASS**
- detail: unit tests pass; two real builds from origin/main and origin/records are byte-identical and name both commits
- where: local
- subject: `sha256:38b707de3b6866938e26d9a861eaa2d6c3a7d2360b48fdcf008b4be0918c6d37`
- raw log with commit and timestamp: [run.log](run.log)

## Commands

- `uv run pytest -m I1 -p no:cacheprovider --junitxml=<tmp> -q tests/index tests/contracts/test_step0_fixtures.py tests/fixtures/step0` → exit 0
- `git fetch -q origin +refs/heads/records:refs/remotes/origin/records +refs/heads/main:refs/remotes/origin/main` → exit 0
- `git worktree add -q --detach <tmp> origin/main` → exit 0
- `git worktree add -q --detach <tmp> origin/records` → exit 0
- `uv run tools/build_index.py --main <tmp> --records <tmp> --out <tmp>` → exit 0
- `uv run tools/build_index.py --main <tmp> --records <tmp> --out <tmp>` → exit 0
- `git rev-parse origin/main` → exit 0
- `git rev-parse origin/records` → exit 0
- `git worktree remove --force <tmp>` → exit 0
- `git worktree remove --force <tmp>` → exit 0

## GitHub runs

- none

## Evidence

    unit: PASS tests.contracts.test_step0_fixtures::test_f10_index_names_commits_and_is_reproducible
    unit: PASS tests.fixtures.step0.test_fixture_data::test_commit_ids_are_reproducible_and_isolated_from_the_caller
    unit: PASS tests.fixtures.step0.test_fixture_data::test_rerunning_the_generator_reproduces_every_byte
    unit: PASS tests.index.test_build::test_rebuilds_from_the_same_commits_are_byte_identical_and_name_both_commits
    unit: PASS tests.index.test_build::test_without_records_the_index_names_main_and_its_commit_time
    main a5ea46171acfedffd32bc529e59f7e35ad477559, records a7ef00219a4551efa972a91a2c4d3b0cad71a247
    leaderboard names main_sha a5ea46171acfedffd32bc529e59f7e35ad477559, records_sha a7ef00219a4551efa972a91a2c4d3b0cad71a247
    problems.json: build 1 == build 2: True (41284 bytes)
    leaderboard.json: build 1 == build 2: True (40132 bytes)
    feed.xml: build 1 == build 2: True (2936 bytes)
