"""Unit tests for the contract reference implementation (tools/oppcore.py)."""
from __future__ import annotations

import sys
from fractions import Fraction as F
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))
import oppcore as o  # noqa: E402

E = o.Enclosure
POLICY = o.load_path_policy()
SOL = "problems/thomson/solutions/n-0282/alice/2026-12-14-a1b2c3d.json"


def test_canonical_json_sorted_compact_and_rejects_floats():
    assert o.canonical_json({"b": 1, "a": "x", "c": [True, None]}) == b'{"a":"x","b":1,"c":[true,null]}'
    with pytest.raises(o.ContractError):
        o.canonical_json({"x": 1.5})


@pytest.mark.parametrize("raw,why", [
    (b'{"a":1,"a":2}', "duplicate"),
    (b'{"a":NaN}', "non-finite"),
    (b'{"a":Infinity}', "non-finite"),
    (b'{"a":-Infinity}', "non-finite"),
    (b"\xff\xfe{}", "UTF-8"),
    (b"\xef\xbb\xbf{}", "byte order"),
    (b"[" * 40 + b"]" * 40, "nesting"),
    (b'{"x":' + b"1" * 200 + b"}", "too long"),
    (b"{" + b" " * 2000 + b"}", "limit"),
    (b"{", "not valid JSON"),
])
def test_untrusted_json_rejections(raw, why):
    with pytest.raises(o.ContractError) as exc:
        o.load_untrusted_json(raw, 1000)
    assert why.lower() in str(exc.value).lower()


def test_untrusted_json_keeps_number_types():
    d = o.load_untrusted_json(b'{"s":"0.1","f":0.1,"i":3}', 1000)
    assert d["s"] == "0.1" and isinstance(d["i"], int) and str(d["f"]) == "0.1"
    assert o.validate_with(d, {"properties": {"f": {"type": "string"}}})  # a bare number is not a string


def test_dec_is_exact_and_strict():
    assert o.dec("0.1") == F(1, 10)
    assert o.dec("-1.5e-3") == F(-15, 10000)
    for bad in ["", "1.", ".5", "01", "1e9999", "nan", "inf", "0x10", "1_0", " 1", "١", "1\n", "+1", "00.5"]:
        with pytest.raises(o.ContractError):
            o.dec(bad)


def test_fraction_to_decimal_rounds_outward():
    third = F(1, 3)
    assert o.fraction_to_decimal(third, 5, "down") == "0.33333"
    assert o.fraction_to_decimal(third, 5, "up") == "0.33334"
    assert o.fraction_to_decimal(-third, 5, "down") == "-0.33334"
    assert o.fraction_to_decimal(-third, 5, "up") == "-0.33333"


@pytest.mark.parametrize("cand,inc,delta,expected", [
    ((F("99.9999988"), F("99.9999989")), (F(100), F(100)), F("1e-6"), True),    # just outside margin -> record
    ((F("99.9999990"), F("99.9999991")), (F(100), F(100)), F("1e-6"), False),   # gap exactly delta is not enough
    ((F("99.99999995"), F("99.99999995")), (F(100), F(100)), F("1e-6"), False),  # just inside margin -> no record
    ((F(98), F(99)), (F("98.5"), F(100)), F(0), False),                          # overlapping enclosures
])
def test_beats_minimize(cand, inc, delta, expected):
    assert o.beats("minimize", E(*cand), E(*inc), delta) is expected


def test_beats_maximize_mirror():
    assert o.beats("maximize", E(F(11), F(12)), E(F(9), F(10)), F("0.5"))
    assert not o.beats("maximize", E(F("10.4"), F(12)), E(F(9), F(10)), F("0.5"))


@pytest.mark.req("R-B-159", "R-E-142")
def test_published_interval_bases():
    pub = {"value": "37147.2944184", "decimals": 7, "uncertainty": {"basis": "assumed-rounding", "half_width": "5e-8"}}
    iv = o.published_interval(pub, "minimize")
    assert iv.lo == F("37147.29441835") and iv.hi == F("37147.29441845")
    pub_t = {"value": "1.234", "decimals": 3, "uncertainty": {"basis": "assumed-truncation", "half_width": "0.001"}}
    # truncation toward zero depends on the sign, never on the objective (review P2-06)
    assert o.published_interval(pub_t, "minimize") == E(F("1.234"), F("1.235"))
    assert o.published_interval(pub_t, "maximize") == E(F("1.234"), F("1.235"))
    lj = {"value": "-173.928427", "decimals": 6, "uncertainty": {"basis": "assumed-truncation", "half_width": "0.000001"}}
    iv = o.published_interval(lj, "minimize")
    assert iv.lo <= F("-173.9284271") <= iv.hi
    tet = {"value": "0.856347", "decimals": 6, "uncertainty": {"basis": "assumed-truncation", "half_width": "0.000001"}}
    iv = o.published_interval(tet, "maximize")
    assert iv.lo <= F(4000, 4671) <= iv.hi


