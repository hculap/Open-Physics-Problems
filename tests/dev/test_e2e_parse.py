"""Offline tests for the e2e driver's parsing (tools/dev/e2e.py), on API JSON and job logs recorded from
the live runs of 2026-11-30 (trimmed to the fields the driver reads)."""
from __future__ import annotations

import io
import subprocess
import json
import sys
import zipfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "dev"))
sys.path.insert(0, str(REPO / "tools"))
import e2e  # noqa: E402
import oppcore as o  # noqa: E402

# Recorded: job 141593702525 (record run 46341384668, job `judge`), first lines of its log.
JUDGE_LOG = """﻿2026-11-30T02:31:32.2484491Z Current runner version: '2.338.2'
2026-11-30T02:31:32.2522220Z ##[group]Runner Image
2026-11-30T02:31:32.2523154Z Image: ubuntu-24.04
2026-11-30T02:31:32.2527421Z ##[endgroup]
2026-11-30T02:31:32.2528574Z ##[group]GITHUB_TOKEN Permissions
2026-11-30T02:31:32.2530964Z Contents: read
2026-11-30T02:31:32.2531568Z Metadata: read
2026-11-30T02:31:32.2532101Z ##[endgroup]
2026-11-30T02:31:32.2535112Z Secret source: Actions
"""

# Recorded: job 141593929869 (`publish / build` of the same run), its reusable-workflow inputs.
BUILD_LOG = """2026-11-30T02:32:15.2177438Z ##[group] Inputs
2026-11-30T02:32:15.2178346Z   main_sha: 40e7d6b483a0f5f5d3424f7a410ae43488dd49ff
2026-11-30T02:32:15.2179642Z   records_sha: 69ce6757cbab220c0ddc153f7e23b33c5fa41324
2026-11-30T02:32:15.2180679Z ##[endgroup]
2026-11-30T02:32:15.2181460Z Complete job name: publish / build
"""

# Recorded: run 46338863798 (`publish / deploy` before any record existed): an empty input.
BUILD_LOG_NO_RECORDS = """2026-11-30T02:07:57.2653651Z ##[group] Inputs
2026-11-30T02:07:57.2654486Z   main_sha: 29d6f7a90dd9193267b599a73eceac17d7fa1cb3
2026-11-30T02:07:57.2655386Z   records_sha:
2026-11-30T02:07:57.2656033Z ##[endgroup]
"""

# Recorded: job 141594006809 (`publish / deploy`), its error lines.
DEPLOY_LOG = """2026-11-30T02:32:28.7644815Z ##[error]deploy: the production environment has no secret(s): NETLIFY_AUTH_TOKEN NETLIFY_SITE_ID. Nothing was deployed. The site artifact of this run was built and uploaded; add the secret(s) to the production environment and re-run this job.
2026-11-30T02:32:28.7655967Z ##[error]Process completed with exit code 1.
"""

HEAD = "0114df014b5f8210304596757fd4893f3c7d04a4"
# Recorded: GET /actions/runs/46340745135/attempts/1/jobs (W1), trimmed.
W1_JOBS = json.loads("""{"jobs":[
{"conclusion":"success","head_sha":"%(h)s","id":141591552824,"name":"gate","run_id":46340745135,"status":"completed"},
{"conclusion":"success","head_sha":"%(h)s","id":141591671174,"name":"numeric-judge","run_id":46340745135,"status":"completed"},
{"conclusion":"skipped","head_sha":"%(h)s","id":141591672661,"name":"decision","run_id":46340745135,"status":"completed"},
{"conclusion":"skipped","head_sha":"%(h)s","id":141591672873,"name":"catalog","run_id":46340745135,"status":"completed"},
{"conclusion":"skipped","head_sha":"%(h)s","id":141591672902,"name":"formal-env-checks","run_id":46340745135,"status":"completed"},
{"conclusion":"skipped","head_sha":"%(h)s","id":141591673093,"name":"lean-judge","run_id":46340745135,"status":"completed"},
{"conclusion":"skipped","head_sha":"%(h)s","id":141591673480,"name":"problem-checks","run_id":46340745135,"status":"completed"},
{"conclusion":"skipped","head_sha":"%(h)s","id":141591673555,"name":"platform-checks","run_id":46340745135,"status":"completed"},
{"conclusion":"success","head_sha":"%(h)s","id":141591762349,"name":"verdict","run_id":46340745135,"status":"completed"}],
"total_count":9}""" % {"h": HEAD})["jobs"]
# Recorded: GET /actions/runs/46340745135/attempts/1, trimmed.
W1_RUN = {"conclusion": "success", "created_at": "2026-11-30T02:25:08Z", "event": "pull_request", "head_sha": HEAD,
          "html_url": "https://github.com/hculap/Open-Physics-Problems/actions/runs/46340745135",
          "id": 46340745135, "path": ".github/workflows/check-pr.yml", "run_attempt": 1, "status": "completed"}


