# W4: No free pass (skipped, cancelled or wrong-revision judge run fails verdict)

- status: **PASS**
- detail: skipped, cancelled and wrong-revision judge runs each failed verdict (live, and replayed on real artifacts)
- where: mixed
- subject: `sha256:38b707de3b6866938e26d9a861eaa2d6c3a7d2360b48fdcf008b4be0918c6d37`
- raw log with commit and timestamp: [run.log](run.log)

## Commands

- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/runs/46531143234/attempts/1 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46531143234/attempts/1/jobs?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/runs/46531325408/attempts/1 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46531325408/attempts/1/jobs?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/runs/46531513817/attempts/1 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46531513817/attempts/1/jobs?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46531325408/artifacts?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/artifacts/15431272064/zip -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46531143234/artifacts?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/artifacts/15431167163/zip -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46531325408/artifacts?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/artifacts/15432870272/zip -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/jobs/142246006273/logs -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `uv run <tmp> verdict --gate <tmp> --reports <tmp>` → exit 1
- `uv run <tmp> verdict --gate <tmp> --reports <tmp>` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/runs/46526216197/attempts/1 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46526216197/attempts/1/jobs?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/runs/46526363385/attempts/1 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46526363385/attempts/1/jobs?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/runs/46528499758/attempts/1 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46528499758/attempts/1/jobs?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/runs/46528633887/attempts/1 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46528633887/attempts/1/jobs?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/runs/46528773685/attempts/1 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46528773685/attempts/1/jobs?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/runs/46529004511/attempts/1 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46529004511/attempts/1/jobs?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/runs/46530922096/attempts/1 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46530922096/attempts/1/jobs?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `uv run pytest -m W4 -p no:cacheprovider --junitxml=<tmp> -q tests/ci` → exit 0

## GitHub runs

- https://github.com/hculap/Open-Physics-Problems/actions/runs/46531143234
- https://github.com/hculap/Open-Physics-Problems/actions/runs/46531325408
- https://github.com/hculap/Open-Physics-Problems/actions/runs/46531513817
- https://github.com/hculap/Open-Physics-Problems/actions/runs/46526216197
- https://github.com/hculap/Open-Physics-Problems/actions/runs/46526363385
- https://github.com/hculap/Open-Physics-Problems/actions/runs/46528499758
- https://github.com/hculap/Open-Physics-Problems/actions/runs/46528633887
- https://github.com/hculap/Open-Physics-Problems/actions/runs/46528773685
- https://github.com/hculap/Open-Physics-Problems/actions/runs/46529004511
- https://github.com/hculap/Open-Physics-Problems/actions/runs/46530922096

