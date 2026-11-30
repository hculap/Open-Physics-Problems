"""Original discovery and later improvement are counted separately (DECISIONS D-031 as amended by
D-039 (a) and D-047, CONF-09).

Each person row carries `originals` and `improvements`. A result is an original only when its
`derived_from` is none, after any `derivative` decision; every declared derivation is an
improvement: a merged result, `literature:<family>/<instance>`, or a hash with no file on main.
Only in-effect results on ranked instances count, and a byte copy (RULES 2.1) is neither (D-033).
On a minimize or maximize instance only a result that set a record counts (D-047).
All numbers are synthetic pipeline values (tests/index/scenario.py).
"""
from __future__ import annotations

import build_index
import oppcore as o
import pytest
from scenario import Sol

PID = "fam/n-0001"


def _rec(sc, sol, run, score=("50", "50"), first_seen="2026-11-01T00:00:00Z", pr=1):
    sc.record(sol, score, run=run, first_seen=first_seen, pr=pr)
    return sol


def _ref(sol) -> str:
    return f"{sol.pid}/{o.bare_hex(sol.sha)}"


def _origin(out, login: str) -> tuple[int, int] | None:
    p = out.person(login)
    return None if p is None else (p["originals"], p["improvements"])


@pytest.mark.req("R-C-148", "R-D-265")
def test_every_declared_derivation_is_an_improvement_and_only_none_is_original(sc):
    sc.family("fam", min_improvement="1", instances=("n-0001", "n-0002"))
    for pid in ("fam/n-0001", "fam/n-0002"):
        sc.baseline(pid, recomputed=("100", "100"))
    ann = _rec(sc, sc.solution(PID, "ann", "a"), "gh-10-1", ("90", "90"))
    ben = _rec(sc, sc.solution(PID, "ben", "b", derived_from=None), "gh-11-1", ("80", "80"),
               "2026-11-02T00:00:00Z", 2)
    # ben builds on ann's merged file; cat names the published configuration; dan names a hash
    # that is on no file of main; eve builds on ann's result from the other instance. All four
    # declared a derivation, so all four are improvements (D-039 a)
    ben = _rec(sc, sc.solution(PID, "ben", "b2", derived_from=_ref(ann), date="2026-11-03"), "gh-12-1",
               ("70", "70"), "2026-11-03T00:00:00Z", 3)
    cat = _rec(sc, sc.solution(PID, "cat", "c", derived_from=f"literature:{PID}"), "gh-13-1", ("60", "60"),
               "2026-11-04T00:00:00Z", 4)
    dan = _rec(sc, sc.solution(PID, "dan", "d", derived_from=f"{PID}/{'e' * 64}"), "gh-14-1", ("55", "55"),
               "2026-11-05T00:00:00Z", 5)
    eve = _rec(sc, sc.solution("fam/n-0002", "eve", "e", derived_from=_ref(ann)), "gh-15-1", ("40", "40"),
               "2026-11-06T00:00:00Z", 6)
    out = sc.build()
    assert out.result(ben)["derived_from"] == _ref(ann) and out.result(eve)["derived_from"] == _ref(ann)
    assert _origin(out, "ann") == (1, 0)
    assert _origin(out, "ben") == (1, 1)          # one original file and one improvement on ann's
    assert out.result(cat)["derived_from"] == f"literature:{PID}"
    assert _origin(out, "cat") == (0, 1)          # building on the published configuration (D-039 a)
    assert out.result(dan)["derived_from"] == f"{PID}/{'e' * 64}"
    assert _origin(out, "dan") == (0, 1)          # a hash no file on main carries: still a declared derivation
    assert _origin(out, "eve") == (0, 1)          # a merged result on another instance counts
    for p in out.lb["people"]:
        assert isinstance(p["originals"], int) and isinstance(p["improvements"], int)
    assert o.validate(out.lb, "leaderboard") == []