@pytest.mark.parametrize("pub", [
    {"value": "1.234", "decimals": 3, "uncertainty": {"basis": "assumed-rounding", "half_width": "0"}},
    {"value": "1.234", "decimals": 4, "uncertainty": {"basis": "assumed-rounding", "half_width": "5e-5"}},
    {"value": "1.234", "decimals": 3, "uncertainty": {"basis": "assumed-rounding", "half_width": "0.001"}},
    {"value": "1.234", "decimals": 3, "uncertainty": {"basis": "stated", "half_width": "0"}},
    {"value": "1.234e2", "decimals": 3, "uncertainty": {"basis": "assumed-rounding", "half_width": "5e-4"}},
])
def test_published_interval_rejects_inconsistent_baselines(pub):
    with pytest.raises(o.ContractError):
        o.published_interval(pub, "minimize")


def test_n282_rounded_baseline_trap():
    # PRD: CCD prints 37147.2944184, EinsteinArena 37147.29442; with delta 1e-6 and the
    # rounded value as baseline, reproducing the published configuration would count.
    pub = {"value": "37147.2944184", "decimals": 7, "uncertainty": {"basis": "assumed-rounding", "half_width": "5e-8"}}
    p = o.published_interval(pub, "minimize")
    arena = E(F("37147.29442"), F("37147.29442"))
    assert not o.beats("minimize", arena, p, F("1e-6"))


@pytest.mark.req("R-E-160")
def test_literature_claim_states():
    pub = {"value": "100.000", "decimals": 3, "uncertainty": {"basis": "assumed-rounding", "half_width": "0.0005"}}
    base = {"published": pub, "recomputed": {"lo": "100.010", "hi": "100.010"}, "discrepancy_note": None}
    s = lambda v: E(F(v), F(v))  # noqa: E731
    assert o.literature_claim("minimize", s("100.005"), base, F(0), False) == "none"
    assert o.literature_claim("minimize", s("99.9"), base, F(0), False) == "blocked-discrepancy"
    base2 = dict(base, discrepancy_note="rounded coordinates")
    assert o.literature_claim("minimize", s("99.9"), base2, F(0), False) == "eligible-pending-review"
    assert o.literature_claim("minimize", s("99.9"), base2, F(0), True) == "confirmed"
    overlap = {"published": pub, "recomputed": {"lo": "99.9999", "hi": "100.0001"}, "discrepancy_note": None}
    assert o.literature_claim("minimize", s("99.9"), overlap, F(0), False) == "eligible-pending-review"
    # a decision never overrides an unexplained discrepancy (PRD: pending until the baseline records it)
    assert o.literature_claim("minimize", s("99.9"), base, F(0), True) == "blocked-discrepancy"
    # a confirmed result that a corrected baseline now beats shows below-literature
    assert o.literature_claim("minimize", s("100.005"), base2, F(0), True) == "below-literature"


def test_reference_state_requires_current_spec():
    spec = "sha256:" + "c" * 64
    base = {"recomputed": {"lo": "1", "hi": "2", "spec_id": spec}}
    assert o.reference_state(base, spec) == (E(F(1), F(2)), "current")
    assert o.reference_state(base, "sha256:" + "d" * 64) == (None, "stale")
    assert o.reference_state({"recomputed": None}, spec) == (None, "none")


def _ev(kind, outcome, run, lo=None, hi=None, spec="sha256:" + "c" * 64):
    return {"kind": kind, "outcome": outcome, "spec_id": spec, "run": {"run_id": run},
            "score": {"lo": lo, "hi": hi} if lo is not None else None}


