"""What the pages show: lists, problem pages, claims and labels, catalog, drafts, leaderboard,
Lean track, page meta. Built from the fixture (conftest.py); every value is synthetic.
"""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import build_site
import fixture_data as fd
import pytest
from sitecheck import BASE_URL, Doc, target

INDEX = json.loads((fd.DATA / "problems.json").read_bytes())
LB = json.loads((fd.DATA / "leaderboard.json").read_bytes())
LIST_PAGES = ("problems/index.html", "catalog/index.html", "drafts/index.html")
A1 = "p/fixture-alpha/a-0001/index.html"


def _options(doc: Doc, key: str) -> list[tuple[str, str]]:
    m = re.search(rf'<select name="{key}" data-filter="{key}">(.*?)</select>', doc.raw, re.S)
    assert m, key
    return [(v, t) for v, t in re.findall(r'<option value="([^"]*)">([^<]*)</option>', m.group(1)) if v]


def _result(doc: Doc, login: str) -> str:
    m = re.search(rf'<article class="result"[^>]*>\s*<h3><strong>{login}</strong>(.*?)</article>', doc.raw, re.S)
    assert m, login
    return m.group(1)


# ---------------------------------------------------------------------------
# Lists
# ---------------------------------------------------------------------------

@pytest.mark.req("R-A-22", "R-A-69", "R-A-70", "R-A-71", "R-A-73", "R-A-75", "R-A-76",
                 "R-D-09", "R-D-10", "R-D-11", "R-D-12", "R-D-13")
@pytest.mark.parametrize("page", LIST_PAGES)
def test_every_list_view_has_the_filters_with_their_exact_values(built, page):
    doc = built.doc(page)
    assert [t for _v, t in _options(doc, "group")] == ["Open · record", "Open · object", "Open · theorem",
                                                       "Known result · formalize", "Open · not yet verifiable",
                                                       "Warm-up"]
    assert [t for _v, t in _options(doc, "field")] == [
        "classical mechanics", "electromagnetism", "statistical physics", "condensed and soft matter",
        "quantum mechanics", "quantum information", "relativity", "cosmology", "particles and fields",
        "mathematical physics"]
    assert [t for _v, t in _options(doc, "source")] == ["CCD", "Physlib", "published problem lists", "community"]
    assert {"numeric", "formal"} <= {t for _v, t in _options(doc, "track")}
    assert [t for _v, t in _options(doc, "difficulty")] == ["1", "2", "3", "4", "5"]
    assert [t for _v, t in _options(doc, "activity")] == ["untouched", "attempted", "pending review", "has results"]
    assert [t for _v, t in _options(doc, "status")] == ["open", "claimed resolution awaiting review", "resolved",
                                                        "needs a status refresh"]
    assert [v for v, _t in _options(doc, "prize")] == ["yes", "no"]


@pytest.mark.req("R-D-81")
@pytest.mark.parametrize("page", LIST_PAGES)
def test_every_row_carries_the_values_its_filters_match_on(built, page):
    """tables.js hides a row when its data-<key> (space-separated) lacks the selected value;
    every row must carry each key, with values the selects offer. This checks the markup the
    script relies on, not the script running in a browser (R-D-69 is not covered here)."""
    doc = built.doc(page)
    form = doc.all("form")[0]
    tables = [a for a in doc.all("table") if a.get("data-filterable") == form["data-filter-for"]]
    assert tables
    keys = [k for k, _label, _values in build_site.FILTERS]
    offered = {k: {v for v, _t in _options(doc, k)} for k in keys}
    rows = [a for a in doc.all("tr") if "data-group" in a]
    assert rows
    for row in rows:
        for k in keys:
            assert f"data-{k}" in row, (page, k)
            for value in row[f"data-{k}"].split():
                assert value in offered[k], (page, k, value)
    assert "hidden" in form, "the filter form is hidden until tables.js runs, so no dead controls without JS"
    assert not [a for a in doc.all("tr") if "hidden" in a], "every row is in the HTML and visible without JS"


@pytest.mark.req("R-A-67")
def test_list_groups_by_kind_of_work_then_field_then_source(built):
    doc = built.doc("problems/index.html")
    sections = re.findall(r'<section class="group" id="group-([a-z-]+)">', doc.raw)
    assert sections == list(build_site.GROUP_ORDER)
    assert sections == ["open-record", "open-object", "open-theorem", "known-formalize", "open-unverifiable", "warmup"]
    for gid in sections:
        body = re.search(rf'<section class="group" id="group-{gid}">(.*?)</section>', doc.raw, re.S).group(1)
        rows = re.findall(r'<tr data-group="([^"]+)" data-field="([^"]*)" data-source="([^"]*)"', body)
        assert all(g == gid for g, _f, _s in rows)
        keys = [(build_site.FIELD_LABELS[f.split()[0]], build_site.SOURCE_LABELS[s]) for _g, f, s in rows]
        assert keys == sorted(keys), gid


