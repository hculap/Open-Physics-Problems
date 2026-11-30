"""Offline tests for the e2e driver's parsing (tools/dev/e2e.py), on API JSON and job logs recorded from
the live runs of 2026-11-30 (trimmed to the fields the driver reads). Fixtures that are not recorded
from a hosted run say so where they are defined."""
from __future__ import annotations

import io
import subprocess
import json
import re
import sys
import zipfile
from pathlib import Path

import pytest
import yaml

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
# The listing above predates SEC-01, when one `problem-checks` job checked a problem PR. Adapted by hand
# to check-pr's current job names (no hosted run of the split jobs exists yet): the skipped
# `problem-checks` entry becomes the two skipped jobs it was split into. Replace with a recorded
# listing when the scenarios are re-recorded.
W1_JOBS_SPLIT = [j for j in W1_JOBS if j["name"] != "problem-checks"] + [
    dict(next(j for j in W1_JOBS if j["name"] == "problem-checks"), name=n) for n in ("problem-approvals", "problem-tests")]
# Adapted by hand the same way for E2E-03: the formal-env route gained a skipped `formal-env-approvals`
# job beside `formal-env-checks` (no hosted run of it exists yet). Replace with a recorded listing.
W1_JOBS_SPLIT += [dict(next(j for j in W1_JOBS if j["name"] == "formal-env-checks"), name="formal-env-approvals")]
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
    needs = e2e.needs_from_jobs(W1_JOBS_SPLIT)
    assert set(needs) == set(e2e.VERDICT_NEEDS)
    assert needs["gate"]["result"] == needs["numeric-judge"]["result"] == "success"
    assert needs["lean-judge"]["result"] == needs["problem-approvals"]["result"] == needs["problem-tests"]["result"] == "skipped"
    # a Lean judge that ran is listed under its reusable-workflow name
    ran = [dict(j, name="lean-judge / lean-judge", conclusion="success") if j["name"] == "lean-judge" else j
           for j in W1_JOBS_SPLIT]
    assert e2e.needs_from_jobs(ran)["lean-judge"]["result"] == "success"
    # the pre-SEC-01 listing lacks both problem jobs
    assert not {"problem-approvals", "problem-tests"} & set(e2e.needs_from_jobs(W1_JOBS))


def test_the_driver_names_the_jobs_check_pr_defines():
    wf = (REPO / ".github/workflows/check-pr.yml").read_text(encoding="utf-8")
    jobs = set(re.findall(r"^  ([a-z][a-z-]*):\n", wf.split("\njobs:\n", 1)[1], re.M))
    needs = re.search(r"^  verdict:\n    needs: \[([^\]]*)\]", wf, re.M).group(1)
    assert sorted(n.strip() for n in needs.split(",")) == sorted(e2e.VERDICT_NEEDS)
    assert set(e2e.route_job_names()) <= jobs and len(e2e.route_job_names()) == len(set(e2e.route_job_names()))
    assert e2e.ROUTE_JOBS["problem"] == ("problem-approvals", "problem-tests")
    assert {j for j, _, _ in e2e.W3_EXPECTED_RED} <= set(e2e.route_job_names())


def test_the_needs_parser_reads_the_header_of_check_prs_own_verdict_step():
    # Not recorded from a hosted run: the step header GitHub prints, built from check-pr.yml's verdict
    # step (its `run:` and env block) in the layout of VERDICT_LOG below, and fed to the driver's parser.
    wf = yaml.safe_load((REPO / ".github/workflows/check-pr.yml").read_text(encoding="utf-8"))
    steps = [s for s in wf["jobs"]["verdict"]["steps"] if "OPP_NEEDS" in (s.get("env") or {})]
    assert len(steps) == 1 and steps[0]["env"]["OPP_NEEDS"] == "${{ toJSON(needs) }}"
    step, ts = steps[0], "2026-11-30T03:39:31.6369394Z "
    payload = {n: {"result": "success", "outputs": {"route": "platform"} if n == "gate" else {}}
               for n in e2e.VERDICT_NEEDS}
    env = [f"{ts}  UV_PYTHON_INSTALL_DIR: /home/runner/work/_temp/uv-python-dir"]
    for k in step["env"]:
        if k == "OPP_NEEDS":
            body = json.dumps(payload, indent=2).splitlines()
            env += [f"{ts}  {k}: {body[0]}", *body[1:]]
        else:
            env.append(f"{ts}  {k}: ***")
    first = step["run"].splitlines()[0]
    header = [f"{ts}##[group]Run {first}", f"{ts}\x1b[36;1m{first}\x1b[0m", f"{ts}shell: /usr/bin/bash -e {{0}}",
              f"{ts}env:", *env, f"{ts}##[endgroup]", f"{ts}## verdict"]
    assert e2e.needs_from_verdict_log("\n".join(header) + "\n") == payload


