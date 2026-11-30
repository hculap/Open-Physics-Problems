"""Static scans of the builder, the templates, the assets and the built site: no backend, no
Node, one stylesheet, a small table script, no third-party requests, English, careful wording,
and absolute URLs only from --base-url.
"""
from __future__ import annotations

import re
import tomllib
from pathlib import Path

import build_site
import fixture_data as fd
import pytest
from sitecheck import ABSOLUTE, Doc, target

REPO = Path(__file__).resolve().parents[2]
SITE = REPO / "site"
OWN_TEXT = [REPO / "tools/build_site.py", *sorted((SITE / "templates").glob("*.html")), SITE / "assets/tables.js"]


def _visible_site_text(site, rel: str) -> str:
    """Visible text of a built page without the statement (science text from main)."""
    raw = re.sub(r'<section id="statement" class="statement">.*?</section>', "", site.text(rel), flags=re.S)
    return Doc(raw).text


# ---------------------------------------------------------------------------
# Wording (PRD "What a result certifies")
# ---------------------------------------------------------------------------

BANNED = [r"\bsettled\b", r"\bglobal(ly)? (minimum|maximum|optimum|optimal)\b", r"\boptimal(ity)?\b",
          r"\boptimum\b", r"\bbest possible\b", r"\bproven? (the )?(best|optimal)\b", r"\bworld record\b"]


@pytest.mark.req("R-A-96", "R-A-97", "R-A-98", "R-A-155")
def test_wording_lint_on_every_built_page(built):
    for rel in built.pages():
        text = _visible_site_text(built, rel)
        for pat in BANNED:
            assert not re.search(pat, text, re.I), (rel, pat)
        for m in re.finditer(r"certified bound", text):
            assert text[max(0, m.start() - 6):m.start()] == "not a ", (rel, text[m.start() - 60:m.end()])
    assert "<h2>Recent results</h2>" in built.text("leaderboard/index.html")
    assert "A better value is an improved value, not a proof that no better one exists." in \
        built.doc("p/fixture-alpha/a-0001/index.html").text


@pytest.mark.req("R-A-97", "R-A-98")
def test_wording_lint_on_the_sources_of_the_site_text():
    for path in OWN_TEXT:
        text = path.read_text(encoding="utf-8")
        for pat in BANNED:
            assert not re.search(pat, text, re.I), (path.name, pat)


@pytest.mark.req("R-D-02", "R-F-88")
def test_every_page_is_english_with_lang_en(built):
    for rel in built.pages():
        raw = built.text(rel)
        assert re.search(r'<html lang="en">', raw), rel
        text = _visible_site_text(built, rel)
        stray = set(re.sub(r"[\x20-\x7e·—–›←’“”…↑↓]", "", text))
        assert not stray, (rel, stray)
    assert built.files["feed.xml"].decode("utf-8").isascii()


# ---------------------------------------------------------------------------
# No backend, no payments, no Node
# ---------------------------------------------------------------------------

STATIC_TYPES = (".html", ".css", ".js", ".json", ".xml", ".txt", ".zip", ".woff2")


@pytest.mark.req("R-A-10")
def test_the_site_is_static_files_with_no_backend(built):
    assert all(rel.endswith(STATIC_TYPES) for rel in built.files), \
        [rel for rel in built.files if not rel.endswith(STATIC_TYPES)]
    assert not [rel for rel in built.files if rel.split("/")[0] in ("netlify", "functions", "api", ".netlify")]
    assert not [rel for rel in built.files if rel in ("_redirects", "_headers", "netlify.toml")]
    for rel in built.pages():
        doc = built.doc(rel)
        for form in doc.all("form"):
            assert "action" not in form and "method" not in form, rel
    js = (SITE / "assets/tables.js").read_text()
    for api in ("fetch(", "XMLHttpRequest", "WebSocket", "EventSource", "sendBeacon", "navigator.", "localStorage"):
        assert api not in js, api
    src = (REPO / "tools/build_site.py").read_text()
    for server in ("http.server", "socketserver", "flask", "fastapi", "sqlite3", "wsgiref"):
        assert server not in src, server


