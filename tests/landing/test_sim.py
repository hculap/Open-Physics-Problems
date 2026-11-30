"""The physics of the background (brief section 7, "ink in a field"), checked from the state of
field.js's own simulation as it runs in Chromium (shoot.py JS_SIM). Orbits, flybys, captures and
pair events are detected here from recorded positions, not from flags the simulation sets."""
from __future__ import annotations

import math
from collections import defaultdict

import pytest
from landingcheck import TOKENS, rgb


def close(a, b, rel=1e-9, abs_=1e-9):
    return abs(a - b) <= max(abs_, rel * max(abs(a), abs(b)))


def colour_keys(colours: dict) -> list[tuple[int, int, int]]:
    return [tuple(map(int, k.split(","))) for k in colours]


@pytest.mark.req("R-F-32")
def test_particles_are_drawn_in_ink(probe):
    layer = probe["sim"]["layers"]["particles"]
    assert layer["inked"] > 500
    ink = rgb(TOKENS["ink"])
    assert layer["colours"]
    for c in colour_keys(layer["colours"]):   # pixels with alpha >= 128, read from a float16 canvas, rounded to 8 bits
        assert all(abs(c[i] - ink[i]) <= 4 for i in range(3)), c


@pytest.mark.req("R-F-33")
def test_trail_alpha_falls_with_age_and_reaches_zero(probe):
    a = probe["sim"]["trail_alpha"]
    n = probe["sim"]["constants"]["TRAIL_STEPS"]
    assert a[0] == 1
    assert all(x >= y for x, y in zip(a, a[1:]))
    assert all(x > 0 for x in a[:n]) and all(x == 0 for x in a[n:])
    assert len(a) > n + 10


@pytest.mark.req("R-F-34")
def test_every_seed_has_two_to_four_masses(probe):
    for v, counts in probe["sim"]["mass_counts"].items():
        assert len(counts) == 400, v
        assert set(counts) == {2, 3, 4}, v


@pytest.mark.req("R-F-35", "R-F-38")
def test_masses_are_invisible_and_the_grid_is_drawn(probe):
    layers = probe["sim"]["layers"]
    assert layers["none"]["inked"] == 0          # the masses alone draw nothing
    assert layers["grid"]["inked"] > 2000        # frozen frames contain grid pixels
    assert layers["grid"]["holes"] == [0] * len(layers["masses"])   # nothing at a mass, only its lens


@pytest.mark.req("R-F-36")
def test_acceleration_points_at_each_mass_with_magnitude_m_over_r_squared(probe):
    g = probe["sim"]["gravity"]
    mx, my, gm = g["mass"]
    soft = g["soft"]
    outside = 0
    for x, y, ax, ay in g["samples"]:
        dx, dy = mx - x, my - y
        r = math.hypot(dx, dy)
        mag = math.hypot(ax, ay)
        assert abs(ax * dy - ay * dx) <= 1e-9 * mag * r + 1e-9        # parallel to the mass direction
        assert ax * dx + ay * dy > 0                                   # and towards it
        if r > soft:
            assert close(mag, gm / r ** 2, rel=1e-9), (r, mag)
            outside += 1
        else:
            assert mag <= gm / soft ** 2 * (1 + 1e-9)
    assert outside >= 24
    # Two masses: the sum of the two inverse-square pulls.
    for x, y, ax, ay in g["pair"]["samples"]:
        ex = ey = 0.0
        for mx2, my2, gm2 in g["pair"]["masses"]:
            dx, dy = mx2 - x, my2 - y
            r = math.hypot(dx, dy)
            ex += gm2 / r ** 2 * dx / r
            ey += gm2 / r ** 2 * dy / r
        assert close(ax, ex, rel=1e-9) and close(ay, ey, rel=1e-9)
    # The integrator moves particles by exactly that law: the second difference of a recorded
    # trajectory around one fixed mass is a(x_n) dt^2 (semi-implicit Euler).
    t = probe["sim"]["trajectory"]
    mx, my, gm = t["mass"]
    dt = t["dt"]
    pts = t["points"]
    assert len(pts) == 900
    for (x0, y0), (x1, y1), (x2, y2) in zip(pts, pts[1:], pts[2:]):
        dx, dy = mx - x1, my - y1
        r = math.hypot(dx, dy)
        assert r > soft
        want_x, want_y = gm / r ** 2 * dx / r, gm / r ** 2 * dy / r
        got_x, got_y = (x2 - 2 * x1 + x0) / dt ** 2, (y2 - 2 * y1 + y0) / dt ** 2
        assert abs(got_x - want_x) <= 1e-5 * gm / r ** 2 and abs(got_y - want_y) <= 1e-5 * gm / r ** 2


