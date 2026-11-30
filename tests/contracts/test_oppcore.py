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


@pytest.mark.req("R-E-142")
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
    assert o.literature_claim("minimize", s("100.005"), base, F(0), False, reference_current=True) == "none"
    assert o.literature_claim("minimize", s("99.9"), base, F(0), False, reference_current=True) == "blocked-discrepancy"
    base2 = dict(base, discrepancy_note="rounded coordinates")
    assert o.literature_claim("minimize", s("99.9"), base2, F(0), False, reference_current=True) == "eligible-pending-review"
    assert o.literature_claim("minimize", s("99.9"), base2, F(0), True, reference_current=True) == "confirmed"
    overlap = {"published": pub, "recomputed": {"lo": "99.9999", "hi": "100.0001"}, "discrepancy_note": None}
    assert o.literature_claim("minimize", s("99.9"), overlap, F(0), False, reference_current=True) == "eligible-pending-review"
    # a decision never overrides an unexplained discrepancy (PRD: pending until the baseline records it)
    assert o.literature_claim("minimize", s("99.9"), base, F(0), True, reference_current=True) == "blocked-discrepancy"
    # a confirmed result that a corrected baseline now beats shows below-literature
    assert o.literature_claim("minimize", s("100.005"), base2, F(0), True, reference_current=True) == "below-literature"


@pytest.mark.req("R-E-142", "R-A-156")
def test_reference_state_requires_current_spec():
    spec = "sha256:" + "c" * 64
    cfg = {"source": "https://example.org/x", "sha256": "sha256:" + "f" * 64, "format": "xyz",
           "redistributed": False, "path": None}
    base = {"reference_config": cfg, "recomputed": {"lo": "1", "hi": "2", "spec_id": spec, "run_id": "gh-9-1",
                                                    "config_sha256": cfg["sha256"]}}
    ref = _rec("reference", "accepted", "gh-9-1", "1", "2", spec=spec)
    ref["submission"] = None
    ref["reference"] = {"config_sha256": cfg["sha256"], "config_source": cfg["source"], "payload_sha256": "sha256:" + "9" * 64}
    assert o.reference_state(base, spec, [ref]) == (E(F(1), F(2)), "current")
    assert o.reference_state(base, "sha256:" + "d" * 64, [ref]) == (None, "stale")
    assert o.reference_state({"reference_config": None, "recomputed": None}, spec, []) == (None, "none")
    # a configuration named but not yet recomputed never seeds records (re-review P2R2-03)
    assert o.reference_state({"reference_config": cfg, "recomputed": None}, spec, []) == (None, "unverified")
    # the recomputed hash and the record's source must match the reference configuration
    assert o.reference_state(dict(base, recomputed=dict(base["recomputed"], config_sha256="sha256:" + "e" * 64)),
                             spec, [ref])[1] == "unverified"
    other = dict(ref, reference=dict(ref["reference"], config_source="https://example.org/y"))
    assert o.reference_state(base, spec, [other]) == (None, "unverified")
    with pytest.raises(o.ContractError):
        o.reference_state(base, spec, None)
    with pytest.raises(o.ContractError):
        o.reference_state({"reference_config": None, "recomputed": base["recomputed"]}, spec, [])


SPEC_C = "sha256:" + "c" * 64
CFG_X = {"source": "https://example.org/x", "sha256": "sha256:" + "f" * 64, "format": "xyz",
         "redistributed": False, "path": None}