@pytest.mark.req("R-D-282")
def test_no_payment_or_donation_flow(built):
    words = re.compile(r"\b(donat\w*|pay now|paypal|stripe|checkout|sponsor\w*|patreon|ko-fi|buy me|tip jar|"
                       r"credit card|bitcoin|wallet)\b", re.I)
    for rel in built.pages():
        assert not words.search(_visible_site_text(built, rel)), rel
        for href in built.doc(rel).links():
            assert not words.search(href), (rel, href)
    assert "this platform holds and pays out no money" in built.doc("p/fixture-alpha/a-0001/index.html").text


# Command use, not the word: npm/npx/yarn/pnpm anywhere, `node` with a script or a flag,
# bun/deno with a subcommand. ("pytest node ids" is prose and passes.)
NODE = re.compile(r"\b(npm|npx|yarn|pnpm)\b|\bnode\s+(-{1,2}[a-z]|\S+\.[cm]?js\b)|\b(bun|deno)\s+(run|install|x|add)\b")


@pytest.mark.req("R-D-67", "R-F-89")
def test_no_node_anywhere_in_build_workflows_or_tests():
    for name in ("package.json", "package-lock.json", "node_modules", "yarn.lock", "pnpm-lock.yaml"):
        assert not [p for p in REPO.rglob(name) if ".venv" not in p.parts and ".git" not in p.parts], name
    scanned = []
    for base in (".github", "tools", "site", "tests"):
        for p in (REPO / base).rglob("*"):
            if not p.is_file() or p.suffix not in (".py", ".yml", ".yaml", ".sh", ".toml", ".html", ".js", ".cfg") \
                    or p == Path(__file__) or "__pycache__" in p.parts:
                continue
            scanned.append(p)
            for n, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if "re.compile(" in line:
                    continue  # a deny-list pattern (as in test_s1_build.py) names these tools to forbid them
                assert not NODE.search(line), f"{p.relative_to(REPO)}:{n}: {line.strip()[:120]}"
    assert len(scanned) > 20


@pytest.mark.req("R-D-65", "R-D-66", "R-F-89")
def test_the_builder_is_python_with_jinja2_and_markdown_it_pinned_like_the_project():
    src = (REPO / "tools/build_site.py").read_text()
    assert "import jinja2" in src and "from markdown_it import MarkdownIt" in src
    header = re.search(r"(?ms)^# /// script\n(.*?)^# ///\n", src).group(1)
    pins = set(re.findall(r'"([A-Za-z0-9._-]+==[0-9][^"]*)"', header))
    dev = set(tomllib.loads((REPO / "pyproject.toml").read_text())["dependency-groups"]["dev"])
    assert {"jinja2==3.1.5", "markdown-it-py==3.0.0"} <= pins
    assert pins <= dev, pins - dev
    assert not re.search(r"^\s*(import|from)\s+judge", src, re.M), "the builder imports no judge module"


# ---------------------------------------------------------------------------
# Assets: one stylesheet, a small script, self-hosted fonts
# ---------------------------------------------------------------------------

@pytest.mark.req("R-D-70", "R-F-86")
def test_every_page_links_the_one_stylesheet_and_no_framework(built):
    css = [rel for rel in built.files if rel.endswith(".css")]
    assert css == ["assets/site.css"]
    for rel in built.pages():
        doc = built.doc(rel)
        sheets = [target(rel, a["href"])[0] for a in doc.all("link") if a.get("rel") == "stylesheet"]
        assert sheets == ["assets/site.css"], rel
        assert "<style" not in doc.raw and ' style="' not in doc.raw, rel
    text = built.files["assets/site.css"].decode()
    assert "@import" not in text
    for fw in ("bootstrap", "tailwind", "bulma", "foundation", "normalize.css", "pico"):
        assert fw not in text.lower(), fw


