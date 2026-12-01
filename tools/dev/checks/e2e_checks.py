"""Remote acceptance checks backed by tools/dev/e2e.py (W1, W2, W3, W4, W5, W7, W8, W9, W10, I3).

Each check reads the evidence a live scenario wrote (docs/build/evidence/<id>/e2e*.json) and then:
  - refuses stale evidence: `trusted_sha256` must equal the fingerprint of the current tree
    (e2e.fingerprint_worktree), else FAIL "stale: rerun tools/dev/e2e.py <scenario>";
  - re-fetches every recorded run (by id and attempt) and its jobs through the API (`gh api`, run with
    ctx.sh) and checks the conclusions and head SHAs against the record;
  - re-checks the scenario's claims from live data (check runs, the PR, job logs, artifacts, `records`)
    wherever the API still has them, and re-runs the local parts (tools/ci.py verdict replay, index
    builds, spec_id rebuilds).
Without the evidence file a check FAILs with the same instruction. W9 and W10 are HUMAN only under
the closed list of brief section 8 (gates 1 and 2).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Callable

import e2e  # tools/dev/e2e.py (standard library only at import)

REPO = Path(__file__).resolve().parents[3]


def _t():
    import __main__
    import accept
    mod = __main__ if hasattr(__main__, "Outcome") else accept
    return mod.Outcome, mod.PASS, mod.FAIL, mod.HUMAN


def _marker(ctx, marker: str, required: list[str], paths: list[str]):
    from checks import pytest_marker
    return pytest_marker(ctx, marker, required, paths)


class Stale(Exception):
    pass


class Report:
    """Evidence lines, problems and validated run URLs for one check."""

    def __init__(self):
        self.lines: list[str] = []
        self.problems: list[str] = []
        self.runs: list[str] = []

    def ok(self, line: str) -> None:
        self.lines.append(line)

    def bad(self, line: str) -> None:
        self.problems.append(line)
        self.lines.append("PROBLEM " + line)

    def need(self, cond: bool, line: str) -> bool:
        (self.ok if cond else self.bad)(line)
        return bool(cond)


def api_for(ctx) -> e2e.Api:
    return e2e.Api(e2e.GH_REPO, sh=lambda cmd, input_bytes=None, **_: ctx.sh(cmd, timeout=300, input_bytes=input_bytes))


def _rel(p: Path) -> str:
    try:
        return str(p.relative_to(REPO))
    except ValueError:
        return str(p)


def load(scenario: str) -> dict:
    p = e2e.evidence_path(scenario)
    if not p.is_file():
        raise Stale(f"no evidence {_rel(p)}: rerun tools/dev/e2e.py {scenario}")
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        doc = None
    if not isinstance(doc, dict) or doc.get("contract") != e2e.CONTRACT or doc.get("scenario") != scenario:
        raise Stale(f"{_rel(p)} is not {e2e.CONTRACT} evidence of {scenario}: rerun tools/dev/e2e.py {scenario}")
    return doc


def fresh(doc: dict, rep: Report, current: str | None = None) -> None:
    cur = current or e2e.fingerprint_worktree()
    sc = doc["scenario"]
    if doc.get("trusted_sha256") != cur:
        raise Stale(f"stale: rerun tools/dev/e2e.py {sc} (evidence fingerprint {doc.get('trusted_sha256')} at main "
                    f"{doc.get('main_sha')}, current tree {cur})")
    rep.ok(f"{sc}: evidence bound to main {doc.get('main_sha')}, trusted_sha256 equals the current tree")
    if doc.get("result") != "pass":
        rep.bad(f"{sc}: the recorded scenario ended {doc.get('result')}: {doc.get('failure')}")


def refetch(api: e2e.Api, doc: dict, rep: Report) -> tuple[dict, dict]:
    """Re-fetch every recorded run and job. Returns ({role: live run}, {job id: live job})."""
    runs, jobs = {}, {}
    for r in doc.get("runs", []):
        live = api.get(f"/actions/runs/{r['id']}/attempts/{r['attempt']}")
        runs[r["role"]] = live
        rep.runs.append(r["url"])
        same = (live.get("conclusion") == r["conclusion"] and live.get("head_sha") == r["head_sha"]
                and live.get("path") == r["workflow"] and live.get("event") == r["event"])
        rep.need(same, f"run {r['id']}/{r['attempt']} ({r['role']}): {r['workflow']} {r['event']} on {r['head_sha']} "
                       f"concluded {live.get('conclusion')} (recorded {r['conclusion']})")
        listed = {j["id"]: j for j in api.pages(f"/actions/runs/{r['id']}/attempts/{r['attempt']}/jobs", key="jobs",
                                                max_pages=3)}
        for j in (x for x in doc.get("jobs", []) if x["run_role"] == r["role"]):
            lj = listed.get(j["id"])
            if lj is None:
                rep.bad(f"job {j['id']} ({j['name']}) is not listed for run {r['id']}/{r['attempt']}")
                continue
            jobs[j["id"]] = lj
            if lj.get("conclusion") != j["conclusion"] or lj.get("head_sha") != j["head_sha"] or lj.get("name") != j["name"]:
                rep.bad(f"job {j['id']} ({j['name']}) is now {lj.get('name')} {lj.get('conclusion')} on {lj.get('head_sha')}, "
                        f"recorded {j['conclusion']} on {j['head_sha']}")
    n_jobs = sum(1 for j in doc.get("jobs", []) if j["id"] in jobs)
    rep.ok(f"{doc['scenario']}: re-fetched {len(runs)} run(s) and {n_jobs} job(s) by id")
    return runs, jobs


def jobs_of_role(doc: dict, live: dict, role: str) -> dict[str, dict]:
    return {j["name"]: live.get(j["id"], j) for j in doc.get("jobs", []) if j["run_role"] == role}


def start(ctx, scenario: str, rep: Report, current: str | None = None):
    doc = load(scenario)
    fresh(doc, rep, current)
    api = api_for(ctx)
    runs, jobs = refetch(api, doc, rep)
    return doc, api, runs, jobs


def finish(rep: Report, ok_detail: str, fail_detail: str | None = None):
    Outcome, PASS, FAIL, _ = _t()
    if rep.problems:
        return Outcome(FAIL, (fail_detail + ": " if fail_detail else "") + "; ".join(rep.problems)[:900],
                       evidence=rep.lines, runs=rep.runs)
    return Outcome(PASS, ok_detail, evidence=rep.lines, runs=rep.runs)


def guarded(fn: Callable) -> Callable:
    def run(ctx):
        Outcome, PASS, FAIL, _ = _t()
        rep = Report()
        try:
            return fn(ctx, rep)
        except Stale as exc:
            return Outcome(FAIL, str(exc), evidence=rep.lines, runs=rep.runs)
        except e2e.ApiError as exc:
            return Outcome(FAIL, f"API: {exc}; if the runs, logs or artifacts expired, rerun the scenario",
                           evidence=rep.lines, runs=rep.runs)
    run.__name__ = fn.__name__
    return run


def _verdict(jobs: dict[str, dict]) -> dict:
    return jobs.get("verdict") or {}


def _gate(api: e2e.Api, run_id: int, recorded: dict | None, rep: Report) -> dict | None:
    """The run's `gate` artifact, re-downloaded while it is kept (30 days), else the recorded copy."""
    arts = api.pages(f"/actions/runs/{run_id}/artifacts", key="artifacts", max_pages=2)
    hits = [a for a in arts if a.get("name") == "gate" and not a.get("expired")]
    if len(hits) == 1:
        m = e2e.zip_members(api.raw(f"/actions/artifacts/{hits[0]['id']}/zip"))
        if "gate.json" in m:
            return json.loads(m["gate.json"])
    rep.ok(f"run {run_id}: the gate artifact has expired; the recorded gate result is used")
    return recorded