@pytest.mark.req("R-A-77")
def test_counts_show_families_and_instances_separately(built):
    doc = built.doc("problems/index.html")
    assert re.search(r'data-count="families">3<', doc.raw) and re.search(r'data-count="instances">7<', doc.raw)
    # fixture-alpha serves five published instances with one verifier: one family.
    alpha_rows = re.findall(r'<a href="../p/fixture-alpha/a-\d+/">', doc.raw)
    assert len(alpha_rows) == 5
    assert "one verifier that serves many sizes is one family" in doc.text


@pytest.mark.req("R-A-80", "R-D-16", "R-D-15")
def test_published_entries_appear_in_the_list_and_the_catalog(built):
    problems = built.doc("problems/index.html")
    for p in INDEX["problems"]:
        assert f'href="../p/{p["id"]}/"' in problems.raw, p["id"]
    catalog = built.doc("catalog/index.html")
    for c in INDEX["catalog"]:
        assert f'href="../catalog/{c["id"]}/"' in catalog.raw
        assert f'href="../catalog/{c["id"]}/"' in problems.raw
    assert "fixture-cat-draft" not in catalog.raw
    rows = [a for a in catalog.all("tr") if "data-group" in a]
    assert len(rows) == len(INDEX["catalog"]) == 2


@pytest.mark.req("R-A-81")
def test_reviewed_entries_are_shown_like_published_plus_a_badge(built):
    badge = 'class="badge badge-reviewed"'
    problems = built.doc("problems/index.html")
    for p in INDEX["problems"]:
        cell = re.search(rf'<a href="../p/{re.escape(p["id"])}/">.*?</td>', problems.raw, re.S).group(0)
        assert (badge in cell) == (p["state"] == "reviewed"), p["id"]
    assert badge in built.text(A1)
    assert badge not in built.text("p/fixture-beta/v1/index.html")
    assert badge in built.text("catalog/fixture-cat-reviewed/index.html")
    assert badge not in built.text("catalog/fixture-cat-open/index.html")


@pytest.mark.req("R-D-283")
def test_prize_links_to_the_posers_announcement_on_their_terms(built):
    text = "The prize is claimed on the poser's terms; this platform holds and pays out no money."
    for page in ("problems/index.html", A1, "p/fixture-alpha/index.html"):
        doc = built.doc(page)
        assert 'href="https://example.invalid/site-fixture/prize"' in doc.raw
        assert text in doc.text
    assert "prize" not in Doc(built.text("p/fixture-delta/d-0001/index.html")).raw.split("<main")[1].split(
        'class="actions"')[0].lower()


# ---------------------------------------------------------------------------
# Problem pages
# ---------------------------------------------------------------------------

@pytest.mark.req("R-D-49", "R-D-51", "R-D-52", "R-D-53", "R-D-54", "R-D-55", "R-D-57", "R-D-58")
def test_problem_page_content(built):
    doc = built.doc(A1)
    assert re.search(r'data-fact="group">Open · record<', doc.raw)
    assert re.search(r'data-fact="field">classical mechanics, statistical physics<', doc.raw)
    assert re.search(r'data-fact="track">numeric<', doc.raw)
    record = Doc(doc.section("record")).text
    assert "[12.3000, 12.3001] by alice" in record
    statement = Doc(doc.section("statement")).text
    assert "Synthetic statement for the site tests." in statement and "Not a physics problem" in statement
    baseline = doc.section("baseline")
    assert 'data-fact="baseline-kind">published value and recomputed enclosure<' in baseline
    assert '<a href="https://example.invalid/site-fixture/fixture-alpha/a-0001" rel="nofollow">' in baseline
    assert "12.345" in baseline
    formal = built.doc("p/fixture-beta/v1/index.html")
    # a proof of a provisional statement is valid only (PRD L252, R-A-188, CONF4-02): lena's is first
    # by priority, and neither proof holds the credit, in the record section, a badge or the description
    valid_only = "Valid proof by lena; credit starts when the statement is reviewed"
    assert valid_only in Doc(formal.section("record")).text and "Credit held by" not in formal.text
    assert "holds the record now" not in formal.raw and "set a record" not in formal.text
    assert formal.all("meta", name="description")[0]["content"].endswith(valid_only + ".")
    delta = built.doc("p/fixture-delta/d-0001/index.html")        # a satisfy instance: the first holds it
    assert "Credit held by nina" in Doc(delta.section("record")).text
    assert delta.all("meta", name="description")[0]["content"].endswith("Credit held by nina.")
    assert re.search(r'data-fact="track">formal<', formal.raw)
    assert "browse-only for now" in formal.text
    assert 'data-fact="baseline-kind">none<' in built.text("p/fixture-alpha/a-0006/index.html")