@pytest.mark.req("R-D-68", "R-B-80")
def test_table_script_is_small_plain_and_the_only_script(built):
    js = (SITE / "assets/tables.js").read_text()
    lines = len(js.splitlines())
    print(f"\ntables.js: {lines} lines")
    assert lines <= 150, "about 100 lines (soft)"
    for dep in ("import ", "require(", "http://", "https://", "jQuery", "$(", "//cdn", "eval(", "new Function"):
        assert dep not in js, dep
    # Two scripts exist: tables.js on the inner pages, and the landing's one script, field.js
    # (brief section 7, R-F-57), which only `/` loads.
    assert sorted(rel for rel in built.files if rel.endswith(".js")) == ["assets/field.js", "assets/tables.js"]
    for rel in built.pages():
        doc = built.doc(rel)
        scripts = doc.all("script")
        assert all(set(s) == {"src", "defer"} for s in scripts), rel
        allowed = "assets/field.js" if rel == "index.html" else "assets/tables.js"
        assert all(s["src"].endswith(allowed) for s in scripts), rel
        if rel == "index.html":
            assert len(scripts) == 1, "the landing loads exactly one script"
        assert not re.search(r"\son[a-z]+=", doc.raw), f"{rel}: inline event handler"
        assert "javascript:" not in doc.raw.lower(), rel


@pytest.mark.req("R-F-17")
def test_no_third_party_request_and_self_hosted_fonts(built):
    fetching = ("script", "img", "iframe", "source", "video", "audio", "embed", "object", "track", "input")
    for rel in built.pages():
        doc = built.doc(rel)
        for tag, a in doc.tags:
            if tag == "link" and a.get("rel") != "canonical":
                assert not ABSOLUTE.match(a["href"]), (rel, a)
            if tag in fetching:
                for key in ("src", "data", "srcset", "poster"):
                    assert key not in a or not ABSOLUTE.match(a[key]), (rel, tag, a)
        assert "fonts.googleapis" not in doc.raw and "fonts.gstatic" not in doc.raw, rel
        assert "<img" not in doc.raw and "<iframe" not in doc.raw, rel
    css = built.files["assets/site.css"].decode()
    urls = re.findall(r"url\(\s*['\"]?([^'\")]+)", css)
    assert urls and all(not ABSOLUTE.match(u) for u in urls)
    fonts = sorted(rel for rel in built.files if rel.startswith("assets/fonts/"))
    assert [f for f in fonts if f.endswith(".woff2")] == [
        "assets/fonts/ibm-plex-mono-latin-400-normal.woff2", "assets/fonts/ibm-plex-sans-latin-400-normal.woff2",
        "assets/fonts/ibm-plex-sans-latin-600-normal.woff2"]
    assert {"assets/fonts/OFL-IBM-Plex-Sans.txt", "assets/fonts/OFL-IBM-Plex-Mono.txt"} <= set(fonts)
    families = set(re.findall(r'font-family:\s*"([^"]+)"', css))
    assert families == {"IBM Plex Sans", "IBM Plex Mono"}, "two font families at most (brief section 7)"
    for f in fonts:
        if f.endswith(".woff2"):
            assert built.files[f][:4] == b"wOF2", f


@pytest.mark.req("R-F-87")
def test_no_canvas_and_no_background_script_off_the_landing(built):
    for rel in built.pages():
        if rel == "index.html":
            continue
        raw = built.text(rel)
        assert "<canvas" not in raw.lower(), rel
        assert "landing" not in " ".join(a.get("src", "") for a in built.doc(rel).all("script")), rel


# ---------------------------------------------------------------------------
# Base URL: relative links everywhere, absolute ones only from --base-url
# ---------------------------------------------------------------------------

