# N8: Baselines are real (re-fetched from source; date, decimals, uncertainty basis present)

- status: **PASS**
- detail: every baseline re-fetched from its source and matched; date, decimals and basis checked
- where: local
- subject: `sha256:5773b61aefc0d4b2b3b132c37f426a30735fca483157f5b0035de1694c00f372`
- raw log with commit and timestamp: [run.log](run.log)

## Commands

- `uv run pytest -m N8 -p no:cacheprovider --junitxml=<tmp> -q tests/thomson problems` → exit 0
- `uv run tools/dev/baselines.py --verify` → exit 0

## GitHub runs

- none

## Evidence

    unit: PASS problems.selftest.tests.test_selftest_family::test_baseline_is_the_printed_wikipedia_value_and_brackets_the_exact_energy[n-0002]
    unit: PASS problems.selftest.tests.test_selftest_family::test_baseline_is_the_printed_wikipedia_value_and_brackets_the_exact_energy[n-0003]
    unit: PASS problems.selftest.tests.test_selftest_family::test_baseline_is_the_printed_wikipedia_value_and_brackets_the_exact_energy[n-0004]
    unit: PASS problems.selftest.tests.test_selftest_family::test_baseline_is_the_printed_wikipedia_value_and_brackets_the_exact_energy[n-0006]
    unit: PASS tests.thomson.test_baselines_tool::test_http_get_refuses_anything_but_https
    unit: PASS tests.thomson.test_baselines_tool::test_live_verify_matches_every_published_value
    unit: PASS tests.thomson.test_baselines_tool::test_verify_accepts_a_page_that_prints_every_baseline_value
    unit: PASS tests.thomson.test_baselines_tool::test_verify_checks_decimals_basis_date_and_quote[decimals]
    unit: PASS tests.thomson.test_baselines_tool::test_verify_checks_decimals_basis_date_and_quote[future-date]
    unit: PASS tests.thomson.test_baselines_tool::test_verify_checks_decimals_basis_date_and_quote[half-width]
    unit: PASS tests.thomson.test_baselines_tool::test_verify_checks_decimals_basis_date_and_quote[quote]
    unit: PASS tests.thomson.test_baselines_tool::test_verify_fails_every_baseline_when_the_source_cannot_be_fetched[http-503]
    unit: PASS tests.thomson.test_baselines_tool::test_verify_fails_every_baseline_when_the_source_cannot_be_fetched[network-error]
    unit: PASS tests.thomson.test_baselines_tool::test_verify_fails_on_a_missing_row_and_on_a_duplicated_row
    unit: PASS tests.thomson.test_baselines_tool::test_verify_fails_when_one_digit_of_one_value_changes
    unit: PASS tests.thomson.test_baselines_tool::test_verify_fails_when_the_quote_no_longer_matches_the_printed_row
    unit: PASS tests.thomson.test_baselines_tool::test_verify_fails_when_the_row_links_another_configuration_file
    unit: PASS tests.thomson.test_thomson_family::test_baseline_is_the_printed_ccd_value_with_the_truncation_basis[n-0010]
    unit: PASS tests.thomson.test_thomson_family::test_baseline_is_the_printed_ccd_value_with_the_truncation_basis[n-0032]
    unit: PASS tests.thomson.test_thomson_family::test_baseline_is_the_printed_ccd_value_with_the_truncation_basis[n-0100]
    unit: PASS tests.thomson.test_thomson_family::test_baseline_is_the_printed_ccd_value_with_the_truncation_basis[n-0176]
    unit: PASS tests.thomson.test_thomson_family::test_baseline_is_the_printed_ccd_value_with_the_truncation_basis[n-0200]
    unit: PASS tests.thomson.test_thomson_family::test_baseline_is_the_printed_ccd_value_with_the_truncation_basis[n-0282]
    unit: PASS tests.thomson.test_thomson_family::test_baseline_is_the_printed_ccd_value_with_the_truncation_basis[n-0312]
    unit: PASS tests.thomson.test_thomson_family::test_baseline_is_the_printed_ccd_value_with_the_truncation_basis[n-0400]
    live: OK   selftest/n-0002: 0.500000000 (9 decimals, assumed-rounding ±5e-10, retrieved 2026-11-29) matches https://en.wikipedia.org/wiki/Thomson_problem
    live: OK   selftest/n-0003: 1.732050808 (9 decimals, assumed-rounding ±5e-10, retrieved 2026-11-29) matches https://en.wikipedia.org/wiki/Thomson_problem
    live: OK   selftest/n-0004: 3.674234614 (9 decimals, assumed-rounding ±5e-10, retrieved 2026-11-29) matches https://en.wikipedia.org/wiki/Thomson_problem
    live: OK   selftest/n-0006: 9.985281374 (9 decimals, assumed-rounding ±5e-10, retrieved 2026-11-29) matches https://en.wikipedia.org/wiki/Thomson_problem
    live: OK   thomson/n-0010: 32.7169494 (7 decimals, assumed-truncation ±1e-7, retrieved 2026-11-30) matches https://www-wales.ch.cam.ac.uk/~wales/CCD/Thomson/table.html
    live: OK   thomson/n-0032: 412.2612746 (7 decimals, assumed-truncation ±1e-7, retrieved 2026-11-30) matches https://www-wales.ch.cam.ac.uk/~wales/CCD/Thomson/table.html
    live: OK   thomson/n-0100: 4448.3506343 (7 decimals, assumed-truncation ±1e-7, retrieved 2026-11-30) matches https://www-wales.ch.cam.ac.uk/~wales/CCD/Thomson/table.html
    live: OK   thomson/n-0176: 14199.3547756 (7 decimals, assumed-truncation ±1e-7, retrieved 2026-11-30) matches https://www-wales.ch.cam.ac.uk/~wales/CCD/Thomson/table.html
    live: OK   thomson/n-0200: 18438.8427175 (7 decimals, assumed-truncation ±1e-7, retrieved 2026-11-30) matches https://www-wales.ch.cam.ac.uk/~wales/CCD/Thomson/table.html
    live: OK   thomson/n-0282: 37147.2944184 (7 decimals, assumed-truncation ±1e-7, retrieved 2026-11-30) matches https://www-wales.ch.cam.ac.uk/~wales/CCD/Thomson/table.html
    live: OK   thomson/n-0312: 45629.3138040 (7 decimals, assumed-truncation ±1e-7, retrieved 2026-11-30) matches https://www-wales.ch.cam.ac.uk/~wales/CCD/Thomson/table.html
    live: OK   thomson/n-0400: 75582.4485122 (7 decimals, assumed-truncation ±1e-7, retrieved 2026-11-30) matches https://www-wales.ch.cam.ac.uk/~wales/CCD/Thomson/table.html
    live: VERIFY: 12 matched, 0 failed