@pytest.mark.req("R-D-56")
def test_problem_page_charts_the_record_history_as_svg(built):
    doc = built.doc(A1)
    hist = doc.section("history")
    assert "<svg" in hist and "<canvas" not in hist
    circles = re.findall(r'<circle class="pt pt-([a-z-]+)"', hist)
    scored = [h for h in next(i for i in LB["instances"] if i["id"] == "fixture-alpha/a-0001")["history"]
              if h["score"] and h["kind"] in ("literature", "record")]
    assert circles == [h["kind"] for h in scored] == ["literature", "record"]
    rows = re.findall(r'<tr data-history-kind="([a-z-]+)">', hist)
    assert rows == ["literature", "record", "revoked"]


@pytest.mark.req("R-D-61", "R-D-63", "R-D-64", "R-B-21")
@pytest.mark.parametrize("pid,second", [("fixture-alpha/a-0001", "problems/fixture-alpha/verifier.py"),
                                        ("fixture-delta/d-0001", "problems/fixture-delta/verifier.py"),
                                        ("fixture-beta/v1", "problems/fixture-beta/Challenge.lean")])
def test_problem_page_has_exactly_four_actions(built, rich, pid, second):
    page = f"p/{pid}/index.html"
    doc = built.doc(page)
    block = re.search(r'<ul class="actions" data-actions[^>]*>(.*?)</ul>', doc.raw, re.S).group(1)
    items = re.findall(r"<li>(.*?)</li>", block, re.S)
    assert len(items) == 4
    assert target(page, re.search(r'href="([^"]+)"', items[0]).group(1))[0] == f"bundles/{pid.split('/')[0]}.zip"
    assert re.search(r'href="([^"]+)"', items[1]).group(1) == \
        f"https://github.com/{fd.SLUG}/blob/{rich[2]}/{second}"
    line = Doc(items[3]).text
    assert f"{BASE_URL}join.txt" in line and f"Work on {pid}." in line
    assert doc.raw.count("data-actions") == 1


@pytest.mark.req("R-A-26", "R-B-15", "R-D-62")
def test_attempt_log_action_opens_the_problems_issue(built):
    for pid in ("fixture-alpha/a-0001", "fixture-alpha/a-0003"):
        doc = built.doc(f"p/{pid}/index.html")
        assert f'<a href="https://github.com/{fd.SLUG}/issues/42">Open the attempt log (issue #42)</a>' in doc.raw
    assert f'href="https://github.com/{fd.SLUG}/issues/7"' in built.text("p/fixture-delta/d-0001/index.html")
    # A family whose problem.yaml names no issue gets a prefilled new-issue link, labeled as such.
    beta = built.text("p/fixture-beta/v1/index.html")
    assert f'href="https://github.com/{fd.SLUG}/issues/new?title=Attempt%20log%3A%20fixture-beta' in beta
    assert "Start the attempt log" in beta


@pytest.mark.req("R-D-59", "R-A-89", "R-A-21")
def test_each_result_lists_exactly_the_claims_the_index_states(built):
    for inst in LB["instances"]:
        if inst.get("selftest"):
            continue
        doc = built.doc(f"p/{inst['id']}/index.html")
        for r in inst["results"]:
            anchor = build_site.anchor_for(r)
            body = re.search(rf'<article class="result" id="{anchor}".*?</article>', doc.raw, re.S).group(0)
            shown = dict(re.findall(r'<div class="claim" data-claim="([a-z_]+)" data-value="([^"]*)">', body))
            assert shown == {k: str(v) for k, v in r["claims"].items()}, (inst["id"], r["login"])