# ---------------------------------------------------------------------------
# W1
# ---------------------------------------------------------------------------

@guarded
def check_w1(ctx, rep: Report):
    doc, api, runs, live = start(ctx, "w1", rep)
    c = doc["claims"]
    jobs = jobs_of_role(doc, live, "opened")
    v = _verdict(jobs)
    rep.need(v.get("conclusion") == "success" and v.get("head_sha") == c["head_sha"],
             f"verdict job {v.get('id')} concluded {v.get('conclusion')} on {v.get('head_sha')} (PR head {c['head_sha']})")
    rep.need((jobs.get("numeric-judge") or {}).get("conclusion") == "success", "numeric-judge succeeded on the head")
    gate = _gate(api, runs["opened"]["id"], c.get("gate"), rep) or {}
    rep.need(gate.get("ok") is True and gate.get("route") == "solution-numeric" and gate.get("head_sha") == c["head_sha"],
             f"gate: route {gate.get('route')} ok {gate.get('ok')} on {gate.get('head_sha')}")
    crs = api.get(f"/commits/{c['head_sha']}/check-runs", {"check_name": "verdict", "filter": "all"}).get("check_runs", [])
    mine = [x for x in crs if x.get("id") == v.get("id")]
    rep.need(bool(mine) and mine[0].get("conclusion") == "success",
             f"check run `verdict` {v.get('id')} on the head commit is {mine[0].get('conclusion') if mine else 'absent'}")
    return finish(rep, f"PR #{c['pr']}: check-pr ran and verdict succeeded on the head commit {c['head_sha'][:12]}")


# ---------------------------------------------------------------------------
# W2
# ---------------------------------------------------------------------------

@guarded
def check_w2(ctx, rep: Report):
    doc, api, runs, live = start(ctx, "w2", rep)
    c = doc["claims"]
    va = _verdict(jobs_of_role(doc, live, "A-opened"))
    vb = _verdict(jobs_of_role(doc, live, "B-synchronize"))
    rep.need(va.get("conclusion") == "success" and va.get("head_sha") == c["revision_a"],
             f"revision A {c['revision_a'][:12]}: verdict {va.get('conclusion')}")
    rep.need(vb.get("conclusion") == "failure" and vb.get("head_sha") == c["revision_b"],
             f"revision B {c['revision_b'][:12]} (a file the verifier rejects): verdict {vb.get('conclusion')}")
    crs = api.get(f"/commits/{c['revision_b']}/check-runs", {"check_name": "verdict", "filter": "all"}).get("check_runs", [])
    rep.need(bool(crs) and not any(x.get("conclusion") == "success" for x in crs),
             f"check runs `verdict` on revision B now: {sorted(str(x.get('conclusion')) for x in crs)} (none successful)")
    rerun = _verdict(jobs_of_role(doc, live, "A-rerun-after-B"))
    rep.ok(f"re-run of revision A's run after the push: verdict {rerun.get('conclusion')} on {str(rerun.get('head_sha'))[:12]} "
           "(attached to A, never to the PR head)")
    pr = api.get(f"/pulls/{c['pr']}")
    rep.need(pr["head"]["sha"] == c["revision_b"], f"PR #{c['pr']} head is revision B")
    # the formal part: the judge label belongs to one revision
    lean = load("lean")
    fresh(lean, rep)
    lruns, llive = refetch(api, lean, rep)
    rep.runs += [r["url"] for r in lean["runs"] if r["url"] not in rep.runs]
    want = {"2-judge-label-rev1": ("success", "revision_1", "success"),
            "3-synchronize-rev2": ("failure", "revision_2", "skipped"),
            "6-judge-label-rev2": ("success", "revision_2", "success"),
            "7-other-label-after-judge": ("success", "revision_2", "skipped")}
    for role, (verdict, rev, judge) in want.items():
        js = jobs_of_role(lean, llive, role)
        v = _verdict(js)
        lj = js.get("lean-judge / lean-judge") or js.get("lean-judge") or {}
        rep.need(v.get("conclusion") == verdict and v.get("head_sha") == lean["claims"][rev]
                 and lj.get("conclusion") == judge,
                 f"lean {role}: verdict {v.get('conclusion')} (want {verdict}), lean-judge {lj.get('conclusion')} "
                 f"(want {judge}) on {rev}")
    return finish(rep, "a new commit leaves the earlier green verdict behind (numeric and formal); the judge label "
                       "had to be applied again on the new revision")


# ---------------------------------------------------------------------------
# W3
# ---------------------------------------------------------------------------

def mixed_message(root: Path = REPO) -> str | None:
    text = (root / "contracts" / "path-policy.yaml").read_text(encoding="utf-8")
    m = re.search(r'^  mixed-solution: "(.*)"$', text, re.M)
    return m.group(1) if m else None


W3_UNIT = ["test_f9_catalog_and_decision_routes"]
W3_UNIT_PATHS = ["tests/contracts/test_step0_fixtures.py", "tests/ci"]


def w3_verdict_problem(owns: list[str], jobs: dict, vlog: str) -> str | None:
    """E2E-08: a route PR's verdict is green exactly when every one of its route jobs is, and red only
    because one of them failed (never on the gate's outputs or artifact, E2E-07). `vlog` is the verdict
    job's log when it failed. CONF4-03: the verdict names every failing reason on its **FAIL** line,
    joined by "; ", and each one must name a failed route job. None when the verdict follows its route
    jobs, else why not."""
    want = "success" if all(jobs.get(o) == "success" for o in owns) else "failure"
    if jobs.get("verdict") != want:
        return f"the route jobs say {want}"
    if want == "success":
        return None
    lines = [e2e.unmd(l[len("**FAIL**: "):]) for l in e2e.log_lines(vlog) if l.startswith("**FAIL**: ")]
    if not lines:
        return "no verdict line found in its log"
    failed = [o for o in owns if jobs.get(o) != "success"]
    reasons = [r for line in lines for r in line.split("; ")]
    other = [r for r in reasons if not any(f"`{o}`" in r for o in failed)]
    return f"red for another reason: {' | '.join(other)[:400]}" if other else None


