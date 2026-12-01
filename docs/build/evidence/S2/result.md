# S2: The landing delivers (3 viewports, animates, reduced motion still, complete without JS, no console errors, no third-party requests, AA)

- status: **PASS**
- detail: 34 tests marked S2 passed; 7 required present
- where: local
- subject: `sha256:38b707de3b6866938e26d9a861eaa2d6c3a7d2360b48fdcf008b4be0918c6d37`
- raw log with commit and timestamp: [run.log](run.log)

## Commands

- `uv run pytest -m S2 -p no:cacheprovider --junitxml=<tmp> -q tests/landing` → exit 0

## GitHub runs

- none

## Evidence

    PASS tests.landing.test_content::test_add_section_covers_a_problem_a_verifier_and_a_lean_statement
    PASS tests.landing.test_content::test_all_ten_fields_follow_the_tiles_with_published_instance_counts
    PASS tests.landing.test_content::test_footer_links_github_names_licenses_and_disclaims_affiliation
    PASS tests.landing.test_content::test_hero_counters_are_the_index_counts_with_families_and_instances_apart
    PASS tests.landing.test_content::test_hero_has_the_prd_headline_and_one_supporting_line
    PASS tests.landing.test_content::test_how_it_works_has_three_steps_in_order
    PASS tests.landing.test_content::test_sections_follow_the_prd_order
    PASS tests.landing.test_content::test_six_group_tiles_with_real_family_and_instance_counts
    PASS tests.landing.test_content::test_two_tracks_and_the_no_verifier_rule
    PASS tests.landing.test_idea::test_section_00_comes_between_the_hero_and_01
    PASS tests.landing.test_idea::test_section_00_lays_out_at_every_width
    PASS tests.landing.test_polish::test_agent_line_url_never_wraps_or_breaks
    PASS tests.landing.test_polish::test_calm_zone_has_no_notch_and_no_gap_between_lines
    PASS tests.landing.test_polish::test_counters_are_all_links_with_larger_numerals
    PASS tests.landing.test_polish::test_counters_stay_on_one_row_at_every_width
    PASS tests.landing.test_polish::test_grid_fades_smoothly_into_the_calm_zone
    PASS tests.landing.test_polish::test_no_field_above_the_headline
    PASS tests.landing.test_s2::test_calm_zone_keeps_the_hero_text_clear
    PASS tests.landing.test_s2::test_canvas_animates_between_two_frames
    PASS tests.landing.test_s2::test_canvas_is_full_width_behind_the_hero
    PASS tests.landing.test_s2::test_canvas_takes_no_pointer_events_from_content
    PASS tests.landing.test_s2::test_copy_control_puts_exactly_the_agent_line_on_the_clipboard
    PASS tests.landing.test_s2::test_default_variant_is_the_critics_first_choice
    PASS tests.landing.test_s2::test_each_bg_parameter_selects_its_variant_and_they_differ
    PASS tests.landing.test_s2::test_every_visible_text_reaches_aa_contrast
    PASS tests.landing.test_s2::test_hero_is_left_aligned_on_one_edge
    PASS tests.landing.test_s2::test_light_theme_paper_and_ink
    PASS tests.landing.test_s2::test_no_console_errors
    PASS tests.landing.test_s2::test_no_third_party_requests
    PASS tests.landing.test_s2::test_one_headline_one_supporting_line_and_three_counters
    PASS tests.landing.test_s2::test_page_is_complete_with_javascript_off
    PASS tests.landing.test_s2::test_reduced_motion_gives_one_still_seeded_frame
    PASS tests.landing.test_s2::test_screenshots_at_three_viewports_for_every_variant
    PASS tests.landing.test_s2::test_whole_hero_is_visible_without_scrolling