@pytest.mark.req("R-A-21")
def test_claims_state_what_was_checked_and_by_whom(built, rich):
    doc = built.doc(A1)
    alice = _result(doc, "alice")
    assert f'<a href="{fd.RUN_URL.format(n=5001)}">gh-5001-1</a>' in alice
    spec = next(i for i in LB["instances"] if i["id"] == "fixture-alpha/a-0001")["spec_id"]
    assert f'title="{spec}"' in alice
    env = build_site.o.spec_manifest(rich[0], "fixture-alpha/a-0001")[0]["env_id"]
    assert f'environment <code title="{env}">' in alice
    dec = f"decisions/fixture-alpha/a-0001/{build_site.o.bare_hex(fd.sub('alice', 'fixture-alpha/a-0001'))}.yaml"
    assert f'href="https://github.com/{fd.SLUG}/blob/{rich[2]}/{dec}"' in alice
    assert "by reviewer fixture-reviewer, 2026-11-15" in Doc(alice).text
    delta = built.text("p/fixture-delta/d-0001/index.html")
    assert "decisions/fixture-delta/d-0001/instance.yaml" in delta and "fixture-domain-reviewer" in delta


@pytest.mark.req("R-C-132")
def test_improvement_over_literature_only_after_the_literature_check_is_recorded(built):
    phrase = "Improvement over cited literature"
    doc = built.doc(A1)
    assert phrase in Doc(_result(doc, "alice")).text
    assert phrase not in Doc(_result(doc, "bob")).text
    assert "Literature check pending: no claim over the cited literature" in Doc(_result(doc, "bob")).text
    a4 = built.doc("p/fixture-alpha/a-0004/index.html")
    assert phrase not in a4.text
    lit = [(i["id"], r["login"]) for i in LB["instances"] for r in i["results"]
           if r["claims"]["literature"] == "confirmed"]
    assert lit == [("fixture-alpha/a-0001", "alice")]
    for rel in built.pages():
        if rel in (A1, "leaderboard/index.html"):
            continue
        assert phrase not in built.text(rel), rel


@pytest.mark.req("R-B-131")
def test_pending_reverification_score_is_marked_historical(built):
    doc = built.doc(A1)
    carol = _result(doc, "carol")
    assert "data-historical" in carol and "Historical score" in Doc(carol).text
    for login in ("alice", "bob", "erin"):
        assert "data-historical" not in _result(doc, login), login


@pytest.mark.req("R-B-168", "R-A-155")
def test_published_interval_is_labeled_an_assumption(built):
    for iid in ("a-0001", "a-0002", "a-0004"):
        doc = built.doc(f"p/fixture-alpha/{iid}/index.html")
        para = re.search(r"<p data-published-interval>(.*?)</p>", doc.raw, re.S).group(1)
        text = Doc(para).text
        assert "assumption about the publication, not a certified bound" in text
        assert text.count("certified") == 1


@pytest.mark.req("R-B-242")
def test_meta_is_labeled_the_authors_own_declaration(built):
    doc = built.doc(A1)
    metas = re.findall(r'<p class="meta" data-self-declared>(.*?)</p>', doc.raw)
    assert len(metas) == 8
    assert all(m.startswith("Self-declared by the author: ") for m in metas)
    beta = built.doc("p/fixture-beta/v1/index.html")
    assert beta.raw.count("data-self-declared") == 2


@pytest.mark.req("R-C-118", "R-C-147", "R-D-265")
def test_original_discovery_and_improvement_are_shown_with_the_derived_chain(built):
    """D-031 as amended by D-039 (a) and D-047: every declared derivation is an improvement, here
    the literature baseline (alice, who set the record); a record naming nothing (kim) is an
    original discovery; a copy (hank) is neither (D-033). On this minimize instance an in-effect
    result that set no record (bob, who names alice's merged result) is neither too (D-047), and
    its derivation chain is still shown."""
    doc = built.doc(A1)
    alice, bob, hank = (_result(doc, n) for n in ("alice", "bob", "hank"))
    kim = _result(built.doc("p/fixture-alpha/a-0004/index.html"), "kim")
    assert 'data-origin="improvement"' in alice and "Later improvement" in Doc(alice).text
    assert "the literature baseline of fixture-alpha/a-0001" in alice
    assert 'data-origin="unranked" data-origin-reason="no-record"' in bob and "Later improvement" not in Doc(bob).text
    assert "Set no record, so it counts as neither an original discovery nor an improvement" in Doc(bob).text
    chain = re.search(r'<p class="origin"[^>]*>(.*?)</p>', bob, re.S).group(1)
    assert chain.count("<a ") == 2 and " ← " in chain
    assert re.search(r"alice&#39;s result [0-9a-f]{12} on fixture-alpha/a-0001", chain)
    assert 'data-origin="original"' in kim and "Original discovery" in Doc(kim).text
    assert 'data-origin="unranked" data-origin-reason="copy"' in hank and "Original discovery" not in Doc(hank).text
    assert "counts neither as an original discovery nor as an improvement" in Doc(hank).text