@guarded
def check_w3(ctx, rep: Report):
    unit = _marker(ctx, "W3", W3_UNIT, W3_UNIT_PATHS)
    rep.lines += [f"unit: {e}" for e in unit.evidence]
    if unit.status != _t()[1]:
        rep.bad(f"unit tests: {unit.detail}")
    doc, api, runs, live = start(ctx, "w3", rep)
    routes = doc["claims"]["routes"]
    msg = mixed_message()
    expected = ["catalog", "decision", "problem", "formal-env", "platform", "mixed-solution"]
    rep.need(sorted(routes) == sorted(expected), f"PRs for {sorted(routes)}")
    for route, r in routes.items():
        jobs = {n: j.get("conclusion") for n, j in jobs_of_role(doc, live, f"{route}-opened").items()}
        gate = _gate(api, r["run"], r.get("gate"), rep) or {}
        if route == "mixed-solution":
            rep.need(gate.get("ok") is False and gate.get("route") == "mixed-solution" and gate.get("message") == msg,
                     f"mixed PR #{r['pr']}: gate {gate.get('route')} ok {gate.get('ok')}, message is the policy's split "
                     f"message: {gate.get('message') == msg}")
            rep.need(jobs.get("gate") == "failure" and jobs.get("verdict") == "failure"
                     and all(jobs.get(n) == "skipped" for n in e2e.route_job_names() + ["numeric-judge", "lean-judge"]),
                     f"mixed PR #{r['pr']}: gate {jobs.get('gate')}, verdict {jobs.get('verdict')}, every route job skipped")
            continue
        owns = e2e.ROUTE_JOBS[route]
        others = [n for n in e2e.route_job_names() if n not in owns] + ["numeric-judge", "lean-judge"]
        rep.need(gate.get("routes") == [route] and all(jobs.get(o) in ("success", "failure") for o in owns)
                 and all(jobs.get(o) == "skipped" for o in others),
                 f"{route} PR #{r['pr']} ({', '.join(r['files'])}): routes {gate.get('routes')}, "
                 + ", ".join(f"{o} {jobs.get(o)}" for o in owns) + f", others skipped; verdict {jobs.get('verdict')}")
        # the verdict follows the route jobs: green when every one of them is, and red only because a
        # route job failed (never on the gate's outputs or artifact; W3 run 46422639788)
        vjob = jobs_of_role(doc, live, f"{route}-opened").get("verdict") or {}
        vlog = api.raw(f"/actions/jobs/{vjob['id']}/logs").decode("utf-8", "replace") \
            if vjob.get("id") and jobs.get("verdict") == "failure" else ""
        bad = w3_verdict_problem(owns, jobs, vlog)
        rep.need(bad is None, f"{route} PR #{r['pr']}: verdict {jobs.get('verdict')}" + (f": {bad}" if bad else
                 " follows its route jobs"))
        # each route job's own report, re-read from its log: only that job's expected red lines may appear
        for own in owns:
            job = jobs_of_role(doc, live, f"{route}-opened").get(own) or {}
            if not (job.get("id") and jobs.get(own) == "failure"):
                continue
            log = api.raw(f"/actions/jobs/{job['id']}/logs").decode("utf-8", "replace")
            lines = e2e.report_fail_lines(log)
            bad = e2e.w3_unexpected(own, lines, log)
            ok = [l for l in lines if l not in bad]
            rep.need(bool(lines) and not bad,
                     f"{route} PR #{r['pr']} run {r['run']} {own} job {job['id']}: "
                     + (f"unexpected red: {' | '.join(bad)[:600]}" if bad else "no report found in the log" if not lines
                        else f"red only for reasons outside the route ({len(ok)} expected line(s))")
                     + (f"; failed tests: {', '.join(e2e.failed_tests(log))[:400]}" if bad and e2e.failed_tests(log) else ""))
    # R-B-54 (information, not part of W3): the timing tests' PASSED lines in the `-rA` short summary,
    # by name, re-read from the live log against the ids collected at the platform PR's head
    rb = doc["claims"].get("r_b_54") or {}
    if rb.get("job"):
        log = api.raw(f"/actions/jobs/{rb['job']}/logs").decode("utf-8", "replace")
        ids = rb.get("collected_at_head") if isinstance(rb.get("collected_at_head"), list) else None
        res = e2e.named_results(log, e2e.TIMING_FILE, ids, "summary")
        printed = e2e.passes_output(log, [i.split("::", 1)[1] for i in ids or []])
        rep.lines.append(f"R-B-54: platform-checks job {rb['job']} at {str(rb.get('head'))[:12]}: "
                         + (" | ".join(res["lines"]) if res["lines"] else f"no PASSED line for {e2e.TIMING_FILE}")
                         + ("; all passed by name" if res["ok"] else
                            f"; NOT shown: collected {ids}, missing {res['missing']}, other {res['other']}, "
                            f"unexpected {res['unexpected']}")
                         + ("; printed: " + " | ".join(l for ls in printed.values() for l in ls) if printed else ""))
    return finish(rep, "each PR took its own route and failed only on the listed expected red lines (missing approvals, "
                       "the self-test copy test); the mixed PR failed with the split message")


# ---------------------------------------------------------------------------
# W4
# ---------------------------------------------------------------------------

W4_UNIT = ["test_each_route_passes_only_with_every_requirement", "test_a_solution_route_without_a_report_head_or_hash_fails",
           "test_verdict_always_runs_and_needs_every_job", "test_an_earlier_lean_judge_result_counts_only_when_every_check_matches"]


def _artifact(api: e2e.Api, run_id: int, name: str) -> dict[str, bytes] | None:
    arts = api.pages(f"/actions/runs/{run_id}/artifacts", key="artifacts", max_pages=2)
    hits = [a for a in arts if a.get("name") == name and not a.get("expired")]
    return e2e.zip_members(api.raw(f"/actions/artifacts/{hits[0]['id']}/zip")) if len(hits) == 1 else None