def test_token_permissions_block_from_a_real_judge_log():
    assert e2e.log_group(JUDGE_LOG, "GITHUB_TOKEN Permissions") == ["Contents: read", "Metadata: read"]
    assert e2e.token_permissions(JUDGE_LOG) == {"Contents": "read", "Metadata": "read"}


def test_a_write_scope_in_the_permissions_block_is_reported_as_write():
    log = JUDGE_LOG.replace("Contents: read", "Contents: write")
    assert e2e.token_permissions(log) == {"Contents": "write", "Metadata": "read"}


def test_a_log_without_the_block_yields_no_permissions():
    assert e2e.token_permissions(BUILD_LOG) == {}
    assert e2e.log_group(BUILD_LOG, "GITHUB_TOKEN Permissions") == []


def test_reusable_workflow_inputs_from_real_build_logs():
    assert e2e.workflow_inputs(BUILD_LOG) == {"main_sha": "40e7d6b483a0f5f5d3424f7a410ae43488dd49ff",
                                              "records_sha": "69ce6757cbab220c0ddc153f7e23b33c5fa41324"}
    assert e2e.workflow_inputs(BUILD_LOG_NO_RECORDS) == {"main_sha": "29d6f7a90dd9193267b599a73eceac17d7fa1cb3",
                                                         "records_sha": ""}


def test_error_lines_from_the_real_deploy_log():
    errs = e2e.error_lines(DEPLOY_LOG)
    assert len(errs) == 2 and errs[0].startswith("deploy: the production environment has no secret(s): NETLIFY_AUTH_TOKEN")


def test_route_check_fail_lines_need_a_complete_report():
    log = ("2026-11-30T02:35:20.1Z ## problem checks\n2026-11-30T02:35:20.1Z - `selftest`: specification validates\n"
           "2026-11-30T02:35:20.1Z - FAIL: `selftest` needs an approving review on this head commit from a roster "
           "reviewer with role `scientific`\n")
    assert e2e.report_fail_lines(log) == []      # truncated: no **PASS**/**FAIL** line
    assert e2e.report_fail_lines(log + "2026-11-30T02:35:20.1Z \n2026-11-30T02:35:20.1Z **FAIL**\n") == [
        "`selftest` needs an approving review on this head commit from a roster reviewer with role `scientific`"]


def test_verdict_needs_are_rebuilt_from_the_real_job_conclusions():
    needs = e2e.needs_from_jobs(W1_JOBS)
    assert set(needs) == set(e2e.VERDICT_NEEDS)
    assert needs["gate"]["result"] == needs["numeric-judge"]["result"] == "success"
    assert needs["lean-judge"]["result"] == "skipped"
    # a Lean judge that ran is listed under its reusable-workflow name
    ran = [dict(j, name="lean-judge / lean-judge", conclusion="success") if j["name"] == "lean-judge" else j for j in W1_JOBS]
    assert e2e.needs_from_jobs(ran)["lean-judge"]["result"] == "success"


def test_run_and_job_entries_keep_ids_conclusions_and_head():
    e = e2e.run_entry(W1_RUN, "opened")
    assert (e["id"], e["attempt"], e["workflow"], e["event"], e["head_sha"], e["conclusion"]) == \
        (46340745135, 1, ".github/workflows/check-pr.yml", "pull_request", HEAD, "success")
    js = e2e.job_entries(W1_JOBS, "opened")
    assert [j["name"] for j in js] == sorted(j["name"] for j in W1_JOBS)
    assert e2e.job_by_name(js, "verdict")["id"] == 141591762349


