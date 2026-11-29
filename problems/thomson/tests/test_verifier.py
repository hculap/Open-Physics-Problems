"""Tests of problems/thomson/verifier.py, called in-process through verify().

The family's case list (PRD verifier standard point 7): valid configurations with exact energies,
deliberately invalid submissions, exact duplicates, close-but-distinct pairs, one fixture that
really ends inconclusive, and comparisons just inside and just outside the record margin.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import thomson_cases as tc

sys.path.insert(0, str(tc.REPO / "tools"))
import oppcore as o

V = tc.load_verifier(tc.THOMSON_VERIFIER, "thomson_verifier_under_test")


def run(points, n=None):
    return V.verify({"n": len(points) if n is None else n}, {"points": points})


def assert_contains(score: dict, bracket: tuple[Fraction, Fraction]) -> None:
    """lo <= exact <= hi, shown with an exact bracket that lies inside the enclosure."""
    enc = o.Enclosure.of(score)            # also proves the strings parse as contract decimals
    lo, hi = bracket
    assert enc.lo <= lo and hi <= enc.hi, (score, float(lo))


# ---------------------------------------------------------------------------
# N1: scoring is right
# ---------------------------------------------------------------------------

@pytest.mark.N1
@pytest.mark.req("R-A-102", "R-A-113", "R-A-129", "R-B-198", "R-D-203", "R-E-49", "R-D-241", "R-E-99")
@pytest.mark.parametrize("n", sorted(tc.EXACT))
def test_exact_configuration_enclosure_contains_exact_energy(n):
    points, (rational, terms) = tc.EXACT[n]
    out = run(points)
    assert out["outcome"] == "accepted" and out["code"] is None and out["reason"] is None, out
    bracket = tc.closed_form_bracket(rational, terms)
    assert_contains(out["score"], bracket)
    enc = o.Enclosure.of(out["score"])
    assert enc.hi - enc.lo <= Fraction(1, 10 ** 29), "enclosure is not tight"
    assert out["summary"]["n"] == n and out["summary"]["precision_steps"] == 1


@pytest.mark.N1
@pytest.mark.req("R-A-131", "R-B-199", "R-D-204")
@pytest.mark.parametrize("n", sorted(tc.SCALED))
def test_scaled_non_unit_inputs_give_the_same_enclosure(n):
    exact_points, (rational, terms) = tc.EXACT[n]
    scaled = run(tc.SCALED[n])
    assert scaled["outcome"] == "accepted", scaled
    assert scaled["score"] == run(exact_points)["score"]
    assert_contains(scaled["score"], tc.closed_form_bracket(rational, terms))


@pytest.mark.N1
def test_closed_forms_agree_with_the_independent_bracket_engine():
    for n, (points, (rational, terms)) in tc.EXACT.items():
        lo, hi = tc.energy_bracket(points, bits=400)
        c_lo, c_hi = tc.closed_form_bracket(rational, terms)
        assert lo <= c_hi and c_lo <= hi, n


@pytest.mark.N1
def test_score_strings_round_outward_with_30_fraction_digits():
    out = run(tc.EXACT[3][0])
    lo, hi = out["score"]["lo"], out["score"]["hi"]
    assert len(lo.split(".")[1]) == 30 and len(hi.split(".")[1]) == 30
    assert lo == "1.732050807568877293527446341505" and hi == "1.732050807568877293527446341506"
    assert V.render(Fraction(1, 3), up=False) == "0." + "3" * 30
    assert V.render(Fraction(1, 3), up=True) == "0." + "3" * 29 + "4"
    assert V.render(Fraction(-1, 3), up=False) == "-0." + "3" * 29 + "4"
    big = Fraction(10 ** 100 + 1, 3)
    for up in (False, True):
        text = V.render(big, up)
        assert len(text) <= 120 and "e" in text
        assert (o.dec(text) >= big) if up else (o.dec(text) <= big)
    tiny = Fraction(1, 10 ** 300)
    assert o.dec(V.render(tiny, up=False)) <= tiny <= o.dec(V.render(tiny, up=True))
    assert V.render(Fraction(10 ** 50 - 1, 10 ** 90), up=True) == "1.000000000000000000000000000000000000000e-40"
    assert V.render(Fraction(10 ** 50 - 1, 10 ** 90), up=False) == "9." + "9" * 39 + "e-41"


# ---------------------------------------------------------------------------
# N2: invalid objects are rejected, with the reason
# ---------------------------------------------------------------------------

@pytest.mark.N2
@pytest.mark.req("R-A-114", "R-A-139", "R-B-192", "R-E-50")
@pytest.mark.parametrize("points,n", [(tc.EXACT[2][0], 3), (tc.EXACT[6][0], 4), (tc.EXACT[4][0][:1], 2)],
                         ids=["2-for-3", "6-for-4", "1-for-2"])
def test_wrong_count_rejected(points, n):
    out = run(points, n)
    assert out["outcome"] == "rejected" and out["code"] == "wrong-count"
    assert "wrong number of points" in out["reason"]


@pytest.mark.N2
@pytest.mark.req("R-A-114", "R-A-139", "R-B-193")
@pytest.mark.parametrize("zero", [["0", "0", "0"], ["0.0", "-0", "0e5"], ["-0.000", "0E-999", "0"]],
                         ids=["zeros", "zero-spellings", "zero-exponents"])
def test_zero_vector_rejected(zero):
    out = run(tc.pts([1, 0, 0], zero, [0, 1, 0]))
    assert out["outcome"] == "rejected" and out["code"] == "zero-vector"
    assert "zero vector" in out["reason"] and "points[1]" in out["reason"]


@pytest.mark.N2
@pytest.mark.req("R-A-126", "R-A-128", "R-A-140", "R-B-191", "R-B-194", "R-E-33", "R-E-34", "R-E-51", "R-D-202", "R-D-242")
@pytest.mark.parametrize("a,b", [
    (["1", "0", "0"], ["1", "0", "0"]),                       # exact duplicate
    (["1", "0", "0"], ["2", "0", "0"]),                       # positive multiple (PRD example)
    (["0.5", "0.5", "0.5"], ["1", "1", "1"]),
    (["1", "2", "3"], ["1e3", "2E3", "3.000e+3"]),
    (["-1", "0", "0"], ["-0.001", "0", "0"]),
    (["0", "-7", "3"], ["0", "-70000000000000000000000000000000000000000", "3e40"]),
    (["1e-999", "1e-999", "0"], ["1e999", "1e999", "0"]),
], ids=["exact", "positive-multiple", "halves", "exponents", "negative-axis", "large-scale", "extreme-scale"])
def test_same_direction_rejected_and_reason_names_both_points(a, b):
    out = run([a, ["0", "1", "0"], b] if a != ["0", "1", "0"] else [a, b])
    assert out["outcome"] == "rejected" and out["code"] == "duplicate-direction", out
    assert "duplicate" in out["reason"].lower()
    assert "points[0]" in out["reason"] and "points[2]" in out["reason"]


@pytest.mark.N2
@pytest.mark.req("R-A-139", "R-B-191")
@pytest.mark.parametrize("bad", [
    1, 0.5, None, True, ["1"], "", " 1", "1 ", "1\n", "\t1", "+1", "01", "1.", ".5", "1e", "1e1000",
    "1e+1000", "1_0", "1/3", "0x10", "nan", "NaN", "inf", "-Infinity", "١", "１", "1,5", "--1", "1e-0x",
    "1" * 121, "0." + "1" * 119,
], ids=lambda v: f"str-{len(v)}-chars" if isinstance(v, str) and len(v) > 20 else ascii(v))
def test_bad_number_format_rejected(bad):
    out = run([["1", "0", "0"], [bad, "1", "0"], ["0", "0", "1"]])
    assert out["outcome"] == "rejected" and out["code"] == "number-format", (bad, out)
    assert "points[1][0]" in out["reason"]


@pytest.mark.N2
def test_longest_allowed_coordinate_is_accepted():
    assert V.MAX_COORDINATE_CHARS == 120
    for longest in ("0." + "1" * 118, "1" * 120, "-1." + "2" * 112 + "e-999", tc.one_plus(tc.LONGEST_K)):
        assert len(longest) == 120
        assert run([["1", "0", "0"], [longest, longest, "-1"], ["0", "0", "1"]])["outcome"] == "accepted", longest


@pytest.mark.N2
@pytest.mark.parametrize("payload", [
    None, [], "points", {}, {"points": None}, {"points": {}}, {"points": [["1", "0"]]},
    {"points": [["1", "0", "0", "0"]]}, {"points": [["1", "0", "0"]], "extra": 1}, {"Points": []},
])
def test_payload_shape_rejected(payload):
    out = V.verify({"n": 1 + 1}, payload)
    assert out["outcome"] == "rejected" and out["code"] == "schema", out


@pytest.mark.parametrize("params", [{}, {"n": 1}, {"n": "3"}, {"n": True}, None, {"n": 3.0}])
def test_bad_params_are_a_judge_error_not_a_rejection(params):
    out = V.verify(params, {"points": tc.EXACT[3][0]})
    assert out["outcome"] == "error" and out["code"] == "params"


@pytest.mark.N2
@pytest.mark.req("R-A-114")
def test_check_order_shape_then_count_then_format_then_zero_then_duplicate():
    # several defects at once: the first in the contract order wins
    assert run([["x", "0", "0"]], n=3)["code"] == "wrong-count"
    assert run([["x", "0", "0"], ["0", "0", "0"]])["code"] == "number-format"
    assert run([["0", "0", "0"], ["1", "0", "0"], ["2", "0", "0"]])["code"] == "zero-vector"


# ---------------------------------------------------------------------------
# N3: closeness is not equality
# ---------------------------------------------------------------------------

@pytest.mark.N3
@pytest.mark.req("R-A-127", "R-B-195")
@pytest.mark.parametrize("a,b", [(["1", "0", "0"], ["-1", "0", "0"]), (["1", "2", "3"], ["-2", "-4", "-6"]),
                                 (["0", "0", "1e-999"], ["0", "0", "-1e999"])],
                         ids=["axis", "scaled", "extreme-scale"])
def test_antipodal_pair_is_two_points(a, b):
    out = run([a, b])
    assert out["outcome"] == "accepted", out
    assert_contains(out["score"], (Fraction(1, 2), Fraction(1, 2)))


@pytest.mark.N3
@pytest.mark.req("R-A-127", "R-B-195")
def test_antipodal_pair_inside_a_larger_configuration():
    points, (rational, terms) = tc.ANTIPODAL_4
    out = run(points)
    assert out["outcome"] == "accepted"
    assert_contains(out["score"], tc.closed_form_bracket(rational, terms))


@pytest.mark.N3
@pytest.mark.req("R-A-141", "R-A-146", "R-A-147", "R-B-196", "R-E-35", "R-E-52", "R-D-243")
@pytest.mark.parametrize("k,steps", [(tc.RUNG2_K, 2), (tc.RUNG3_K, 3)], ids=["f2b-1e-50-rung2", "1e-70-rung3"])
def test_close_but_distinct_pair_accepted_at_a_higher_rung(k, steps):
    points = tc.close_pair(k)
    out = run(points)
    assert out["outcome"] == "accepted", out
    assert out["summary"]["precision_steps"] == steps >= 2
    assert out["summary"]["precision_bits"] == V.PRECISION_BITS[steps - 1]
    assert_contains(out["score"], tc.energy_bracket(points))
    md = out["summary"]["min_distance"]
    eps = Fraction(1, 10 ** k)
    assert eps / 3 <= o.dec(md["lo"]) and o.dec(md["hi"]) <= eps   # |u1 - u2| is about eps / 2


@pytest.mark.N3
@pytest.mark.req("R-A-115", "R-A-146", "R-A-148", "R-B-197", "R-E-36")
@pytest.mark.parametrize("points", [tc.close_pair(tc.F2_K), tc.close_pair(tc.F2_K, first="2"),
                                    tc.close_pair(tc.LONGEST_K), tc.close_pair(78), tc.close_pair(80)],
                         ids=["f2-1e-100", "f2-scaled-first", "1e-118-longest", "1e-78", "1e-80"])
def test_pair_below_the_last_rung_is_inconclusive_never_a_duplicate(points):
    out = run(points)
    assert out["outcome"] == "inconclusive" and out["code"] == "precision", out
    assert out["score"] is None
    s = out["summary"]
    assert s["precision_steps"] == len(V.PRECISION_BITS) >= 2
    assert s["precision_bits"] == V.PRECISION_BITS[-1] and s["unseparated_pair"] == [0, 1]
    assert "points[0] and points[1]" in out["reason"]


@pytest.mark.N3
def test_ladder_is_a_module_constant_that_places_the_fixtures_on_their_rungs():
    assert V.PRECISION_BITS == (128, 192, 256)
    first, second, last = (Fraction(1, 2 ** b) for b in V.PRECISION_BITS)
    sep = {k: Fraction(1, 10 ** k) for k in (tc.RUNG2_K, tc.RUNG3_K, tc.F2_K)}
    # F2b: far below the first rung, far above the second; the step-3 case likewise one rung up
    assert sep[tc.RUNG2_K] < first / 2 ** 32 and sep[tc.RUNG2_K] > second * 2 ** 16
    assert sep[tc.RUNG3_K] < second / 2 ** 32 and sep[tc.RUNG3_K] > last * 2 ** 16
    # F2 (10^-100, about 2^-332) stays far below what the last rung resolves
    assert sep[tc.F2_K] < last / 2 ** 64
    assert len(tc.one_plus(tc.F2_K)) == 102 and len(tc.one_plus(tc.LONGEST_K)) == 120


# ---------------------------------------------------------------------------
# Comparisons just inside and just outside the record margin (family case list)
# ---------------------------------------------------------------------------

@pytest.mark.N6
@pytest.mark.req("R-B-70")
def test_comparison_near_the_record_margin():
    cand = o.Enclosure.of(run(tc.EXACT[4][0])["score"])
    delta = Fraction(1, 10 ** 9)
    tick = Fraction(1, 10 ** 40)
    at = cand.hi + delta
    assert o.beats("minimize", cand, o.Enclosure(at + tick, at + 1), delta)       # just outside: a record
    assert not o.beats("minimize", cand, o.Enclosure(at, at + 1), delta)          # at the margin: strict <
    assert not o.beats("minimize", cand, o.Enclosure(at - tick, at + 1), delta)   # just inside: no record


# ---------------------------------------------------------------------------
# Memory budget, purity, operations, header
# ---------------------------------------------------------------------------

MEMPROBE = r"""
import importlib.util, json, resource, sys
spec = importlib.util.spec_from_file_location("v", sys.argv[1]); v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)
margin, n = int(sys.argv[2]), int(sys.argv[3])
pts = [[f"1.{str(10 ** 110 + 7 * i)}e-999", f"1.{str(10 ** 110 + 11 * i)}e{i % 999}", "1"] for i in range(n)]
assert max(len(c) for p in pts for c in p) <= 120
with open("/proc/self/status") as fh:
    vm = next(int(line.split()[1]) * 1024 for line in fh if line.startswith("VmSize:"))