@guarded
def check_w4(ctx, rep: Report):
    doc, api, runs, live = start(ctx, "w4", rep)
    c = doc["claims"]
    for role, rev in (("A-opened", "revision_a"), ("B-synchronize", "revision_b")):
        v = _verdict(jobs_of_role(doc, live, role))
        rep.need(v.get("conclusion") == "success" and v.get("head_sha") == c[rev], f"{role}: verdict {v.get('conclusion')}")
    # cancelled: the numeric judge cancelled mid-run
    can = c.get("cancelled") or {}
    role = next((r["role"] for r in doc["runs"] if r["id"] == can.get("run")), None)
    js = jobs_of_role(doc, live, role) if role else {}
    rep.need(bool(js) and (js.get("numeric-judge") or {}).get("conclusion") == "cancelled"
             and _verdict(js).get("conclusion") not in (None, "success"),
             f"cancelled numeric judge (run {can.get('run')}): numeric-judge {(js.get('numeric-judge') or {}).get('conclusion')}, "
             f"verdict {_verdict(js).get('conclusion')}")
    # wrong revision: tools/ci.py verdict replayed on the real artifacts (gate of B, report of A)
    arts = c["artifacts"]
    gate_b = _artifact(api, arts["gate_of_b"], "gate")
    rep_a = _artifact(api, arts["numeric_reports_of_a"], "numeric-reports")
    rep_b = _artifact(api, arts["numeric_reports_of_b"], "numeric-reports")
    if not (gate_b and rep_a and rep_b):
        raise Stale("the artifacts of the W4 runs have expired (30 days): rerun tools/dev/e2e.py w4")
    base = doc["prs"][0]["base_sha"]
    # the needs verdict ran with on B (SEC-01: they carry the gate job's outputs), from its live log
    vb = _verdict(jobs_of_role(doc, live, "B-synchronize"))
    needs_b = (e2e.needs_from_verdict_log(api.raw(f"/actions/jobs/{vb['id']}/logs").decode("utf-8", "replace"))
               if vb.get("id") else None)
    rep.need(needs_b is not None and needs_b == c.get("needs_b"),
             f"B-synchronize verdict job {vb.get('id')}: OPP_NEEDS read from its log "
             + ("equals the recorded needs" if needs_b is not None and needs_b == c.get("needs_b")
                else "is missing" if needs_b is None else "differs from the recorded needs"))
    needs_b = needs_b or {}
    run = (lambda cmd, env: ctx.sh(cmd, env=env, timeout=600))
    wrong = e2e.verdict_replay(base, c["pr"], c["revision_b"], arts["gate_of_b"], needs_b, gate_b, rep_a, run)
    ctrl = e2e.verdict_replay(base, c["pr"], c["revision_b"], arts["gate_of_b"], needs_b, gate_b, rep_b, run)
    rep.need(wrong["exit"] == 1 and any("judged another revision" in l for l in wrong["lines"]),
             "replay with revision A's judge report: exit " + str(wrong["exit"]) + ": "
             + " | ".join(l for l in wrong["lines"] if "FAIL" in l or "PASS" in l)[:300])
    rep.need(ctrl["exit"] == 0, "control replay with revision B's own report: exit " + str(ctrl["exit"]))
    # skipped and wrong revision through the formal label flow; cancelled Lean judge
    lean = load("lean")
    fresh(lean, rep)
    _, llive = refetch(api, lean, rep)
    rep.runs += [r["url"] for r in lean["runs"] if r["url"] not in rep.runs]
    lc = lean["claims"]
    for role, judge, what in (("1-opened-unlabelled", "skipped", "skipped Lean judge"),
                              ("4-other-label-rev2", "skipped", "wrong revision: the only judge success is on revision 1"),
                              ("5-judge-label-cancelled", "cancelled", "cancelled Lean judge")):
        js = jobs_of_role(lean, llive, role)
        lj = js.get("lean-judge / lean-judge") or js.get("lean-judge") or {}
        v = _verdict(js)
        rep.need(lj.get("conclusion") == judge and v.get("conclusion") not in (None, "success"),
                 f"{what} ({role}): lean-judge {lj.get('conclusion')}, verdict {v.get('conclusion')}")
    j2 = jobs_of_role(lean, llive, "2-judge-label-rev1")
    rep.need((j2.get("lean-judge / lean-judge") or {}).get("conclusion") == "success"
             and _verdict(j2).get("head_sha") == lc["revision_1"],
             "the judge success that step 4 must not reuse exists on revision 1")
    unit = _marker(ctx, "W4", W4_UNIT, ["tests/ci"])
    rep.lines += [f"unit: {e}" for e in unit.evidence]
    if unit.status != _t()[1]:
        rep.bad(f"unit tests: {unit.detail}")
    return finish(rep, "skipped, cancelled and wrong-revision judge runs each failed verdict (live, and replayed on real "
                       "artifacts)")


# ---------------------------------------------------------------------------
# W5
# ---------------------------------------------------------------------------

def records_ref(ctx) -> str:
    f = ctx.sh(["git", "fetch", "-q", "origin", "+refs/heads/records:refs/remotes/origin/records",
                "+refs/heads/main:refs/remotes/origin/main"])
    if f.returncode != 0:
        raise Stale("the `records` branch does not exist on origin: rerun tools/dev/e2e.py w5")
    return "refs/remotes/origin/records"


def show(ctx, ref: str, path: str) -> bytes | None:
    p = ctx.sh(["git", "show", f"{ref}:{path}"])
    return p.stdout if p.returncode == 0 else None


def validate_record(ctx, data: bytes) -> bool:
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / "record.json"
        f.write_bytes(data)
        return ctx.sh(["uv", "run", "tools/dev/e2e.py", "validate-record", str(f)]).returncode == 0


def w5_deployed_at_run(got: dict, merge_sha: str | None, records_sha: str | None) -> bool:
    """D-050: the fetch of the deployed leaderboard.json made right after the W5 run's deploy named the
    canary's merge commit and the run's records commit."""
    return bool(merge_sha and records_sha) and got.get("curl_exit") == 0 and got.get("main_sha") == merge_sha \
        and got.get("records_sha") == records_sha


def _at_or_after(api, older: str | None, newer: str) -> bool:
    """`newer` is `older` or a descendant of it (GitHub's compare: identical or ahead)."""
    if not older or not re.fullmatch(r"[0-9a-f]{40}", older) or not re.fullmatch(r"[0-9a-f]{40}", newer or ""):
        return False
    r = api.get_or_none(f"/compare/{older}...{newer}")
    return isinstance(r, dict) and r.get("status") in ("identical", "ahead")


