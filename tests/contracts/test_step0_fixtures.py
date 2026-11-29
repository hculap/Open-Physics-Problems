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
import shutil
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
def test_f2_close_distinct_directions_inconclusive(tmp_path):
    import judge_numeric

    y = "1." + "0" * 99 + "1"          # 1 + 1e-100: below the last rung (256 bits ~ 1e-77)
    sol = _write_solution(tmp_path, "selftest/n-0003", [["1", "1", "0"], ["1", y, "0"], ["0", "0", "1"]])
    out = judge_numeric.run_numeric(REPO, "selftest/n-0003", sol, "pr-check", head_sha="0" * 40)
    assert out["outcome"] == "inconclusive", out
    assert out["code"] == "precision"
    assert out["summary"] and out["summary"].get("precision_steps", 0) >= 2


# F2b: the same shape at 1e-50 fails the first rung and certifies at a higher one -> accepted
def test_f2b_ladder_step_then_accepted(tmp_path):
    import judge_numeric

    y = "1." + "0" * 49 + "1"
    sol = _write_solution(tmp_path, "selftest/n-0003", [["1", "1", "0"], ["1", y, "0"], ["0", "0", "1"]])
    out = judge_numeric.run_numeric(REPO, "selftest/n-0003", sol, "pr-check", head_sha="0" * 40)
    assert out["outcome"] == "accepted", out
    assert out["summary"]["precision_steps"] >= 2


# F3: beats the recomputed reference but not the published value -> platform record, no literature claim
def test_f3_platform_record_without_literature_claim():
    E = o.Enclosure
    baseline = {
        "published": {"value": "100.000", "decimals": 3,
                      "uncertainty": {"basis": "assumed-rounding", "half_width": "0.0005"}},
        "recomputed": {"lo": "100.010", "hi": "100.010"},
        "discrepancy_note": None,
    }
    cand = o.Result("alice", "sha256:" + "a" * 64, "2026-12-14T09:12:44Z", 1, E(Fraction("100.005"), Fraction("100.005")))
    steps, holder = o.replay("minimize", [cand], o.Enclosure.of(baseline["recomputed"]), Fraction(0))
    assert holder is cand and steps[-1].sets_record
    assert o.literature_claim("minimize", cand.score, baseline, Fraction(0), confirmed=False) == "none"


# F4: one submission evaluated under two specification versions -> both kept and retrievable
def test_f4_two_spec_versions_both_kept():
    import build_index

    out = build_index.build(FIX / "step0" / "main", FIX / "step0" / "records", include_selftest=True)
    lb = json.loads(out["leaderboard.json"])
    inst = next(i for i in lb["instances"] if i["id"] == "selftest/n-0002")
    evals = [e for r in inst["results"] if r["submission_sha256"] == FIXTURE_SUB_F4 for e in r["evaluations"]]
    assert len({e["spec_id"] for e in evals}) == 2


# F5: accepted result whose later audit ends as error -> acceptance still counts, audit error shown
def test_f5_audit_error_keeps_acceptance():
    import build_index

    out = build_index.build(FIX / "step0" / "main", FIX / "step0" / "records", include_selftest=True)
    lb = json.loads(out["leaderboard.json"])
    inst = next(i for i in lb["instances"] if i["id"] == "selftest/n-0004")
    r = next(r for r in inst["results"] if r["submission_sha256"] == FIXTURE_SUB_F5)
    assert r["in_effect"] is True
    assert any(e["kind"] == "audit" and e["outcome"] == "error" for e in r["evaluations"])


# F6: accepted result whose later audit ends as inconclusive -> acceptance counts, open audit shown
def test_f6_audit_inconclusive_keeps_acceptance():
    import build_index

    out = build_index.build(FIX / "step0" / "main", FIX / "step0" / "records", include_selftest=True)
    lb = json.loads(out["leaderboard.json"])
    inst = next(i for i in lb["instances"] if i["id"] == "selftest/n-0004")
    r = next(r for r in inst["results"] if r["submission_sha256"] == FIXTURE_SUB_F6)
    assert r["in_effect"] is True
    assert any(e["kind"] == "audit" and e["outcome"] == "inconclusive" for e in r["evaluations"])


# F7: a commit that changes only site/ -> every spec_id stays the same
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


# F8: an earlier-submitted result accepted after a later one -> the same credit on every rebuild
def test_f8_review_order_does_not_change_credit():
    E = o.Enclosure
    ref = E(Fraction(100), Fraction(100))
    early = o.Result("early", "sha256:" + "1" * 64, "2026-12-01T00:00:00Z", 7, E(Fraction(98), Fraction(98)))
    late = o.Result("late", "sha256:" + "2" * 64, "2026-12-02T00:00:00Z", 5, E(Fraction(99), Fraction(99)))
    for order in ([early, late], [late, early]):
        steps, holder = o.replay("minimize", order, ref, Fraction(0))
        assert holder is early
        assert [(s.result.login if s.result else "literature", s.sets_record) for s in steps] == \
            [("literature", False), ("early", True), ("late", False)]
    import build_index

    a = build_index.build(FIX / "step0" / "main", FIX / "step0" / "records", include_selftest=True)
    b = build_index.build(FIX / "step0" / "main", FIX / "step0" / "records", include_selftest=True)
    assert a["leaderboard.json"] == b["leaderboard.json"]


# F9: a catalog or decision PR with no solution -> its own route satisfies verdict
@pytest.mark.parametrize("path,route", [("catalog/new-entry.yaml", "catalog"),
                                        ("decisions/selftest/n-0002/" + "a" * 64 + ".yaml", "decision")])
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
def test_f10_index_names_commits_and_is_reproducible(tmp_path):
    import build_index

    a = build_index.build(FIX / "step0" / "main", FIX / "step0" / "records", include_selftest=True)
    shutil.copytree(FIX / "step0", tmp_path / "copy")
    b = build_index.build(tmp_path / "copy" / "main", tmp_path / "copy" / "records", include_selftest=True)
    for name in ("problems.json", "leaderboard.json", "feed.xml"):
        assert a[name] == b[name], name
    lb = json.loads(a["leaderboard.json"])
    assert lb["main_sha"] and lb["records_sha"]


# Submission hashes used by the records fixtures (tests/fixtures/step0/records); set by the index slice.
FIXTURE_SUB_F4 = "sha256:" + "4" * 64
FIXTURE_SUB_F5 = "sha256:" + "5" * 64
FIXTURE_SUB_F6 = "sha256:" + "6" * 64
