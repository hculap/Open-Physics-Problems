"""The e2e acceptance checks (tools/dev/checks/e2e_checks.py) on recorded API JSON, offline: a fake Ctx
answers each `gh api` call with what the API returned for the live W1 run of 2026-11-30."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "dev"))
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import accept  # noqa: E402
import e2e  # noqa: E402
from checks import e2e_checks as ec  # noqa: E402

from test_e2e_parse import HEAD, W1_JOBS, W1_RUN  # noqa: E402  (recorded API JSON)

RUN = 46340745135
FP = "sha256:" + "ab" * 32
# Recorded: GET /commits/<head>/check-runs?check_name=verdict&filter=all (W1), trimmed.
W1_CHECK_RUNS = {"check_runs": [{"conclusion": "success", "head_sha": HEAD, "id": 141591762349, "name": "verdict",
                                 "status": "completed"}], "total_count": 1}
# Recorded: the gate.json of run 46340745135, trimmed.
W1_GATE = {"route": "solution-numeric", "routes": ["solution-numeric"], "ok": True, "head_sha": HEAD, "message": None}


def w1_doc(**over) -> dict:
    doc = {"contract": e2e.CONTRACT, "scenario": "w1", "result": "pass", "main_sha": "29d6f7a90dd9193267b599a73eceac17d7fa1cb3",
           "trusted_sha256": FP, "prs": [{"number": 2}],
           "runs": [e2e.run_entry(W1_RUN, "opened")], "jobs": e2e.job_entries(W1_JOBS, "opened"),
           "claims": {"pr": 2, "head_sha": HEAD, "gate": W1_GATE}}
    doc.update(over)
    return doc


class FakeCtx:
    """Answers `gh api -X GET <path>` from a table; anything else is an unknown command (exit 1)."""

    def __init__(self, table: dict[str, object]):
        self.table = table
        self.commands: list[tuple[str, int]] = []
        self.log: list[str] = []

    def sh(self, cmd, timeout=900, env=None, cwd=None, input_bytes=None):
        out, code = b"", 1
        if cmd[:2] == ["gh", "api"]:
            path = cmd[4].split("?")[0]
            for k, v in self.table.items():
                if path == f"repos/{e2e.GH_REPO}{k}":
                    if isinstance(v, int):
                        out, code = f"gh: Not Found (HTTP {v})".encode(), 1
                    else:
                        out, code = json.dumps(v).encode(), 0
                    break
            else:
                out = b"gh: Not Found (HTTP 404)"
        self.commands.append((" ".join(cmd), code))
        return subprocess.CompletedProcess(cmd, code, stdout=out if code == 0 else b"", stderr=out if code else b"")


def w1_table(**over) -> dict:
    t = {f"/actions/runs/{RUN}/attempts/1": W1_RUN,
         f"/actions/runs/{RUN}/attempts/1/jobs": {"jobs": W1_JOBS, "total_count": len(W1_JOBS)},
         f"/actions/runs/{RUN}/artifacts": {"artifacts": []},
         f"/commits/{HEAD}/check-runs": W1_CHECK_RUNS}
    t.update(over)
    return t


@pytest.fixture
def evidence(tmp_path, monkeypatch):
    monkeypatch.setattr(e2e, "EVIDENCE", tmp_path)
    monkeypatch.setattr(e2e, "fingerprint_worktree", lambda root=REPO: FP)

    def put(scenario: str, doc: dict) -> None:
        p = e2e.evidence_path(scenario)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(doc), encoding="utf-8")
    return put


def test_missing_evidence_fails_with_the_rerun_instruction(evidence):
    out = ec.check_w1(FakeCtx({}))
    assert out.status == accept.FAIL and "rerun tools/dev/e2e.py w1" in out.detail


def test_stale_evidence_fails_with_the_rerun_instruction(evidence, monkeypatch):
    evidence("w1", w1_doc())
    monkeypatch.setattr(e2e, "fingerprint_worktree", lambda root=REPO: "sha256:" + "cd" * 32)
    out = ec.check_w1(FakeCtx(w1_table()))
    assert out.status == accept.FAIL and out.detail.startswith("stale: rerun tools/dev/e2e.py w1")


def test_evidence_of_another_scenario_is_refused(evidence):
    evidence("w1", w1_doc(scenario="w2"))
    out = ec.check_w1(FakeCtx(w1_table()))
    assert out.status == accept.FAIL and "rerun tools/dev/e2e.py w1" in out.detail


def test_w1_passes_on_the_recorded_api_json(evidence):
    evidence("w1", w1_doc())
    ctx = FakeCtx(w1_table())
    out = ec.check_w1(ctx)
    assert out.status == accept.PASS, out.detail
    assert out.runs == [W1_RUN["html_url"]]
    assert any(c.startswith(f"gh api -X GET repos/{e2e.GH_REPO}/actions/runs/{RUN}/attempts/1") for c, _ in ctx.commands)


def test_w1_fails_when_the_live_run_no_longer_matches(evidence):
    evidence("w1", w1_doc())
    out = ec.check_w1(FakeCtx(w1_table(**{f"/actions/runs/{RUN}/attempts/1": dict(W1_RUN, conclusion="failure")})))
    assert out.status == accept.FAIL and "concluded failure (recorded success)" in out.detail


def test_w1_fails_when_the_verdict_job_changed(evidence):
    jobs = [dict(j, conclusion="failure") if j["name"] == "verdict" else j for j in W1_JOBS]
    evidence("w1", w1_doc())
    out = ec.check_w1(FakeCtx(w1_table(**{f"/actions/runs/{RUN}/attempts/1/jobs": {"jobs": jobs}})))
    assert out.status == accept.FAIL and "verdict job 141591762349 concluded failure" in out.detail


def test_w1_fails_without_the_verdict_check_run_on_the_head(evidence):
    evidence("w1", w1_doc())
    out = ec.check_w1(FakeCtx(w1_table(**{f"/commits/{HEAD}/check-runs": {"check_runs": []}})))
    assert out.status == accept.FAIL and "on the head commit is absent" in out.detail


def test_w1_fails_when_the_recorded_scenario_did_not_pass(evidence):
    evidence("w1", w1_doc(result="fail", failure="verdict did not succeed on the head commit"))
    out = ec.check_w1(FakeCtx(w1_table()))
    assert out.status == accept.FAIL and "ended fail" in out.detail


def test_an_expired_run_fails_with_the_api_status(evidence):
    evidence("w1", w1_doc())
    out = ec.check_w1(FakeCtx(w1_table(**{f"/actions/runs/{RUN}/attempts/1": 404})))
    assert out.status == accept.FAIL and out.detail.startswith("API: HTTP 404")


def test_w9_without_the_outside_token_is_human_with_the_steps(evidence, monkeypatch):
    monkeypatch.delenv("OPP_E2E_OUTSIDE_TOKEN", raising=False)
    out = ec.check_w9(FakeCtx({"": {"private": True, "owner": {"type": "User"}}}))
    assert out.status == accept.HUMAN and "OPP_E2E_OUTSIDE_TOKEN" in out.detail and "e2e.py w9" in out.detail


def test_w9_with_the_token_but_no_evidence_fails(evidence, monkeypatch):
    monkeypatch.setenv("OPP_E2E_OUTSIDE_TOKEN", "not-a-real-token")
    out = ec.check_w9(FakeCtx({}))
    assert out.status == accept.FAIL and "run tools/dev/e2e.py w9" in out.detail


LOCKED = {"allow_auto_merge": False, "allow_squash_merge": True, "allow_merge_commit": False, "allow_rebase_merge": False}
PROTECTED = {"required_status_checks": {"strict": True, "checks": [{"context": "verdict", "app_id": 15368}]},
             "required_pull_request_reviews": {"dismiss_stale_reviews": True, "require_code_owner_reviews": True},
             "enforce_admins": {"enabled": True}}


def test_w10_passes_only_with_every_setting():
    assert ec.w10_decide(LOCKED, PROTECTED, None)[0] == "PASS"
    for repo, prot in ((dict(LOCKED, allow_auto_merge=True), PROTECTED),
                       (dict(LOCKED, allow_rebase_merge=True), PROTECTED),
                       (LOCKED, dict(PROTECTED, required_status_checks={"checks": [{"context": "gate"}]})),
                       (LOCKED, dict(PROTECTED, required_pull_request_reviews={"dismiss_stale_reviews": True})),
                       (LOCKED, dict(PROTECTED, required_pull_request_reviews={"require_code_owner_reviews": True}))):
        assert ec.w10_decide(repo, prot, None)[0] == "FAIL"


SINGLE = dict(PROTECTED, enforce_admins={"enabled": False})
CHOSEN = ("## D-040 Launch today\n- **Open, for Szymon:** the lock-down profile for a single maintainer.\n\n"
          "## D-041 The single-maintainer lock-down\n- **Decision:** Szymon applies `uv run tools/dev/lockdown.py "
          "--apply --profile single-maintainer`.\n")


def test_w10_accepts_single_maintainer_only_with_a_decision_naming_it():
    """D-040: enforce_admins false passes only when a DECISIONS entry names `--profile single-maintainer`."""
    status, lines, _ = ec.w10_decide(LOCKED, SINGLE, None, CHOSEN)
    assert status == "PASS" and any("profile single-maintainer" in l and "chosen in D-041" in l for l in lines)
    for decisions in ("", CHOSEN.split("## D-041")[0],             # D-040 alone only says "single maintainer"
                      CHOSEN.replace("--profile single-maintainer", "--profile strict"),
                      "single-maintainer --profile single-maintainer\n"):       # outside any D-NNN entry
        status, _, problems = ec.w10_decide(LOCKED, SINGLE, None, decisions)
        assert status == "FAIL" and "no DECISIONS entry names `--profile single-maintainer`" in problems[-1], decisions
    assert ec.w10_decide(LOCKED, dict(PROTECTED, enforce_admins=None), None, CHOSEN)[0] == "FAIL"
    assert ec.w10_decide(LOCKED, PROTECTED, None, CHOSEN)[0] == "PASS"     # strict passes with or without one


def test_w10_reads_back_the_profile_the_decision_allows():
    assert ec.w10_profile(SINGLE, CHOSEN) == "single-maintainer"
    assert ec.w10_profile(SINGLE, "") == "strict"           # so the lockdown read-back names the gap
    assert ec.w10_profile(PROTECTED, CHOSEN) == "strict"
    assert ec.w10_profile(None, CHOSEN) == "strict"


def test_d041_is_the_decision_that_allows_the_single_maintainer_profile():
    """Szymon chose the profile in D-041; that entry, and no earlier one, is what W10 accepts it on."""
    text = (REPO / "docs" / "build" / "DECISIONS.md").read_text(encoding="utf-8")
    assert ec.single_maintainer_decision(text) == "D-041"
    status, lines, problems = ec.w10_decide(LOCKED, SINGLE, None, text)
    assert status == "PASS" and any("chosen in D-041" in l for l in lines), problems
    assert ec.w10_profile(SINGLE, text) == "single-maintainer"
    before = text.split("\n## D-041 ", 1)[0]                  # the decisions as they stood before D-041
    assert ec.single_maintainer_decision(before) is None
    assert ec.w10_decide(LOCKED, SINGLE, None, before)[0] == "FAIL"


def test_w10_unprotected_main_is_a_fail_not_a_human_gate():
    # recorded 2026-11-30: GET /branches/main/protection -> 404 {"message":"Branch not protected"}
    status, _, problems = ec.w10_decide(LOCKED, None, (404, "HTTP 404: gh: Branch not protected (HTTP 404)"))
    assert status == "FAIL" and "lockdown.py --apply" in problems[-1]


@pytest.mark.parametrize("err", [(403, "HTTP 403: Upgrade to GitHub Pro or make this repository public to enable this feature."),
                                 (404, "HTTP 404: Not Found")])
def test_w10_unavailable_protection_is_human(err):
    assert ec.w10_decide(LOCKED, None, err)[0] == "HUMAN"


# ---------------------------------------------------------------------------
# W5 (D-050): the deployed site is checked on the scenario's fetch, and live only for not going back
# ---------------------------------------------------------------------------

OLD, NEW = "1" * 40, "2" * 40


@pytest.mark.parametrize("status, ok", [("identical", True), ("ahead", True), ("behind", False), ("diverged", False)])
def test_the_live_site_counts_only_at_or_after_the_recorded_commit(status, ok):
    api = ec.api_for(FakeCtx({f"/compare/{OLD}...{NEW}": {"status": status}}))
    assert ec._at_or_after(api, OLD, NEW) is ok


@pytest.mark.parametrize("older, newer", [(None, NEW), ("", NEW), ("abc", NEW), (OLD, None), (OLD, "x" * 40)])
def test_a_missing_or_malformed_commit_id_is_never_at_or_after(older, newer):
    ctx = FakeCtx({})
    assert ec._at_or_after(ec.api_for(ctx), older, newer) is False
    assert ctx.commands == [], "nothing is asked of the API for a malformed id"


def test_an_unknown_compare_is_never_at_or_after():
    assert ec._at_or_after(ec.api_for(FakeCtx({})), OLD, NEW) is False


def test_the_site_url_comes_from_the_environment_or_the_repository_variable(monkeypatch):
    monkeypatch.setenv("OPP_SITE_URL", "https://example.netlify.app")
    assert e2e.site_url(None) == "https://example.netlify.app/"
    monkeypatch.delenv("OPP_SITE_URL")
    api = ec.api_for(FakeCtx({"/actions/variables/OPP_SITE_URL": {"name": "OPP_SITE_URL",
                                                                   "value": "https://open-physics-problems.netlify.app/"}}))
    assert e2e.site_url(api) == "https://open-physics-problems.netlify.app/"
    for bad in ("http://example.org/", "https://example.org/?x=1", "file:///etc/passwd", ""):
        monkeypatch.setenv("OPP_SITE_URL", bad)
        assert e2e.site_url(None) is None, bad


# ---------------------------------------------------------------------------
# W3 (E2E-08): each route PR's verdict follows its route jobs
# ---------------------------------------------------------------------------

# Recorded: job log of the verdict of run 46422665850 (W3 problem route, before d28390e), its report lines.
E2E07_VERDICT_LOG = """2026-11-30T12:52:25.5117929Z ## verdict
2026-11-30T12:52:25.5118575Z 
2026-11-30T12:52:25.5137740Z - head: `6068c5fce786026027b4ef739f95f4571bd66396`
2026-11-30T12:52:25.5157618Z - route: `none`
2026-11-30T12:52:25.5167292Z 
2026-11-30T12:52:25.5168076Z | required check | result |
2026-11-30T12:52:25.5168846Z | --- | --- |
2026-11-30T12:52:25.5169312Z | (none) | |
2026-11-30T12:52:25.5169667Z 
2026-11-30T12:52:25.5170012Z **FAIL**: the gate job's outputs are incomplete
2026-11-30T12:52:25.5269649Z ##[error]Process completed with exit code 1.
"""
# Not recorded: the same report as cmd_verdict prints it when a route job failed (tools/ci.py verdict_decision).
ROUTE_FAILED_LOG = E2E07_VERDICT_LOG.replace("the gate job's outputs are incomplete",
                                             "required job \\`problem-approvals\\` is failure")
PROBLEM_OWNS = ["problem-approvals", "problem-tests"]


def test_the_real_e2e07_verdict_line_fails_w3_on_a_route_whose_jobs_failed():
    jobs = {"problem-approvals": "failure", "problem-tests": "failure", "verdict": "failure"}
    why = ec.w3_verdict_problem(PROBLEM_OWNS, jobs, E2E07_VERDICT_LOG)
    assert why and "the gate job's outputs are incomplete" in why


def test_a_verdict_red_because_a_route_job_failed_passes_w3():
    jobs = {"problem-approvals": "failure", "problem-tests": "failure", "verdict": "failure"}
    assert ec.w3_verdict_problem(PROBLEM_OWNS, jobs, ROUTE_FAILED_LOG) is None


def test_a_red_verdict_on_a_green_route_and_a_green_verdict_on_a_red_route_fail_w3():
    assert ec.w3_verdict_problem(["catalog"], {"catalog": "success", "verdict": "failure"}, E2E07_VERDICT_LOG) \
        == "the route jobs say success"
    assert ec.w3_verdict_problem(["catalog"], {"catalog": "failure", "verdict": "success"}, "") \
        == "the route jobs say failure"
    assert ec.w3_verdict_problem(["catalog"], {"catalog": "success", "verdict": "success"}, "") is None


def test_a_red_verdict_without_its_line_fails_w3():
    jobs = {"problem-approvals": "failure", "problem-tests": "success", "verdict": "failure"}
    assert ec.w3_verdict_problem(PROBLEM_OWNS, jobs, "") == "no verdict line found in its log"


# Not recorded: the line cmd_verdict prints (CONF4-03) with every failing reason joined by "; ".
SECOND_REASON_LOG = E2E07_VERDICT_LOG.replace(
    "the gate job's outputs are incomplete",
    "required job \\`problem-approvals\\` is failure; the gate artifact differs from the gate job's outputs \\(\\`sha256\\`\\)")
BOTH_JOBS_LOG = E2E07_VERDICT_LOG.replace(
    "the gate job's outputs are incomplete",
    "required job \\`problem-approvals\\` is failure; required job \\`problem-tests\\` is failure")


def test_a_second_reason_behind_a_failed_route_job_fails_w3():
    """CONF4-03: the verdict names every failing reason. A line that starts with a failed route job no
    longer hides a second error: each reason must name a failed route job."""
    jobs = {"problem-approvals": "failure", "problem-tests": "success", "verdict": "failure"}
    assert ec.w3_verdict_problem(PROBLEM_OWNS, jobs, SECOND_REASON_LOG) == \
        "red for another reason: the gate artifact differs from the gate job's outputs (`sha256`)"


def test_a_verdict_red_on_every_failed_route_job_passes_w3():
    jobs = {"problem-approvals": "failure", "problem-tests": "failure", "verdict": "failure"}
    assert ec.w3_verdict_problem(PROBLEM_OWNS, jobs, BOTH_JOBS_LOG) is None
    assert ec.w3_verdict_problem(PROBLEM_OWNS, dict(jobs, **{"problem-tests": "success"}), BOTH_JOBS_LOG) == \
        "red for another reason: required job `problem-tests` is failure"


# ---------------------------------------------------------------------------
# W5 (D-050): the fetch made right after the deploy names both commits
# ---------------------------------------------------------------------------

def test_w5_needs_the_post_deploy_fetch_to_name_both_commits():
    good = {"curl_exit": 0, "main_sha": OLD, "records_sha": NEW}
    assert ec.w5_deployed_at_run(good, OLD, NEW)
    for bad in ({}, dict(good, curl_exit=22), dict(good, main_sha=NEW), dict(good, records_sha=OLD),
                dict(good, main_sha=None)):
        assert not ec.w5_deployed_at_run(bad, OLD, NEW), bad
    assert not ec.w5_deployed_at_run(good, None, NEW) and not ec.w5_deployed_at_run(good, OLD, None)


# ---------------------------------------------------------------------------
# S5 (CONF4-01, CONF4-04): the live site is this commit's, and shows the W5 result in effect
# ---------------------------------------------------------------------------

import checks  # noqa: E402

W5_PATH = "problems/selftest/solutions/n-0002/hculap/2026-11-30-5162205.json"
W5_RUN = "gh-46344946727-1"


def s5_inputs(status="in-effect", main=None, runs=(W5_RUN,), article_status="in-effect"):
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()
    lb = {"main_sha": head if main is None else main, "records_sha": NEW,
          "instances": [{"id": "selftest/n-0002", "results": [
              {"path": W5_PATH, "submission_sha256": "sha256:" + "ab" * 32, "status": status,
               "in_effect": status == "in-effect",
               "evaluations": [{"run_id": r} for r in runs]}]}]}
    anchor = checks.result_anchor({"path": W5_PATH, "submission_sha256": "sha256:" + "ab" * 32})
    page = (f'<article class="result" id="{anchor}" data-status="{article_status}"><a>2026-11-30-5162205.json</a>'
            f'</article>')
    claims = {"path": W5_PATH, "run_id": W5_RUN, "records_commit_of_run": OLD}
    return lb, page, claims


def test_s5_passes_when_the_live_site_is_this_commit_and_shows_the_w5_result_in_effect():
    lb, page, claims = s5_inputs()
    ctx = FakeCtx({f"/compare/{OLD}...{NEW}": {"status": "ahead"}})
    assert checks.s5_site_problems(ctx, lb, page, claims, []) == []


def test_s5_fails_on_a_page_that_names_the_file_but_awaits_its_record():
    """CONF4-01: the reviewer's repro. A merged file shows on the page as awaiting its record, and the
    author's login is in every repository link; neither is the W5 record shown."""
    lb, page, claims = s5_inputs(article_status="awaiting-record")
    ctx = FakeCtx({f"/compare/{OLD}...{NEW}": {"status": "ahead"}})
    problems = checks.s5_site_problems(ctx, lb, page + '<a href="https://github.com/hculap/x">hculap</a>', claims, [])
    assert problems and "does not show 2026-11-30-5162205.json as one result in effect" in problems[0]


@pytest.mark.parametrize("change", ["other-commit", "not-in-effect", "other-run", "records-behind"])
def test_s5_fails_when_any_part_does_not_hold(change):
    lb, page, claims = s5_inputs(main=OLD if change == "other-commit" else None,
                                 status="revoked" if change == "not-in-effect" else "in-effect",
                                 runs=("gh-1-1",) if change == "other-run" else (W5_RUN,))
    ctx = FakeCtx({f"/compare/{OLD}...{NEW}": {"status": "behind" if change == "records-behind" else "ahead"}})
    assert len(checks.s5_site_problems(ctx, lb, page, claims, [])) == 1