@guarded
def check_w5(ctx, rep: Report):
    doc, api, runs, live = start(ctx, "w5", rep)
    c = doc["claims"]
    pr = api.get(f"/pulls/{c['pr']}")
    rep.need(bool(pr.get("merged_at")) and pr.get("merge_commit_sha") == c["merge_sha"],
             f"PR #{c['pr']} squash-merged as {c['merge_sha']}")
    rep.need(_verdict(jobs_of_role(doc, live, "pr-opened")).get("conclusion") == "success", "the PR's verdict succeeded")
    jobs = jobs_of_role(doc, live, "record")
    rep.need(runs["record"].get("head_sha") == c["merge_sha"]
             and all((jobs.get(k) or {}).get("conclusion") == "success" for k in ("plan", "judge", "write")),
             f"record run on the merge commit: plan, judge, write {[ (jobs.get(k) or {}).get('conclusion') for k in ('plan', 'judge', 'write')]}")
    perms = e2e.token_permissions(api.raw(f"/actions/jobs/{jobs['judge']['id']}/logs").decode("utf-8", "replace"))
    rep.need(bool(perms) and set(perms.values()) == {"read"},
             "judge job log, GITHUB_TOKEN Permissions: " + ", ".join(f"{k}: {v}" for k, v in sorted(perms.items())))
    ref = records_ref(ctx)
    raw = show(ctx, ref, c["expected_record_path"])
    rep.need(raw is not None, f"record at the contract path {c['expected_record_path']}")
    rec = json.loads(raw) if raw else {}
    if raw:
        rep.need(validate_record(ctx, raw), "the record validates against contracts/schemas/record.schema.json")
    sub = rec.get("submission") or {}
    rep.need(sub.get("path") == c["path"] and sub.get("sha256") == c["sha256"] and sub.get("pr") == c["pr"]
             and (rec.get("run") or {}).get("run_id") == c["run_id"] and (rec.get("run") or {}).get("kind") == "record",
             f"the record names the path, hash, PR #{c['pr']} and run {c['run_id']}")
    commits = [x["sha"] for x in api.pages(f"/pulls/{c['pr']}/commits")]
    blob = None
    for x in commits:
        r = api.get_or_none(f"/contents/{c['path']}", {"ref": x})
        if isinstance(r, dict):
            blob = blob or r.get("sha")
    first = e2e.earliest_check_run(
        commits, lambda x: (api.get_or_none(f"/contents/{c['path']}", {"ref": x}) or {}).get("sha"), blob,
        lambda x: api.pages("/actions/runs", key="workflow_runs", params={"head_sha": x, "event": "pull_request"}, max_pages=3))
    rep.need(sub.get("first_seen") == first and sub.get("first_seen_basis") == "check-run",
             f"first_seen {sub.get('first_seen')} equals the API's earliest check-pr run {first}")
    writer = ctx.sh(["git", "log", "--format=%H", f"--grep={c['run_id']}", ref]).stdout.decode().split()
    rec_sha = writer[0] if writer else None
    build = jobs.get(e2e.RECORD_BUILD_JOB) or {}
    inputs = e2e.workflow_inputs(api.raw(f"/actions/jobs/{build['id']}/logs").decode("utf-8", "replace")) if build.get("id") else {}
    rep.need(inputs.get("main_sha") == c["merge_sha"] and inputs.get("records_sha") == rec_sha and rec_sha is not None,
             f"build-deploy inputs: main_sha {inputs.get('main_sha')}, records_sha {inputs.get('records_sha')} "
             f"(records commit of {c['run_id']}: {rec_sha})")
    site = _artifact(api, runs["record"]["id"], "site")
    lb = c.get("site_leaderboard") or {}
    if site is not None:
        names = sorted(k for k in site if k.endswith("leaderboard.json"))
        d = json.loads(site[names[0]]) if names else {}
        lb = {"member": names[0] if names else None, "main_sha": d.get("main_sha"), "records_sha": d.get("records_sha")}
    else:
        rep.ok("the site artifact has expired; the recorded leaderboard.json ids are used")
    rep.need(lb.get("main_sha") == c["merge_sha"] and lb.get("records_sha") == rec_sha,
             f"the built site's {lb.get('member')} names main_sha {lb.get('main_sha')} and records_sha {lb.get('records_sha')}")
    dep = jobs.get(e2e.RECORD_DEPLOY_JOB) or {}
    if dep.get("conclusion") == "success":
        # D-050: every later push to main redeploys the site, so the exact ids are checked on the fetch the
        # scenario made right after this run's deploy, and the live site only must not be behind them.
        got = c.get("deployed_leaderboard") or {}
        rep.need(w5_deployed_at_run(got, c["merge_sha"], rec_sha),
                 f"right after deploy job {dep.get('id')}, {got.get('url')} ({got.get('fetched_at')}) named main_sha "
                 f"{got.get('main_sha')} and records_sha {got.get('records_sha')}")
        url = e2e.site_url(api)
        if not url:
            rep.bad("deploy succeeded; set OPP_SITE_URL (environment or repository variable) to the deployed site")
        else:
            now = e2e.fetch_leaderboard(url, lb.get("member") or "leaderboard.json")
            m_ok = bool(now.get("main_sha")) and _at_or_after(api, c["merge_sha"], now["main_sha"])
            r_ok = bool(now.get("records_sha")) and _at_or_after(api, rec_sha, now["records_sha"])
            rep.need(now.get("curl_exit") == 0 and m_ok and r_ok,
                     f"live {now.get('url')} ({now.get('fetched_at')}) names main_sha {now.get('main_sha')} and records_sha "
                     f"{now.get('records_sha')}: at or after the merge commit {m_ok}, at or after the run's records commit {r_ok}")
    else:
        errs = e2e.error_lines(api.raw(f"/actions/jobs/{dep['id']}/logs").decode("utf-8", "replace")) if dep.get("id") else []
        hosting_only = bool(errs) and all(NO_HOSTING_MARK in e for e in errs)
        if hosting_only and not rep.problems:
            # Everything up to the deploy holds; the deploy stopped only because the hosting account was never
            # connected. That is human gate 6 (D-001, D-036): the lead may not lift Szymon's Netlify credentials.
            rep.ok(f"deploy job {dep.get('id')} stopped only on the missing hosting secrets: {' | '.join(errs)[:300]}")
            Outcome, _, _, HUMAN = _t()
            return Outcome(HUMAN, "everything up to the deploy holds; the deploy needs the hosting account (gate 6). "
                                  + HOSTING_STEPS, evidence=rep.lines, runs=rep.runs)
        rep.bad(f"deploy job {dep.get('id')} concluded {dep.get('conclusion')}: nothing was deployed, so the deployed "
                f"leaderboard.json cannot carry the commit ids ({' | '.join(errs)[:300]})")
    return finish(rep, "merged, recorded at the contract path, validated, first_seen from the API, both commit ids built "
                       "and deployed", "W5")


# The deploy job's own message when the production environment has no Netlify secrets (build-deploy.yml).
NO_HOSTING_MARK = "the production environment has no secret(s)"
HOSTING_STEPS = ("Gate 6 steps: create a Netlify site (netlify sites:create, or the web UI); in the repository settings "
                 "set the `production` environment secrets NETLIFY_AUTH_TOKEN (a personal access token) and "
                 "NETLIFY_SITE_ID (the site's API id), and the repository variable OPP_SITE_URL to the site's https "
                 "address; then rerun `uv run tools/dev/e2e.py w5` and `uv run tools/dev/accept.py --only W5,S5`.")


# ---------------------------------------------------------------------------
# W7
# ---------------------------------------------------------------------------