resource.setrlimit(resource.RLIMIT_AS, (vm + margin, vm + margin))
sys.stdout.write(json.dumps(v.verify({"n": n}, {"points": pts})) + "\n")
"""


@pytest.mark.req("R-A-137")
def test_running_out_of_memory_is_inconclusive_budget():
    """Real allocation failure: the address space is capped 8 MiB above the current size, then
    the verifier parses 20000 points of 118-character coordinates with exponents up to 999
    (tens of MiB as exact rationals)."""
    r = subprocess.run([sys.executable, "-c", MEMPROBE, str(tc.THOMSON_VERIFIER), str(8 << 20), "20000"],
                       capture_output=True, text=True, timeout=120, check=False)
    assert r.returncode == 0, r.stderr[-2000:]
    out = json.loads(r.stdout)
    assert out["outcome"] == "inconclusive" and out["code"] == "budget", out


@pytest.mark.req("R-A-137")
def test_flint_allocation_abort_is_classified_inconclusive_budget():
    """FLINT aborts instead of raising MemoryError. Provoke a real abort (no address space left
    at all), then hand its real exit status and stderr to the runner's classifier."""
    import judge_numeric

    r = subprocess.run([sys.executable, "-c", MEMPROBE, str(tc.THOMSON_VERIFIER), "0", "6"],
                       capture_output=True, timeout=120, check=False)
    assert r.returncode != 0 and b"Unable to allocate memory" in r.stdout + r.stderr, (r.returncode, r.stdout[-500:])
    fin = judge_numeric.crash_outcome(r.returncode, r.stdout, r.stderr)
    assert (fin.outcome, fin.code) == ("inconclusive", "budget")
    other = judge_numeric.crash_outcome(1, b"", b"Traceback (most recent call last):\nZeroDivisionError: x\n")
    assert (other.outcome, other.code) == ("error", "verifier") and "ZeroDivisionError" in other.reason
    assert "Traceback" not in other.reason