# Recorded: job 141616098173 (`verdict`, W3 platform PR, run 46348053647), the env block of its
# `ci.py verdict` step: GitHub prints OPP_NEEDS pretty-printed, continuation lines without timestamps.
# This run predates SEC-01 (one `problem-checks` job, three gate outputs), so its keys are the old ones.
VERDICT_LOG = """2026-11-30T03:39:31.6369394Z ##[group]Run uv run base/tools/ci.py verdict --gate gate --reports reports
2026-11-30T03:39:31.6370020Z \x1b[36;1muv run base/tools/ci.py verdict --gate gate --reports reports\x1b[0m
2026-11-30T03:39:31.6416117Z shell: /usr/bin/bash -e {0}
2026-11-30T03:39:31.6440142Z env:
2026-11-30T03:39:31.6440791Z   UV_PYTHON_INSTALL_DIR: /home/runner/work/_temp/uv-python-dir
2026-11-30T03:39:31.6444098Z   OPP_NEEDS: {
  "gate": {
    "result": "success",
    "outputs": {
      "route": "platform",
      "routes": "[\\"platform\\"]",
      "judge": "none"
    }
  },
  "numeric-judge": {
    "result": "skipped",
    "outputs": {}
  },
  "lean-judge": {
    "result": "skipped",
    "outputs": {}
  },
  "problem-checks": {
    "result": "skipped",
    "outputs": {}
  },
  "formal-env-checks": {
    "result": "skipped",
    "outputs": {}
  },
  "catalog": {
    "result": "skipped",
    "outputs": {}
  },
  "decision": {
    "result": "skipped",
    "outputs": {}
  },
  "platform-checks": {
    "result": "failure",
    "outputs": {}
  }
}
2026-11-30T03:39:31.6451920Z   GH_TOKEN: ***
2026-11-30T03:39:31.6452347Z ##[endgroup]
2026-11-30T03:39:32.1297842Z ## verdict
"""


def test_needs_are_read_from_the_verdict_steps_env_block():
    needs = e2e.needs_from_verdict_log(VERDICT_LOG)
    assert needs["gate"] == {"result": "success",
                             "outputs": {"route": "platform", "routes": '["platform"]', "judge": "none"}}
    assert needs["platform-checks"] == {"result": "failure", "outputs": {}}
    assert len(needs) == 8 and "GH_TOKEN" not in json.dumps(needs)
    # no verdict step, an unparsable block, a block outside the verdict step: nothing
    assert e2e.needs_from_verdict_log(VERDICT_LOG.replace("ci.py verdict", "ci.py gate")) is None
    assert e2e.needs_from_verdict_log(VERDICT_LOG.replace('"result": "failure",', '"result": "failure"')) is None
    assert e2e.needs_from_verdict_log(VERDICT_LOG.replace("  OPP_NEEDS: {", "  OTHER: {")) is None


def test_recorded_needs_must_match_the_runs_jobs_and_carry_the_gate_outputs():
    old = e2e.needs_from_verdict_log(VERDICT_LOG)
    plat = [dict(j, conclusion="failure" if j["name"] == "platform-checks" else
                 "skipped" if j["name"] not in ("gate", "verdict") else j["conclusion"]) for j in W1_JOBS_SPLIT]
    # the recorded pre-SEC-01 needs name `problem-checks`, not the two jobs check-pr has now
    assert not e2e.needs_match_jobs(old, plat)
    split = {k: v for k, v in old.items() if k != "problem-checks"}
    split.update({"problem-approvals": {"result": "skipped", "outputs": {}},
                  "problem-tests": {"result": "skipped", "outputs": {}},
                  "formal-env-approvals": {"result": "skipped", "outputs": {}}})
    assert e2e.needs_match_jobs(split, plat)
    assert not e2e.needs_match_jobs(dict(split, gate={"result": "success", "outputs": {}}), plat)
    assert not e2e.needs_match_jobs(dict(split, catalog={"result": "success", "outputs": {}}), plat)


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
# Since SEC-01 each of the two steps above is the only ci.py step of its own job, with the same
# command: `problem-approvals` runs the first (--no-tests), `problem-tests` the second (--no-approvals).
# So each half of the recorded log is what one of the two jobs' logs holds.
_SECOND = PROBLEM_LOG.index("2026-11-30T02:40:05.4664867Z ##[group]Run")
PROBLEM_APPROVALS_LOG, PROBLEM_TESTS_LOG = PROBLEM_LOG[:_SECOND], PROBLEM_LOG[_SECOND:]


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



