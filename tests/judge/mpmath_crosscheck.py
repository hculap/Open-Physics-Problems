"""Independent second enclosure of the Thomson energy with mpmath's interval context (N7).

DECISIONS D-006: mpmath==1.3.0 `iv`, restricted to addition, subtraction, multiplication,
division and square roots, over the same ladder of working precisions as the verifier. It
shares no code with the Arb verifier: inputs are read exactly as rationals and converted with
iv.mpf(int) / iv.mpf(int), and each pair distance is computed the same way, componentwise as
sqrt(dx*dx + dy*dy + dz*dz) on the unit vectors (never 2 - 2 u.v).
"""
from __future__ import annotations

from fractions import Fraction

from mpmath import iv

# The verifier's rungs in bits, set directly as iv.prec (about 39, 58 and 77 decimal digits,
# bits * log10 2; setting iv.dps instead would add a few guard bits to each rung).
PREC_LADDER = (128, 192, 256)


def _to_fraction(raw: tuple) -> Fraction:
    """Exact value of a finite mpmath raw float (sign, mantissa, exponent, bitcount)."""
    sign, man, exp, _bitcount = raw
    if man == 0 and raw != (0, 0, 0, 0):
        raise ValueError("interval endpoint is not finite")
    man, exp = int(man), int(exp)
    value = Fraction(man << exp) if exp >= 0 else Fraction(man, 1 << -exp)
    return -value if sign else value


def _rational(q: Fraction):
    return iv.mpf(q.numerator) / iv.mpf(q.denominator)


def energy_at(points: list[list[str]], bits: int):
    """(lo, hi) as Fractions when every pair is certified apart at `bits` of precision, else None."""
    saved = iv.prec
    try:
        iv.prec = bits
        units = []
        for p in points:
            v = [Fraction(c) for c in p]
            norm = iv.sqrt(_rational(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]))
            units.append([_rational(c) / norm for c in v])
        total = iv.mpf(0)
        for i in range(len(units)):
            for j in range(i + 1, len(units)):
                dx = units[i][0] - units[j][0]
                dy = units[i][1] - units[j][1]
                dz = units[i][2] - units[j][2]
                d2 = dx * dx + dy * dy + dz * dz
                if not d2.a > 0:
                    return None
                total = total + iv.mpf(1) / iv.sqrt(d2)
        lo, hi = total._mpi_
        return _to_fraction(lo), _to_fraction(hi)
    finally:
        iv.prec = saved


def energy(points: list[list[str]]):
    """((lo, hi), steps) from the first rung that certifies every pair, or (None, len(ladder))."""
    for step, bits in enumerate(PREC_LADDER, start=1):
        got = energy_at(points, bits)
        if got is not None:
            return got, step
    return None, len(PREC_LADDER)
