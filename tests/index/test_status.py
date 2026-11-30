"""Result status through build(): in effect, audits, revocation, awaiting record, re-verification,
duplicate content, unparseable records and the index's inputs (RULES 2.1, 3.2, 3.3, 4; brief check I3)."""
from __future__ import annotations

import json

import pytest

import oppcore as o

PID = "fam/n-0001"


def _family(sc, **kw):
    sc.family("fam", min_improvement="0.01", **kw)


@pytest.mark.req("R-B-122", "R-B-123", "R-B-127")
def test_in_effect_needs_an_accepted_record_or_reverify_and_a_contradicting_audit_only_flags(sc):
    _family(sc)
    s = {k: sc.solution(PID, k, k) for k in ("rec", "rev", "audonly", "contra", "split", "rej", "failed")}
    sc.record(s["rec"], ("10", "10.1"), run="gh-10-1")
    sc.record(s["rev"], ("11", "11.1"), run="gh-11-1", kind="reverify")
    sc.record(s["audonly"], ("9", "9.1"), run="gh-12-1", kind="audit")          # an accepted audit alone
    sc.record(s["contra"], ("12", "12.1"), run="gh-13-1")
    sc.record(s["contra"], run="gh-30-1", kind="audit", outcome="rejected")     # decisive and contradicting
    sc.record(s["split"], ("13", "13.1"), run="gh-14-1")
    sc.record(s["split"], ("14", "14.1"), run="gh-31-1", kind="audit")          # accepted, enclosures disjoint
    sc.record(s["rej"], run="gh-15-1", outcome="rejected")
    sc.record(s["failed"], run="gh-16-1", outcome="error")
    sc.record(s["failed"], run="gh-17-1", outcome="inconclusive")
    out = sc.build()
    r = {k: out.result(v) for k, v in s.items()}
    assert r["rec"]["status"] == "in-effect" and r["rec"]["claims"]["valid"] is True
    assert r["rev"]["status"] == "in-effect"
    assert r["audonly"]["in_effect"] is False and r["audonly"]["claims"]["valid"] is False
    assert r["audonly"]["status"] == "awaiting-record"
    for k in ("contra", "split"):
        assert r[k]["in_effect"] is True and r[k]["audit_flag"] == "contradicted"
        assert r[k]["score"] == {"lo": {"contra": "12", "split": "13"}[k], "hi": {"contra": "12.1", "split": "13.1"}[k]}
    assert (r["rej"]["status"], r["rej"]["in_effect"], r["rej"]["score"]) == ("rejected", False, None)
    assert r["failed"]["status"] == "record-failed" and r["failed"]["in_effect"] is False
    assert {e["outcome"] for e in r["failed"]["evaluations"]} == {"error", "inconclusive"}


@pytest.mark.W8
@pytest.mark.req("R-B-123")
def test_an_audit_ending_in_error_or_inconclusive_keeps_the_acceptance_and_is_shown(sc):
    _family(sc)
    a, b = sc.solution(PID, "ann", "a"), sc.solution(PID, "ben", "b")
    sc.record(a, ("10", "10.1"), run="gh-10-1")
    sc.record(a, run="gh-20-1", kind="audit", outcome="error")
    sc.record(b, ("20", "20.1"), run="gh-11-1")
    sc.record(b, run="gh-20-1", kind="audit", outcome="inconclusive")
    out = sc.build()
    ra, rb = out.result(a), out.result(b)
    assert (ra["in_effect"], ra["audit_flag"], ra["score"]) == (True, "audit-error", {"lo": "10", "hi": "10.1"})
    assert (rb["in_effect"], rb["audit_flag"]) == (True, "audit-inconclusive")
    assert [(e["kind"], e["outcome"]) for e in ra["evaluations"]] == [("record", "accepted"), ("audit", "error")]