# Not recorded; shaped like W3 run 46440858812 job 141925333402: a test's captured output holds a nested
# pytest run with its own summary, before the outer run's summary.
NESTED_LOG = """2026-11-30T14:40:00.0000000Z ---------------------------- Captured stdout call -----------------------------
2026-11-30T14:40:00.0000001Z =========================== short test summary info ============================
2026-11-30T14:40:00.0000002Z FAILED problems/pubfam/tests/test_pubfam.py::test_family - assert False
2026-11-30T14:40:00.0000003Z 1 failed in 0.01s
2026-11-30T14:46:09.0000000Z =========================== short test summary info ============================
2026-11-30T14:46:09.0000001Z PASSED tests/ci/test_gate.py::test_x
2026-11-30T14:46:09.0000002Z FAILED tests/index/test_feed.py::test_the_cli_passes_the_base_url_to_the_feed - FileNotFoundError
2026-11-30T14:46:09.0000003Z 1 failed, 1 passed in 600.00s
"""


def test_failed_tests_reads_only_the_outer_runs_summary():
    assert e2e.failed_tests(NESTED_LOG) == ["tests/index/test_feed.py::test_the_cli_passes_the_base_url_to_the_feed"]

def test_w3_expected_red_lines_are_job_specific_and_exact():
    approval = "`selftest` needs an approving review on this head commit from a roster reviewer with role `scientific`"
    family = "`selftest`: family tests exit 1"
    assert e2e.report_fail_lines(PROBLEM_APPROVALS_LOG) == [approval]
    assert e2e.report_fail_lines(PROBLEM_TESTS_LOG) == [family]
    assert e2e.w3_unexpected("problem-approvals", [approval], PROBLEM_APPROVALS_LOG) == []
    assert e2e.w3_unexpected("problem-tests", [family], PROBLEM_TESTS_LOG) == []
    # each line is explained only in its own job: family tests in the token job mean PR code ran there
    assert e2e.w3_unexpected("problem-approvals", [family], PROBLEM_TESTS_LOG) == [family]
    assert e2e.w3_unexpected("problem-tests", [approval], PROBLEM_APPROVALS_LOG) == [approval]
    assert e2e.w3_unexpected("catalog", [approval, family], PROBLEM_LOG) == [approval, family]
    # family tests may fail only on the copy test, read from the same job's log
    other = PROBLEM_TESTS_LOG.replace(e2e.SELFTEST_COPY_TEST, "problems/selftest/tests/test_selftest_family.py::test_other")
    assert e2e.w3_unexpected("problem-tests", [family], other) == [family]
    assert e2e.w3_unexpected("problem-tests", [family], PROBLEM_APPROVALS_LOG) == [family]
    # the platform route has no expected red line
    assert e2e.w3_unexpected("platform-checks", e2e.report_fail_lines(PLATFORM_LOG), PLATFORM_LOG) == [
        "unit tests: exit 1", "site build: exit 1"]
    assert e2e.w3_unexpected("decision", ["reviewer `hculap` named in a new entry has not approved this head commit"], "") == []
    assert e2e.w3_unexpected("decision", ["reviewer `hculap` named in a new entry has not approved this head commit; x"], "") != []


def test_unmd_undoes_the_ci_escaping():
    assert e2e.unmd(r"\`selftest\`: 4 instance\(s\) get a new spec\_id") == "`selftest`: 4 instance(s) get a new spec_id"


