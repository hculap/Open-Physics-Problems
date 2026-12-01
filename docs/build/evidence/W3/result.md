# W3: The routes (catalog, decision, verifier, formal/, platform; mixed fails with split message)

- status: **PASS**
- detail: each PR took its own route and failed only on the listed expected red lines (missing approvals, the self-test copy test); the mixed PR failed with the split message
- where: remote
- subject: `sha256:38b707de3b6866938e26d9a861eaa2d6c3a7d2360b48fdcf008b4be0918c6d37`
- raw log with commit and timestamp: [run.log](run.log)

## Commands

- `uv run pytest -m W3 -p no:cacheprovider --junitxml=<tmp> -q tests/contracts/test_step0_fixtures.py tests/ci` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/runs/46522172908/attempts/1 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46522172908/attempts/1/jobs?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/runs/46522188207/attempts/1 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46522188207/attempts/1/jobs?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/runs/46522200195/attempts/1 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46522200195/attempts/1/jobs?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/runs/46522214974/attempts/1 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46522214974/attempts/1/jobs?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/runs/46522226921/attempts/1 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46522226921/attempts/1/jobs?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/runs/46522241764/attempts/1 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46522241764/attempts/1/jobs?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46522172908/artifacts?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/artifacts/15428315694/zip -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46522188207/artifacts?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/artifacts/15427582922/zip -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/jobs/142213938699/logs -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/jobs/142213800771/logs -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46522214974/artifacts?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/artifacts/15428117305/zip -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/jobs/142222281211/logs -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/jobs/142213878778/logs -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46522241764/artifacts?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/artifacts/15428610575/zip -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46522226921/artifacts?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/artifacts/15428107302/zip -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46522200195/artifacts?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/artifacts/15428525559/zip -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/jobs/142213938077/logs -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/jobs/142213790023/logs -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/jobs/142213790273/logs -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/jobs/142213917500/logs -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0

## GitHub runs

- https://github.com/hculap/Open-Physics-Problems/actions/runs/46522172908
- https://github.com/hculap/Open-Physics-Problems/actions/runs/46522188207
- https://github.com/hculap/Open-Physics-Problems/actions/runs/46522200195
- https://github.com/hculap/Open-Physics-Problems/actions/runs/46522214974
- https://github.com/hculap/Open-Physics-Problems/actions/runs/46522226921
- https://github.com/hculap/Open-Physics-Problems/actions/runs/46522241764

