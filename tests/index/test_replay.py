"""Record credit through build(): the comparison policy, priority, review order, holders and policy changes
(RULES 5.2-5.4, 2.4; brief checks N6 and I2). Every scenario is real git repositories made at test time."""
from __future__ import annotations

import json

import pytest

import oppcore as o

PID = "fam/n-0001"


def _reference_family(sc, delta="0.001", instances=("n-0001",), recomputed=("100.010", "100.010"), published=None):
    sc.family("fam", min_improvement=delta, instances=instances)
    for iid in instances:
        sc.baseline(f"fam/{iid}", published=published, recomputed=recomputed)


@pytest.mark.N6
@pytest.mark.req("R-C-110", "R-C-153")
def test_beats_the_recomputed_reference_not_the_published_value_platform_record_without_literature_claim(sc):
    # published 100.000 (rounding: [99.9995, 100.0005]); our judge recomputes the configuration to 100.010
    _reference_family(sc, published="100.000")
    alice = sc.solution(PID, "alice", "a")
    sc.record(alice, ("100.005", "100.005"), run="gh-10-1", first_seen="2026-11-02T00:00:00Z")
    out = sc.build()
    inst, r = out.inst(PID), out.result(alice)
    assert inst["baseline"]["reference_state"] == "current"
    assert inst["baseline"]["published_interval"] == {"lo": "99.9995", "hi": "100.0005"}
    assert r["sets_record"] and r["holds_record"] and r["claims"]["platform_record"] is True
    assert r["claims"]["literature"] == "none"                 # not better than the published value
    assert inst["record"]["login"] == "alice" and inst["record"]["claims"]["literature"] == "none"
    lit = inst["history"][0]                                   # the replay starts at the recomputed reference
    assert (lit["kind"], lit["score"], lit["login"]) == ("literature", {"lo": "100.010", "hi": "100.010"}, None)
    assert [(h["kind"], h["login"]) for h in inst["history"]] == [("literature", None), ("record", "alice")]


@pytest.mark.N6
@pytest.mark.req("R-C-111", "R-C-112")
def test_results_just_inside_and_just_outside_the_margin(sc):
    # reference [100.010, 100.010], min_improvement 0.001: a record needs hi + 0.001 < 100.010
    _reference_family(sc, instances=("n-0001", "n-0002"))
    inside = sc.solution("fam/n-0001", "inside", "i")
    outside = sc.solution("fam/n-0002", "outside", "o")
    sc.record(inside, ("100.0080", "100.0089999"), run="gh-10-1")
    sc.record(outside, ("100.0080", "100.0090"), run="gh-11-1")     # hi + delta == the reference: not below it
    out = sc.build()
    r_in, r_out = out.result(inside), out.result(outside)
    assert r_in["sets_record"] and r_in["holds_record"] and out.holder("fam/n-0001") == "inside"
    assert r_out["in_effect"] and r_out["claims"]["valid"] is True
    assert not r_out["sets_record"] and not r_out["holds_record"] and r_out["claims"]["platform_record"] is False
    assert out.inst("fam/n-0002")["record"] is None             # the reference still holds
    assert out.person("outside") is None


@pytest.mark.I2
@pytest.mark.req("R-C-116", "R-E-44")
def test_review_order_does_not_change_credit(sc):
    # reference 100, delta 0: early (first seen 12-01, PR 7, recorded LAST) scores 98; late (first seen 12-02,
    # PR 5, recorded FIRST) scores 99. Priority order is 100, 98, 99: early holds and late sets nothing.
    _reference_family(sc, delta="0", recomputed=("100", "100"))
    early = sc.solution(PID, "early", "e")
    late = sc.solution(PID, "late", "l")
    sc.record(late, ("99", "99"), run="gh-10-1", first_seen="2026-12-02T00:00:00Z", pr=5)
    first = sc.build()
    assert first.holder(PID) == "late"                         # before early is recorded, late holds
    sc.record(early, ("98", "98"), run="gh-20-1", first_seen="2026-12-01T00:00:00Z", pr=7)
    out = sc.build()
    inst = out.inst(PID)
    assert inst["record"]["login"] == "early" and inst["record"]["first_seen"] == "2026-12-01T00:00:00Z"
    assert out.result(early)["sets_record"] and out.result(early)["holds_record"]
    assert out.result(late)["in_effect"] and not out.result(late)["sets_record"]
    kinds = [(h["kind"], h["login"]) for h in inst["history"]]
    assert kinds == [("literature", None), ("record", "early"), ("credit-change", "late")]
    change = inst["history"][2]
    assert "recorded later but has priority" in change["reason"] and "early" in change["reason"]
    assert (out.person("early")["records_held"], out.person("late")) == (1, None)