def _origin_labels(built) -> dict[str, dict[str, int]]:
    """Per login, the "original" and "improvement" labels on every instance page, whatever the
    result's status or the instance (warm-up and self-test pages included): exactly the results
    the index counts (D-031). Every other result is labelled "unranked" (CONF3-02)."""
    out: dict[str, dict[str, int]] = {}
    for pid in (i["id"] for i in LB["instances"]):
        raw = built.text(f"p/{pid}/index.html")
        for login, body in re.findall(
                r'<article class="result" id="[^"]+" data-status="[a-z-]+">\s*<h3><strong>([^<]+)</strong>(.*?)</article>',
                raw, re.S):
            kind = re.search(r'data-origin="([a-z]+)"', body).group(1)
            assert kind in ("original", "improvement", "unranked"), (pid, login, kind)
            if kind != "unranked":
                row = out.setdefault(login, {"originals": 0, "improvements": 0})
                row["originals" if kind == "original" else "improvements"] += 1
    return out


@pytest.mark.req("R-C-118", "R-C-148", "R-D-265")
def test_the_leaderboard_shows_originals_and_improvements_side_by_side(built):
    doc = built.doc("leaderboard/index.html")
    section = doc.section("origins")
    rows = re.findall(r'<tr data-login="([^"]+)"><td>[^<]+</td><td class="num" data-originals>(\d+)</td>'
                      r'<td class="num" data-improvements>(\d+)</td></tr>', section)
    shown = {login: {"originals": int(a), "improvements": int(b)} for login, a, b in rows}
    index = {p["login"]: {"originals": p["originals"], "improvements": p["improvements"]}
             for p in LB["people"] if p["originals"] or p["improvements"]}
    assert shown == index and shown["alice"] == {"originals": 0, "improvements": 1}
    assert "hank" not in shown and "judy" not in shown          # a copy and a warm-up count for neither
    assert "bob" not in shown and "ivan" not in shown           # in effect on record instances, set no record (D-047)
    assert "lena" not in shown and "mike" not in shown          # proofs of a provisional statement (PRD L252)
    note = Doc(section).text
    assert "On a minimize or maximize problem only a result that set a record counts" in note
    assert "a baseline reproduction, or any other result that set no record, counts as neither" in note
    assert "On the other problems only the first correct result counts" in note                 # RULES 5.7
    assert "a proof counts only once its Lean statement is reviewed" in note                    # PRD L252
    assert "On the other problems every result in effect counts" not in note
    assert [r[0] for r in rows] == sorted(shown, key=lambda k: (-shown[k]["originals"], -shown[k]["improvements"], k))
    assert '<a href="#origins">' in doc.raw
    # every result page agrees with the counts: the labels sum to the index numbers
    assert _origin_labels(built) == index


def test_an_empty_leaderboard_says_so_for_the_origins_too(tmp_path, rich):
    index = Path(shutil.copytree(fd.DATA, tmp_path / "index"))
    lb = json.loads((index / "leaderboard.json").read_bytes())
    for p in lb["people"]:
        p["originals"] = p["improvements"] = 0
    (index / "leaderboard.json").write_bytes(fd._dump(lb))
    files = build_site.build(rich[0], index, tmp_path / "out")
    section = Doc(files["leaderboard/index.html"].decode()).section("origins")
    assert "No results yet." in section and "data-originals" not in section


# What build_index's `_origins` counts on the fixture, written out by hand from fixture_data.py
# (D-031 as amended by D-039 a and D-047; RULES 5.7; PRD L252): (instance, login) -> origin for
# the three counted results, and the reason for every other result. Every result on a self-test
# instance is "self-test" (the deployed index is built without --include-selftest, RULES 7).
COUNTED = {("fixture-alpha/a-0001", "alice"): ("improvement", "Later improvement"),
           ("fixture-alpha/a-0004", "kim"): ("original", "Original discovery"),
           ("fixture-delta/d-0001", "nina"): ("original", "Original discovery")}