@guarded
def check_w7(ctx, rep: Report):
    doc, api, runs, live = start(ctx, "w7", rep)
    jobs = jobs_of_role(doc, live, "dispatch-fixtures")
    j = jobs.get("lean-judge") or {}
    rep.need(runs["dispatch-fixtures"].get("conclusion") == "success" and j.get("conclusion") == "success",
             f"lean-judge.yml dispatched on main (fixture mode): job {j.get('id')} {j.get('conclusion')}")
    log = api.raw(f"/actions/jobs/{j['id']}/logs").decode("utf-8", "replace") if j.get("id") else ""
    res = e2e.pytest_outcomes(log)
    # -vv (E2E-04): exactly one `<id> PASSED` line for each test this tree's file defines, by name
    ids = e2e.collected_ids(REPO, run=lambda cmd, cwd: ctx.sh(cmd, cwd=cwd, timeout=600), test_file=e2e.W7_FILE)
    named = e2e.named_results(log, e2e.W7_FILE, ids, "verbose")
    rep.need(named["ok"] and res["counts"] == {"passed": len(ids or [])},
             f"{e2e.W7_FILE}: {len(ids or [])} test(s) collected in this tree, "
             f"{sum(o == ['PASSED'] for o in named['results'].values())} with exactly one PASSED line in the job log"
             + (f"; missing {named['missing']}" if named["missing"] else "")
             + (f"; other outcomes {named['other']}" if named["other"] else "")
             + (f"; not collected here {named['unexpected']}" if named["unexpected"] else "")
             + f"; the log says {res['summary']!r}")
    rep.lines += [f"log: {t}" for t in named["lines"]]
    lean = load("lean")
    fresh(lean, rep)
    _, llive = refetch(api, lean, rep)
    rep.runs += [r["url"] for r in lean["runs"] if r["url"] not in rep.runs]
    for role in ("2-judge-label-rev1", "6-judge-label-rev2"):
        lj = jobs_of_role(lean, llive, role).get("lean-judge / lean-judge") or {}
        rep.need(lj.get("conclusion") == "success", f"workflow_call path ({role}): lean-judge / lean-judge {lj.get('conclusion')}")
    return finish(rep, "the Lean judge passed its fixtures on a hosted runner and judged a self-test PR through workflow_call")


# ---------------------------------------------------------------------------
# W8 and I3 (records, index builds)
# ---------------------------------------------------------------------------

W8_UNIT = ["test_an_audit_ending_in_error_or_inconclusive_keeps_the_acceptance_and_is_shown",
           "test_f5_audit_error_keeps_acceptance", "test_f6_audit_inconclusive_keeps_acceptance"]
I3_UNIT = ["test_a_verifier_bump_leaves_results_pending_reverification_until_reverified",
           "test_f4_two_spec_versions_both_kept", "test_each_manifest_rebuilds_from_its_main_commit",
           "test_f7_site_only_change_keeps_every_spec_id"]
INDEX_UNIT_PATHS = ["tests/index", "tests/contracts/test_step0_fixtures.py", "tests/fixtures/step0", "tests/ci"]


class Trees:
    def __init__(self, ctx):
        self.ctx = ctx
        self.td = Path(tempfile.mkdtemp(prefix="opp-e2e-check-"))
        self.paths: list[Path] = []

    def at(self, sha: str, name: str) -> Path:
        p = self.td / name
        if self.ctx.sh(["git", "worktree", "add", "-q", "--detach", str(p), sha]).returncode != 0:
            raise Stale(f"cannot check out {sha}")
        self.paths.append(p)
        return p

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        for p in self.paths:
            self.ctx.sh(["git", "worktree", "remove", "--force", str(p)])
        self.ctx.sh(["git", "worktree", "prune"])
        import shutil
        shutil.rmtree(self.td, ignore_errors=True)


def index(ctx, trees: Trees, main: Path, records: Path, name: str) -> dict:
    out = trees.td / name
    b = ctx.sh(["uv", "run", str(main / "tools" / "build_index.py"), "--main", str(main), "--records", str(records),
                "--out", str(out)], timeout=900)
    if b.returncode != 0:
        raise Stale(f"build_index failed (exit {b.returncode})")
    return json.loads((out / "leaderboard.json").read_bytes())


def spec_ids(ctx, main: Path) -> dict:
    p = ctx.sh(["uv", "run", "tools/dev/e2e.py", "spec-ids", "--main", str(main)], timeout=600)
    if p.returncode != 0:
        raise Stale("spec-ids failed")
    return json.loads(p.stdout)


@guarded
def check_w8(ctx, rep: Report):
    doc, api, runs, live = start(ctx, "w8", rep)
    c = doc["claims"]
    jobs = {n: j.get("conclusion") for n, j in jobs_of_role(doc, live, "audit").items()}
    rep.need(jobs.get("plan") == "success" and jobs.get("report") == "success",
             f"audit dispatched on main: plan {jobs.get('plan')}, report {jobs.get('report')}")
    ref = records_ref(ctx)
    for a in c["audit_records"]:
        raw = show(ctx, ref, a["path"])
        d = json.loads(raw) if raw else {}
        rep.need(raw is not None and (d.get("run") or {}).get("kind") == "audit" and validate_record(ctx, raw),
                 f"audit evaluation {a['path']} ({a['outcome']}) is on `records` and validates")
    rep.need(bool(c["audit_records"]), f"the audit added {len(c['audit_records'])} evaluation(s)")
    d = ctx.sh(["git", "diff", "--no-renames", "--name-status", c["records_before"], c["records_after"]]).stdout.decode()
    rep.need(bool(d.strip()) and all(l.startswith("A\t") for l in d.splitlines()),
             f"records {c['records_before'][:12]}..{c['records_after'][:12]}: only additions")
    can = c.get("cancelled_audit") or {}
    cjobs = {n: j.get("conclusion") for n, j in jobs_of_role(doc, live, "audit-cancelled").items()}
    rep.ok(f"cancelled audit run {can.get('run')}: "
           + (can.get("how") or "no re-judge job was cancelled in time (the error case rests on fixtures F5/F6)")
           + f"; jobs {sorted(cjobs.items())}")
    with Trees(ctx) as t:
        lb = index(ctx, t, t.at(doc["main_sha"], "main"), t.at(ctx.sh(["git", "rev-parse", ref]).stdout.decode().strip(), "rec"), "idx")
        for a in c["audit_records"]:
            pid = "/".join(a["path"].split("/")[1:3])
            for r in e2e.results_of(lb, pid):
                if r.get("path") != a["submission"]:
                    continue
                dec = e2e.deciding_evaluation(r) or {}
                kinds = sorted({e.get("kind") for e in r.get("evaluations", [])})
                rep.need(r.get("status") == "in-effect" and dec.get("score") == r.get("score") and "audit" in kinds,
                         f"{pid} {r.get('path')}: {r.get('status')}, score from the {dec.get('kind')} evaluation "
                         f"{dec.get('run_id')}, evaluations {kinds}, audit_flag {r.get('audit_flag')}")
    unit = _marker(ctx, "W8", W8_UNIT, INDEX_UNIT_PATHS)
    rep.lines += [f"unit: {e}" for e in unit.evidence]
    if unit.status != _t()[1]:
        rep.bad(f"unit tests: {unit.detail}")
    return finish(rep, "a dispatched audit added evaluations and changed nothing; the results stay in effect on their "
                       "record evaluations; error/inconclusive audits keep the acceptance (unit, fixtures F5/F6)")


