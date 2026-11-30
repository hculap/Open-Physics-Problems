"""CONF-03: tools/build_index.py chained into tools/build_site.py, as build-deploy runs them, over
real records: the Step 0 fixture repositories (with the site overlay) and a synthetic scaled pair
from tools/dev/scale_records.py. Nothing between the two builders is hand-written."""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

import oppcore as o
import pytest
from chainbuild import chain
from sitecheck import BASE_URL, Doc, local_refs, target

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "dev"))

import scale_records  # noqa: E402

LABEL = "Pipeline self-test: not a scientific problem."
ARTICLE = re.compile(r'<article class="result" id="([^"]+)" data-status="([a-z-]+)">\s*<h3><strong>([^<]+)</strong>'
                     r'(.*?)</article>', re.S)


def _results_on_page(site, pid: str) -> list[tuple[str, str, str]]:
    """(login, status, data-origin) of every result article on an instance page."""
    raw = site.text(f"p/{pid}/index.html")
    return [(login, status, re.search(r'data-origin="([a-z]+)"', body).group(1))
            for _a, status, login, body in ARTICLE.findall(raw)]


def _check_pages(index: dict[str, bytes], site) -> dict:
    """What every chained build must hold: the served JSON is the index output byte for byte, every
    instance of the leaderboard has a page with each of its results, links resolve, and the self-test
    pages are built, marked noindex and never linked."""
    for name in ("problems.json", "leaderboard.json", "feed.xml"):
        assert site.files[name] == index[name], name
    lb = json.loads(index["leaderboard.json"])
    problems = json.loads(index["problems.json"])
    assert o.validate(lb, "leaderboard") == [] and o.validate(problems, "problems-index") == []
    for inst in lb["instances"]:
        shown = _results_on_page(site, inst["id"])
        assert sorted((login, status) for login, status, _ in shown) == \
            sorted((r["login"], r["status"]) for r in inst["results"]), inst["id"]
        if inst.get("selftest"):
            assert 'name="robots" content="noindex"' in site.text(f"p/{inst['id']}/index.html"), inst["id"]
    selftest = sorted({i["family"] for i in lb["instances"] if i.get("selftest")})
    public = [(page, ref) for page, ref in local_refs(site)
              if not any(page.startswith(f"p/{fam}/") for fam in selftest)]
    linked = {target(page, ref)[0] for page, ref in public}
    for fam in selftest:
        assert not [p for p in linked if p.startswith(f"p/{fam}/")], fam       # no public page links one
    for page, ref in local_refs(site):
        assert target(page, ref)[0] in site.files, (page, ref)
    # D-039 (b): every `url` of the served problems.json is the address of a page of this build
    served = json.loads(site.files["problems.json"])
    for item in served["problems"] + served["catalog"]:
        assert item["url"].startswith(BASE_URL), item["url"]
        page = item["url"][len(BASE_URL):] + "index.html"
        assert page in site.files and Doc(site.text(page)).text, item["id"]
    # R-F-93: every page of a self-test family carries the label, and no other page does
    for page in (p for p in site.files if p.startswith("p/") and p.endswith(".html")):
        labelled = LABEL in Doc(site.text(page)).text
        assert labelled == any(page.startswith(f"p/{fam}/") for fam in selftest), page
    # CONF3-02: the "original" and "improvement" labels on the pages sum to the index's counts;
    # every other result is labelled "unranked"
    labels: dict[str, dict[str, int]] = {}
    for inst in lb["instances"]:
        for login, _status, kind in _results_on_page(site, inst["id"]):
            assert kind in ("original", "improvement", "unranked"), (inst["id"], login, kind)
            if kind != "unranked":
                row = labels.setdefault(login, {"originals": 0, "improvements": 0})
                row[kind + "s"] += 1
    assert labels == {p["login"]: {"originals": p["originals"], "improvements": p["improvements"]}
                      for p in lb["people"] if p["originals"] or p["improvements"]}
    return lb


@pytest.mark.req("R-B-78", "R-D-05", "R-F-93")
def test_the_fixture_records_chain_through_both_builders(chained):
    index, site = chained
    lb = _check_pages(index, site)
    # the Step 0 records reach the self-test pages through the real index (RULES 7)
    st = {i["id"]: i for i in lb["instances"] if i.get("selftest")}
    assert st and all(i["results"] for i in st.values())
    for pid, inst in st.items():
        if inst["record"]:
            assert inst["record"]["login"] in Doc(site.text(f"p/{pid}/index.html")).text
    # the published overlay families are listed, and every page shows the absolute agent line
    assert json.loads(index["problems.json"])["problems"]
    assert f"Read {BASE_URL}join.txt and follow it." in site.text("index.html")
    # D-031: the leaderboard's origin view is the index's counts
    shown = re.findall(r'<tr data-login="([^"]+)">', site.doc("leaderboard/index.html").section("origins"))
    assert sorted(shown) == sorted(p["login"] for p in lb["people"] if p["originals"] or p["improvements"])