@pytest.mark.N5
@pytest.mark.req("R-A-124", "R-E-136")
def test_static_purity_scan():
    assert tc.purity_findings(tc.THOMSON_VERIFIER) == []


@pytest.mark.N5
def test_purity_scan_catches_what_it_should(tmp_path):
    bad = tmp_path / "bad.py"
    bad.write_text("import time\nimport os\nx = os.environ['A']\nopen('f', 'w').write('x')\n"
                   "from random import random\nimport socket, urllib.request\n# time in a comment is fine\n")
    found = " ".join(tc.purity_findings(bad))
    for word in ("import time", "import os", "'environ'", "open(", "from random", "import socket", "import urllib"):
        assert word in found, word
    assert "line 7" not in found


@pytest.mark.req("R-B-200", "R-E-136")
def test_numeric_core_uses_only_basic_operations_and_sqrt():
    assert tc.numeric_core_findings(tc.THOMSON_VERIFIER) == []
    src = tc.THOMSON_VERIFIER.read_text(encoding="utf-8")
    for banned in ("rsqrt", ".exp(", ".log(", ".pow(", "**", ".root(", "hypot"):
        body = src.split("def _energy", 1)[1].split("\ndef ", 1)[0]
        assert banned not in body, banned


@pytest.mark.req("R-B-68", "R-E-136")
def test_pep723_header_pins_exact_versions():
    meta = o.parse_pep723(tc.THOMSON_VERIFIER.read_text(encoding="utf-8"))
    assert meta == {"requires-python": ">=3.12", "dependencies": ["python-flint==0.7.1"],
                    "tool": {"uv": {"exclude-newer": "2026-11-01T00:00:00Z"}}}