def _rec(kind, outcome, run, lo=None, hi=None, spec=SPEC_C):
    """A record file as record.schema.json defines it (validated below)."""
    return {"contract": "opp-record/1", "problem": "selftest/n-0002",
            "submission": {"sha256": "sha256:" + "a" * 64, "path": "problems/selftest/solutions/n-0002/alice/2026-12-01-aaaaaaa.json",
                           "author": "alice", "pr": 1, "head_sha": "1" * 40, "first_seen": "2026-12-01T00:00:00Z",
                           "first_seen_basis": "check-run", "meta": None},
            "reference": None,
            "spec": {"spec_id": spec, "env_id": "sha256:" + "e" * 64, "main_sha": "2" * 40},
            "run": {"run_id": run, "kind": kind, "url": "https://github.com/o/r/actions/runs/1", "seconds": 1.0, "budget_s": 60},
            "result": {"outcome": outcome, "code": "x" if outcome != "accepted" else None,
                       "reason": "r" if outcome != "accepted" else None,
                       "score": {"lo": lo, "hi": hi} if lo is not None else None, "summary": None},
            "review": None}


@pytest.mark.req("R-E-38", "R-E-39", "R-E-41")
def test_reconcile_on_real_record_files():
    first = _rec("record", "accepted", "gh-10-1", "1.0", "1.1")
    for r in (first,):
        errs = o.validate(r, "record")
        assert not errs, errs
    dup = _rec("record", "accepted", "gh-12-1", "1.05", "1.08")
    r = o.reconcile([dup, first], SPEC_C)
    assert r["deciding"] is first and r["state"] == "in-effect" and r["audit_flag"] is None
    assert o.reconcile([first, _rec("audit", "accepted", "gh-20-1", "1.2", "1.3")], SPEC_C)["audit_flag"] == "contradicted"
    assert o.reconcile([first, _rec("audit", "rejected", "gh-21-1")], SPEC_C)["audit_flag"] == "contradicted"
    err = _rec("audit", "error", "gh-22-1")
    assert o.reconcile([first, err], SPEC_C)["audit_flag"] == "audit-error"
    inc = _rec("audit", "inconclusive", "gh-23-1")
    assert o.reconcile([first, inc], SPEC_C)["audit_flag"] == "audit-inconclusive"
    r = o.reconcile([_rec("record", "inconclusive", "gh-5-1")], SPEC_C)
    assert r["deciding"] is None and r["state"] == "record-failed" and r["failed_attempts"] == 1
    # PRD: in effect once it has an accepted record/reverify, even after a rejected one (flagged)
    rej, acc = _rec("record", "rejected", "gh-30-1"), _rec("reverify", "accepted", "gh-31-1", "1", "1")
    r = o.reconcile([rej, acc], SPEC_C)
    assert r["state"] == "in-effect" and r["deciding"] is acc and r["audit_flag"] == "contradicted"
    assert o.reconcile([rej], SPEC_C)["state"] == "rejected"
    # an audit error before the deciding run does not flag; a reference record is not an evaluation
    early_err = _rec("audit", "error", "gh-9-1")
    assert o.reconcile([early_err, first], SPEC_C)["audit_flag"] is None
    refrec = dict(_rec("reference", "accepted", "gh-11-1", "5", "5"), submission=None)
    assert o.reconcile([first, refrec], SPEC_C)["audit_flag"] is None
    old = _rec("record", "accepted", "gh-1-1", "1", "1", spec="sha256:" + "e" * 64)
    assert o.reconcile([old], SPEC_C)["state"] == "none"


def test_replay_without_reference_needs_state_none():
    a = o.Result("a", "sha256:" + "1" * 64, "2026-12-01T00:00:00Z", 1, E(F(99), F(99)))
    with pytest.raises(o.ContractError):
        o.replay("minimize", [a], None, F(0), reference_state="current")
    with pytest.raises(TypeError):
        o.replay("minimize", [a], None, F(0))
    steps, holder = o.replay("minimize", [a], None, F(0), reference_state="none")
    assert holder is None and steps[-1].result is a


