# W7: The Lean judge is real (hosted runner: valid accepted, 3 bad rejected, credential unreadable, trusted inputs immutable, times)

- status: **PASS**
- detail: the Lean judge passed its fixtures on a hosted runner and judged a self-test PR through workflow_call
- where: remote
- subject: `sha256:38b707de3b6866938e26d9a861eaa2d6c3a7d2360b48fdcf008b4be0918c6d37`
- raw log with commit and timestamp: [run.log](run.log)

## Commands

- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/runs/46532283263/attempts/1 -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET 'repos/hculap/Open-Physics-Problems/actions/runs/46532283263/attempts/1/jobs?per_page=100&page=1' -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `gh api -X GET repos/hculap/Open-Physics-Problems/actions/jobs/142249067054/logs -H 'X-GitHub-Api-Version: 2022-11-28'` → exit 0
- `uv run --frozen pytest --collect-only -q -p no:cacheprovider -o addopts=--import-mode=importlib tests/lean_judge/hosted_w7.py` → exit 0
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

## GitHub runs

- https://github.com/hculap/Open-Physics-Problems/actions/runs/46532283263
- https://github.com/hculap/Open-Physics-Problems/actions/runs/46526216197
- https://github.com/hculap/Open-Physics-Problems/actions/runs/46526363385
- https://github.com/hculap/Open-Physics-Problems/actions/runs/46528499758
- https://github.com/hculap/Open-Physics-Problems/actions/runs/46528633887
- https://github.com/hculap/Open-Physics-Problems/actions/runs/46528773685
- https://github.com/hculap/Open-Physics-Problems/actions/runs/46529004511
- https://github.com/hculap/Open-Physics-Problems/actions/runs/46530922096

## Evidence

    w7: evidence bound to main c91775122c279bcf3bfd649d15e3835d3f26e679, trusted_sha256 equals the current tree
    run 46532283263/1 (dispatch-fixtures): .github/workflows/lean-judge.yml workflow_dispatch on c91775122c279bcf3bfd649d15e3835d3f26e679 concluded success (recorded success)
    w7: re-fetched 1 run(s) and 1 job(s) by id
    lean-judge.yml dispatched on main (fixture mode): job 142249067054 success
    tests/lean_judge/hosted_w7.py: 11 test(s) collected in this tree, 11 with exactly one PASSED line in the job log; the log says '======================== 11 passed in 330.53s (0:05:30) ========================'
    log: tests/lean_judge/hosted_w7.py::test_the_pinned_environment_is_in_place PASSED [  9%]
    log: tests/lean_judge/hosted_w7.py::test_run_lean_on_the_fixtures[valid] PASSED [ 18%]
    log: tests/lean_judge/hosted_w7.py::test_run_lean_on_the_fixtures[changed-statement] PASSED [ 27%]
    log: tests/lean_judge/hosted_w7.py::test_run_lean_on_the_fixtures[forbidden-axiom] PASSED [ 36%]
    log: tests/lean_judge/hosted_w7.py::test_run_lean_on_the_fixtures[incomplete-proof] PASSED [ 45%]
    log: tests/lean_judge/hosted_w7.py::test_run_lean_on_the_fixtures[hostile] PASSED [ 54%]
    log: tests/lean_judge/hosted_w7.py::test_the_comparator_also_rejects_what_the_gate_stops[forbidden-axiom-error: Illegal axiom detected: 'OpenPhysicsProblems.Warmup.hoLengthSqAxiom'] PASSED [ 63%]
    log: tests/lean_judge/hosted_w7.py::test_the_comparator_also_rejects_what_the_gate_stops[incomplete-proof-error: Illegal axiom detected: 'sorryAx'] PASSED [ 72%]
    log: tests/lean_judge/hosted_w7.py::test_hostile_build_time_code_is_contained PASSED [ 81%]
    log: tests/lean_judge/hosted_w7.py::test_the_time_limit_stops_a_real_run PASSED [ 90%]
    log: tests/lean_judge/hosted_w7.py::test_the_targets_hand_off_on_the_runner PASSED [100%]
    lean: evidence bound to main 8570ab0924cea783720c22fa81f234d2bb01f51b, trusted_sha256 equals the current tree
    run 46526216197/1 (1-opened-unlabelled): .github/workflows/check-pr.yml pull_request on a5c94b24c3996fef2bf81de7dab041303aab7eab concluded failure (recorded failure)
    run 46526363385/1 (2-judge-label-rev1): .github/workflows/check-pr.yml pull_request on a5c94b24c3996fef2bf81de7dab041303aab7eab concluded success (recorded success)
    run 46528499758/1 (3-synchronize-rev2): .github/workflows/check-pr.yml pull_request on 7c49061f0c0d1a9cd261d72ae465ff6fad5002b2 concluded failure (recorded failure)
    run 46528633887/1 (4-other-label-rev2): .github/workflows/check-pr.yml pull_request on 7c49061f0c0d1a9cd261d72ae465ff6fad5002b2 concluded failure (recorded failure)
    run 46528773685/1 (5-judge-label-cancelled): .github/workflows/check-pr.yml pull_request on 7c49061f0c0d1a9cd261d72ae465ff6fad5002b2 concluded cancelled (recorded cancelled)
    run 46529004511/1 (6-judge-label-rev2): .github/workflows/check-pr.yml pull_request on 7c49061f0c0d1a9cd261d72ae465ff6fad5002b2 concluded success (recorded success)
    run 46530922096/1 (7-other-label-after-judge): .github/workflows/check-pr.yml pull_request on 7c49061f0c0d1a9cd261d72ae465ff6fad5002b2 concluded success (recorded success)
    lean: re-fetched 7 run(s) and 77 job(s) by id
    workflow_call path (2-judge-label-rev1): lean-judge / lean-judge success
    workflow_call path (6-judge-label-rev2): lean-judge / lean-judge success
