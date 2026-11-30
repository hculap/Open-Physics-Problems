"""Claims on a result through build(): literature, discrepancy, below-literature after a baseline
correction, bounds, resolved, the formal track's first-wins rule and review gate, derived_from
(RULES 1.2, 5.3, 5.5, 5.7; PRD "What a result certifies")."""
from __future__ import annotations

import pytest

PID = "fam/n-0001"
OVERLAPPING = ("99.9999", "100.0001")      # overlaps the published interval [99.9995, 100.0005]


def _literature_family(sc, *, recomputed=OVERLAPPING, note=None, published="100.000"):
    sc.family("fam", min_improvement="0.01")
    sc.baseline(PID, published=published, recomputed=recomputed, discrepancy_note=note)


@pytest.mark.req("R-A-92", "R-C-81", "R-A-95")
def test_literature_claim_is_pending_until_a_decision_and_combines_with_the_other_claims(sc):
    _literature_family(sc)
    a = sc.solution(PID, "ann", "a")
    sc.record(a, ("90", "90.001"), run="gh-10-1")
    out = sc.build()
    claims = out.result(a)["claims"]
    # valid, holds the platform record and awaits its literature check, all at once
    assert claims == {"valid": True, "platform_record": True, "literature": "eligible-pending-review",
                      "formalized": "none", "resolved": False}
    sc.decision(PID, a.sha, "literature-confirmed", reason="Source checked; scoped novelty claim (index test).")
    out = sc.build()
    assert out.result(a)["claims"]["literature"] == "confirmed"
    assert out.inst(PID)["record"]["claims"]["literature"] == "confirmed"


@pytest.mark.req("R-A-165", "R-B-176")
def test_a_discrepancy_without_a_note_blocks_literature_claims(sc):
    _literature_family(sc, recomputed=("100.010", "100.010"))         # does not overlap [99.9995, 100.0005]
    a = sc.solution(PID, "ann", "a")
    sc.record(a, ("90", "90.001"), run="gh-10-1")
    sc.decision(PID, a.sha, "literature-confirmed", reason="A decision cannot override the discrepancy.")
    out = sc.build()
    assert out.inst(PID)["baseline"]["discrepancy_note"] is None
    assert out.result(a)["claims"]["literature"] == "blocked-discrepancy"
    assert out.result(a)["claims"]["platform_record"] is True
    sc.baseline(PID, published="100.000", recomputed=("100.010", "100.010"),
                discrepancy_note="The rounded coordinates recompute higher than the printed value (index test).")
    out = sc.build()
    assert out.result(a)["claims"]["literature"] == "confirmed"


@pytest.mark.req("R-D-261", "R-D-262")
def test_a_confirmed_claim_becomes_below_literature_after_a_baseline_correction(sc):
    _literature_family(sc)
    a = sc.solution(PID, "ann", "a")
    sc.record(a, ("99.5", "99.5"), run="gh-10-1")
    sc.decision(PID, a.sha, "literature-confirmed", reason="Source checked (index test).")
    before = sc.build()
    assert before.result(a)["claims"]["literature"] == "confirmed"
    # the baseline is corrected: the source actually printed a better value than the result
    sc.baseline(PID, published="99.000", recomputed=OVERLAPPING,
                discrepancy_note="Corrected published value (index test).")
    after = sc.build()
    assert after.lb["records_sha"] == before.lb["records_sha"]         # re-derived from stored scores only
    assert after.inst(PID)["policy_id"] != before.inst(PID)["policy_id"]
    r = after.result(a)
    assert r["claims"]["literature"] == "below-literature"
    assert r["score"] == before.result(a)["score"] and r["claims"]["platform_record"] is True


@pytest.mark.req("R-A-99")
def test_a_record_on_a_bounded_problem_improves_the_bound_and_never_settles_it_without_a_decision(sc):
    bound = {"kind": "lower", "value": "24", "source": "synthetic index test bound"}
    sc.family("fam", min_improvement="0", bound=bound)
    sc.baseline(PID, recomputed=("31", "31"))
    a = sc.solution(PID, "ann", "a")
    sc.record(a, ("30", "30"), run="gh-10-1")
    out = sc.build()
    claims = out.result(a)["claims"]
    assert claims["platform_record"] is True and claims["resolved"] is False
    assert out.person("ann")["open_resolved"] == 0 and out.events("resolved") == []
    sc.decision(PID, a.sha, "resolved", reason="The construction meets the proven bound (index test).")
    out = sc.build()
    assert out.result(a)["claims"]["resolved"] is True and out.person("ann")["open_resolved"] == 1
    assert [e["login"] for e in out.events("resolved")] == ["ann"]


@pytest.mark.req("R-A-94", "R-C-134")
def test_open_object_resolved_needs_a_domain_reviewers_decision(sc):
    sc.family("obj", kind="object", objective="satisfy", instances=("n-0001",))
    pid = "obj/n-0001"
    first, second = sc.solution(pid, "ann", "a"), sc.solution(pid, "ben", "b")
    sc.record(second, None, run="gh-10-1", first_seen="2026-11-02T00:00:00Z", pr=2)
    sc.record(first, None, run="gh-11-1", first_seen="2026-11-01T00:00:00Z", pr=1)
    out = sc.build()
    assert out.holder(pid) == "ann"                            # first correct construction (RULES 5.7)
    assert out.result(first)["claims"]["resolved"] is False and out.person("ann") is None
    sc.decision(pid, None, "resolved", reason="The construction settles the open claim (index test).")
    out = sc.build()
    assert out.result(first)["claims"]["resolved"] is True and out.result(second)["claims"]["resolved"] is False
    assert out.person("ann")["open_resolved"] == 1 and out.person("ben") is None
    assert out.result(first)["claims"]["platform_record"] is False


