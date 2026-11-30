"""Landing polish: the design critic's defects DC-01 to DC-07 (docs/build/REVIEW.md,
docs/build/evidence/landing/critic.yaml), and the critic's ranking file itself (R-F-52, R-F-53).

The browser measurements come from the `probe` fixture (one real headless-Chromium run of
tools/dev/shoot.py check); the critic file and the evidence folder are read as committed."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from landingcheck import CRITIC, REPO, VARIANTS, critic, strip_js_comments
from sitecheck import BASE_URL

AGENT_LINE = f"Read {BASE_URL}join.txt and follow it."
EVIDENCE = CRITIC.parent
WIDTHS = ("320x640", "390x844", "768x1024", "1440x900", "1920x1080")


# ---------------------------------------------------------------------------
# DC-01, DC-06: the counters
# ---------------------------------------------------------------------------

@pytest.mark.req("R-F-18", "R-F-29")
@pytest.mark.S2
def test_counters_stay_on_one_row_at_every_width(probe):
    hero = probe["hero"]
    assert set(hero) == {f"{w}|{k}" for w in WIDTHS for k in ("index", "four-digit")}
    for key, r in hero.items():
        assert r["errors"] == [], key
        assert len(r["counters"]) == 3, key
        # One row of three, never two plus one; with four-digit counts too.
        assert r["row"] is True, (key, [c["box"] for c in r["counters"]])
        lefts = [c["box"][0] for c in r["counters"]]
        assert lefts == sorted(lefts) and len(set(lefts)) == 3, key
        assert all(c["n_lines"] == 1 for c in r["counters"]), key      # a numeral never wraps
        assert max(c["box"][2] for c in r["counters"]) <= r["client"], key
        assert r["scroll_w"] == r["client"], key                         # and the page never scrolls sideways


@pytest.mark.req("R-F-18", "R-F-09")
@pytest.mark.S2
def test_counters_are_all_links_with_larger_numerals(probe, rich):
    site = rich[0]
    for key, r in probe["hero"].items():
        hrefs = [c["href"] for c in r["counters"]]
        assert all(hrefs), (key, hrefs)                                  # all links, not one of three
        for href in hrefs:
            assert href.startswith("./") and href.endswith("/"), href
            assert (site.out / href[2:] / "index.html").is_file(), href  # and each leads to a page
        sizes = {c["n_px"] for c in r["counters"]}
        assert len(sizes) == 1, key                                      # the same treatment for all three
        width = int(key.split("x")[0])
        # Larger numerals: they were 24 px on a phone and 28 px elsewhere.
        assert sizes.pop() >= (32 if width < 640 else 36 if width < 1024 else 40), key


# ---------------------------------------------------------------------------
# DC-02: the agent line
# ---------------------------------------------------------------------------

@pytest.mark.req("R-F-26", "R-F-27")
@pytest.mark.S2
def test_agent_line_url_never_wraps_or_breaks(probe, rich):
    url = f"{BASE_URL}join.txt"
    assert "-" in url                     # the fixture's address has a hyphen to break at
    for key, r in probe["hero"].items():
        assert r["agent_line"] == AGENT_LINE and r["url"] == url, key
        assert r["invisible_chars"] is False, key      # no soft or non-breaking hyphen, no zero-width space
        assert r["url_lines"] == 1, key                # the URL is laid out on one line
        assert r["white_space"] == "nowrap", key
        if r["code_scroll_w"] > r["code_client_w"]:
            # Wider than the chip: the line scrolls sideways, and all of the URL can be seen.
            assert r["overflow_x"] in ("auto", "scroll"), key
            assert r["url_start_visible"] is True and r["url_end_reachable"] is True, key
        assert r["chip"][2] <= r["client"] and r["scroll_w"] == r["client"], key
    # The narrow widths really scroll; the wide ones show the whole line.
    for w in ("320x640", "390x844"):
        r = probe["hero"][f"{w}|index"]
        assert r["code_scroll_w"] > r["code_client_w"], w
    for w in ("768x1024", "1440x900", "1920x1080"):
        r = probe["hero"][f"{w}|index"]
        assert r["code_scroll_w"] == r["code_client_w"], w
    # The copied text is byte-identical to the agent line, and so is the page source.
    assert probe["copy"]["clipboard"].encode("utf-8") == AGENT_LINE.encode("utf-8")
    html = rich[0].text("index.html")
    m = re.search(r"<code class=\"agent-line\" data-agent-line>([^<]*)</code>", html)
    assert m and m.group(1).encode("utf-8") == AGENT_LINE.encode("utf-8")


# ---------------------------------------------------------------------------
# DC-03, DC-06: the calm zone
# ---------------------------------------------------------------------------

@pytest.mark.req("R-F-31")
@pytest.mark.S2
def test_grid_fades_smoothly_into_the_calm_zone(probe):
    fade = probe["fade"]
    assert set(fade) == {"390x844", "1440x900", "1920x1080"}
    for vp, f in fade.items():
        assert set(f["runs"]) == {f"{v}@{s}" for v in VARIANTS for s in (1, 2)}, vp
        for key, runs in f["runs"].items():
            active = [r for r in runs if r["full"] > 0]
            assert len(active) >= 8, (vp, key)
            for r in runs:
                # Monotone towards the text: never brighter again, and never ink after a gap.
                assert r["rise"] == 0 and r["resumes"] == 0, (vp, key, r)
            for r in active:
                assert r["first_zero"] > 0, (vp, key, r)          # it does reach zero before the box
                # No jump: one pixel never takes more than a quarter of the line's alpha (a hard
                # edge takes all of it); at least 2 units of 8-bit rounding are allowed.
                assert r["drop"] <= max(2, 0.25 * r["full"]), (vp, key, r)


def _notches(edges: list, side: str, tol: float = 1.0) -> list:
    """Rows where the zone's edge on one side ("left" or "right") is pulled in further than both
    the widest row above and the widest row below it: a notch. `edges` rows are [y, left, right]."""
    i, sign = (1, -1) if side == "left" else (2, +1)
    rows = [(e[0], sign * e[i]) for e in edges if e[i] is not None]
    out = []
    for i, (y, v) in enumerate(rows):
        above = max((w for _y, w in rows[:i]), default=None)
        below = max((w for _y, w in rows[i + 1:]), default=None)
        if above is not None and below is not None and v < min(above, below) - tol:
            out.append((y, sign * v))
    return out


@pytest.mark.req("R-F-31")
@pytest.mark.S2
def test_calm_zone_has_no_notch_and_no_gap_between_lines(probe):
    for vp, f in probe["fade"].items():
        edges = f["edges"]
        assert len(edges) >= f["h"] // 2, vp
        assert _notches(edges, "right") == [], vp
        assert _notches(edges, "left") == [], vp
        # From the top of the canvas to the last line of text, every row is calm somewhere: no
        # band of field reaches across between two lines of the hero.
        bottom = max(b[3] for b in f["boxes"])
        assert all(e[1] is not None for e in edges if e[0] <= bottom), vp


@pytest.mark.req("R-F-31")
@pytest.mark.S2
def test_no_field_above_the_headline(probe):
    above = probe["calm_above"]
    assert len(above) == 3 * 4 * 3
    for key, a in above.items():
        assert a["box"][3] > a["box"][1], key       # a real strip above the headline
        assert a["inked"] == 0, (key, a)


# ---------------------------------------------------------------------------
# DC-04: the lensed grid
# ---------------------------------------------------------------------------

@pytest.mark.req("R-F-39", "R-F-38")
def test_lensed_grid_never_kinks(probe):
    lens = probe["lens"]
    assert set(lens["random"]) == set(VARIANTS)
    for v, rows in lens["random"].items():
        assert len(rows) == 12 * 4, v
        for r in rows:
            assert r["joints"] > 500, (v, r["seed"], r["frame"])
            # A drawn grid line turns by at most 10 degrees from one piece to the next (it was up
            # to 83 degrees in lensing), and no drawn piece passes within one Einstein radius.
            assert r["max_turn"] <= 10, (v, r["seed"], r["frame"], r["max_turn"], r["worst"])
            assert min(r["clear"]) >= 1.0, (v, r["seed"], r["frame"], r["clear"])
    built = lens["constructed"]
    assert len(built) == len(VARIANTS) * 4 * 2
    for r in built:                      # a mass on a grid line, on a crossing, and just off them
        assert r["joints"] > 100, r["variant"]
        assert r["max_turn"] <= 10 and r["clear"][0] >= 1.0, (r["variant"], r["kind"], r["offset"], r["max_turn"], r["clear"])


# ---------------------------------------------------------------------------
# DC-05, DC-06: the pair tracks
# ---------------------------------------------------------------------------

@pytest.mark.req("R-F-40", "R-F-42")
def test_pair_tracks_fade_in_and_peak_below_point_nine(probe):
    C = probe["sim"]["constants"]
    assert C["PAIR_A"] < 0.9
    series = probe["pairs"]["drawn_alpha"]       # [age s, brightest drawn pixel, trackAlpha]
    alphas = [a for _age, a, _ta in series]
    peak = max(range(len(alphas)), key=lambda i: alphas[i])
    assert alphas[0] == 0 and alphas[-1] <= 8
    assert 0.2 <= series[peak][0] <= C["PAIR_IN"] + 0.25, series[peak]           # it fades in
    assert all(x <= y for x, y in zip(alphas[:peak], alphas[1:peak + 1])), alphas[:peak + 1]
    assert alphas[peak] <= round(C["PAIR_A"] * 255) + 2 < 0.9 * 255, alphas[peak]


@pytest.mark.req("R-F-40")
def test_pairs_come_about_every_five_seconds_in_tracks_and_curl_less_tightly(probe):
    pr = probe["pairs"]
    for geo in ("1440x900", "390x844"):
        t = pr[f"tracks|{geo}"]
        assert t["seconds"] >= 1200 and t["pairs"] >= 150, (geo, t)
        assert 4.0 <= t["mean_gap"] <= 6.5, (geo, t["mean_gap"])         # it was 2.5 s at 1440x900
    # The curl radius at birth (v / B): its median was 16.6 px in tracks at 1440x900.
    assert pr["tracks|1440x900"]["radius_median"] >= 25
    for key, r in pr.items():
        if key == "drawn_alpha":
            continue
        assert r["radius_min"] >= 10, (key, r["radius_min"])


@pytest.mark.req("R-F-40")
def test_pair_tracks_start_and_stay_inside_the_canvas(probe):
    for key, r in probe["pairs"].items():
        if key == "drawn_alpha":
            continue
        assert r["points"] > 10_000, key
        assert r["outside"] == 0, (key, r["outside"])     # none clipped at an edge
        assert r["min_edge"] >= 8, (key, r["min_edge"])
        assert r["start_edge_min"] >= 20, (key, r["start_edge_min"])


# ---------------------------------------------------------------------------
# R-F-52, R-F-53: the critic's ranking file
# ---------------------------------------------------------------------------

def _expand(pattern: str) -> list[str]:
    """Expand {a,b} alternatives and NN..MM zero-padded ranges, as the critic writes paths."""
    m = re.search(r"\{([^{}]*)\}", pattern)
    if m:
        return [x for alt in m.group(1).split(",") for x in _expand(pattern[:m.start()] + alt + pattern[m.end():])]
    m = re.search(r"(\d+)\.\.(\d+)", pattern)
    if m:
        width = len(m.group(1))
        return [x for i in range(int(m.group(1)), int(m.group(2)) + 1)
                for x in _expand(pattern[:m.start()] + f"{i:0{width}d}" + pattern[m.end():])]
    return [pattern]


CAPTURE = re.compile(r"(\*|orbits|tracks|lensing)/(\d+x\d+)(-rec-\d\d(?:\.\.\d\d)?)?(\.png|\.json|\.webm)?"
                     r"((?:\s*,\s*-\d\d(?:\.\.\d\d)?)*)")
FILE = re.compile(r"(?<![\w/.-])((?:[\w.-]+/)*[\w.-]+\.(?:json|png|webm|yaml|py|js|css|html))\b")


def _cited(text: str) -> list[Path]:
    """Every file a critic sentence cites: captures as <variant>/<w>x<h>[-rec-NN][.ext] (no
    extension means .png; `*` is every variant; ", -NN" continues the same capture), relative to
    the evidence folder; other file names relative to the evidence folder, the repository root
    or site/assets."""
    out: list[Path] = []
    for m in CAPTURE.finditer(text):
        variants = VARIANTS if m.group(1) == "*" else (m.group(1),)
        recs = [m.group(3)] if m.group(3) else [""]
        recs += ["-rec-" + c.strip(" ,-") for c in re.findall(r"-\d\d(?:\.\.\d\d)?", m.group(5) or "")]
        ext = m.group(4) or ".png"
        for v in variants:
            for rec in recs:
                out += [EVIDENCE / p for p in _expand(f"{v}/{m.group(2)}{rec}{ext}")]
    rest = CAPTURE.sub(" ", text)
    for name in FILE.findall(rest):
        bases = [EVIDENCE, REPO, REPO / "site" / "assets"]
        found = next((b / name for b in bases if (b / name).is_file()), None)
        out.append(found or EVIDENCE / name)
    return out


@pytest.mark.req("R-F-52", "R-F-53")
def test_critic_ranking_file_is_complete_and_its_first_choice_is_the_default():
    assert CRITIC.is_file()
    data = critic()
    ranking = data["ranking"]
    assert isinstance(ranking, list) and len(ranking) == 3 and sorted(ranking) == sorted(VARIANTS), ranking
    assert data["default"] == ranking[0]
    if "chosen_by" in data:           # human gate 7 confirmed the choice (D-037)
        assert isinstance(data["chosen_by"], str) and data["chosen_by"].strip()
    reasons = data["reasons"]
    assert set(reasons) == set(VARIANTS)
    for v in VARIANTS:
        assert isinstance(reasons[v], list) and reasons[v] and all(isinstance(x, str) and x.strip() for x in reasons[v]), v
    for name in ("defects", "evidence"):
        assert isinstance(data[name], list) and data[name] and all(isinstance(x, str) for x in data[name]), name
    # Every evidence entry, expanded, is a committed file.
    listed = [REPO / p for entry in data["evidence"] for p in _expand(entry)]
    assert len(listed) >= 1 + 3 * 3 * 8
    missing = [p.relative_to(REPO).as_posix() for p in listed if not p.is_file()]
    assert missing == [], missing
    # So is every capture or file a reason or a defect cites.
    cited = [p for text in [*data["defects"], *(x for v in VARIANTS for x in reasons[v])] for p in _cited(text)]
    assert len(cited) >= 30
    missing = sorted({p.as_posix() for p in cited if not p.is_file()})
    assert missing == [], missing
    # And the page ships the critic's first choice: field.js's default names it.
    src = strip_js_comments((REPO / "site" / "assets" / "field.js").read_text(encoding="utf-8"))
    m = re.findall(r"\bvar\s+DEFAULT_VARIANT\s*=\s*\"(\w+)\"\s*;", src)
    assert m == [data["default"]], m


# ---------------------------------------------------------------------------
# DC-07: the evidence for the variant choice
# ---------------------------------------------------------------------------

@pytest.mark.req("R-F-55")
def test_evidence_has_dpr_stills_and_ten_second_recordings_within_fifteen_megabytes():
    summary = json.loads((EVIDENCE / "summary.json").read_text(encoding="utf-8"))
    size = sum(f.stat().st_size for f in EVIDENCE.rglob("*") if f.is_file())
    assert size < 15_000_000, size
    st = summary["stills"]
    assert set(st["dprs"]) == {1, 2} and isinstance(st["seed"], int) and st["freeze"] > 0
    for v in VARIANTS:
        per = summary["variants"][v]
        assert set(per) == {"390x844", "1440x900", "1920x1080"}, v
        for vp, m in per.items():
            stills = m["stills"]
            assert len(stills) == 2, (v, vp)
            for dpr, path in zip((2, 1), stills):
                assert path == f"docs/build/evidence/landing/{v}/{vp}-dpr{dpr}-seed{st['seed']}-freeze{st['freeze']}.png"
                data = (REPO / path).read_bytes()
                assert data[:8] == b"\x89PNG\r\n\x1a\n", path
                w = int.from_bytes(data[16:20], "big")
                assert w == int(vp.split("x")[0]) * dpr, (path, w)          # really at that pixel ratio
            detail = json.loads((EVIDENCE / v / f"{vp}.json").read_text(encoding="utf-8"))
            for s in detail["stills"]:
                assert s["mode"] == "freeze" and s["variant"] == v and s["errors"] == [], (v, vp, s)
        vid = summary["videos"][v]
        path = REPO / vid["path"]
        assert vid["path"] == f"docs/build/evidence/landing/{v}/1440x900.webm"
        assert path.read_bytes()[:4] == b"\x1a\x45\xdf\xa3", v                # an EBML (webm) file
        assert vid["bytes"] == path.stat().st_size
        assert vid["duration_s"] >= 10 and vid["frame"] == [1440, 900], (v, vid)
        assert vid["mode"] == "live" and vid["frames_drawn"] > 300 and vid["errors"] == [], (v, vid)
        # Frame time was measured on a quiet machine.
        gate = per["1440x900"]["load_gate"]
        assert gate["load_before"][0] <= 4 and gate["load_after"][0] <= 4, (v, gate)
    # Section 00 "The idea" (D-042), shot on its own at each evidence width and DPR 2.
    idea = summary["idea"]
    assert [tuple(i["viewport"]) for i in idea] == [(390, 844), (1440, 900), (1920, 1080)], idea
    for i in idea:
        w, h = i["viewport"]
        assert i["path"] == f"docs/build/evidence/landing/idea/{w}x{h}-dpr2.png" and i["dpr"] == 2, i
        data = (REPO / i["path"]).read_bytes()
        assert data[:8] == b"\x89PNG\r\n\x1a\n" and int.from_bytes(data[16:20], "big") == w * 2, i["path"]
        assert i["errors"] == [] and i["probe"]["index"] == 1 and i["probe"]["kicker"] == "00 The idea", i