@pytest.mark.req("R-C-148", "R-D-265")
def test_only_in_effect_results_count_and_a_copy_is_neither(sc):
    sc.family("fam", min_improvement="1")
    sc.baseline(PID, recomputed=("100", "100"))
    ann = _rec(sc, sc.solution(PID, "ann", "a"), "gh-10-1", ("90", "90"))
    waiting = sc.solution(PID, "wes", "w", derived_from=_ref(ann))            # merged, no record yet
    rejected = sc.solution(PID, "rex", "r", derived_from=_ref(ann))
    sc.record(rejected, None, run="gh-11-1", outcome="rejected")
    revoked = _rec(sc, sc.solution(PID, "rob", "o", derived_from=_ref(ann)), "gh-12-1", ("80", "80"),
                   "2026-11-02T00:00:00Z", 2)
    sc.decision(PID, revoked.sha, "revocation", reason="Invalid object (index test).")
    copy = _rec(sc, sc.copy(ann, "hal"), "gh-13-1", ("90", "90"), "2026-11-03T00:00:00Z", 3)
    out = sc.build()
    assert out.result(waiting)["status"] == "awaiting-record" and out.result(rejected)["status"] == "rejected"
    assert out.result(revoked)["status"] == "revoked"
    assert out.result(copy)["in_effect"] and out.result(copy)["duplicate_of"] == ann.path
    assert _origin(out, "ann") == (1, 0)
    for login in ("wes", "rex", "rob", "hal"):
        assert out.person(login) is None, login


@pytest.mark.req("R-C-148", "R-D-265")
def test_a_derivative_decision_turns_an_original_into_an_improvement(sc):
    sc.family("fam", min_improvement="1")
    sc.baseline(PID, recomputed=("100", "100"))
    ann = _rec(sc, sc.solution(PID, "ann", "a"), "gh-10-1", ("90", "90"))
    ben = _rec(sc, sc.solution(PID, "ben", "b"), "gh-11-1", ("80", "80"), "2026-11-02T00:00:00Z", 2)
    assert _origin(sc.build(), "ben") == (1, 0)
    sc.decision(PID, ben.sha, "derivative", reason="It builds on ann's merged file (index test).",
                derived_from=_ref(ann))
    out = sc.build()
    assert out.result(ben)["derived_from"] == _ref(ann)
    assert _origin(out, "ben") == (0, 1)


@pytest.mark.req("R-C-148", "R-D-265")
def test_formal_results_are_split_the_same_way(sc):
    sc.family("lean", track="formal", kind="formalize", objective="satisfy", review="reviewed")
    first = sc.solution("lean/v1", "leo", "l")
    sc.record(first, None, run="gh-10-1", first_seen="2026-11-01T00:00:00Z", pr=1)
    later = sc.solution("lean/v1", "mia", "m", derived_from=_ref(first))
    sc.record(later, None, run="gh-11-1", first_seen="2026-11-02T00:00:00Z", pr=2)
    out = sc.build()
    assert (_origin(out, "leo"), _origin(out, "mia")) == ((1, 0), (0, 1))
    assert out.person("leo")["formalized"] == 1 and out.person("mia")["formalized"] == 0


@pytest.mark.req("R-C-148")
def test_warmups_and_selftests_count_for_neither_unless_the_test_switch_is_given(sc):
    sc.family("fam", min_improvement="1", instances=("n-0001", "n-0002"))
    sc.set_instance("fam/n-0002", kind="warmup")
    sc.family("selftest", selftest=True, state="draft", min_improvement="1")
    # both instances have a current reference, so every result below sets a record and only the
    # warm-up kind or the self-test flag keeps it out of the counts (D-047: on a record instance a
    # result that set no record counts in no ranking anyway)
    sc.baseline("fam/n-0002", recomputed=("100", "100"))
    sc.baseline("selftest/n-0001", recomputed=("100", "100"))
    wu = _rec(sc, sc.solution("fam/n-0002", "wu", "w"), "gh-10-1")
    st = _rec(sc, sc.solution("selftest/n-0001", "sam", "s"), "gh-11-1")
    sid = _rec(sc, sc.solution("selftest/n-0001", "sid", "t", derived_from=_ref(st)), "gh-12-1", ("40", "40"),
               "2026-11-02T00:00:00Z", 2)
    off = sc.build()
    assert off.person("wu") is None and off.person("sam") is None and off.person("sid") is None
    on = sc.build(include_selftest=True)
    assert all(on.result(s)["sets_record"] for s in (wu, st, sid))
    assert on.person("wu") is None                                   # a warm-up is counted in no ranking
    assert (_origin(on, "sam"), _origin(on, "sid")) == ((1, 0), (0, 1))


