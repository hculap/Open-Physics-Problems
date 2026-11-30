"""S5's page rule (tools/dev/checks s5_page_statuses) on pages build_site really writes (CONF5-04): a result
in effect is one article with data-status in-effect; a merged file that awaits its record is no article."""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "dev"))
import accept  # noqa: E402,F401  (checks reads its types from accept)
import checks  # noqa: E402
import fixture_data as fd  # noqa: E402

PAGE = "p/fixture-alpha/a-0001/index.html"


def _instance(pid: str) -> dict:
    lb = json.loads((fd.DATA / "leaderboard.json").read_text(encoding="utf-8"))
    return next(i for i in lb["instances"] if i["id"] == pid)


def test_a_result_in_effect_is_one_article_in_effect_on_the_built_page(built):
    page = built.text(PAGE)
    results = _instance("fixture-alpha/a-0001")["results"]
    assert any(r["status"] == "in-effect" for r in results)
    for r in results:
        want = ["in-effect"] if r["status"] == "in-effect" else [r["status"]]
        assert checks.s5_page_statuses(page, checks.result_anchor(r)) == want, r["path"]
    assert len({checks.result_anchor(r) for r in results}) == len(results)


def test_a_merged_file_awaiting_its_record_is_no_article_on_the_built_page(built):
    """The reviewer's repro shape: a merged file awaiting its record is listed as a list item, which S5's
    article rule never matches, whatever anchor it looks for."""
    import re
    page = built.text(PAGE)
    waiting = _instance("fixture-alpha/a-0001")["awaiting_record"]
    assert waiting, "the fixture has a merged file awaiting its record"
    for w in waiting:
        name = w["path"].rsplit("/", 1)[-1]
        items = [li for li in re.findall(r"<li\b.*?</li>", page, re.S) if name in li]
        assert items, f"the page lists {name} as awaiting its record"
        for li in items:
            assert "<article" not in li
            assert checks.s5_page_statuses(li, checks.result_anchor(w)) == []