def test_reference_backing_compares_values_not_digits():
    base = {"reference_config": CFG_X, "recomputed": {"lo": "1.0", "hi": "2.00", "spec_id": SPEC_C, "run_id": "gh-9-1",
                                                      "config_sha256": "sha256:" + "f" * 64}}
    ref = _rec("reference", "accepted", "gh-9-1", "1", "2")
    ref["submission"] = None
    ref["reference"] = {"config_sha256": "sha256:" + "f" * 64, "config_source": "https://example.org/x",
                        "payload_sha256": "sha256:" + "9" * 64}
    assert o.reference_state(base, SPEC_C, [ref])[1] == "current"


def test_replay_sets_no_record_while_reference_is_stale():
    a = o.Result("a", "sha256:" + "1" * 64, "2026-12-01T00:00:00Z", 1, E(F(99), F(99)))
    b = o.Result("b", "sha256:" + "2" * 64, "2026-12-02T00:00:00Z", 2, E(F(98), F(98)))
    for state in ("stale", "unverified"):
        steps, holder = o.replay("minimize", [a, b], None, F(0), reference_state=state)
        assert holder is None and not any(st.sets_record for st in steps)
    pub = {"value": "100.000", "decimals": 3, "uncertainty": {"basis": "assumed-rounding", "half_width": "0.0005"}}
    base = {"published": pub, "recomputed": {"lo": "100.010", "hi": "100.010"}, "discrepancy_note": "x"}
    assert o.literature_claim("minimize", E(F(90), F(90)), base, F(0), True, reference_current=False) == "none"


@pytest.mark.req("R-A-156")
def test_reference_state_needs_a_backing_record():
    base = {"reference_config": CFG_X,
            "recomputed": {"lo": "1", "hi": "2", "spec_id": SPEC_C, "run_id": "gh-9-1", "config_sha256": "sha256:" + "f" * 64}}
    ref = _rec("reference", "accepted", "gh-9-1", "1", "2")
    ref["submission"] = None
    ref["reference"] = {"config_sha256": "sha256:" + "f" * 64, "config_source": "https://example.org/x",
                        "payload_sha256": "sha256:" + "9" * 64}
    assert not o.validate(ref, "record")
    assert o.reference_state(base, SPEC_C, [ref]) == (E(F(1), F(2)), "current")
    assert o.reference_state(base, SPEC_C, []) == (None, "unverified")
    forged = dict(ref, result=dict(ref["result"], score={"lo": "0", "hi": "2"}))
    assert o.reference_state(base, SPEC_C, [forged]) == (None, "unverified")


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


@pytest.mark.parametrize("text", ["a: 1\na: 2\n", "a: &x [1, 2]\nb: *x\n", "1: a\n'1': b\n", "? [1]\n: x\n",
                                  "a: !!binary aGk=\n", "a: !!set {x}\n", 'a: "\\u202e"\n', 'a: "\\0"\n', "<<: {a: 1}\n"])
def test_yaml_hostile_forms_are_contract_errors(text):
    with pytest.raises(o.ContractError):
        o.load_yaml_text(text)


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
            o.record_path(bad, sub, sub, "gh-1-1", "x")


def test_dotgithub_exemption_is_root_only():
    assert o._hygienic(".github/workflows/x.yml", POLICY)
    assert o._hygienic(".gitignore", POLICY) and o._hygienic(".claude/agents/x.md", POLICY)
    assert not o._hygienic(".env", POLICY) and not o._hygienic("a/\x1b[31m", POLICY) and not o._hygienic("a\nb", POLICY)
    assert not o._hygienic(".github/../tools/x", POLICY)
    assert not o._hygienic("problems/.github/x", POLICY)
    assert not o._hygienic(".github/.hidden/x", POLICY)


def test_replay_tie_break_pr_then_hash():
    ref = E(F(100), F(100))
    a = o.Result("a", "sha256:" + "b" * 64, "2026-12-01T00:00:00Z", 9, E(F(98), F(98)))
    b = o.Result("b", "sha256:" + "a" * 64, "2026-12-01T00:00:00Z", 4, E(F(98), F(98)))
    c = o.Result("c", "sha256:" + "0" * 64, "2026-12-01T00:00:00Z", 4, E(F(98), F(98)))
    steps, holder = o.replay("minimize", [a, b, c], ref, F(0), reference_state="current")
    assert holder is c            # same time, same PR -> smaller hash wins
    assert [s.sets_record for s in steps] == [False, True, False, False]


