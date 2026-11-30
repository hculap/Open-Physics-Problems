# /// script
# requires-python = ">=3.12"
# dependencies = ["python-flint==0.7.1"]
# [tool.uv]
# exclude-newer = "2026-11-01T00:00:00Z"
# ///
"""Certified verifier for the Thomson problem: N unit charges on a sphere.

Run as a script, it reads one JSON object {"params": {"n": N}, "payload": {"points": [...]}}
from stdin and writes one JSON object {"outcome", "code", "reason", "score", "summary"} to
stdout (docs/build/PLAN.md section 2.1).

The represented object
    `points` is a list of N vectors [x, y, z]. Every coordinate is a decimal string, read
    exactly as a rational number. A vector stands for its direction v/|v| on the unit sphere:
    the verifier projects it itself and never tests |v| = 1. Two vectors that are positive
    multiples of each other are the same point and are rejected as a duplicate; antipodal
    vectors such as (1, 0, 0) and (-1, 0, 0) are two different points.

Number format
    A coordinate matches  -?(0|[1-9][0-9]*)(\\.[0-9]+)?([eE][-+]?[0-9]{1,3})?  in ASCII as a
    full-string match, with at most MAX_COORDINATE_CHARS (120) characters. Bare JSON numbers,
    whitespace (a trailing newline included), underscores, fractions such as 1/3 and non-ASCII
    digits are rejected.

Score
    E = sum over pairs i < j of 1/|u_i - u_j|, with u = v/|v| and the distance computed
    componentwise as sqrt((ux_i - ux_j)^2 + (uy_i - uy_j)^2 + (uz_i - uz_j)^2), never as
    sqrt(2 - 2 u_i.u_j). It is enclosed with Arb ball arithmetic (python-flint), using only
    addition, subtraction, multiplication, division and square roots. The score {"lo", "hi"}
    is written from the exact binary endpoints of the ball, lo rounded down and hi rounded up,
    as decimals of at most 120 characters in the same grammar as the input.

Precision ladder
    At each rung of PRECISION_BITS every pairwise squared distance must have a certified
    positive lower bound. If one does not, the next rung is tried. When the ladder ends, the
    outcome is inconclusive (code "precision"): an enclosure that contains zero proves neither
    that the points coincide nor that they differ.

Purity
    No clock, no randomness, no network, no file writes and no environment reads. The same
    input gives byte-identical output.
"""
from __future__ import annotations

import json
import re
import sys
from fractions import Fraction

from flint import arb, ctx, fmpq

# The ladder is part of the specification (its hash enters spec_id through this file).
PRECISION_BITS = (128, 192, 256)
MAX_COORDINATE_CHARS = 120
SCORE_FRACTION_DIGITS = 30
SCIENTIFIC_DIGITS = 40
# Decimal exponent range written in fixed-point; outside it numbers are written as d.ddd...eN,
# which keeps every rendered number within the 120 characters oppcore.dec accepts.
FIXED_MIN_EXPONENT = -10
FIXED_MAX_EXPONENT = 80

DECIMAL = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE](?P<exp>[-+]?[0-9]{1,3}))?", re.ASCII)


def _result(outcome: str, code: str | None, reason: str | None, score: dict | None = None,
            summary: dict | None = None) -> dict:
    return {"outcome": outcome, "code": code, "reason": reason, "score": score, "summary": summary}


def _rejected(code: str, reason: str) -> dict:
    return _result("rejected", code, reason)


# ---------------------------------------------------------------------------
# Exact decimal rendering with outward rounding
# ---------------------------------------------------------------------------

def _pow10(e: int) -> Fraction:
    return Fraction(10 ** e) if e >= 0 else Fraction(1, 10 ** -e)


def _decimal_exponent(a: Fraction) -> int:
    """The integer e with 10^e <= a < 10^(e+1), for a > 0."""
    e = (a.numerator.bit_length() - a.denominator.bit_length()) * 30103 // 100000
    while _pow10(e) > a:
        e -= 1
    while _pow10(e + 1) <= a:
        e += 1
    return e