NOT_COUNTED = {("fixture-alpha/a-0001", "bob"): "no-record",           # in effect, set no record
               ("fixture-alpha/a-0001", "carol"): "not-in-effect",     # pending re-verification
               ("fixture-alpha/a-0001", "dave"): "not-in-effect",      # merged, awaiting its record
               ("fixture-alpha/a-0001", "erin"): "not-in-effect",      # revoked
               ("fixture-alpha/a-0001", "frank"): "not-in-effect",     # rejected
               ("fixture-alpha/a-0001", "gina"): "not-in-effect",      # record failed
               ("fixture-alpha/a-0001", "hank"): "copy",
               ("fixture-alpha/a-0002", "ivan"): "no-record",          # stale reference: no record
               ("fixture-alpha/a-0003", "judy"): "warm-up",            # holds the warm-up's record
               ("fixture-beta/v1", "lena"): "provisional-statement",   # first proof, statement provisional
               ("fixture-beta/v1", "mike"): "provisional-statement"}
NEUTRAL = "Not counted in any ranking."


@pytest.mark.req("R-C-149", "R-A-188")
def test_every_result_the_index_does_not_count_shows_the_neutral_label(built):
    """CONF3-02: the origin label on a result page agrees with what the index counts. A result
    that is not in effect (revoked, rejected, record failed, awaiting its record, pending
    re-verification), a copy, a result on a warm-up or a self-test (the holder included), and a
    proof of a provisional statement show the neutral label with its reason, never "Original
    discovery" or "Later improvement"."""
    seen: dict[tuple[str, str], str] = {}
    for inst in LB["instances"]:
        pid = inst["id"]
        raw = built.text(f"p/{pid}/index.html")
        for r in inst["results"]:
            key = (pid, r["login"])
            body = re.search(rf'<article class="result" id="{re.escape(build_site.anchor_for(r))}"[^>]*>(.*?)</article>',
                             raw, re.S).group(1)
            attrs, label = re.search(r'<p class="origin"([^>]*)>(.*?)</p>', body, re.S).groups()
            text = Doc(label).text
            if key in COUNTED:
                kind, words = COUNTED[key]
                assert attrs == f' data-origin="{kind}"', key
                assert text.startswith(words) and NEUTRAL not in text, key
            else:
                why = "self-test" if inst.get("selftest") else NOT_COUNTED[key]
                assert attrs == f' data-origin="unranked" data-origin-reason="{why}"', key
                assert text.startswith(NEUTRAL), key
                assert "Original discovery" not in Doc(body).text and "Later improvement" not in Doc(body).text, key
            seen[key] = r["status"]
    assert set(COUNTED) | set(NOT_COUNTED) <= set(seen)          # the tables name only results of the fixture
    assert {"revoked", "rejected", "record-failed", "awaiting-record", "pending-reverification"} <= set(seen.values())
    selftest = [r for i in LB["instances"] if i.get("selftest") for r in i["results"]]
    assert selftest and any(r["holds_record"] for r in selftest)      # the self-test holder was checked


def test_every_origin_the_index_can_give_has_its_label():
    """The site labels by build_index.origin: each counted kind and each reason has its text."""
    assert set(build_site.ORIGIN_LABELS) == set(build_site.build_index.COUNTED)
    assert set(build_site.NOT_COUNTED_REASONS) == set(build_site.build_index.UNCOUNTED)


@pytest.mark.req("R-D-63", "R-D-05")
def test_every_agent_line_is_absolute_and_has_a_copy_button_that_needs_javascript(built):
    """CONF-02/18: with --base-url the line reads `Read <base>join.txt and follow it.`; the Copy button
    is a real <button>, hidden until tables.js shows it, so with JavaScript off only the selectable
    line remains."""
    pages = [p for p in built.pages() if "data-agent-line" in built.text(p)]
    assert A1 in pages and len(pages) > 5
    for rel in pages:
        doc = built.doc(rel)
        lines = re.findall(r'<code class="agent-line" data-agent-line>([^<]*)</code>', doc.raw)
        assert len(lines) == 1, rel
        assert lines[0].startswith(f"Read {BASE_URL}join.txt and follow it."), (rel, lines[0])
        buttons = [a for a in doc.all("button") if "data-copy" in a]
        assert len(buttons) == 1 and buttons[0].get("type") == "button" and "hidden" in buttons[0], rel
        assert [a for a in doc.all("span") if "data-copy-status" in a and a.get("role") == "status"], rel
        script = "assets/field.js" if rel == "index.html" else "assets/tables.js"     # D-034 (a)
        assert any(s.get("src", "").endswith(script) for s in doc.all("script")), rel
    assert "Read https://example.invalid/opp-site/join.txt and follow it. Work on fixture-alpha/a-0001." \
        in built.text(A1)
    assert "index.html" in pages
    js = (fd.REPO / "site/assets/tables.js").read_text()
    assert 'querySelectorAll("button[data-copy]")' in js and 'execCommand("copy")' in js
    assert "button.hidden = false" in js


