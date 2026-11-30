"""S4 (BUILD_BRIEF section 6): the built site is internally consistent.

Built once from the Step 0 fixture repositories plus the site overlay and the committed
test index (conftest.py). The link checker and the crawl here are independent of the
builder's own self-check (build_site.check_links is not used).
"""
from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
import zipfile
from collections import deque
from io import BytesIO

import fixture_data as fd
import oppcore as o
import pytest
from sitecheck import ABSOLUTE, BASE_URL, Doc, local_refs, target

pytestmark = pytest.mark.S4


def _ids(site, page: str) -> set[str]:
    return {a["id"] for _t, a in Doc(site.files[page].decode()).tags if "id" in a}


@pytest.mark.req("R-F-106", "R-B-20", "R-D-60", "R-E-80", "R-D-15")
def test_every_internal_link_and_anchor_resolves(built):
    refs = local_refs(built)
    assert len(refs) > 300, "the checker found suspiciously few links"
    broken = []
    for page, ref in refs:
        rel, frag = target(page, ref)
        if rel not in built.files:
            broken.append((page, ref))
        elif frag and rel.endswith(".html") and frag not in _ids(built, rel):
            broken.append((page, ref + " (anchor)"))
    assert broken == []


@pytest.mark.req("R-F-106")
def test_no_root_absolute_link_so_any_base_path_works(built):
    bad = [(p, r) for p, r in local_refs(built) if r.startswith("/")]
    assert bad == []


def _crawl(site) -> set[str]:
    seen, queue = {"index.html"}, deque(["index.html"])
    while queue:
        page = queue.popleft()
        if not page.endswith(".html"):
            continue
        for _tag, a in Doc(site.files[page].decode()).tags:
            ref = a.get("href") if "href" in a else a.get("src")
            if ref is None or ABSOLUTE.match(ref) or ref.startswith("#"):
                continue
            rel, _frag = target(page, ref)
            assert rel in site.files, f"{page} links {ref!r}, which is not in the build (404)"
            if rel not in seen:
                seen.add(rel)
                queue.append(rel)
    return seen


@pytest.mark.req("R-F-106", "R-F-98", "R-E-77", "R-E-78", "R-E-86", "R-E-188", "R-D-143")
def test_crawl_from_root_reaches_every_public_page_and_no_selftest_page(built):
    reached = _crawl(built)
    pages = {p for p in built.files if p.endswith(".html")}
    selftest = {p for p in pages if p.startswith("p/selftest/")}
    assert selftest, "the self-test pages must be built (brief section 6)"
    assert reached.isdisjoint(selftest)
    assert pages - selftest <= reached, sorted(pages - selftest - reached)
    for must in ("problems/index.html", "catalog/index.html", "leaderboard/index.html", "lean/index.html",
                 "pending/index.html", "drafts/index.html", "join.txt", "problems.json", "leaderboard.json",
                 "feed.xml", "bundles/fixture-alpha.zip", "bundles/fixture-beta.zip"):
        assert must in reached, must


@pytest.mark.req("R-F-98")
def test_no_page_or_feed_names_a_selftest_page(built):
    for rel, data in built.files.items():
        if rel.startswith("p/selftest/") or not rel.endswith((".html", ".xml", ".txt")):
            continue
        text = data.decode("utf-8")
        assert "p/selftest" not in text, rel
        assert "selftest/n-" not in text, rel
    assert "bundles/selftest.zip" in built.files
    lb_page = built.text("leaderboard/index.html")
    assert "early" not in Doc(lb_page).section("recent")


@pytest.mark.req("R-F-107", "R-E-79", "R-A-01")
def test_join_txt_is_byte_identical_to_agents_md(built, rich):
    assert built.files["join.txt"] == (rich[0] / "AGENTS.md").read_bytes()
    assert (built.out / "join.txt").read_bytes() == fd.AGENTS_MD.encode("utf-8")


@pytest.mark.req("R-F-108", "R-B-17", "R-D-24")
@pytest.mark.parametrize("name,schema", [("problems.json", "problems-index"), ("leaderboard.json", "leaderboard"),
                                         ("pending.json", "pending")])
def test_served_json_validates_and_is_the_index_copy(built, name, schema):
    data = (built.out / name).read_bytes()
    assert data == (fd.DATA / name).read_bytes()
    assert o.validate(o.load_untrusted_json(data, 64 * 1024 * 1024), schema) == []