def test_pick_runs_filters_workflow_head_event_and_known_ids():
    other = dict(W1_RUN, id=1, path=".github/workflows/record.yml")
    later = dict(W1_RUN, id=2, created_at="2026-11-30T02:30:00Z")
    elsewhere = dict(W1_RUN, id=3, head_sha="f" * 40)
    runs = [later, other, W1_RUN, elsewhere]
    assert [r["id"] for r in e2e.pick_runs(runs, e2e.CHECK_PR, HEAD, "pull_request")] == [46340745135, 2]
    assert [r["id"] for r in e2e.pick_runs(runs, e2e.CHECK_PR, HEAD, "pull_request", exclude={46340745135})] == [2]
    assert e2e.pick_runs(runs, e2e.CHECK_PR, HEAD, "push") == []


def test_earliest_check_run_counts_only_commits_that_hold_the_blob():
    c1, c2, c3 = "1" * 40, "2" * 40, "3" * 40
    blobs = {c1: None, c2: "b" * 40, c3: "b" * 40}
    runs = {c1: [dict(W1_RUN, head_sha=c1, created_at="2026-11-30T01:00:00Z")],
            c2: [dict(W1_RUN, head_sha=c2, created_at="2026-11-30T02:00:00Z"),
                 dict(W1_RUN, head_sha=c2, created_at="2026-11-30T01:30:00Z", path=e2e.RECORD)],
            c3: [dict(W1_RUN, head_sha=c3, created_at="2026-11-30T03:00:00Z")]}
    first = e2e.earliest_check_run([c1, c2, c3], blobs.get, "b" * 40, lambda c: runs[c])
    assert first == "2026-11-30T02:00:00Z"      # not c1 (no blob), not the record.yml run
    assert e2e.earliest_check_run([c1], blobs.get, "b" * 40, lambda c: runs[c]) is None


def test_deciding_evaluation_is_the_earliest_accepted_record_or_reverify_never_an_audit():
    ev = lambda kind, run, outcome="accepted", cur=True: {"kind": kind, "run_id": run, "outcome": outcome,
                                                          "current_spec": cur, "score": {"lo": run, "hi": run}}
    result = {"evaluations": [ev("audit", "gh-5-1"), ev("reverify", "gh-30-1"), ev("record", "gh-12-1"),
                              ev("record", "gh-9-2", cur=False), ev("record", "gh-11-1", "error")]}
    assert e2e.deciding_evaluation(result)["run_id"] == "gh-12-1"
    assert e2e.deciding_evaluation({"evaluations": [ev("audit", "gh-5-1")]}) is None


def test_results_of_finds_an_instance_in_the_leaderboard():
    lb = {"instances": [{"id": "selftest/n-0002", "results": [{"path": "p", "status": "in-effect"}]},
                        {"id": "selftest/n-0003", "results": []}]}
    assert e2e.results_of(lb, "selftest/n-0002") == [{"path": "p", "status": "in-effect"}]
    assert e2e.results_of(lb, "thomson/n-0010") == []


def test_zip_members_reads_an_artifact_without_extracting_it():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("gate.json", json.dumps({"route": "solution-numeric"}))
        zf.writestr("reports/", "")
        zf.writestr("reports/0.json", "{}")
    assert e2e.zip_members(buf.getvalue()) == {"gate.json": b'{"route": "solution-numeric"}', "reports/0.json": b"{}"}


@pytest.mark.parametrize("name", ["../x.json", "/abs.json", "reports/../../x.json"])
def test_artifact_members_with_unsafe_names_are_refused(tmp_path, name):
    with pytest.raises(RuntimeError, match="unsafe artifact member name"):
        e2e._artifact_dir({name: b"{}"}, tmp_path)


def test_self_test_solution_files_follow_the_contract():
    policy = o.load_path_policy(REPO)
    for inst, pts in e2e.POINTS.items():
        path, data = e2e.numeric_solution("hculap", inst, pts, notes="n", method="m")
        parsed = o.parse_solution_path(path, policy)
        assert parsed and parsed["family"] == "selftest" and parsed["instance"] == inst and parsed["login"] == "hculap"
        assert o.solution_name_ok(path, data)
        doc = o.load_untrusted_json(data, 200000)
        assert o.validate(doc, "solution") == []
        assert o.validate_with(doc["payload"], json.loads((REPO / "problems/selftest/schema.json").read_text())) == []


