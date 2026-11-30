"""tools/ci.py verdict: fails closed on anything but a full pass bound to the head SHA (RULES 6, W4)."""
from __future__ import annotations

import io
import json
import shutil
import sys
import zipfile

import pytest
from ci_helpers import REPO, FakeGitHub, Resp, ci, check_run, o, pr_env, runs_payload, summary_text

HEAD = "1" * 40
OTHER = "2" * 40
STARTER = "problems/selftest/starter/n-0002.json"


@pytest.fixture(scope="module")
def numeric_report(tmp_path_factory):
    """A real pr-check judge output for the self-test starter, from the main-branch runner."""
    import judge_numeric
    rep = judge_numeric.run_numeric(REPO, "selftest/n-0002", REPO / STARTER, "pr-check", head_sha=HEAD)
    assert rep["outcome"] == "accepted" and not o.validate(rep, "judge-output")
    return rep


def lean_report(numeric: dict, **kw) -> dict:
    rep = dict(numeric, runner=o.RUNNER_LEAN, problem="selftest-lean/v1", path="problems/selftest-lean/solutions/v1/a.lean",
               score=None, summary=None)
    rep.update(kw)
    assert not o.validate(rep, "judge-output")
    return rep


ALL_OK = {j: "success" for js in ci.REQUIREMENTS.values() for j in js}


# ---------------------------------------------------------------------------
# verdict_decision
# ---------------------------------------------------------------------------

@pytest.mark.W4
@pytest.mark.parametrize("route", sorted(ci.REQUIREMENTS))
def test_each_route_passes_only_with_every_requirement(route, numeric_report):
    reps = {}
    if route == "solution-numeric":
        reps["numeric-judge"] = numeric_report
    if route == "solution-formal":
        reps["lean-judge"] = lean_report(numeric_report)
    ok, msg = ci.verdict_decision([route], ALL_OK, HEAD, numeric_report["submission_sha256"], reps)
    assert ok, msg
    for job in ci.REQUIREMENTS[route]:
        for bad in ("failure", "skipped", "cancelled", "neutral", None):
            jobs = dict(ALL_OK)
            if bad is None:
                del jobs[job]
            else:
                jobs[job] = bad
            ok, msg = ci.verdict_decision([route], jobs, HEAD, numeric_report["submission_sha256"], reps)
            assert not ok and f"required job `{job}` is {bad or 'missing'}" == msg


@pytest.mark.W4
def test_a_union_route_needs_every_requirement():
    jobs = {"gate": "success", "catalog": "success", "platform-checks": "skipped"}
    ok, msg = ci.verdict_decision(["catalog", "platform"], jobs, HEAD, None)
    assert not ok and msg == "required job `platform-checks` is skipped"
    jobs["platform-checks"] = "success"
    assert ci.verdict_decision(["catalog", "platform"], jobs, HEAD, None)[0]


@pytest.mark.W4
@pytest.mark.parametrize("routes, why", [
    ([], "the gate produced no route"), (None, "the gate produced no route"),
    (["invalid"], "unknown route(s): invalid"), (["mixed-solution"], "unknown route(s): mixed-solution"),
    (["solution-numeric", "catalog"], "a solution route cannot be combined with another route"),
])
def test_no_route_or_an_unknown_route_fails(routes, why):
    ok, msg = ci.verdict_decision(routes, ALL_OK, HEAD, None)
    assert not ok and msg == why


@pytest.mark.W4
@pytest.mark.parametrize("change, why", [
    ({"head_sha": OTHER}, "judged another revision"),
    ({"submission_sha256": "sha256:" + "0" * 64}, "judged a different file"),
    ({"kind": "record", "head_sha": None}, "is not a opp-judge-numeric/1 pr-check"),
    ({"runner": o.RUNNER_LEAN, "score": None}, "is not a opp-judge-numeric/1 pr-check"),
    ({"outcome": "rejected", "code": "schema", "reason": "bad", "score": None}, "the judge outcome is rejected (schema)"),
    ({"outcome": "error", "code": "verifier", "reason": "crash", "score": None}, "the judge outcome is error"),
    ({"contract": "something-else"}, "does not validate"),
])
def test_a_judge_report_that_differs_fails(numeric_report, change, why):
    rep = dict(numeric_report)
    rep.update(change)
    ok, msg = ci.verdict_decision(["solution-numeric"], ALL_OK, HEAD, numeric_report["submission_sha256"],
                                  {"numeric-judge": rep})
    assert not ok and why in msg