ATOM = "{http://www.w3.org/2005/Atom}"
TAG_URI = re.compile(r"tag:[a-z0-9.-]+\.[a-z]+,\d{4}(?:-\d{2}(?:-\d{2})?)?:\S+")


@pytest.mark.req("R-F-109", "R-E-81")
def test_feed_is_the_atom_feed_that_build_index_writes(chained):
    """CONF-12/22: the published feed.xml is the real build_index output, byte for byte, and is a
    valid Atom 1.0 feed whose ids are tag: URIs and whose links are absolute under --base-url and
    land on built pages (the fixture repositories through both builders, conftest.chained)."""
    index, site = chained
    data = (site.out / "feed.xml").read_bytes()
    assert data == index["feed.xml"]
    assert b"<!DOCTYPE" not in data and b"<!ENTITY" not in data
    root = ET.fromstring(data)
    assert root.tag == f"{ATOM}feed"
    for req in ("id", "title", "updated", "author"):
        assert (root.find(f"{ATOM}{req}") is not None), req
    entries = root.findall(f"{ATOM}entry")
    assert entries
    ids = [root.findtext(f"{ATOM}id")] + [e.findtext(f"{ATOM}id") for e in entries]
    assert all(TAG_URI.fullmatch(i or "") for i in ids) and len(set(ids)) == len(ids), ids
    for e in entries:
        for req in ("id", "title", "updated", "link"):
            assert e.find(f"{ATOM}{req}") is not None, req
        assert (e.findtext(f"{ATOM}title") or "").strip()
    links = [link.get("href") for link in root.iter(f"{ATOM}link")]
    assert links[:2] == [BASE_URL, BASE_URL + "feed.xml"]
    for href in links:
        assert href.startswith(BASE_URL) and "selftest" not in href, href
        page, _ = target("index.html", href[len(BASE_URL):] or "./")
        assert page in site.files, href
    assert "openphysicsproblems.com" not in data.decode()


def _counts(doc: Doc) -> dict[str, int]:
    return {a["data-count"]: int(re.search(rf'data-count="{a["data-count"]}">(\d+)<', doc.raw).group(1))
            for a in doc.all("span") if "data-count" in a}


@pytest.mark.req("R-A-79", "R-E-128", "R-D-225", "R-D-186")
def test_drafts_are_outside_every_counter_and_only_in_the_draft_queue(built):
    index = json.loads((fd.DATA / "problems.json").read_bytes())
    counts = index["counts"]
    for page in ("index.html", "problems/index.html", "catalog/index.html"):
        shown = _counts(built.doc(page))
        assert shown, page
        for key, value in shown.items():
            assert value == counts[key], (page, key)
    # The counted numbers are the published entries only: drafts do not add to them.
    assert counts["families"] == 3 and counts["instances"] == 7 and counts["catalog_published"] == 2
    problems = built.doc("problems/index.html")
    for g in index["groups"]:
        fam = re.search(rf'data-group-families="{g["id"]}">(\d+)<', problems.raw).group(1)
        inst = re.search(rf'data-group-instances="{g["id"]}">(\d+)<', problems.raw).group(1)
        assert (int(fam), int(inst)) == (g["families"], g["instances"]), g["id"]
    drafts = ("fixture-gamma", "fixture-alpha/a-0005", "fixture-cat-draft")
    for rel, data in built.files.items():
        if not rel.endswith(".html") or rel == "drafts/index.html":
            continue
        text = data.decode()
        for d in drafts:
            assert d not in text, (rel, d)
    queue = built.doc("drafts/index.html")
    for d in drafts:
        assert d in queue.raw, d
    assert "p/fixture-gamma/index.html" not in built.files
    assert "p/fixture-alpha/a-0005/index.html" not in built.files
    assert "catalog/fixture-cat-draft/index.html" not in built.files
    assert 'class="banner banner-draft"' in queue.raw
    assert "outside every counter" in queue.text
    assert "data-count" not in queue.raw
    assert {a.get("data-draft") for a in queue.all("tr") if "data-draft" in a} == {"family", "instance", "catalog"}