def _round_to_int(q: Fraction, up: bool) -> int:
    """floor(q) when up is False, ceil(q) when up is True."""
    f = q.numerator // q.denominator
    if up and f * q.denominator != q.numerator:
        f += 1
    return f


def _fixed(x: Fraction, digits: int, up: bool) -> str:
    q = _round_to_int(x * (10 ** digits), up)
    sign = "-" if q < 0 else ""
    whole, frac = divmod(abs(q), 10 ** digits)
    return f"{sign}{whole}.{frac:0{digits}d}"


def _scientific(x: Fraction, digits: int, up: bool) -> str:
    neg = x < 0
    a = -x if neg else x
    e = _decimal_exponent(a)
    m = _round_to_int(a / _pow10(e - digits + 1), up != neg)   # magnitude rounded away from zero iff up != neg
    if m == 10 ** digits:                                       # 9.99...9 rounded up to 10.00...0, exactly
        m //= 10
        e += 1
    text = str(m)
    return f"{'-' if neg else ''}{text[0]}.{text[1:]}e{e}"


def render(x: Fraction, up: bool) -> str:
    """A decimal string for x, rounded toward +inf when up is True and toward -inf otherwise."""
    if x == 0:
        return _fixed(x, SCORE_FRACTION_DIGITS, up)
    e = _decimal_exponent(abs(x))
    if FIXED_MIN_EXPONENT <= e <= FIXED_MAX_EXPONENT:
        return _fixed(x, SCORE_FRACTION_DIGITS, up)
    return _scientific(x, SCIENTIFIC_DIGITS, up)


def _exact(point: arb) -> Fraction:
    """Exact rational value of an arb that is a point (a midpoint or a radius)."""
    man, exp = point.man_exp()
    man, exp = int(man), int(exp)
    return Fraction(man << exp) if exp >= 0 else Fraction(man, 1 << -exp)


def _enclosure(ball: arb) -> dict:
    mid, rad = _exact(ball.mid()), _exact(ball.rad())
    return {"lo": render(mid - rad, up=False), "hi": render(mid + rad, up=True)}


# ---------------------------------------------------------------------------
# Certified energy at one precision
# ---------------------------------------------------------------------------

def _ball(q: Fraction) -> arb:
    """A ball at the working precision that contains the rational q."""
    return arb(fmpq(q.numerator, q.denominator))


def _energy(vectors: list[tuple[Fraction, Fraction, Fraction]]):
    """Return (energy ball, min squared distance ball, None) when every pair is certified apart
    at the working precision, else (None, None, (i, j)) for the first pair that is not.
    Uses only +, -, *, / and sqrt on balls (and min for the summary)."""
    units = []
    for x, y, z in vectors:
        norm = _ball(x * x + y * y + z * z).sqrt()
        units.append((_ball(x) / norm, _ball(y) / norm, _ball(z) / norm))
    zero = arb(0)
    one = arb(1)
    total = arb(0)
    min_d2 = None
    n = len(units)
    for i in range(n):
        xi, yi, zi = units[i]
        row = zero
        for j in range(i + 1, n):
            xj, yj, zj = units[j]
            dx = xi - xj
            dy = yi - yj
            dz = zi - zj
            d2 = dx * dx + dy * dy + dz * dz
            if not d2 > zero:
                return None, None, (i, j)
            row = row + one / d2.sqrt()
            min_d2 = d2 if min_d2 is None else min_d2.min(d2)
        total = total + row
    return total, min_d2, None


# ---------------------------------------------------------------------------
# verify
# ---------------------------------------------------------------------------