@pytest.mark.W4
def test_a_solution_route_without_a_report_head_or_hash_fails(numeric_report):
    sha = numeric_report["submission_sha256"]
    assert ci.verdict_decision(["solution-numeric"], ALL_OK, HEAD, sha, {}) == (False, "no judge report from `numeric-judge`")
    assert not ci.verdict_decision(["solution-numeric"], ALL_OK, "", sha, {"numeric-judge": numeric_report})[0]
    assert not ci.verdict_decision(["solution-numeric"], ALL_OK, HEAD, None, {"numeric-judge": numeric_report})[0]


# ---------------------------------------------------------------------------
# cmd_verdict (the job): artifacts, needs and the summary
# ---------------------------------------------------------------------------

def gate_doc(rep: dict, route="solution-numeric", head=HEAD, ok=True) -> dict:
    return {"contract": "opp-gate/1", "route": route, "routes": [route], "ok": ok, "message": None, "checks": [],
            "head_sha": head, "base_sha": "3" * 40, "pr": 7, "problem_id": rep["problem"], "path": rep["path"],
            "sha256": rep["submission_sha256"], "track": "numeric" if route == "solution-numeric" else "formal",
            "judge": "numeric"}


def outputs_of(gate: dict) -> dict[str, str]:
    """needs.gate.outputs as GitHub hands them to the verdict job: the gate's outputs (ci.gate_outputs,
    strings, null is ""), with every empty value left out, as GitHub leaves it out (run 46422639788)."""
    return {k: v for k, v in ci.gate_outputs(gate).items() if v != ""}


def run_verdict(tmp_path, gate, reports, needs, event="pull_request", action="synchronize", label=None, api=None,
                outputs="from-gate"):
    """`outputs` is what needs.gate.outputs carries when `needs` leaves it empty: by default the outputs
    of the gate that wrote `gate`, None to leave it empty, or a dict (SEC-01: verdict trusts only these)."""
    if outputs == "from-gate":
        outputs = outputs_of(gate) if gate is not None else None
    if isinstance(needs, dict) and isinstance(needs.get("gate"), dict) and not needs["gate"].get("outputs") \
            and outputs is not None:
        needs = dict(needs, gate=dict(needs["gate"], outputs=outputs))
    gdir, rdir = tmp_path / "gate", tmp_path / "reports"
    shutil.rmtree(gdir, ignore_errors=True)
    shutil.rmtree(rdir, ignore_errors=True)
    gdir.mkdir()
    if gate is not None:
        (gdir / "gate.json").write_text(json.dumps(gate))
    for sub, reps in reports.items():
        d = rdir / sub / "reports"
        d.mkdir(parents=True)
        for i, r in enumerate(reps):
            (d / f"{i}.json").write_text(json.dumps(r))
    env = pr_env(tmp_path, None, event=event, action=action, label=label, head_sha=HEAD, base_sha="3" * 40,
                 number=7, extra={"OPP_NEEDS": json.dumps(needs) if needs is not None else ""})
    rc = ci.main(["verdict", "--gate", str(gdir), "--reports", str(rdir)], api=api, env=env)
    return rc, summary_text(env)