@pytest.mark.req("R-B-78", "R-F-93")
def test_a_scaled_pair_chains_through_both_builders(tmp_path):
    info = scale_records.make(tmp_path / "pair", families=3, instances=4, results=3)
    assert (info["families"], info["instances"], info["results"]) == (3, 12, 36)
    pair = tmp_path / "pair"
    for rel in sorted(p.relative_to(pair / "records").as_posix() for p in (pair / "records").rglob("*.json")):
        doc = json.loads((pair / "records" / rel).read_bytes())
        assert o.validate(doc, "record") == [], rel
        s = doc["submission"]
        assert rel == o.record_path(doc["problem"], s["sha256"], doc["spec"]["spec_id"], doc["run"]["run_id"],
                                    s["path"])
        assert o.sha256_id((pair / "main" / s["path"]).read_bytes()) == s["sha256"]
    index, site = chain(pair / "main", pair / "records", tmp_path / "build",
                        pending=(pair / "pending.json").read_bytes())
    lb = _check_pages(index, site)
    insts = [i for i in lb["instances"] if i["family"].startswith("scale-")]
    assert len(insts) == 12 and all(i.get("selftest") for i in insts)
    for inst in insts:
        # every later result improves on the one before it: the last one holds the record. With no
        # baseline the first result seeds the frontier without setting a record (RULES 5.4.2,
        # D-015). These are self-test instances, so no result counts in any ranking, the record
        # setters included (CONF3-02): every result shows the neutral label
        assert inst["record"]["login"] == "scale-user-3"
        assert [r["sets_record"] for r in inst["results"]] == [False, True, True]
        shown = _results_on_page(site, inst["id"])
        assert sorted(shown) == [("scale-user-1", "in-effect", "unranked"),
                                 ("scale-user-2", "in-effect", "unranked"),
                                 ("scale-user-3", "in-effect", "unranked")], inst["id"]
        assert site.text(f"p/{inst['id']}/index.html").count('data-origin-reason="self-test"') == 3
    # self-test style: built, never listed, counted or ranked
    problems = json.loads(index["problems.json"])
    assert problems["problems"] == [] and problems["counts"]["instances"] == 0
    assert lb["people"] == [] and lb["events"] == []
    assert "scale-" not in site.text("problems/index.html") and "scale-" not in site.text("leaderboard/index.html")


def test_the_generator_is_deterministic_and_refuses_a_used_directory(tmp_path):
    a = scale_records.make(tmp_path / "a", families=1, instances=2, results=2)
    b = scale_records.make(tmp_path / "b", families=1, instances=2, results=2)
    assert (a["main_sha"], a["records_sha"]) == (b["main_sha"], b["records_sha"])
    with pytest.raises(scale_records.ScaleError, match="must be absent or an empty directory"):
        scale_records.make(tmp_path / "a", families=1, instances=1, results=1)
    with pytest.raises(scale_records.ScaleError, match="--families 1..999"):
        scale_records.make(tmp_path / "c", families=0, instances=1, results=1)


@pytest.mark.S1
@pytest.mark.req("R-B-78")
def test_the_chained_rebuild_from_records_at_s1_scale_finishes_in_under_five_minutes(tmp_path):
    """PRD Pages: "a site rebuild from stored records takes under 5 minutes". 20 families of 25
    instances with 5 results each (2500 records), through build_index and build_site, timed from
    the records to the written site; the generator's own time is not counted."""
    scale_records.make(tmp_path / "pair", families=20, instances=25, results=5)
    pair = tmp_path / "pair"
    t0 = time.monotonic()
    index, site = chain(pair / "main", pair / "records", tmp_path / "build",
                        pending=(pair / "pending.json").read_bytes())
    seconds = time.monotonic() - t0
    pages = sum(1 for p in site.files if p.endswith(".html"))
    print(f"\nS1 chained rebuild: 2500 records, {pages} pages, {seconds:.1f} s (limit 300 s)")
    assert len(json.loads(index["leaderboard.json"])["instances"]) == 500 and pages > 500
    assert seconds < 300
