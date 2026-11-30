"""A record family's proven bound (problem.yaml `bound`, PRD List L116) on its pages, with its kind.
The fixture families carry none, so these tests add one to a fresh copy of the fixture main and
rebuild through the real index builder. The values are synthetic test text, not bounds."""
from __future__ import annotations

import re

import fixture_data as fd
import oppcore as o
import pytest
import repos
import yaml
from chainbuild import chain

BOUNDS = {
    "fixture-alpha": {"kind": "lower", "value": "1.5", "source": "https://example.invalid/site-fixture/bound"},
    # the value is decimal text (RULES 1.6); the source is free text, so the planted markup sits there
    "fixture-beta": {"kind": "upper", "value": "7", "source": "<b>Synthetic</b> site test source, not a reference"},
}


@pytest.fixture(scope="module")
def bounded(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("bound")
    main, records, _m, _r = fd.make_repos(tmp / "repos")
    for fid, bound in BOUNDS.items():
        path = main / "problems" / fid / "problem.yaml"
        text = path.read_text(encoding="utf-8")
        assert "\nbound:" not in text
        text = text.replace("\nproposer:", "\nbound:\n" + "".join(
            f"  {k}: {yaml.safe_dump(v, default_style='\"').strip()}\n" for k, v in bound.items()) + "proposer:", 1)
        path.write_text(text, encoding="utf-8")
        assert o.validate(yaml.safe_load(text), "problem") == [], fid
        assert yaml.safe_load(text)["bound"] == bound
    repos.git(main, "commit", "-q", "-a", "--no-verify", "-m", "test: add a bound", when="2026-11-21T12:00:00Z")
    _index, site = chain(main, records, tmp / "build")
    return main, site


def _bound_items(raw: str) -> list[str]:
    return re.findall(r'<li data-bound="[a-z]+">.*?</li>', raw, re.S)


@pytest.mark.req("R-A-68")
def test_the_family_and_every_instance_page_show_the_bound_with_its_kind(bounded):
    main, site = bounded
    alpha_pages = [p for p in site.files if p.startswith("p/fixture-alpha/") and p.endswith(".html")]
    assert len(alpha_pages) > 1
    for page in alpha_pages:
        items = _bound_items(site.text(page))
        assert items == ['<li data-bound="lower">Proven lower bound: <span class="num">1.5</span>, '
                         'from <a href="https://example.invalid/site-fixture/bound" rel="nofollow">'
                         'https://example.invalid/site-fixture/bound</a></li>'], page
    for page in [p for p in site.files if p.startswith("p/fixture-beta/") and p.endswith(".html")]:
        items = _bound_items(site.text(page))
        assert items == ['<li data-bound="upper">Proven upper bound: <span class="num">7</span>, from '
                         '&lt;b&gt;Synthetic&lt;/b&gt; site test source, not a reference</li>'], page
        assert "<b>Synthetic</b>" not in site.text(page)                   # the source is text, never markup


def test_a_family_without_a_bound_shows_none(built):
    for page in [p for p in built.files if p.startswith("p/") and p.endswith(".html")]:
        assert "data-bound" not in built.text(page) and "Proven lower bound" not in built.text(page), page