@guarded
def check_i3(ctx, rep: Report):
    doc, api, runs, live = start(ctx, "i3", rep)
    c = doc["claims"]
    pr = api.get(f"/pulls/{c['pr']}")
    rep.need(bool(pr.get("merged_at")) and pr.get("merge_commit_sha") == c["merge_sha"],
             f"version bump PR #{c['pr']} merged as {c['merge_sha']}")
    jobs = {n: j.get("conclusion") for n, j in jobs_of_role(doc, live, "record").items()}
    rep.need(all(jobs.get(k) == "success" for k in ("plan", "judge", "write")),
             f"record run on the bump: plan {jobs.get('plan')}, judge {jobs.get('judge')}, write {jobs.get('write')}")
    ref = records_ref(ctx)
    tree = {}
    for line in ctx.sh(["git", "ls-tree", "-r", ref, "--", "records/selftest"]).stdout.decode().splitlines():
        meta, path = line.split("\t", 1)
        tree[path] = meta.split()[2]
    kept = [p for p in c["old_files_kept"] if p in tree]
    rep.need(len(kept) == len(c["old_files_kept"]) and all(c["old_files_kept"].values()),
             f"{len(kept)} earlier self-test evaluation(s) kept on `records`")
    rv = [r for r in c["new_records"] if r["kind"] == "reverify"]
    rep.need(bool(rv) and all(r["path"] in tree for r in rv) and all(r["outcome"] == "accepted" for r in rv),
             f"{len(rv)} reverify evaluation(s) under the new spec_id on `records`")
    with Trees(ctx) as t:
        before = spec_ids(ctx, t.at(doc["prs"][0]["base_sha"], "base"))
        mdir = t.at(c["merge_sha"], "merged")
        after = spec_ids(ctx, mdir)
        st = sorted(p for p in after if p.startswith("selftest/"))
        rep.need(bool(st) and all(before.get(p) != after[p] for p in st)
                 and all(before.get(p) == v for p, v in after.items() if not p.startswith("selftest/")),
                 f"{len(st)} self-test spec_id(s) changed; the other {len(after) - len(st)} did not")
        for pid in st:
            if not any(r["spec_id"] == after[pid] for r in rv):
                continue
            raw = show(ctx, ref, f"specs/{after[pid].removeprefix('sha256:')}.json")
            man = json.loads(raw) if raw else {}
            rebuilt = spec_ids(ctx, t.at(man["main_sha"], f"m-{after[pid][7:19]}")).get(pid) if man.get("main_sha") else None
            rep.need(rebuilt == after[pid] == man.get("spec_id"),
                     f"{pid}: manifest {after[pid][:19]}... rebuilds from its main_sha {str(man.get('main_sha'))[:12]}")
        lb0 = index(ctx, t, mdir, t.at(c["records_before"], "r0"), "i0")
        lb1 = index(ctx, t, mdir, t.at(c["records_after"], "r1"), "i1")
        pend = [(pid, r.get("path")) for pid in st for r in e2e.results_of(lb0, pid) if r.get("status") == "pending-reverification"]
        res1 = [(pid, r.get("path"), r.get("status")) for pid in st for r in e2e.results_of(lb1, pid)]
        rep.need(bool(pend), f"index at (bump, records before re-verification): {len(pend)} result(s) pending re-verification")
        rep.need(bool(res1) and all(s == "in-effect" for _, _, s in res1),
                 f"index at (bump, records after re-verification): {[s for _, _, s in res1]}")
        so = c.get("site_only_commit") or {}
        if so.get("commit"):
            a_ids = spec_ids(ctx, t.at(so["commit"], "site"))
            b_ids = spec_ids(ctx, t.at(so["parent"], "site-parent"))
            rep.need(a_ids == b_ids and bool(a_ids), f"site-only commit {so['commit'][:12]} ({len(so['files'])} file(s) "
                                                     f"under site/): {len(a_ids)} spec_ids unchanged")
        else:
            rep.bad("no site-only commit recorded")
    unit = _marker(ctx, "I3", I3_UNIT, INDEX_UNIT_PATHS)
    rep.lines += [f"unit: {e}" for e in unit.evidence]
    if unit.status != _t()[1]:
        rep.bad(f"unit tests: {unit.detail}")
    return finish(rep, "a version bump kept the old evaluations, made new spec_ids, left results pending until the "
                       "reverify run, and its manifest rebuilds; a site-only commit changed no spec_id")


# ---------------------------------------------------------------------------
# W9 and W10 (HUMAN only under gates 1 and 2)
# ---------------------------------------------------------------------------

W9_STEPS = ("W9 needs an account outside the repository (human gate 1). Steps: (1) the repository is public "
            "(D-041), so no invitation is needed; create a fine-grained or classic token for a second GitHub account that "
            "is not a collaborator (public_repo scope; delete_repo if the driver should delete its fork); (2) export it "
            "as OPP_E2E_OUTSIDE_TOKEN in the shell, never in a file; (3) run `uv run tools/dev/e2e.py w9`: it forks, "
            "pushes a self-test solution to the fork, opens the PR, approves the first run as the maintainer, waits "
            "for verdict, reviews, squash-merges and follows the record run; (4) run `uv run tools/dev/accept.py "
            "--only W9`. Expected: the first check-pr run waits for approval (action_required), verdict succeeds after "
            "approval, the merge writes a record for the outsider's path on `records`, and the site shows it.")


@guarded
def check_w9(ctx, rep: Report):
    Outcome, PASS, FAIL, HUMAN = _t()
    if e2e.evidence_path("w9").is_file():
        doc, api, runs, live = start(ctx, "w9", rep)
        c = doc["claims"]
        rep.need(c.get("first_run_needed_approval") is True, "the outsider's first run waited for approval")
        rep.need(_verdict(jobs_of_role(doc, live, "fork-opened")).get("conclusion") == "success", "verdict succeeded")
        rj = {n: j.get("conclusion") for n, j in jobs_of_role(doc, live, "record").items()}
        rep.need(all(rj.get(k) == "success" for k in ("plan", "judge", "write")), f"record chain {rj}")
        return finish(rep, "fork, PR, first-run approval, verdict, review, merge and record from an outside account")
    if os.environ.get("OPP_E2E_OUTSIDE_TOKEN"):
        return Outcome(FAIL, "OPP_E2E_OUTSIDE_TOKEN is set but there is no W9 evidence: run tools/dev/e2e.py w9")
    repo = api_for(ctx).get("")
    owner = (repo.get("owner") or {}).get("type")
    rep.ok(f"repository {e2e.GH_REPO}: private {repo.get('private')}, owner type {owner}")
    return Outcome(HUMAN, "no OPP_E2E_OUTSIDE_TOKEN: " + W9_STEPS, evidence=rep.lines)