# Recorded: job 141601664386 (`lean-judge`, lean-judge.yml dispatched on main, run 46343911325), trimmed.
# The workflow then passed -v, which the repository's addopts `-q` cancelled: a progress line, no names.
W7_LOG = """2026-11-30T03:01:28.1554201Z ##[group]Run uv run pytest tests/lean_judge/hosted_w7.py -v -p no:cacheprovider
2026-11-30T03:01:30.4581570Z platform linux -- Python 3.12.3, pytest-8.3.4, pluggy-1.7.0
2026-11-30T03:05:35.2089373Z tests/lean_judge/hosted_w7.py ...........                                [100%]
2026-11-30T03:05:35.2092195Z ======================== 11 passed in 246.06s (0:04:06) ========================
"""

# The ids of the hosted W7 file in this tree, as `pytest --collect-only` prints them (two hold spaces,
# colons and quotes).
W7_IDS = [
    "tests/lean_judge/hosted_w7.py::test_the_pinned_environment_is_in_place",
    "tests/lean_judge/hosted_w7.py::test_run_lean_on_the_fixtures[valid]",
    "tests/lean_judge/hosted_w7.py::test_run_lean_on_the_fixtures[changed-statement]",
    "tests/lean_judge/hosted_w7.py::test_run_lean_on_the_fixtures[forbidden-axiom]",
    "tests/lean_judge/hosted_w7.py::test_run_lean_on_the_fixtures[incomplete-proof]",
    "tests/lean_judge/hosted_w7.py::test_run_lean_on_the_fixtures[hostile]",
    "tests/lean_judge/hosted_w7.py::test_the_comparator_also_rejects_what_the_gate_stops[forbidden-axiom-error: "
    "Illegal axiom detected: 'OpenPhysicsProblems.Warmup.hoLengthSqAxiom']",
    "tests/lean_judge/hosted_w7.py::test_the_comparator_also_rejects_what_the_gate_stops[incomplete-proof-error: "
    "Illegal axiom detected: 'sorryAx']",
    "tests/lean_judge/hosted_w7.py::test_hostile_build_time_code_is_contained",
    "tests/lean_judge/hosted_w7.py::test_the_time_limit_stops_a_real_run",
    "tests/lean_judge/hosted_w7.py::test_the_targets_hand_off_on_the_runner",
]
# Not recorded from a hosted run (none with -vv exists yet): the shape pytest 8.3.4 prints for
# lean-judge.yml's `-vv` under the addopts `-q` (E2E-04), one `<id> PASSED [ NN%]` line per id above,
# behind GitHub timestamps. The shape was taken from a local run of the same command, where every test
# errors for want of the toolchain (W7_LOCAL_ERRORS). Replace with the hosted log at the re-record.
W7_VV_LOG = ("2026-11-30T03:01:28.1554201Z ##[group]Run uv run pytest tests/lean_judge/hosted_w7.py -vv -p no:cacheprovider\n"
             + "".join(f"2026-11-30T03:05:{k + 10}.0000000Z {i} PASSED {f'[{round(100 * (k + 1) / 11):3d}%]'}\n"
                       for k, i in enumerate(W7_IDS))
             + "2026-11-30T03:05:35.2092195Z ======================== 11 passed in 246.06s (0:04:06) ========================\n")
# Local run on this server (not hosted): `uv run --frozen pytest tests/lean_judge/hosted_w7.py -vv -p
# no:cacheprovider` without the toolchain, trimmed to three result lines and the counts line.
W7_LOCAL_ERRORS = """tests/lean_judge/hosted_w7.py::test_the_pinned_environment_is_in_place ERROR [  9%]
tests/lean_judge/hosted_w7.py::test_run_lean_on_the_fixtures[valid] ERROR [ 18%]
tests/lean_judge/hosted_w7.py::test_the_comparator_also_rejects_what_the_gate_stops[incomplete-proof-error: Illegal axiom detected: 'sorryAx'] ERROR [ 72%]
============================== 11 errors in 0.07s ==============================
"""


def test_pytest_outcomes_from_the_real_w7_log():
    res = e2e.pytest_outcomes(W7_LOG)
    assert res["progress"] == "." * 11 and res["counts"] == {"passed": 11} and res["verbose"] == []
    assert res["summary"] == "======================== 11 passed in 246.06s (0:04:06) ========================"
    vv = e2e.pytest_outcomes(W7_VV_LOG)
    assert vv["progress"] == "" and len(vv["verbose"]) == 11 and vv["counts"] == {"passed": 11}