@pytest.mark.I2
def test_credit_is_the_same_whichever_result_was_recorded_first(tmp_path):
    from scenario import Scenario

    outs = []
    for name, runs in (("a", ("gh-10-1", "gh-20-1")), ("b", ("gh-20-1", "gh-10-1"))):
        sc = Scenario(tmp_path / name)
        _reference_family(sc, delta="0", recomputed=("100", "100"))
        early = sc.solution(PID, "early", "e")
        late = sc.solution(PID, "late", "l")
        sc.record(early, ("98", "98"), run=runs[0], first_seen="2026-12-01T00:00:00Z", pr=7)
        sc.record(late, ("99", "99"), run=runs[1], first_seen="2026-12-02T00:00:00Z", pr=5)
        outs.append(sc.build())
    a, b = (out.inst(PID) for out in outs)
    for inst in (a, b):
        assert inst["record"]["login"] == "early"
        assert [(r["login"], r["sets_record"], r["holds_record"]) for r in inst["results"]] == \
            [("early", True, True), ("late", False, False)]
    # only the history says that, in b, late was recorded first and lost the record
    assert [h["kind"] for h in a["history"]] == ["literature", "record"]
    assert [h["kind"] for h in b["history"]] == ["literature", "record", "credit-change"]


@pytest.mark.I2
@pytest.mark.req("R-C-107")
def test_tie_break_lower_pr_number_then_smaller_submission_hash(sc):
    # reference 20; identical enclosures, so only the first result by priority can set the record
    _reference_family(sc, delta="0", instances=("n-0001", "n-0002"), recomputed=("20", "20"))
    same = "2026-11-05T00:00:00Z"
    high_pr = sc.solution("fam/n-0001", "high", "h")
    low_pr = sc.solution("fam/n-0001", "low", "l")
    sc.record(high_pr, ("10", "10.001"), run="gh-10-1", first_seen=same, pr=9)     # recorded first
    sc.record(low_pr, ("10", "10.001"), run="gh-11-1", first_seen=same, pr=4)
    a = sc.solution("fam/n-0002", "x1", "x1")
    b = sc.solution("fam/n-0002", "x2", "x2")
    small, big = sorted((a, b), key=lambda s: s.sha)
    sc.record(big, ("10", "10.001"), run="gh-12-1", first_seen=same, pr=None, basis="record-run")
    sc.record(small, ("10", "10.001"), run="gh-13-1", first_seen=same, pr=None, basis="record-run")
    out = sc.build()
    assert out.holder("fam/n-0001") == "low"
    assert not out.result(high_pr)["sets_record"]
    assert out.holder("fam/n-0002") == small.login and not out.result(big)["sets_record"]


@pytest.mark.req("R-C-143", "R-C-144", "R-C-145")
def test_records_held_is_the_last_record_setter_and_records_set_counts_distinct_instances(sc):
    # reference 100, delta 1, on two instances
    _reference_family(sc, delta="1", instances=("n-0001", "n-0002"), recomputed=("100", "100"))
    a1 = sc.solution("fam/n-0001", "ann", "a1")
    b1 = sc.solution("fam/n-0001", "ben", "b1")
    a2 = sc.solution("fam/n-0001", "ann", "a2", date="2026-11-03")
    sc.record(a1, ("98", "98"), run="gh-10-1", first_seen="2026-11-01T00:00:00Z", pr=1)    # 99 < 100: record
    sc.record(b1, ("97.5", "97.5"), run="gh-11-1", first_seen="2026-11-02T00:00:00Z", pr=2)  # 98.5 >= 98: none
    out = sc.build()
    assert out.holder("fam/n-0001") == "ann"                   # not ben, whose enclosure is lower
    assert out.result(b1)["in_effect"] and not out.result(b1)["sets_record"]
    assert out.person("ben") is None
    sc.record(a2, ("96", "96"), run="gh-12-1", first_seen="2026-11-03T00:00:00Z", pr=3)    # 97 < 97.5: record
    out = sc.build()
    assert out.result(a2)["sets_record"] and out.result(a2)["holds_record"]
    assert (out.person("ann")["records_held"], out.person("ann")["records_set"]) == (1, 1)  # own record improved
    other = sc.solution("fam/n-0002", "ann", "a3")
    sc.record(other, ("50", "50"), run="gh-13-1", first_seen="2026-11-04T00:00:00Z", pr=4)
    out = sc.build()
    assert (out.person("ann")["records_held"], out.person("ann")["records_set"]) == (2, 2)