def _orbit_events(run: dict):
    every, dt = run["every"], run["dt"]
    masses = run["masses"]
    pair_parents = set(run["pair_parents"])
    revolved, flybys, captures, exits, ids = set(), set(), set(), set(), 0
    for sid, tr in run["tracks"].items():
        ids += 1
        pid = int(sid)
        first, pts = tr["first"], tr["pts"]
        xy = [(pts[i], pts[i + 1]) for i in range(0, len(pts), 2)]
        for j, gm in enumerate(run["gm"]):
            sweep, prev, closest = 0.0, None, (1e9, None)
            entered = False
            for k, (x, y) in enumerate(xy):
                mx, my = masses[first + k][j]
                r = math.hypot(x - mx, y - my)
                if r < 300:
                    th = math.atan2(y - my, x - mx)
                    if prev is not None:
                        d = th - prev
                        d = (d + math.pi) % (2 * math.pi) - math.pi
                        sweep += d
                        if abs(sweep) >= 2 * math.pi:
                            revolved.add(pid)
                    prev = th
                else:
                    prev, sweep = None, 0.0
                if r < 150 and 0 < k < len(xy) - 1:
                    entered = True
                    if r < closest[0]:
                        (xa, ya), (xb, yb) = xy[k - 1], xy[k + 1]
                        v2 = ((xb - xa) ** 2 + (yb - ya) ** 2) / (2 * every * dt) ** 2
                        closest = (r, 0.5 * v2 - gm / r)
                if entered and r > 300 and closest[1] is not None:
                    if closest[1] > 0 and pid not in revolved:
                        flybys.add(pid)
                    entered, closest = False, (1e9, None)
        if tr["last"] < run["end"] and pid not in pair_parents:
            # The particle is gone: either next to a mass (captured) or past the canvas edge.
            # Its last sample is at most `every` steps before it went.
            x, y = xy[-1]
            near = [math.hypot(x - mx, y - my) for mx, my in masses[tr["last"]]]
            if min(near) < run["core"] + 40:
                captures.add(pid)
            else:
                exits.add(pid)
                assert x < 0 or y < 0 or x > run["w"] or y > run["h"], (pid, x, y, min(near))
    return revolved, flybys, captures, exits, ids


@pytest.mark.req("R-F-37")
def test_particles_orbit_swing_past_and_are_sometimes_captured(probe):
    run = probe["sim"]["orbits"]
    revolved, flybys, captures, exits, ids = _orbit_events(run)
    assert len(revolved) >= 1, "no bound orbit with a full revolution"
    assert len(flybys) >= 1, "no unbound flyby"
    assert len(captures) >= 1, "no capture"
    assert len(captures) < ids / 2, "captured particles must be a minority"


@pytest.mark.req("R-F-39")
def test_grid_bends_around_each_mass_and_is_straight_far_away(probe):
    lens = probe["sim"]["lens"]
    mx, my = lens["mass"]
    E = lens["E"]
    by_angle = defaultdict(list)
    for x, y, X, Y in lens["samples"]:
        dx, dy = X - x, Y - y
        ux, uy = x - mx, y - my
        b = math.hypot(ux, uy)
        d = math.hypot(dx, dy)
        assert abs(dx * uy - dy * ux) <= 1e-9 * (d * b + 1)        # along the line to the mass
        if d > 0:
            assert dx * ux + dy * uy > 0                            # pushed around it, as by a lens
        if b >= 600:
            assert d < 0.1, (b, d)
        th = round(math.atan2(uy, ux), 6)
        by_angle[th].append((b, d))
    for th, rows in by_angle.items():
        rows.sort()
        far = [d for b, d in rows if b >= E]
        assert all(a >= c for a, c in zip(far, far[1:])), (th, rows)   # falls with distance
        assert rows[0][1] > 5                                           # and is strong next to it


def _pairs(probe):
    pr = probe["sim"]["pairs"]
    by_parent = defaultdict(list)
    for t in pr["tracks"]:
        by_parent[t["parent"]].append(t)
    return pr, by_parent


@pytest.mark.req("R-F-40")
def test_a_point_splits_into_a_pair_of_tracks(probe):
    pr, by_parent = _pairs(probe)
    assert len(by_parent) >= 3 and pr["pair_count"] == len(by_parent)
    assert pr["parents_alive_at_end"] == []
    for parent, tracks in by_parent.items():
        assert len(tracks) == 2, parent
        a, b = tracks
        assert (a["x0"], a["y0"], a["born"]) == (b["x0"], b["y0"], b["born"]), parent   # shared origin
        last = pr["parent_last"][str(parent)]
        assert last is not None and last[2] == a["born"] - 1, parent                     # the point ends there
        assert math.hypot(last[0] - a["x0"], last[1] - a["y0"]) < 12, parent              # one step away


def _signed_curvature(pts):
    xy = [(pts[i], pts[i + 1]) for i in range(0, len(pts), 2)]
    total = 0.0
    for (x0, y0), (x1, y1), (x2, y2) in zip(xy, xy[1:], xy[2:]):
        total += (x1 - x0) * (y2 - y1) - (y1 - y0) * (x2 - x1)
    return total