def test_reconcile_earliest_decisive_and_contradictions():
    spec = "sha256:" + "c" * 64
    first = _ev("record", "accepted", "gh-10-1", "1.0", "1.1")
    dup = _ev("record", "accepted", "gh-12-1", "1.05", "1.08")
    r = o.reconcile([dup, first], spec)
    assert r["deciding"] is first and r["audit_flag"] is None
    disjoint = _ev("audit", "accepted", "gh-20-1", "1.2", "1.3")
    assert o.reconcile([first, disjoint], spec)["audit_flag"] == "contradicted"
    rej = _ev("audit", "rejected", "gh-21-1")
    assert o.reconcile([first, rej], spec)["audit_flag"] == "contradicted"
    err = _ev("audit", "error", "gh-22-1")
    assert o.reconcile([first, err], spec) == {"deciding": first, "audit_flag": "audit-error", "failed_attempts": 0}
    failed = _ev("record", "inconclusive", "gh-5-1")
    r = o.reconcile([failed], spec)
    assert r["deciding"] is None and r["failed_attempts"] == 1
    old = _ev("record", "accepted", "gh-1-1", "1", "1", spec="sha256:" + "e" * 64)
    assert o.reconcile([old], spec)["deciding"] is None


def test_first_wins_for_formal_track():
    a = o.Result("a", "sha256:" + "1" * 64, "2026-12-02T00:00:00Z", 3, None)
    b = o.Result("b", "sha256:" + "2" * 64, "2026-12-01T00:00:00Z", 9, None)
    ordered, holder = o.first_wins([a, b])
    assert holder is b and ordered == [b, a]


def test_same_content_paths_finds_copies(tmp_path):
    fam = tmp_path / "problems" / "fam"
    (fam / "solutions" / "i-1" / "alice").mkdir(parents=True)
    (fam / "solutions" / "i-1" / "alice" / "x.json").write_bytes(b"same")
    (fam / "solutions" / "i-1" / "bob").mkdir()
    (fam / "solutions" / "i-1" / "bob" / "y.json").write_bytes(b"other")
    (fam / "problem.yaml").write_text("x: 1\n")
    import types
    orig = o.get_instance
    try:
        o.get_instance = lambda repo, pid: types.SimpleNamespace(family="fam", id="i-1")
        assert o.same_content_paths(tmp_path, "fam/i-1", b"same") == ["problems/fam/solutions/i-1/alice/x.json"]
        assert o.same_content_paths(tmp_path, "fam/i-1", b"same", exclude="problems/fam/solutions/i-1/alice/x.json") == []
    finally:
        o.get_instance = orig


@pytest.mark.parametrize("raw", [
    '{"a":"\\ud800"}', '{"a":"x\\u0000y"}', '{"a":"\\u202e"}', '{"\\u0007":1}',
])
def test_untrusted_json_rejects_hostile_characters(raw):
    with pytest.raises(o.ContractError):
        o.load_untrusted_json(raw.encode(), 1000)


def test_untrusted_json_keeps_ordinary_text():
    assert o.load_untrusted_json('{"notes":"line\\nnext\\tok é"}'.encode(), 1000)["notes"] == "line\nnext\tok é"


def test_yaml_rejects_duplicates_and_aliases():
    with pytest.raises(o.ContractError):
        o.load_yaml_text("a: 1\na: 2\n")
    with pytest.raises(o.ContractError):
        o.load_yaml_text("a: &x [1, 2]\nb: *x\n")
    assert o.load_yaml_text("a: '1.5'\nb: [1, 2]\n") == {"a": "1.5", "b": [1, 2]}


def test_record_path_validates_ids():
    sub = "sha256:" + "ab" * 32
    for bad in ("../x", "a/b/c", "A/b", "thomson"):
        with pytest.raises(o.ContractError):
            o.record_path(bad, sub, sub, "gh-1-1")


def test_dotgithub_exemption_is_root_only():
    assert o._hygienic(".github/workflows/x.yml", POLICY)
    assert not o._hygienic(".github/../tools/x", POLICY)
    assert not o._hygienic("problems/.github/x", POLICY)
    assert not o._hygienic(".github/.hidden/x", POLICY)


def test_replay_tie_break_pr_then_hash():
    ref = E(F(100), F(100))
    a = o.Result("a", "sha256:" + "b" * 64, "2026-12-01T00:00:00Z", 9, E(F(98), F(98)))
    b = o.Result("b", "sha256:" + "a" * 64, "2026-12-01T00:00:00Z", 4, E(F(98), F(98)))
    c = o.Result("c", "sha256:" + "0" * 64, "2026-12-01T00:00:00Z", 4, E(F(98), F(98)))
    steps, holder = o.replay("minimize", [a, b, c], ref, F(0))
    assert holder is c            # same time, same PR -> smaller hash wins
    assert [s.sets_record for s in steps] == [False, True, False, False]