def test_the_lean_solution_is_the_valid_fixture_with_the_drivers_header():
    text = e2e.lean_solution("r1").decode()
    h = o.parse_lean_header(text, "selftest-lean", "1")
    assert h["agent"] == "opp-e2e-driver-r1"
    assert text.split("-/\n", 1)[1] == (REPO / "tests/lean/valid/Solution.lean").read_text().split("-/\n", 1)[1]


# Recorded: job 141596506454 (`platform-checks`, W3 platform PR #12, run 46342264916), trimmed: the step
# header, one report-shaped block from the unit tests' captured output, a pytest FAILED line, and the
# job's own report.
PLATFORM_LOG = r"""2026-11-30T02:40:13.4533538Z ##[group]Run uv run base/tools/ci.py platform-checks --base base --head head
2026-11-30T02:43:18.8481868Z - \`selftest\`: 4 instance\(s\) get a new spec\_id
2026-11-30T02:43:18.8482313Z - re-verification list: 2 result\(s\), 0 reference\(s\) that become stale
2026-11-30T02:43:18.8482745Z - re-verify selftest/n-0002 problems/selftest/solutions/n-0002/carol/2026-11-20-aa6284f.json
2026-11-30T02:43:18.8483189Z - re-verify selftest/n-0002 problems/selftest/solutions/n-0002/hculap/2026-11-30-c4dc79b.json
2026-11-30T02:43:18.8484041Z - FAIL: \`selftest\`: a hashed input \(schema.json, verifier.py or Challenge.lean, the judge block or instance params\) changed, so \`version\` must increase \(is 2\)
2026-11-30T02:43:18.8484076Z 
2026-11-30T02:43:18.8484214Z **FAIL**
2026-11-30T02:43:18.8484568Z _ test_sandboxed_lean_verify_passes_the_probe_and_hands_over_to_the_lean_judge _
2026-11-30T02:43:18.8484576Z 
2026-11-30T02:43:18.8603027Z FAILED tests/ci/test_routes.py::test_a_verifier_change_without_a_version_bump_fails - AssertionError: ['`selftest`: a hashed input (schema.json, verifier.py or Challenge.lean, the judge block or instance params) changed, so `version` must increase (is 2)']
2026-11-30T02:43:19.5100666Z ## platform checks
2026-11-30T02:43:19.5101010Z 
2026-11-30T02:43:19.5101271Z - byte-compile tools, tests: exit 0
2026-11-30T02:43:19.5102145Z - W6 scan of the PR's workflows \(main's scanner\): exit 0
2026-11-30T02:43:19.5102973Z - FAIL: unit tests: exit 1
2026-11-30T02:43:19.5103655Z - FAIL: site build: exit 1
2026-11-30T02:43:19.5120236Z 
2026-11-30T02:43:19.5143846Z **FAIL**
2026-11-30T02:43:19.5194809Z ##[error]Process completed with exit code 1.
"""

# Recorded: job 141596451786 (`problem-checks`, W3 problem PR #10, run 46342251092), trimmed: its two
# tools/ci.py steps (approvals without tests, then tests without approvals).
PROBLEM_LOG = r"""2026-11-30T02:40:04.3796049Z ##[group]Run uv run base/tools/ci.py problem-checks --base base --head head --out problem-out --no-tests
2026-11-30T02:40:05.4355756Z ## problem checks
2026-11-30T02:40:05.4375893Z 
2026-11-30T02:40:05.4376247Z - \`selftest\`: specification validates \(4 instance\(s\)\)
2026-11-30T02:40:05.4377899Z - \`selftest\`: 4 instance\(s\) get a new spec\_id
2026-11-30T02:40:05.4378259Z - re-verification list: 1 result\(s\), 0 reference\(s\) that become stale
2026-11-30T02:40:05.4378796Z - re-verify selftest/n-0002 problems/selftest/solutions/n-0002/hculap/2026-11-30-c4dc79b.json
2026-11-30T02:40:05.4379384Z - FAIL: \`selftest\` needs an approving review on this head commit from a roster reviewer with role \`scientific\`
2026-11-30T02:40:05.4379743Z 
2026-11-30T02:40:05.4379816Z **FAIL**
2026-11-30T02:40:05.4664867Z ##[group]Run uv run base/tools/ci.py problem-checks --base base --head head --out problem-out --no-approvals
2026-11-30T02:40:06.5857614Z FAILED problems/selftest/tests/test_selftest_family.py::test_verifier_and_schema_are_byte_identical_copies_of_thomson - assert b'# /// scrip...out merging\n' == b'# /// scrip...xit(main())\n'
2026-11-30T02:40:06.6666740Z ## problem checks
2026-11-30T02:40:06.6667368Z 
2026-11-30T02:40:06.6667789Z - \`selftest\`: specification validates \(4 instance\(s\)\)
2026-11-30T02:40:06.6668268Z - \`selftest\`: 4 instance\(s\) get a new spec\_id
2026-11-30T02:40:06.6668773Z - re-verification list: 1 result\(s\), 0 reference\(s\) that become stale
2026-11-30T02:40:06.6669405Z - re-verify selftest/n-0002 problems/selftest/solutions/n-0002/hculap/2026-11-30-c4dc79b.json
2026-11-30T02:40:06.6669980Z - FAIL: \`selftest\`: family tests exit 1
2026-11-30T02:40:06.6670218Z 
2026-11-30T02:40:06.6670305Z **FAIL**
"""


