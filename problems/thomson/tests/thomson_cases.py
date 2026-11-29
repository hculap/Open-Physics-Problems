"""Shared cases and independent reference arithmetic for the Thomson verifier tests.

Nothing here uses Arb or mpmath: the exact values are rational brackets built from integers
and math.isqrt only, so they are an independent check on both interval libraries.
"""
from __future__ import annotations

import ast
import importlib.util
import io
import json
import math
import re
import tokenize
from fractions import Fraction
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
THOMSON_VERIFIER = REPO / "problems" / "thomson" / "verifier.py"
SELFTEST_VERIFIER = REPO / "problems" / "selftest" / "verifier.py"


def load_verifier(path: Path, name: str):
    """Import a verifier file by path under its own module name."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def pts(*rows) -> list[list[str]]:
    """Points as decimal strings, from ints, strings or Fractions."""
    return [[c if isinstance(c, str) else str(c) for c in row] for row in rows]


# ---------------------------------------------------------------------------
# Independent rational brackets (integers and math.isqrt only)
# ---------------------------------------------------------------------------

def sqrt_bracket(m: Fraction, bits: int) -> tuple[Fraction, Fraction]:
    """lo <= sqrt(m) <= hi for a rational m >= 0, with hi - lo <= 2^-bits (roughly)."""
    if m < 0:
        raise ValueError("sqrt of a negative number")
    scale = 1 << (2 * bits)
    lo_int = math.isqrt(m.numerator * scale // m.denominator)
    hi_num = -((-m.numerator * scale) // m.denominator)          # ceil(m * 4^bits)
    hi_int = math.isqrt(hi_num)
    if hi_int * hi_int < hi_num:
        hi_int += 1
    return Fraction(lo_int, 1 << bits), Fraction(hi_int, 1 << bits)


def closed_form_bracket(rational: Fraction, sqrt_terms: list[tuple[Fraction, int]], bits: int = 400):
    """Bracket of rational + sum(q * sqrt(m)) with every q > 0."""
    lo = hi = Fraction(rational)
    for q, m in sqrt_terms:
        s_lo, s_hi = sqrt_bracket(Fraction(m), bits)
        lo += q * s_lo
        hi += q * s_hi
    return lo, hi


class Bracket:
    """A closed rational interval, rounded outward to a dyadic grid of 2^-bits."""

    __slots__ = ("bits", "hi", "lo")

    def __init__(self, lo: Fraction, hi: Fraction, bits: int):
        scale = 1 << bits
        lo_n = lo * scale
        hi_n = hi * scale
        self.lo = Fraction(lo_n.numerator // lo_n.denominator, scale)
        self.hi = Fraction(-((-hi_n.numerator) // hi_n.denominator), scale)
        self.bits = bits

    @classmethod
    def exact(cls, q: Fraction, bits: int) -> Bracket:
        return cls(Fraction(q), Fraction(q), bits)

    def __add__(self, o: Bracket) -> Bracket:
        return Bracket(self.lo + o.lo, self.hi + o.hi, self.bits)

    def __sub__(self, o: Bracket) -> Bracket:
        return Bracket(self.lo - o.hi, self.hi - o.lo, self.bits)

    def __mul__(self, o: Bracket) -> Bracket:
        c = (self.lo * o.lo, self.lo * o.hi, self.hi * o.lo, self.hi * o.hi)
        return Bracket(min(c), max(c), self.bits)

    def square(self) -> Bracket:
        a, b = abs(self.lo), abs(self.hi)
        lo = Fraction(0) if self.lo <= 0 <= self.hi else min(a, b) ** 2
        return Bracket(lo, max(a, b) ** 2, self.bits)

    def reciprocal(self) -> Bracket:
        if self.lo <= 0:
            raise ValueError("reciprocal of an interval that is not positive")
        return Bracket(1 / self.hi, 1 / self.lo, self.bits)

    def __truediv__(self, o: Bracket) -> Bracket:
        return self * o.reciprocal()

    def sqrt(self) -> Bracket:
        lo, _ = sqrt_bracket(max(self.lo, Fraction(0)), self.bits)
        _, hi = sqrt_bracket(self.hi, self.bits)
        return Bracket(lo, hi, self.bits)


def energy_bracket(points: list[list[str]], bits: int = 4000) -> tuple[Fraction, Fraction]:
    """Rigorous rational bracket of the Riesz s=1 energy of the projected points."""
    vectors = [[Fraction(c) for c in p] for p in points]
    units = []
    for v in vectors:
        norm = Bracket.exact(v[0] * v[0] + v[1] * v[1] + v[2] * v[2], bits).sqrt()
        units.append([Bracket.exact(c, bits) / norm for c in v])
    total = Bracket.exact(Fraction(0), bits)
    for i in range(len(units)):
        for j in range(i + 1, len(units)):
            d2 = Bracket.exact(Fraction(0), bits)
            for k in range(3):
                d2 = d2 + (units[i][k] - units[j][k]).square()
            total = total + d2.sqrt().reciprocal()
    return total.lo, total.hi


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

# N1: exact configurations from integer vectors, with the exact energy as a closed form
# (rational part, [(coefficient, radicand), ...]).
EXACT = {
    2: (pts([0, 0, 1], [0, 0, -1]), (Fraction(1, 2), [])),
    3: (pts([1, -1, 0], [0, 1, -1], [-1, 0, 1]), (Fraction(0), [(Fraction(1), 3)])),
    4: (pts([1, 1, 1], [1, -1, -1], [-1, 1, -1], [-1, -1, 1]), (Fraction(0), [(Fraction(3, 2), 6)])),
    6: (pts([1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]),
        (Fraction(3, 2), [(Fraction(6), 2)])),
}

# The same configurations scaled point by point by positive factors (directions unchanged).
SCALED = {
    2: pts(["0", "0", "2"], ["0", "0", "-0.125"]),
    3: pts(["3", "-3", "0"], ["0", "1e-5", "-1e-5"], ["-12.5", "0", "12.5"]),
    4: pts(["2", "2", "2"], ["0.5", "-0.5", "-0.5"], ["-7", "7", "-7"], ["-1E3", "-1e+3", "1000"]),
    6: pts(["1e-999", "0", "0"], ["-1e999", "0", "0"], ["0", "4", "0"], ["0", "-0.001", "0"],
           ["0", "0", "123456789"], ["0", "0", "-1.5"]),
}

# N3: an antipodal pair inside N = 4 has the closed form 1/2 + 5/sqrt(2) = 1/2 + (5/2) sqrt(2).
ANTIPODAL_4 = (pts([1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, 0, 1]), (Fraction(1, 2), [(Fraction(5, 2), 2)]))


def one_plus(k: int) -> str:
    """The decimal string of 1 + 10^-k, written out in full ("1." + k-1 zeros + "1")."""
    return "1." + "0" * (k - 1) + "1"


def close_pair(k: int, first: str = "1") -> list[list[str]]:
    """N = 3: (a, a, 0) and (1, 1 + 10^-k, 0), whose directions are about 10^-k / 2 apart, plus
    (0, 0, 1). Both x and y differences cancel between nearly equal numbers and no difference is
    an exact zero, so whether a rung separates the pair does not depend on the interval library
    (review P2-11). `first` scales the first vector without changing its direction."""
    return pts([first, first, "0"], ["1", one_plus(k), "0"], ["0", "0", "1"])


# The ladder is (128, 192, 256) bits; the separation is about 10^-k / 2.
RUNG2_K = 50     # Step 0 fixture F2b: not separable at 128 bits (~1e-39), separable at 192 (~1e-58)
RUNG3_K = 70     # not separable at 192 bits, separable at 256 (~1e-77)
F2_K = 100       # Step 0 fixture F2: below the last rung; its literal has 102 characters
LONGEST_K = 118  # the longest such literal the 120-character limit allows


def lcg_points(n: int, seed: int = 20261129, span: int = 1_000_000) -> list[list[str]]:
    """n deterministic, random-looking integer vectors from a fixed 64-bit LCG (no `random`)."""
    x = seed
    out = []
    for _ in range(n):
        row = []
        for _ in range(3):
            x = (6364136223846793005 * x + 1442695040888963407) % (1 << 64)
            row.append(str((x >> 20) % (2 * span + 1) - span))
        out.append(row)
    return out


def solution_doc(problem: str, points: list[list[str]]) -> dict:
    return {"problem": problem, "payload": {"points": points}, "claimed_score": None,
            "meta": {"agent": "test", "model": "none", "human_role": "none",
                     "method": "test fixture", "derived_from": None, "notes": None}}


def write_solution(path: Path, problem: str, points: list[list[str]]) -> Path:
    path.write_text(json.dumps(solution_doc(problem, points)), encoding="utf-8")
    return path


# ---------------------------------------------------------------------------
# Static scans of a verifier file
# ---------------------------------------------------------------------------

ALLOWED_IMPORTS = {"__future__", "json", "re", "sys", "fractions", "flint"}
FORBIDDEN_NAMES = {"time", "random", "environ", "getenv", "putenv", "socket", "urllib", "os", "subprocess",
                   "datetime", "perf_counter", "monotonic", "process_time", "urandom", "secrets", "http",
                   "requests", "pathlib", "shutil", "tempfile", "io", "ctypes", "signal", "threading"}
FORBIDDEN_CALLS = {"open", "exec", "eval", "compile", "__import__", "input", "breakpoint"}
# Methods the numeric core may call on balls: sqrt for the score, min for the summary.
ALLOWED_BALL_METHODS = {"sqrt", "min"}
NUMERIC_CORE = "_energy"


def purity_findings(path: Path) -> list[str]:
    """Imports outside the allowlist, and code identifiers naming clocks, randomness, the
    environment, files, processes or the network. Comments and strings are not code."""
    text = path.read_text(encoding="utf-8")
    found = []
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            found += [f"import {a.name}" for a in node.names if a.name.split(".")[0] not in ALLOWED_IMPORTS]
        elif isinstance(node, ast.ImportFrom):
            if (node.module or "").split(".")[0] not in ALLOWED_IMPORTS:
                found.append(f"from {node.module} import")
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in FORBIDDEN_CALLS:
            found.append(f"call {node.func.id}() at line {node.lineno}")
    for tok in tokenize.generate_tokens(io.StringIO(text).readline):
        if tok.type == tokenize.NAME and tok.string in FORBIDDEN_NAMES:
            found.append(f"name {tok.string!r} at line {tok.start[0]}")
    for m in re.finditer(r"\bopen\s*\(", text):
        found.append(f"open( at offset {m.start()}")
    return found


def numeric_core_findings(path: Path) -> list[str]:
    """Inside the numeric core: only + - * /, comparisons, and the allowed ball methods."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    core = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == NUMERIC_CORE]
    if len(core) != 1:
        return [f"expected exactly one function {NUMERIC_CORE}"]
    found = []
    allowed_ops = (ast.Add, ast.Sub, ast.Mult, ast.Div)
    for node in ast.walk(core[0]):
        if isinstance(node, (ast.BinOp, ast.AugAssign)) and not isinstance(node.op, allowed_ops):
            found.append(f"operator {type(node.op).__name__} at line {node.lineno}")
        if isinstance(node, ast.Call):
            f = node.func
            if isinstance(f, ast.Attribute) and f.attr not in ALLOWED_BALL_METHODS | {"append"}:
                found.append(f"call .{f.attr}() at line {node.lineno}")
            if isinstance(f, ast.Name) and f.id not in {"arb", "_ball", "len", "range"}:
                found.append(f"call {f.id}() at line {node.lineno}")
    return found