@pytest.mark.req("R-C-148")
def test_only_a_result_without_derived_from_is_an_original():
    r = build_index.Res(PID, "problems/fam/solutions/n-0001/ann/2026-11-01-aaaaaaa.json", "sha256:" + "a" * 64,
                        "ann", {}, None)
    for none in (None, ""):
        r.derived_from = none
        assert build_index.declares_derivation(r) is False, none
    for declared in (f"{PID}/{'b' * 64}", f"literature:{PID}", f"{PID}/{'e' * 64}", f"fam/n-0002/{'a' * 64}"):
        r.derived_from = declared
        assert build_index.declares_derivation(r) is True, declared


@pytest.mark.req("R-C-148", "R-D-265")
def test_a_literature_derivation_is_an_improvement_also_on_a_fresh_instance(sc):
    """D-039 (a): the first result of an instance that starts from the published configuration
    builds on that configuration, so it is an improvement, not an original discovery."""
    sc.family("fam", min_improvement="1")
    sc.baseline(PID, recomputed=("100", "100"))
    lit = _rec(sc, sc.solution(PID, "lia", "l", derived_from=f"literature:{PID}"), "gh-10-1", ("90", "90"))
    out = sc.build()
    assert out.result(lit)["sets_record"] is True and out.result(lit)["derived_from"] == f"literature:{PID}"
    assert _origin(out, "lia") == (0, 1)


@pytest.mark.req("R-C-148", "R-D-265")
def test_a_dangling_hash_is_an_improvement_and_a_copy_of_it_is_neither(sc):
    """D-039 (a): a derived_from hash that no file on main carries breaks the open-PR rule, but the
    result still declared that it built on something. A byte copy of that file counts for nothing."""
    sc.family("fam", min_improvement="1")
    sc.baseline(PID, recomputed=("100", "100"))
    ghost = f"{PID}/{'c' * 64}"
    dan = _rec(sc, sc.solution(PID, "dan", "d", derived_from=ghost), "gh-10-1", ("90", "90"))
    cat = _rec(sc, sc.copy(dan, "cat"), "gh-11-1", ("90", "90"), "2026-11-03T00:00:00Z", 3)
    out = sc.build()
    assert not [r for r in out.inst(PID)["results"] if r["submission_sha256"] == "sha256:" + "c" * 64]
    assert out.result(dan)["derived_from"] == ghost and out.result(cat)["duplicate_of"] == dan.path
    assert _origin(out, "dan") == (0, 1) and out.person("cat") is None


def test_a_copy_is_never_credited_even_by_a_decision_on_its_bytes(sc):
    """D-033: a `resolved` entry without `path` applies to every file with those bytes (RULES 3.3), but
    only the original earns the resolution; the copy stays in effect and earns nothing."""
    sc.family("obj", kind="object", objective="satisfy")
    pid = "obj/n-0001"
    ann = _rec(sc, sc.solution(pid, "ann", "a"), "gh-10-1", None)
    cat = _rec(sc, sc.copy(ann, "cat"), "gh-11-1", None, "2026-11-03T00:00:00Z", 3)
    sc.decision(pid, ann.sha, "resolved", reason="The construction settles the claim (index test).")
    out = sc.build()
    assert out.result(cat)["in_effect"] and out.result(cat)["duplicate_of"] == ann.path
    assert out.result(ann)["claims"]["resolved"] is True and out.result(cat)["claims"]["resolved"] is False
    assert out.person("ann")["open_resolved"] == 1 and out.person("cat") is None
    assert [e["login"] for e in out.events("resolved")] == ["ann"]


def test_a_copy_claims_no_literature_improvement_and_no_formalization(sc):
    """D-033: a decision without `path` applies to every file with those bytes (RULES 3.3), but the
    copy only stays valid; the literature and formalization claims stay with the original."""
    sc.family("fam", min_improvement="0.01")
    sc.baseline(PID, published="100.000", recomputed=("99.9999", "100.0001"))
    ann = _rec(sc, sc.solution(PID, "ann", "a"), "gh-10-1", ("90", "90.001"))
    cat = _rec(sc, sc.copy(ann, "cat"), "gh-11-1", ("90", "90.001"), "2026-11-03T00:00:00Z", 3)
    sc.decision(PID, ann.sha, "literature-confirmed", reason="Source checked (index test).")
    sc.family("lean", track="formal", kind="formalize", objective="satisfy", review="reviewed")
    leo = sc.solution("lean/v1", "leo", "l")
    sc.record(leo, None, run="gh-12-1", first_seen="2026-11-01T00:00:00Z", pr=4)
    mia = Sol(leo.pid, "problems/lean/solutions/v1/mia.lean", leo.sha, "mia")        # the same Lean bytes
    sc.write(sc.main, mia.path, (sc.main / leo.path).read_bytes())
    sc.record(mia, None, run="gh-13-1", first_seen="2026-11-04T00:00:00Z", pr=5)
    out = sc.build()
    assert out.result(ann)["claims"]["literature"] == "confirmed"
    assert out.result(cat)["claims"] == {"valid": True, "platform_record": False, "literature": "none",
                                         "formalized": "none", "resolved": False}
    assert out.result(leo)["claims"]["formalized"] == "formalized"
    assert out.result(mia)["duplicate_of"] == leo.path and out.result(mia)["claims"]["formalized"] == "none"
    assert out.person("cat") is None and out.person("mia") is None


