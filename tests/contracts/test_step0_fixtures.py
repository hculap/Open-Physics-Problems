"""PRD Step 0 fixtures (Plan, Step 0, fixture table), as executable tests.

Each test names the fixture it encodes (F1..F10). Tests that exercise a
component not built yet fail at import or with a missing-file error: that is
the "right reason" until the owning slice lands. They are never skipped.

Frozen interfaces these tests rely on (docs/build/PLAN.md, Interfaces):
  tools/judge_numeric.py : run_numeric(repo, problem_id, solution_path, kind, budget_s=None, *, head_sha=None) -> judge-output dict
  tools/build_index.py   : build(main_dir, records_dir, pending=None, include_selftest=False) -> dict[name, bytes]
  tools/ci.py            : verdict_decision(routes, jobs, head_sha, gate_file_sha256) -> (ok: bool, message: str);
                         a requirement missing from `jobs` fails closed
"""
from __future__ import annotations

import json
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))

import oppcore as o  # noqa: E402

FIX = REPO / "tests" / "fixtures"


def _write_solution(tmp_path: Path, problem: str, points: list[list[str]]) -> Path:
    doc = {"problem": problem, "payload": {"points": points}, "claimed_score": None,
           "meta": {"agent": "fixture", "model": "none", "human_role": "none",
                    "method": "Step 0 fixture", "derived_from": None, "notes": None}}
    p = tmp_path / "solution.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    return p


# F1: exact duplicate Thomson directions, one a positive multiple -> rejected, reason named
@pytest.mark.N2
def test_f1_duplicate_direction_positive_multiple_rejected(tmp_path):
    import judge_numeric

    sol = _write_solution(tmp_path, "selftest/n-0003",
                          [["1", "0", "0"], ["2", "0", "0"], ["0", "1", "0"]])
    out = judge_numeric.run_numeric(REPO, "selftest/n-0003", sol, "pr-check", head_sha="0" * 40)
    assert out["outcome"] == "rejected"
    assert out["code"] == "duplicate-direction"
    assert "duplicate" in out["reason"].lower()


# F2: distinct directions too close for the first precision -> precision raised, then inconclusive.
# Both coordinates of the close pair cancel (no exact zero), so the outcome does not depend on the
# interval library (review P2-11); the literal stays within the 120-character limit.
@pytest.mark.N3
def test_f2_close_distinct_directions_inconclusive(tmp_path):
    import judge_numeric

    y = "1." + "0" * 99 + "1"          # 1 + 1e-100: below the last rung (256 bits ~ 1e-77)
    sol = _write_solution(tmp_path, "selftest/n-0003", [["1", "1", "0"], ["1", y, "0"], ["0", "0", "1"]])
    out = judge_numeric.run_numeric(REPO, "selftest/n-0003", sol, "pr-check", head_sha="0" * 40)
    assert out["outcome"] == "inconclusive", out
    assert out["code"] == "precision"
    assert out["summary"] and out["summary"].get("precision_steps", 0) >= 2


# F2b: the same shape at 1e-50 fails the first rung and certifies at a higher one -> accepted
@pytest.mark.N3
def test_f2b_ladder_step_then_accepted(tmp_path):
    import judge_numeric

    y = "1." + "0" * 49 + "1"
    sol = _write_solution(tmp_path, "selftest/n-0003", [["1", "1", "0"], ["1", y, "0"], ["0", "0", "1"]])
    out = judge_numeric.run_numeric(REPO, "selftest/n-0003", sol, "pr-check", head_sha="0" * 40)
    assert out["outcome"] == "accepted", out
    assert out["summary"]["precision_steps"] >= 2


# F3: beats the recomputed reference but not the published value -> platform record, no literature claim
@pytest.mark.N6
def test_f3_platform_record_without_literature_claim():
    E = o.Enclosure
    baseline = {
        "published": {"value": "100.000", "decimals": 3,
                      "uncertainty": {"basis": "assumed-rounding", "half_width": "0.0005"}},
        "recomputed": {"lo": "100.010", "hi": "100.010"},
        "discrepancy_note": None,
    }
    cand = o.Result("alice", "sha256:" + "a" * 64, "2026-12-14T09:12:44Z", 1, E(Fraction("100.005"), Fraction("100.005")))
    steps, holder = o.replay("minimize", [cand], o.Enclosure.of(baseline["recomputed"]), Fraction(0),
                             reference_state="current")
    assert holder is cand and steps[-1].sets_record
    assert o.literature_claim("minimize", cand.score, baseline, Fraction(0), confirmed=False,
                              reference_current=True) == "none"


# F4, F5, F6, F8 and F10 build the index over real git repositories that
# tests/fixtures/step0/repos.py replays from the frozen fixture trees (review P2-12;
# tests/fixtures/step0/README.md). Their commit ids and submission hashes are real.

def _step0():
    """tests/fixtures/step0/repos.py (standard library only): make_repos, fresh_clone, SUB_*."""
    path = str(FIX / "step0")
    if path not in sys.path:
        sys.path.insert(0, path)
    import repos

    return repos