def test_a_rerun_binds_to_its_own_events_head_never_to_where_the_pr_moved(tmp_path, numeric_report):
    """The verdict takes the head from the run's event (ci.py load_event), never from the PR now. A
    re-run of the run for commit A after the PR moved to B ends green on A only; B keeps its own run,
    and the required status is per commit, so A's green never stands for B."""
    gate = gate_doc(numeric_report)                           # the gate ran on A (HEAD)
    api = FakeGitHub().on("GET", "/pulls/7", {"number": 7, "head": {"sha": OTHER}, "base": {"ref": "main"}})
    rc, out = run_verdict(tmp_path, gate, {"numeric-reports": [numeric_report]}, needs_of(NUMERIC_NEEDS), api=api)
    assert rc == 0, out
    assert f"head: `{HEAD}`" in out and OTHER not in out
    assert not [p for _, p, _, _ in api.log if p == "/pulls/7"], "the verdict never asks where the PR is now"
    moved = gate_doc(numeric_report, head=OTHER)              # a gate for B is never A's verdict
    rc, out = run_verdict(tmp_path, moved, {"numeric-reports": [numeric_report]}, needs_of(NUMERIC_NEEDS), api=api)
    assert rc == 1 and "the gate ran on another revision" in out, out


def needs_of(results: dict) -> dict:
    return {k: {"result": v, "outputs": {}} for k, v in results.items()}


NUMERIC_NEEDS = {"gate": "success", "numeric-judge": "success", "lean-judge": "skipped",
                 "problem-approvals": "skipped", "problem-tests": "skipped",
                 "formal-env-checks": "skipped", "catalog": "skipped", "decision": "skipped",
                 "platform-checks": "skipped"}


@pytest.mark.W4
@pytest.mark.req("R-C-95")
def test_the_verdict_job_passes_and_writes_the_required_checks(tmp_path, numeric_report):
    rc, text = run_verdict(tmp_path, gate_doc(numeric_report), {"numeric-reports": [numeric_report]},
                           needs_of(NUMERIC_NEEDS))
    assert rc == 0, text
    assert "| gate | success |" in text and "| numeric-judge | success |" in text
    assert "route: `solution-numeric`" in text and "**PASS**" in text


@pytest.mark.W4
@pytest.mark.req("R-C-95")
@pytest.mark.parametrize("case", ["no-gate", "gate-other-head", "gate-failed", "two-reports", "other-path",
                                  "no-needs", "judge-skipped", "judge-cancelled", "no-report"])
def test_the_verdict_job_fails_closed(tmp_path, numeric_report, case):
    gate, reports, needs = gate_doc(numeric_report), {"numeric-reports": [numeric_report]}, dict(NUMERIC_NEEDS)
    if case == "no-gate":
        gate = None
    elif case == "gate-other-head":
        gate = gate_doc(numeric_report, head=OTHER)
    elif case == "gate-failed":
        gate = gate_doc(numeric_report, ok=False)
    elif case == "two-reports":
        reports = {"numeric-reports": [numeric_report, numeric_report]}
    elif case == "other-path":
        reports = {"numeric-reports": [dict(numeric_report, path="problems/selftest/solutions/n-0002/x/2026-11-20-0000000.json")]}
    elif case == "judge-skipped":
        needs["numeric-judge"] = "skipped"
    elif case == "judge-cancelled":
        needs["numeric-judge"] = "cancelled"
    elif case == "no-report":
        reports = {}
    rc, text = run_verdict(tmp_path, gate, reports, None if case == "no-needs" else needs_of(needs))
    assert rc == 1 and "**FAIL**" in text, text


def _artifact_zip(reports: list[dict], name=None) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for i, r in enumerate(reports):
            zf.writestr(name or f"reports/{i}.json", json.dumps(r))
    return buf.getvalue()


class ArtifactAPI(FakeGitHub):
    def __init__(self, blobs: dict[str, bytes], **kw):
        super().__init__(**kw)
        self.blobs = blobs

    def download(self, url, limit=20 * 1024 * 1024):
        self.log.append(("DOWNLOAD", url, {}, None))
        return self.blobs[url]


ART = "https://api.github.com/repos/acme/opp/actions/artifacts/{}/zip"