def _self_urls(files: dict[str, bytes]) -> set[str]:
    out = set()
    for rel, data in files.items():
        if rel.endswith(".html"):
            out |= set(re.findall(r'(?:content|href)="(https?://[^"/]+/[^"]*)"', data.decode()))
            out |= set(re.findall(r"Read (https?://\S+) and follow it", data.decode()))
    return out


@pytest.mark.req("R-D-05")
def test_base_url_sets_every_absolute_self_url_and_nothing_else_changes(rich, tmp_path):
    a = build_site.build(rich[0], fd.DATA, tmp_path / "a", base_url="https://first.invalid/sub")
    b = build_site.build(rich[0], fd.DATA, tmp_path / "b", base_url="https://second.invalid/")
    none = build_site.build(rich[0], fd.DATA, tmp_path / "none")
    assert sorted(a) == sorted(b) == sorted(none)
    page = a["p/fixture-alpha/a-0001/index.html"].decode()
    assert "Read https://first.invalid/sub/join.txt and follow it. Work on fixture-alpha/a-0001." in page
    assert '<link rel="canonical" href="https://first.invalid/sub/p/fixture-alpha/a-0001/">' in page
    assert '<meta property="og:url" content="https://first.invalid/sub/p/fixture-alpha/a-0001/">' in page
    assert "Read https://second.invalid/join.txt and follow it." in b["index.html"].decode()
    nb = none["p/fixture-alpha/a-0001/index.html"].decode()
    assert "Read join.txt on this site and follow it. Work on fixture-alpha/a-0001." in nb
    assert "canonical" not in nb and "og:url" not in nb
    hosts_a = {re.match(r"https?://([^/]+)/", u).group(1) for u in _self_urls(a)}
    hosts_none = {re.match(r"https?://([^/]+)/", u).group(1) for u in _self_urls(none)}
    assert hosts_a - hosts_none == {"first.invalid"}, "only --base-url adds absolute self URLs"
    assert "openphysicsproblems.com" not in " ".join(hosts_a | hosts_none)
    for rel in a:
        if rel.endswith((".zip", ".woff2")) or rel.startswith("assets/"):
            assert a[rel] == b[rel], rel
        elif rel.endswith(".html"):
            norm = a[rel].decode().replace("https://first.invalid/sub/", "BASE/")
            assert norm == b[rel].decode().replace("https://second.invalid/", "BASE/"), rel


def _base_rules() -> list[tuple[str, str]]:
    """(selector, declarations) of site.css above the landing section, comments removed."""
    css = (SITE / "assets/site.css").read_text(encoding="utf-8")
    css = css.split("/* --- landing ---")[0]
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    css = re.sub(r"@media[^{]*\{((?:[^{}]*\{[^{}]*\})*)[^{}]*\}", r"\1", css)
    return [(sel.strip(), body) for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css)]


@pytest.mark.req("R-F-09")
def test_every_link_button_and_copy_control_uses_the_accent_on_the_inner_pages():
    """D-034 (e): one accent colour for links and actions on every page, not only the landing. Every
    base rule that colours a link, the brand, the nav or a button names --accent, and the landing
    section no longer carries its own override for the header."""
    acted = re.compile(r"(^|[\s,>+~])(a|button|\.brand|\.copy)(?=$|[\s,:.\[>+~])")
    seen = set()
    for sel, body in _base_rules():
        m = re.search(r"(?:^|;)\s*color\s*:\s*([^;]+)", body)
        if not m:
            continue
        for one in sel.split(","):
            if acted.search(one.strip()):
                seen.add(one.strip())
                assert m.group(1).strip() == "var(--accent)", (one, m.group(1))
    assert {"a", ".brand", ".site-header ul a", "table.list th button", ".agent-box .copy"} <= seen, seen
    landing = (SITE / "assets/site.css").read_text(encoding="utf-8").split("/* --- landing ---")[1]
    assert ".page-landing .site-header ul a" not in landing and ".page-landing .site-header .brand" not in landing