@pytest.mark.req("R-C-146")
def test_no_stored_flag_is_read(sc):
    _reference_family(sc, delta="1", recomputed=("100", "100"))
    a = sc.solution(PID, "ann", "a")
    b = sc.solution(PID, "ben", "b")
    sc.record(a, ("98", "98"), run="gh-10-1", first_seen="2026-11-01T00:00:00Z", pr=1)
    flags = {"platform_record": True, "holds_record": True, "sets_record": True, "records_held": 9}
    sc.record(b, ("97.5", "97.5"), run="gh-11-1", first_seen="2026-11-02T00:00:00Z", pr=2, summary=flags)
    out = sc.build()
    assert out.holder(PID) == "ann"
    assert out.result(b)["holds_record"] is False and out.result(b)["claims"]["platform_record"] is False
    assert out.person("ben") is None


@pytest.mark.req("R-B-149")
def test_an_instance_min_improvement_override_is_used(sc):
    _reference_family(sc, delta="0.01", instances=("n-0001", "n-0002"), recomputed=("100", "100"))
    sc.set_instance("fam/n-0002", min_improvement="1")
    a = sc.solution("fam/n-0001", "ann", "a")
    b = sc.solution("fam/n-0002", "ben", "b")
    sc.record(a, ("99.5", "99.5"), run="gh-10-1")
    sc.record(b, ("99.5", "99.5"), run="gh-11-1")
    out = sc.build()
    assert out.result(a)["sets_record"] is True                # 99.51 < 100
    assert out.result(b)["sets_record"] is False               # 100.5 >= 100 under the override
    assert out.inst("fam/n-0002")["policy_id"] == o.policy_id(sc.main, "fam/n-0002") != \
        out.inst("fam/n-0001")["policy_id"]
    assert o.policy_preimage(sc.main, "fam/n-0002")["min_improvement"] == "1"


@pytest.mark.req("R-B-104")
def test_a_policy_change_rederives_claims_from_stored_scores_without_a_new_record(sc):
    _reference_family(sc, delta="0.01", recomputed=("100", "100"))
    a = sc.solution(PID, "ann", "a")
    sc.record(a, ("99.5", "99.5"), run="gh-10-1")
    before = sc.build()
    records_sha = before.lb["records_sha"]
    assert before.result(a)["sets_record"] is True
    sc.set_family("fam", comparison={"min_improvement": "1"})
    after = sc.build()
    assert after.lb["records_sha"] == records_sha               # no judge run, no new record file
    assert after.inst(PID)["spec_id"] == before.inst(PID)["spec_id"]
    assert after.inst(PID)["policy_id"] != before.inst(PID)["policy_id"]
    assert after.result(a)["in_effect"] and after.result(a)["score"] == before.result(a)["score"]
    assert after.result(a)["sets_record"] is False and after.inst(PID)["record"] is None


@pytest.mark.req("R-B-103")
def test_the_policy_id_carries_the_priority_rule_version(sc):
    _reference_family(sc)
    out = sc.build()
    pre = o.policy_preimage(sc.main, PID)
    assert pre["priority_rule"] == "opp-priority/1"
    assert out.inst(PID)["policy_id"] == o.sha256_id(o.canonical_json(pre))
    assert o.sha256_id(o.canonical_json({**pre, "priority_rule": "opp-priority/2"})) != out.inst(PID)["policy_id"]