def lean_api(rep: dict, judge_conclusion="success", run_head=HEAD, gate=None, run=None, jobs=None, artifacts=None,
             blobs=None) -> ArtifactAPI:
    """The API as an earlier check-pr run on the same head left it: a passed gate artifact for PR 7 and
    one lean-reports artifact. Each keyword replaces one part, for the negative cases."""
    if gate is None:
        gate = gate_doc(rep, route="solution-formal")
    api = ArtifactAPI(blobs if blobs is not None else
                      {ART.format(8): _artifact_zip([gate], "gate.json"), ART.format(9): _artifact_zip([rep])})
    r = run if run is not None else check_run(4001, run_head, "2026-11-20T10:00:00Z")
    api.on("GET", "/actions/runs", lambda p, b: runs_payload([r] if p.get("head_sha") == HEAD else []))
    jobs = jobs if jobs is not None else [
        {"name": "gate", "conclusion": "success"}, {"name": "lean-judge / judge", "conclusion": judge_conclusion}]
    api.on("GET", "/actions/runs/4001/jobs", {"total_count": len(jobs), "jobs": jobs})
    arts = artifacts if artifacts is not None else [
        {"id": 8, "name": "gate", "expired": False, "archive_download_url": ART.format(8)},
        {"id": 9, "name": "lean-reports", "expired": False, "archive_download_url": ART.format(9)}]
    api.on("GET", "/actions/runs/4001/artifacts", {"total_count": len(arts), "artifacts": arts})
    return api


FORMAL_NEEDS = dict(NUMERIC_NEEDS, **{"numeric-judge": "skipped", "lean-judge": "skipped"})


@pytest.mark.W4
@pytest.mark.parametrize("event, action, label", [("pull_request_review", "submitted", None),
                                                  ("pull_request", "labeled", "needs-review")])
def test_a_review_or_other_label_accepts_an_earlier_lean_judge_success_on_the_same_head(
        tmp_path, numeric_report, event, action, label):
    rep = lean_report(numeric_report)
    gate = gate_doc(rep, route="solution-formal")
    rc, text = run_verdict(tmp_path, gate, {}, needs_of(FORMAL_NEEDS), event=event, action=action, label=label,
                           api=lean_api(rep))
    assert rc == 0, text


LEAN_GATE_ART = {"id": 8, "name": "gate", "expired": False, "archive_download_url": ART.format(8)}
LEAN_REP_ART = {"id": 9, "name": "lean-reports", "expired": False, "archive_download_url": ART.format(9)}


def _case(case: str, rep: dict) -> dict:
    """The lean_api keywords for one way an earlier run can fail to match."""
    g = gate_doc(rep, route="solution-formal")

    def blobs(gate_docs, reps):
        return {ART.format(8): _artifact_zip(gate_docs, "gate.json"), ART.format(9): _artifact_zip(reps)}
    return {
        "judge-failed": {"judge_conclusion": "failure"},
        "gate-job-failed": {"jobs": [{"name": "gate", "conclusion": "failure"},
                                     {"name": "lean-judge", "conclusion": "success"}]},
        "no-lean-judge-job": {"jobs": [{"name": "gate", "conclusion": "success"}]},
        "other-head": {"blobs": blobs([g], [dict(rep, head_sha=OTHER)])},
        "other-file": {"blobs": blobs([g], [dict(rep, submission_sha256="sha256:" + "0" * 64)])},
        "other-path": {"blobs": blobs([g], [dict(rep, path="problems/selftest-lean/solutions/v1/b.lean")])},
        "rejected": {"blobs": blobs([g], [dict(rep, outcome="rejected", code="comparator", reason="no")])},
        "numeric-runner": {"blobs": blobs([g], [dict(rep, runner=o.RUNNER_NUMERIC)])},
        "two-reports": {"blobs": blobs([g], [rep, rep])},
        "corrupt-second-report": {"blobs": {ART.format(8): _artifact_zip([g], "gate.json"),
                                            ART.format(9): _corrupt_second(rep)}},
        "gate-other-pr": {"gate": dict(g, pr=8)},
        "gate-other-head": {"gate": dict(g, head_sha=OTHER)},
        "gate-other-file": {"gate": dict(g, sha256="sha256:" + "0" * 64)},
        "gate-failed": {"gate": dict(g, ok=False)},
        "gate-other-route": {"gate": dict(g, routes=["solution-numeric"])},
        "no-gate-artifact": {"artifacts": [LEAN_REP_ART]},
        "two-gate-artifacts": {"artifacts": [LEAN_GATE_ART, dict(LEAN_GATE_ART, id=10), LEAN_REP_ART]},
        "expired-report": {"artifacts": [LEAN_GATE_ART, dict(LEAN_REP_ART, expired=True)]},
        "foreign-artifact-url": {"artifacts": [LEAN_GATE_ART, dict(
            LEAN_REP_ART, archive_download_url="https://api.github.com/repos/evil/opp/actions/artifacts/9/zip")]},
        "run-of-another-pr": {"run": dict(check_run(4001, HEAD, "2026-11-20T10:00:00Z"), pull_requests=[{"number": 8}])},
        "other-workflow": {"run": check_run(4001, HEAD, "2026-11-20T10:00:00Z", path=".github/workflows/spike.yml")},
        "push-event": {"run": dict(check_run(4001, HEAD, "2026-11-20T10:00:00Z"), event="push")},
    }[case]


