"""S2, the landing delivers: measured in headless Chromium by tools/dev/shoot.py (fixture `probe`).

Three viewports (390x844, 1440x900, 1920x1080) and the three background variants. A missing
browser fails the `probe` fixture and with it every test here."""
from __future__ import annotations

import json
from pathlib import Path

import fixture_data as fd
import pytest
from landingcheck import SECTION_ORDER, TOKENS, VARIANTS, VIEWPORTS, all_loads, critic_default, rgb
from sitecheck import BASE_URL

AGENT_LINE = f"Read {BASE_URL}join.txt and follow it."


@pytest.mark.req("R-F-78")
@pytest.mark.S2
def test_screenshots_at_three_viewports_for_every_variant(probe):
    assert sorted(probe["loads"]) == sorted(f"{v}|{vp}" for v in VARIANTS for vp in VIEWPORTS)
    for key, rep in probe["loads"].items():
        shot = Path(rep["screenshot"])
        data = shot.read_bytes()
        assert data[:8] == b"\x89PNG\r\n\x1a\n", key
        w, h = int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
        assert f"{w}x{h}" == key.split("|")[1], key
        assert len(data) > 10_000, key


@pytest.mark.req("R-F-77", "R-D-73")
@pytest.mark.S2
def test_canvas_animates_between_two_frames(probe):
    for key, rep in probe["loads"].items():
        a = rep["animates"]
        assert a["hash0"] != a["hash1"], key
        assert min(a["inked"]) > 1000, key
        assert rep["stats_after"]["frames"] > rep["stats"]["frames"], key
        assert rep["stats"]["mode"] == "live", key


@pytest.mark.req("R-F-69", "R-F-70", "R-D-77")
@pytest.mark.S2
def test_reduced_motion_gives_one_still_seeded_frame(probe):
    red = probe["reduced"]
    for v in list(VARIANTS) + ["default"]:
        one, two = red[f"{v}|1"], red[f"{v}|2"]
        # Pointer moves and a click over the hero change nothing, and nothing is drawn again.
        for r in (one, two):
            assert r["hash0"] == r["hash1"], v
            assert r["inked"] > 1000, v
            assert r["stats0"]["mode"] == "still" and r["stats1"]["frames"] == r["stats0"]["frames"] == 1, v
            assert r["stats1"]["running"] is False, v
            assert r["errors"] == [], v
        # Seeded: two loads give byte-identical pixels.
        assert one["hash0"] == two["hash0"], v
    assert red["default|1"]["hash0"] == red[f"{critic_default()}|1"]["hash0"]


@pytest.mark.req("R-F-73", "R-F-28", "R-D-33", "R-D-78")
@pytest.mark.S2
def test_page_is_complete_with_javascript_off(probe, rich):
    counts = json.loads((fd.DATA / "problems.json").read_bytes())["counts"]
    html = rich[0].text("index.html")
    for vp, rep in probe["jsoff"].items():
        lay = rep["layout"]
        assert lay["order"] == SECTION_ORDER, vp
        assert lay["counts"] == {k: str(counts[k]) for k in ("families", "instances", "catalog_published")}, vp
        assert lay["recent_items"] == html.count("<li data-event") > 0, vp
        assert lay["preview_rows"] == html.count("<li data-row") > 0, vp
        assert lay["tiles"] == 6 and lay["preview_cards"] == 5, vp
        assert lay["loading"] == 0, vp
        assert lay["agent_line"] == AGENT_LINE and lay["agent_user_select"] not in ("none", None), vp
        assert lay["copy_hidden"] is True, vp      # no dead control without the script
        assert lay["canvas"]["children"] == 0 and lay["canvas"]["text"] == "", vp
        assert all(r["status"] == 200 for r in rep["requests"]), vp
        assert not [r for r in rep["requests"] if r["type"] == "script"], vp


@pytest.mark.req("R-F-75")
@pytest.mark.S2
def test_no_console_errors(probe):
    for key, rep in all_loads(probe):
        assert rep["console_errors"] == [], key
    for key, rep in probe["freeze"].items():
        assert rep.get("errors", []) == [], key
    for key, rep in probe["reduced"].items():
        assert rep["errors"] == [], key
    assert probe["copy"]["errors"] == []


@pytest.mark.req("R-F-76", "R-F-13")
@pytest.mark.S2
def test_no_third_party_requests(probe):
    for key, rep in all_loads(probe):
        assert rep["third_party"] == [], key
        assert rep["requests"], key
        for r in rep["requests"]:
            assert r["url"].startswith("/"), (key, r["url"])
        fonts = [r for r in rep["requests"] if r["type"] == "font"]
        if key.startswith("js|") or key.startswith("nojs|"):
            assert {r["url"].rsplit("/", 1)[1] for r in fonts} == {
                "ibm-plex-sans-latin-400-normal.woff2", "ibm-plex-sans-latin-600-normal.woff2",
                "ibm-plex-mono-latin-400-normal.woff2"}, key


