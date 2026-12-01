# S3: It is fast (page weight, script size, frame time, paused when hidden)

- status: **PASS**
- detail: 9 tests marked S3 passed; 4 required present
- where: local
- subject: `sha256:38b707de3b6866938e26d9a861eaa2d6c3a7d2360b48fdcf008b4be0918c6d37`
- raw log with commit and timestamp: [run.log](run.log)

## Commands

- `uv run pytest -m S3 -p no:cacheprovider --junitxml=<tmp> -q tests/landing` → exit 0

## GitHub runs

- none

## Evidence

    PASS tests.landing.test_content::test_field_script_is_at_most_20_kB_gzipped
    PASS tests.landing.test_s3::test_animation_pauses_when_the_hero_is_scrolled_away
    PASS tests.landing.test_s3::test_animation_pauses_while_the_tab_is_hidden
    PASS tests.landing.test_s3::test_landing_loads_at_most_350_kB
    PASS tests.landing.test_s3::test_no_formula_library_is_requested
    PASS tests.landing.test_s3::test_p95_frame_time_under_16_7_ms_at_1440x900_dpr_2
    PASS tests.landing.test_s3::test_script_does_not_block_rendering
    PASS tests.landing.test_s3::test_script_is_at_most_20_kB_gzipped
    PASS tests.landing.test_s3::test_the_landing_loads_exactly_one_script