def _parse(params, payload):
    """Validate in the contract order. Returns (n, vectors, max_abs_exponent) or a result dict."""
    n = params.get("n") if isinstance(params, dict) else None
    if type(n) is not int or n < 2:
        return _result("error", "params", "the instance parameters must hold an integer n >= 2")
    if not isinstance(payload, dict) or set(payload) != {"points"}:
        return _rejected("schema", "the payload must be an object with exactly one key, points")
    points = payload["points"]
    if not isinstance(points, list):
        return _rejected("schema", "points must be a list of [x, y, z] vectors")
    for i, p in enumerate(points):
        if not isinstance(p, list) or len(p) != 3:
            return _rejected("schema", f"points[{i}] must be a list of three coordinates")
    if len(points) != n:
        return _rejected("wrong-count", f"wrong number of points: this instance needs {n}, the file has {len(points)}")
    vectors = []
    max_exp = 0
    for i, p in enumerate(points):
        row = []
        for k, c in enumerate(p):
            m = DECIMAL.fullmatch(c) if isinstance(c, str) and len(c) <= MAX_COORDINATE_CHARS else None
            if m is None:
                return _rejected("number-format",
                                 f"points[{i}][{k}] is not a decimal string of at most "
                                 f"{MAX_COORDINATE_CHARS} characters (for example \"-0.25\" or \"1.5e-3\")")
            if m.group("exp") is not None:
                max_exp = max(max_exp, abs(int(m.group("exp"))))
            row.append(Fraction(c))
        vectors.append(tuple(row))
    for i, v in enumerate(vectors):
        if v[0] == 0 and v[1] == 0 and v[2] == 0:
            return _rejected("zero-vector", f"zero vector: points[{i}] is (0, 0, 0) and has no direction")
    seen: dict[tuple[Fraction, Fraction, Fraction], int] = {}
    for i, v in enumerate(vectors):
        scale = abs(next(c for c in v if c != 0))
        key = (v[0] / scale, v[1] / scale, v[2] / scale)
        j = seen.setdefault(key, i)
        if j != i:
            return _rejected("duplicate-direction",
                             f"duplicate direction: points[{j}] and points[{i}] are positive multiples "
                             "of each other, so they are the same point on the sphere")
    return n, vectors, max_exp


def _verify(params, payload) -> dict:
    parsed = _parse(params, payload)
    if isinstance(parsed, dict):
        return parsed
    n, vectors, max_exp = parsed
    saved = ctx.prec
    try:
        pair = None
        for step, bits in enumerate(PRECISION_BITS, start=1):
            ctx.prec = bits
            energy, min_d2, pair = _energy(vectors)
            if energy is not None and energy.is_finite():
                summary = {"n": n, "min_distance": _enclosure(min_d2.sqrt()), "precision_steps": step,
                           "precision_bits": bits, "ladder_bits": list(PRECISION_BITS),
                           "max_abs_exponent": max_exp}
                return _result("accepted", None, None, _enclosure(energy), summary)
        summary = {"n": n, "min_distance": None, "precision_steps": len(PRECISION_BITS),
                   "precision_bits": PRECISION_BITS[-1], "ladder_bits": list(PRECISION_BITS),
                   "max_abs_exponent": max_exp, "unseparated_pair": list(pair) if pair else None}
        where = f"points[{pair[0]}] and points[{pair[1]}]" if pair else "a pair of points"
        return _result("inconclusive", "precision",
                       f"{where} could not be certified apart at {PRECISION_BITS[-1]} bits, "
                       "the last rung of the precision ladder", None, summary)
    finally:
        ctx.prec = saved


OUT_OF_MEMORY = "the verifier ran out of memory before a decision"


def verify(params: dict, payload: dict) -> dict:
    """Judge one payload. Returns {"outcome", "code", "reason", "score", "summary"}."""
    try:
        return _verify(params, payload)
    except MemoryError:
        pass
    # Built after the handler has ended, so the failed computation's frames are already freed.
    return _result("inconclusive", "budget", OUT_OF_MEMORY)


def _dump(result: dict) -> str:
    return json.dumps(result, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def main() -> int:
    text = None
    try:
        try:
            request = json.loads(sys.stdin.buffer.read().decode("utf-8"))
            params, payload = request["params"], request["payload"]
        except (UnicodeDecodeError, ValueError, KeyError, TypeError, RecursionError):
            result = _result("error", "request", "the judge sent a malformed request")
        else:
            result = verify(params, payload)
        text = _dump(result)
    except MemoryError:
        pass
    if text is None:
        text = _dump(_result("inconclusive", "budget", OUT_OF_MEMORY))
    sys.stdout.write(text + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
# route self-test 20261130T215741Z (W3); this PR is closed without merging