@pytest.mark.req("R-F-06", "R-D-79")
@pytest.mark.S2
def test_every_visible_text_reaches_aa_contrast(probe):
    for key, rep in all_loads(probe):
        assert len(rep["contrast"]) > 60, key
        bad = [c for c in rep["contrast"] if c["ratio"] < c["need"]]
        assert bad == [], (key, bad[:5])
    # The hero text really sits on paper: the canvas is blank inside every text box (R-F-31).
    for key, rep in probe["loads"].items():
        assert all(v == 0 for frame in rep["animates"]["inside"] for v in frame.values()), key


@pytest.mark.req("R-F-01")
@pytest.mark.S2
def test_whole_hero_is_visible_without_scrolling(probe):
    for key, rep in all_loads(probe):
        lay = rep["layout"]
        assert lay["scroll_y"] == 0
        for name, b in lay["boxes"].items():
            assert b[0] >= 0 and b[1] >= 0 and b[2] <= lay["client"] and b[3] <= lay["vh"], (key, name, b)


@pytest.mark.req("R-F-24", "R-F-18")
@pytest.mark.S2
def test_one_headline_one_supporting_line_and_three_counters(probe):
    for key, rep in all_loads(probe):
        lay = rep["layout"]
        assert lay["h1_count"] == 1, key
        assert lay["hero_lines"] == ["h1.", "p.hero-line", "div.agent-chip", "ul.hero-counts"], key
        assert list(lay["counts"]) == ["families", "instances", "catalog_published"], key


@pytest.mark.req("R-F-29")
@pytest.mark.S2
def test_hero_is_left_aligned_on_one_edge(probe):
    for key, rep in all_loads(probe):
        lefts = [b[0] for b in rep["layout"]["boxes"].values()]
        assert max(lefts) - min(lefts) <= 1, (key, lefts)
        assert max(lefts) < rep["layout"]["client"] / 2, key


@pytest.mark.req("R-F-30")
@pytest.mark.S2
def test_canvas_is_full_width_behind_the_hero(probe):
    for key, rep in all_loads(probe):
        lay = rep["layout"]
        c = lay["canvas"]
        assert c["cw"] == lay["client"] and c["box"][0] == 0, key
        # Inset 0 inside the hero: its padding box, i.e. all of it but the 1 px rule at its foot.
        assert c["box"][1] == lay["hero"][1] and 0 <= lay["hero"][3] - c["box"][3] <= 1, key
        assert c["ch"] == round(c["box"][3] - c["box"][1]), key
        assert lay["scroll_w"] == lay["client"], key      # and nothing scrolls sideways


@pytest.mark.req("R-F-31")
@pytest.mark.S2
def test_calm_zone_keeps_the_hero_text_clear(probe):
    calm = probe["calm_frozen"]
    assert len(calm) == 3 * 4 * 3
    for key, inside in calm.items():
        assert set(inside) == {"h1", "line", "chip", "counts"}, key
        assert all(v == 0 for v in inside.values()), (key, inside)
    for v, rep in probe["calm_pointer"].items():
        assert rep["pointer_set"] is True, v          # the pointer over the headline is a mass
        for frame in rep["samples"]:
            assert all(n == 0 for n in frame.values()), (v, frame)


@pytest.mark.req("R-F-27")
@pytest.mark.S2
def test_copy_control_puts_exactly_the_agent_line_on_the_clipboard(probe):
    c = probe["copy"]
    assert c["agent_line"] == AGENT_LINE
    assert c["clipboard"] == AGENT_LINE
    assert c["label_after"] == "Copied"


@pytest.mark.req("R-F-47")
@pytest.mark.S2
def test_canvas_takes_no_pointer_events_from_content(probe):
    c = probe["copy"]
    assert c["hit_copy"] is True and c["hit_link"] is True
    assert c["h1_hit"] == "H1"
    assert "Physics problems" in c["selected"]
    for key, rep in probe["loads"].items():
        assert rep["layout"]["canvas"]["pointer_events"] == "none", key


@pytest.mark.req("R-F-49")
@pytest.mark.S2
def test_each_bg_parameter_selects_its_variant_and_they_differ(probe):
    f = probe["freeze"]
    hashes = {v: f[f"{v}_s7_f600"]["hash"] for v in VARIANTS}
    assert len(set(hashes.values())) == 3
    for v in VARIANTS:
        assert f[f"{v}_s7_f600"]["stats"]["variant"] == v
    for key, rep in probe["loads"].items():
        assert rep["stats"]["variant"] == key.split("|")[0], key
    # An unknown value falls back to the default, names from Object.prototype included.
    for key in ("unknown_s7_f600", "proto_s7_f600", "ctor_s7_f600"):
        assert f[key]["hash"] == f["default_s7_f600"]["hash"], key
        assert f[key]["stats"]["variant"] == critic_default() and f[key]["errors"] == [], key


@pytest.mark.req("R-F-53")
@pytest.mark.S2
def test_default_variant_is_the_critics_first_choice(probe):
    first = critic_default()          # docs/build/evidence/landing/critic.yaml, `default`
    assert first in VARIANTS
    f = probe["freeze"]
    assert probe["sim"]["default"] == first
    assert f["default_s7_f600"]["stats"]["variant"] == first
    assert f["default_s7_f600"]["hash"] == f[f"{first}_s7_f600"]["hash"]