@pytest.mark.req("R-B-124", "R-B-231", "R-C-151", "R-D-256")
def test_a_revocation_decision_revokes_and_a_reinstatement_restores(sc):
    sc.family("fam", min_improvement="1")
    sc.baseline(PID, recomputed=("100", "100"))
    a, b = sc.solution(PID, "ann", "a"), sc.solution(PID, "ben", "b")
    sc.record(a, ("90", "90"), run="gh-10-1", first_seen="2026-11-01T00:00:00Z", pr=1)
    sc.record(b, ("95", "95"), run="gh-11-1", first_seen="2026-11-02T00:00:00Z", pr=2)
    assert sc.build().holder(PID) == "ann"
    path = sc.decision(PID, a.sha, "revocation", reason="The verifier accepted an invalid object (index test).")
    out = sc.build()
    inst, ra = out.inst(PID), out.result(a)
    assert (ra["status"], ra["in_effect"], ra["claims"]["valid"], ra["holds_record"]) == ("revoked", False, False, False)
    assert inst["record"]["login"] == "ben" and out.person("ann") is None   # counts for nothing
    revoked = [h for h in inst["history"] if h["kind"] == "revoked"]
    assert [(h["login"], h["decision"]) for h in revoked] == [("ann", path)]
    assert revoked[0]["reason"].startswith("The verifier accepted") and revoked[0]["score"] == {"lo": "90", "hi": "90"}
    moved = [h for h in inst["history"] if h["kind"] == "credit-change"]
    assert [(h["login"], h["decision"]) for h in moved] == [("ben", path)]
    assert [e["login"] for e in out.events("revoked")] == ["ann"]
    sc.decision(PID, a.sha, "reinstatement", reason="The bug report was wrong (index test).", date="2026-11-25")
    out = sc.build()
    assert out.result(a)["status"] == "in-effect" and out.holder(PID) == "ann"
    assert [h["kind"] for h in out.inst(PID)["history"] if h["decision"]] == ["revoked", "reinstated"]


@pytest.mark.req("R-C-141", "R-E-131", "R-E-132")
def test_merged_files_without_records_are_awaiting_record_and_rank_nothing(sc):
    _family(sc)
    a, b = sc.solution(PID, "ann", "a"), sc.solution(PID, "ben", "b")
    for out in (sc.build(records=False), sc.build()):
        inst = out.inst(PID)
        assert [x["path"] for x in inst["awaiting_record"]] == sorted([a.path, b.path])
        assert {r["status"] for r in inst["results"]} == {"awaiting-record"}
        assert inst["record"] is None and out.lb["people"] == [] and out.lb["agents"] == []
        assert all(r["first_seen"] is None and r["evaluations"] == [] for r in inst["results"])
    assert sc.build(records=False).lb["records_sha"] is None


@pytest.mark.I3
@pytest.mark.req("R-E-38")
def test_a_verifier_bump_leaves_results_pending_reverification_until_reverified(sc):
    _family(sc)
    a, b = sc.solution(PID, "ann", "a"), sc.solution(PID, "ben", "b")
    sc.record(a, ("10", "10.1"), run="gh-10-1", first_seen="2026-11-01T00:00:00Z", pr=1)
    sc.record(b, ("5", "5.1"), run="gh-11-1", first_seen="2026-11-02T00:00:00Z", pr=2)
    v1_out = sc.build()
    v1 = v1_out.inst(PID)["spec_id"]
    assert v1_out.holder(PID) == "ben"
    sc.bump("fam", "v2")
    out = sc.build()
    inst = out.inst(PID)
    assert inst["spec_id"] != v1
    assert [x["login"] for x in inst["pending_reverification"]] == ["ann", "ben"]
    assert inst["record"] is None and out.lb["people"] == []
    rb = out.result(b)
    assert (rb["status"], rb["in_effect"], rb["score"]) == ("pending-reverification", False, None)
    assert [(e["spec_id"], e["current_spec"], e["score"]) for e in rb["evaluations"]] == \
        [(v1, False, {"lo": "5", "hi": "5.1"})]                         # the earlier score, shown as historical
    sc.record(a, ("10", "10.1"), run="gh-40-1", kind="reverify")
    sc.record(b, ("5", "5.1"), run="gh-40-1", kind="reverify")
    out = sc.build()
    inst = out.inst(PID)
    assert inst["pending_reverification"] == [] and inst["record"]["login"] == "ben"
    rb = out.result(b)
    assert rb["first_seen"] == "2026-11-02T00:00:00Z"                  # from the earliest record file
    assert {(e["spec_id"], e["kind"], e["current_spec"]) for e in rb["evaluations"]} == \
        {(v1, "record", False), (inst["spec_id"], "reverify", True)}


