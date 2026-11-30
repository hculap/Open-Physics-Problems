"""Regression fixtures for the security findings SEC-01, SEC-03, SEC-08, SEC-09, SEC-10 and SEC-11
(docs/build/REVIEW.md) in tools/ci.py. Each test failed on the code the finding names and passes with
its fix; the workflow halves are in test_workflows.py and tests/dev/test_w6_scan.py."""
from __future__ import annotations

import base64
import http.server
import importlib.util
import json
import re
import sys
import threading
from pathlib import Path

import pytest
from ci_helpers import (FakeGitHub, Resp, check_run, ci, gate_api, make_pr, o, outputs, pr_env, pr_obj,
                        runs_payload, solution_doc, solution_path, summary_text)
from test_records import FIRST_RUN, PR_N, Pipeline
from test_verdict import (FORMAL_NEEDS, HEAD, NUMERIC_NEEDS, gate_doc, lean_api, lean_report,  # noqa: F401
                          needs_of, numeric_report, outputs_of, run_verdict)

POLICY = o.load_path_policy()


def _ci_test_gate():
    """tests/ci/test_gate.py by path: tests/lean_judge has a test_gate module of its own."""
    spec = importlib.util.spec_from_file_location("ci_test_gate", Path(__file__).with_name("test_gate.py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules["ci_test_gate"] = mod
    spec.loader.exec_module(mod)
    return mod


_TG = _ci_test_gate()
MSG, gate = _TG.MSG, _TG.gate


# ---------------------------------------------------------------------------
# SEC-01: verdict takes the route set and the file identity from needs.gate.outputs
# ---------------------------------------------------------------------------

def test_a_forged_gate_artifact_never_drops_a_failed_route(tmp_path):
    """The reviewer's probe: the gate job exported decision+platform, a job that ran PR code replaced
    gate.json with a platform-only copy, and the decision job failed."""
    real = {"contract": "opp-gate/1", "route": "decision+platform", "routes": ["decision", "platform"], "ok": True,
            "message": None, "checks": [], "head_sha": HEAD, "base_sha": "3" * 40, "pr": 7, "problem_id": None,
            "path": None, "sha256": None, "track": None, "judge": "none"}
    forged = dict(real, route="platform", routes=["platform"])
    needs = needs_of(dict(NUMERIC_NEEDS, **{"numeric-judge": "skipped", "decision": "failure",
                                            "platform-checks": "success"}))
    rc, text = run_verdict(tmp_path, forged, {}, needs, outputs=outputs_of(real))
    assert rc == 1 and "**FAIL**" in text, text
    assert "required job `decision` is failure" in text, text


@pytest.mark.parametrize("field, value", [
    ("routes", ["platform"]), ("route", "platform"), ("judge", "none"), ("ok", False), ("head_sha", "9" * 40),
    ("base_sha", "4" * 40), ("problem_id", "selftest/n-0001"),
    ("path", "problems/selftest/solutions/n-0002/bob/2026-11-20-0000000.json"), ("sha256", "sha256:" + "0" * 64),
])
def test_a_gate_artifact_that_differs_from_the_gate_outputs_fails(tmp_path, numeric_report, field, value):
    real = gate_doc(numeric_report)
    rc, text = run_verdict(tmp_path, dict(real, **{field: value}), {"numeric-reports": [numeric_report]},
                           needs_of(NUMERIC_NEEDS), outputs=outputs_of(real))
    assert rc == 1 and "**FAIL**" in text, text
    assert f"the gate artifact differs from the gate job's outputs (`{field}`)" in text.replace("\\", ""), text


def test_without_gate_outputs_the_verdict_fails(tmp_path, numeric_report):
    rc, text = run_verdict(tmp_path, gate_doc(numeric_report), {"numeric-reports": [numeric_report]},
                           needs_of(NUMERIC_NEEDS), outputs=None)
    assert rc == 1 and "the gate job exported no outputs" in text, text


@pytest.mark.parametrize("bad", [{"routes": "not json"}, {"routes": '{"a": 1}'}, {"ok": "yes"}])
def test_malformed_gate_outputs_fail(tmp_path, numeric_report, bad):
    g = gate_doc(numeric_report)
    rc, text = run_verdict(tmp_path, g, {"numeric-reports": [numeric_report]}, needs_of(NUMERIC_NEEDS),
                           outputs=dict(outputs_of(g), **bad))
    assert rc == 1 and "**FAIL**" in text, text


def test_the_gate_job_exports_every_field_the_verdict_binds(tmp_path):
    data = solution_doc(note="outputs")
    path = solution_path(data, "alice")
    pr = make_pr(tmp_path, {path: data})
    env = pr_env(tmp_path, pr)
    out = tmp_path / "gate-out"
    rc = ci.main(["gate", "--base", str(pr.base), "--head", str(pr.head), "--out", str(out)], api=gate_api(pr), env=env)
    assert rc == 0, summary_text(env)
    doc = json.loads((out / "gate.json").read_text())
    got = outputs(env)
    assert got == outputs_of(doc)
    assert got["main_sha"] == pr.base_sha and got["sha256"] == o.sha256_id(data) and got["path"] == path


def test_the_problem_route_needs_the_approvals_and_the_tests_jobs():
    assert ci.REQUIREMENTS["problem"] == ("gate", "problem-approvals", "problem-tests")
    jobs = {"gate": "success", "problem-approvals": "success", "problem-tests": "skipped"}
    assert ci.verdict_decision(["problem"], jobs, HEAD, None) == (False, "required job `problem-tests` is skipped")


@pytest.mark.parametrize("files", [
    {"decisions/selftest/n-0002/instance.yaml": "problem: selftest/n-0002\n", "tools/new_tool.py": "print(1)\n"},
    {"formal/lean-toolchain": "leanprover/lean4:v4.0.0\n", ".github/workflows/x.yml": "name: x\n"},
])
def test_a_decision_or_formal_env_change_with_a_platform_change_fails_with_the_split_message(tmp_path, files):
    res, *_ = gate(tmp_path, files)
    assert not res.ok and res.message == ci.SPLIT_PLATFORM, res.message


# ---------------------------------------------------------------------------
# SEC-03: one hostile open PR never breaks pending.json or another author's gate
# ---------------------------------------------------------------------------

def _snapshot_api(data: bytes, path: str, hostile_commits) -> FakeGitHub:
    blob = ci.git_blob_sha(data)
    hostile_path = "problems/nosuchfamily/solutions/n-1/mallory/2026-01-01-abcdef0.json"
    api = FakeGitHub()
    api.on("GET", "/pulls", [pr_obj(3, "alice", "a" * 40), pr_obj(9, "mallory", "f" * 40)])
    api.on("GET", "/pulls/3/files", [{"filename": path, "status": "added", "sha": blob}])
    api.on("GET", "/pulls/9/files", [{"filename": hostile_path, "status": "added", "sha": "e" * 40}])
    api.on("GET", f"/git/blobs/{blob}", {"content": base64.b64encode(data).decode(), "size": len(data)})
    api.on("GET", "/git/blobs/" + "e" * 40, {"content": base64.b64encode(b"x").decode(), "size": 1})
    # the reviewer's probe: PR 9 has 250 commits (the old per-commit walk raised on it)
    api.on("GET", "/pulls/3/commits", [{"sha": "a" * 40}])
    api.on("GET", "/pulls/9/commits", [{"sha": f"{i:040x}"} for i in range(250)])

    def commits(params, body):
        if params.get("sha") == "a" * 40 and params.get("path") == path:
            return [{"sha": "a" * 40}]
        if params.get("sha") == "f" * 40 and params.get("path") == hostile_path:
            return hostile_commits
        return Resp(422, {"message": "no"})
    api.on("GET", "/commits", commits)
    api.on("GET", f"/contents/{path}", {"type": "file", "sha": blob})
    api.on("GET", f"/contents/{hostile_path}", {"type": "file", "sha": "e" * 40})
    api.on("GET", "/actions/runs", lambda p, b: runs_payload([check_run(1, "a" * 40, "2026-11-20T00:00:00Z")]
                                                               if p.get("head_sha") == "a" * 40 else []))
    return api


@pytest.mark.parametrize("hostile", ["many-commits", "api-error"])
def test_a_hostile_open_pr_never_breaks_the_pending_snapshot(tmp_path, hostile):
    data = solution_doc(note="pending")
    path = solution_path(data, "alice")
    hostile_commits = ([{"sha": f"{i:040x}"} for i in range(250)] if hostile == "many-commits"
                       else Resp(502, {"message": "bad gateway"}))
    api = _snapshot_api(data, path, hostile_commits)
    errors: list[str] = []
    doc = ci.pending_snapshot(api, "acme/opp", POLICY, "2026-11-26T00:00:00Z", errors)
    assert o.validate(doc, "pending") == []
    by_n = {p["number"]: p for p in doc["prs"]}
    assert by_n[3]["files"][0]["earliest_run"] == "2026-11-20T00:00:00Z"
    assert [f["earliest_run"] for f in by_n[9]["files"]] == [None]       # unknown, never earlier
    assert errors and all("#9" in e for e in errors), errors
    paths = [p for _, p, _, _ in api.log]
    assert "/pulls/9/commits" not in paths, "the 250-commit walk is gone"
    pr9_calls = paths[paths.index("/pulls/9/files") + 1:]           # PRs are read in number order
    assert len(pr9_calls) <= 2 * ci.PATH_COMMIT_CAP + 4, pr9_calls


def test_a_pr_whose_files_cannot_be_read_is_left_out_and_reported(tmp_path):
    data = solution_doc(note="pending")
    path = solution_path(data, "alice")
    api = _snapshot_api(data, path, [])
    api.on("GET", "/pulls/9/files", Resp(500, {"message": "boom"}))
    out = tmp_path / "pending.json"
    env = pr_env(tmp_path, None, event="workflow_dispatch", action=None, head_sha="0" * 40)
    rc = ci.main(["pending-snapshot", "--base", str(ci.REPO), "--out", str(out)], api=api, env=env)
    assert rc == 0, summary_text(env)
    doc = json.loads(out.read_text())
    assert [p["number"] for p in doc["prs"]] == [3]
    assert "#9" in summary_text(env) and "HTTP 500" in summary_text(env)


def _dup_gate(tmp_path, their_commits, their_run="2026-11-19T09:00:00Z"):
    """Alice's gate while PR 3 (bob) holds the same bytes; bob's earliest run would be earlier."""
    data = solution_doc(note="shared")
    mine, theirs = solution_path(data, "alice"), solution_path(data, "bob")
    other_sha = "b" * 40
    pr = make_pr(tmp_path, {mine: data})
    blob = ci.git_blob_sha(data)
    other = pr_obj(3, "bob", other_sha)
    api = gate_api(pr, open_prs=[other], files={3: [{"filename": theirs, "status": "added", "sha": blob}], pr.number: []},
                   runs={pr.head_sha: [check_run(1, pr.head_sha, "2026-11-20T09:00:00Z")],
                         other_sha: [check_run(2, other_sha, their_run)]},
                   contents={(pr.head_sha, mine): blob, (other_sha, theirs): blob}, blobs={blob: data},
                   path_commits={other_sha: their_commits})
    api.on("GET", "/pulls/3/commits", [{"sha": f"{i:040x}"} for i in range(250)])
    res, _ = ci.run_gate(pr.base, pr.head, ci.load_event(pr_env(tmp_path, pr)), api)
    return res


def test_a_copy_in_a_pr_with_an_unreadable_history_never_blocks_the_victim(tmp_path):
    res = _dup_gate(tmp_path, Resp(502, {"message": "bad gateway"}))
    assert res.ok, res.message


def test_a_copy_in_a_pr_with_too_many_path_commits_never_blocks_the_victim(tmp_path):
    res = _dup_gate(tmp_path, [{"sha": f"{i:040x}"} for i in range(ci.PATH_COMMIT_CAP + 5)])
    assert res.ok, res.message


def test_a_bounded_lookup_still_finds_an_earlier_copy(tmp_path):
    res = _dup_gate(tmp_path, [{"sha": "b" * 40}])
    assert not res.ok and res.message == MSG["duplicate-content"]


# ---------------------------------------------------------------------------
# SR2-02: the pending snapshot spends a fixed API budget per open PR and per snapshot
# ---------------------------------------------------------------------------

EARLY = "2026-11-01T00:00:00Z"      # every check run in these worlds; the true earliest_run of every file


def _head(n: int) -> str:
    return "a" + f"{n:039x}"


def _sol_files(n: int, count: int, login: str | None = None) -> list[tuple[str, str]]:
    """`count` distinct valid self-test solution paths of PR `n` naming `login` (u<n> by default), each
    with its own blob id."""
    return [(f"problems/selftest/solutions/n-0002/{login or f'u{n}'}/2026-11-20-{i:07x}.json",
             "b" + f"{n:019x}{i:020x}") for i in range(count)]


def _world(prs: list[tuple[int, str, list[tuple[str, str]]]], history: int = 0, runs: int = 1) -> FakeGitHub:
    """Open PRs (number, author, [(path, blob)]). Every path has `history` earlier commits that change it,
    every commit holds the path with its blob, and every commit has `runs` check-pr runs at EARLY. Every
    route the old code could call is declared, so a test that fails on it fails on a count."""
    api = FakeGitHub()
    api.on("GET", "/pulls", [pr_obj(n, author, _head(n)) for n, author, _ in prs])
    blob_of: dict[str, str] = {}
    commits: dict[tuple[str, str], list[dict]] = {}
    for n, _, files in prs:
        api.on("GET", f"/pulls/{n}/files", [{"filename": p, "status": "added", "sha": b} for p, b in files])
        for k, (p, b) in enumerate(files):
            blob_of[p] = b
            api.on("GET", f"/git/blobs/{b}", {"content": base64.b64encode(p.encode()).decode(), "size": len(p)})
            api.on("GET", f"/contents/{p}", lambda params, body, b=b: {"type": "file", "sha": b})
            commits[(_head(n), p)] = [{"sha": "c" + f"{n:013x}{k:013x}{j:013x}"} for j in range(history)]
    api.on("GET", "/commits", lambda params, body: commits.get((params.get("sha"), params.get("path")), []))
    api.on("GET", "/actions/runs", lambda params, body: runs_payload(
        [check_run(j + 1, params["head_sha"], EARLY) for j in range(runs)]))
    return api


def _per_pr_calls(api: FakeGitHub) -> dict[int, int]:
    """Calls made for each PR: from its file listing up to the next PR's."""
    out: dict[int, int] = {}
    current = None
    for _, path, _, _ in api.log:
        if path.startswith("/pulls/") and path.endswith("/files"):
            current = int(path.split("/")[2])
        if current is not None:
            out[current] = out.get(current, 0) + 1
    return out


def _snapshot(api: FakeGitHub) -> tuple[dict, list[str]]:
    errors: list[str] = []
    doc = ci.pending_snapshot(api, "acme/opp", POLICY, "2026-11-26T00:00:00Z", errors)
    assert o.validate(doc, "pending") == []
    assert api.calls == len(api.log)          # every counted call reached the API, none was skipped silently
    return doc, errors


@pytest.mark.parametrize("n_prs", [1, 60])
def test_outside_prs_adding_300_solution_paths_cost_only_their_file_listing(n_prs):
    """SR2-02: one outside PR adding max_changed_files solution paths cost about 3 calls per path (906 in
    the review). The gate refuses a solutions/ PR with more than one change, so such a PR is listed from
    its file listing alone, with no sha256 and no earliest_run; and N of them never spend more than the
    snapshot's budget."""
    width = POLICY["limits"]["max_changed_files"]
    pages = -(-width // 100)
    prs = [(n, f"mallory{n}", _sol_files(n, width)) for n in range(1, n_prs + 1)]
    api = _world(prs)
    doc, errors = _snapshot(api)
    assert api.calls <= ci.SNAPSHOT_CALLS, api.calls
    listed = [p["number"] for p in doc["prs"]]
    assert listed == list(range(1, len(listed) + 1)) and listed, listed      # the lowest numbers, in order
    for p in doc["prs"]:
        assert len(p["files"]) == width
        assert all(f["sha256"] is None and f["earliest_run"] is None and f["problem"] == "selftest/n-0002"
                   and f["status"] == "A" for f in p["files"])
    for n in range(len(listed) + 1, n_prs + 1):
        assert any(e.startswith(f"#{n}:") for e in errors), (n, errors[:3])
    if n_prs == 1:
        assert [path for _, path, _, _ in api.log] == ["/pulls"] + ["/pulls/1/files"] * pages
    assert all(c <= pages for c in _per_pr_calls(api).values())


def test_a_solution_with_another_change_is_listed_without_lookups():
    """SR2-02: the gate refuses a solution path together with any other change (mixed-solution)."""
    (sol,) = _sol_files(4, 1)
    api = _world([(4, "mallory", [sol, ("README.md", "d" * 40)])])
    doc, _ = _snapshot(api)
    assert [path for _, path, _, _ in api.log] == ["/pulls", "/pulls/4/files"]
    files = {f["path"]: f for f in doc["prs"][0]["files"]}
    assert files[sol[0]] == {"path": sol[0], "status": "A", "sha256": None, "problem": "selftest/n-0002",
                             "earliest_run": None}
    assert files["README.md"]["problem"] is None and files["README.md"]["earliest_run"] is None


def test_single_file_outside_prs_at_the_worst_case_never_exceed_the_budgets():
    """SR2-02: N authors each open one single-file PR whose path has PATH_COMMIT_CAP earlier commits (the
    most a lookup reads). Each PR stays within PR_SNAPSHOT_CALLS, the snapshot within SNAPSHOT_CALLS, the
    lowest-numbered legitimate PR keeps its earliest_run, and no file is ever given an earlier one."""
    legit = (1, "alice", _sol_files(1, 1, "alice"))
    hostile = [(n, f"m{n}", _sol_files(n, 1, f"m{n}")) for n in range(2, 22)]
    api = _world([legit] + hostile, history=ci.PATH_COMMIT_CAP)
    doc, errors = _snapshot(api)
    assert api.calls <= ci.SNAPSHOT_CALLS, api.calls
    per_pr = _per_pr_calls(api)
    assert all(c <= ci.PR_SNAPSHOT_CALLS for c in per_pr.values()), per_pr
    by_n = {p["number"]: p for p in doc["prs"]}
    assert by_n[1]["files"][0]["earliest_run"] == EARLY and by_n[1]["files"][0]["sha256"] is not None
    assert all(f["earliest_run"] in (None, EARLY) for p in doc["prs"] for f in p["files"])
    for n, _, _ in hostile:
        if n not in by_n:
            assert any(e.startswith(f"#{n}:") for e in errors), (n, errors[:3])
    assert len(by_n) < 21, "the budget left some PRs out"


def test_a_lookup_over_its_pr_budget_is_unknown_and_spares_the_next_pr():
    """SR2-02: a path with PATH_COMMIT_CAP earlier commits, each with 250 check runs (3 pages), needs more
    than PR_SNAPSHOT_CALLS calls: its earliest_run is unknown (null, never earlier), and the next PR is
    still read in full."""
    heavy = (2, "mallory", _sol_files(2, 1, "mallory"))
    api = _world([heavy], history=ci.PATH_COMMIT_CAP, runs=250)
    plain = (3, "alice", _sol_files(3, 1, "alice"))
    for path, blob in plain[2]:
        api.on("GET", f"/git/blobs/{blob}", {"content": base64.b64encode(b"ok").decode(), "size": 2})
        api.on("GET", f"/contents/{path}", {"type": "file", "sha": blob})
    api.on("GET", "/pulls", [pr_obj(2, "mallory", _head(2)), pr_obj(3, "alice", _head(3))])
    api.on("GET", "/pulls/3/files", [{"filename": p, "status": "added", "sha": b} for p, b in plain[2]])
    doc, errors = _snapshot(api)
    by_n = {p["number"]: p for p in doc["prs"]}
    assert by_n[2]["files"][0]["earliest_run"] is None
    assert any(e.startswith(f"#2 {heavy[2][0][0]}:") and "budget" in e for e in errors), errors
    assert by_n[3]["files"][0]["earliest_run"] == EARLY
    per_pr = _per_pr_calls(api)
    assert per_pr[2] <= ci.PR_SNAPSHOT_CALLS, per_pr


# ---------------------------------------------------------------------------
# SR2-01: a report counts only from the job directory of its track, and two reports write nothing
# ---------------------------------------------------------------------------

FORGED = {"lo": "0.001", "hi": "0.001"}       # better than the self-test's real score (minimize)


def _judged(tmp_path) -> tuple[Pipeline, Path, Path, Path]:
    pl = Pipeline(tmp_path)
    plan_out, _ = pl.plan()
    rdir = pl.judge(plan_out)
    (genuine,) = sorted((rdir / "numeric-reports" / "reports").glob("*.json"))
    return pl, plan_out, rdir, genuine


def _forge(genuine: Path, dest: Path) -> None:
    rep = json.loads(genuine.read_text())
    assert rep["outcome"] == "accepted" and rep["score"] != FORGED
    rep["score"] = FORGED
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(rep))


def _written(pl: Pipeline) -> list[dict]:
    return [json.loads(v) for k, v in pl.records().items() if k.startswith("records/")]


@pytest.mark.parametrize("where", ["lean-reports/reports/0.json", "lean-reports/0.json", "aaa/reports/0.json",
                                   "00.json"])
def test_a_numeric_report_outside_the_numeric_job_directory_is_refused(tmp_path, where):
    """SR2-01: the reviewer's forgery. A report naming the numeric runner in lean-reports/ (which the
    Lean job, running submission code, uploads) sorted first, was accepted for the numeric target, and
    the genuine report was then rejected as a second one. Now a report counts only from the directory
    of the job that judges its target's track, as cmd_verdict already binds it."""
    pl, plan_out, rdir, genuine = _judged(tmp_path)
    real_score = json.loads(genuine.read_text())["score"]
    _forge(genuine, rdir / where)
    rc, env, _ = pl.write(plan_out, rdir)
    text = summary_text(env)
    (rec,) = _written(pl)
    assert rec["result"]["score"] == real_score and rec["result"]["score"] != FORGED, rec["result"]
    assert rc == 1 and "REJECTED" in text and "not from the job that judges" in text, text


def test_two_reports_for_one_target_write_nothing_and_open_an_issue(tmp_path):
    """SR2-01: with two reports for one target, from the right directory, neither is trusted: nothing is
    written for that target (it is planned again on the next run) and an issue names it."""
    pl, plan_out, rdir, genuine = _judged(tmp_path)
    _forge(genuine, genuine.with_name("99.json"))
    rc, env, api = pl.write(plan_out, rdir)
    text = summary_text(env)
    assert _written(pl) == []
    assert rc == 1 and "2 reports for one target" in text, text
    titles = [i["title"] for i in api.posts("/issues")]
    assert [t for t in titles if t.startswith("duplicate reports: selftest/n-0002 ")] != [], titles
    assert pl.plan("again")[1]["count"] == "1"


# ---------------------------------------------------------------------------
# SR2-03: the audit report reads the Lean rejudge's reports and counts every track
# ---------------------------------------------------------------------------

def _audit(tmp_path) -> tuple[Pipeline, Path, Path]:
    pl = Pipeline(tmp_path)
    plan_out, _ = pl.plan()
    assert pl.write(plan_out, pl.judge(plan_out))[0] == 0
    env = pl.env()
    audit_out = tmp_path / "audit-plan"
    assert ci.main(["audit-plan", "--main", str(pl.main.root), "--out", str(audit_out), "--partitions", "1"],
                   env=env) == 0
    ardir = tmp_path / "audit-reports"
    assert ci.main(["judge", "--repo", str(pl.main.root), "--targets", str(audit_out / "targets"), "--out",
                    str(ardir / "numeric-reports" / "reports")], env=env) == 0
    pl.run = 7200
    return pl, audit_out, ardir


def test_the_audit_report_counts_a_formal_target_without_a_lean_report(tmp_path):
    """SR2-03: audit-report counted only numeric targets, so a Lean rejudge that uploaded nothing went
    unnoticed. A formal target without a report from lean-reports/ is an environment failure too."""
    pl, audit_out, ardir = _audit(tmp_path)
    tfile = audit_out / "plan" / "targets.json"
    doc = json.loads(tfile.read_text())
    doc["targets"].append({"problem_id": "selftest-lean/v1", "path": "problems/selftest-lean/solutions/v1/alice.lean",
                           "sha256": "sha256:" + "7" * 64, "track": "formal"})
    tfile.write_text(json.dumps(doc))
    rc, env, _ = pl.write(audit_out, ardir, cmd="audit-report")
    assert rc == 1 and "1 audit target(s) have no report" in summary_text(env), summary_text(env)


def test_the_audit_report_counts_a_report_from_the_wrong_directory_as_missing(tmp_path):
    """SR2-03 with SR2-01's binding: a numeric target's report found only under lean-reports/ is no
    report for it."""
    pl, audit_out, ardir = _audit(tmp_path)
    (f,) = sorted((ardir / "numeric-reports" / "reports").glob("*.json"))
    dest = ardir / "lean-reports" / "reports" / f.name
    dest.parent.mkdir(parents=True)
    f.rename(dest)
    rc, env, _ = pl.write(audit_out, ardir, cmd="audit-report")
    assert rc == 1 and "1 audit target(s) have no report" in summary_text(env), summary_text(env)
    assert [r["run"]["kind"] for r in _written(pl)] == ["record"]


# ---------------------------------------------------------------------------
# SEC-08 / RT-04: an earlier lean-judge run counts only on the current base or an ancestor of it
# ---------------------------------------------------------------------------

def _earlier(numeric_report, earlier_base, compare):
    rep = lean_report(numeric_report)
    gate_ = gate_doc(rep, route="solution-formal")                     # base "3" * 40
    api = lean_api(rep, gate=dict(gate_, base_sha=earlier_base))
    if compare is not None:
        api.on("GET", f"/compare/{earlier_base}...{'3' * 40}", compare)
    return gate_, api


@pytest.mark.parametrize("status, ok", [("ahead", True), ("identical", True), ("behind", False),
                                        ("diverged", False)])
def test_an_earlier_run_counts_only_when_its_base_is_an_ancestor_of_the_current_base(tmp_path, numeric_report,
                                                                                    status, ok):
    earlier = "5" * 40
    cmp_ = {"status": status, "merge_base_commit": {"sha": earlier if status in ("ahead", "identical") else "6" * 40}}
    gate_, api = _earlier(numeric_report, earlier, cmp_)
    rc, text = run_verdict(tmp_path, gate_, {}, needs_of(FORMAL_NEEDS), event="pull_request_review",
                           action="submitted", api=api)
    assert (rc == 0) is ok, text


def test_a_compare_error_fails_closed(tmp_path, numeric_report):
    gate_, api = _earlier(numeric_report, "5" * 40, Resp(404, {"message": "Not Found"}))
    rc, text = run_verdict(tmp_path, gate_, {}, needs_of(FORMAL_NEEDS), event="pull_request_review",
                           action="submitted", api=api)
    assert rc == 1 and "required job `lean-judge` is skipped" in text, text


def test_an_earlier_run_listed_against_another_base_branch_never_counts(tmp_path, numeric_report):
    rep = lean_report(numeric_report)
    gate_ = gate_doc(rep, route="solution-formal")
    run = dict(check_run(4001, HEAD, "2026-11-20T10:00:00Z"),
               pull_requests=[{"number": 7, "base": {"ref": "slice/old", "sha": "3" * 40}}])
    rc, text = run_verdict(tmp_path, gate_, {}, needs_of(FORMAL_NEEDS), event="pull_request_review",
                           action="submitted", api=lean_api(rep, run=run))
    assert rc == 1 and "required job `lean-judge` is skipped" in text, text


# ---------------------------------------------------------------------------
# SEC-09: records are strict JSON; meta is copied only from a valid solution
# ---------------------------------------------------------------------------

def _strict(raw: bytes):
    def bad(name):
        raise ValueError(name)
    return json.loads(raw, parse_constant=bad)


def test_a_huge_number_in_a_report_summary_is_rejected_never_written_as_infinity(tmp_path):
    pl = Pipeline(tmp_path)
    plan_out, _ = pl.plan()
    rdir = pl.judge(plan_out)
    (f,) = sorted((rdir / "numeric-reports" / "reports").glob("*.json"))
    rep = json.loads(f.read_text())
    rep["summary"] = {"precision_steps": 1, "big": "__BIG__"}
    f.write_text(json.dumps(rep).replace('"__BIG__"', "1e999"))
    rc, env, _ = pl.write(plan_out, rdir)
    for raw in pl.records().values():
        _strict(raw)
    assert rc == 1 and "REJECTED" in summary_text(env) and "non-finite" in summary_text(env), summary_text(env)
    assert not [n for n in pl.records() if n.startswith("records/")]


def test_meta_from_a_file_that_is_not_a_valid_solution_is_never_copied(tmp_path):
    doc = json.loads(solution_doc(note="meta"))
    doc["meta"] = {"agent": "x", "big": "__BIG__"}
    data = (json.dumps(doc, indent=2) + "\n").replace('"__BIG__"', "1e999").encode()
    path = solution_path(data, "alice")
    pl = Pipeline(tmp_path, solutions={path: data})
    plan_out, _ = pl.plan()
    rdir = pl.judge(plan_out)
    rc, env, _ = pl.write(plan_out, rdir)
    recs = {n: _strict(b) for n, b in pl.records().items() if n.startswith("records/")}
    assert recs, summary_text(env)
    assert all(r["submission"]["meta"] is None for r in recs.values())


def test_meta_of_a_valid_solution_is_copied():
    data = solution_doc(note="meta-ok")
    assert ci.solution_meta(data, "numeric", 100_000) == json.loads(data)["meta"]


# ---------------------------------------------------------------------------
# SEC-10: bot accounts are valid actors, never credited, never reviewers
# ---------------------------------------------------------------------------

def test_a_bot_actor_is_a_valid_actor(tmp_path):
    env = pr_env(tmp_path, None, event="workflow_dispatch", action=None, head_sha="0" * 40,
                 actor="dependabot[bot]", extra={"GITHUB_TRIGGERING_ACTOR": "dependabot[bot]"})
    assert ci.load_event(env).actor == "dependabot[bot]"


@pytest.mark.parametrize("bad", ["[bot]", "a" * 40 + "[bot]", "x[bot]y", "x[bot][bot]", "x y[bot]"])
def test_only_the_bot_login_shape_is_accepted(bad):
    with pytest.raises(ci.CIError):
        ci.v_actor(bad)


def test_a_solution_pr_opened_by_a_bot_fails_the_gate(tmp_path):
    data = solution_doc(note="bot")
    res, *_ = gate(tmp_path, {solution_path(data, "dependabot"): data}, author="dependabot[bot]")
    assert not res.ok and res.message == "a bot account cannot submit a solution", res.message


def test_a_bot_on_the_roster_has_no_role():
    roster = {"people": [{"login": "helper[bot]", "roles": ["scientific", "maintainer"]}]}
    assert ci.roster_roles(roster, "helper[bot]") == set()


def test_a_bot_approval_never_counts(tmp_path):
    api = FakeGitHub().on("GET", "/pulls/7/reviews", [{"user": {"login": "helper[bot]"}, "state": "APPROVED",
                                                       "commit_id": "1" * 40}])
    assert ci.approvals(api, 7) == {}


def test_a_pr_merged_by_a_bot_gets_a_record_without_a_bot_reviewer(tmp_path):
    pl = Pipeline(tmp_path)
    plan_out, _ = pl.plan()
    rdir = pl.judge(plan_out)
    api = pl.api()
    pull = pr_obj(PR_N, "alice", pl.pr_head, merged_at="2026-11-24T12:00:00Z", merge_commit_sha=pl.merge_sha,
                  merged_by="github-merge-queue[bot]")
    api.on("GET", f"/commits/{pl.merge_sha}/pulls", [pull])
    api.on("GET", f"/pulls/{PR_N}", pull)
    rc, env, _ = pl.write(plan_out, rdir, api=api)
    assert rc == 0, summary_text(env)
    (rec,) = [json.loads(b) for n, b in pl.records().items() if n.startswith("records/")]
    assert rec["submission"]["author"] == "alice" and rec["review"]["merged_by"] is None


def test_a_pr_opened_by_a_bot_credits_nobody_and_opens_an_issue(tmp_path):
    pl = Pipeline(tmp_path)
    plan_out, _ = pl.plan()
    rdir = pl.judge(plan_out)
    api = pl.api()
    pull = pr_obj(PR_N, "renovate[bot]", pl.pr_head, merged_at="2026-11-24T12:00:00Z", merge_commit_sha=pl.merge_sha,
                  merged_by="hculap")
    api.on("GET", f"/commits/{pl.merge_sha}/pulls", [pull])
    api.on("GET", f"/pulls/{PR_N}", pull)
    rc, env, api = pl.write(plan_out, rdir, api=api)
    assert rc == 0, summary_text(env)
    assert not [n for n in pl.records() if n.startswith("records/")]
    (issue,) = api.posts("/issues")
    assert issue["title"].startswith("author mismatch: selftest/n-0002 ") and "`renovate[bot]`" in issue["body"]


# ---------------------------------------------------------------------------
# SEC-11: the token never follows a redirect
# ---------------------------------------------------------------------------

class _Server:
    """A local HTTP server that answers every GET with `status` and `headers`, and records each
    request's Authorization header."""

    def __init__(self, status: int = 200, headers: dict | None = None, body: bytes = b"{}"):
        seen = self.seen = []

        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                seen.append((self.path, self.headers.get("Authorization")))
                self.send_response(status)
                for k, v in (headers or {}).items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *a):
                pass
        self.httpd = http.server.HTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


def test_a_write_without_a_body_sends_content_length_zero():
    """tools/dev/lockdown.py enables private vulnerability reporting with a bodiless PUT (R-D-253)."""
    seen = []

    class H(http.server.BaseHTTPRequestHandler):
        def do_PUT(self):  # noqa: N802
            seen.append((self.path, self.headers.get("Content-Length"), self.headers.get("Content-Type")))
            self.send_response(204)
            self.end_headers()

        def do_GET(self):  # noqa: N802
            seen.append((self.path, self.headers.get("Content-Length"), self.headers.get("Content-Type")))
            self.send_response(200)
            self.send_header("Content-Length", "2")
            self.end_headers()
            self.wfile.write(b"{}")

        def log_message(self, *a):
            pass
    httpd = http.server.HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        gh = ci.GitHub("acme/opp", "t", base=f"http://127.0.0.1:{httpd.server_address[1]}")
        assert gh.request("PUT", "/private-vulnerability-reporting") is None
        assert gh.get("/pulls") == {}
        assert seen == [("/repos/acme/opp/private-vulnerability-reporting", "0", "application/json"),
                        ("/repos/acme/opp/pulls", None, None)]
    finally:
        httpd.shutdown()
        httpd.server_close()


@pytest.mark.parametrize("code", [301, 302, 307, 308])
def test_an_api_redirect_is_never_followed_with_the_token(code):
    target = _Server(200, body=b'{"leak": true}')
    api_srv = _Server(code, {"Location": f"{target.url}/steal"})
    try:
        gh = ci.GitHub("acme/opp", "secret-token", base=api_srv.url)
        with pytest.raises(ci.APIError) as exc:
            gh.get("/pulls/7")
        assert exc.value.status == code and "redirect" in str(exc.value)
        assert api_srv.seen == [("/repos/acme/opp/pulls/7", "Bearer secret-token")]
        assert target.seen == []
    finally:
        target.close()
        api_srv.close()


def test_absolute_urls_outside_the_api_base_are_refused():
    gh = ci.GitHub("acme/opp", "secret-token")
    assert gh.url("https://api.github.com/repos/acme/opp/actions/artifacts/9/zip").startswith("https://api.github.com/")
    assert gh.url("") == "https://api.github.com/repos/acme/opp"           # the repository (lockdown.py)
    assert gh.url("/pulls/7") == "https://api.github.com/repos/acme/opp/pulls/7"
    for bad in ("https://evil.example/repos/acme/opp", "https://api.github.com.evil.example/x",
                "https://api.github.com@evil.example/x", "http://api.github.com/repos/acme/opp", "pulls",
                "api.github.com/x"):
        with pytest.raises(ci.CIError, match="outside the API"):
            gh.url(bad)


@pytest.mark.parametrize("location, ok", [
    ("https://productionresultssa3.blob.core.windows.net/actions-results/x.zip?sig=1", True),
    ("https://productionresultssa17.blob.core.windows.net/a", True),
    ("http://productionresultssa3.blob.core.windows.net/a", False),
    ("https://evil.blob.core.windows.net/a", False),
    ("https://productionresultssa3.blob.core.windows.net.evil.example/a", False),
    ("https://productionresultssa3.blob.core.windows.net:8443/a", False),
    ("https://user@productionresultssa3.blob.core.windows.net/a", False),
    ("https://api.github.com/repos/acme/opp", False),
])
def test_artifact_downloads_follow_one_redirect_only_to_github_blob_storage(location, ok):
    assert ci.artifact_location_ok(location) is ok


# ---------------------------------------------------------------------------
# SEC-02: ci.py takes no option abbreviation, so a workflow line means exactly what W6 reads in it
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("flag", ["--no-t", "--no-test", "--no-a", "--no-approval"])
def test_ci_takes_no_abbreviated_option(capsys, flag):
    with pytest.raises(SystemExit) as exc:
        ci.build_parser().parse_args(["problem-checks", "--base", "b", "--head", "h", "--out", "o", flag])
    assert exc.value.code == 2
    assert f"unrecognized arguments: {flag}" in capsys.readouterr().err


def test_a_full_option_still_parses():
    a = ci.build_parser().parse_args(["problem-checks", "--base", "b", "--head", "h", "--out", "o", "--no-tests"])
    assert a.no_tests is True and a.no_approvals is False


# ---------------------------------------------------------------------------
# SR3-07: every attempt of a retried request counts against the budget
# ---------------------------------------------------------------------------

def test_every_retry_attempt_is_counted_and_a_budget_stops_the_retries(monkeypatch):
    """SR3-07: `_request` tries a 502 three times, but `_spend` counted one call, so a budget let three
    times as many requests through. Each attempt is spent before it is sent."""
    monkeypatch.setattr(ci.time, "sleep", lambda s: None)
    srv = _Server(status=502, body=b'{"message": "bad gateway"}')
    try:
        gh = ci.GitHub("acme/opp", "t", base=srv.url)
        with pytest.raises(ci.APIError, match="HTTP 502"):
            gh.get("/pulls")
        assert len(srv.seen) == 3 and gh.calls == 3, (len(srv.seen), gh.calls)
        with ci.call_budget(gh, 2), pytest.raises(ci.APIError, match="budget is spent"):
            gh.get("/pulls")
        assert len(srv.seen) == 5 and gh.calls == 5, (len(srv.seen), gh.calls)
    finally:
        srv.close()


# ---------------------------------------------------------------------------
# SR3-01: the gate reads the API within a fixed budget, and no cut ever passes anything
# ---------------------------------------------------------------------------

MINE_RUN, LATER = "2026-11-20T09:00:00Z", "2026-11-21T09:00:00Z"


def _gate_world(tmp_path, commits: int = 1, others=(), copies=(), copy_history: int = 0, copy_run: str = LATER,
                reviews: int = 0):
    """Alice's gate on a valid solution in a PR of `commits` commits, each holding the file with one check
    run at MINE_RUN. `others` are open PRs (number, author, [(path, blob)]) holding other bytes; `copies`
    are open PRs (number, author) adding Alice's bytes at their author's path, each with `copy_history`
    earlier commits that change it, every one of them holding the bytes with one run at `copy_run`. Alice's
    PR has `reviews` COMMENTED reviews (SR7-01: the gate counts them)."""
    data = solution_doc(note="sr3")
    mine = solution_path(data, "alice")
    pr = make_pr(tmp_path, {mine: data})
    blob = ci.git_blob_sha(data)
    mine_commits = [f"d{i:039x}" for i in range(commits - 1)] + [pr.head_sha]
    runs = {c: [check_run(10 + i, c, MINE_RUN)] for i, c in enumerate(mine_commits)}
    contents = {(c, mine): blob for c in mine_commits}
    files, path_commits, open_prs = {}, {}, []
    for n, author, fl in others:
        open_prs.append(pr_obj(n, author, _head(n)))
        files[n] = [{"filename": p, "status": "added", "sha": b} for p, b in fl]
    for k, (n, author) in enumerate(copies):
        path = solution_path(data, author, date=f"2026-11-1{k % 10}")
        head = _head(n)
        open_prs.append(pr_obj(n, author, head))
        files[n] = [{"filename": path, "status": "added", "sha": blob}]
        history = [f"e{n:019x}{j:020x}" for j in range(copy_history)]
        path_commits[head] = [{"sha": c} for c in history]
        for j, c in enumerate([head] + history):
            runs[c] = [check_run(1000 * n + j, c, copy_run)]
            contents[(c, path)] = blob
    api = gate_api(pr, open_prs=open_prs, files=files, runs=runs, commits=mine_commits, contents=contents,
                   blobs={blob: data}, path_commits=path_commits,
                   reviews=[{"user": {"login": f"r{k}"}, "state": "COMMENTED", "commit_id": pr.head_sha}
                            for k in range(reviews)])
    return pr, api


def _run_gate(tmp_path, pr, api):
    return ci.run_gate(pr.base, pr.head, ci.load_event(pr_env(tmp_path, pr)), api)[0]


def _calls_to(api, path: str) -> int:
    return sum(1 for _, p, _, _ in api.log if p == path)


def _single(n: int) -> list[tuple[str, str]]:
    """One added solution path naming the PR's author u<n>, with bytes of its own."""
    return [(f"problems/selftest/solutions/n-0002/u{n}/2026-11-20-{n:07x}.json", "b" + f"{n:039x}")]


HEAVY = range(20, 30)


def test_ten_open_prs_of_3000_files_cost_one_call_each(tmp_path):
    """SR3-01, the reviewer's first shape: ten open PRs of 3,000 changed files each, and every gate run
    read all 30 pages of every one of them (315 calls a run). Only a PR whose one changed file is an
    added solution path can merge as it stands, so the first entries of its listing are enough."""
    pr, api = _gate_world(tmp_path, others=[(n, f"h{n}", _sol_files(n, 3000)) for n in HEAVY])
    res = _run_gate(tmp_path, pr, api)
    assert res.ok, res.message
    assert api.calls <= 15, api.calls
    assert all(_calls_to(api, f"/pulls/{n}/files") == 1 for n in HEAVY)
    assert _calls_to(api, "/pulls") == 1        # one open-PR listing serves the PR limits and the duplicates


def test_a_249_commit_solution_pr_is_refused_after_one_page_of_commits(tmp_path):
    """SR3-01, the reviewer's second shape: the gate walked the PR's own 249 commits one by one (255
    calls a run). A solution PR adds one file; more than PR_COMMIT_CAP commits is refused with a reason."""
    pr, api = _gate_world(tmp_path, commits=249)
    res = _run_gate(tmp_path, pr, api)
    assert not res.ok and res.judge == "none", (res.message, api.calls)
    assert f"at most {ci.PR_COMMIT_CAP} commits" in res.message and "squash" in res.message, res.message
    assert api.calls <= 3, api.calls


def test_the_two_shapes_together_stay_within_the_budget(tmp_path):
    pr, api = _gate_world(tmp_path, commits=249, others=[(n, f"h{n}", _sol_files(n, 3000)) for n in HEAVY])
    res = _run_gate(tmp_path, pr, api)
    assert not res.ok and f"at most {ci.PR_COMMIT_CAP} commits" in res.message, (res.message, api.calls)
    assert api.calls <= 3, api.calls
    pr, api = _gate_world(tmp_path / "cap", commits=ci.PR_COMMIT_CAP,
                          others=[(n, f"h{n}", _sol_files(n, 3000)) for n in HEAVY])
    res = _run_gate(tmp_path / "cap", pr, api)
    assert res.ok, res.message
    assert api.calls <= 3 + ci.PR_COMMIT_CAP + len(HEAVY) + 1, api.calls     # + one page of reviews (SR7-01)


def test_the_legitimate_worst_case_passes_within_the_gate_budget(tmp_path):
    """SR3-01: GATE_CALLS is pinned by this shape. Alice's PR is at the commit cap and OPEN_PR_SCAN other
    open solution PRs are read; three of them (D-016's limit for one author) copy her bytes with the
    longest path history SEC-03 reads, every run of theirs later than hers. SR7-01: her PR has the most
    reviews a gate passes, so the review count reads GATE_REVIEW_PAGES pages. The gate passes."""
    copies = [(40, "mallory"), (41, "mallory"), (42, "mallory")]
    others = [(n, f"u{n}", _single(n)) for n in range(100, 100 + ci.OPEN_PR_SCAN - len(copies))]
    pr, api = _gate_world(tmp_path, commits=ci.PR_COMMIT_CAP, others=others, copies=copies,
                          copy_history=ci.PATH_COMMIT_CAP, reviews=ci.GATE_REVIEW_PAGES * 100 - 1)
    res = _run_gate(tmp_path, pr, api)
    assert res.ok, (res.message, api.calls)
    assert _calls_to(api, f"/pulls/{pr.number}/reviews") == ci.GATE_REVIEW_PAGES
    assert api.calls <= ci.GATE_CALLS, api.calls


def test_over_the_budget_the_gate_refuses_and_says_why(tmp_path):
    """SR3-01: a fourth worst-case copy (a second author) takes the same gate over GATE_CALLS. Every
    lookup it could not make might have shown an earlier copy, so the gate refuses (RULES 2.1 b) and
    nothing is accepted; it never passes on what it did not read."""
    copies = [(40, "mallory"), (41, "mallory"), (42, "mallory"), (43, "trudy")]
    others = [(n, f"u{n}", _single(n)) for n in range(100, 100 + ci.OPEN_PR_SCAN - len(copies))]
    pr, api = _gate_world(tmp_path, commits=ci.PR_COMMIT_CAP, others=others, copies=copies,
                          copy_history=ci.PATH_COMMIT_CAP)
    res = _run_gate(tmp_path, pr, api)
    assert not res.ok and res.judge == "none", (res.message, api.calls)
    assert "read limit" in res.message and "nothing was accepted" in res.message, res.message
    assert api.calls == ci.GATE_CALLS, api.calls


@pytest.mark.parametrize("copy_run", [LATER, "2026-11-19T09:00:00Z"], ids=["later-copy", "earlier-copy"])
def test_a_budget_cut_at_any_call_refuses_the_gate(tmp_path, copy_run):
    """SR3-01: a budget cut at every call of the run, the other PR's lookup included, refuses the gate
    with the read-limit message; only the whole run decides. Against an earlier copy that is
    duplicate-content, so no cut ever passes a later copy; against a later one, the full run passes."""
    world = {"copies": [(40, "mallory")], "copy_history": 2, "copy_run": copy_run}
    pr, api = _gate_world(tmp_path / "full", **world)
    full = _run_gate(tmp_path / "full", pr, api)
    calls = api.calls
    if copy_run == LATER:
        assert full.ok, full.message
    else:
        assert not full.ok and full.message == MSG["duplicate-content"], full.message
    assert any(p == "/commits" for _, p, _, _ in api.log), "the run reaches the copy's lookup"
    for cut in range(calls):
        pr, api = _gate_world(tmp_path / str(cut), **world)
        with ci.call_budget(api, cut):
            res = _run_gate(tmp_path / str(cut), pr, api)
        assert not res.ok and res.judge == "none", (cut, res.message)
        assert "read limit" in res.message, (cut, res.message)


def test_more_open_solution_prs_than_the_scan_reads_refuse_the_gate(tmp_path):
    """SR3-01: past OPEN_PR_SCAN other open PRs the gate cannot order them all, so it refuses before
    reading any of their files."""
    others = [(n, f"u{n}", _single(n)) for n in range(100, 101 + ci.OPEN_PR_SCAN)]
    pr, api = _gate_world(tmp_path, others=others)
    res = _run_gate(tmp_path, pr, api)
    assert not res.ok and f"more than {ci.OPEN_PR_SCAN} other open pull requests" in res.message, res.message
    assert not any(p.endswith("/files") for _, p, _, _ in api.log), api.calls


@pytest.mark.parametrize("status", [403, 429])
def test_a_rate_limited_lookup_of_the_original_never_lets_a_later_copy_pass(tmp_path, status):
    """SR3-01: GitHub answers 403 or 429 once the hourly allowance is spent. Bob's file came first; a
    rate-limited read of his path history was "unknown, never earlier" and Alice's later copy passed.
    It is a read limit too, so the gate refuses."""
    res = _dup_gate(tmp_path, Resp(status, {"message": "API rate limit exceeded"}))
    assert not res.ok and res.judge == "none", res.message
    assert "read limit" in res.message and f"HTTP {status}" in res.message, res.message


# ---------------------------------------------------------------------------
# SR4-01: GitHub serves at most 1,000 runs of a filtered run listing; reaching that is a read limit
# ---------------------------------------------------------------------------

CAPPED = 2500                       # the total_count of the observed listing (python/cpython, event=pull_request)
OLDEST, BOB_RUN, NEWEST = "2026-11-18T09:00:00Z", "2026-11-19T09:00:00Z", "2026-11-22T09:00:00Z"


def _capped_runs(head: str, newest: str, oldest: str = OLDEST, total: int = CAPPED) -> list[dict]:
    """`total` check-pr runs on `head`, newest first as GitHub lists them: all at `newest` but the last,
    the head's true earliest run at `oldest`, which lies past the 1,000 runs GitHub serves."""
    return [check_run(100_000 + total - j, head, newest) for j in range(total - 1)] + [check_run(100_000, head, oldest)]


def test_the_fake_has_githubs_shape_past_the_cap():
    """The fixture the tests below stand on: pages 1 to 10 carry the true total, page 11 is empty and
    says total_count 0 (sr4-01-github-cap-probe in the round 5 evidence)."""
    api = FakeGitHub().on("GET", "/actions/runs", runs_payload(_capped_runs("a" * 40, NEWEST)))
    p10 = api.get("/actions/runs", {"event": "pull_request", "per_page": 100, "page": 10})
    p11 = api.get("/actions/runs", {"event": "pull_request", "per_page": 100, "page": 11})
    assert (len(p10["workflow_runs"]), p10["total_count"]) == (100, CAPPED)
    assert (len(p11["workflow_runs"]), p11["total_count"]) == (0, 0)


@pytest.mark.parametrize("count", [1000, CAPPED])
def test_a_filtered_run_listing_that_reaches_the_cap_is_a_read_limit(count):
    """SR4-01: a listing of 1,000 runs is either complete or cut by GitHub, and nothing tells them apart;
    one past it reads 1,000 runs and then an empty page with total_count 0. Both are read limits, never
    a complete listing and never "unknown"."""
    api = FakeGitHub().on("GET", "/actions/runs", runs_payload(_capped_runs("a" * 40, NEWEST, total=count)))
    with pytest.raises(ci.ReadLimit):
        ci.Priority(api).check_runs("a" * 40)
    assert [p.get("head_sha") for _, _, p, _ in api.log] == ["a" * 40] * 10, "pages 1 to 10, never page 11"


def test_a_run_listing_below_the_cap_is_read_in_full():
    api = FakeGitHub().on("GET", "/actions/runs", runs_payload(_capped_runs("a" * 40, NEWEST, total=999)))
    runs = ci.Priority(api).check_runs("a" * 40)
    assert len(runs) == 999 and min(r["created_at"] for r in runs) == OLDEST


def test_a_listing_shorter_than_its_largest_total_count_is_a_read_limit():
    """SR4-01: `paginate` kept the last page's total_count, so a later page that says 0 hid a cut
    listing. It keeps the largest one it saw."""
    pages = {1: {"total_count": 250, "jobs": [{"id": j} for j in range(100)]},
             2: {"total_count": 0, "jobs": [{"id": j} for j in range(100, 150)]}}

    class Paged(FakeGitHub):
        def _request(self, method, path, params, body):
            self.log.append((method, path, dict(params or {}), body))
            return 200, pages[int(params["page"])]
    with pytest.raises(ci.ReadLimit, match="150 of 250"):
        Paged().paginate("/actions/runs/1/jobs", key="jobs")


def test_a_listing_past_the_pages_paginate_reads_is_a_read_limit():
    """SR3-01: past `max_pages` full pages the rest is not read, and that is a read limit too."""
    api = FakeGitHub().on("GET", "/pulls", [{"number": n} for n in range(301)])
    with pytest.raises(ci.ReadLimit, match="more than 3 pages"):
        api.paginate("/pulls", {"state": "open"}, max_pages=3)
    assert len(api.log) == 3
    assert len(FakeGitHub().on("GET", "/pulls", [{"number": n} for n in range(299)]).paginate("/pulls", max_pages=3)) == 299


def test_a_capped_run_listing_on_the_original_never_lets_a_later_copy_pass(tmp_path):
    """SR3-01, SR4-01: check runs are kept by commit, so anyone can lengthen the run listing of another
    PR's head (a PR of their own from that commit). Bob's file came first, but his head has 2,500 runs
    and his earliest is the oldest. GitHub serves the newest 1,000 (10 full pages, then an empty page
    with total_count 0); that was read as complete and Alice's later copy passed. It refuses now."""
    data = solution_doc(note="shared")
    mine, theirs = solution_path(data, "alice"), solution_path(data, "bob")
    other_sha = "b" * 40
    pr = make_pr(tmp_path, {mine: data})
    blob = ci.git_blob_sha(data)
    api = gate_api(pr, open_prs=[pr_obj(3, "bob", other_sha)],
                   files={3: [{"filename": theirs, "status": "added", "sha": blob}]},
                   runs={pr.head_sha: [check_run(1, pr.head_sha, MINE_RUN)],
                         other_sha: _capped_runs(other_sha, LATER, BOB_RUN)},
                   contents={(pr.head_sha, mine): blob, (other_sha, theirs): blob}, blobs={blob: data},
                   path_commits={other_sha: [{"sha": other_sha}]})
    res = _run_gate(tmp_path, pr, api)
    assert not res.ok and res.judge == "none", res.message
    assert "read limit" in res.message and "the most GitHub serves" in res.message, res.message
    assert api.calls <= ci.GATE_CALLS, api.calls


def _alice_capped(tmp_path, **kw):
    """Alice's PR whose head has 2,500 runs, her true earliest (OLDEST) past the cap."""
    data = solution_doc(note="shared")
    mine = solution_path(data, "alice")
    pr = make_pr(tmp_path, {mine: data}, prepare=kw.pop("prepare", None))
    blob = ci.git_blob_sha(data)
    runs = kw.pop("runs", {}) | {pr.head_sha: _capped_runs(pr.head_sha, NEWEST)}
    contents = kw.pop("contents", {}) | {(pr.head_sha, mine): blob}
    api = gate_api(pr, runs=runs, contents=contents, blobs={blob: data}, **kw)
    return pr, api, data, mine


def test_a_capped_run_listing_on_the_prs_own_head_is_a_read_limit_never_a_later_earliest_run(tmp_path):
    """SR4-01: anyone can add runs to Alice's commit. With her earliest run past the cap, her earliest_run
    came out at NEWEST, so Bob's later copy (BOB_RUN) looked earlier and the original was refused as a
    copy. Her own lookup now stops at the cap: the gate refuses as a read limit, and nothing is ordered."""
    data = solution_doc(note="shared")
    theirs, other_sha = solution_path(data, "bob"), "b" * 40
    blob = ci.git_blob_sha(data)
    pr, api, _, mine = _alice_capped(
        tmp_path, open_prs=[pr_obj(3, "bob", other_sha)],
        files={3: [{"filename": theirs, "status": "added", "sha": blob}]},
        runs={other_sha: [check_run(2, other_sha, BOB_RUN)]}, contents={(other_sha, theirs): blob},
        path_commits={other_sha: [{"sha": other_sha}]})
    res = _run_gate(tmp_path, pr, api)
    assert not res.ok and res.judge == "none", res.message
    assert "read limit" in res.message and res.message != MSG["duplicate-content"], res.message
    with pytest.raises(ci.ReadLimit):
        ci.Priority(api).earliest_run(pr.number, mine, blob)


def test_a_capped_run_listing_never_makes_the_original_a_copy_of_a_file_on_main(tmp_path):
    """SR4-01, RULES 2.1 (a): Bob's copy is on main with a record first seen at 2026-11-21; Alice's PR
    is the original, its earliest run (OLDEST) past the cap. Read as complete, her earliest run was
    NEWEST and `_base_copies` refused the original as a copy. It is a read limit now."""
    from ci_helpers import Repo, record_file, serve_records
    data = solution_doc(note="shared")
    bob = solution_path(data, "bob")
    rel, raw = record_file(Repo(tmp_path / "probe").root, "selftest/n-0002", data, bob, "2026-11-21T10:00:00Z", "bob")
    pr, api, _, mine = _alice_capped(tmp_path, prepare=lambda origin: origin.write(bob, data))
    serve_records(api, {rel: raw})
    res = _run_gate(tmp_path, pr, api)
    assert not res.ok and res.judge == "none", res.message
    assert "read limit" in res.message and res.message != MSG["duplicate-content"], res.message
    ev = ci.load_event(pr_env(tmp_path, pr))
    gres = ci.GateResult("solution-numeric", ["solution-numeric"], True, head_sha=pr.head_sha, pr=pr.number,
                         problem_id="selftest/n-0002", path=mine, sha256=o.sha256_id(data))
    with pytest.raises(ci.ReadLimit):          # _base_copies' own lookup, as on the formal track
        ci._base_copies(ci.Priority(api), ev, mine, data, "selftest/n-0002", gres, [bob], MSG, None)


def test_the_writer_never_records_a_first_seen_read_from_a_capped_run_listing(tmp_path):
    """SR4-01, RULES 5.6: the merged PR's head has 2,500 runs, its earliest past the cap. Read as
    complete, first_seen came out later than the earliest run and was fixed in the append-only record.
    The write job now fails and writes nothing (RULES 5.6: retried on the next run)."""
    pl = Pipeline(tmp_path)
    runs = {pl.pr_head: _capped_runs(pl.pr_head, FIRST_RUN, "2026-11-19T00:00:00Z")}
    plan_out, _ = pl.plan()
    rdir = pl.judge(plan_out)
    rc, env, _ = pl.write(plan_out, rdir, api=pl.api(runs=runs))
    text = summary_text(env)
    assert rc == 1, text
    assert pl.records() == {}
    assert "the most GitHub serves" in text and "budget is spent" not in text, text


# ---------------------------------------------------------------------------
# SR3-02: lookups only for PRs the gate could accept, spent one PR per author at a time
# ---------------------------------------------------------------------------

def test_a_pr_whose_path_names_someone_else_gets_no_lookups():
    """SR3-02: the gate refuses a solution path whose login is not the PR's author on every revision, so
    the snapshot lists it from its file listing alone and spends no lookup on it."""
    api = _world([(5, "mallory", _sol_files(5, 1, "alice"))], history=ci.PATH_COMMIT_CAP)
    doc, errors = _snapshot(api)
    assert [path for _, path, _, _ in api.log] == ["/pulls", "/pulls/5/files"]
    (f,) = doc["prs"][0]["files"]
    assert f["earliest_run"] is None and f["sha256"] is None and errors == []


def test_a_few_authors_with_many_prs_cannot_starve_another_authors_lookup():
    """SR3-02, the reviewer's starvation case: Mallory's ten low-numbered worst-case PRs took the whole
    snapshot budget in number order (PR_SNAPSHOT_CALLS each) and Ada's PR #50 was left out. The budget is
    now spent one PR per author per round, so Ada's lookup comes second and keeps its earliest_run; the
    output stays in number order."""
    hostile = [(n, "mallory", _sol_files(n, 1, "mallory")) for n in range(1, 11)]
    ada = (50, "ada", _sol_files(50, 1, "ada"))
    api = _world(hostile + [ada], history=ci.PATH_COMMIT_CAP)
    doc, errors = _snapshot(api)
    assert api.calls <= ci.SNAPSHOT_CALLS, api.calls
    by_n = {p["number"]: p for p in doc["prs"]}
    assert 50 in by_n and by_n[50]["files"][0]["earliest_run"] == EARLY, (sorted(by_n), errors[:3])
    assert [p["number"] for p in doc["prs"]] == sorted(by_n)
    order = [int(p.split("/")[2]) for _, p, _, _ in api.log if p.endswith("/files")]
    assert order[:3] == [1, 50, 2], order
    assert all(f["earliest_run"] in (None, EARLY) for p in doc["prs"] for f in p["files"])


# ---------------------------------------------------------------------------
# SR4-06: the gate reads a copy's records in run order and stops at the first valid one
# ---------------------------------------------------------------------------

AFTER_ALICE = "2026-11-21T10:00:00Z"     # later than Alice's one check run (gate_api: T0, 2026-11-20T10:00:00Z)
BEFORE_ALICE = "2026-11-19T10:00:00Z"


class _Records:
    """Record files of Bob's copy (`bob`, Alice's bytes) on `records`, made from one valid record."""

    def __init__(self, tmp_path):
        from ci_helpers import Repo, record_file
        self.data = solution_doc(note="shared")
        self.bob = solution_path(self.data, "bob")
        _, raw = record_file(Repo(tmp_path / "probe").root, "selftest/n-0002", self.data, self.bob, AFTER_ALICE, "bob")
        self.base = json.loads(raw)
        self.files: dict[str, bytes] = {}

    def add(self, run_id: str, first_seen: str = AFTER_ALICE, kind: str = "record", spec: str | None = None) -> str:
        doc = json.loads(json.dumps(self.base))
        doc["run"].update(run_id=run_id, kind=kind,
                          url=f"https://github.com/acme/opp/actions/runs/{run_id.split('-')[1]}/attempts/1")
        doc["submission"]["first_seen"] = first_seen
        if spec is not None:
            doc["spec"]["spec_id"] = spec
        assert o.validate(doc, "record") == [], o.validate(doc, "record")
        rel = o.record_path("selftest/n-0002", doc["submission"]["sha256"], doc["spec"]["spec_id"], run_id, self.bob)
        self.files[rel] = json.dumps(doc, indent=2).encode()
        return rel

    def broken(self, run_id: str) -> None:
        rel = o.record_path("selftest/n-0002", o.sha256_id(self.data), self.base["spec"]["spec_id"], run_id, self.bob)
        self.files[rel] = b'{"contract": "opp-record/1", "run": '           # cut short: never a valid record

    def gate(self, tmp_path, extra_listing: list[dict] | None = None):
        """Alice's gate on the same bytes, with Bob's file on main and these records."""
        from ci_helpers import serve_records
        alice = solution_path(self.data, "alice")
        pr = make_pr(tmp_path, {alice: self.data}, prepare=lambda origin: origin.write(self.bob, self.data))
        api = serve_records(gate_api(pr, contents={(pr.head_sha, alice): ci.git_blob_sha(self.data)}), self.files)
        if extra_listing:
            folder = next(iter(self.files)).rpartition("/")[0]
            listing = api.routes[("GET", f"/contents/{folder}")]({"ref": "records"}, None)
            api.on("GET", f"/contents/{folder}", listing + extra_listing)
        return _run_gate(tmp_path, pr, api), api


def _blob_reads(api) -> int:
    return sum(1 for _, p, _, _ in api.log if p.startswith("/git/blobs/"))


def test_an_original_whose_copy_on_main_has_a_long_record_history_still_passes(tmp_path):
    """SR4-06: the weekly audit adds a record per result, and the gate read every record of an identical
    file on main inside GATE_CALLS, so past about 150 records an original whose copy merged first could
    never pass. The records are read in run order and the first valid one answers."""
    rec = _Records(tmp_path)
    rec.add("gh-6100-1")
    for k in range(1, 200):
        rec.add(f"gh-{6100 + 7 * k}-1", kind="audit")
    res, api = rec.gate(tmp_path)
    assert res.ok, (res.message, api.calls)
    assert any("came later by priority" in c for c in res.checks), res.checks
    assert _blob_reads(api) == 1, _blob_reads(api)


@pytest.mark.parametrize("earliest, later, ok", [(AFTER_ALICE, BEFORE_ALICE, True), (BEFORE_ALICE, AFTER_ALICE, False)])
def test_the_copys_priority_is_its_earliest_record_by_run_order_as_the_index_reads_it(tmp_path, earliest, later, ok):
    """SR4-06, RULES 5.6: a result's first_seen is that of its earliest record file by run order
    (build_index._derive_result: run order, then spec), so a later computation never moves it. gh-999-1
    is that file, although gh-1000-1 with a smaller spec hash sorts first by name; the gate took the
    smallest first_seen of all records and disagreed with the index."""
    rec = _Records(tmp_path)
    rec.add("gh-999-1", first_seen=earliest, spec="sha256:" + "f" * 64)
    rec.add("gh-1000-1", first_seen=later, kind="reverify", spec="sha256:" + "0" * 64)
    res, api = rec.gate(tmp_path)
    if ok:
        assert res.ok, res.message
    else:
        assert not res.ok and res.message == MSG["duplicate-content"], res.message
    assert _blob_reads(api) == 1, _blob_reads(api)


@pytest.mark.parametrize("broken", [4, 5])
def test_record_reads_are_bounded_and_a_bound_without_a_valid_record_refuses(tmp_path, broken):
    """SR4-06: unreadable record files ahead of the first valid one are skipped up to the bound; past
    it the gate stops at a read limit and accepts nothing (never "no record yet", never "later")."""
    rec = _Records(tmp_path)
    for k in range(broken):
        rec.broken(f"gh-{100 + k}-1")
    rec.add("gh-6100-1")
    res, api = rec.gate(tmp_path)
    if broken < 5:
        assert res.ok, res.message
        assert _blob_reads(api) == broken + 1
    else:
        assert not res.ok and res.judge == "none" and "read limit" in res.message, res.message
        assert _blob_reads(api) == ci.RECORD_READS == 5


def test_a_records_folder_listed_at_the_contents_apis_cap_is_a_read_limit(tmp_path):
    """GitHub's contents API lists at most 1,000 files of a directory ("This API has an upper limit of
    1,000 files for a directory", REST docs, Get repository content). A records folder listed with
    1,000 entries may miss the earliest record, so the gate refuses."""
    rec = _Records(tmp_path)
    rec.add("gh-6100-1")
    spec = o.bare_hex(rec.base["spec"]["spec_id"])
    others = [{"type": "file", "name": f"{spec}.gh-{7000 + k}-1.{k:012x}.json", "sha": f"{k:040x}"} for k in range(999)]
    res, api = rec.gate(tmp_path, extra_listing=others)
    assert not res.ok and res.judge == "none" and "read limit" in res.message, res.message


# ---------------------------------------------------------------------------
# SR5-01: one target whose origin stops at a read limit never stops the others from being written
# ---------------------------------------------------------------------------

OTHER_INSTANCE = "selftest/n-0003"
EARLIEST = "2026-11-18T00:00:00Z"        # path A's true first_seen: its earliest run, on `early`


def _flooded_and_clean(tmp_path, held: str = "later", with_a: bool = True):
    """Three merged paths of PR #12 (the reviewer's writer_blast.py, with a third instance). Path A's
    bytes first appear at `early`; path B's (A's instance, n-0002) and path C's (n-0003) only at the
    head, which carries one run. `held` puts B's report before or after A's in the run (the judge names
    reports by target order, which is path order: the date in the file name sets it). Without `with_a`
    the first commit adds B and C only."""
    a, b = solution_doc(note="flooded"), solution_doc(note="clean")
    c = solution_doc(OTHER_INSTANCE, "other", [["1", "0", "0"], ["0", "1", "0"], ["0", "0", "1"]])
    pa = solution_path(a, "alice")
    pb = solution_path(b, "alice", date="2026-11-19" if held == "first" else "2026-11-21")
    pc = solution_path(c, "alice", instance="n-0003")
    pl = Pipeline(tmp_path, solutions={pa: a, pb: b, pc: c} if with_a else {pb: b, pc: c})
    contents = {(pl.early, pa): ci.git_blob_sha(a), (pl.pr_head, pa): ci.git_blob_sha(a),
                (pl.pr_head, pb): ci.git_blob_sha(b), (pl.pr_head, pc): ci.git_blob_sha(c)}
    return pl, (pa, a), (pb, b), (pc, c), contents


def _runs_of(commit: str) -> str:
    return f"the check-pr run listing of commit {commit}"


def _held_line(pid: str, path: str, waits_for: str, read: str) -> str:
    """SR6-01: a held target's line names the read its stuck target stopped on."""
    return (f"- STUCK (nothing written, nobody credited, retried on the next run) held back: {pid} {path} "
            f"waits for {waits_for} (PR #{PR_N}, stopped on {read})")


def _records_of(pl: Pipeline) -> dict[str, dict]:
    return {json.loads(v)["submission"]["path"]: json.loads(v) for k, v in pl.records().items()
            if k.startswith("records/")}


def _records_head(pl: Pipeline) -> str:
    from ci_helpers import git
    return git(pl.remote, "rev-parse", "records")


def _stuck_write(pl: Pipeline, plan_out, rdir, contents):
    """A write with `early` flooded: 2,500 runs, GitHub serves the newest 1,000, so path A's origin
    stops at a read limit."""
    api = pl.api(runs={pl.early: _capped_runs(pl.early, FIRST_RUN, EARLIEST),
                       pl.pr_head: [check_run(2, pl.pr_head, FIRST_RUN)]}, contents=contents)
    return pl.write(plan_out, rdir, api=api)


def _targets(plan_out) -> dict[str, str]:
    return {t["path"]: t["kind"] for t in json.loads((plan_out / "plan" / "targets.json").read_text())["targets"]}


@pytest.mark.parametrize("held", ["first", "later"])
def test_a_flooded_target_holds_back_its_instance_and_never_stops_another(tmp_path, held):
    """SR5-01: build_writes read every target's origin with no handler, so one ReadLimit (`early` carries
    2,500 runs) failed the whole write and every later run. Isolating the flooded target A then opened a
    credit window: B, on A's instance with a later first_seen, was recorded and shown as the holder
    (not provisional) while A waited. Now A and every record target of its instance are left unwritten
    (no fallback first_seen), whether B's report comes before A's in the run or after it; C, on another
    instance, is written and pushed with its manifest. The job fails; one STUCK line names A, another names
    B as held back for A with A's PR and commit, the FAIL line names both, and one alert issue names A's
    PR, commit and path and lists B."""
    pl, (pa, a), (pb, b), (pc, c), contents = _flooded_and_clean(tmp_path, held)
    plan_out, out = pl.plan()
    assert out["count"] == "3"
    order = list(_targets(plan_out))
    assert (order.index(pb) < order.index(pa)) == (held == "first"), order
    rc, env, api = _stuck_write(pl, plan_out, pl.judge(plan_out), contents)
    text = summary_text(env)
    assert rc == 1, text
    recs = _records_of(pl)
    assert set(recs) == {pc}, text
    assert (recs[pc]["problem"], recs[pc]["result"]["outcome"]) == (OTHER_INSTANCE, "accepted")
    assert recs[pc]["submission"]["first_seen"] == FIRST_RUN
    files = pl.records()
    assert o.manifest_path(o.spec_id(pl.main.root, OTHER_INSTANCE)) in files
    assert o.manifest_path(o.spec_id(pl.main.root, "selftest/n-0002")) not in files   # no record, no manifest
    assert outputs(env)["records_sha"] == _records_head(pl)
    lines = text.splitlines()
    assert _held_line("selftest/n-0002", pb, pa, _runs_of(pl.early)) in lines, text
    (stuck,) = [x for x in lines if x.startswith("- STUCK") and pa in x and "held back" not in x]
    assert f"stopped on {_runs_of(pl.early)}" in stuck, stuck
    assert f"remedy: delete the extra check-pr runs on commit {pl.early}" in stuck, stuck
    assert "1 record(s)" in text and "0 planned target(s) without a valid report" in text, text
    fail = [line for line in lines if line.startswith("**FAIL**")]
    assert len(fail) == 1 and f"pull request #{PR_N}" in fail[0] and _runs_of(pl.early) in fail[0], fail
    assert pa in fail[0] and pb in fail[0] and "held back" in fail[0] and pc not in fail[0], fail
    assert "the most GitHub serves" in text, text
    (issue,) = api.posts("/issues")
    assert issue["title"] == f"record write stopped: selftest/n-0002 {o.bare_hex(o.sha256_id(a))[:12]}"
    assert f"#{PR_N}" in issue["body"] and f"- the read that stopped: {_runs_of(pl.early)}" in issue["body"]
    assert f"`{pa}`" in issue["body"] and "a read limit" in issue["body"]
    assert f"- remedy: a maintainer deletes the extra check-pr runs on commit {pl.early}" in issue["body"]
    assert f"`{pb}` (record, submission `{o.sha256_id(b)}`)" in issue["body"] and pc not in issue["body"]
    assert "the most GitHub serves" not in issue["body"]          # validated values only, no error text


def test_a_reverify_target_on_the_stuck_instance_is_held_back_too(tmp_path):
    """SR5-01 credit window, reverify: B (n-0002) and C (n-0003) are recorded; then a new specification
    makes both reverify targets, and A, merged with it, has the earliest first_seen on n-0002 but its
    origin stops at a read limit. B's reverify record would put B in effect under the new spec, the
    holder while A waits, so it is held back (its report comes before A's in the run); C's reverify is
    written. After the runs are removed the retry writes A's record and B's reverify."""
    pl, (pa, a), (pb, b), (pc, c), contents = _flooded_and_clean(tmp_path, "first", with_a=False)
    plan_out, out = pl.plan()
    assert out["count"] == "2"
    assert pl.write(plan_out, pl.judge(plan_out))[0] == 0
    before = pl.records()
    yaml_p = pl.main.root / "problems" / "selftest" / "problem.yaml"
    text = yaml_p.read_text()
    cur = int(re.search(r"\nversion: (\d+)\n", text).group(1))
    yaml_p.write_text(text.replace(f"\nversion: {cur}\n", f"\nversion: {cur + 1}\n", 1))
    ver = pl.main.root / "problems" / "selftest" / "verifier.py"
    ver.write_text(ver.read_text() + "\n# a change that moves spec_id\n")
    pl.main.write(pa, a)
    pl.solutions[pa] = a
    added = pl.main.commit("A new specification and a solution (#12)")
    plan2, out2 = pl.plan("plan2")
    assert _targets(plan2) == {pa: "record", pb: "reverify", pc: "reverify"}
    order = list(_targets(plan2))
    assert order.index(pb) < order.index(pa), order
    rdir2 = pl.judge(plan2, "reports2")
    pl.run = 7001
    pulls = [pr_obj(PR_N, "alice", pl.pr_head, merged_at="2026-11-24T12:00:00Z", merge_commit_sha=added,
                    merged_by="hculap")]

    def api_with(runs):
        api = pl.api(runs=runs, contents=contents)
        api.on("GET", f"/commits/{added}/pulls", pulls)
        return api
    head_runs = [check_run(2, pl.pr_head, FIRST_RUN)]
    rc, env, api = pl.write(plan2, rdir2, api=api_with({pl.early: _capped_runs(pl.early, FIRST_RUN, EARLIEST),
                                                         pl.pr_head: head_runs}))
    text = summary_text(env)
    assert rc == 1, text
    new = {k: json.loads(v) for k, v in pl.records().items() if k not in before}
    new_recs = [r for k, r in new.items() if k.startswith("records/")]
    assert [(r["submission"]["path"], r["run"]["kind"]) for r in new_recs] == [(pc, "reverify")], text
    assert o.manifest_path(o.spec_id(pl.main.root, OTHER_INSTANCE)) in new
    assert o.manifest_path(o.spec_id(pl.main.root, "selftest/n-0002")) not in pl.records()
    assert _held_line("selftest/n-0002", pb, pa, _runs_of(pl.early)) in text.splitlines(), text
    (fail,) = [line for line in text.splitlines() if line.startswith("**FAIL**")]
    assert pa in fail and pb in fail and pc not in fail, fail
    (issue,) = api.posts("/issues")
    assert f"`{pb}` (reverify, submission `{o.sha256_id(b)}`)" in issue["body"], issue["body"]
    # the retry, the runs deleted: A's record with its earliest run, and B's reverify with B's own first_seen
    plan3, _ = pl.plan("plan3")
    assert _targets(plan3) == {pa: "record", pb: "reverify"}
    rdir3 = pl.judge(plan3, "reports3")
    pl.run = 7002
    rc, env, api = pl.write(plan3, rdir3, api=api_with({pl.early: [check_run(1, pl.early, EARLIEST)],
                                                         pl.pr_head: head_runs}))
    assert rc == 0, summary_text(env)
    recs = [json.loads(v) for k, v in pl.records().items() if k.startswith("records/")]
    got = sorted((r["submission"]["path"], r["run"]["kind"], r["submission"]["first_seen"]) for r in recs)
    assert got == sorted([(pb, "record", FIRST_RUN), (pc, "record", FIRST_RUN), (pc, "reverify", FIRST_RUN),
                          (pa, "record", EARLIEST), (pb, "reverify", FIRST_RUN)]), got
    assert api.posts("/issues") == []


@pytest.mark.parametrize("held", ["first", "later"])
def test_the_retry_writes_the_stuck_target_and_those_it_held_back_with_their_own_first_seen(tmp_path, held):
    """SR5-01 credit window: once the runs on `early` are deleted, the next run plans A and B (C is
    recorded), reads A's earliest run, and writes both: A with its earlier first_seen, so it takes the
    instance's priority it would have lost had B been recorded alone."""
    pl, (pa, a), (pb, b), (pc, c), contents = _flooded_and_clean(tmp_path, held)
    plan_out, _ = pl.plan()
    assert _stuck_write(pl, plan_out, pl.judge(plan_out), contents)[0] == 1
    plan2, out2 = pl.plan("plan2")
    assert out2["count"] == "2" and _targets(plan2) == {pa: "record", pb: "record"}
    rdir2 = pl.judge(plan2, "reports2")
    pl.run = 7001
    api = pl.api(runs={pl.early: [check_run(1, pl.early, EARLIEST)],
                       pl.pr_head: [check_run(2, pl.pr_head, FIRST_RUN)]}, contents=contents)
    rc, env, api = pl.write(plan2, rdir2, api=api)
    assert rc == 0, summary_text(env)
    recs = _records_of(pl)
    assert set(recs) == {pa, pb, pc}
    fa, fb = recs[pa]["submission"], recs[pb]["submission"]
    assert (fa["first_seen"], fa["first_seen_basis"], fa["pr"]) == (EARLIEST, "check-run", PR_N)
    assert (fb["first_seen"], fb["first_seen_basis"], fb["pr"]) == (FIRST_RUN, "check-run", PR_N)
    assert fa["first_seen"] < fb["first_seen"]
    assert {r["run"]["run_id"] for p, r in recs.items() if p != pc} == {"gh-7001-1"}
    assert api.posts("/issues") == []


@pytest.mark.parametrize("where", ["contents", "pulls-of-commit"])
def test_an_api_error_on_one_targets_origin_is_isolated_and_named(tmp_path, where):
    """SR5-01: an API error isolates the same way. A 502 on path A's contents stops A, naming PR #12 and
    the commit it read, holds back B on A's instance and writes C on another; a 502 on the merge commit's
    pull listing stops all three (that commit added them) before any PR is known, and the alerts name the
    adding commit."""
    pl, (pa, a), (pb, b), (pc, c), contents = _flooded_and_clean(tmp_path)
    plan_out, _ = pl.plan()
    rdir = pl.judge(plan_out)
    api = pl.api(contents=contents)
    if where == "contents":
        api.on("GET", f"/contents/{pa}", Resp(502, {"message": "bad gateway"}))
    else:
        api.on("GET", f"/commits/{pl.merge_sha}/pulls", Resp(502, {"message": "bad gateway"}))
    rc, env, api = pl.write(plan_out, rdir, api=api)
    text = summary_text(env)
    assert rc == 1, text
    issues = api.posts("/issues")
    assert issues and all("an API error (HTTP 502)" in i["body"] for i in issues), issues
    if where == "contents":
        assert set(_records_of(pl)) == {pc}
        read = f"the contents of the solution path at commit {pl.early}"
        assert _held_line("selftest/n-0002", pb, pa, read) in text.splitlines(), text
        (issue,) = issues
        assert f"#{PR_N}" in issue["body"] and f"- the read that stopped: {read}" in issue["body"]
        assert "- remedy: none if it was transient: the next run retries" in issue["body"]
        assert f"`{pb}` (record" in issue["body"]
    else:
        assert pl.records() == {}                 # nothing written, no manifest without a record either
        assert len(issues) == 3 and "held back" not in text, text
        assert all("not identified" in i["body"] and pl.merge_sha in i["body"] for i in issues), issues
        assert all(f"- the read that stopped: the pull requests of commit {pl.merge_sha}" in i["body"]
                   for i in issues), issues
        assert "pull request not identified" in text and pl.merge_sha in text, text


def test_one_issue_that_cannot_be_posted_never_drops_the_others():
    """SR5 sweep: write_run opened its issues in a loop after the push, and the first API error dropped
    the rest (and the records_sha output). Each issue is posted on its own now; the failures come back
    so the job fails."""
    api = FakeGitHub().on("GET", "/issues", [])
    api.on("POST", "/issues", lambda p, body: Resp(502, {"message": "bad gateway"}) if body["title"] == "first"
           else {"number": 9})
    failed = ci.open_issues(api, [("first", ["- a"]), ("second", ["- b"])])
    assert [i["title"] for i in api.posts("/issues")] == ["first", "second"]
    assert len(failed) == 1 and failed[0].startswith("first: ") and "502" in failed[0], failed


# ---------------------------------------------------------------------------
# SR5-03: the writer comments only on an issue it opened itself
# ---------------------------------------------------------------------------

def test_an_outsiders_issue_with_the_writers_title_is_never_commented_on():
    """SR5-03 (the reviewer's issue_title.py): open_issue commented on any open issue whose title equalled
    the writer's, whoever opened it, so an outsider's issue caught the writer's alerts. Only an issue
    github-actions[bot] opened counts now, and GitHub is asked for those only."""
    title = "record: the record run rejected selftest/n-0002 0123456789ab"
    api = FakeGitHub()
    api.on("GET", "/issues", [{"number": 5, "title": title, "user": {"login": "mallory"}, "author_association": "NONE"},
                              {"number": 4, "title": title, "user": ci.BOT_NAME}])      # not an object: not the bot's
    api.on("POST", "/issues", {"number": 99})
    ci.open_issue(api, title, ["- body"])
    assert [(m, p) for m, p, _, _ in api.log] == [("GET", "/issues"), ("POST", "/issues")]
    assert api.log[0][2] == {"state": "open", "creator": ci.BOT_NAME}
    # the writer's own open issue of that title gets the comment
    api.on("GET", "/issues", [{"number": 5, "title": title, "user": {"login": "mallory"}},
                              {"number": 3, "title": title, "user": {"login": ci.BOT_NAME}}])
    api.on("POST", "/issues/3/comments", {"id": 2})
    ci.open_issue(api, title, ["- body"])
    assert len(api.posts("/issues/3/comments")) == 1 and len(api.posts("/issues")) == 1


def test_the_writers_issue_listing_is_bounded_and_fails_closed():
    """SR5-03, SR5 sweep: the writer's open issues are listed once a run within ISSUE_PAGES calls. Past
    that no issue is posted (none could be matched to the writer's open one) and each is reported."""
    many = [{"number": n, "title": f"t{n}", "user": {"login": ci.BOT_NAME}} for n in range(1, 1501)]
    api = FakeGitHub().on("GET", "/issues", many)
    failed = ci.open_issues(api, [("a", ["- a"]), ("b", ["- b"])])
    assert len(failed) == 2 and all("could not be listed" in f for f in failed), failed
    assert api.posts() == [] and api.calls <= ci.ISSUE_PAGES


# ---------------------------------------------------------------------------
# SR5-02: the verdict's lookup of an earlier Lean judge run is bounded
# ---------------------------------------------------------------------------

OTHER_HEAD = "2" * 40


def _minutes_before(m: int) -> str:
    from datetime import datetime, timedelta, timezone
    t = datetime(2026, 11, 20, 23, 0, tzinfo=timezone.utc) - timedelta(minutes=m)
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


class _CountedArtifactAPI(FakeGitHub):
    """lean_api's artifact downloads, each counted as the real client counts it."""

    def __init__(self, blobs: dict[str, bytes]):
        super().__init__()
        self.blobs = blobs

    def download(self, url, limit=20 * 1024 * 1024):
        self._spend("artifact download")
        self.log.append(("DOWNLOAD", url, {}, None))
        return self.blobs[url]


def _crowded(rep: dict, n: int, judge_at: int | None, jobs_pages: int | None = None) -> _CountedArtifactAPI:
    """`n` check-pr runs on HEAD, newest first, all awaiting approval (no jobs) but, at position
    `judge_at` (0 is the newest), an earlier run whose gate and lean-judge passed with a matching report
    (lean_api's run 4001). With `jobs_pages`, the newest run's job listing is that many full pages (a
    PR's own workflow file can define many jobs)."""
    from test_verdict import ART, _artifact_zip
    g = gate_doc(rep, route="solution-formal")
    api = _CountedArtifactAPI({ART.format(8): _artifact_zip([g], "gate.json"), ART.format(9): _artifact_zip([rep])})
    runs = [check_run(20_000 + n - i, HEAD, _minutes_before(i)) for i in range(n)]
    if judge_at is not None:
        runs[judge_at] = check_run(4001, HEAD, _minutes_before(judge_at))
    api.on("GET", "/actions/runs", lambda p, b: runs_payload(runs if p.get("head_sha") == HEAD else []))
    for r in runs:
        api.on("GET", f"/actions/runs/{r['id']}/jobs", {"total_count": 0, "jobs": []})
    if judge_at is not None:
        jobs = [{"name": "gate", "conclusion": "success"}, {"name": "lean-judge / judge", "conclusion": "success"}]
        arts = [{"id": 8, "name": "gate", "expired": False, "archive_download_url": ART.format(8)},
                {"id": 9, "name": "lean-reports", "expired": False, "archive_download_url": ART.format(9)}]
        api.on("GET", "/actions/runs/4001/jobs", {"total_count": 2, "jobs": jobs})
        api.on("GET", "/actions/runs/4001/artifacts", {"total_count": 2, "artifacts": arts})
    if jobs_pages is not None:
        page = [{"name": f"job {k}", "conclusion": "success"} for k in range(100)]
        api.on("GET", f"/actions/runs/{runs[0]['id']}/jobs",
               lambda p, b: {"total_count": 100 * jobs_pages, "jobs": page})
    return api


def _review_verdict(tmp_path, numeric_report, api):
    gate_ = gate_doc(lean_report(numeric_report), route="solution-formal")
    return run_verdict(tmp_path, gate_, {}, needs_of(FORMAL_NEEDS), event="pull_request_review",
                       action="submitted", api=api)


def _jobs_listings(api) -> int:
    return sum(1 for _, p, _, _ in api.log if p.endswith("/jobs"))


@pytest.mark.W4
@pytest.mark.parametrize("judge_at, ok", [(None, False), (0, True), (ci.LEAN_LOOKUP_RUNS - 1, True),
                                          (ci.LEAN_LOOKUP_RUNS, False), (998, False)])
def test_a_review_on_a_head_with_999_runs_stays_within_the_lookup_budget(tmp_path, numeric_report, judge_at, ok):
    """SR5-02 (the reviewer's verdict_calls.py): one review on a head with 999 runs listed them and read
    every run's jobs, 1,009 calls, about the token's hourly budget. The lookup now examines the newest
    LEAN_LOOKUP_RUNS runs within LEAN_LOOKUP_CALLS calls. An earlier judge run among them is still
    reused (W4); one further back is not found and the verdict fails closed."""
    api = _crowded(lean_report(numeric_report), 999, judge_at)
    rc, text = _review_verdict(tmp_path, numeric_report, api)
    assert (rc == 0) is ok, text
    if not ok:
        assert "**FAIL**" in text and "required job `lean-judge` is skipped" in text, text
    assert api.calls <= ci.LEAN_LOOKUP_CALLS, api.calls
    assert _jobs_listings(api) <= ci.LEAN_LOOKUP_RUNS


def test_a_lookup_past_its_call_budget_fails_the_verdict_closed(tmp_path, numeric_report):
    """SR5-02: a run whose job listing runs past the lookup's budget stops the lookup at a read limit,
    and the verdict fails and says why."""
    api = _crowded(lean_report(numeric_report), 3, judge_at=1, jobs_pages=45)
    rc, text = _review_verdict(tmp_path, numeric_report, api)
    assert rc == 1 and "**FAIL**" in text, text
    assert "the lookup of an earlier `lean-judge` run stopped" in text and "budget is spent" in text, text
    assert api.calls == ci.LEAN_LOOKUP_CALLS


def test_a_head_at_githubs_run_cap_still_refuses_the_reuse(tmp_path, numeric_report):
    """SR5-02 keeps SR4-01: the lookup still reads the capped run listing, so a head at GitHub's
    1,000-run cap refuses as before, even when the judge run is the newest."""
    api = _crowded(lean_report(numeric_report), 1000, judge_at=0)
    rc, text = _review_verdict(tmp_path, numeric_report, api)
    assert rc == 1 and "the most GitHub serves" in text, text
    assert _jobs_listings(api) == 0 and api.calls == 10


@pytest.mark.parametrize("case", ["gate-failed", "gate-job-failed", "other-head"])
def test_no_lookup_is_made_when_the_verdict_fails_anyway(tmp_path, numeric_report, case):
    """SR5-02: the lookup can only turn `lean-judge` green, so it is skipped when anything else already
    fails the verdict (cmd_verdict fails it in each of these cases)."""
    rep = lean_report(numeric_report)
    api = _crowded(rep, 999, judge_at=0)
    gate_ = gate_doc(rep, route="solution-formal", ok=case != "gate-failed",
                     head=OTHER_HEAD if case == "other-head" else HEAD)
    needs = dict(FORMAL_NEEDS, gate="failure" if case == "gate-job-failed" else "success")
    rc, text = run_verdict(tmp_path, gate_, {}, needs_of(needs), event="pull_request_review", action="submitted",
                           api=api)
    assert rc == 1 and "**FAIL**" in text, text
    assert api.log == [], api.log


# ---------------------------------------------------------------------------
# SR5 sweep: a route check reads a PR's reviews once, within REVIEW_PAGES calls
# ---------------------------------------------------------------------------

def _review_listings(api) -> int:
    return sum(1 for _, p, _, _ in api.log if p.endswith("/reviews"))


def test_a_problem_pr_reads_its_reviews_once_whatever_its_families_and_roles(tmp_path):
    """SR5 sweep: problem_route_check listed the reviews once per family and role, each up to 50 pages,
    on every review and push. A formal family needs two roles; the listing is read once."""
    from ci_helpers import add_formal_family, review
    from test_routes import LEAN_REV, SCI, _formal_env, roster_with_reviewers

    def prepare(origin):
        roster_with_reviewers(origin)
        _formal_env(origin)
        add_formal_family(origin)
    pr = make_pr(tmp_path, {"problems/selftest-lean/statement.md": "# reworded\n"}, prepare=prepare)
    api = gate_api(pr, reviews=[review(u, "APPROVED", pr.head_sha) for u in (SCI, LEAN_REV)])
    ev = ci.load_event(pr_env(tmp_path, pr))
    changed = o.git_changes(pr.head, pr.base_sha, pr.head_sha)
    _, errors, _ = ci.problem_route_check(pr.base, pr.head, ev, changed, POLICY, api, run_tests=False)
    assert errors == [], errors
    assert _review_listings(api) == 1


@pytest.mark.parametrize("route", ["problem-checks", "decision-checks", "formal-env-checks"])
def test_a_review_listing_past_its_pages_fails_the_route_check_closed(tmp_path, route):
    """SR5 sweep: anyone can review a public PR. A listing longer than REVIEW_PAGES pages is a read limit:
    the check fails within REVIEW_PAGES calls and never reads what it did not see as no approval needed."""
    from ci_helpers import review
    from test_routes import DEC_PATH, RECORDS, SCI, dec_prepare, decision, entry, with_solution
    if route == "decision-checks":
        pr = make_pr(tmp_path, {DEC_PATH: decision([entry()])}, prepare=dec_prepare(), records=RECORDS)
    else:
        files = {"problem-checks": {"problems/selftest/statement.md": "# new\n"},
                 "formal-env-checks": {"formal/lean-toolchain": "leanprover/lean4:v9\n"}}[route]
        pr = make_pr(tmp_path, files, prepare=with_solution)
    reviews = [review(SCI, "APPROVED", pr.head_sha)] + [review("someone", "COMMENTED", pr.head_sha)] * 1500
    api = gate_api(pr, reviews=reviews)
    env = pr_env(tmp_path, pr)
    args = [route, "--base", str(pr.base), "--head", str(pr.head)]
    if route != "decision-checks":
        args += ["--out", str(tmp_path / "o")] + (["--no-tests"] if route == "problem-checks" else [])
    rc = ci.main(args, api=api, env=env)
    text = summary_text(env)
    assert rc == 1 and "**FAIL**" in text and f"more than {ci.REVIEW_PAGES} pages" in text, text
    assert _review_listings(api) == ci.REVIEW_PAGES and api.calls <= ci.REVIEW_PAGES


# ---------------------------------------------------------------------------
# SR6-01: a record's review is the review of the merge; a reverify repeats its earliest record
# SR6-02: a refused answer on one target's origin read stops that target only
# ---------------------------------------------------------------------------

MERGED_AT = "2026-11-24T12:00:00Z"          # the merge of Pipeline's PR #12
AFTER_MERGE = "2026-11-25T08:00:00Z"


def _review_calls(api) -> int:
    return sum(1 for _, p, _, _ in api.log if p == f"/pulls/{PR_N}/reviews")


def _origin_calls(api) -> list:
    """The calls of a first_seen/review read (RULES 5.6): the merge commit's PRs, the PR, its commits and
    reviews, contents at a commit, and a commit's run listing (not the write run's own /actions/runs/<id>)."""
    return [(m, p, q) for m, p, q, _ in api.log
            if p.startswith(("/commits/", "/pulls/", "/contents/")) or (p == "/actions/runs" and "head_sha" in q)]


def _new_spec(pl: Pipeline) -> None:
    """A new specification (version bump and a changed verifier): every recorded path becomes a reverify
    target."""
    yaml_p = pl.main.root / "problems" / "selftest" / "problem.yaml"
    text = yaml_p.read_text()
    cur = int(re.search(r"\nversion: (\d+)\n", text).group(1))
    yaml_p.write_text(text.replace(f"\nversion: {cur}\n", f"\nversion: {cur + 1}\n", 1))
    ver = pl.main.root / "problems" / "selftest" / "verifier.py"
    ver.write_text(ver.read_text() + "\n# a change that moves spec_id\n")
    pl.main.commit("A new specification")


def test_a_review_flood_after_the_merge_never_blocks_the_records_of_that_pr(tmp_path):
    """SR6-01 (the reviewer's probe P1): anyone can post reviews on a public PR and nobody can delete them.
    The writer read all of the merged PR's reviews (50 pages), so 5,001 COMMENTED reviews left every
    target of the PR stuck for good, and the alert advised deleting check-pr runs. A record's review is
    the review of the merge (RULES 3.2): the listing is read up to the merge, once a run, so the PR's three
    targets are written with the approval given before the merge, in one call."""
    from ci_helpers import review
    pl, (pa, a), (pb, b), (pc, c), contents = _flooded_and_clean(tmp_path)
    plan_out, _ = pl.plan()
    rdir = pl.judge(plan_out)
    api = pl.api(contents=contents)
    flood = [review("hculap", "APPROVED", pl.pr_head)]
    flood += [review(f"user{k}", "COMMENTED", pl.pr_head, AFTER_MERGE) for k in range(5001)]
    api.on("GET", f"/pulls/{PR_N}/reviews", flood)
    rc, env, api = pl.write(plan_out, rdir, api=api)
    assert rc == 0, summary_text(env)
    recs = _records_of(pl)
    assert set(recs) == {pa, pb, pc}
    assert all(r["review"] == {"approved_by": ["hculap"], "merged_by": "hculap", "merged_at": MERGED_AT}
               for r in recs.values()), recs
    assert _review_calls(api) == 1
    assert api.posts("/issues") == []


T_BEFORE = "2026-11-20T10:00:00Z"


@pytest.mark.parametrize("reviews, approved", [
    ([("hculap", "APPROVED", T_BEFORE), ("bob", "APPROVED", AFTER_MERGE)], ["hculap"]),       # after: not counted
    ([("hculap", "APPROVED", T_BEFORE), ("hculap", "CHANGES_REQUESTED", AFTER_MERGE)], ["hculap"]),
    ([("hculap", "APPROVED", T_BEFORE), ("hculap", "CHANGES_REQUESTED", "2026-11-24T11:59:59Z")], []),
    ([("hculap", "APPROVED", MERGED_AT)], ["hculap"]),                                          # at the merge
    ([("hculap", "PENDING", None), ("bob", "APPROVED", None), ("carol", "APPROVED", "2026-11-24 10:00")], []),
    ([("hculap", "APPROVED", T_BEFORE), ("hculap", "COMMENTED", T_BEFORE)], ["hculap"]),
    ([("bob", "COMMENTED", AFTER_MERGE), ("hculap", "APPROVED", T_BEFORE)], ["hculap"]),       # same page
])
def test_only_reviews_submitted_by_the_merge_count(reviews, approved):
    """SR6-01: an approval submitted after `merged_at` is not part of the merge's review, nor is a later
    change request; one submitted by the merge is. A review without a valid `submitted_at` (PENDING has
    none) is skipped. As before, the latest non-comment review of a login decides. A review listed after a
    post-merge one on the same page still counts: that page is read to its end at no extra call."""
    from ci_helpers import review
    api = FakeGitHub().on("GET", "/pulls/12/reviews", [review(u, s, "c" * 40, at) for u, s, at in reviews])
    assert sorted(ci.merge_approvals(api, 12, MERGED_AT)) == approved
    assert _review_calls(api) == 1


def test_the_review_listing_is_read_up_to_the_first_page_past_the_merge():
    """SR6-01: 150 reviews before the merge (an approval among them on page 2), then 5,000 after it: two
    pages are read, and nothing after the page where the merge is passed."""
    from ci_helpers import review
    before = [review(f"u{k}", "COMMENTED", "c" * 40) for k in range(150)]
    before[120] = review("hculap", "APPROVED", "c" * 40)
    after = [review(f"v{k}", "COMMENTED", "c" * 40, AFTER_MERGE) for k in range(5000)]
    api = FakeGitHub().on("GET", "/pulls/12/reviews", before + after)
    assert ci.merge_approvals(api, 12, MERGED_AT) == {"hculap": "c" * 40}
    assert _review_calls(api) == 2


def test_a_review_flood_before_the_merge_is_stuck_and_the_alert_names_the_review_listing(tmp_path):
    """SR6-01: more than REVIEW_PAGES pages of reviews before the merge is still a read limit, within
    REVIEW_PAGES calls. The alert and the STUCK and FAIL lines name the review listing of the PR, and
    the remedy says what is true: reviews cannot be deleted, so no API step clears it."""
    from ci_helpers import review
    pl = Pipeline(tmp_path)
    plan_out, _ = pl.plan()
    rdir = pl.judge(plan_out)
    api = pl.api()
    api.on("GET", f"/pulls/{PR_N}/reviews", [review("hculap", "APPROVED", pl.pr_head)]
           + [review(f"user{k}", "COMMENTED", pl.pr_head) for k in range(ci.REVIEW_PAGES * 100)])
    rc, env, api = pl.write(plan_out, rdir, api=api)
    text = summary_text(env)
    assert rc == 1 and pl.records() == {}, text
    assert _review_calls(api) == ci.REVIEW_PAGES
    read = f"the review listing of pull request #{PR_N}"
    (stuck,) = [x for x in text.splitlines() if x.startswith("- STUCK")]
    assert f"stopped on {read}" in stuck and "no API remedy, reviews cannot be deleted" in stuck, stuck
    (fail,) = [x for x in text.splitlines() if x.startswith("**FAIL**")]
    assert read in fail and "reviews cannot be deleted" in fail, fail
    (issue,) = api.posts("/issues")
    body = issue["body"]
    assert f"- the read that stopped: {read}" in body, body
    assert (f"the review listing has {ci.REVIEW_PAGES} or more full pages (at least {ci.REVIEW_PAGES * 100:,} "
            "reviews)") in body, body                     # SR7-03: page 11 is never read
    assert f"more than {ci.REVIEW_PAGES} pages" not in body, body
    assert "submitted reviews cannot be deleted" in body and "block the account" in body, body
    assert "check-pr runs" not in body, body


def test_a_reverify_target_repeats_its_earliest_record_and_reads_no_origin(tmp_path):
    """SR6-01, RULES 3.2 and 5.6: a reverify record repeats the submission (first_seen included) and the
    review of the result's earliest record. It used to read them again from the API, so a merged PR whose
    commit was flooded past 1,000 runs, or whose reviews were flooded, could never be reverified. Here both
    are flooded and the reverify is written with no origin call at all."""
    from ci_helpers import review
    pl = Pipeline(tmp_path)
    (path, data), = pl.solutions.items()
    plan_out, _ = pl.plan()
    assert pl.write(plan_out, pl.judge(plan_out))[0] == 0
    (first,) = _records_of(pl).values()
    _new_spec(pl)
    plan2, _ = pl.plan("plan2")
    assert _targets(plan2) == {path: "reverify"}
    rdir2 = pl.judge(plan2, "reports2")
    pl.run = 7001
    api = pl.api(runs={pl.early: _capped_runs(pl.early, FIRST_RUN, EARLIEST),
                       pl.pr_head: _capped_runs(pl.pr_head, FIRST_RUN, EARLIEST)})
    api.on("GET", f"/pulls/{PR_N}/reviews", [review(f"user{k}", "COMMENTED", pl.pr_head) for k in range(5001)])
    rc, env, api = pl.write(plan2, rdir2, api=api)
    assert rc == 0, summary_text(env)
    assert _origin_calls(api) == []
    recs = [json.loads(v) for k, v in pl.records().items() if k.startswith("records/")]
    (rev,) = [r for r in recs if r["run"]["kind"] == "reverify"]
    assert rev["submission"] == first["submission"] and rev["review"] == first["review"]
    assert rev["submission"]["first_seen"] == FIRST_RUN and rev["spec"]["spec_id"] != first["spec"]["spec_id"]


def test_a_reverify_target_without_an_earlier_record_is_stuck_and_never_read_from_the_api(tmp_path):
    """SR6-01: the plan makes a reverify target only beside an earlier record. If the writer finds none
    (here its records branch has none), the target is stuck with that reason; nothing is read from the
    API and nothing is written."""
    from ci_helpers import git
    pl = Pipeline(tmp_path)
    plan_out, _ = pl.plan()
    assert pl.write(plan_out, pl.judge(plan_out))[0] == 0
    _new_spec(pl)
    plan2, _ = pl.plan("plan2")
    rdir2 = pl.judge(plan2, "reports2")
    pl.remote = tmp_path / "empty.git"
    git(tmp_path, "init", "-q", "--bare", str(pl.remote))
    pl.run = 7001
    rc, env, api = pl.write(plan2, rdir2)
    text = summary_text(env)
    assert rc == 1 and pl.records() == {}, text
    assert _origin_calls(api) == []
    read = "the earlier records of this result on records"
    assert any(x.startswith("- STUCK") and f"stopped on {read}" in x for x in text.splitlines()), text
    (issue,) = api.posts("/issues")
    assert f"- the read that stopped: {read}" in issue["body"], issue["body"]
    assert "no valid earlier record or reverify record of this result" in issue["body"]
    assert "- pull request: not read (a reverify repeats its earliest record's)" in issue["body"]


def _refusing_run_listing(pl: Pipeline, at: str, fail):
    runs = {pl.early: [check_run(1, pl.early, EARLIEST)], pl.pr_head: [check_run(2, pl.pr_head, FIRST_RUN)]}

    def listing(params, body):
        if params.get("head_sha") == at:
            fail()
        return runs_payload(runs.get(params.get("head_sha"), []))
    return listing


def test_a_refused_answer_on_one_targets_run_listing_stops_that_target_only(tmp_path):
    """SR6-02 (the reviewer's probe P2): the response parser refuses an answer over 50 MB (and one that is
    not UTF-8, too deep or with duplicate keys) with a CIError, not an APIError, so one such answer on one
    target's origin read stopped the whole write with no alert. It now stops that target only: A is stuck
    and named with the read it stopped on, B (A's instance) is held back with it, C is written."""
    pl, (pa, a), (pb, b), (pc, c), contents = _flooded_and_clean(tmp_path)
    plan_out, _ = pl.plan()
    rdir = pl.judge(plan_out)
    api = pl.api(contents=contents)
    api.on("GET", "/actions/runs", _refusing_run_listing(
        pl, pl.early, lambda: ci.load_api_json(b" " * (ci.MAX_API_BYTES + 1))))   # as GitHub._request parses it
    rc, env, api = pl.write(plan_out, rdir, api=api)
    text = summary_text(env)
    assert rc == 1, text
    assert set(_records_of(pl)) == {pc}, text
    assert outputs(env)["records_sha"] == _records_head(pl)
    assert _held_line("selftest/n-0002", pb, pa, _runs_of(pl.early)) in text.splitlines(), text
    (stuck,) = [x for x in text.splitlines() if x.startswith("- STUCK") and "held back" not in x]
    assert f"stopped on {_runs_of(pl.early)}" in stuck and f"{ci.MAX_API_BYTES + 1} bytes" in stuck, stuck
    (issue,) = api.posts("/issues")
    assert f"- the read that stopped: {_runs_of(pl.early)}" in issue["body"]
    assert "an answer the writer refuses: over the 50 MB limit" in issue["body"]
    assert str(ci.MAX_API_BYTES + 1) not in issue["body"]          # fixed text and validated values only


def test_a_bug_in_one_targets_origin_read_still_fails_the_write_loudly(tmp_path):
    """SR6-02: only the API and parser errors (CIError) are isolated. Any other exception in an origin read
    is a bug: it propagates, and nothing is written or pushed."""
    pl, (pa, a), (pb, b), (pc, c), contents = _flooded_and_clean(tmp_path)
    plan_out, _ = pl.plan()
    rdir = pl.judge(plan_out)
    api = pl.api(contents=contents)

    def bug():
        raise TypeError("a bug in the writer")
    api.on("GET", "/actions/runs", _refusing_run_listing(pl, pl.early, bug))
    with pytest.raises(TypeError, match="a bug in the writer"):
        pl.write(plan_out, rdir, api=api)
    assert pl.records() == {}


# ---------------------------------------------------------------------------
# SR7-01: the gate of a solution PR refuses a review listing of GATE_REVIEW_PAGES full pages
# ---------------------------------------------------------------------------

FORMAL_PATH = "problems/selftest-lean/solutions/v1/alice.lean"


def _flood_gate(tmp_path, track: str, count: int, event: str = "pull_request"):
    """Alice's gate on a valid solution of `track` whose PR has `count` COMMENTED reviews."""
    from ci_helpers import add_formal_family, lean_solution, review
    if track == "numeric":
        data = solution_doc(note="sr7")
        files, prepare = {solution_path(data, "alice"): data}, None
    else:
        files, prepare = {FORMAL_PATH: lean_solution()}, add_formal_family
    action = "submitted" if event == "pull_request_review" else "opened"
    return gate(tmp_path, files, prepare=prepare, env_kw={"event": event, "action": action},
                api_kw={"reviews": [review(f"user{k}", "COMMENTED", "c" * 40) for k in range(count)]})


def _gate_review_calls(api, pr) -> int:
    return sum(1 for _, p, _, _ in api.log if p == f"/pulls/{pr.number}/reviews")


@pytest.mark.parametrize("event", ["pull_request", "pull_request_review"])
@pytest.mark.parametrize("track", ["numeric", "formal"])
@pytest.mark.parametrize("count", [ci.GATE_REVIEW_PAGES * 100, 1001, 5001])
def test_a_solution_pr_with_500_or_more_reviews_is_refused_by_the_gate(tmp_path, track, event, count):
    """SR7-01 (the reviewer's probe_gate): the solution gate read no reviews, so a solution PR merged green
    with 1,001 reviews posted before its merge, and the writer could then never read the review of its
    merge (more than REVIEW_PAGES pages): every record and reverify target of its instance was held back
    for good. The gate now reads the review listing, at most GATE_REVIEW_PAGES pages within as many calls,
    and refuses at GATE_REVIEW_PAGES full pages, naming the count and the remedy, on both tracks and on the
    review-started runs too."""
    res, _, pr, api = _flood_gate(tmp_path, track, count, event)
    assert not res.ok and res.judge == "none", res.message
    assert res.route == f"solution-{track}"
    assert f"{ci.GATE_REVIEW_PAGES * 100} or more reviews" in res.message, res.message
    assert f"reached {ci.GATE_REVIEW_PAGES} full pages" in res.message, res.message
    assert "Close it and open a new pull request with the same file" in res.message, res.message
    assert "interaction limits" in res.message and len(res.message) < 500, res.message
    assert _gate_review_calls(api, pr) == ci.GATE_REVIEW_PAGES
    assert api.calls <= ci.GATE_CALLS


@pytest.mark.parametrize("track", ["numeric", "formal"])
@pytest.mark.parametrize("count", [0, 99, 100, ci.GATE_REVIEW_PAGES * 100 - 1])
def test_a_solution_pr_with_fewer_than_500_reviews_passes_the_gate(tmp_path, track, count):
    """SR7-01: below GATE_REVIEW_PAGES full pages the gate passes and says how many reviews it counted."""
    res, _, pr, api = _flood_gate(tmp_path, track, count)
    assert res.ok, res.message
    assert f"{count} review(s) on the pull request (fewer than {ci.GATE_REVIEW_PAGES * 100})" in res.checks
    assert _gate_review_calls(api, pr) == count // 100 + 1


@pytest.mark.parametrize("answer", [Resp(500, {"message": "boom"}), Resp(404, {"message": "Not Found"}),
                                    {"not": "a list"}])
def test_an_unreadable_review_listing_fails_the_solution_gate_closed(tmp_path, answer):
    """SR7-01: the count is read with the gate's other reads; an error or an answer of the wrong shape
    fails the gate, never passes it unread."""
    data = solution_doc(note="sr7")
    pr = make_pr(tmp_path, {solution_path(data, "alice"): data})
    api = gate_api(pr)
    api.on("GET", f"/pulls/{pr.number}/reviews", answer)
    res = ci.run_gate(pr.base, pr.head, ci.load_event(pr_env(tmp_path, pr)), api)[0]
    assert not res.ok and res.judge == "none", res.message
    assert f"/pulls/{pr.number}/reviews" in res.message, res.message


def test_retries_that_spend_the_review_budget_fail_the_gate_with_the_read_limit_message(tmp_path):
    """SR7-01: the read has a budget of its own (GATE_REVIEW_PAGES calls inside GATE_CALLS), and a retry of a
    temporary error is a call. A budget spent on retries is a read limit, never taken for a flood and never
    a pass."""
    data = solution_doc(note="sr7")
    pr = make_pr(tmp_path, {solution_path(data, "alice"): data})
    api = gate_api(pr)
    api.on("GET", f"/pulls/{pr.number}/reviews", [{"state": "COMMENTED"}] * 450)
    real = api._request

    def flaky(method, path, params, body):
        if path.endswith("/reviews"):
            api._spend(f"{method} {path} (retry)")         # as GitHub._request counts a 502 retry
        return real(method, path, params, body)
    api._request = flaky
    res = ci.run_gate(pr.base, pr.head, ci.load_event(pr_env(tmp_path, pr)), api)[0]
    assert not res.ok and res.judge == "none", res.message
    assert "read limit" in res.message and "or more reviews" not in res.message, res.message


def test_the_review_refusal_is_a_gate_failure_the_verdict_reports(tmp_path):
    """SR7-01: the gate job fails with the refusal in its result, and the verdict fails on it and prints
    it, like every other gate refusal."""
    from ci_helpers import review
    data = solution_doc(note="sr7")
    pr = make_pr(tmp_path, {solution_path(data, "alice"): data})
    env = pr_env(tmp_path, pr, event="pull_request_review", action="submitted")
    api = gate_api(pr, reviews=[review(f"user{k}", "COMMENTED", pr.head_sha) for k in range(1001)])
    out = tmp_path / "gate-out"
    rc = ci.main(["gate", "--base", str(pr.base), "--head", str(pr.head), "--out", str(out)], api=api, env=env)
    assert rc == 1 and outputs(env)["ok"] == "false" and outputs(env)["judge"] == "none"
    assert "500 or more reviews" in summary_text(env)
    assert not (out / "targets").exists()
    doc = json.loads((out / "gate.json").read_text())
    needs = needs_of(dict(NUMERIC_NEEDS, gate="failure", **{"numeric-judge": "skipped"}))
    (tmp_path / "v").mkdir()
    vrc, text = run_verdict(tmp_path / "v", doc, {}, needs, event="pull_request_review", action="submitted")
    assert vrc == 1 and "**FAIL**" in text, text
    assert "the gate failed" in text and "500 or more reviews" in text, text


def test_the_gate_refuses_reviews_well_before_the_writer_stops_reading_them():
    """SR7-01: the writer must never meet a review listing the gate let through. GATE_REVIEW_PAGES is
    strictly below REVIEW_PAGES, and the longest listing a gate passes (GATE_REVIEW_PAGES * 100 - 1
    reviews before the merge), followed by any post-merge flood, is read by merge_approvals in full."""
    from ci_helpers import review
    assert ci.GATE_REVIEW_PAGES < ci.REVIEW_PAGES
    before = [review(f"u{k}", "COMMENTED", "c" * 40) for k in range(ci.GATE_REVIEW_PAGES * 100 - 1)]
    before[-1] = review("hculap", "APPROVED", "c" * 40)
    after = [review(f"v{k}", "COMMENTED", "c" * 40, AFTER_MERGE) for k in range(5000)]
    api = FakeGitHub().on("GET", "/pulls/12/reviews", before + after)
    assert ci.merge_approvals(api, 12, MERGED_AT) == {"hculap": "c" * 40}
    assert _review_calls(api) < ci.REVIEW_PAGES


# ---------------------------------------------------------------------------
# SR8-01: a review submitted after the merge ends the writer's read, so drafts the gate cannot see never
# stall it (SR7-02's read-on rule is reverted; the approval it kept is information only, LATER)
# ---------------------------------------------------------------------------

def _p_a1(between: int = 100) -> list[dict]:
    """The reviewer's probe P-a1, assuming GitHub lists reviews in creation order (unconfirmed): a draft
    created first and submitted after the merge, `between` COMMENTED reviews of the merge, then the
    maintainer's approval."""
    from ci_helpers import review
    items = [review("attacker", "COMMENTED", "c" * 40, AFTER_MERGE)]
    items += [review(f"u{k}", "COMMENTED", "c" * 40, "2026-11-21T00:00:00Z") for k in range(between)]
    return items + [review("hculap", "APPROVED", "c" * 40, "2026-11-23T00:00:00Z")]


def test_a_late_submitted_draft_at_the_head_of_page_1_ends_the_read_and_hides_the_approval_behind_it():
    """The documented limit (SR7-02, deferred to LATER): if the listing is in creation order, a draft created
    first and submitted after the merge ends the read with page 1, and the maintainer's approval on page 2
    is left out of `approved_by`. That field decides neither acceptance nor credit, and reading on past such
    a page is what let drafts the gate cannot see stall the writer (SR8-01)."""
    api = FakeGitHub().on("GET", "/pulls/12/reviews", _p_a1(100))
    assert ci.merge_approvals(api, 12, MERGED_AT) == {}
    assert _review_calls(api) == 1


def test_a_full_page_with_no_dated_review_never_ends_the_read():
    """A full page with no valid `submitted_at` at all (PENDING drafts, which only their author sees) holds
    no review submitted after the merge, so the read goes on to the approval behind it."""
    from ci_helpers import review
    items = [review(f"d{k}", "PENDING", "c" * 40, None) for k in range(100)] + [review("hculap", "APPROVED", "c" * 40)]
    api = FakeGitHub().on("GET", "/pulls/12/reviews", items)
    assert ci.merge_approvals(api, 12, MERGED_AT) == {"hculap": "c" * 40}
    assert _review_calls(api) == 2


@pytest.mark.parametrize("before, after, outcome", [
    (1000, 0, "limit"), (1000, 1, "limit"), (999, 1, "read"),
])
def test_ten_full_pages_with_no_review_after_the_merge_are_a_read_limit_within_ten_calls(before, after, outcome):
    """REVIEW_PAGES full pages with no review submitted after the merge: the read cannot tell whether page
    11 holds more reviews of the merge, so it is a read limit, and its text says what is known (SR7-03).
    One review after the merge on page 10 ends the read there (the gate refuses such a PR at
    GATE_REVIEW_PAGES full pages, SR7-01)."""
    from ci_helpers import review
    items = [review(f"u{k}", "COMMENTED", "c" * 40) for k in range(before)]
    items += [review(f"v{k}", "COMMENTED", "c" * 40, AFTER_MERGE) for k in range(after)]
    api = FakeGitHub().on("GET", "/pulls/12/reviews", items)
    if outcome == "limit":
        with pytest.raises(ci.ReadLimit, match=f"{ci.REVIEW_PAGES} or more full pages "
                                               rf"\(at least {ci.REVIEW_PAGES * 100:,} reviews\), none of them "
                                               "holding a review submitted after the merge"):
            ci.merge_approvals(api, 12, MERGED_AT)
    else:
        assert ci.merge_approvals(api, 12, MERGED_AT) == {}
    assert _review_calls(api) == ci.REVIEW_PAGES


def _draft_freeze(visible: int = 499) -> list[dict]:
    """The reviewer's probe_freeze shape (SR8-01), assuming creation order: the maintainer's approval first,
    then `visible` - 1 COMMENTED reviews of the merge spread over 10 pages of 100, each page filled up with
    drafts of distinct accounts, created before the merge (pending, so the gate never saw them and no
    check-pr run started) and submitted after it. 1,000 entries; every page holds reviews of the merge."""
    from ci_helpers import review
    items, rest, k = [review("hculap", "APPROVED", "c" * 40, T_BEFORE)], visible - 1, 0
    for page in range(10):
        n = rest // (10 - page)
        items += [review("s", "COMMENTED", "c" * 40, T_BEFORE) for _ in range(n)]
        rest -= n
        while len(items) < 100 * (page + 1):
            items.append(review(f"d{k}", "COMMENTED", "c" * 40, AFTER_MERGE))
            k += 1
    return items


@pytest.mark.parametrize("visible", [10, 100, ci.GATE_REVIEW_PAGES * 100 - 1])
def test_drafts_submitted_after_the_merge_end_the_read_on_page_1(visible):
    """SR8-01 (the reviewer's probe_freeze): with SR7-02's rule (read on past any page holding a review of
    the merge), reviews of the merge spread over 10 pages between drafts submitted after the merge made
    every target of the PR a read limit, for good. A review submitted after the merge ends the read with
    its page, so the listing is read in one call and the approval on page 1 counts."""
    listing = _draft_freeze(visible)
    pages = [listing[i:i + 100] for i in range(0, 1000, 100)]
    assert len(listing) == 1000 and sum(r["submitted_at"] <= MERGED_AT for r in listing) == visible
    assert all(any(r["submitted_at"] <= MERGED_AT for r in pg) and any(r["submitted_at"] > MERGED_AT for r in pg)
               for pg in pages)
    api = FakeGitHub().on("GET", "/pulls/12/reviews", listing)
    assert ci.merge_approvals(api, 12, MERGED_AT) == {"hculap": "c" * 40}
    assert _review_calls(api) == 1


def test_a_pr_whose_gate_saw_499_reviews_is_recorded_despite_501_drafts_submitted_after_the_merge(tmp_path):
    """SR8-01 end to end (the reviewer's probe_e2e): before the merge the gate sees the 499 reviews of the
    merge (the drafts are pending and start no check-pr run) and passes. After the merge 501 throwaway
    accounts submit their drafts, which sit between them on every page. The writer writes the record, not
    stuck, with the approval, in one review call; with SR7-02's rule it stopped at the read limit and held
    back the instance for good."""
    listing = _draft_freeze(ci.GATE_REVIEW_PAGES * 100 - 1)
    seen_by_gate = [r for r in listing if r["submitted_at"] <= MERGED_AT]
    assert (len(seen_by_gate), len(listing) - len(seen_by_gate)) == (499, 501)
    data = solution_doc(note="sr8")
    res, _, _, gapi = gate(tmp_path / "gate", {solution_path(data, "alice"): data}, api_kw={"reviews": seen_by_gate})
    assert res.ok, res.message
    assert "499 review(s) on the pull request (fewer than 500)" in res.checks
    pl = Pipeline(tmp_path / "write")
    plan_out, _ = pl.plan()
    rdir = pl.judge(plan_out)
    api = pl.api()
    api.on("GET", f"/pulls/{PR_N}/reviews", listing)
    rc, env, api = pl.write(plan_out, rdir, api=api)
    text = summary_text(env)
    assert rc == 0, text
    (rec,) = _records_of(pl).values()
    assert rec["review"] == {"approved_by": ["hculap"], "merged_by": "hculap", "merged_at": MERGED_AT}, rec
    assert 1 <= _review_calls(api) <= 2 and _review_calls(api) == 1
    assert "STUCK" not in text and api.posts("/issues") == []


# ---------------------------------------------------------------------------
# SR7-03: the alert says what the writer read and why a call budget runs out
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("before", [ci.REVIEW_PAGES * 100, 5000])
def test_the_review_alert_says_10_or_more_full_pages_never_more_than_10(tmp_path, before):
    """SR7-03: at exactly REVIEW_PAGES full pages the alert said "more than 10 pages (1000 reviews)", though
    page 11 is never read. It says what is known: 10 or more full pages, at least 1,000 reviews."""
    from ci_helpers import review
    pl = Pipeline(tmp_path)
    plan_out, _ = pl.plan()
    rdir = pl.judge(plan_out)
    api = pl.api()
    api.on("GET", f"/pulls/{PR_N}/reviews", [review(f"user{k}", "COMMENTED", pl.pr_head) for k in range(before)])
    rc, env, api = pl.write(plan_out, rdir, api=api)
    assert rc == 1 and pl.records() == {}
    assert _review_calls(api) == ci.REVIEW_PAGES
    (issue,) = api.posts("/issues")
    assert ("- stopped at: a read limit: the review listing has 10 or more full pages (at least 1,000 reviews) "
            "and none of them holds a review submitted after the merge, so the reviews of the merge may go on past "
            "page 10, the last the writer reads") \
        in issue["body"], issue["body"]
    (stuck,) = [x for x in summary_text(env).splitlines() if x.startswith("- STUCK")]
    assert "10 or more full pages (at least 1,000 reviews)" in stuck and "more than 10" not in stuck, stuck


def test_a_budget_spent_on_retries_says_retries_count_and_the_next_run_retries(tmp_path):
    """SR7-03: the call budget's alert said "the same read needs as many calls on every run", but a retry
    of a temporary error (HTTP 502, 503 or 504, or a network error) is a call too. Here every page of the
    review listing (350 reviews before the merge) needs two retries, as GitHub._request makes them, so the
    review read's REVIEW_PAGES calls run out on page 4: the alert says the budget ran out, that retries
    count, and that the next run retries."""
    from ci_helpers import review
    pl = Pipeline(tmp_path)
    plan_out, _ = pl.plan()
    rdir = pl.judge(plan_out)
    api = pl.api()
    api.on("GET", f"/pulls/{PR_N}/reviews", [review(f"user{k}", "COMMENTED", pl.pr_head) for k in range(350)])
    real = api._request

    def two_retries(method, path, params, body):
        if path == f"/pulls/{PR_N}/reviews":
            for _ in range(2):
                api._spend(f"{method} {path} (retry)")
        return real(method, path, params, body)
    api._request = two_retries
    rc, env, api = pl.write(plan_out, rdir, api=api)
    text = summary_text(env)
    assert rc == 1 and pl.records() == {}, text
    assert _review_calls(api) == 3, api.log                  # page 4's first retry is past the budget
    read = f"the review listing of pull request #{PR_N}"
    (stuck,) = [x for x in text.splitlines() if x.startswith("- STUCK")]
    assert f"stopped on {read} (remedy: retried on the next run)" in stuck and "budget is spent" in stuck, stuck
    (issue,) = api.posts("/issues")
    body = issue["body"]
    assert f"- the read that stopped: {read}" in body, body
    assert ("- stopped at: the call budget ran out (at most 150 calls for one origin, 10 of them for its reviews; "
            "every retry of a temporary error, HTTP 502, 503 or 504 or a network error, counts as a call)") in body
    assert ("- remedy: the next run retries; if the budget runs out on the same read again, a maintainer looks at "
            "what that read lists") in body, body
    assert "as many calls on every run" not in body and "reviews cannot be deleted" not in body, body