def test_pytest_outcomes_see_a_failure_in_either_form():
    bad = W7_LOG.replace("...........", "....F......").replace("11 passed", "1 failed, 10 passed")
    res = e2e.pytest_outcomes(bad)
    assert res["progress"] == "....F......" and res["counts"] == {"failed": 1, "passed": 10}
    verbose = ("2026-11-30T03:05:35.1Z tests/lean_judge/hosted_w7.py::test_run_lean_on_the_fixtures[valid] PASSED [ 9%]\n"
               "2026-11-30T03:05:35.1Z tests/lean_judge/hosted_w7.py::test_the_time_limit_stops_a_real_run FAILED [18%]\n"
               "2026-11-30T03:05:35.2Z =================== 1 failed, 1 passed, 2 warnings in 3.10s ===================\n")
    res = e2e.pytest_outcomes(verbose)
    assert len(res["verbose"]) == 2 and res["counts"] == {"failed": 1, "passed": 1, "warning": 2}
    assert e2e.pytest_outcomes(W7_LOCAL_ERRORS)["counts"] == {"error": 11}


def test_each_hosted_w7_test_must_pass_once_by_name():
    res = e2e.named_results(W7_VV_LOG, e2e.W7_FILE, W7_IDS, "verbose")
    assert res["ok"] and res["missing"] == res["other"] == res["unexpected"] == [] and len(res["lines"]) == 11
    assert all(v == ["PASSED"] for v in res["results"].values())
    # the old progress-line log names no test: every one is missing
    old = e2e.named_results(W7_LOG, e2e.W7_FILE, W7_IDS, "verbose")
    assert not old["ok"] and old["missing"] == W7_IDS
    # a test that is not in the log
    gone = e2e.named_results(W7_VV_LOG.replace(f"{W7_IDS[6]} PASSED", "x"), e2e.W7_FILE, W7_IDS, "verbose")
    assert not gone["ok"] and gone["missing"] == [W7_IDS[6]]
    # another outcome, and a teardown error after a pass (a second line for the same id)
    failed = e2e.named_results(W7_VV_LOG.replace(f"{W7_IDS[2]} PASSED", f"{W7_IDS[2]} FAILED"), e2e.W7_FILE, W7_IDS, "verbose")
    assert not failed["ok"] and failed["other"] == [f"{W7_IDS[2]}: FAILED"]
    teardown = e2e.named_results(W7_VV_LOG + f"2026-11-30T03:05:36.0Z {W7_IDS[0]} ERROR [  9%]\n", e2e.W7_FILE, W7_IDS, "verbose")
    assert not teardown["ok"] and teardown["other"] == [f"{W7_IDS[0]}: PASSED ERROR"]
    twice = e2e.named_results(W7_VV_LOG + f"{W7_IDS[1]} PASSED [ 18%]\n", e2e.W7_FILE, W7_IDS, "verbose")
    assert not twice["ok"] and twice["other"] == [f"{W7_IDS[1]}: PASSED PASSED"]
    # a test the expected ids do not name, and a prefix of an id that is not the id
    extra = e2e.named_results(W7_VV_LOG, e2e.W7_FILE, W7_IDS[:-1], "verbose")
    assert not extra["ok"] and extra["unexpected"] == [f"{W7_IDS[-1]} PASSED [100%]"]
    short = W7_IDS[6].split("[", 1)[0] + "[forbidden-axiom-error: Illegal axiom detected: ']"
    assert e2e.named_results(W7_VV_LOG, e2e.W7_FILE, [short], "verbose")["missing"] == [short]
    # nothing expected is never a pass; the local run without the toolchain is not either
    assert not e2e.named_results(W7_VV_LOG, e2e.W7_FILE, [], "verbose")["ok"]
    assert not e2e.named_results(W7_VV_LOG, e2e.W7_FILE, None, "verbose")["ok"]
    local = e2e.named_results(W7_LOCAL_ERRORS, e2e.W7_FILE, [W7_IDS[0], W7_IDS[1], W7_IDS[7]], "verbose")
    assert not local["ok"] and len(local["other"]) == 3 and all(o.endswith(": ERROR") for o in local["other"])