def test_report_fail_lines_read_only_each_steps_own_report():
    # the captured block inside the unit-test output ("version must increase (is 2)") is not the job's report
    assert e2e.report_fail_lines(PLATFORM_LOG) == ["unit tests: exit 1", "site build: exit 1"]
    assert [(b["title"], b["outcome"]) for b in e2e.report_blocks(PLATFORM_LOG)] == [("platform checks", "FAIL")]
    assert e2e.report_fail_lines(PROBLEM_LOG) == [
        "`selftest` needs an approving review on this head commit from a roster reviewer with role `scientific`",
        "`selftest`: family tests exit 1"]


def test_failed_tests_lists_pytest_node_ids():
    assert e2e.failed_tests(PROBLEM_LOG) == [e2e.SELFTEST_COPY_TEST]
    assert e2e.failed_tests(PLATFORM_LOG) == [
        "tests/ci/test_routes.py::test_a_verifier_change_without_a_version_bump_fails"]


def test_w3_expected_red_lines_are_route_specific_and_exact():
    lines = e2e.report_fail_lines(PROBLEM_LOG)
    assert e2e.w3_unexpected("problem", lines, PROBLEM_LOG) == []
    # the same lines on another route are not explained
    assert e2e.w3_unexpected("catalog", lines, PROBLEM_LOG) == lines
    # family tests may fail only on the copy test
    other = PROBLEM_LOG.replace(e2e.SELFTEST_COPY_TEST, "problems/selftest/tests/test_selftest_family.py::test_other")
    assert e2e.w3_unexpected("problem", lines, other) == ["`selftest`: family tests exit 1"]
    # the platform route has no expected red line
    assert e2e.w3_unexpected("platform", e2e.report_fail_lines(PLATFORM_LOG), PLATFORM_LOG) == [
        "unit tests: exit 1", "site build: exit 1"]
    assert e2e.w3_unexpected("decision", ["reviewer `hculap` named in a new entry has not approved this head commit"], "") == []
    assert e2e.w3_unexpected("decision", ["reviewer `hculap` named in a new entry has not approved this head commit; x"], "") != []


def test_unmd_undoes_the_ci_escaping():
    assert e2e.unmd(r"\`selftest\`: 4 instance\(s\) get a new spec\_id") == "`selftest`: 4 instance(s) get a new spec_id"


# Recorded: job 141601664386 (`lean-judge`, lean-judge.yml dispatched on main, run 46343911325), trimmed.
# The workflow passes -v, but the repository's addopts carry -q, so pytest prints the progress line.
W7_LOG = """2026-11-30T03:01:28.1554201Z ##[group]Run uv run pytest tests/lean_judge/hosted_w7.py -v -p no:cacheprovider
2026-11-30T03:01:30.4581570Z platform linux -- Python 3.12.3, pytest-8.3.4, pluggy-1.7.0
2026-11-30T03:05:35.2089373Z tests/lean_judge/hosted_w7.py ...........                                [100%]
2026-11-30T03:05:35.2092195Z ======================== 11 passed in 246.06s (0:04:06) ========================
"""


def test_pytest_outcomes_from_the_real_w7_log():
    res = e2e.pytest_outcomes(W7_LOG)
    assert res["progress"] == "." * 11 and res["counts"] == {"passed": 11} and res["verbose"] == []
    assert res["summary"] == "======================== 11 passed in 246.06s (0:04:06) ========================"


