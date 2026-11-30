"""Regression fixtures for the security findings SEC-01, SEC-03, SEC-08, SEC-09, SEC-10 and SEC-11
(docs/build/REVIEW.md) in tools/ci.py. Each test failed on the code the finding names and passes with
its fix; the workflow halves are in test_workflows.py and tests/dev/test_w6_scan.py."""
from __future__ import annotations

import base64
import http.server
import importlib.util
import json
import sys
import threading
from pathlib import Path

import pytest
from ci_helpers import (FakeGitHub, Resp, check_run, ci, gate_api, make_pr, o, outputs, pr_env, pr_obj,
                        runs_payload, solution_doc, solution_path, summary_text)
from test_records import PR_N, Pipeline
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