def _corrupt_second(rep: dict) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("reports/0.json", json.dumps(rep))
        zf.writestr("reports/1.json", "{not json")
    return buf.getvalue()


LOOKUP_CASES = ["judge-failed", "gate-job-failed", "no-lean-judge-job", "other-head", "other-file", "other-path",
                "rejected", "numeric-runner", "two-reports", "corrupt-second-report", "gate-other-pr",
                "gate-other-head", "gate-other-file", "gate-failed", "gate-other-route", "no-gate-artifact",
                "two-gate-artifacts", "expired-report", "foreign-artifact-url", "run-of-another-pr", "other-workflow",
                "push-event"]


@pytest.mark.W4
@pytest.mark.parametrize("case", LOOKUP_CASES)
def test_an_earlier_lean_judge_result_counts_only_when_every_check_matches(tmp_path, numeric_report, case):
    """RULES 6/12: the run's workflow file, PR number, head SHA and gate file hash all have to match."""
    rep = lean_report(numeric_report)
    gate = gate_doc(rep, route="solution-formal")
    rc, text = run_verdict(tmp_path, gate, {}, needs_of(FORMAL_NEEDS), event="pull_request_review",
                           action="submitted", api=lean_api(rep, **_case(case, rep)))
    assert rc == 1 and "**FAIL**" in text and "required job `lean-judge` is skipped" in text, text


def test_the_run_of_this_pr_is_accepted_when_the_api_lists_it(tmp_path, numeric_report):
    rep = lean_report(numeric_report)
    gate = gate_doc(rep, route="solution-formal")
    run = dict(check_run(4001, HEAD, "2026-11-20T10:00:00Z"),
               pull_requests=[{"number": 7, "base": {"ref": "main", "sha": "3" * 40}}])
    rc, text = run_verdict(tmp_path, gate, {}, needs_of(FORMAL_NEEDS), event="pull_request_review",
                           action="submitted", api=lean_api(rep, run=run))
    assert rc == 0, text


@pytest.mark.parametrize("where", ["/actions/runs", "/actions/runs/4001/jobs", "/actions/runs/4001/artifacts"])
def test_an_api_error_in_the_lookup_fails_closed(tmp_path, numeric_report, where):
    rep = lean_report(numeric_report)
    gate = gate_doc(rep, route="solution-formal")
    api = lean_api(rep)
    api.on("GET", where, Resp(502, {"message": "bad gateway"}))
    rc, text = run_verdict(tmp_path, gate, {}, needs_of(FORMAL_NEEDS), event="pull_request_review",
                           action="submitted", api=api)
    assert rc == 1 and "**FAIL**" in text and "502" in text, text


