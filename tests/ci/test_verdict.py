"""tools/ci.py verdict: fails closed on anything but a full pass bound to the head SHA (RULES 6, W4)."""
from __future__ import annotations

import io
import json
import shutil
import zipfile

import pytest
from ci_helpers import REPO, FakeGitHub, ci, check_run, o, pr_env, runs_payload, summary_text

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


def run_verdict(tmp_path, gate, reports, needs, event="pull_request", action="synchronize", label=None, api=None):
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


def needs_of(results: dict) -> dict:
    return {k: {"result": v, "outputs": {}} for k, v in results.items()}


NUMERIC_NEEDS = {"gate": "success", "numeric-judge": "success", "lean-judge": "skipped", "problem-checks": "skipped",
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


def _artifact_zip(reports: list[dict]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for i, r in enumerate(reports):
            zf.writestr(f"reports/{i}.json", json.dumps(r))
    return buf.getvalue()


class ArtifactAPI(FakeGitHub):
    def __init__(self, blobs: dict[str, bytes], **kw):
        super().__init__(**kw)
        self.blobs = blobs

    def download(self, url, limit=20 * 1024 * 1024):
        self.log.append(("DOWNLOAD", url, {}, None))
        return self.blobs[url]


def lean_api(rep: dict, judge_conclusion="success", run_head=HEAD) -> ArtifactAPI:
    url = "https://api.github.com/repos/acme/opp/actions/artifacts/9/zip"
    api = ArtifactAPI({url: _artifact_zip([rep])})
    api.on("GET", "/actions/runs", lambda p, b: runs_payload([check_run(4001, run_head, "2026-11-20T10:00:00Z")]
                                                               if p.get("head_sha") == HEAD else []))
    api.on("GET", "/actions/runs/4001/jobs", {"total_count": 2, "jobs": [
        {"name": "gate", "conclusion": "success"}, {"name": "lean-judge", "conclusion": judge_conclusion}]})
    api.on("GET", "/actions/runs/4001/artifacts", {"total_count": 1, "artifacts": [
        {"name": "lean-reports", "expired": False, "archive_download_url": url}]})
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


@pytest.mark.W4
@pytest.mark.parametrize("case", ["judge-failed", "other-head", "other-file", "rejected", "synchronize", "judge-label"])
def test_an_earlier_lean_judge_result_counts_only_when_it_matches(tmp_path, numeric_report, case):
    rep = lean_report(numeric_report)
    gate = gate_doc(rep, route="solution-formal")
    event, action, label = "pull_request_review", "submitted", None
    api_rep, conclusion = rep, "success"
    if case == "judge-failed":
        conclusion = "failure"
    elif case == "other-head":
        api_rep = lean_report(numeric_report, head_sha=OTHER)
    elif case == "other-file":
        api_rep = lean_report(numeric_report, submission_sha256="sha256:" + "0" * 64)
    elif case == "rejected":
        api_rep = lean_report(numeric_report, outcome="rejected", code="comparator", reason="no")
    elif case == "synchronize":
        event, action = "pull_request", "synchronize"
    elif case == "judge-label":
        event, action, label = "pull_request", "labeled", "judge"
    rc, text = run_verdict(tmp_path, gate, {}, needs_of(FORMAL_NEEDS), event=event, action=action, label=label,
                           api=lean_api(api_rep, judge_conclusion=conclusion))
    assert rc == 1, text