@pytest.mark.W8
def test_an_audit_failing_before_the_deciding_run_flags_nothing(sc):
    """reconcile: audit-error / audit-inconclusive come only from audits after the deciding run."""
    _family(sc)
    a, b = sc.solution(PID, "ann", "a"), sc.solution(PID, "ben", "b")
    sc.record(a, run="gh-5-1", kind="audit", outcome="error")
    sc.record(a, ("10", "10.1"), run="gh-10-1")
    sc.record(b, run="gh-6-1", kind="audit", outcome="inconclusive")
    sc.record(b, ("20", "20.1"), run="gh-11-1")
    sc.record(b, run="gh-30-1", kind="audit", outcome="inconclusive")
    out = sc.build()
    assert (out.result(a)["in_effect"], out.result(a)["audit_flag"]) == (True, None)
    assert out.result(b)["audit_flag"] == "audit-inconclusive"


@pytest.mark.req("R-B-124")
def test_decision_scoping_the_latest_applicable_revocation_or_reinstatement_decides(sc):
    """RULES 3.3: for a result (path, sha256), the entries with `path` null or equal to its path apply,
    and the latest applicable revocation/reinstatement in list order decides."""
    sc.family("fam", min_improvement="0")
    a = sc.solution(PID, "ann", "a")
    copy = sc.copy(a, "cat")
    sc.record(a, ("90", "90"), run="gh-10-1", first_seen="2026-11-01T00:00:00Z", pr=1)
    sc.record(copy, ("90", "90"), run="gh-10-1", first_seen="2026-11-03T00:00:00Z", pr=3)

    def statuses():
        out = sc.build()
        return out.result(a)["status"], out.result(copy)["status"]

    sc.decision(PID, a.sha, "revocation", reason="Both copies are invalid (index test).", path=None)
    assert statuses() == ("revoked", "revoked")
    sc.decision(PID, a.sha, "reinstatement", reason="The original is fine (index test).", path=a.path)
    assert statuses() == ("in-effect", "revoked")
    sc.decision(PID, a.sha, "revocation", reason="The copy only, again (index test).", path=copy.path)
    assert statuses() == ("in-effect", "revoked")
    sc.decision(PID, a.sha, "reinstatement", reason="Everything is fine (index test).", path=None)
    assert statuses() == ("in-effect", "in-effect")
    sc.decision(PID, a.sha, "revocation", reason="The original after all (index test).", path=a.path)
    out = sc.build()
    assert (out.result(a)["status"], out.result(copy)["status"]) == ("revoked", "in-effect")
    # D-033 (RT-03): the copy stays in effect but never sets or holds the record once the original is
    # revoked by path, and its author is credited with nothing
    rc = out.result(copy)
    assert rc["duplicate_of"] == a.path and not rc["sets_record"] and not rc["holds_record"]
    assert rc["claims"]["platform_record"] is False and out.inst(PID)["record"] is None
    assert out.person("cat") is None and not [h for h in out.inst(PID)["history"] if h["kind"] == "record"]
    revs = [(h["kind"], h["login"]) for h in out.inst(PID)["history"] if h["kind"] in ("revoked", "reinstated")]
    assert revs == [("revoked", "ann"), ("revoked", "cat"), ("reinstated", "ann"), ("revoked", "cat"),
                    ("reinstated", "ann"), ("reinstated", "cat"), ("revoked", "ann")]


def test_duplicate_content_is_a_second_result_that_cannot_set_a_record(sc):
    sc.family("fam", min_improvement="0")
    sc.baseline(PID, recomputed=("100", "100"))
    a = sc.solution(PID, "ann", "a")
    copy = sc.copy(a, "cat")
    assert copy.sha == a.sha and copy.path != a.path
    sc.record(a, ("90", "90"), run="gh-10-1", first_seen="2026-11-01T00:00:00Z", pr=1)
    sc.record(copy, ("90", "90"), run="gh-10-1", first_seen="2026-11-03T00:00:00Z", pr=3)
    out = sc.build()
    ra, rc = out.result(a), out.result(copy)
    assert (ra["duplicate_of"], rc["duplicate_of"]) == (None, a.path)
    assert ra["holds_record"] and rc["in_effect"] and not rc["sets_record"]
    # a decision scoped to one path applies to that path only (RULES 3.3)
    sc.decision(PID, a.sha, "revocation", reason="A copy of another file (index test).", path=copy.path)
    out = sc.build()
    assert out.result(copy)["status"] == "revoked" and out.result(a)["status"] == "in-effect"