@pytest.mark.req("R-F-41")
def test_pair_tracks_curl_in_opposite_directions(probe):
    _pr, by_parent = _pairs(probe)
    handed = set()
    for parent, (a, b) in by_parent.items():
        assert {a["q"], b["q"]} == {1, -1}
        ka, kb = _signed_curvature(a["pts"]), _signed_curvature(b["pts"])
        assert ka * kb < 0, (parent, ka, kb)
        handed.add((ka > 0) == (a["q"] > 0))
    assert len(handed) == 1        # one field: the same charge always curls the same way


def _rise_then_fall(values) -> int:
    """Index of the single peak of a sequence that never falls before it and never rises after
    it; fails the test otherwise."""
    peak = max(range(len(values)), key=lambda i: values[i])
    assert all(x <= y for x, y in zip(values[:peak], values[1:peak + 1])), values
    assert all(x >= y for x, y in zip(values[peak:], values[peak + 1:])), values
    return peak


@pytest.mark.req("R-F-42")
def test_pair_tracks_fade_and_are_removed(probe):
    pr, by_parent = _pairs(probe)
    life_steps = pr["life"] / pr["dt"]
    fade_in = probe["sim"]["constants"]["PAIR_IN"]
    assert pr["alpha_at_life"] == 0
    # A track fades in over its first PAIR_IN seconds (DC-05), then fades out to zero at its
    # lifetime: one rise, then never brighter again.
    ta = probe["sim"]["track_alpha"]
    assert ta[0][1] == 0 and ta[-1][1] == 0
    peak = _rise_then_fall([a for _age, a in ta])
    assert 0 < ta[peak][0] <= fade_in + 1e-9 and ta[peak][1] > 0.5
    for tracks in by_parent.values():
        for t in tracks:
            _rise_then_fall(t["alpha"])
            if t["born"] + life_steps + 2 < pr["end"]:
                assert t["last"] - t["born"] + 1 <= life_steps + 1      # gone after its lifetime
                assert t["alpha"][0] < max(t["alpha"])                  # and it faded in


@pytest.mark.req("R-F-43")
def test_ripples_are_circles_that_grow_and_decay(probe):
    rp = probe["sim"]["ripple"]
    series = rp["series"]
    assert len(series) >= 15
    for (t0, r0, a0), (t1, r1, a1) in zip(series, series[1:]):
        assert t1 > t0 and r1 > r0 and a1 < a0
    for offset, row in rp["circle"]:
        assert all(close(v, row[0], rel=1e-9, abs_=1e-12) for v in row), offset
    assert max(abs(row[0]) for _, row in rp["circle"]) > 0.02      # and the ring is still there


@pytest.mark.req("R-F-44")
def test_overlapping_ripples_add_as_signed_waves(probe):
    sp = probe["sim"]["superposition"]
    reinforce = cancel = 0
    for x, y, w0, w1, f in sp["samples"]:
        assert close(f, w0 + w1, rel=1e-12, abs_=1e-12)
        if abs(w0) > 0.1 and abs(w1) > 0.1:
            if w0 * w1 > 0 and abs(f) > max(abs(w0), abs(w1)):
                reinforce += 1
            if w0 * w1 < 0 and abs(f) < min(abs(w0), abs(w1)):
                cancel += 1
    assert reinforce > 0 and cancel > 0, (reinforce, cancel)
    # The drawn ripples are the sum, not two strokes: overlapping waves add dots neither draws
    # alone and erase dots each would draw alone.
    r = sp["render"]
    assert r["only_in_both"] > 0 and r["dropped_in_both"] > 0, r


@pytest.mark.req("R-F-45")
def test_particles_bend_towards_the_pointer(probe):
    cmp = probe["sim"]["pointer"]["compare"]
    assert len(cmp) >= 5
    closer = sum(1 for _id, _d0, da, db in cmp if db < da)
    assert closer > len(cmp) / 2
    assert sum(db for *_, db in cmp) < sum(da for *_, da, _db in cmp)


@pytest.mark.req("R-F-46")
def test_a_click_or_a_tap_sends_a_ripple_from_that_point(probe):
    for kind in ("mouse", "touch"):
        c = probe["click"][kind]
        px, py = c["point"]
        assert len(c["ripples"]) > c["before"], kind
        at = [r for r in c["ripples"] if abs(r["x"] - px) < 1 and abs(r["y"] - py) < 1]
        assert len(at) == 1 and at[0]["a"] == 1, (kind, c["ripples"])
        # Visible in the next frames: the ripple layer draws its ring around the point.
        assert c["ring"]["at_point"] == 1, (kind, c["ring"])
        assert c["ring"]["radius"] > 20 and c["ring"]["near"] > 20, (kind, c["ring"])