## Evidence

    w4: evidence bound to main 8570ab0924cea783720c22fa81f234d2bb01f51b, trusted_sha256 equals the current tree
    run 46531143234/1 (A-opened): .github/workflows/check-pr.yml pull_request on 5ec230897ca319c17e3ce28a61e45720168bcc87 concluded success (recorded success)
    run 46531325408/1 (B-synchronize): .github/workflows/check-pr.yml pull_request on ef8dba6949abe0abbb99cd9ddcf067fda5fc110e concluded success (recorded success)
    run 46531513817/1 (C0-synchronize-cancelled): .github/workflows/check-pr.yml pull_request on 77779664505c51e2b26e2d8f5389c8647b963872 concluded cancelled (recorded cancelled)
    w4: re-fetched 3 run(s) and 33 job(s) by id
    A-opened: verdict success
    B-synchronize: verdict success
    cancelled numeric judge (run 46531513817): numeric-judge cancelled, verdict failure
    B-synchronize verdict job 142246006273: OPP_NEEDS read from its log equals the recorded needs
    replay with revision A's judge report: exit 1: **FAIL**: the \`numeric-judge\` report judged another revision
    control replay with revision B's own report: exit 0
    lean: evidence bound to main 8570ab0924cea783720c22fa81f234d2bb01f51b, trusted_sha256 equals the current tree
    run 46526216197/1 (1-opened-unlabelled): .github/workflows/check-pr.yml pull_request on a5c94b24c3996fef2bf81de7dab041303aab7eab concluded failure (recorded failure)
    run 46526363385/1 (2-judge-label-rev1): .github/workflows/check-pr.yml pull_request on a5c94b24c3996fef2bf81de7dab041303aab7eab concluded success (recorded success)
    run 46528499758/1 (3-synchronize-rev2): .github/workflows/check-pr.yml pull_request on 7c49061f0c0d1a9cd261d72ae465ff6fad5002b2 concluded failure (recorded failure)
    run 46528633887/1 (4-other-label-rev2): .github/workflows/check-pr.yml pull_request on 7c49061f0c0d1a9cd261d72ae465ff6fad5002b2 concluded failure (recorded failure)
    run 46528773685/1 (5-judge-label-cancelled): .github/workflows/check-pr.yml pull_request on 7c49061f0c0d1a9cd261d72ae465ff6fad5002b2 concluded cancelled (recorded cancelled)
    run 46529004511/1 (6-judge-label-rev2): .github/workflows/check-pr.yml pull_request on 7c49061f0c0d1a9cd261d72ae465ff6fad5002b2 concluded success (recorded success)
    run 46530922096/1 (7-other-label-after-judge): .github/workflows/check-pr.yml pull_request on 7c49061f0c0d1a9cd261d72ae465ff6fad5002b2 concluded success (recorded success)
    lean: re-fetched 7 run(s) and 77 job(s) by id
    skipped Lean judge (1-opened-unlabelled): lean-judge skipped, verdict failure
    wrong revision: the only judge success is on revision 1 (4-other-label-rev2): lean-judge skipped, verdict failure
    cancelled Lean judge (5-judge-label-cancelled): lean-judge cancelled, verdict failure
    the judge success that step 4 must not reuse exists on revision 1
    unit: PASS tests.ci.test_security::test_a_review_on_a_head_with_999_runs_stays_within_the_lookup_budget[0-True]
    unit: PASS tests.ci.test_security::test_a_review_on_a_head_with_999_runs_stays_within_the_lookup_budget[4-True]
    unit: PASS tests.ci.test_security::test_a_review_on_a_head_with_999_runs_stays_within_the_lookup_budget[5-False]
    unit: PASS tests.ci.test_security::test_a_review_on_a_head_with_999_runs_stays_within_the_lookup_budget[998-False]
    unit: PASS tests.ci.test_security::test_a_review_on_a_head_with_999_runs_stays_within_the_lookup_budget[None-False]
    unit: PASS tests.ci.test_verdict::test_a_judge_report_that_differs_fails[change0-judged another revision]
    unit: PASS tests.ci.test_verdict::test_a_judge_report_that_differs_fails[change1-judged a different file]
    unit: PASS tests.ci.test_verdict::test_a_judge_report_that_differs_fails[change2-is not a opp-judge-numeric/1 pr-check]
    unit: PASS tests.ci.test_verdict::test_a_judge_report_that_differs_fails[change3-is not a opp-judge-numeric/1 pr-check]
    unit: PASS tests.ci.test_verdict::test_a_judge_report_that_differs_fails[change4-the judge outcome is rejected (schema)]
    unit: PASS tests.ci.test_verdict::test_a_judge_report_that_differs_fails[change5-the judge outcome is error]
    unit: PASS tests.ci.test_verdict::test_a_judge_report_that_differs_fails[change6-does not validate]
    unit: PASS tests.ci.test_verdict::test_a_passed_solution_gate_without_a_file_identity_or_binding_output_fails_as_incomplete[head_sha]
    unit: PASS tests.ci.test_verdict::test_a_passed_solution_gate_without_a_file_identity_or_binding_output_fails_as_incomplete[judge]
    unit: PASS tests.ci.test_verdict::test_a_passed_solution_gate_without_a_file_identity_or_binding_output_fails_as_incomplete[main_sha]
    unit: PASS tests.ci.test_verdict::test_a_passed_solution_gate_without_a_file_identity_or_binding_output_fails_as_incomplete[path]
    unit: PASS tests.ci.test_verdict::test_a_passed_solution_gate_without_a_file_identity_or_binding_output_fails_as_incomplete[problem_id]
    unit: PASS tests.ci.test_verdict::test_a_passed_solution_gate_without_a_file_identity_or_binding_output_fails_as_incomplete[sha256]
    unit: PASS tests.ci.test_verdict::test_a_push_or_a_judge_label_never_reuses_an_earlier_run[pull_request-labeled-judge]
    unit: PASS tests.ci.test_verdict::test_a_push_or_a_judge_label_never_reuses_an_earlier_run[pull_request-synchronize-None]
    unit: PASS tests.ci.test_verdict::test_a_review_or_other_label_accepts_an_earlier_lean_judge_success_on_the_same_head[pull_request-labeled-needs-review]
    unit: PASS tests.ci.test_verdict::test_a_review_or_other_label_accepts_an_earlier_lean_judge_success_on_the_same_head[pull_request_review-submitted-None]
    unit: PASS tests.ci.test_verdict::test_a_solution_gate_that_failed_early_keeps_its_own_reason
    unit: PASS tests.ci.test_verdict::test_a_solution_route_whose_hash_output_is_absent_still_fails
    unit: PASS tests.ci.test_verdict::test_a_solution_route_without_a_report_head_or_hash_fails
    unit: PASS tests.ci.test_verdict::test_a_union_route_needs_every_requirement
    unit: PASS tests.ci.test_verdict::test_an_earlier_lean_judge_result_counts_only_when_every_check_matches[corrupt-second-report]
    unit: PASS tests.ci.test_verdict::test_an_earlier_lean_judge_result_counts_only_when_every_check_matches[expired-report]
    unit: PASS tests.ci.test_verdict::test_an_earlier_lean_judge_result_counts_only_when_every_check_matches[foreign-artifact-url]
    unit: PASS tests.ci.test_verdict::test_an_earlier_lean_judge_result_counts_only_when_every_check_matches[gate-failed]
    unit: PASS tests.ci.test_verdict::test_an_earlier_lean_judge_result_counts_only_when_every_check_matches[gate-job-failed]
    unit: PASS tests.ci.test_verdict::test_an_earlier_lean_judge_result_counts_only_when_every_check_matches[gate-other-file]
    unit: PASS tests.ci.test_verdict::test_an_earlier_lean_judge_result_counts_only_when_every_check_matches[gate-other-head]
    unit: PASS tests.ci.test_verdict::test_an_earlier_lean_judge_result_counts_only_when_every_check_matches[gate-other-pr]
    unit: PASS tests.ci.test_verdict::test_an_earlier_lean_judge_result_counts_only_when_every_check_matches[gate-other-route]
    unit: PASS tests.ci.test_verdict::test_an_earlier_lean_judge_result_counts_only_when_every_check_matches[judge-failed]
    unit: PASS tests.ci.test_verdict::test_an_earlier_lean_judge_result_counts_only_when_every_check_matches[no-gate-artifact]
    unit: PASS tests.ci.test_verdict::test_an_earlier_lean_judge_result_counts_only_when_every_check_matches[no-lean-judge-job]
    unit: PASS tests.ci.test_verdict::test_an_earlier_lean_judge_result_counts_only_when_every_check_matches[numeric-runner]
    unit: PASS tests.ci.test_verdict::test_an_earlier_lean_judge_result_counts_only_when_every_check_matches[other-file]
    unit: PASS tests.ci.test_verdict::test_an_earlier_lean_judge_result_counts_only_when_every_check_matches[other-head]
    unit: PASS tests.ci.test_verdict::test_an_earlier_lean_judge_result_counts_only_when_every_check_matches[other-path]
    unit: PASS tests.ci.test_verdict::test_an_earlier_lean_judge_result_counts_only_when_every_check_matches[other-workflow]
    unit: PASS tests.ci.test_verdict::test_an_earlier_lean_judge_result_counts_only_when_every_check_matches[push-event]
    unit: PASS tests.ci.test_verdict::test_an_earlier_lean_judge_result_counts_only_when_every_check_matches[rejected]
    unit: PASS tests.ci.test_verdict::test_an_earlier_lean_judge_result_counts_only_when_every_check_matches[run-of-another-pr]
    unit: PASS tests.ci.test_verdict::test_an_earlier_lean_judge_result_counts_only_when_every_check_matches[two-gate-artifacts]
    unit: PASS tests.ci.test_verdict::test_an_earlier_lean_judge_result_counts_only_when_every_check_matches[two-reports]
    unit: PASS tests.ci.test_verdict::test_each_route_passes_only_with_every_requirement[catalog]
    unit: PASS tests.ci.test_verdict::test_each_route_passes_only_with_every_requirement[decision]
    unit: PASS tests.ci.test_verdict::test_each_route_passes_only_with_every_requirement[formal-env]
    unit: PASS tests.ci.test_verdict::test_each_route_passes_only_with_every_requirement[platform]
    unit: PASS tests.ci.test_verdict::test_each_route_passes_only_with_every_requirement[problem]
    unit: PASS tests.ci.test_verdict::test_each_route_passes_only_with_every_requirement[solution-formal]
    unit: PASS tests.ci.test_verdict::test_each_route_passes_only_with_every_requirement[solution-numeric]
    unit: PASS tests.ci.test_verdict::test_no_route_or_an_unknown_route_fails[None-the gate produced no route]
    unit: PASS tests.ci.test_verdict::test_no_route_or_an_unknown_route_fails[routes0-the gate produced no route]
    unit: PASS tests.ci.test_verdict::test_no_route_or_an_unknown_route_fails[routes2-unknown route(s): invalid]
    unit: PASS tests.ci.test_verdict::test_no_route_or_an_unknown_route_fails[routes3-unknown route(s): mixed-solution]
    unit: PASS tests.ci.test_verdict::test_no_route_or_an_unknown_route_fails[routes4-a solution route cannot be combined with another route]
    unit: PASS tests.ci.test_verdict::test_the_decision_names_every_fault_of_a_judge_report
    unit: PASS tests.ci.test_verdict::test_the_decision_names_every_required_job_that_did_not_pass
    unit: PASS tests.ci.test_verdict::test_the_verdict_job_fails_closed[gate-failed]
    unit: PASS tests.ci.test_verdict::test_the_verdict_job_fails_closed[gate-other-head]
    unit: PASS tests.ci.test_verdict::test_the_verdict_job_fails_closed[judge-cancelled]
    unit: PASS tests.ci.test_verdict::test_the_verdict_job_fails_closed[judge-skipped]
    unit: PASS tests.ci.test_verdict::test_the_verdict_job_fails_closed[no-gate]
    unit: PASS tests.ci.test_verdict::test_the_verdict_job_fails_closed[no-needs]
    unit: PASS tests.ci.test_verdict::test_the_verdict_job_fails_closed[no-report]
    unit: PASS tests.ci.test_verdict::test_the_verdict_job_fails_closed[other-path]
    unit: PASS tests.ci.test_verdict::test_the_verdict_job_fails_closed[two-reports]
    unit: PASS tests.ci.test_verdict::test_the_verdict_job_passes_and_writes_the_required_checks
    unit: PASS tests.ci.test_workflows::test_verdict_always_runs_and_needs_every_job