@pytest.mark.req("R-C-150")
def test_warmups_appear_in_recent_results_and_on_their_page(built):
    for page, section in (("leaderboard/index.html", "recent"), ("index.html", "recent")):
        assert "fixture-alpha/a-0003" in Doc(built.doc(page).section(section)).text, page
    a3 = built.doc("p/fixture-alpha/a-0003/index.html")
    assert "judy" in Doc(a3.section("results")).text
    assert 'data-fact="group">Warm-up<' in a3.raw


def test_result_statuses_and_audit_flags_are_shown_as_the_index_states(built):
    doc = built.doc(A1)
    found = re.findall(r'<article class="result" id="[^"]+" data-status="([a-z-]+)">\s*<h3><strong>([a-z]+)', doc.raw)
    assert {login: status for status, login in found} == {
        "alice": "in-effect", "bob": "in-effect", "carol": "pending-reverification", "dave": "awaiting-record",
        "erin": "revoked", "frank": "rejected", "gina": "record-failed", "hank": "in-effect"}
    assert "a copy never sets a record" in Doc(_result(doc, "hank")).text
    assert 'data-audit="contradicted"' in built.text("p/fixture-alpha/a-0002/index.html")
    assert 'data-audit="audit-error"' in built.text("p/fixture-alpha/a-0003/index.html")
    assert "Merged, awaiting their record" in doc.text and "Pending re-verification" in doc.text


@pytest.mark.parametrize("iid,state", [("a-0002", "stale"), ("a-0006", "unverified")])
def test_stale_and_unverified_references_read_pending_reverification(built, iid, state):
    doc = built.doc(f"p/fixture-alpha/{iid}/index.html")
    para = Doc(re.search(r"<p data-reference-state>(.*?)</p>", doc.raw, re.S).group(1)).text
    assert para.startswith("Reference pending re-verification")
    assert "no result sets a record here and no literature claim is made" in para
    assert "our judge's certified enclosure" not in doc.text
    hist = re.findall(r'<tr data-history-kind="([a-z-]+)">', doc.section("history"))
    assert hist == [f"reference-{state}"]
    current = built.doc("p/fixture-alpha/a-0001/index.html")
    assert "our judge's certified enclosure for the reference configuration, under the current specification" \
        in current.text


@pytest.mark.req("R-D-82", "R-D-83", "R-D-84")
def test_every_page_has_its_own_title_description_and_preview_tags(built):
    titles, descriptions = {}, {}
    for rel in built.pages():
        doc = built.doc(rel)
        title = re.search(r"<title>(.*?)</title>", doc.raw, re.S).group(1)
        desc = doc.all("meta", name="description")[0]["content"]
        og_t = doc.all("meta", property="og:title")[0]["content"]
        og_d = doc.all("meta", property="og:description")[0]["content"]
        assert title and desc and og_t and og_d, rel
        assert og_d == desc
        titles.setdefault(title, []).append(rel)
        if re.fullmatch(r"p/[^/]+/[^/]+/index\.html", rel):
            descriptions.setdefault(desc, []).append(rel)
    assert [v for v in titles.values() if len(v) > 1] == []
    assert [v for v in descriptions.values() if len(v) > 1] == []
    a1 = built.doc(A1)
    assert "fixture-alpha/a-0001" in a1.all("meta", property="og:title")[0]["content"]
    assert "[12.3000, 12.3001] by alice" in a1.all("meta", name="description")[0]["content"]


@pytest.mark.req("R-A-191", "R-A-192")
def test_catalog_entries_have_static_pages_and_the_list_shows_the_verifiable_slice(built, rich):
    catalog = built.doc("catalog/index.html")
    slices = re.findall(r"<td data-slice>(.*?)</td>", catalog.raw)
    assert len(slices) == 2 and all(s == "Synthetic verifiable slice: check a finite case." for s in slices)
    for c in INDEX["catalog"]:
        rel = f"catalog/{c['id']}/index.html"
        doc = built.doc(rel)
        assert "<script" not in doc.raw, "a catalog page is complete without JavaScript"
        entry = build_site.o.load_yaml(rich[0] / "catalog" / f"{c['id']}.yaml")
        assert entry["summary"] in doc.text and entry["verifiable_slice"] in doc.text