def test_replay_own_improvement_and_no_reference():
    ref = None
    x1 = o.Result("x", "sha256:" + "1" * 64, "2026-12-01T00:00:00Z", 1, E(F(10), F(10)))
    x2 = o.Result("x", "sha256:" + "2" * 64, "2026-12-02T00:00:00Z", 2, E(F(9), F(9)))
    steps, holder = o.replay("minimize", [x1, x2], ref, F(0), reference_state="none")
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
    sol = "problems/thomson/solutions/n-0282/alice/2026-12-14-a1b2c3d.json"
    p12 = o.sha256_hex(sol.encode())[:12]
    assert o.record_path("thomson/n-0282", sub, spec, "gh-123-1", sol) == \
        f"records/thomson/n-0282/{'ab' * 32}/{'cd' * 32}.gh-123-1.{p12}.json"
    assert o.record_path("thomson/n-0282", sub, spec, "gh-123-1", sol) != \
        o.record_path("thomson/n-0282", sub, spec, "gh-123-1", sol.replace("alice", "bob"))
    assert o.reference_record_path("thomson/n-0282", spec, "gh-9-1") == \
        f"records/thomson/n-0282/reference/{'cd' * 32}.gh-9-1.json"
    assert o.manifest_path(spec) == f"specs/{'cd' * 32}.json"
    with pytest.raises(o.ContractError):
        o.record_path("thomson/n-0282", sub, spec, "gh-1-1;rm", "x")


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
    assert o._PIN.fullmatch("mpmath==1.3.0") and not o._PIN.fullmatch("mpmath==1.3.0\n")


def test_negative_zero_truncation_and_header_comment_opener():
    neg0 = {"value": "-0.000", "decimals": 3, "uncertainty": {"basis": "assumed-truncation", "half_width": "0.001"}}
    assert o.published_interval(neg0) == E(F("-0.001"), F(0))
    hdr = ("/- open-physics-problems\nproblem: qho@1\nagent: a /- b\nmodel: m\n"
           "human_role: none\nderived_from: none\n-/\n")
    with pytest.raises(o.ContractError):
        o.parse_lean_header(hdr)


def test_schema_rules_from_rereview_2():
    base = o.load_baseline(REPO, "selftest/n-0002") if hasattr(o, "load_baseline") else None
    assert base is not None
    rec = {"lo": "1", "hi": "2", "spec_id": SPEC_C, "run_id": "gh-1-1", "config_sha256": "sha256:" + "f" * 64}
    assert o.validate(dict(base, recomputed=rec, reference_config=None), "baseline"), "recomputed needs reference_config"
    assert not o.validate(dict(base, recomputed=rec, reference_config=CFG_X), "baseline")
    assert o.validate(dict(base, reference_config=dict(CFG_X, path="../../x")), "baseline")
    assert o.validate(dict(base, reference_config=dict(CFG_X, redistributed=True)), "baseline"), "redistributed needs a path"
    entry = {"kind": "revocation", "date": "2026-12-01", "reviewer": "hculap", "reason": "a reason long enough for the schema", "path": "../../etc/passwd"}
    doc = {"problem": "selftest/n-0002", "submission_sha256": "sha256:" + "a" * 64, "entries": [entry]}
    assert o.validate(doc, "decision")
    entry["path"] = "problems/selftest/solutions/n-0002/alice/2026-12-01-aaaaaaa.json"
    assert not o.validate(doc, "decision"), o.validate(doc, "decision")
    doc["entries"] = [{"kind": "bug-credit", "date": "2026-12-01", "reviewer": "hculap", "reason": "a reason long enough for the schema"}]
    assert o.validate(doc, "decision"), "bug-credit needs login"
    r = _rec("record", "rejected", "gh-2-1")
    r["result"]["code"] = None
    assert o.validate(r, "record")