def test_replay_own_improvement_and_no_reference():
    ref = None
    x1 = o.Result("x", "sha256:" + "1" * 64, "2026-12-01T00:00:00Z", 1, E(F(10), F(10)))
    x2 = o.Result("x", "sha256:" + "2" * 64, "2026-12-02T00:00:00Z", 2, E(F(9), F(9)))
    steps, holder = o.replay("minimize", [x1, x2], ref, F(0))
    assert holder is x2 and [s.sets_record for s in steps] == [False, True]


@pytest.mark.parametrize("changes,route,ok", [
    ([("A", SOL)], "solution-numeric", True),
    ([("A", "problems/qho/solutions/v1/bob.lean")], "solution-formal", True),
    ([("A", SOL), ("M", "problems/thomson/verifier.py")], "mixed-solution", False),
    ([("A", SOL), ("A", SOL.replace("a1b2c3d", "a1b2c3e"))], "mixed-solution", False),
    ([("M", SOL)], "invalid", False),
    ([("D", SOL)], "invalid", False),
    ([("A", "problems/thomson/solutions/n-0282/alice/notes.txt")], "invalid", False),
    ([("A", "problems/thomson/solutions/n-0282/al..ice/2026-12-14-a1b2c3d.json")], "invalid", False),
    ([("A", "problems/thomson/solutions/n-0282/-alice/2026-12-14-a1b2c3d.json")], "invalid", False),
    ([("A", "problems/thomson/solutions/n-0282/alicé/2026-12-14-a1b2c3d.json")], "invalid", False),
    ([("A", "problems/../tools/x")], "invalid", False),
    ([("M", "problems/thomson/verifier.py")], "problem", True),
    ([("M", "formal/lean-toolchain")], "formal-env", True),
    ([("A", "catalog/x.yaml")], "catalog", True),
    ([("A", "decisions/a/b/c.yaml")], "decision", True),
    ([("M", "tools/opp.py"), ("M", "site/x.css")], "platform", True),
    ([("M", ".github/workflows/check-pr.yml")], "platform", True),
    ([("M", "catalog/x.yaml"), ("M", "tools/opp.py")], "catalog+platform", True),
])
def test_classify(changes, route, ok):
    r = o.classify([o.Change(s, p) for s, p in changes], POLICY)
    assert (r.route, r.ok) == (route, ok), r


def test_classify_symlink_rejected():
    r = o.classify([o.Change("A", "catalog/x.yaml", mode="120000")], POLICY)
    assert r.route == "invalid" and not r.ok


def test_mixed_message_says_split():
    r = o.classify([o.Change("A", SOL), o.Change("M", "README.md")], POLICY)
    assert "split" in r.message.lower()


def test_record_and_manifest_paths():
    sub = "sha256:" + "ab" * 32
    spec = "sha256:" + "cd" * 32
    assert o.record_path("thomson/n-0282", sub, spec, "gh-123-1") == \
        f"records/thomson/n-0282/{'ab' * 32}/{'cd' * 32}.gh-123-1.json"
    assert o.manifest_path(spec) == f"specs/{'cd' * 32}.json"
    with pytest.raises(o.ContractError):
        o.record_path("thomson/n-0282", sub, spec, "gh-1-1;rm")


def test_solution_name_hash():
    data = b'{"x":1}'
    h = o.sha256_hex(data)[:7]
    assert o.solution_name_ok(f"a/2026-01-01-{h}.json", data)
    assert not o.solution_name_ok("a/2026-01-01-0000000.json", data)


@pytest.mark.req("R-E-20")
def test_lean_header():
    ok = ("/- open-physics-problems\nproblem: qho@1\nagent: Claude Code\nmodel: m\n"
          "human_role: prompt-only\nderived_from: none\n-/\ntheorem x : True := trivial\n")
    assert o.parse_lean_header(ok)["family"] == "qho"
    with pytest.raises(o.ContractError):
        o.parse_lean_header(ok.replace("prompt-only", "boss"))
    with pytest.raises(o.ContractError):
        o.parse_lean_header(ok.replace("agent: Claude Code", "agent: x -/ theorem"))
    with pytest.raises(o.ContractError):
        o.parse_lean_header(ok, family="qho", version="2")
    assert o.parse_lean_header(ok, family="qho", version="1")["version"] == "1"


def test_pep723_pins_required():
    meta = o.parse_pep723('# /// script\n# requires-python = ">=3.12"\n# dependencies = ["mpmath==1.3.0"]\n# ///\n')
    assert meta["dependencies"] == ["mpmath==1.3.0"]