@pytest.mark.req("R-F-02", "R-D-71")
@pytest.mark.S2
def test_light_theme_paper_and_ink(probe):
    for key, rep in all_loads(probe):
        lay = rep["layout"]
        assert lay["body_bg"] == "rgb({}, {}, {})".format(*rgb(TOKENS["paper"])), key
        assert lay["body_color"] == "rgb({}, {}, {})".format(*rgb(TOKENS["ink"])), key


# ---------------------------------------------------------------------------
# Computed styles, fonts, accessibility, layout shift (unit rows of the landing slice)
# ---------------------------------------------------------------------------

@pytest.mark.req("R-F-07")
def test_non_text_contrast_of_focus_rings_and_controls(probe):
    rings = probe["loads"]["orbits|1440x900"]["focus"]
    assert len(rings) >= 20
    for r in rings:
        assert r["style"] != "none" and r["width"] >= 1, r
        assert r["token"] == "accent" and r["ratio"] >= 3, r
    assert any("copy" in r["el"] for r in rings)
    for key, rep in all_loads(probe):
        # No interactive element has a border: --line (R-F-08) cannot reach 3:1 on paper.
        assert [b for b in rep["style"]["borders"] if b["interactive"]] == [], key


@pytest.mark.req("R-F-08")
def test_every_rule_and_border_is_a_hairline_in_line(probe):
    for key, rep in all_loads(probe):
        borders = rep["style"]["borders"]
        assert borders, key
        for b in borders:
            assert b["width"] <= 1 and b["token"] == "line" and b["alpha"] == 1, (key, b)


@pytest.mark.req("R-F-09")
def test_every_link_and_button_uses_the_accent(probe):
    for key, rep in all_loads(probe):
        links = rep["style"]["links"]
        assert len(links) > 30, key
        for a in links:
            assert a["color"] == "accent" or a["background"] == "accent", (key, a)


@pytest.mark.req("R-F-10")
def test_every_dom_colour_comes_from_the_palette(probe):
    allowed = {"paper", "ink", "muted", "line", "accent"}
    for key, rep in all_loads(probe):
        bad = [c for c in rep["style"]["colours"] if c["token"] not in allowed]
        assert bad == [], (key, bad[:5])


@pytest.mark.req("R-F-11")
def test_energy_colour_never_reaches_the_dom(probe):
    for key, rep in all_loads(probe):
        assert [c for c in rep["style"]["colours"] if c["token"] == "energy"] == [], key
    # It is used inside the canvas: the pair tracks are drawn in it.
    layer = probe["sim"]["layers"]["tracks"]
    energy = rgb(TOKENS["energy"])
    assert layer["count"] > 0 and layer["colours"]
    for key in layer["colours"]:   # pixels with alpha >= 64, read from a float16 canvas, rounded to 8 bits
        c = tuple(map(int, key.split(",")))
        assert all(abs(c[i] - energy[i]) <= 4 for i in range(3)), key


@pytest.mark.req("R-F-12")
def test_at_most_two_font_families(probe):
    for key, rep in probe["loads"].items():
        f = rep["fonts"]
        assert {x["family"] for x in f["faces"]} == {"IBM Plex Sans", "IBM Plex Mono"}, key
        assert set(f["css"]) == {"IBM Plex Sans", "IBM Plex Mono"}, key


@pytest.mark.req("R-F-15", "R-F-16")
def test_text_in_the_grotesk_and_numbers_ids_agent_line_in_the_monospace(probe):
    for key, rep in probe["loads"].items():
        f = rep["fonts"]
        assert all(x["status"] == "loaded" for x in f["faces"]), (key, f["faces"])
        assert f["check"] == {"sans": True, "sans600": True, "mono": True}, key
        assert f["body"] == "IBM Plex Sans", key
        assert set(f["headings"]) == {"IBM Plex Sans"}, key
        assert set(f["mono"]["counters"]) == {"IBM Plex Mono"} and len(f["mono"]["counters"]) == 3, key
        assert f["mono"]["agent_line"] == ["IBM Plex Mono"], key
        assert f["mono"]["ids"] and set(f["mono"]["ids"]) == {"IBM Plex Mono"}, key


@pytest.mark.req("R-F-71", "R-D-75")
def test_canvas_is_hidden_from_assistive_technology(probe):
    ax = probe["loads"]["orbits|1440x900"]["ax"]
    assert ax["ignored"] == [True] and ax["exposed_in_full_tree"] == []
    for key, rep in all_loads(probe):
        c = rep["layout"]["canvas"]
        assert c["aria_hidden"] == "true" and c["tabindex"] is None and c["role"] is None, key
        assert c["position"] == "absolute", key


@pytest.mark.req("R-F-72")
def test_no_layout_shift_while_the_landing_loads(probe):
    for key, rep in all_loads(probe):
        assert rep["cls"]["cls"] == 0, (key, rep["cls"]["shifts"])