def _pending() -> bytes:
    """The frozen pending.json snapshot (open PR 3 on selftest/n-0004), as exact bytes (PLAN 2.4)."""
    return (FIX / "step0" / "pending.json").read_bytes()


def _build(main_dir: Path, records_dir: Path) -> dict:
    import build_index

    return build_index.build(main_dir, records_dir, pending=_pending(), include_selftest=True)


def _leaderboard(out: dict, main_sha: str, records_sha: str) -> dict:
    lb = json.loads(out["leaderboard.json"])
    assert (lb["main_sha"], lb["records_sha"]) == (main_sha, records_sha)
    return lb


def _instance(lb: dict, problem_id: str) -> dict:
    return next(i for i in lb["instances"] if i["id"] == problem_id)


def _result(inst: dict, submission: str) -> dict:
    return next(r for r in inst["results"] if r["submission_sha256"] == submission)


def _record_score(records_dir: Path, problem_id: str, submission: str, spec: str, kind: str) -> o.Enclosure:
    """Score of the submission's record file of `kind` under `spec`, read from the records checkout
    (records/<family>/<instance>/<submission hex>/<spec hex>.<run_id>.json, RULES 3.2)."""
    folder = records_dir / "records" / problem_id / o.bare_hex(submission)
    recs = [json.loads(p.read_bytes()) for p in sorted(folder.glob(o.bare_hex(spec) + ".*.json"))]
    (rec,) = [r for r in recs if r["run"]["kind"] == kind]
    return o.Enclosure.of(rec["result"]["score"])


# F4: one submission evaluated under two specification versions -> both kept and retrievable
@pytest.mark.req("R-E-38", "R-E-186")
@pytest.mark.I3
def test_f4_two_spec_versions_both_kept(tmp_path):
    s = _step0()
    main_dir, records_dir, main_sha, records_sha = s.make_repos(tmp_path, version="v2")
    pid = "selftest/n-0002"
    v1, v2 = o.spec_id(FIX / "step0" / "main", pid), o.spec_id(main_dir, pid)
    assert v1 != v2
    lb = _leaderboard(_build(main_dir, records_dir), main_sha, records_sha)
    inst = _instance(lb, pid)
    assert inst["spec_id"] == v2
    r = _result(inst, s.SUB_F4)
    assert r["in_effect"] is True
    assert {e["spec_id"] for e in r["evaluations"]} == {v1, v2}
    assert {(e["spec_id"], e["kind"], e["outcome"], e["current_spec"]) for e in r["evaluations"]} == \
        {(v1, "record", "accepted", False), (v2, "reverify", "accepted", True)}
    for e in r["evaluations"]:  # each retrievable by submission hash, spec_id and run_id
        assert (records_dir / o.record_path(pid, s.SUB_F4, e["spec_id"], e["run_id"], r["path"])).is_file()


# F5: accepted result whose later audit ends as error -> acceptance still counts, audit error shown
@pytest.mark.req("R-E-39")
@pytest.mark.W8
def test_f5_audit_error_keeps_acceptance(tmp_path):
    s = _step0()
    main_dir, records_dir, main_sha, records_sha = s.make_repos(tmp_path)
    pid = "selftest/n-0004"
    lb = _leaderboard(_build(main_dir, records_dir), main_sha, records_sha)
    r = _result(_instance(lb, pid), s.SUB_F5)
    assert r["in_effect"] is True and r["claims"]["valid"] is True
    assert o.Enclosure.of(r["score"]) == _record_score(records_dir, pid, s.SUB_F5, o.spec_id(main_dir, pid), "record")
    assert any(e["kind"] == "audit" and e["outcome"] == "error" for e in r["evaluations"])
    assert r["audit_flag"] == "audit-error"


# F6: accepted result whose later audit ends as inconclusive -> acceptance counts, open audit shown
@pytest.mark.req("R-E-41")
@pytest.mark.W8
def test_f6_audit_inconclusive_keeps_acceptance(tmp_path):
    s = _step0()
    main_dir, records_dir, main_sha, records_sha = s.make_repos(tmp_path)
    pid = "selftest/n-0004"
    lb = _leaderboard(_build(main_dir, records_dir), main_sha, records_sha)
    inst = _instance(lb, pid)
    r = _result(inst, s.SUB_F6)
    assert r["in_effect"] is True and r["claims"]["valid"] is True
    assert o.Enclosure.of(r["score"]) == _record_score(records_dir, pid, s.SUB_F6, o.spec_id(main_dir, pid), "record")
    assert any(e["kind"] == "audit" and e["outcome"] == "inconclusive" for e in r["evaluations"])
    assert r["audit_flag"] == "audit-inconclusive"
    # F6 still holds the n-0004 record; open PR 3 in pending.json was first seen earlier (RULES 5.4.7)
    assert inst["record"]["submission_sha256"] == s.SUB_F6 and inst["record"]["provisional"] is True