@pytest.mark.N5
@pytest.mark.req("R-A-121")
def test_same_input_same_bytes_in_process():
    points = tc.close_pair(tc.RUNG2_K)
    a = V._dump(run(points))
    b = V._dump(run(points))
    assert a == b


def test_verify_restores_the_working_precision():
    from flint import ctx

    before = ctx.prec
    run(tc.close_pair(tc.F2_K))
    assert ctx.prec == before


# ---------------------------------------------------------------------------
# Emitted decimals (review P2-13, P2-18)
# ---------------------------------------------------------------------------

CONTRACT_DECIMAL = re.compile(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][+-]?[0-9]{1,3})?")
DEFS = json.loads((tc.REPO / "contracts" / "schemas" / "defs.schema.json").read_text(encoding="utf-8"))
EMITTED = {f"exact-n{n}": pts for n, (pts, _) in tc.EXACT.items()}
EMITTED.update({f"scaled-n{n}": pts for n, pts in tc.SCALED.items()})
EMITTED.update({"f2b-rung2": tc.close_pair(tc.RUNG2_K), "rung3": tc.close_pair(tc.RUNG3_K),
                "antipodal-n4": tc.ANTIPODAL_4[0], "lcg-n50": tc.lcg_points(50),
                "tiny-and-huge": tc.pts(["1e-999", "0", "0"], ["0", "1e999", "0"], ["0", "0", "-1e-500"])})


@pytest.mark.parametrize("name", sorted(EMITTED))
def test_every_emitted_decimal_is_a_contract_decimal(name):
    """score and min_distance lo/hi fullmatch the shared grammar, have at most 120 characters and
    no leading zeros, and validate against contracts/schemas/defs.schema.json#/$defs/decimal."""
    out = run(EMITTED[name])
    assert out["outcome"] == "accepted", out
    strings = [out["score"]["lo"], out["score"]["hi"],
               out["summary"]["min_distance"]["lo"], out["summary"]["min_distance"]["hi"]]
    decimal = DEFS["$defs"]["decimal"]
    for text in strings:
        assert CONTRACT_DECIMAL.fullmatch(text) and len(text) <= 120, text
        assert not re.match(r"-?0[0-9]", text), f"leading zero in {text}"
        assert re.search(decimal["pattern"], text) and len(text) <= decimal["maxLength"], text
        o.dec(text)
