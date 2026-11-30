"""R-A-01, the site half: every site page title carries the product name "Open Physics Problems".

tests/docs/test_language.py::test_product_name covers README.md, AGENTS.md and CONTRIBUTING.md, and
tests/site/test_s4_site.py::test_join_txt_is_byte_identical_to_agents_md shows join.txt is AGENTS.md.
This test covers the page titles: every page template extends base.html, no page template writes its
own document <title>, and base.html's title names the product for any page title.
"""
from __future__ import annotations

import re
from pathlib import Path

import jinja2
import pytest

REPO = Path(__file__).resolve().parents[2]
TEMPLATES = REPO / "site" / "templates"
NAME = "Open Physics Problems"


def page_templates() -> list[Path]:
    out = [p for p in sorted(TEMPLATES.glob("*.html")) if p.name != "base.html" and not p.name.startswith("_")]
    if not out:
        pytest.fail("site/templates has no page template")
    return out


@pytest.mark.req("R-A-01")
def test_every_site_page_title_names_the_product():
    for p in page_templates():
        text = p.read_text(encoding="utf-8")
        assert re.search(r'{%-?\s*extends\s+"base\.html"\s*-?%}', text), f"{p.name} does not extend base.html"
        # a <title> inside an inline <svg> labels a chart point; a document title would sit in <head>
        assert "<head" not in text and not re.search(r"^\s*<title>", text, re.M), p.name
    base = (TEMPLATES / "base.html").read_text(encoding="utf-8")
    [title_src] = re.findall(r"<title>.*?</title>", base, re.S)
    env = jinja2.Environment(autoescape=True)
    for page_title in (NAME, "Problems", "Thomson problem · n-0282", ""):
        rendered = env.from_string(title_src).render(title=page_title)
        assert NAME in rendered, (page_title, rendered)