def test_disagreeing_reference_runs_are_unverified():
    cfg = dict(CFG_X)
    base = {"reference_config": cfg, "recomputed": {"lo": "1", "hi": "2", "spec_id": SPEC_C, "run_id": "gh-9-1",
                                                    "config_sha256": cfg["sha256"]}}
    def ref(run, outcome, lo=None, hi=None):
        r = _rec("reference", outcome, run, lo, hi)
        r["submission"] = None
        r["reference"] = {"config_sha256": cfg["sha256"], "config_source": cfg["source"], "payload_sha256": "sha256:" + "9" * 64}
        return r
    good = ref("gh-9-1", "accepted", "1", "2")
    assert o.reference_state(base, SPEC_C, [good])[1] == "current"
    assert o.reference_state(base, SPEC_C, [good, ref("gh-10-1", "accepted", "5", "6")])[1] == "unverified"
    assert o.reference_state(base, SPEC_C, [good, ref("gh-10-1", "rejected")])[1] == "unverified"
    assert o.reference_state(base, SPEC_C, [good, ref("gh-10-1", "accepted", "1.5", "1.6")])[1] == "current"


def test_reference_runs_of_an_earlier_configuration_are_ignored():
    """P2R4-04: after a baseline correction to a new reference_config, the append-only record of the
    old configuration must not keep the instance unverified."""
    old = dict(CFG_X)
    new = dict(CFG_X, sha256="sha256:" + "b" * 64, source="https://example.org/new.xyz")
    base = {"reference_config": new, "recomputed": {"lo": "5", "hi": "6", "spec_id": SPEC_C, "run_id": "gh-20-1",
                                                    "config_sha256": new["sha256"]}}
    def ref(run, outcome, cfg, lo=None, hi=None):
        r = _rec("reference", outcome, run, lo, hi)
        r["submission"] = None
        r["reference"] = {"config_sha256": cfg["sha256"], "config_source": cfg["source"], "payload_sha256": "sha256:" + "9" * 64}
        return r
    b = ref("gh-20-1", "accepted", new, "5", "6")
    assert o.reference_state(base, SPEC_C, [b])[1] == "current"
    assert o.reference_state(base, SPEC_C, [ref("gh-9-1", "accepted", old, "10", "11"), b])[1] == "current"
    assert o.reference_state(base, SPEC_C, [ref("gh-8-1", "rejected", old), b])[1] == "current"
    # the same configuration hash from another source is not the configuration in force either
    other_src = dict(new, source="https://example.org/mirror.xyz")
    assert o.reference_state(base, SPEC_C, [ref("gh-21-1", "rejected", other_src), b])[1] == "current"
    assert o.reference_state(base, SPEC_C, [ref("gh-21-1", "rejected", new), b])[1] == "unverified"


def test_applicable_entries_and_revocation_by_path():
    p, q = "problems/a/solutions/i/x/2026-12-01-aaaaaaa.json", "problems/a/solutions/i/y/2026-12-01-aaaaaaa.json"
    entries = [{"kind": "revocation", "path": None}, {"kind": "reinstatement", "path": p}, {"kind": "correction", "path": q}]
    assert [e["kind"] for e in o.applicable_entries(entries, p)] == ["revocation", "reinstatement"]
    assert not o.is_revoked(entries, p) and o.is_revoked(entries, q)
    assert o.is_revoked(entries + [{"kind": "revocation", "path": p}], p)


def test_deeply_nested_yaml_is_a_contract_error_not_a_crash():
    """Catalog slice contract question 4: RecursionError must not escape the YAML loader."""
    with pytest.raises(o.ContractError):
        o.load_yaml_text("[" * 100000)