def test_collected_ids_of_one_file():
    out = subprocess.CompletedProcess([], 0, stdout=("\n".join(W7_IDS) + "\n\n11 tests collected in 0.09s\n").encode(),
                                      stderr=b"")
    seen = []
    assert e2e.collected_ids(REPO, run=lambda cmd, cwd: seen.append(cmd) or out, test_file=e2e.W7_FILE) == W7_IDS
    assert seen[0][-1] == e2e.W7_FILE and "addopts=--import-mode=importlib" in seen[0]
    other = subprocess.CompletedProcess([], 0, stdout=b"tests/other.py::t\n", stderr=b"")
    assert e2e.collected_ids(REPO, run=lambda cmd, cwd: other, test_file=e2e.W7_FILE) is None
    fail = subprocess.CompletedProcess([], 2, stdout=b"ERROR collecting\n", stderr=b"")
    assert e2e.collected_ids(REPO, run=lambda cmd, cwd: fail, test_file=e2e.W7_FILE) is None


def test_the_hosted_w7_file_collects_in_this_tree():
    assert e2e.collected_ids(REPO, test_file=e2e.W7_FILE) == W7_IDS
    assert len(e2e.collected_ids(REPO, test_file=e2e.TIMING_FILE) or []) >= 1


# Local run on this server (not hosted; no platform-checks run with -rA exists yet): `uv run --frozen
# pytest -m "not host_sandbox" -rA -p no:cacheprovider tests/ci/test_platform_checks.py
# tests/judge/test_timing.py`, the flags ci.py platform_tests passes. Trimmed (captured stderr, one
# test's section and most summary lines dropped) and put behind GitHub-style timestamps. The first
# test's captured output holds a nested run's own PASSES banner and short summary. Replace with the
# hosted platform-checks log at the re-record.
PLATFORM_RA_LOG = """2026-11-30T09:00:00.0000001Z .............                                                            [100%]
2026-11-30T09:00:00.0000002Z ==================================== PASSES ====================================
2026-11-30T09:00:00.0000003Z ____ test_a_test_marked_host_sandbox_that_main_does_not_list_fails_the_job _____
2026-11-30T09:00:00.0000004Z ----------------------------- Captured stdout call -----------------------------
2026-11-30T09:00:00.0000005Z deselected (not run here; run by accept C2 and N5 on a host with Bubblewrap): tests/test_a.py::test_needs_bwrap
2026-11-30T09:00:00.0000006Z .                                                                        [100%]
2026-11-30T09:00:00.0000007Z ==================================== PASSES ====================================
2026-11-30T09:00:00.0000008Z =========================== short test summary info ============================
2026-11-30T09:00:00.0000009Z PASSED tests/test_a.py::test_plain
2026-11-30T09:00:00.0000010Z 1 passed, 1 deselected in 0.01s
2026-11-30T09:00:00.0000011Z _________________ test_instance_verifies_within_the_budget[10] _________________
2026-11-30T09:00:00.0000012Z ----------------------------- Captured stdout call -----------------------------
2026-11-30T09:00:00.0000013Z 
2026-11-30T09:00:00.0000014Z N = 10: accepted in 0.241 s (budget 300 s)
2026-11-30T09:00:00.0000015Z ________________ test_instance_verifies_within_the_budget[400] _________________
2026-11-30T09:00:00.0000016Z ----------------------------- Captured stdout call -----------------------------
2026-11-30T09:00:00.0000017Z 
2026-11-30T09:00:00.0000018Z N = 400: accepted in 0.467 s (budget 300 s)
2026-11-30T09:00:00.0000019Z =========================== short test summary info ============================
2026-11-30T09:00:00.0000020Z PASSED tests/ci/test_platform_checks.py::test_the_host_sandbox_tests_are_exactly_the_ones_main_lists
2026-11-30T09:00:00.0000021Z PASSED tests/ci/test_platform_checks.py::test_a_test_marked_host_sandbox_that_main_does_not_list_fails_the_job
2026-11-30T09:00:00.0000022Z PASSED tests/judge/test_timing.py::test_instance_verifies_within_the_budget[10]
2026-11-30T09:00:00.0000023Z PASSED tests/judge/test_timing.py::test_instance_verifies_within_the_budget[400]
2026-11-30T09:00:00.0000024Z 13 passed in 12.86s
"""
TIMING_IDS = [f"{e2e.TIMING_FILE}::test_instance_verifies_within_the_budget[10]",
              f"{e2e.TIMING_FILE}::test_instance_verifies_within_the_budget[400]"]