@pytest.mark.req("R-D-25")
def test_no_person_profile_page_or_link(built):
    assert not any(rel.startswith("u/") for rel in built.files)
    for page, ref in local_refs(built):
        assert not target(page, ref)[0].startswith("u/"), (page, ref)


@pytest.mark.req("R-D-60", "R-B-20", "R-E-80")
def test_every_problem_page_bundle_action_resolves_to_a_zip(built):
    for page in built.pages():
        if not re.fullmatch(r"p/[a-z0-9-]+/[a-z0-9-]+/index\.html", page):
            continue
        doc = built.doc(page)
        first = re.search(r'<ul class="actions" data-actions[^>]*>\s*<li><a href="([^"]+)"', doc.raw).group(1)
        rel, _ = target(page, first)
        assert re.fullmatch(r"bundles/[a-z0-9-]+\.zip", rel), (page, first)
        assert zipfile.ZipFile(BytesIO(built.files[rel])).testzip() is None


def _published_entry_pages(site) -> list[str]:
    out = []
    for rel in site.pages():
        if rel.startswith("p/selftest/"):
            continue
        if re.fullmatch(r"p/[a-z0-9-]+/(?:[a-z0-9-]+/)?index\.html", rel) or \
                re.fullmatch(r"catalog/[a-z0-9-]+/index\.html", rel):
            out.append(rel)
    return out


@pytest.mark.req("R-E-87", "R-E-125", "R-E-126", "R-E-127", "R-E-171", "R-A-87")
def test_gate_7_every_published_entry_has_a_source_link_and_a_report_link(built, rich):
    pages = _published_entry_pages(built)
    index = json.loads((fd.DATA / "problems.json").read_bytes())
    expected = {f"p/{p['id']}/index.html" for p in index["problems"]} | \
               {f"p/{p['family']}/index.html" for p in index["problems"]} | \
               {f"catalog/{c['id']}/index.html" for c in index["catalog"]}
    assert set(pages) == expected
    for page in pages:
        doc = built.doc(page)
        sources = doc.section("sources")
        links = re.findall(r'href="(https://[^"]+)"', sources)
        report = re.findall(r'<a class="report" href="([^"]+)"', sources)
        assert len(report) == 1, page
        assert report[0].startswith(f"https://github.com/{fd.SLUG}/issues/new?title="), page
        assert [u for u in links if u not in report], f"{page}: no source link"
    item = next(p for p in index["problems"] if p["id"] == "fixture-alpha/a-0001")
    assert item["report_url"].replace("&", "&amp;") in built.text("p/fixture-alpha/a-0001/index.html")


@pytest.mark.req("R-C-87", "R-E-165")
def test_pending_review_page_lists_the_open_prs_of_published_problems(built):
    doc = built.doc("pending/index.html")
    prs = {a["data-pr"] for a in doc.all("tr") if "data-pr" in a}
    pending = json.loads((fd.DATA / "pending.json").read_bytes())
    assert {str(p["number"]) for p in pending["prs"]} == {"3", "31", "32"}
    # PR 31 is on a published instance; PR 3 is on the self-test; PR 32 is on a draft family.
    assert prs == {"31"}
    assert f"https://github.com/{fd.SLUG}/pull/31" in doc.raw
    assert "olga" in doc.text and "fixture-alpha/a-0001" in doc.text
    inst = built.doc("p/fixture-alpha/a-0001/index.html")
    assert "PR #31" in Doc(inst.section("pending")).text


@pytest.mark.req("R-D-39")
def test_the_landing_lists_the_same_open_prs_as_the_pending_page(built):
    """D-034 (d): the landing's pending column shows the rows of /pending/, nothing more."""
    landing = built.doc("index.html").section("recent")
    col = re.search(r'<div class="col" data-recent="pending">(.*?)</div>', landing, re.S).group(1)
    on_landing = re.findall(r'<li data-pr="(\d+)">', col)
    page = [a["data-pr"] for a in built.doc("pending/index.html").all("tr") if "data-pr" in a]
    assert on_landing == page == ["31"]
    item = re.search(r'<li data-pr="31">(.*?)</li>', col, re.S).group(1)
    assert f'href="https://github.com/{fd.SLUG}/pull/31"' in item and "olga" in item
    assert 'href="./p/fixture-alpha/a-0001/"' in item and "selftest" not in col