# F7: a commit that changes only site/ -> every spec_id stays the same
@pytest.mark.I3
def test_f7_site_only_change_keeps_every_spec_id(tmp_path):
    clone = tmp_path / "clone"
    subprocess.run(["git", "clone", "-q", "--no-hardlinks", str(REPO), str(clone)], check=True)
    fams = o.list_families(clone)
    assert fams, "no problem families on main yet"
    ids = [i.problem_id for f in fams for i in o.instances(clone, f)]
    before = {pid: o.spec_id(clone, pid) for pid in ids}
    site = clone / "site"
    site.mkdir(exist_ok=True)
    (site / "fixture-f7.txt").write_text("site-only change\n")
    for p in site.rglob("*.html"):
        p.write_text(p.read_text() + "\n<!-- f7 -->\n")
    after = {pid: o.spec_id(clone, pid) for pid in ids}
    assert before == after


# F8: an earlier-submitted result accepted after a later one -> the same credit on every rebuild.
# On selftest/n-0002 early has the earlier first_seen, the higher PR number and the later record
# run; late is better than ada by the margin but within the margin of early, so review order would
# credit late (tests/fixtures/step0/test_fixture_data.py shows this under oppcore.replay).
@pytest.mark.req("R-E-44")
@pytest.mark.I2
def test_f8_review_order_does_not_change_credit(tmp_path):
    s = _step0()
    main_dir, records_dir, main_sha, records_sha = s.make_repos(tmp_path)
    a = _build(main_dir, records_dir)
    b = _build(main_dir, records_dir)
    for name in ("problems.json", "leaderboard.json", "feed.xml"):
        assert a[name] == b[name], name
    inst = _instance(_leaderboard(a, main_sha, records_sha), "selftest/n-0002")
    early, late = _result(inst, s.SUB_F8_EARLY), _result(inst, s.SUB_F8_LATE)
    assert inst["record"]["submission_sha256"] == s.SUB_F8_EARLY
    assert inst["record"]["first_seen"] == early["first_seen"] == s.ROLES["F8_EARLY"].first_seen
    assert early["sets_record"] is True and early["holds_record"] is True
    assert late["in_effect"] is True and late["sets_record"] is False and late["holds_record"] is False


# F9: a catalog or decision PR with no solution -> its own route satisfies verdict
# (the family.yaml and catalog decision files of RULES 3.3 take the decision route too)
@pytest.mark.W3
@pytest.mark.parametrize("path,route", [("catalog/new-entry.yaml", "catalog"),
                                        ("decisions/selftest/n-0002/" + "a" * 64 + ".yaml", "decision"),
                                        ("decisions/selftest/family.yaml", "decision"),
                                        ("decisions/catalog/dark-matter.yaml", "decision")])
def test_f9_catalog_and_decision_routes(path, route):
    policy = o.load_path_policy()
    r = o.classify([o.Change("A", path)], policy)
    assert r.ok and r.route == route
    import ci

    ok, msg = ci.verdict_decision(r.routes, {"gate": "success", route: "success"}, "0" * 40, None)
    assert ok, msg
    for bad in ("skipped", "cancelled", "failure"):
        ok, _ = ci.verdict_decision(r.routes, {"gate": "success", route: bad}, "0" * 40, None)
        assert not ok, bad
    ok, _ = ci.verdict_decision(r.routes, {"gate": "skipped", route: "success"}, "0" * 40, None)
    assert not ok
    # a requirement that is absent from `jobs` fails closed, never counts as satisfied
    ok, _ = ci.verdict_decision(r.routes, {route: "success"}, "0" * 40, None)
    assert not ok
    ok, _ = ci.verdict_decision(r.routes, {"gate": "success"}, "0" * 40, None)
    assert not ok


# F10: an index rebuilt from scratch names its main and records commits and reproduces the same tables
@pytest.mark.req("R-E-47", "R-E-48")
@pytest.mark.I1
def test_f10_index_names_commits_and_is_reproducible(tmp_path):
    s = _step0()
    main_dir, records_dir, main_sha, records_sha = s.make_repos(tmp_path / "made")
    main_clone = s.fresh_clone(main_dir, tmp_path / "clone" / "main")
    records_clone = s.fresh_clone(records_dir, tmp_path / "clone" / "records")
    a = _build(main_dir, records_dir)
    b = _build(main_clone, records_clone)
    for name in ("problems.json", "leaderboard.json", "feed.xml"):
        assert a[name] == b[name], name
    lb = _leaderboard(a, main_sha, records_sha)
    assert lb["generated"] == s.records_time("v1")                    # commit time of records_sha (RULES 7)
    assert lb["pending_snapshot"] == o.sha256_id(_pending())          # sha256 of the exact bytes (PLAN 2.4)
    problems = json.loads(a["problems.json"])
    assert (problems["main_sha"], problems["records_sha"]) == (main_sha, records_sha)