def _drop(log: str, needle: str) -> str:
    """The log without its lines that end with `needle`."""
    return "".join(l for l in log.splitlines(keepends=True) if not l.rstrip("\n").endswith(needle))


def test_the_short_summary_is_the_last_block_only():
    s = e2e.short_summary(PLATFORM_RA_LOG)
    assert len(s) == 4 and "PASSED tests/test_a.py::test_plain" not in s and s[-1].endswith("[400]")
    assert e2e.short_summary(W7_LOG) == []


def test_the_timing_tests_pass_by_name_in_the_short_summary():
    res = e2e.named_results(PLATFORM_RA_LOG, e2e.TIMING_FILE, TIMING_IDS, "summary")
    assert res["ok"] and res["lines"] == [f"PASSED {i}" for i in TIMING_IDS]
    # deselecting other tests does not matter: only names are read
    assert e2e.named_results(PLATFORM_RA_LOG.replace(".............", "..........."), e2e.TIMING_FILE, TIMING_IDS,
                             "summary")["ok"]
    # a failure, a missing line, a teardown error, an id the head does not collect
    failed = PLATFORM_RA_LOG.replace(f"PASSED {TIMING_IDS[1]}", f"FAILED {TIMING_IDS[1]} - assert 301.2 < 300")
    assert e2e.named_results(failed, e2e.TIMING_FILE, TIMING_IDS, "summary")["other"] == [f"{TIMING_IDS[1]}: FAILED"]
    gone = _drop(PLATFORM_RA_LOG, f"PASSED {TIMING_IDS[0]}")
    assert e2e.named_results(gone, e2e.TIMING_FILE, TIMING_IDS, "summary")["missing"] == [TIMING_IDS[0]]
    err = PLATFORM_RA_LOG.replace("13 passed", f"ERROR {TIMING_IDS[0]} - teardown\n13 passed")
    assert e2e.named_results(err, e2e.TIMING_FILE, TIMING_IDS, "summary")["other"] == [f"{TIMING_IDS[0]}: PASSED ERROR"]
    assert e2e.named_results(PLATFORM_RA_LOG, e2e.TIMING_FILE, TIMING_IDS[:1], "summary")["unexpected"] == [
        f"PASSED {TIMING_IDS[1]}"]
    # a PASSED line only in captured output (a nested run) is not the job's result
    nested = _drop(PLATFORM_RA_LOG, f"PASSED {TIMING_IDS[0]}").replace("PASSED tests/test_a.py::test_plain",
                                                                    f"PASSED {TIMING_IDS[0]}")
    assert e2e.named_results(nested, e2e.TIMING_FILE, TIMING_IDS, "summary")["missing"] == [TIMING_IDS[0]]
    assert not e2e.named_results(PLATFORM_RA_LOG, e2e.TIMING_FILE, None, "summary")["ok"]
    with pytest.raises(ValueError):
        e2e.named_results(PLATFORM_RA_LOG, e2e.TIMING_FILE, TIMING_IDS, "progress")


def test_the_timing_tests_printed_lines_are_kept():
    names = [i.split("::", 1)[1] for i in TIMING_IDS]
    assert e2e.passes_output(PLATFORM_RA_LOG, names) == {
        names[0]: ["N = 10: accepted in 0.241 s (budget 300 s)"], names[1]: ["N = 400: accepted in 0.467 s (budget 300 s)"]}
    assert e2e.passes_output(W7_LOG, names) == {}


def test_collected_ids_keep_the_run_order():
    out = subprocess.CompletedProcess([], 0, stdout=(b"tests/b/test_b.py::t1\ntests/a/test_a.py::t2[x y]\n\n"
                                                     b"2 tests collected in 0.1s\n"), stderr=b"")
    assert e2e.collected_ids(REPO, run=lambda cmd, cwd: out) == ["tests/b/test_b.py::t1", "tests/a/test_a.py::t2[x y]"]
    assert e2e.collected_ids(REPO, run=lambda cmd, cwd: subprocess.CompletedProcess([], 2, b"", b"")) is None