def test_the_lookup_is_never_made_without_the_api(tmp_path, numeric_report):
    rep = lean_report(numeric_report)
    rc, text = run_verdict(tmp_path, gate_doc(rep, route="solution-formal"), {}, needs_of(FORMAL_NEEDS),
                           event="pull_request_review", action="submitted", api=None)
    assert rc == 1 and "needs the GitHub API" in text


@pytest.mark.W4
@pytest.mark.parametrize("event, action, label", [("pull_request", "synchronize", None),
                                                  ("pull_request", "labeled", "judge")])
def test_a_push_or_a_judge_label_never_reuses_an_earlier_run(tmp_path, numeric_report, event, action, label):
    rep = lean_report(numeric_report)
    gate = gate_doc(rep, route="solution-formal")
    api = lean_api(rep)
    rc, text = run_verdict(tmp_path, gate, {}, needs_of(FORMAL_NEEDS), event=event, action=action, label=label,
                           api=api)
    assert rc == 1, text
    assert api.log == []       # no lookup was made


# ---------------------------------------------------------------------------
# Non-solution routes: GitHub leaves the empty gate outputs out (W3 run 46422639788)
# ---------------------------------------------------------------------------

def route_gate_doc(route: str, ok: bool = True) -> dict:
    return {"contract": "opp-gate/1", "route": route, "routes": [route], "ok": ok, "message": None, "checks": [],
            "head_sha": HEAD, "base_sha": "3" * 40, "pr": 7, "problem_id": None, "path": None, "sha256": None,
            "track": None, "judge": "none"}


ROUTE_NEEDS = {"gate": "success", "numeric-judge": "skipped", "lean-judge": "skipped",
               "problem-approvals": "skipped", "problem-tests": "skipped", "formal-env-approvals": "skipped",
               "formal-env-checks": "skipped", "catalog": "skipped", "decision": "skipped",
               "platform-checks": "skipped"}


@pytest.mark.W3
@pytest.mark.parametrize("route,jobs", [("catalog", ("catalog",)), ("decision", ("decision",)),
                                        ("platform", ("platform-checks",)),
                                        ("problem", ("problem-approvals", "problem-tests")),
                                        ("formal-env", ("formal-env-approvals", "formal-env-checks"))])
def test_a_non_solution_route_passes_when_github_leaves_the_empty_outputs_out(tmp_path, route, jobs):
    """On a non-solution route the gate's problem_id, path and sha256 are empty, and GitHub drops them
    from needs.gate.outputs. The verdict reads an absent output as the empty string the gate wrote, so a
    catalog PR whose catalog job passed gets a green verdict."""
    gate = route_gate_doc(route)
    outputs = outputs_of(gate)
    assert not {"problem_id", "path", "sha256"} & set(outputs), "the fixture must match GitHub's shape"
    rc, text = run_verdict(tmp_path, gate, {}, needs_of(dict(ROUTE_NEEDS, **{j: "success" for j in jobs})))
    assert rc == 0, text
    assert "outputs are incomplete" not in text and "**PASS**" in text
    rc, text = run_verdict(tmp_path, gate, {}, needs_of(dict(ROUTE_NEEDS, **{jobs[0]: "failure"})))
    assert rc == 1, text


@pytest.mark.W3
@pytest.mark.parametrize("missing", ["route", "routes", "ok"])
def test_a_gate_output_that_is_never_empty_still_fails_closed_when_absent(tmp_path, missing):
    gate = route_gate_doc("catalog")
    outputs = {k: v for k, v in outputs_of(gate).items() if k != missing}
    rc, text = run_verdict(tmp_path, gate, {}, needs_of(dict(ROUTE_NEEDS, catalog="success")), outputs=outputs)
    assert rc == 1 and "the gate job's outputs are incomplete" in text, text


@pytest.mark.W4
def test_a_solution_route_whose_hash_output_is_absent_still_fails(tmp_path, numeric_report):
    gate = gate_doc(numeric_report)
    outputs = {k: v for k, v in outputs_of(gate).items() if k != "sha256"}
    rc, text = run_verdict(tmp_path, gate, {"numeric-reports": [numeric_report]}, needs_of(NUMERIC_NEEDS),
                           outputs=outputs)
    assert rc == 1, text


