# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Optimizer sketch for the Thomson problem: projected gradient descent on the unit sphere.

    uv run problems/thomson/starter/optimize.py 10 --steps 40 --seed 1 --out mine.json
    uv run tools/opp.py verify thomson/n-0010 mine.json

It starts from N points drawn uniformly in the unit ball with a seeded generator, pushes every
point along the Coulomb force sum_j (u_i - u_j) / |u_i - u_j|^3, puts it back on the sphere, and
halves the step whenever the energy goes up. It writes a solution file whose coordinates are the
shortest decimal text of each double, which the verifier reads exactly.

This is a sketch to start from, not a competitive method: it finds a local minimum, and which
one depends on the seed. Better starting points (spirals, lattices, earlier results) and
global moves (basin hopping, many seeds) are where records come from. If you build on someone
else's configuration, say so in meta.derived_from.

Only addition, subtraction, multiplication, division and square roots are used, all of them
correctly rounded in IEEE double precision, so the same arguments give the same file on every
platform.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys


def random_points(n: int, seed: int) -> list[list[float]]:
    rng = random.Random(seed)
    points = []
    while len(points) < n:
        v = [2.0 * rng.random() - 1.0 for _ in range(3)]
        r2 = v[0] * v[0] + v[1] * v[1] + v[2] * v[2]
        if 1e-6 < r2 <= 1.0:
            points.append(unit(v))
    return points


def unit(v: list[float]) -> list[float]:
    r = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    return [v[0] / r, v[1] / r, v[2] / r]


def energy(points: list[list[float]]) -> float:
    e = 0.0
    for i in range(len(points)):
        a = points[i]
        for j in range(i + 1, len(points)):
            b = points[j]
            dx, dy, dz = a[0] - b[0], a[1] - b[1], a[2] - b[2]
            e += 1.0 / math.sqrt(dx * dx + dy * dy + dz * dz)
    return e


def forces(points: list[list[float]]) -> list[list[float]]:
    f = [[0.0, 0.0, 0.0] for _ in points]
    for i in range(len(points)):
        a = points[i]
        for j in range(i + 1, len(points)):
            b = points[j]
            dx, dy, dz = a[0] - b[0], a[1] - b[1], a[2] - b[2]
            d2 = dx * dx + dy * dy + dz * dz
            w = 1.0 / (d2 * math.sqrt(d2))
            f[i][0] += w * dx
            f[i][1] += w * dy
            f[i][2] += w * dz
            f[j][0] -= w * dx
            f[j][1] -= w * dy
            f[j][2] -= w * dz
    return f


def descend(points: list[list[float]], steps: int) -> list[list[float]]:
    n = len(points)
    step = 0.5 / n
    e = energy(points)
    for _ in range(steps):
        f = forces(points)
        trial = [unit([p[0] + step * g[0], p[1] + step * g[1], p[2] + step * g[2]]) for p, g in zip(points, f)]
        e_trial = energy(trial)
        if e_trial < e:
            points, e = trial, e_trial
            step *= 1.1
        else:
            step *= 0.5
    return points


def solution(n: int, points: list[list[float]], args: str) -> dict:
    return {
        "problem": f"thomson/n-{n:04d}",
        "payload": {"points": [[repr(c) for c in p] for p in points]},
        "claimed_score": f"{energy(points):.7f}",
        "meta": {
            "agent": "starter/optimize.py",
            "model": "none",
            "human_role": "none",
            "method": f"uv run problems/thomson/starter/optimize.py {args}"
                      " (projected gradient descent from seeded random points)",
            "derived_from": None,
            "notes": "Example file from the starter optimizer sketch: a valid starting point, not a record attempt.",
        },
    }


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    ap = argparse.ArgumentParser(description="Projected gradient descent for N charges on a sphere.")
    ap.add_argument("n", type=int, help="number of points (the instance's N)")
    ap.add_argument("--steps", type=int, default=500)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out", help="write the solution file here (default: stdout)")
    a = ap.parse_args(argv)
    if a.n < 2 or a.steps < 0:
        ap.error("need n >= 2 and steps >= 0")
    points = descend(random_points(a.n, a.seed), a.steps)
    text = json.dumps(solution(a.n, points, f"{a.n} --steps {a.steps} --seed {a.seed}"), indent=1) + "\n"
    if a.out:
        with open(a.out, "w", encoding="ascii") as fh:
            fh.write(text)
    else:
        sys.stdout.write(text)
    print(f"N={a.n} energy~{energy(points):.10f} (float estimate; the verifier's enclosure is the score)",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
