"""S3, it is fast: page weight, script size, frame time, pausing; plus the engineering limits of
brief section 7 (DPR cap, particle scaling, load shedding, deterministic frames)."""
from __future__ import annotations

import re

import pytest
from landingcheck import VARIANTS, VIEWPORTS, all_loads

PAGE_BUDGET = 350_000      # bytes, decoded (R-F-61 strict reading)
SCRIPT_BUDGET = 20_000     # bytes after gzip at the default level (R-F-60)
FRAME_BUDGET_MS = 16.7


@pytest.mark.req("R-F-61", "R-F-50")
@pytest.mark.S3
def test_landing_loads_at_most_350_kB(probe):
    for key, rep in all_loads(probe):
        assert rep["weight"] <= PAGE_BUDGET, (key, rep["weight"])
        assert None not in [r["bytes"] for r in rep["requests"]], key
        doc = rep["requests"][0]
        assert doc["type"] == "document" and doc["url"].split("?")[0] == "/", key


@pytest.mark.req("R-F-60")
@pytest.mark.S3
def test_script_is_at_most_20_kB_gzipped(probe):
    s = probe["script"]
    assert s["gzip6"] <= SCRIPT_BUDGET and s["gzip9"] <= SCRIPT_BUDGET, s


@pytest.mark.req("R-F-57")
@pytest.mark.S3
def test_the_landing_loads_exactly_one_script(probe):
    for key, rep in probe["loads"].items():
        scripts = [r for r in rep["requests"] if r["type"] == "script"]
        assert [r["url"] for r in scripts] == ["/assets/field.js"], key
        assert len(rep["layout"]["scripts"]) == 1, key


@pytest.mark.req("R-F-62")
@pytest.mark.S3
def test_no_formula_library_is_requested(probe):
    for key, rep in all_loads(probe):
        for r in rep["requests"]:
            assert not re.search(r"katex|mathjax", r["url"], re.I), (key, r["url"])


@pytest.mark.req("R-F-48")
@pytest.mark.S3
def test_script_does_not_block_rendering(probe):
    for key, rep in probe["loads"].items():
        assert rep["layout"]["scripts"] == [{"src": "./assets/field.js", "defer": True, "async": False, "type": ""}], key


@pytest.mark.req("R-F-63", "R-F-50", "R-D-80")
@pytest.mark.S3
def test_p95_frame_time_under_16_7_ms_at_1440x900_dpr_2(probe):
    for v in VARIANTS:
        ft = probe["frame_time"][v]
        assert ft["viewport"] == [1440, 900] and ft["dpr"] == 2, v
        assert len(ft["work_samples"]) == ft["frames"] >= 300, v
        # Work of a frame including the canvas raster (flushed by the harness).
        assert ft["work_ms"]["p95"] < FRAME_BUDGET_MS, (v, ft["work_ms"])
        # The same at the display's own rate: at most 5 % of frames arrive late.
        assert ft["interval_ms"]["late_share"] <= 0.05, (v, ft["interval_ms"])
        # Not bought by shedding particles inside the window.
        assert ft["shed"] == [0, 0] and ft["interval_shed"] == 0, v
        assert ft["particles"][0] == ft["particles"][1] > 0, v
        assert ft["pass"] is True, v


@pytest.mark.req("R-F-68")
@pytest.mark.S3
def test_animation_pauses_while_the_tab_is_hidden(probe):
    h = probe["pause"]["hidden"]
    f0, f1, f2, f3 = h["frames"]
    assert f1 == f2, h                    # no frame drawn while hidden
    assert h["running"][:2] == [False, False]
    assert f3 > f2 and h["running"][2] is True, h   # and drawing resumes
    assert h["browser_raf_while_hidden"] == 5        # the browser kept offering frames: the pause is the script's


@pytest.mark.req("R-F-67", "R-D-76")
@pytest.mark.S3
def test_animation_pauses_when_the_hero_is_scrolled_away(probe):
    o = probe["pause"]["offscreen"]
    f0, f1, f2, f3 = o["frames"]
    assert f1 == f2 and o["running"][:2] == [False, False], o
    assert f3 > f2 and o["running"][2] is True, o


@pytest.mark.req("R-F-64")
def test_device_pixel_ratio_is_capped_at_2(probe):
    for d, want in (("1", 1), ("2", 2), ("3", 2)):
        c = probe["dpr"][d]["canvas"]
        assert c["bw"] == round(c["cw"] * want) and c["bh"] == round(c["ch"] * want), (d, c)
        assert probe["dpr"][d]["stats"]["scale"] == want


@pytest.mark.req("R-F-65")
def test_particle_count_scales_with_canvas_area(probe):
    densities = []
    for v in VARIANTS:
        per = []
        for vp in VIEWPORTS:
            st = probe["loads"][f"{v}|{vp}"]["stats"]
            assert st["shed"] == 0, (v, vp)
            per.append((st["target"], st["w"] * st["h"]))
        rate = sum(t for t, _ in per) / sum(a for _, a in per)
        # The same particles per CSS px^2 on every viewport, within rounding to whole particles.
        for (t, a) in per:
            assert abs(t - rate * a) <= 1.0, (v, per)
        densities.append(rate)
    assert len(set(round(d, 7) for d in densities)) == 3   # each variant its own density


@pytest.mark.req("R-F-66")
def test_particle_count_drops_under_load(probe):
    s = probe["shed"]
    assert s["before"]["shed"] == 0 and s["before"]["particles"] == s["before"]["target"]
    assert s["after"]["shed"] >= 1, s
    assert s["after"]["particles"] < s["before"]["particles"], s


@pytest.mark.req("R-F-74")
def test_seed_and_freeze_give_the_same_pixels_independent_of_speed(probe):
    f = probe["freeze"]
    base = f["orbits_s7_f600"]
    assert base["stats"]["mode"] == "freeze" and base["stats"]["steps"] == 600 and base["stats"]["frames"] == 1
    assert base["inked"] > 1000
    assert f["orbits_s7_f600_again"]["hash"] == base["hash"]          # two loads, identical bytes
    assert base["hash_later"] == base["hash"]                         # and it stops
    assert f["orbits_s8_f600"]["hash"] != base["hash"]                # another seed, another frame
    assert f["orbits_s7_f600_cpu6"]["hash"] == base["hash"]           # a CPU six times slower changes nothing
    assert f["orbits_s7_f600_cpu6"]["stats"]["steps"] == 600