@pytest.mark.req("R-B-51", "R-A-93", "R-A-188", "R-C-85", "R-C-133", "R-E-157")
def test_formal_first_proof_wins_and_credit_starts_only_once_the_statement_is_reviewed(sc):
    sc.family("lean", track="formal", kind="formalize", objective="satisfy", review="provisional")
    pid = "lean/v1"
    late, early = sc.solution(pid, "late", "l"), sc.solution(pid, "early", "e")
    sc.record(late, None, run="gh-10-1", first_seen="2026-11-05T00:00:00Z", pr=3)   # recorded first
    sc.record(early, None, run="gh-11-1", first_seen="2026-11-04T00:00:00Z", pr=4)
    out = sc.build()
    assert out.holder(pid) == "early"
    for sol in (late, early):
        claims = out.result(sol)["claims"]
        assert claims["valid"] is True and claims["formalized"] == "valid-provisional-statement"
        assert claims["resolved"] is False and claims["platform_record"] is False
    assert out.lb["people"] == [] and out.events("formalized") == []          # no credit while provisional
    sc.set_family("lean", statement={"version": 1, "review": "reviewed"})
    out = sc.build()
    assert out.result(early)["claims"]["formalized"] == "formalized" and out.result(early)["holds_record"]
    assert not out.result(late)["holds_record"]
    assert out.person("early")["formalized"] == 1 and out.person("late") is None
    assert [e["login"] for e in out.events("formalized")] == ["early"]
    assert [(a["agent"], a["formalized"]) for a in out.lb["agents"]] == [("index-agent", 1)]


@pytest.mark.req("R-B-246")
def test_proofs_of_an_earlier_statement_version_do_not_count_for_the_new_one(sc):
    sc.family("lean", track="formal", kind="formalize", objective="satisfy", review="reviewed")
    old = sc.solution("lean/v1", "ann", "a")
    sc.record(old, None, run="gh-10-1")
    assert sc.build().holder("lean/v1") == "ann"
    sc.bump("lean", "v2")
    sc.set_family("lean", statement={"version": 2, "review": "reviewed"})
    out = sc.build()
    assert [i["id"] for i in out.lb["instances"]] == ["lean/v2"]
    assert out.inst("lean/v2")["results"] == [] and out.inst("lean/v2")["record"] is None
    assert out.lb["people"] == []
    new = sc.solution("lean/v2", "ben", "b")
    sc.record(new, None, run="gh-20-1")
    out = sc.build()
    assert [r["login"] for r in out.inst("lean/v2")["results"]] == ["ben"] and out.holder("lean/v2") == "ben"


@pytest.mark.req("R-E-183", "R-E-203")
def test_derived_from_and_human_role_are_shown(sc):
    sc.family("fam", min_improvement="0.01")
    a = sc.solution(PID, "ann", "a", human_role="none")
    b = sc.solution(PID, "ben", "b", human_role="co-author", derived_from=f"{PID}/{a.sha.split(':')[1]}")
    c = sc.solution(PID, "cat", "c", human_role="guided")
    sc.decision(PID, c.sha, "derivative", reason="Built on the published configuration (index test).",
                derived_from="literature:fam/n-0001")
    for n, s in enumerate((a, b, c)):
        sc.record(s, ("10", "10.1"), run=f"gh-1{n}-1")
    out = sc.build()
    ra, rb, rc = out.result(a), out.result(b), out.result(c)
    assert (ra["derived_from"], ra["meta"]) == (None, {"agent": "index-agent", "model": "index-model",
                                                       "human_role": "none"})
    assert ra["in_effect"] is True                             # human_role none is accepted like any other
    assert (rb["derived_from"], rb["meta"]["human_role"]) == (f"{PID}/{a.sha.split(':')[1]}", "co-author")
    assert (rc["derived_from"], rc["meta"]["human_role"]) == ("literature:fam/n-0001", "guided")


@pytest.mark.req("R-C-82")
def test_no_decision_sets_the_platform_record(sc):
    sc.family("fam", min_improvement="1")
    sc.baseline(PID, recomputed=("100", "100"))
    a, b = sc.solution(PID, "ann", "a"), sc.solution(PID, "ben", "b")
    sc.record(a, ("90", "90"), run="gh-10-1", first_seen="2026-11-01T00:00:00Z")
    sc.record(b, ("89.5", "89.5"), run="gh-11-1", first_seen="2026-11-02T00:00:00Z")
    for kind in ("literature-confirmed", "shared-credit", "correction", "derivative"):
        sc.decision(PID, b.sha, kind, reason=f"{kind} for ben (index test).", shared_with=["ann"])
    out = sc.build()
    assert out.holder(PID) == "ann"
    assert out.result(b)["claims"]["platform_record"] is False and not out.result(b)["sets_record"]
