"""N7: a second interval library agrees with the Arb verifier on every N1 and N3 fixture."""
from __future__ import annotations

import re

import judge_helpers as h
import mpmath
import mpmath_crosscheck as mx
import pytest
from judge_helpers import REPO, o, tc

V = tc.load_verifier(tc.THOMSON_VERIFIER, "thomson_verifier_for_n7")

ACCEPTED = {f"exact-n{n}": (pts, tc.closed_form_bracket(*form)) for n, (pts, form) in tc.EXACT.items()}
ACCEPTED.update({f"scaled-n{n}": (pts, tc.closed_form_bracket(*tc.EXACT[n][1])) for n, pts in tc.SCALED.items()})
ACCEPTED["antipodal-n4"] = (tc.ANTIPODAL_4[0], tc.closed_form_bracket(*tc.ANTIPODAL_4[1]))
ACCEPTED["antipodal-n2"] = (tc.pts([1, 0, 0], [-1, 0, 0]), (0.5, 0.5))
# Close pairs only in the cancelling geometry of tc.close_pair, whose rung does not depend on the
# interval library (review P2-11); both libraries must also agree on the rung.
STEPPED = {"f2b-rung2": (tc.close_pair(tc.RUNG2_K), 2), "close-rung3": (tc.close_pair(tc.RUNG3_K), 3)}
ACCEPTED.update({name: (points, tc.energy_bracket(points)) for name, (points, _) in STEPPED.items()})
INCONCLUSIVE = {"f2": tc.close_pair(tc.F2_K), "f2-scaled-first": tc.close_pair(tc.F2_K, first="2"),
                "1e-118-longest": tc.close_pair(tc.LONGEST_K)}


@pytest.mark.N7
@pytest.mark.req("R-A-130", "R-B-201", "R-E-137")
@pytest.mark.parametrize("name", sorted(ACCEPTED))
def test_mpmath_enclosure_overlaps_arb_and_both_contain_the_exact_value(name):
    points, (exact_lo, exact_hi) = ACCEPTED[name]
    arb_out = V.verify({"n": len(points)}, {"points": points})
    assert arb_out["outcome"] == "accepted", arb_out
    arb = o.Enclosure.of(arb_out["score"])
    (mp_lo, mp_hi), _ = mx.energy(points)
    mp = o.Enclosure(mp_lo, mp_hi)
    assert o.overlaps(arb, mp), (name, float(arb.lo), float(mp.lo))
    for enc in (arb, mp):
        assert enc.lo <= exact_lo and exact_hi <= enc.hi, name


@pytest.mark.N7
@pytest.mark.parametrize("name", sorted(INCONCLUSIVE))
def test_mpmath_cannot_separate_what_arb_leaves_inconclusive(name):
    points = INCONCLUSIVE[name]
    arb_out = V.verify({"n": 3}, {"points": points})
    assert (arb_out["outcome"], arb_out["code"]) == ("inconclusive", "precision"), arb_out
    enclosure, steps = mx.energy(points)
    assert enclosure is None and steps == len(mx.PREC_LADDER)


@pytest.mark.N7
@pytest.mark.parametrize("name", sorted(STEPPED))
def test_both_libraries_certify_a_ladder_step_case_on_the_same_rung(name):
    points, rung = STEPPED[name]
    arb_out = V.verify({"n": 3}, {"points": points})
    assert arb_out["summary"]["precision_steps"] == rung
    assert mx.energy(points)[1] == rung


@pytest.mark.N7
def test_crosscheck_ladder_is_the_verifier_ladder():
    assert mx.PREC_LADDER == V.PRECISION_BITS
    assert tuple(round(b * 0.30103) for b in mx.PREC_LADDER) == (39, 58, 77)   # bits * log10 2


@pytest.mark.N7
@pytest.mark.req("R-E-201")
def test_interval_library_decision_is_recorded_and_pinned():
    decisions = (REPO / "docs" / "build" / "DECISIONS.md").read_text(encoding="utf-8")
    entry = decisions.split("## D-006", 1)[1].split("\n## ", 1)[0]
    assert "python-flint==0.7.1" in entry and "mpmath==1.3.0" in entry
    for path in (tc.THOMSON_VERIFIER, tc.SELFTEST_VERIFIER):
        assert o.parse_pep723(path.read_text(encoding="utf-8"))["dependencies"] == ["python-flint==0.7.1"]
    assert mpmath.__version__ == "1.3.0"
    assert re.search(r'"mpmath==1\.3\.0"', (REPO / "pyproject.toml").read_text(encoding="utf-8"))


@pytest.mark.N7
def test_crosscheck_uses_only_basic_interval_operations():
    src = (h.REPO / "tests" / "judge" / "mpmath_crosscheck.py").read_text(encoding="utf-8")
    calls = set(re.findall(r"iv\.([a-z_]+)\(", src))
    assert calls <= {"mpf", "sqrt"}, calls
    assert "**" not in src.split("def energy_at", 1)[1]