@pytest.mark.req("R-C-110")
def test_a_stale_or_unverified_reference_sets_no_record(sc):
    sc.family("fam", min_improvement="0.01", instances=("n-0001", "n-0002", "n-0003"))
    sc.baseline("fam/n-0001", recomputed=("100", "100"), reference_spec=o.sha256_id(b"an earlier spec"))
    sc.baseline("fam/n-0002", recomputed=("100", "100"), backed=False)        # no reference record behind it
    sc.baseline("fam/n-0003", recomputed=("100", "100"))
    sols = {iid: sc.solution(f"fam/{iid}", "ann", iid) for iid in ("n-0001", "n-0002", "n-0003")}
    for n, sol in enumerate(sols.values()):
        sc.record(sol, ("50", "50"), run=f"gh-1{n}-1")
    out = sc.build()
    for iid, state in (("n-0001", "stale"), ("n-0002", "unverified")):
        inst, r = out.inst(f"fam/{iid}"), out.result(sols[iid])
        assert inst["baseline"]["reference_state"] == state
        assert inst["record"] is None and r["in_effect"] and not r["sets_record"]
        assert r["claims"]["literature"] == "none"
        first = inst["history"][0]
        assert first["kind"] == f"reference-{state}" and "reference pending re-verification" in first["reason"]
    assert out.inst("fam/n-0003")["baseline"]["reference_state"] == "current"
    assert out.holder("fam/n-0003") == "ann"


@pytest.mark.req("R-C-110")
def test_a_reference_is_unverified_unless_hash_source_and_record_all_agree(sc):
    """RULES 5.3/5.4.2 (fail closed): a configuration named but not recomputed yet, a copied hash that is not
    the configuration's, and a backing record downloaded from another source are all `unverified`; none
    of them seeds the frontier (D-015 applies only when the baseline names no configuration at all)."""
    sc.family("fam", min_improvement="0.01", instances=("n-0001", "n-0002", "n-0003", "n-0004"))
    sc.baseline("fam/n-0001", published="100.000", configured=True)
    sc.baseline("fam/n-0002", recomputed=("100", "100"), recomputed_config=o.sha256_id(b"another configuration"))
    sc.baseline("fam/n-0003", recomputed=("100", "100"), record_source="https://example.invalid/elsewhere.txt")
    sc.baseline("fam/n-0004", published="100.000")                  # no configuration at all: `none`
    sols = {}
    for n, iid in enumerate(("n-0001", "n-0002", "n-0003", "n-0004")):
        pid = f"fam/{iid}"
        sols[iid] = (sc.solution(pid, "ann", f"a{iid}"), sc.solution(pid, "ben", f"b{iid}"))
        sc.record(sols[iid][0], ("50", "50"), run=f"gh-1{n}-1", first_seen="2026-11-01T00:00:00Z")
        sc.record(sols[iid][1], ("40", "40"), run=f"gh-2{n}-1", first_seen="2026-11-02T00:00:00Z")
    out = sc.build()
    for iid in ("n-0001", "n-0002", "n-0003"):
        inst = out.inst(f"fam/{iid}")
        assert inst["baseline"]["reference_state"] == "unverified", iid
        assert inst["record"] is None and [h["kind"] for h in inst["history"]] == ["reference-unverified"], iid
        assert all(out.result(s)["in_effect"] and not out.result(s)["sets_record"] for s in sols[iid])
        assert all(out.result(s)["claims"]["literature"] == "none" for s in sols[iid])
    assert out.inst("fam/n-0001")["baseline"]["recomputed"] is None
    assert out.inst("fam/n-0001")["history"][0]["score"] is None
    none = out.inst("fam/n-0004")
    assert none["baseline"]["reference_state"] == "none"
    assert out.holder("fam/n-0004") == "ben"                        # ann seeds, ben improves on her
    assert [(h["kind"], h["login"]) for h in none["history"]] == [("record", "ben")]
    assert out.person("ann") is None and out.person("ben")["records_held"] == 1


@pytest.mark.req("R-C-110")
def test_a_verifier_bump_makes_the_reference_stale(sc):
    _reference_family(sc, delta="0.01", recomputed=("100", "100"))
    a = sc.solution(PID, "ann", "a")
    sc.record(a, ("50", "50"), run="gh-10-1")
    assert sc.build().holder(PID) == "ann"
    v1 = sc.spec(PID)
    sc.bump("fam", "v2")
    sc.record(a, ("50", "50"), run="gh-20-1", kind="reverify")
    out = sc.build()
    inst = out.inst(PID)
    assert inst["spec_id"] != v1 and inst["baseline"]["reference_state"] == "stale"
    assert out.result(a)["in_effect"] and inst["record"] is None
    assert json.loads(out.raw["leaderboard.json"])["people"] == []