# ---------------------------------------------------------------------------
# SR4-05: only the outputs a gate really leaves empty may be absent
# ---------------------------------------------------------------------------

@pytest.mark.W4
@pytest.mark.parametrize("missing", ["problem_id", "path", "sha256", "judge", "main_sha", "head_sha"])
def test_a_passed_solution_gate_without_a_file_identity_or_binding_output_fails_as_incomplete(
        tmp_path, numeric_report, missing):
    """SR4-05: gate_outputs writes judge, head_sha and main_sha non-empty on every route, and problem_id,
    path and sha256 on a solution route whose gate passed. Absent, they are never read as empty."""
    gate = gate_doc(numeric_report)
    outputs = {k: v for k, v in outputs_of(gate).items() if k != missing}
    rc, text = run_verdict(tmp_path, gate, {"numeric-reports": [numeric_report]}, needs_of(NUMERIC_NEEDS),
                           outputs=outputs)
    assert rc == 1 and "the gate job's outputs are incomplete" in text, text


@pytest.mark.W3
@pytest.mark.parametrize("missing, artifact", [("judge", {"judge": ""}), ("main_sha", {"base_sha": None})])
def test_an_absent_judge_or_main_sha_fails_even_where_the_artifact_agrees(tmp_path, missing, artifact):
    """SR4-05: on a catalog PR whose catalog job passed, an absent judge or main_sha output was read as
    empty, and a gate artifact with the same empty value matched it: the verdict passed."""
    gate = dict(route_gate_doc("catalog"), **artifact)
    outputs = {k: v for k, v in outputs_of(route_gate_doc("catalog")).items() if k != missing}
    rc, text = run_verdict(tmp_path, gate, {}, needs_of(dict(ROUTE_NEEDS, catalog="success")), outputs=outputs)
    assert rc == 1 and "the gate job's outputs are incomplete" in text, text


@pytest.mark.W4
def test_a_solution_gate_that_failed_early_keeps_its_own_reason(tmp_path):
    """A solution PR for a family main does not have fails its gate before the gate knows the problem or
    the file hash, so GitHub leaves problem_id and sha256 out (real run_gate output). The verdict fails
    on the failed gate, not on outputs that a failed gate never writes."""
    from ci_helpers import gate_api, make_pr, solution_doc, solution_path
    data = solution_doc(problem="nofam/n-0001")
    pr = make_pr(tmp_path, {solution_path(data, "alice", instance="n-0001", family="nofam"): data})
    env = pr_env(tmp_path, pr)
    res, _ = ci.run_gate(pr.base, pr.head, ci.load_event(env), gate_api(pr))
    doc = res.doc()
    assert doc["route"] == "solution-numeric" and doc["ok"] is False and "does not exist" in doc["message"]
    outputs = outputs_of(doc)
    assert not {"problem_id", "sha256"} & set(outputs), outputs
    needs = needs_of(dict(NUMERIC_NEEDS, gate="failure", **{"numeric-judge": "skipped"}))
    rc, text = run_verdict(tmp_path, dict(doc, head_sha=HEAD), {}, needs, outputs=dict(outputs, head_sha=HEAD))
    assert rc == 1 and "**FAIL**" in text and "outputs are incomplete" not in text, text
    assert "route: `solution-numeric`" in text and "the gate failed" in fail_reasons(text), text


# ---------------------------------------------------------------------------
# CONF4-03: the verdict names every failing reason on its one **FAIL** line
# ---------------------------------------------------------------------------

def fail_reasons(text: str) -> list[str]:
    """The reasons on the verdict's one `**FAIL**: ` line, in order."""
    lines = [line for line in text.splitlines() if line.startswith("**FAIL**: ")]
    assert len(lines) == 1, text
    return lines[0][len("**FAIL**: "):].split("; ")


@pytest.mark.W4
def test_the_decision_names_every_required_job_that_did_not_pass():
    ok, msg = ci.verdict_decision(["catalog", "platform"], {"gate": "success", "catalog": "failure"}, HEAD, None)
    assert not ok and msg == "required job `catalog` is failure; required job `platform-checks` is missing"