def test_pytest_outcomes_see_a_failure_in_either_form():
    bad = W7_LOG.replace("...........", "....F......").replace("11 passed", "1 failed, 10 passed")
    res = e2e.pytest_outcomes(bad)
    assert res["progress"] == "....F......" and res["counts"] == {"failed": 1, "passed": 10}
    verbose = ("2026-11-30T03:05:35.1Z tests/lean_judge/hosted_w7.py::test_run_lean_on_the_fixtures[valid] PASSED [ 9%]\n"
               "2026-11-30T03:05:35.1Z tests/lean_judge/hosted_w7.py::test_the_time_limit_stops_a_real_run FAILED [18%]\n"
               "2026-11-30T03:05:35.2Z =================== 1 failed, 1 passed, 2 warnings in 3.10s ===================\n")
    res = e2e.pytest_outcomes(verbose)
    assert len(res["verbose"]) == 2 and res["counts"] == {"failed": 1, "passed": 1, "warning": 2}


def test_collected_count_reads_the_collect_only_line():
    out = subprocess.CompletedProcess([], 0, stdout=b"tests/lean_judge/hosted_w7.py: 11\n", stderr=b"")
    assert e2e.collected_count(REPO, run=lambda cmd, cwd: out) == 11
    fail = subprocess.CompletedProcess([], 2, stdout=b"ERROR collecting\n", stderr=b"")
    assert e2e.collected_count(REPO, run=lambda cmd, cwd: fail) is None


def test_the_hosted_w7_file_collects_in_this_tree():
    assert (e2e.collected_count(REPO) or 0) >= 6


# Recorded: job 141605979648 (`platform-checks`, W3 platform PR #32, run 46345240626), two of its 22
# progress lines (`pytest -q` under addopts `-q`: no file names).
PLATFORM_PROGRESS = """2026-11-30T03:11:18.0722356Z ....................F................................................... [ 36%]
2026-11-30T03:12:04.9679622Z ......................................................F................. [ 68%]
"""


def test_progress_lines_are_read_without_file_names():
    lines = e2e.progress_lines(PLATFORM_PROGRESS)
    assert [len(c) for _, c in lines] == [72, 72]
    assert lines[1][0].startswith("2026-11-30T03:12:04.9679622Z ")
    assert e2e.progress_lines(W7_LOG) == []      # a line with a file name is another format


def test_progress_is_attributed_by_position_only_when_the_counts_match():
    lines = e2e.progress_lines(PLATFORM_PROGRESS)
    ids = [f"tests/a/test_x.py::t{i}" for i in range(144)]
    ids[20] = "tests/cli/test_c2_lean_sandbox.py::test_sandboxed"
    ids[72 + 54] = "tests/judge/test_purity_sandbox.py::test_verifier_runs"
    ids[72 + 55], ids[72 + 56] = f"{e2e.TIMING_FILE}::t[10]", f"{e2e.TIMING_FILE}::t[400]"
    att = e2e.attribute_progress(ids, lines, e2e.TIMING_FILE)
    assert att["total"] == 144 and [(t["id"], t["outcome"], t["index"]) for t in att["tests"]] == [
        (f"{e2e.TIMING_FILE}::t[10]", ".", 127), (f"{e2e.TIMING_FILE}::t[400]", ".", 128)]
    assert att["tests"][0]["log_line"] == lines[1][0]
    every = e2e.attribute_progress(ids, lines, "")["tests"]
    assert [t["id"] for t in every if t["outcome"] == "F"] == [ids[20], ids[126]]
    assert e2e.attribute_progress(ids[:-1], lines, e2e.TIMING_FILE) is None


def test_collected_ids_keep_the_run_order():
    out = subprocess.CompletedProcess([], 0, stdout=(b"tests/b/test_b.py::t1\ntests/a/test_a.py::t2[x y]\n\n"
                                                     b"2 tests collected in 0.1s\n"), stderr=b"")
    assert e2e.collected_ids(REPO, run=lambda cmd, cwd: out) == ["tests/b/test_b.py::t1", "tests/a/test_a.py::t2[x y]"]
    assert e2e.collected_ids(REPO, run=lambda cmd, cwd: subprocess.CompletedProcess([], 2, b"", b"")) is None