@pytest.mark.req("R-D-17")
def test_the_draft_queue_is_its_own_labeled_page_apart_from_the_catalog(built):
    queue = built.doc("drafts/index.html")
    assert "<h1>Draft queue</h1>" in queue.raw
    assert "Site fixture gamma (synthetic draft family)" in queue.text
    assert "Site fixture catalog entry (draft)" in queue.text
    assert "fixture-alpha/a-0005" in queue.text
    for page in ("problems/index.html", "catalog/index.html", "index.html"):
        counters = re.findall(r'<p class="(?:counts|group-counts)">(.*?)</p>', built.text(page), re.S)
        assert counters, page
        assert not [c for c in counters if "drafts/" in c], f"{page}: a counter links the draft queue"


# ---------------------------------------------------------------------------
# Leaderboard and Lean track
# ---------------------------------------------------------------------------

@pytest.mark.req("R-D-18", "R-D-19", "R-E-193", "R-C-137", "R-E-192", "R-A-96")
def test_leaderboard_views_main_first_agents_secondary_and_self_reported(built):
    doc = built.doc("leaderboard/index.html")
    order = re.findall(r'<section class="view[^"]*" id="([a-z-]+)" data-view', doc.raw)
    assert order == ["records", "formalizations", "resolved", "curation", "origins", "recent", "agents"]
    titles = re.findall(r'<section class="view[^"]*" id="[a-z-]+" data-view="[a-z-]+">\s*<h2>(.*?)</h2>', doc.raw)
    assert titles == ["Numerical records", "Formalizations", "Open challenges resolved",
                      "Curation and infrastructure", "Original discoveries and improvements", "Recent results",
                      "Models and agents (self-reported)"]
    agents = doc.section("agents")
    assert "data-self-reported" in agents
    assert re.findall(r'<th scope="col">([^<]*)</th>', agents)[:2] == ["Agent (self-reported)", "Model (self-reported)"]
    nav = re.search(r'<nav class="views".*?</nav>', doc.raw, re.S).group(0)
    assert nav.index("#records") < nav.index("#agents")
    assert 'class="view view-secondary" id="agents"' in doc.raw


@pytest.mark.req("R-C-139")
def test_records_are_shown_per_family_next_to_per_instance(built):
    doc = built.doc("leaderboard/index.html")
    records = doc.section("records")
    assert '<h3 id="records-per-family">Per family</h3>' in records
    assert '<h3 id="records-per-instance">Per instance</h3>' in records
    fam = re.search(r'id="records-per-family">.*?<tbody>(.*?)</tbody>', records, re.S).group(1)
    assert Doc(fam).text == "fixture-alpha 4 2 alice, kim"
    inst = re.search(r'id="records-per-instance">.*?<tbody>(.*?)</tbody>', records, re.S).group(1)
    assert len(re.findall(r"<tr>", inst)) == 4


@pytest.mark.req("R-E-86", "R-E-118", "R-E-129", "R-D-145")
def test_lean_page_says_browse_only_when_the_formal_track_is(built):
    doc = built.doc("lean/index.html")
    assert 'data-track-formal="browse-only"' in doc.raw and 'data-track-formal="open"' not in doc.raw
    assert "browse-only for now" in doc.text
    assert re.findall(r"<li><code>([^<]+)</code></li>", doc.section("axioms")) == \
        build_site.o.schema("problem")["properties"]["formal"]["properties"]["permitted_axioms"]["items"]["enum"]
    assert 'href="../p/fixture-beta/v1/"' in doc.section("formal-problems")


# ---------------------------------------------------------------------------
# Statement Markdown is hostile input
# ---------------------------------------------------------------------------

def test_statement_markdown_is_rendered_safely(built, rich):
    st = built.doc(A1).section("statement")
    assert "<script" not in st and "<b>" not in st
    assert "&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;" in st
    hrefs = re.findall(r'href="([^"]*)"', st)
    assert not [h for h in hrefs if h.lower().startswith(("javascript:", "http:", "data:", "vbscript:"))]
    assert "<a>script link</a>" in st and "<a>plain http link</a>" in st
    assert "<img" not in st and '[image: remote image]' in st
    assert f'href="https://github.com/{fd.SLUG}/blob/{rich[2]}/problems/fixture-alpha/verifier.py"' in st
    assert r'<span class="math" data-math="inline">\(a_i * b_j\)</span>' in st
    assert r'\[E = \sum_{i&lt;j} \frac{1}{|u_i - u_j|}\]' in st
    assert "code with $dollar$ signs is code" in st
    assert "<h2>Site fixture alpha</h2>" in st, "statement headings shift one level under the page heading"
