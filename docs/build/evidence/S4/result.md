# S4: Published data is consistent (links resolve, join.txt == AGENTS.md, JSON and feed validate, drafts outside counters)

- status: **PASS**
- detail: links, join.txt, JSON, feed and draft exclusion hold on fixtures and on the real build
- where: local
- subject: `sha256:38b707de3b6866938e26d9a861eaa2d6c3a7d2360b48fdcf008b4be0918c6d37`
- raw log with commit and timestamp: [run.log](run.log)

## Commands

- `uv run pytest -m S4 -p no:cacheprovider --junitxml=<tmp> -q tests/site` → exit 0
- `git worktree add -q --detach <tmp> HEAD` → exit 0
- `git fetch -q origin +refs/heads/records:refs/remotes/origin/records` → exit 0
- `git worktree add -q --detach <tmp> origin/records` → exit 0
- `git remote get-url origin` → exit 0
- `uv run tools/ci.py pending-snapshot --base <tmp> --out <tmp>` → exit 0
- `uv run tools/build_index.py --main <tmp> --out <tmp> --records <tmp> --pending <tmp>` → exit 0
- `uv run tools/build_site.py --main <tmp> --index <tmp> --out <tmp>` → exit 0
- `git worktree prune` → exit 0

## GitHub runs

- none

## Evidence

    unit: PASS tests.site.test_launch_shape::test_launch_shape_builds_and_links_resolve
    unit: PASS tests.site.test_launch_shape::test_launch_shape_builds_every_selftest_page_and_links_none
    unit: PASS tests.site.test_launch_shape::test_launch_shape_shows_empty_states_and_zero_counts
    unit: PASS tests.site.test_refusals::test_refuses_a_feed_built_for_another_address[None-/p/fixture-alpha/-which is not relative]
    unit: PASS tests.site.test_refusals::test_refuses_a_feed_built_for_another_address[None-https://example.invalid/opp-site/p/fixture-alpha/-which is not relative \\(no --base-url was given\\)]
    unit: PASS tests.site.test_refusals::test_refuses_a_feed_built_for_another_address[https://second.invalid/-https://example.invalid/opp-site/p/fixture-alpha/-which is not under --base-url https://second\\.invalid/]
    unit: PASS tests.site.test_refusals::test_refuses_a_feed_link_to_a_page_that_is_not_built
    unit: PASS tests.site.test_refusals::test_refuses_a_feed_that_links_a_selftest_page
    unit: PASS tests.site.test_s4_site::test_crawl_from_root_reaches_every_public_page_and_no_selftest_page
    unit: PASS tests.site.test_s4_site::test_drafts_are_outside_every_counter_and_only_in_the_draft_queue
    unit: PASS tests.site.test_s4_site::test_every_internal_link_and_anchor_resolves
    unit: PASS tests.site.test_s4_site::test_every_problem_page_bundle_action_resolves_to_a_zip
    unit: PASS tests.site.test_s4_site::test_feed_is_the_atom_feed_that_build_index_writes
    unit: PASS tests.site.test_s4_site::test_gate_7_every_published_entry_has_a_source_link_and_a_report_link
    unit: PASS tests.site.test_s4_site::test_join_txt_is_byte_identical_to_agents_md
    unit: PASS tests.site.test_s4_site::test_no_page_or_feed_names_a_selftest_page
    unit: PASS tests.site.test_s4_site::test_no_person_profile_page_or_link
    unit: PASS tests.site.test_s4_site::test_no_root_absolute_link_so_any_base_path_works
    unit: PASS tests.site.test_s4_site::test_pending_review_page_lists_the_open_prs_of_published_problems
    unit: PASS tests.site.test_s4_site::test_served_json_validates_and_is_the_index_copy[leaderboard.json-leaderboard]
    unit: PASS tests.site.test_s4_site::test_served_json_validates_and_is_the_index_copy[pending.json-pending]
    unit: PASS tests.site.test_s4_site::test_served_json_validates_and_is_the_index_copy[problems.json-problems-index]
    unit: PASS tests.site.test_s4_site::test_the_landing_lists_the_same_open_prs_as_the_pending_page
    real build: records branch present: True
    real build: pending-snapshot exit 0
    real build: build_site exit 0; wall time under 300 s: True
    real build: pages built: 55
    real /join.txt equals AGENTS.md: True
