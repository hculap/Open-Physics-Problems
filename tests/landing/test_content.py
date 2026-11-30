"""The landing's content, read from the built HTML (no browser): PRD "Landing and problem pages",
brief section 7. Every number is checked against the index the site was built from."""
from __future__ import annotations

import gzip
import html
import json
import re
from pathlib import Path

import build_site
import fixture_data as fd
import oppcore as o
import pytest
from landingcheck import HEADLINE, HERO_LINE, SECTION_ORDER, TOKENS, contrast, over, rgb, strip_js_comments
from sitecheck import BASE_URL, Doc

REPO = Path(__file__).resolve().parents[2]
TEMPLATE = REPO / "site" / "templates" / "landing.html"
CSS = REPO / "site" / "assets" / "site.css"
FIELD_JS = REPO / "site" / "assets" / "field.js"


def text_of(fragment: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


def section(doc: Doc, sid: str) -> str:
    raw = doc.section(sid)
    assert raw is not None, f"no <section id={sid!r}>"
    return raw


def landing(site) -> Doc:
    return site.doc("index.html")


def index_json(name: str) -> dict:
    return json.loads((fd.DATA / name).read_bytes())


# ---------------------------------------------------------------------------
# Hero
# ---------------------------------------------------------------------------

@pytest.mark.req("R-D-27", "R-F-24", "R-F-25")
@pytest.mark.S2
def test_hero_has_the_prd_headline_and_one_supporting_line(rich):
    doc = landing(rich[0])
    hero = section(doc, "hero")
    assert len(re.findall(r"<h1\b", doc.raw)) == 1
    assert text_of(re.search(r"<h1[^>]*>(.*?)</h1>", hero, re.S).group(1)) == HEADLINE
    lines = re.findall(r'<p class="hero-line"[^>]*>(.*?)</p>', hero, re.S)
    assert [text_of(x) for x in lines] == [HERO_LINE]
    # The hero holds the headline, the line, the chip and the counters, and nothing else.
    inner = re.search(r'<div class="wrap hero-inner">(.*)</div>\s*$', hero, re.S).group(1)
    top = re.findall(r'^\s{4}<(\w+)[^>]*class="([^"]*)"|^\s{4}<(h1)\b', inner, re.M)
    assert [t[1] or t[2] for t in top] == ["h1", "hero-line", "agent-chip", "hero-counts"]


@pytest.mark.req("R-A-42", "R-D-32", "R-F-26")
def test_agent_line_names_the_deployed_join_txt_in_a_monospace_chip(rich):
    site = rich[0]
    hero = section(landing(site), "hero")
    chip = re.search(r'<div class="agent-chip"[^>]*>(.*?)</div>', hero, re.S).group(1)
    line = re.search(r'<code class="agent-line" data-agent-line>(.*?)</code>', chip, re.S).group(1)
    assert html.unescape(line) == f"Read {BASE_URL}join.txt and follow it."
    # <domain> is the address that serves /join.txt: the site root of that same build.
    assert "join.txt" in site.files and site.files["join.txt"] == fd.AGENTS_MD.encode("utf-8")
    # The copy control is a real button, hidden until the script enables it.
    assert re.search(r'<button type="button" class="copy" data-copy hidden>Copy</button>', chip)


@pytest.mark.req("R-D-28", "R-D-29", "R-D-30", "R-E-172")
@pytest.mark.S2
def test_hero_counters_are_the_index_counts_with_families_and_instances_apart(rich):
    counts = index_json("problems.json")["counts"]
    hero = section(landing(rich[0]), "hero")
    shown = re.findall(r'<span class="n" data-count="([a-z_]+)">(\d+)</span>', hero)
    assert [k for k, _ in shown] == ["families", "instances", "catalog_published"]
    for key, value in shown:
        assert int(value) == counts[key], key
    # Families and instances are separate counters, each with its own label.
    items = re.findall(r"<li>(.*?)</li>", re.search(r'<ul class="hero-counts".*?</ul>', hero, re.S).group(0), re.S)
    assert [text_of(i) for i in items] == [f"{counts['families']} families", f"{counts['instances']} instances",
                                           f"{counts['catalog_published']} published catalog entries"]


# ---------------------------------------------------------------------------
# Sections and their order
# ---------------------------------------------------------------------------

@pytest.mark.req("R-D-26", "R-F-79")
@pytest.mark.S2
def test_sections_follow_the_prd_order(rich, empty):
    for site in (rich[0], empty[0]):
        raw = landing(site).raw
        ids = re.findall(r'<section class="(?:hero|band)" id="([a-z-]+)"', raw)
        assert ids == SECTION_ORDER[:-1]
        assert raw.index('id="add"') < raw.index('<footer class="site-footer">')
        assert raw.index("</main>") < raw.index('<footer class="site-footer">')


@pytest.mark.req("R-D-34", "R-D-35", "R-F-22", "R-F-80")
@pytest.mark.S2
def test_six_group_tiles_with_real_family_and_instance_counts(rich, empty):
    for site, groups in ((rich[0], index_json("problems.json")["groups"]),
                         (empty[0], json.loads((empty[1] / "problems.json").read_bytes())["groups"])):
        raw = section(landing(site), "groups")
        tiles = re.findall(r'<li class="tile" data-group="([a-z-]+)">(.*?)</li>', raw, re.S)
        assert [t[0] for t in tiles] == list(o.GROUPS)
        titles = [text_of(re.search(r"<h3>(.*?)</h3>", body, re.S).group(1)) for _, body in tiles]
        assert titles == ["Open · record", "Open · object", "Open · theorem", "Known result · formalize",
                          "Open · not yet verifiable", "Warm-up"]
        by_id = {g["id"]: g for g in groups}
        for gid, body in tiles:
            fam = re.search(rf'data-group-families="{gid}">(\d+)<', body).group(1)
            inst = re.search(rf'data-group-instances="{gid}">(\d+)<', body).group(1)
            assert (int(fam), int(inst)) == (by_id[gid]["families"], by_id[gid]["instances"]), gid
            assert re.search(rf'href="\./problems/#group-{gid}"', body)


@pytest.mark.req("R-D-36", "R-F-22", "R-F-80")
@pytest.mark.S2
def test_all_ten_fields_follow_the_tiles_with_published_instance_counts(rich):
    problems = index_json("problems.json")["problems"]
    raw = section(landing(rich[0]), "groups")
    assert raw.index('class="tiles"') < raw.index('class="fields"')
    fields = re.findall(r'<li data-field="([a-z-]+)"><span class="field-name">([^<]+)</span> '
                        r'<span class="n" data-field-count="\1">(\d+)</span></li>', raw)
    assert [f for f, _, _ in fields] == list(build_site.FIELD_LABELS)
    assert len(fields) == 10
    for fid, label, n in fields:
        assert label == build_site.FIELD_LABELS[fid]
        assert int(n) == sum(1 for p in problems if fid in p["fields"]), fid
    assert {fid: int(n) for fid, _, n in fields}["classical-mechanics"] == 5


@pytest.mark.req("R-D-37", "R-F-81")
@pytest.mark.S2
def test_how_it_works_has_three_steps_in_order(rich):
    raw = section(landing(rich[0]), "how")
    steps = re.findall(r'<li data-step="([a-z]+)">\s*<h3>(.*?)</h3>', raw, re.S)
    assert steps == [("pick", "Pick a problem"), ("verify", "Verify locally"), ("pr", "Open a PR")]
    # The commands named are the CLI's own: each is a usage line of tools/opp.py.
    usage = (REPO / "tools" / "opp.py").read_text(encoding="utf-8")
    for cmd, line in (("opp list", "uv run tools/opp.py list "),
                      ("opp show &lt;id&gt;", "uv run tools/opp.py show <id> "),
                      ("opp verify &lt;id&gt; &lt;file&gt;", "uv run tools/opp.py verify [<id>] <file> "),
                      ("opp submit &lt;id&gt; &lt;file&gt;", "uv run tools/opp.py submit [<id>] <file> ")):
        assert f"<code>{cmd}</code>" in raw, cmd
        assert line in usage, line
    # submit prints the commands and runs them only with --run (tools/opp.py docstring).
    assert "runs them only with `--run`" in usage and "<code>--run</code>" in raw
    assert "tools/opp.py" in raw


@pytest.mark.req("R-D-38", "R-D-39", "R-F-20")
def test_recent_results_lists_accepted_results_and_claims_pending_review(rich):
    events = index_json("leaderboard.json")["events"]
    raw = section(landing(rich[0]), "recent")
    accepted_col = re.search(r'<div class="col" data-recent="accepted">(.*?)</div>', raw, re.S).group(1)
    pending_col = re.search(r'<div class="col" data-recent="pending">(.*?)</div>', raw, re.S).group(1)

    def published(e):
        return not e["id"].startswith("selftest/")

    want_acc = [e for e in events if e["type"] in ("record", "result", "formalized", "resolved") and published(e)][:6]
    want_pend = [e for e in events if e["type"] == "pending-review" and published(e)][:6]
    got_acc = re.findall(r'<li data-event="([a-z-]+)"><span class="when">([^<]+)</span>.*?<code>([^<]+)</code>', accepted_col, re.S)
    got_pend = re.findall(r'<li data-event="([a-z-]+)"><span class="when">([^<]+)</span>.*?<code>([^<]+)</code>', pending_col, re.S)
    assert got_acc == [(e["type"], e["date"][:10], e["id"]) for e in want_acc]
    assert got_pend == [(e["type"], e["date"][:10], e["id"]) for e in want_pend]
    assert want_acc and want_pend
    # The warm-up result shows (R-C-150), the self-test event never does, nor anything not a result.
    assert "fixture-alpha/a-0003" in accepted_col
    assert "selftest" not in raw and "early" not in raw
    for kind in ("new-problem", "revoked", "audit"):
        assert f'data-event="{kind}"' not in raw
    # Pull requests awaiting review are on their own page, linked from here.
    assert 'href="./pending/"' in pending_col and "pending/index.html" in rich[0].files


@pytest.mark.req("R-D-40", "R-F-23", "R-F-20")
def test_empty_index_shows_zero_counters_and_plain_empty_states(empty):
    site, index = empty
    counts = json.loads((index / "problems.json").read_bytes())["counts"]
    doc = landing(site)
    hero = section(doc, "hero")
    shown = dict(re.findall(r'data-count="([a-z_]+)">(\d+)<', hero))
    assert shown == {k: str(counts[k]) for k in ("families", "instances", "catalog_published")} == \
        {"families": "0", "instances": "0", "catalog_published": "0"}
    recent = section(doc, "recent")
    assert "<li data-event" not in recent
    assert text_of(re.search(r'<p class="empty">(.*?)</p>', recent).group(1)) == "No results yet."
    assert "No claims pending review." in recent
    lb = section(doc, "leaderboard")
    assert "data-row" not in lb
    assert lb.count('<p class="empty">No entries yet.</p>') == 5
    groups = section(doc, "groups")
    assert re.findall(r'data-group-(?:families|instances)="[a-z-]+">(\d+)<', groups) == ["0"] * 12
    assert set(re.findall(r'data-field-count="[a-z-]+">(\d+)<', groups)) == {"0"}


@pytest.mark.req("R-F-23")
def test_no_template_number_where_data_belongs():
    """The only literal digits in landing.html's visible text are the section indices, 00 to 06."""
    src = TEMPLATE.read_text(encoding="utf-8")
    src = re.sub(r"\{#.*?#\}", "", src, flags=re.S)
    src = re.sub(r"\{\{.*?\}\}|\{%.*?%\}", "", src, flags=re.S)
    src = re.sub(r'<span class="idx">0[0-6]</span>', "", src)
    visible = re.sub(r"<[^>]+>", " ", src)
    assert not re.findall(r"\d", visible), re.findall(r".{0,30}\d.{0,30}", visible)


@pytest.mark.req("R-D-41", "R-D-42", "R-F-21", "R-F-82")
def test_leaderboard_preview_shows_the_top_three_of_every_view_and_links_it(rich):
    site, main = rich
    views = build_site.Site(build_site.load_main(main), build_site.load_index(fd.DATA), BASE_URL).leaderboard_views()
    raw = section(landing(site), "leaderboard")
    cards = re.findall(r'<li class="view-card" data-view="([a-z]+)">(.*?)</li>\s*(?=<li class="view-card"|</ul>)', raw, re.S)
    assert [c[0] for c in cards] == [v["id"] for v in views]
    lb_ids = set(re.findall(r'\bid="([^"]+)"', site.text("leaderboard/index.html")))
    for (vid, body), view in zip(cards, views):
        assert f'href="./leaderboard/#{vid}"' in body and vid in lb_ids, vid
        rows = re.findall(r'<li data-row="(\d)"><span class="who">([^<]+)</span>', body)
        n = 2 if vid == "agents" else 1
        assert [who for _, who in rows] == [" · ".join(str(c) for c in r[:n]) for r in view["rows"][:3]], vid
        assert len(rows) == min(3, len(view["rows"]))
    # The records view against leaderboard.json directly: logins and values.
    people = index_json("leaderboard.json")["people"]
    top = sorted((p for p in people if p["records_held"] or p["records_set"]),
                 key=lambda p: (-p["records_held"], -p["records_set"], p["login"]))[:3]
    body = dict(cards)["records"]
    for p in top:
        item = re.search(rf'<span class="who">{re.escape(p["login"])}</span>(.*?)</li>', body, re.S).group(1)
        assert f'<span class="n">{p["records_held"]}</span> records held (instances)' in item
        assert f'<span class="n">{p["records_set"]}</span> records set (instances)' in item
    # Curation shows what each person contributed, not a zero for the first column.
    cur = dict(cards)["curation"]
    assert re.search(r'fixture-verifier</span>\s*<span class="vals"><span class="v"><span class="n">2</span> verifiers', cur)


@pytest.mark.req("R-D-43", "R-D-44", "R-F-83")
@pytest.mark.S2
def test_two_tracks_and_the_no_verifier_rule(rich):
    raw = section(landing(rich[0]), "tracks")
    assert re.search(r'data-track="numeric">\s*<h3>Numeric</h3>', raw)
    assert re.search(r'data-track="formal">\s*<h3>Formal</h3>', raw)
    assert '<p class="rule" data-rule>No verifier, no submissions.</p>' in raw
    # The status of each track is the path policy's switch (fixture: numeric open, formal browse-only).
    assert 'data-track-status="open">Open for submissions.' in raw
    assert 'data-track-status="browse-only">Browse-only for now' in raw


@pytest.mark.req("R-D-45", "R-F-84")
@pytest.mark.S2
def test_add_section_covers_a_problem_a_verifier_and_a_lean_statement(rich):
    raw = section(landing(rich[0]), "add")
    assert re.findall(r'<li data-add="([a-z]+)"><h3>([^<]+)</h3>', raw) == [
        ("problem", "A problem"), ("verifier", "A verifier"), ("lean", "A Lean statement")]


@pytest.mark.req("R-D-46", "R-D-47", "R-D-48", "R-F-85")
@pytest.mark.S2
def test_footer_links_github_names_licenses_and_disclaims_affiliation(rich):
    raw = landing(rich[0]).raw
    footer = raw[raw.index('<footer class="site-footer">'):]
    assert f'href="https://github.com/{fd.SLUG}">GitHub repository</a>' in footer
    assert "Licenses:" in footer and "CC-BY-4.0" in footer and 'href="./assets/fonts/OFL-IBM-Plex-Sans.txt"' in footer
    assert "This site is not affiliated with the sources it lists problems from." in footer


@pytest.mark.req("R-E-175")
def test_wording_says_verifiable_slices_of_open_physics(rich):
    assert "verifiable slices of open physics" in text_of(section(landing(rich[0]), "groups"))


# ---------------------------------------------------------------------------
# The canvas and the script, statically
# ---------------------------------------------------------------------------

@pytest.mark.req("R-D-72", "R-D-75", "R-F-71")
def test_one_decorative_canvas_and_one_deferred_script(rich):
    doc = landing(rich[0])
    canvases = doc.all("canvas")
    assert len(canvases) == 1 and canvases[0].get("aria-hidden") == "true"
    assert "tabindex" not in canvases[0] and "role" not in canvases[0]
    assert re.search(r'<canvas class="field" data-field aria-hidden="true"></canvas>', doc.raw)
    scripts = doc.all("script")
    assert scripts == [{"src": "./assets/field.js", "defer": ""}]
    assert rich[0].files["assets/field.js"] == FIELD_JS.read_bytes()


@pytest.mark.req("R-F-58")
def test_field_script_is_dependency_free():
    code = strip_js_comments(FIELD_JS.read_text(encoding="utf-8"))
    for pattern in (r"\bimport\b", r"\brequire\s*\(", r"importScripts", r"\bfetch\s*\(", r"XMLHttpRequest",
                    r"\bWorker\s*\(", r"\beval\s*\(", r"\bFunction\s*\(", r"createElement\(\s*['\"]script",
                    r"https?:", r"//[a-z0-9.-]+\.[a-z]{2,}/", r"\.src\s*=", r"WebSocket", r"sendBeacon"):
        assert not re.search(pattern, code), pattern
    # Its only outside reach is the DOM of the landing page.
    assert code.lstrip().startswith("(function () {")


@pytest.mark.req("R-F-59")
def test_field_script_uses_canvas_2d_and_no_webgl():
    code = strip_js_comments(FIELD_JS.read_text(encoding="utf-8"))
    assert re.findall(r'getContext\("([^"]+)"', code) == ["2d"]
    assert "webgl" not in code.lower()


@pytest.mark.req("R-F-60")
@pytest.mark.S3
def test_field_script_is_at_most_20_kB_gzipped(rich):
    data = rich[0].files["assets/field.js"]
    assert len(gzip.compress(data, compresslevel=6, mtime=0)) <= 20_000
    assert len(gzip.compress(data, compresslevel=9, mtime=0)) <= 20_000


# ---------------------------------------------------------------------------
# Tokens, fonts
# ---------------------------------------------------------------------------

@pytest.mark.req("R-F-04")
def test_the_single_stylesheet_defines_the_six_tokens():
    css = CSS.read_text(encoding="utf-8")
    root = re.search(r":root\s*\{(.*?)\}", css, re.S).group(1)
    tokens = {k: v.upper() for k, v in re.findall(r"--([a-z]+):\s*(#[0-9A-Fa-f]{6})", root)}
    for name, value in TOKENS.items():
        assert tokens.get(name) == value, name
    assert len(re.findall(r":root\s*\{", css)) == 1


@pytest.mark.req("R-F-05")
def test_tokens_keep_their_start_values_and_text_pairs_reach_aa():
    """No token was adjusted (so DECISIONS.md needs no entry), and every text colour used on the
    landing reaches 4.5:1 on every background it sits on there: paper, and the chip tint
    (line at 50 % over paper)."""
    css = CSS.read_text(encoding="utf-8")
    root = re.search(r":root\s*\{(.*?)\}", css, re.S).group(1)
    assert {k: v.upper() for k, v in re.findall(r"--([a-z]+):\s*(#[0-9A-Fa-f]{6})", root) if k in TOKENS} == TOKENS
    chip = over(rgb(TOKENS["line"]), 0.5, rgb(TOKENS["paper"]))
    assert "background: rgb(228 226 220 / 0.5)" in css
    for fg in ("ink", "muted", "accent"):
        assert contrast(rgb(TOKENS[fg]), rgb(TOKENS["paper"])) >= 4.5, fg
        assert contrast(rgb(TOKENS[fg]), chip) >= 4.5, fg
    # The energy colour fails text AA on paper, which is why it never colours text.
    assert contrast(rgb(TOKENS["energy"]), rgb(TOKENS["paper"])) < 4.5


@pytest.mark.req("R-F-14", "R-F-12")
def test_two_self_hosted_font_families_with_their_licences(rich):
    css = CSS.read_text(encoding="utf-8")
    families = set(re.findall(r'@font-face\s*\{[^}]*font-family:\s*"([^"]+)"', css, re.S))
    assert families == {"IBM Plex Sans", "IBM Plex Mono"}
    files = rich[0].files
    for fam in ("Sans", "Mono"):
        lic = files[f"assets/fonts/OFL-IBM-Plex-{fam}.txt"].decode("utf-8")
        assert "SIL OPEN FONT LICENSE" in lic.upper()
    for url in re.findall(r'url\("([^"]+)"\)', css):
        assert not re.match(r"[a-z]+:|//", url), url
        assert f"assets/{url}" in files
    # The landing preloads exactly those files from its own origin.
    preloads = [a["href"] for a in landing(rich[0]).all("link") if a.get("rel") == "preload"]
    assert sorted(preloads) == sorted(f"./assets/{u}" for u in re.findall(r'url\("([^"]+)"\)', css))
