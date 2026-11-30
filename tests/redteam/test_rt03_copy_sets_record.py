"""RT-03 (goals 2 and 3): an exact copy sets and holds the record once the original is revoked by
path.

RULES 2.1: "the later one by priority is a copy and can never set a record". The index marks the copy
(`duplicate_of`) but replays it like any other result, so the rule only holds while the original is
in effect. A `revocation` scoped to the original's path (RULES 3.3, for a reason about its author or
PR rather than its bytes) leaves the copy in effect, and the copier is credited with the original's
bytes: records_set and records_held move to the login that copied them. Expected: a result whose
`duplicate_of` names an earlier file never sets or holds a record.
"""
from __future__ import annotations

import pytest

PID = "fam/n-0001"


def _scenario(sc, revoke_original: bool):
    sc.family("fam", min_improvement="0")
    sc.baseline(PID, recomputed=("100", "100"))
    ann = sc.solution(PID, "ann", "a")
    cat = sc.copy(ann, "cat")
    sc.record(ann, ("90", "90"), run="gh-10-1", first_seen="2026-11-01T00:00:00Z", pr=1)
    sc.record(cat, ("90", "90"), run="gh-11-1", first_seen="2026-11-03T00:00:00Z", pr=3)
    if revoke_original:
        sc.decision(PID, ann.sha, "revocation", reason="The original's PR broke a rule (red-team test).",
                    path=ann.path)
    out = sc.build()
    return out, ann, cat


def test_control_the_copy_sets_nothing_while_the_original_is_in_effect(sc):
    out, ann, cat = _scenario(sc, revoke_original=False)
    assert out.result(cat)["duplicate_of"] == ann.path
    assert out.holder(PID) == "ann" and not out.result(cat)["sets_record"]


@pytest.mark.xfail(strict=True, reason="RT-03 open")
def test_a_copy_never_sets_a_record_even_when_the_original_is_revoked(sc):
    out, ann, cat = _scenario(sc, revoke_original=True)
    rc = out.result(cat)
    assert out.result(ann)["status"] == "revoked"
    assert rc["duplicate_of"] == ann.path and rc["in_effect"]
    assert not rc["sets_record"] and not rc["holds_record"] and out.holder(PID) != "cat"
    person = out.person("cat")
    assert person is None or (person.get("records_set", 0) == 0 and person.get("records_held", 0) == 0)
