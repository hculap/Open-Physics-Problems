"""DECISIONS D-040 (c): every listed family, instance and catalog entry whose file says
`published_by.read_by_person: false` carries the label on its page and on its list row, visible
without JavaScript and unlike the draft label, with "Report an error" linking to the item's own
report_url. problems.json carries the same fact as `reviewed_by_person`.

The fixture replaces the site fixture's `published_by` (the D-040 (b) field names, read from the
YAML) with its own in a fresh copy of the site fixture main and rebuilds through the real index
builder. Everything in it is synthetic:
these are a test repository's states, never the project's, and no real file is touched."""
from __future__ import annotations

import html
import json
import re
import shutil
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin

import build_index
import build_site
import fixture_data as fd
import oppcore as o
import pytest
import repos
import yaml
from chainbuild import chain
from sitecheck import BASE_URL, Doc, Site

# Word for word from the D-040 direction; written out here, never read from the templates.
LABEL = ("Not reviewed by a person. Published by the maintainer without expert review (D-040); "
         "checked by agents against its sources. Report an error.")
MAINTAINER = "hculap"                        # the roster maintainer (contracts/roster.yaml); the builders read no roster
UNREAD_FAMILIES = ("fixture-beta", "fixture-delta")   # published: formal, and numeric object
UNREAD_CATALOG = "fixture-cat-open"                   # published
READ_CATALOG = "fixture-cat-read"                     # published, read by a person: no label, not reviewed
DRAFT_INSTANCE = "fixture-delta/d-0002"               # a draft instance inside an unread family
# D-043: reviewed items that still carry an older `published_by` block saying no person read them
# before publication. Review supersedes it: no label, reviewed_by_person true.
REVIEWED_OLD_BLOCK = ("fixture-alpha", "fixture-cat-reviewed")
# known_gaps (D-040 c): synthetic test strings, one hostile, one that would be Markdown if rendered.
GAPS = {
    "fixture-delta": ["Synthetic gap: the source gives no uncertainty for d-0001.",
                      '<script>alert("gap")</script> & <b>not bold</b>',
                      "**not emphasis** and [not a link](https://example.invalid/gap)"],
    UNREAD_CATALOG: ["Synthetic gap: the second source could not be fetched."],
}

UNREAD_PAGES = ("p/fixture-beta/index.html", "p/fixture-beta/v1/index.html", "p/fixture-delta/index.html",
                "p/fixture-delta/d-0001/index.html", f"catalog/{UNREAD_CATALOG}/index.html")
UNREAD_ROWS = {"problems/index.html": ("p/fixture-beta/v1/", "p/fixture-delta/d-0001/", f"catalog/{UNREAD_CATALOG}/"),
               "catalog/index.html": (f"catalog/{UNREAD_CATALOG}/",),
               "lean/index.html": ("p/fixture-beta/v1/",),                 # "Formal problems" (CONF2-05)
               "p/fixture-beta/index.html": ("p/fixture-beta/v1/",),       # the family's instance table
               "p/fixture-delta/index.html": ("p/fixture-delta/d-0001/",)}


def published_by(name: str, read: bool) -> dict:
    return {"login": MAINTAINER, "decision": "D-040", "read_by_person": read,
            "agent_check": f"docs/build/evidence/content-check/{name}.yaml"}


def _block(pb: dict) -> str:
    return "published_by:\n" + "".join(f"  {k}: {json.dumps(v)}\n" for k, v in pb.items())


def _gaps(name: str) -> str:
    gaps = GAPS.get(name)
    return "known_gaps:\n" + "".join(f"  - {json.dumps(g)}\n" for g in gaps) if gaps else ""


def _write_checked(path: Path, text: str, schema: str, pb: dict, state: str = "published") -> None:
    doc = yaml.safe_load(text)
    assert doc["published_by"] == pb and doc["state"] == state, path
    assert doc.get("known_gaps") == GAPS.get(doc["id"]), path
    assert o.validate(doc, schema) == [], (path.name, o.validate(doc, schema))   # the contract takes the D-040 field
    path.write_text(text, encoding="utf-8")