## Evidence

    unit: PASS tests.ci.test_gate::test_a_file_under_solutions_with_a_bad_name_is_invalid[problems/selftest/solutions/n-0002/al_ice/2026-11-20-0000000.json]
    unit: PASS tests.ci.test_gate::test_a_file_under_solutions_with_a_bad_name_is_invalid[problems/selftest/solutions/n-0002/alice/2026-11-20-abc.json]
    unit: PASS tests.ci.test_gate::test_a_file_under_solutions_with_a_bad_name_is_invalid[problems/selftest/solutions/n-0002/alice/solution.json]
    unit: PASS tests.ci.test_gate::test_a_file_under_solutions_with_a_bad_name_is_invalid[problems/selftest/solutions/v1/alice.lean]
    unit: PASS tests.ci.test_gate::test_a_merged_solution_is_immutable[delete]
    unit: PASS tests.ci.test_gate::test_a_merged_solution_is_immutable[modify]
    unit: PASS tests.ci.test_gate::test_a_solution_with_any_other_change_fails_with_the_split_message[lean]
    unit: PASS tests.ci.test_gate::test_a_solution_with_any_other_change_fails_with_the_split_message[numeric]
    unit: PASS tests.ci.test_gate::test_a_solution_with_any_other_change_fails_with_the_split_message[other]
    unit: PASS tests.ci.test_gate::test_non_solution_routes[files0-route0]
    unit: PASS tests.ci.test_gate::test_non_solution_routes[files1-route1]
    unit: PASS tests.ci.test_gate::test_non_solution_routes[files2-route2]
    unit: PASS tests.ci.test_gate::test_non_solution_routes[files3-route3]
    unit: PASS tests.ci.test_gate::test_non_solution_routes[files4-route4]
    unit: PASS tests.ci.test_gate::test_non_solution_routes[files5-route5]
    unit: PASS tests.ci.test_gate::test_numeric_solution_passes_the_gate_and_hands_off_its_bytes
    unit: PASS tests.ci.test_routes::test_a_numeric_family_change_needs_a_scientific_approval_on_the_head_commit[approvers0-False]
    unit: PASS tests.ci.test_routes::test_a_numeric_family_change_needs_a_scientific_approval_on_the_head_commit[approvers1-True]
    unit: PASS tests.ci.test_routes::test_a_numeric_family_change_needs_a_scientific_approval_on_the_head_commit[approvers2-False]
    unit: PASS tests.ci.test_routes::test_a_valid_catalog_entry_passes
    unit: PASS tests.ci.test_routes::test_a_valid_decision_passes
    unit: PASS tests.ci.test_routes::test_a_verifier_change_without_a_version_bump_fails
    unit: PASS tests.ci.test_routes::test_a_versioned_verifier_change_passes_and_lists_every_result_to_reverify
    unit: PASS tests.ci.test_routes::test_catalog_readme_routes_as_platform[entry-only]
    unit: PASS tests.ci.test_routes::test_catalog_readme_routes_as_platform[lowercase-name]
    unit: PASS tests.ci.test_routes::test_catalog_readme_routes_as_platform[readme-and-entry]
    unit: PASS tests.ci.test_routes::test_catalog_readme_routes_as_platform[readme-deleted]
    unit: PASS tests.ci.test_routes::test_catalog_readme_routes_as_platform[readme-only]
    unit: PASS tests.ci.test_routes::test_catalog_readme_routes_as_platform[readme-prefix]
    unit: PASS tests.ci.test_routes::test_catalog_refusals[files0-None-catalog/a.yaml: id 'b' does not match the file name]
    unit: PASS tests.ci.test_routes::test_catalog_refusals[files1-None-catalog/a.yaml: schema: sources/0: 'http://example.org/x' does not match]
    unit: PASS tests.ci.test_routes::test_catalog_refusals[files10-None-catalog/a.yaml: status resolved needs a status_note that says why]
    unit: PASS tests.ci.test_routes::test_catalog_refusals[files11-None-catalog/sub: folders are not allowed in catalog/]
    unit: PASS tests.ci.test_routes::test_catalog_refusals[files12-None-catalog/a.yaml: duplicate YAML key 'id']
    unit: PASS tests.ci.test_routes::test_catalog_refusals[files2-None-catalog/a.yaml: a source must not carry user information]
    unit: PASS tests.ci.test_routes::test_catalog_refusals[files3-None-catalog/a.yaml: a source must name a dotted host name]
    unit: PASS tests.ci.test_routes::test_catalog_refusals[files4-None-catalog/a.yaml: schema: kind: 'unverifiable' was expected]
    unit: PASS tests.ci.test_routes::test_catalog_refusals[files5-None-catalog/a.yaml: schema: <root>: 'title' is a required property]
    unit: PASS tests.ci.test_routes::test_catalog_refusals[files6-None-why-83-bytes-41980e4879]
    unit: PASS tests.ci.test_routes::test_catalog_refusals[files7-None-catalog/a.yaml: the source 'https://example.org/x' is listed twice]
    unit: PASS tests.ci.test_routes::test_catalog_refusals[files8-None-catalog/a.yaml: added_by must be a GitHub login]
    unit: PASS tests.ci.test_routes::test_catalog_refusals[files9-None-catalog/a.yaml: status_checked 2999-01-01 is in the future]
    unit: PASS tests.ci.test_routes::test_decisions_are_append_only
    unit: PASS tests.ci.test_routes::test_platform_checks_scan_the_pr_workflows_with_mains_scanner[None-True]
    unit: PASS tests.ci.test_routes::test_platform_checks_scan_the_pr_workflows_with_mains_scanner[workflow-163-bytes-078bedb428-False]
    unit: PASS tests.ci.test_routes::test_the_catalog_route_reports_exactly_what_the_catalog_checker_reports[files0-None-catalog/a.yaml: id 'b' does not match the file name]
    unit: PASS tests.ci.test_routes::test_the_catalog_route_reports_exactly_what_the_catalog_checker_reports[files1-None-catalog/a.yaml: schema: sources/0: 'http://example.org/x' does not match]
    unit: PASS tests.ci.test_routes::test_the_catalog_route_reports_exactly_what_the_catalog_checker_reports[files10-None-catalog/a.yaml: status resolved needs a status_note that says why]
    unit: PASS tests.ci.test_routes::test_the_catalog_route_reports_exactly_what_the_catalog_checker_reports[files11-None-catalog/sub: folders are not allowed in catalog/]
    unit: PASS tests.ci.test_routes::test_the_catalog_route_reports_exactly_what_the_catalog_checker_reports[files12-None-catalog/a.yaml: duplicate YAML key 'id']
    unit: PASS tests.ci.test_routes::test_the_catalog_route_reports_exactly_what_the_catalog_checker_reports[files2-None-catalog/a.yaml: a source must not carry user information]
    unit: PASS tests.ci.test_routes::test_the_catalog_route_reports_exactly_what_the_catalog_checker_reports[files3-None-catalog/a.yaml: a source must name a dotted host name]
    unit: PASS tests.ci.test_routes::test_the_catalog_route_reports_exactly_what_the_catalog_checker_reports[files4-None-catalog/a.yaml: schema: kind: 'unverifiable' was expected]
    unit: PASS tests.ci.test_routes::test_the_catalog_route_reports_exactly_what_the_catalog_checker_reports[files5-None-catalog/a.yaml: schema: <root>: 'title' is a required property]
    unit: PASS tests.ci.test_routes::test_the_catalog_route_reports_exactly_what_the_catalog_checker_reports[files6-None-why-83-bytes-41980e4879]
    unit: PASS tests.ci.test_routes::test_the_catalog_route_reports_exactly_what_the_catalog_checker_reports[files7-None-catalog/a.yaml: the source 'https://example.org/x' is listed twice]
    unit: PASS tests.ci.test_routes::test_the_catalog_route_reports_exactly_what_the_catalog_checker_reports[files8-None-catalog/a.yaml: added_by must be a GitHub login]
    unit: PASS tests.ci.test_routes::test_the_catalog_route_reports_exactly_what_the_catalog_checker_reports[files9-None-catalog/a.yaml: status_checked 2999-01-01 is in the future]
    unit: PASS tests.ci.test_verdict::test_a_gate_output_that_is_never_empty_still_fails_closed_when_absent[ok]
    unit: PASS tests.ci.test_verdict::test_a_gate_output_that_is_never_empty_still_fails_closed_when_absent[route]
    unit: PASS tests.ci.test_verdict::test_a_gate_output_that_is_never_empty_still_fails_closed_when_absent[routes]
    unit: PASS tests.ci.test_verdict::test_a_non_solution_route_passes_when_github_leaves_the_empty_outputs_out[catalog-jobs0]
    unit: PASS tests.ci.test_verdict::test_a_non_solution_route_passes_when_github_leaves_the_empty_outputs_out[decision-jobs1]
    unit: PASS tests.ci.test_verdict::test_a_non_solution_route_passes_when_github_leaves_the_empty_outputs_out[formal-env-jobs4]
    unit: PASS tests.ci.test_verdict::test_a_non_solution_route_passes_when_github_leaves_the_empty_outputs_out[platform-jobs2]
    unit: PASS tests.ci.test_verdict::test_a_non_solution_route_passes_when_github_leaves_the_empty_outputs_out[problem-jobs3]
    unit: PASS tests.ci.test_verdict::test_a_route_red_by_design_still_shows_a_second_error[artifact-differs]
    unit: PASS tests.ci.test_verdict::test_a_route_red_by_design_still_shows_a_second_error[gate-failed]
    unit: PASS tests.ci.test_verdict::test_a_route_red_by_design_still_shows_a_second_error[other-revision]
    unit: PASS tests.ci.test_verdict::test_an_absent_judge_or_main_sha_fails_even_where_the_artifact_agrees[judge-artifact0]
    unit: PASS tests.ci.test_verdict::test_an_absent_judge_or_main_sha_fails_even_where_the_artifact_agrees[main_sha-artifact1]
    unit: PASS tests.ci.test_verdict::test_w3_reads_every_reason_on_the_line_the_verdict_prints
    unit: PASS tests.contracts.test_step0_fixtures::test_f9_catalog_and_decision_routes[catalog/new-entry.yaml-catalog]
    unit: PASS tests.contracts.test_step0_fixtures::test_f9_catalog_and_decision_routes[decisions/catalog/dark-matter.yaml-decision]
    unit: PASS tests.contracts.test_step0_fixtures::test_f9_catalog_and_decision_routes[decisions/selftest/family.yaml-decision]
    unit: PASS tests.contracts.test_step0_fixtures::test_f9_catalog_and_decision_routes[path-95-bytes-f796718b75-decision]
    w3: evidence bound to main 8570ab0924cea783720c22fa81f234d2bb01f51b, trusted_sha256 equals the current tree
    run 46522172908/1 (catalog-opened): .github/workflows/check-pr.yml pull_request on fd6ddd254efb1a6c19f03d45b61f6409d797b093 concluded success (recorded success)
    run 46522188207/1 (decision-opened): .github/workflows/check-pr.yml pull_request on 07ce17c72ba14bbf09f6f73fe744162e96313007 concluded failure (recorded failure)
    run 46522200195/1 (problem-opened): .github/workflows/check-pr.yml pull_request on 64e12e6a1edf5a2fc236c2e88ff467467648fa1a concluded failure (recorded failure)
    run 46522214974/1 (formal-env-opened): .github/workflows/check-pr.yml pull_request on 1138d92e08a07a3eee1f208425adac8403285c64 concluded failure (recorded failure)
    run 46522226921/1 (platform-opened): .github/workflows/check-pr.yml pull_request on f2d3d3ea589d2134d3aeeab20b0e4c23c2dcf8c0 concluded success (recorded success)
    run 46522241764/1 (mixed-solution-opened): .github/workflows/check-pr.yml pull_request on 0a58c981b96fef2fabf789f8cc8abf9c82145a9e concluded failure (recorded failure)
    w3: re-fetched 6 run(s) and 66 job(s) by id
    PRs for ['catalog', 'decision', 'formal-env', 'mixed-solution', 'platform', 'problem']
    catalog PR #96 (catalog/kochen-specker-3d-minimum.yaml): routes ['catalog'], catalog success, others skipped; verdict success
    catalog PR #96: verdict success follows its route jobs
    decision PR #97 (decisions/selftest/n-0002/18d4430e07ea2d7bb872c2ea5139c45972558d5a1f3217ac05ea9ad26deefb5b.yaml): routes ['decision'], decision failure, others skipped; verdict failure
    decision PR #97: verdict failure follows its route jobs
    decision PR #97 run 46522188207 decision job 142213800771: red only for reasons outside the route (1 expected line(s))
    formal-env PR #99 (formal/lakefile.toml): routes ['formal-env'], formal-env-approvals failure, formal-env-checks success, others skipped; verdict failure
    formal-env PR #99: verdict failure follows its route jobs
    formal-env PR #99 run 46522214974 formal-env-approvals job 142213878778: red only for reasons outside the route (1 expected line(s))
    mixed PR #101: gate mixed-solution ok False, message is the policy's split message: True
    mixed PR #101: gate failure, verdict failure, every route job skipped
    platform PR #100 (docs/build/LATER.md): routes ['platform'], platform-checks success, others skipped; verdict success
    platform PR #100: verdict success follows its route jobs
    problem PR #98 (problems/selftest/problem.yaml, problems/selftest/verifier.py): routes ['problem'], problem-approvals failure, problem-tests failure, others skipped; verdict failure
    problem PR #98: verdict failure follows its route jobs
    problem PR #98 run 46522200195 problem-approvals job 142213790023: red only for reasons outside the route (1 expected line(s))
    problem PR #98 run 46522200195 problem-tests job 142213790273: red only for reasons outside the route (1 expected line(s))
    R-B-54: platform-checks job 142213917500 at f2d3d3ea589d: PASSED tests/judge/test_timing.py::test_instance_verifies_within_the_budget[10] | PASSED tests/judge/test_timing.py::test_instance_verifies_within_the_budget[400]; all passed by name; printed: N = 10: accepted in 0.121 s (budget 300 s) | N = 400: accepted in 0.247 s (budget 300 s)