W10_STEPS = ("Branch protection is not available to this repository (human gate 2: a private repository on a free "
             "plan). Steps: (1) move the repository to the organization and make it public (D-002), or upgrade the "
             "plan; (2) as an admin run `GH_TOKEN=\"$(gh auth token)\" uv run tools/dev/lockdown.py --apply` "
             "(the strict profile; `--profile single-maintainer` only after a DECISIONS entry naming it); "
             "(3) run `uv run tools/dev/accept.py --only W10`. Expected read-back: allow_auto_merge false, only "
             "squash merges, main requires the `verdict` check from GitHub Actions, a code-owner review and dismisses "
             "stale approvals, and enforces this for administrators unless the single-maintainer profile was chosen.")

# D-040: the lock-down profile is Szymon's choice. `enforce_admins` false on main (lockdown.py
# --profile single-maintainer) passes W10 only when a DECISIONS entry names that exact option.
SINGLE_MAINTAINER_OPTION = "--profile single-maintainer"
_DECISION = re.compile(r"^## (D-\d{3})\b(.*?)(?=^## D-\d{3}\b|\Z)", re.M | re.S)


def single_maintainer_decision(decisions: str) -> str | None:
    """The id of the first DECISIONS entry whose text names `--profile single-maintainer`, else None."""
    for m in _DECISION.finditer(decisions or ""):
        if SINGLE_MAINTAINER_OPTION in m.group(2):
            return m.group(1)
    return None


def w10_profile(prot: dict | None, decisions: str) -> str:
    """The lockdown.py profile W10 reads back: single-maintainer only when main does not enforce
    protection for administrators and a decision names that profile; strict otherwise."""
    admins = (prot or {}).get("enforce_admins")
    admins = admins.get("enabled") if isinstance(admins, dict) else admins
    return "single-maintainer" if admins is False and single_maintainer_decision(decisions) else "strict"


def w10_decide(repo: dict, prot: dict | None, prot_error: tuple[int | None, str] | None,
               decisions: str = "") -> tuple[str, list[str], list[str]]:
    """('PASS' | 'FAIL' | 'HUMAN', evidence lines, problems) from the API read-back. `decisions` is the
    text of docs/build/DECISIONS.md, which alone can make `enforce_admins` false acceptable."""
    lines, problems = [], []

    def need(cond, line):
        (lines if cond else problems).append(line)
        if not cond:
            lines.append("PROBLEM " + line)

    need(repo.get("allow_auto_merge") is False, f"allow_auto_merge {repo.get('allow_auto_merge')}")
    need(repo.get("allow_squash_merge") is True and repo.get("allow_merge_commit") is False
         and repo.get("allow_rebase_merge") is False,
         f"merges: squash {repo.get('allow_squash_merge')}, merge commit {repo.get('allow_merge_commit')}, "
         f"rebase {repo.get('allow_rebase_merge')}")
    if prot is None:
        status, msg = prot_error or (None, "")
        if status == 404 and "Branch not protected" in msg:
            problems.append("main has no branch protection yet (the plan allows it): Phase 7 runs "
                            "tools/dev/lockdown.py --apply")
            lines.append("PROBLEM main: HTTP 404 Branch not protected")
            return "FAIL", lines, problems
        if status in (403, 404):
            lines.append(f"main protection: HTTP {status} {msg[:160]}")
            return "HUMAN", lines, problems
        problems.append(f"main protection unreadable: {status} {msg[:160]}")
        return "FAIL", lines, problems
    rsc = prot.get("required_status_checks") or {}
    ctxs = {c.get("context") for c in rsc.get("checks") or []} | set(rsc.get("contexts") or [])
    need("verdict" in ctxs, f"main required checks {sorted(x for x in ctxs if x)}")
    rev = prot.get("required_pull_request_reviews") or {}
    need(rev.get("require_code_owner_reviews") is True, f"code-owner review required {rev.get('require_code_owner_reviews')}")
    need(rev.get("dismiss_stale_reviews") is True, f"stale approvals dismissed {rev.get('dismiss_stale_reviews')}")
    admins = prot.get("enforce_admins")
    admins = admins.get("enabled") if isinstance(admins, dict) else admins
    if admins is False:
        chosen = single_maintainer_decision(decisions)
        need(chosen is not None, "profile single-maintainer: main does not enforce protection for administrators, "
             + (f"chosen in {chosen}" if chosen else f"and no DECISIONS entry names `{SINGLE_MAINTAINER_OPTION}`"))
    else:
        need(admins is True, f"profile strict: main enforces protection for administrators {admins}")
    return ("FAIL" if problems else "PASS"), lines, problems


@guarded
def check_w10(ctx, rep: Report):
    Outcome, PASS, FAIL, HUMAN = _t()
    api = api_for(ctx)
    repo = api.get("")
    prot, err = None, None
    try:
        prot = api.get("/branches/main/protection")
    except e2e.ApiError as exc:
        err = (exc.status, str(exc))
    decisions = (REPO / "docs" / "build" / "DECISIONS.md").read_text(encoding="utf-8")
    tok = subprocess.run(["gh", "auth", "token"], capture_output=True)    # never logged
    if tok.returncode == 0 and tok.stdout.strip():
        lk = ctx.sh(["uv", "run", "tools/dev/lockdown.py", "--repo", e2e.GH_REPO, "--profile",
                     w10_profile(prot, decisions)], timeout=300, env={"GH_TOKEN": tok.stdout.decode().strip()})
        rep.lines += [f"lockdown read-back: {l}" for l in lk.stdout.decode(errors="replace").splitlines()
                      if l.startswith(("GAP", "PLAN", "PROFILE")) or l.endswith("gap(s)")]
    status, lines, problems = w10_decide(repo, prot, err, decisions)
    rep.lines += lines
    if status == "HUMAN":
        return Outcome(HUMAN, W10_STEPS, evidence=rep.lines)
    if status == "FAIL":
        return Outcome(FAIL, "; ".join(problems)[:900], evidence=rep.lines)
    return Outcome(PASS, "auto-merge off, squash only, verdict required, code-owner review required, stale approvals "
                         "dismissed", evidence=rep.lines)


IMPLEMENTATIONS = {"W1": check_w1, "W2": check_w2, "W3": check_w3, "W4": check_w4, "W5": check_w5, "W7": check_w7,
                   "W8": check_w8, "W9": check_w9, "W10": check_w10, "I3": check_i3}
