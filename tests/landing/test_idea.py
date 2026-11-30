"""Landing section 00 "The idea" (DECISIONS D-042): where it sits, what it says and how it lays out.

Its wording comes from the PRD's Summary and "Problem and thesis" (docs/PRD.md) and from the D-042
brief; "certified interval arithmetic" and "append-only" are the brief's, which the PRD states further
down (the Thomson verifier sketch and the records layout). Its beta note is D-040. These tests check
that the PRD's own sentences are present, that nothing the docs tests forbid is (a Lean throughput
figure, an unconfirmed Lean route), and that no digit is typed in."""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest
from landingcheck import REPO, SECTION_ORDER

sys.path.insert(0, str(REPO / "tests" / "docs"))
from test_language import THROUGHPUT, UNCONFIRMED_ROUTE  # noqa: E402  (the docs tests' own rules)

from sitecheck import Doc  # noqa: E402

PRD = (REPO / "docs" / "PRD.md").read_text(encoding="utf-8")
PRD_TOP = PRD[:PRD.index("## Goals, non-goals and metrics")]      # Summary and "Problem and thesis"
FLOW = [("The list", "#groups"), ("Your agent", "#how"), ("The judge", "#tracks"), ("Review", "#how"),
        ("The record", "#recent")]


def text_of(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def idea(site) -> str:
    raw = Doc(site.text("index.html")).section("idea")
    assert raw is not None, "no <section id=\"idea\">"
    return raw


@pytest.mark.req("R-D-26", "R-F-79")
@pytest.mark.S2
def test_section_00_comes_between_the_hero_and_01(rich, empty):
    assert SECTION_ORDER[:3] == ["hero", "idea", "groups"]
    for site in (rich[0], empty[0]):
        raw = site.text("index.html")
        ids = re.findall(r'<section class="(?:hero|band)" id="([a-z-]+)"', raw)
        assert ids[:3] == ["hero", "idea", "groups"], ids
        kickers = re.findall(r'<p class="kicker"><span class="idx">(\d\d)</span> ([^<]+)</p>', raw)
        assert kickers[0] == ("00", "The idea") and [k[0] for k in kickers] == ["00", "01", "02", "03", "04", "05", "06"]
        assert kickers[1] == ("01", "The list")


@pytest.mark.req("R-D-26")
def test_section_00_says_what_the_prd_says(rich):
    text = text_of(idea(rich[0]))
    # The PRD's own words, adapted only in grammar: the place, the rule, the judges and classes,
    # the five claims, and who does what.
    for phrase in ("An open problem, its verifier and its results in one place",
                   "a public list of open physics problems",
                   "solve it with their own AI agent",
                   "a pull request that adds one file",
                   "Physics has no place where an open problem, its verifier and a results board live together",
                   "A problem accepts submissions only once it has a deterministic, cheap verifier.",
                   "the Lean kernel on Physlib",
                   "certified interval arithmetic",
                   "Records:", "Objects:", "Theorems:",
                   "in the group that waits for a verifier",
                   "Five separate claims, each with its own evidence",
                   "We do not solve the problems",
                   "We research and group the list, ship the verifiers and the instructions, and review what comes in.",
                   "pinned CI job", "append-only record"):
        assert phrase in text, phrase
    claims = re.findall(r'<li data-claim="[a-z-]+">([^<]+)</li>', idea(rich[0]))
    assert ", ".join(claims) == "valid, platform record, improvement over literature, formalized, open problem resolved"
    assert ", ".join(claims) in PRD_TOP                       # the PRD's five claims, in its order
    for word in ("deterministic, cheap verifier", "Lean kernel", "Physlib", "dark matter", "quantum gravity",
                 "We do not solve the problems", "results board live together"):
        assert word in PRD_TOP, word                          # these key terms are the PRD top's own
    # The beta note (D-040): agents checked the content, no person has reviewed it yet.
    beta = re.search(r'<p class="note beta" data-beta>(.*?)</p>', idea(rich[0]), re.S)
    assert beta and "checked against their sources by agents" in beta.group(1) and "no person has reviewed them yet" in beta.group(1)


@pytest.mark.req("R-B-35", "R-E-205")
def test_section_00_has_no_figure_and_no_unconfirmed_lean_claim(rich, empty):
    for site in (rich[0], empty[0]):
        text = text_of(idea(site))
        assert not THROUGHPUT.findall(text), THROUGHPUT.findall(text)
        assert not UNCONFIRMED_ROUTE.findall(text), UNCONFIRMED_ROUTE.findall(text)
        assert re.findall(r"\d", text) == ["0", "0"], text        # only its index, 00
        # The formal track's state is section 05's to say; section 00 promises nothing about it.
        assert not re.search(r"\b(?:browse-only|open for submissions|reviewed statement)\b", text, re.I), text


@pytest.mark.req("R-D-26")
def test_section_00_flow_links_resolve(rich):
    raw = idea(rich[0])
    flow = re.search(r'<ol class="flow"[^>]*>(.*?)</ol>', raw, re.S)
    assert flow
    links = re.findall(r'<li><a href="(#[a-z-]+)">([^<]+)</a></li>', flow.group(1))
    assert [(t, h) for h, t in links] == FLOW
    page = rich[0].text("index.html")
    for href, _text in links:
        assert len(re.findall(rf'<section class="band" id="{href[1:]}"', page)) == 1, href


@pytest.mark.req("R-F-29")
@pytest.mark.S2
def test_section_00_lays_out_at_every_width(probe):
    idea_ = probe["idea"]
    assert set(idea_) == {"320x640", "390x844", "768x1024", "1440x900", "1920x1080"}
    for vp, r in idea_.items():
        assert r is not None, vp
        assert r["errors"] == [], vp
        assert r["order"][:3] == ["hero", "idea", "groups"] and r["kicker"] == "00 The idea", vp
        assert [(f["text"], f["href"]) for f in r["flow"]] == FLOW, vp
        for f in r["flow"]:
            assert f["target"] == "section" + f["href"], (vp, f)    # each step points at its section
            assert f["lines"] == 1, (vp, f)                          # and never breaks inside
            assert f["box"][2] <= r["client"], (vp, f)
        assert r["widest"] <= r["client"] + 0.5 and r["scroll_w"] == r["client"], vp
        for name in ("claims", "kinds"):                             # one item per row, in order, no overlap
            boxes = r[name]
            assert len(boxes) == {"claims": 5, "kinds": 3}[name], (vp, name)
            for prev, cur in zip(boxes, boxes[1:]):
                assert cur[1] >= prev[3] - 0.5 and abs(cur[0] - prev[0]) < 0.5, (vp, name, prev, cur)