@pytest.mark.req("R-C-149", "R-A-25")
def test_on_a_record_instance_only_a_result_that_set_a_record_counts_as_original_or_improvement(sc):
    """D-047 (amends D-039 a): on a minimize or maximize instance a result counts as an original or
    an improvement only if it set a record in the priority-order replay. A baseline reproduction is
    valid, sets no record and counts in no ranking, whatever its `derived_from` says, but it stays on
    the instance and in the recent results. On a satisfy instance every in-effect result counts."""
    sc.family("fam", min_improvement="0.01")
    sc.baseline(PID, published="100.000", recomputed=("99.9999", "100.0001"))
    reference = ("99.9999", "100.0001")
    lit = _rec(sc, sc.solution(PID, "lit", "l", derived_from=f"literature:{PID}"), "gh-10-1", reference,
               "2026-11-01T00:00:00Z", 1)
    non = _rec(sc, sc.solution(PID, "non", "n"), "gh-11-1", reference, "2026-11-02T00:00:00Z", 2)
    ori = _rec(sc, sc.solution(PID, "ori", "o"), "gh-12-1", ("90", "90.001"), "2026-11-03T00:00:00Z", 3)
    imp = _rec(sc, sc.solution(PID, "imp", "i", derived_from=_ref(ori)), "gh-13-1", ("80", "80.001"),
               "2026-11-04T00:00:00Z", 4)
    near = _rec(sc, sc.solution(PID, "near", "m", derived_from=_ref(imp)), "gh-14-1", ("80", "80.0005"),
                "2026-11-05T00:00:00Z", 5)
    sc.family("obj", kind="object", objective="satisfy")
    first = _rec(sc, sc.solution("obj/n-0001", "sat", "s"), "gh-15-1", None, "2026-11-01T00:00:00Z", 6)
    later = _rec(sc, sc.solution("obj/n-0001", "sue", "u", derived_from=_ref(first)), "gh-16-1", None,
                 "2026-11-02T00:00:00Z", 7)
    out = sc.build()
    assert out.inst(PID)["baseline"]["reference_state"] == "current"
    for sol in (lit, non, near):
        r = out.result(sol)
        assert r["in_effect"] and r["claims"]["valid"], sol.login
        assert not r["sets_record"] and not r["holds_record"] and not r["claims"]["platform_record"], sol.login
        assert out.person(sol.login) is None, sol.login           # counted in no ranking, not even as 0/0
        assert [e["detail"] for e in out.events("result") if e["login"] == sol.login] == [PID], sol.login
    assert out.result(lit)["derived_from"] == f"literature:{PID}" and out.result(non)["derived_from"] is None
    # the two reproductions match the reference and claim nothing; `near` beats the literature
    # (a claim pending review) but not imp's record, and still counts in no ranking
    assert out.result(lit)["claims"]["literature"] == out.result(non)["claims"]["literature"] == "none"
    assert out.result(near)["claims"]["literature"] == "eligible-pending-review"
    assert out.result(ori)["sets_record"] and out.result(imp)["sets_record"]
    assert _origin(out, "ori") == (1, 0)          # a record-setting original
    assert _origin(out, "imp") == (0, 1)          # a record-setting improvement
    assert not out.result(later)["sets_record"] and out.result(later)["in_effect"]
    assert _origin(out, "sat") == (1, 0) and _origin(out, "sue") == (0, 1)      # satisfy: every result counts
    assert o.validate(out.lb, "leaderboard") == []