@pytest.fixture(scope="module")
def unread(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("unread")
    main, records, _m, records_sha = fd.make_repos(tmp / "repos")
    for fid in UNREAD_FAMILIES:
        path = main / "problems" / fid / "problem.yaml"
        text = fd.without_published_by(path.read_text(encoding="utf-8"))
        assert "\nstate: published\n" in text and "published_by" not in text
        text = text.replace("\nstate: published\n", "\nstate: published\n" + _block(published_by(fid, False))
                            + _gaps(fid), 1)
        if fid == "fixture-delta":
            assert text.endswith("    kind: object\n")
            text += "  - id: d-0002\n    params: {n: 2}\n    kind: object\n    state: draft\n"
        _write_checked(path, text, "problem", published_by(fid, False))
    path = main / "problems/fixture-alpha/problem.yaml"
    text = path.read_text(encoding="utf-8")
    assert "\nstate: reviewed\n" in text and "published_by" not in text
    _write_checked(path, text.replace("\nstate: reviewed\n", "\nstate: reviewed\n" + _block(published_by(
        "fixture-alpha", False)), 1), "problem", published_by("fixture-alpha", False), "reviewed")
    cat = main / "catalog"
    old = (cat / "fixture-cat-reviewed.yaml").read_text(encoding="utf-8")
    _write_checked(cat / "fixture-cat-reviewed.yaml", old + _block(published_by("fixture-cat-reviewed", False)),
                   "catalog", published_by("fixture-cat-reviewed", False), "reviewed")
    text = fd.without_published_by((cat / f"{UNREAD_CATALOG}.yaml").read_text(encoding="utf-8"))
    _write_checked(cat / f"{UNREAD_CATALOG}.yaml", text + _block(published_by(UNREAD_CATALOG, False)) + _gaps(UNREAD_CATALOG),
                   "catalog",
                   published_by(UNREAD_CATALOG, False))
    read = text.replace(UNREAD_CATALOG, READ_CATALOG).replace("(published)", "(published, read by a person)")
    _write_checked(cat / f"{READ_CATALOG}.yaml", read + _block(published_by(READ_CATALOG, True)), "catalog",
                   published_by(READ_CATALOG, True))
    checks = main / "docs/build/evidence/content-check"
    checks.mkdir(parents=True, exist_ok=True)
    for name in (*UNREAD_FAMILIES, UNREAD_CATALOG, READ_CATALOG, *REVIEWED_OLD_BLOCK):
        (checks / f"{name}.yaml").write_text(f"# Site test fixture: a synthetic agent check of {name}.\n"
                                             f"target: {name}\nverdict: synthetic\n", encoding="utf-8")
    repos.git(main, "add", "-A")
    repos.git(main, "commit", "-q", "--no-verify", "-m", "test: publish without a person's read (D-040)",
              when="2026-11-21T12:00:00Z")
    index, site = chain(main, records, tmp / "build")
    tmp.joinpath("records_sha").write_text(records_sha, encoding="utf-8")
    return main, json.loads(index["problems.json"]), site, tmp


VOID = frozenset({"br", "meta", "link", "input", "img", "hr", "source", "circle", "line", "path", "wbr"})


class Labels(HTMLParser):
    """Every element carrying data-unread on one page: tag, attributes, text, links and ancestors,
    and per table row the row's first link with the labels inside that row."""

    def __init__(self, text: str):
        super().__init__(convert_charrefs=True)
        self.stack: list[tuple[str, dict]] = []
        self.found: list[dict] = []
        self.rows: list[dict] = []
        self.row: dict | None = None
        self.cur: dict | None = None
        self.depth = -1
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        a = {k: (v if v is not None else "") for k, v in attrs}
        if tag == "tr":
            self.row = {"href": None, "labels": []}
            self.rows.append(self.row)
        if tag == "a" and self.row is not None and self.row["href"] is None:
            self.row["href"] = a.get("href")
        if tag == "a" and self.cur is not None:
            self.cur["links"].append(a.get("href"))
        if "data-unread" in a and self.cur is None:
            self.cur = {"tag": tag, "attrs": a, "text": [], "links": [], "ancestors": list(self.stack)}
            self.depth = len(self.stack)
            if self.row is not None:
                self.row["labels"].append(self.cur)
        if tag not in VOID:
            self.stack.append((tag, a))

    def handle_endtag(self, tag):
        while self.stack:
            t, _a = self.stack.pop()
            if self.cur is not None and len(self.stack) == self.depth:
                self.cur["text"] = " ".join("".join(self.cur["text"]).split())
                self.found.append(self.cur)
                self.cur = None
            if t == tag:
                break
        if tag == "tr":
            self.row = None

    def handle_data(self, data):
        if self.cur is not None:
            self.cur["text"].append(data)


def _report_href(site: Site, page: str) -> str:
    links = [a["href"] for a in site.doc(page).all("a") if a.get("class") == "report"]
    assert len(links) == 1, (page, links)
    return links[0]


def _items(problems: dict) -> dict[str, dict]:
    return {**{p["id"]: p for p in problems["problems"]}, **{"catalog/" + c["id"]: c for c in problems["catalog"]}}


def _assert_label(label: dict, href: str, where: str) -> None:
    assert label["text"] == LABEL, where
    assert label["links"] == [href], where
    assert label["attrs"].get("class") == "unread" and label["attrs"]["data-unread"] == "D-040", where


def test_problems_json_carries_reviewed_by_person_from_the_file(unread):
    _main, problems, _site, _tmp = unread
    assert o.validate(problems, "problems-index") == []
    items = _items(problems)
    assert all(isinstance(i.get("reviewed_by_person"), bool) for i in items.values()), items
    got = {k: v["reviewed_by_person"] for k, v in items.items()}
    want = {k: k.startswith("fixture-alpha/") or k == "catalog/fixture-cat-reviewed" for k in items}
    assert got == want
    for k in ("fixture-beta/v1", "fixture-delta/d-0001", f"catalog/{UNREAD_CATALOG}", f"catalog/{READ_CATALOG}"):
        assert items[k]["state"] == "published" and items[k]["reviewed_by_person"] is False, k
    for k in ("fixture-alpha/a-0001", "catalog/fixture-cat-reviewed"):     # D-043: review supersedes the block
        assert items[k]["state"] == "reviewed" and items[k]["reviewed_by_person"] is True, k
    assert DRAFT_INSTANCE not in items                    # a draft is never listed, labelled or not


def test_the_label_shows_word_for_word_on_every_unread_page(unread):
    _main, problems, site, _tmp = unread
    items = _items(problems)
    for page in UNREAD_PAGES:
        parsed = Labels(site.text(page))
        in_rows = [label for row in parsed.rows for label in row["labels"]]
        found = [label for label in parsed.found if not any(label is r for r in in_rows)]
        assert len(found) == 1 and found[0]["tag"] == "p", (page, found)     # one page label; rows have their own
        href = _report_href(site, page)                  # the page's own "Report an error" link
        _assert_label(found[0], href, page)
        ref = page[2:-len("/index.html")] if page.startswith("p/") else page[:-len("/index.html")]
        if ref in items:                                  # instance and catalog pages: the item's report_url
            assert href == items[ref]["report_url"], page


def test_the_label_shows_on_every_unread_list_row_and_no_other(unread):
    _main, problems, site, _tmp = unread
    items = _items(problems)
    for page, unread_rows in UNREAD_ROWS.items():
        rows = [r for r in Labels(site.text(page)).rows if r["href"]]
        seen = set()
        for row in rows:
            target = next((t for t in items_hrefs(items) if _resolve(page, row["href"]) == t), None)
            if target in unread_rows:
                assert len(row["labels"]) == 1, (page, row)
                _assert_label(row["labels"][0], items[ref_of(target)]["report_url"], f"{page} {target}")
                assert row["labels"][0]["tag"] == "span"
                seen.add(target)
            else:
                assert row["labels"] == [], (page, row["href"])
        assert seen == set(unread_rows), (page, seen)


def _resolve(page: str, href: str) -> str:
    """A row link as a path from the site root: relative links (the family page's `d-0001/`, the
    list pages' `../p/...`) are resolved against the page that holds them."""
    root = "https://site.invalid/"
    full = urljoin(root + page, href)
    return full[len(root):] if full.startswith(root) else full


def items_hrefs(items: dict) -> list[str]:
    return [("" if k.startswith("catalog/") else "p/") + k + "/" for k in items]


def ref_of(href: str) -> str:
    return href[2:-1] if href.startswith("p/") else href[:-1]


def test_no_draft_and_no_read_or_reviewed_item_carries_the_label(unread):
    _main, _problems, site, _tmp = unread
    drafts = site.text("drafts/index.html")
    for shown in (DRAFT_INSTANCE, "fixture-gamma", "fixture-cat-draft"):
        assert shown in drafts, shown                     # the drafts are there, so their rows were rendered
    labelled = {p for p in site.pages() if Labels(site.text(p)).found}
    assert labelled == set(UNREAD_PAGES) | set(UNREAD_ROWS), labelled
    for page in set(site.pages()) - labelled:
        assert "Not reviewed by a person" not in site.text(page), page
    assert not (site.out / "p" / DRAFT_INSTANCE / "index.html").exists()
    for page in ("p/fixture-alpha/index.html", f"catalog/{READ_CATALOG}/index.html",
                 "catalog/fixture-cat-reviewed/index.html"):
        assert page in site.pages() and page not in labelled, page
    # D-043: a reviewed item keeps its older published_by block, and its pages show the reviewed
    # badge and never the label, so no page says both
    reviewed = ["catalog/fixture-cat-reviewed/index.html"] + [p for p in site.pages() if p.startswith("p/fixture-alpha/")]
    assert len(reviewed) > 2
    for page in reviewed:
        assert "Scientifically reviewed" in site.text(page) and page not in labelled, page


def test_the_label_is_plain_markup_visible_without_javascript_and_unlike_the_draft_label(unread):
    _main, _problems, site, _tmp = unread
    css = (site.out / "assets/site.css").read_text(encoding="utf-8")
    rules = dict(re.findall(r"(?m)^([^{}\n]+)\{([^}]*)\}", css))
    unread_rule = rules[".unread "]
    assert "solid" in unread_rule and "dashed" not in unread_rule and "display: none" not in unread_rule
    assert "dashed" not in rules["td .unread "] and "none" not in rules["td .unread "]
    for rel, data in site.files.items():
        if rel.endswith(".js"):
            assert b"unread" not in data and b"Not reviewed" not in data, rel   # no script writes or hides it
    for page in (*UNREAD_PAGES, *UNREAD_ROWS):
        for label in Labels(site.text(page)).found:
            chain_tags = [t for t, _a in label["ancestors"]]
            assert not {"noscript", "template", "script", "details"} & set(chain_tags), (page, chain_tags)
            assert all("hidden" not in a and "aria-hidden" not in a for _t, a in label["ancestors"]), page
            assert "hidden" not in label["attrs"] and "style" not in label["attrs"]
            classes = label["attrs"]["class"].split()
            assert not {"badge", "badge-draft", "banner-draft", "banner"} & set(classes), (page, classes)
        plain = " ".join(re.sub(r"<[^>]+>", "", site.text(page)).split())
        assert LABEL in html.unescape(plain), page            # in the text a reader without scripts sees


def test_unread_items_count_as_published_on_the_landing_the_list_and_the_counters(unread):
    _main, problems, site, _tmp = unread
    fams = {p["family"] for p in problems["problems"]}
    assert set(UNREAD_FAMILIES) <= fams and problems["counts"]["families"] == len(fams) == 3
    assert problems["counts"]["instances"] == len(problems["problems"])
    cat = {c["id"] for c in problems["catalog"]}
    assert {UNREAD_CATALOG, READ_CATALOG} <= cat and problems["counts"]["catalog_published"] == len(cat) == 3
    for page in ("index.html", "problems/index.html"):
        raw = site.text(page)
        for key in ("families", "instances", "catalog_published"):
            shown = re.findall(rf'data-count="{key}"[^>]*>([0-9]+)<', raw)
            assert shown and set(shown) == {str(problems["counts"][key])}, (page, key, shown)


def test_a_formal_family_published_unread_stays_provisional(unread, tmp_path):
    main, problems, site, tmp = unread
    beta = next(p for p in problems["problems"] if p["id"] == "fixture-beta/v1")
    assert beta["statement_review"] == "provisional" and beta["reviewed_by_person"] is False
    assert o.load_problem(main, "fixture-beta")["statement"]["review"] == "provisional"
    for page in ("p/fixture-beta/index.html", "p/fixture-beta/v1/index.html"):
        assert "provisional" in Doc(site.text(page)).text, page
    assert "<li>Lean statement review: provisional</li>" in site.text("p/fixture-beta/index.html")
    # The formal claim on that family while its statement is provisional (RULES 1.2). The chained
    # records hold no formal result, so this build uses the fixture index on the same unread main:
    # two accepted formal results on fixture-beta/v1, labelled page and claims together.
    head = repos.git(main, "rev-parse", "HEAD").decode().strip()
    idx = fd.write_index(fd.make_index(main, head, (tmp / "records_sha").read_text(encoding="utf-8")),
                         tmp_path / "index")
    with_results = Site(tmp_path / "out", build_site.build(main, idx, tmp_path / "out", base_url=BASE_URL))
    page = with_results.text("p/fixture-beta/v1/index.html")
    claims = re.findall(r'data-claim="formalized" data-value="([a-z-]+)"', page)
    assert len(claims) == 3 and set(claims) == {"valid-provisional-statement"}, claims   # the record and both results
    assert len(Labels(page).found) == 1


@pytest.mark.parametrize("ref,edit,match", [
    ("fixture-delta/d-0001", lambda i: i.__setitem__("reviewed_by_person", True), r"reviewed_by_person True"),
    ("fixture-delta/d-0001", lambda i: i.pop("reviewed_by_person"), r"reviewed_by_person None"),
    ("fixture-alpha/a-0001", lambda i: i.__setitem__("reviewed_by_person", False), r"reviewed_by_person False"),
    (f"catalog/{UNREAD_CATALOG}", lambda i: i.__setitem__("reviewed_by_person", True), r"reviewed_by_person True"),
    (f"catalog/{READ_CATALOG}", lambda i: i.pop("reviewed_by_person"), r"reviewed_by_person None"),
    ("fixture-delta/d-0001", lambda i: i.__setitem__("state", "reviewed"),
     r"reviewed_by_person False and state 'reviewed'; main says False and 'published'"),
    (f"catalog/{UNREAD_CATALOG}", lambda i: i.__setitem__("state", "reviewed"),
     r"reviewed_by_person False and state 'reviewed'; main says False and 'published'"),
], ids=["unread-instance-said-reviewed", "unread-instance-without-it", "reviewed-instance-said-unreviewed",
        "unread-catalog-said-reviewed", "read-catalog-without-it", "instance-state-said-reviewed",
        "catalog-state-said-reviewed"])
def test_the_site_refuses_an_index_whose_reviewed_by_person_is_not_mains(unread, tmp_path, ref, edit, match):
    main, _problems, _site, tmp = unread
    idx = shutil.copytree(tmp / "build" / "index", tmp_path / "index")
    doc = json.loads((idx / "problems.json").read_text(encoding="utf-8"))
    edit(_items(doc)[ref])
    (idx / "problems.json").write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(build_site.BuildError, match=rf"{re.escape(ref)} has {match}.*DECISIONS D-040"):
        build_site.build(main, idx, tmp_path / "out", base_url=BASE_URL)


def test_both_builders_read_the_same_rule_from_the_file():
    cases = [  # (state, file) -> (label, reviewed_by_person)
        ("published", {"published_by": {"read_by_person": False}}, (True, False)),
        ("published", {"published_by": {"read_by_person": True}}, (False, False)),
        ("published", {}, (False, False)),
        ("reviewed", {}, (False, True)),
        ("reviewed", {"published_by": {"read_by_person": True}}, (False, True)),
        ("reviewed", {"published_by": {"read_by_person": False}}, (False, True)),    # D-043
        ("draft", {"published_by": {"read_by_person": False}}, (False, False)),
        ("published", {"published_by": {"read_by_person": "false"}}, (False, False)),   # only the boolean counts
        ("published", {"published_by": "read_by_person: false"}, (False, False)),
        ("published", None, (False, False)),
    ]
    for state, doc, (label, reviewed) in cases:
        assert build_site.unread_label(state, doc) is label, (state, doc)
        assert build_site.reviewed_by_person(state) is reviewed, (state, doc)
        assert build_index.reviewed_by_person(state) is reviewed, (state, doc)
        if doc is not None and isinstance(doc.get("published_by", {}), dict):   # the fixture's own oracle
            assert fd.reviewed_by_person(dict(doc, state=state)) is reviewed, (state, doc)


GAP_PAGES = {"p/fixture-delta/index.html": "fixture-delta", "p/fixture-delta/d-0001/index.html": "fixture-delta",
             f"catalog/{UNREAD_CATALOG}/index.html": UNREAD_CATALOG}


def test_known_gaps_show_directly_after_the_label_on_family_instance_and_catalog_pages(unread):
    _main, _problems, site, _tmp = unread
    for page, name in GAP_PAGES.items():
        raw = site.text(page)
        m = re.search(r'<p class="unread" data-unread="D-040">.*?</p>\s*(<section id="known-gaps"[^>]*>.*?</section>)',
                      raw, re.DOTALL)
        assert m, page                                    # the section follows the label, nothing between
        section = m.group(1)
        assert re.search(r"<h2>Known gaps</h2>", section), page
        items = [html.unescape(i) for i in re.findall(r"<li>(.*?)</li>", section, re.DOTALL)]
        assert items == GAPS[name], page
        assert raw.count('id="known-gaps"') == 1 and raw.count(">Known gaps<") == 1, page


def test_a_known_gap_is_escaped_text_never_markup_or_markdown(unread):
    _main, _problems, site, _tmp = unread
    for page in ("p/fixture-delta/index.html", "p/fixture-delta/d-0001/index.html"):
        raw = site.text(page)
        section = re.search(r'<section id="known-gaps".*?</section>', raw, re.DOTALL).group(0)
        assert "&lt;script&gt;alert(&#34;gap&#34;)&lt;/script&gt; &amp; &lt;b&gt;not bold&lt;/b&gt;" in section, page
        assert "<script" not in section and "<b>" not in section, page
        assert "**not emphasis** and [not a link](https://example.invalid/gap)" in section, page
        assert "<strong" not in section and "<em" not in section and "<a " not in section, page
        assert 'alert("gap")' not in raw, page               # nowhere on the page as live markup


def test_an_item_without_gaps_has_no_heading_and_lists_none(unread):
    _main, problems, site, _tmp = unread
    for page in site.pages():
        if page not in GAP_PAGES:
            raw = site.text(page)
            assert 'id="known-gaps"' not in raw and "Known gaps" not in raw, page
    assert "p/fixture-beta/index.html" in UNREAD_PAGES       # labelled, with no gaps: label only
    items = _items(problems)
    want = {k: GAPS.get(k.split("/")[0] if not k.startswith("catalog/") else k[len("catalog/"):], []) for k in items}
    assert {k: v["known_gaps"] for k, v in items.items()} == want
    assert items["fixture-beta/v1"]["known_gaps"] == [] and items[f"catalog/{READ_CATALOG}"]["known_gaps"] == []


@pytest.mark.parametrize("ref,gaps", [
    ("fixture-delta/d-0001", []), ("fixture-delta/d-0001", None), ("fixture-beta/v1", ["an invented gap"]),
    (f"catalog/{UNREAD_CATALOG}", GAPS[UNREAD_CATALOG][::-1] + ["another"]),
], ids=["gaps-dropped", "gaps-missing", "gap-invented", "catalog-gaps-changed"])
def test_the_site_refuses_an_index_whose_known_gaps_are_not_mains(unread, tmp_path, ref, gaps):
    main, _problems, _site, tmp = unread
    idx = shutil.copytree(tmp / "build" / "index", tmp_path / "index")
    doc = json.loads((idx / "problems.json").read_text(encoding="utf-8"))
    item = _items(doc)[ref]
    if gaps is None:
        item.pop("known_gaps")
    else:
        item["known_gaps"] = gaps
    (idx / "problems.json").write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(build_site.BuildError, match=rf"{re.escape(ref)} lists known_gaps that are not main's"):
        build_site.build(main, idx, tmp_path / "out", base_url=BASE_URL)


@pytest.mark.parametrize("bad", ["one string", [1, 2], [None], {"a": "b"}])
def test_both_builders_refuse_known_gaps_that_are_not_a_list_of_strings(bad):
    with pytest.raises(build_site.BuildError, match="known_gaps must be a list of strings"):
        build_site.known_gaps({"known_gaps": bad}, "x.yaml")
    with pytest.raises(build_index.IndexError_, match="known_gaps must be a list of strings"):
        build_index.known_gaps({"known_gaps": bad}, "x.yaml")
    assert build_site.known_gaps({}, "x.yaml") == build_index.known_gaps({}, "x.yaml") == []