@pytest.mark.W4
def test_the_decision_names_every_fault_of_a_judge_report(numeric_report):
    rep = dict(numeric_report, head_sha=OTHER, submission_sha256="sha256:" + "0" * 64, outcome="rejected",
               code="schema", reason="bad", score=None)
    ok, msg = ci.verdict_decision(["solution-numeric"], dict(ALL_OK, **{"numeric-judge": "failure"}), HEAD,
                                  numeric_report["submission_sha256"], {"numeric-judge": rep})
    assert not ok and msg.split("; ") == [
        "required job `numeric-judge` is failure", "the `numeric-judge` report judged another revision",
        "the `numeric-judge` report judged a different file", "the judge outcome is rejected (schema)"], msg


PROBLEM_RED = dict(ROUTE_NEEDS, **{"problem-approvals": "failure", "problem-tests": "success"})


@pytest.mark.W3
@pytest.mark.parametrize("second", ["artifact-differs", "other-revision", "gate-failed"])
def test_a_route_red_by_design_still_shows_a_second_error(tmp_path, second):
    """CONF4-03: a problem PR's approvals job is red until a scientific reviewer approves (D-035 c), and the
    verdict reported only that, so a second error behind it (the gate artifact, the revision, the gate
    itself) never reached the log. Every failing reason is on the one **FAIL** line, joined by '; '."""
    gate = route_gate_doc("problem")
    outputs = outputs_of(gate)
    needs = dict(PROBLEM_RED)
    want = {"artifact-differs": "the gate artifact differs from the gate job's outputs (`sha256`)",
            "other-revision": "the gate ran on another revision", "gate-failed": "the gate failed"}[second]
    if second == "artifact-differs":
        gate = dict(gate, sha256="sha256:" + "0" * 64)
    elif second == "other-revision":
        gate = dict(gate, head_sha=OTHER)
        outputs = outputs_of(gate)
    else:
        gate = route_gate_doc("problem", ok=False)
        outputs = outputs_of(gate)
        needs["gate"] = "failure"
    rc, text = run_verdict(tmp_path, gate, {}, needs_of(needs), outputs=outputs)
    reasons = fail_reasons(text)
    assert rc == 1 and "required job `problem-approvals` is failure" in reasons and want in reasons, reasons
    assert len(reasons) == len(set(reasons)), reasons


@pytest.mark.W3
def test_w3_reads_every_reason_on_the_line_the_verdict_prints(tmp_path):
    """The real verdict summary, as the job log carries it, through the W3 check (tools/dev/checks/e2e_checks):
    a second reason that names no failed route job fails W3; route jobs alone do not."""
    sys.path.insert(0, str(REPO / "tools" / "dev"))
    from checks import e2e_checks as ec

    def log(text: str) -> str:
        return "".join(f"2026-11-30T12:52:25.5170012Z {line}\n" for line in text.splitlines())
    owns = ["problem-approvals", "problem-tests"]
    jobs = {"problem-approvals": "failure", "problem-tests": "success", "verdict": "failure"}
    rc, text = run_verdict(tmp_path, dict(route_gate_doc("problem"), sha256="sha256:" + "0" * 64), {},
                           needs_of(PROBLEM_RED), outputs=outputs_of(route_gate_doc("problem")))
    assert rc == 1
    assert ec.w3_verdict_problem(owns, jobs, log(text)) == \
        "red for another reason: the gate artifact differs from the gate job's outputs (`sha256`)"
    both = dict(PROBLEM_RED, **{"problem-tests": "failure"})
    (tmp_path / "both").mkdir()
    rc, text = run_verdict(tmp_path / "both", route_gate_doc("problem"), {}, needs_of(both))
    assert rc == 1 and len(fail_reasons(text)) == 2, text
    assert ec.w3_verdict_problem(owns, dict(jobs, **{"problem-tests": "failure"}), log(text)) is None
