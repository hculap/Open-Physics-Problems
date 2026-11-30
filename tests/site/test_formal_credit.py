"""CONF4-02: a proof of a provisional Lean statement is shown as valid only, through the real builders.

A `main` and `records` pair from the index tests' Scenario (tests/index/scenario.py), with the real
AGENTS.md, path policy and pinned formal environment, goes through tools/build_index.py into
tools/build_site.py; nothing between the two builders is hand-written. Before the statement is
reviewed the instance page names the valid proof and says when credit starts, with no record badge
and no credit claim in its description or history; once it is reviewed, the first proof holds the
credit (PRD L252, RULES 1.2 and 5.7, R-A-188). Every value is synthetic test data.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import oppcore as o
import pytest
from chainbuild import chain
from sitecheck import Doc

REPO = Path(__file__).resolve().parents[2]
if str(REPO / "tests" / "index") not in sys.path:
    sys.path.insert(0, str(REPO / "tests" / "index"))

from scenario import Scenario  # noqa: E402

PID = "lean/v1"
PAGE = f"p/{PID}/index.html"
VALID_ONLY = "Valid proof by lena; credit starts when the statement is reviewed"


def _scenario(tmp: Path) -> Scenario:
    sc = Scenario(tmp / "repos")
    sc.family("lean", track="formal", kind="formalize", objective="satisfy", review="provisional")
    sc.set_family("lean", references=["Synthetic site test source, not a reference <https://example.invalid/lean>"])
    for rel in ("AGENTS.md", "contracts/path-policy.yaml", *o.FORMAL_ENV_FILES):
        sc.write(sc.main, rel, (REPO / rel).read_bytes())
    sc.record(sc.solution(PID, "lena", "l"), None, run="gh-10-1", first_seen="2026-11-02T00:00:00Z", pr=2)
    sc.record(sc.solution(PID, "mike", "m"), None, run="gh-11-1", first_seen="2026-11-03T00:00:00Z", pr=3)
    return sc


def _build(sc: Scenario, tmp: Path) -> Doc:
    sc.commit()
    _index, site = chain(sc.main, sc.records, tmp)
    return Doc(site.text(PAGE))


def _description(doc: Doc) -> str:
    return doc.all("meta", name="description")[0]["content"]


@pytest.mark.req("R-A-188", "R-C-85")
def test_a_proof_of_a_provisional_statement_is_shown_as_valid_only_on_the_built_page(tmp_path):
    sc = _scenario(tmp_path)
    doc = _build(sc, tmp_path / "provisional")
    record = Doc(doc.section("record")).text
    assert VALID_ONLY in record and "Credit held by" not in record
    assert "holds the record now" not in doc.raw and "set a record" not in doc.text
    assert _description(doc).endswith(VALID_ONLY + ".") and "Credit held" not in _description(doc)
    assert re.findall(r'<tr data-history-kind="([a-z-]+)">', doc.section("history")) == []
    assert "No record history yet." in Doc(doc.section("history")).text
    for login in ("lena", "mike"):            # the neutral origin label on both proofs (CONF3-02)
        assert re.search(rf'<h3><strong>{login}</strong>.*?data-origin="unranked" '
                         r'data-origin-reason="provisional-statement"', doc.raw, re.S), login

    sc.set_family("lean", statement={"version": 1, "review": "reviewed"})
    doc = _build(sc, tmp_path / "reviewed")
    record = Doc(doc.section("record")).text
    assert "Credit held by lena" in record and "Valid proof by" not in record
    assert doc.raw.count("holds the record now") == 1
    assert _description(doc).endswith("Credit held by lena.")
    assert re.findall(r'<tr data-history-kind="([a-z-]+)">', doc.section("history")) == ["record"]


@pytest.mark.req("R-A-188")
def test_a_proof_on_a_self_test_or_warm_up_never_promises_credit_at_review(tmp_path):
    """A self-test or a warm-up earns no credit even once its statement is reviewed (RULES 5.4.6,
    PRD L674), so its page names the valid proof without saying when credit starts: the page must not
    contradict its own self-test banner and origin label (CONF4-02)."""
    sc = _scenario(tmp_path)
    sc.family("slean", track="formal", kind="warmup", objective="satisfy", review="provisional",
              selftest=True, state="draft")
    sc.record(sc.solution("slean/v1", "sam", "s"), None, run="gh-12-1", first_seen="2026-11-01T00:00:00Z", pr=4)
    sc.commit()
    _index, site = chain(sc.main, sc.records, tmp_path / "selftest")
    doc = Doc(site.text("p/slean/v1/index.html"))
    assert "results on it earn no credit" in doc.text                     # the self-test banner
    record = Doc(doc.section("record")).text
    assert "Valid proof by sam." in record and "credit starts" not in doc.text and "Credit held" not in doc.text
    assert _description(doc).endswith("Valid proof by sam.")
    assert 'data-origin="unranked" data-origin-reason="warm-up"' in doc.raw
    assert VALID_ONLY in Doc(site.text(PAGE)).text          # the ranked instance of the same build still says it