def test_an_unparseable_record_is_reported_on_its_result_and_the_build_goes_on(sc):
    _family(sc)
    a = sc.solution(PID, "ann", "a")
    sc.record(a, ("10", "10.1"), run="gh-10-1")
    spec = sc.spec(PID)
    broken = o.record_path(PID, a.sha, spec, "gh-11-1", a.path)
    sc.write(sc.records, broken, b'{"contract": "opp-record/1", "run": {"kind": "audit"}')      # truncated
    misplaced = sc.record(a, ("10", "10.1"), run="gh-12-1", kind="audit")
    doc = json.loads((sc.records / misplaced).read_bytes())
    doc["run"]["run_id"] = "gh-99-1"                       # its content now belongs at another path
    (sc.records / misplaced).write_text(json.dumps(doc))
    inverted = sc.record(a, ("10", "10.1"), run="gh-13-1", kind="audit")
    doc = json.loads((sc.records / inverted).read_bytes())
    doc["result"]["score"] = {"lo": "11", "hi": "10"}      # lo > hi
    (sc.records / inverted).write_text(json.dumps(doc))
    out = sc.build()
    r = out.result(a)
    assert r["in_effect"] is True and r["score"] == {"lo": "10", "hi": "10.1"}
    bad = [e for e in r["evaluations"] if e["code"] == "unparseable-record"]
    assert [(e["run_id"], e["outcome"], e["kind"], e["score"]) for e in bad] == \
        [("gh-11-1", "error", "audit", None), ("gh-12-1", "error", "audit", None), ("gh-13-1", "error", "audit", None)]
    assert all(e["current_spec"] for e in bad)
    assert r["audit_flag"] is None                        # an unusable file never changes the state


@pytest.mark.req("R-B-208", "R-B-234")
def test_scores_come_only_from_records_never_from_receipts_or_claimed_score(sc):
    _family(sc)
    a = sc.solution(PID, "ann", "a", claimed_score="0.000001")
    receipt = {"contract": "opp-receipt/1", "diagnostic": True, "problem": PID, "submission_sha256": a.sha,
               "outcome": "accepted", "score": {"lo": "0.000001", "hi": "0.000001"}}
    sc.write(sc.main, "receipts/ann.json", json.dumps(receipt))
    sc.write(sc.records, "receipts/ann.json", json.dumps(receipt))
    out = sc.build()
    assert out.result(a)["status"] == "awaiting-record" and out.result(a)["score"] is None
    sc.record(a, ("10", "10.1"), run="gh-10-1")
    out = sc.build()
    assert out.result(a)["score"] == {"lo": "10", "hi": "10.1"}
    assert "0.000001" not in out.raw["leaderboard.json"].decode()


def test_records_for_files_not_on_main_count_for_nothing(sc):
    _family(sc)
    a = sc.solution(PID, "ann", "a")
    ghost = sc.solution(PID, "gus", "g")
    sc.record(a, ("10", "10.1"), run="gh-10-1")
    sc.record(ghost, ("1", "1.1"), run="gh-11-1")
    (sc.main / ghost.path).unlink()                         # never merged
    fake = sc.record(a, ("0.5", "0.6"), run="gh-12-1")
    doc = json.loads((sc.records / fake).read_bytes())
    doc["submission"]["sha256"] = o.sha256_id(b"other bytes")   # same path, another hash
    rel = o.record_path(PID, doc["submission"]["sha256"], doc["spec"]["spec_id"], "gh-12-1", a.path)
    (sc.records / fake).unlink()
    sc.write(sc.records, rel, json.dumps(doc))
    out = sc.build()
    assert [r["login"] for r in out.inst(PID)["results"]] == ["ann"]
    assert out.result(a)["score"] == {"lo": "10", "hi": "10.1"}
    assert [e["run_id"] for e in out.result(a)["evaluations"]] == ["gh-10-1"]
