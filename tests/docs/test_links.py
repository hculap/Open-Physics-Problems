"""Every link in the public documents resolves inside the repository, and every cross-reference such as
(CONTRIBUTING.md, "Licenses") names a heading that exists."""
from __future__ import annotations

import re
from urllib.parse import unquote

import pytest

from docs_helpers import ALL_DOCUMENTS, DOCS, REPO, github_slug, links, read, sections


@pytest.mark.parametrize("name", ALL_DOCUMENTS)
def test_every_relative_link_resolves(name):
    for line, target in links(name):
        where = f"{name}:{line}: {target}"
        assert not re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I), \
            f"{where}: an external link; the documents link only to files in the repository"
        path, _, anchor = target.partition("#")
        path = unquote(path)
        assert not path.startswith("/"), f"{where}: links are relative to the document"
        resolved = (REPO / name).parent / path if path else REPO / name
        resolved = resolved.resolve()
        assert resolved == REPO or REPO in resolved.parents, f"{where}: points outside the repository"
        assert resolved.exists(), f"{where}: {resolved.relative_to(REPO)} does not exist"
        if anchor:
            assert resolved.is_file() and resolved.suffix == ".md", f"{where}: an anchor into a non-Markdown file"
            slugs = {github_slug(s.title) for s in sections(resolved.read_text(encoding="utf-8")) if s.level}
            assert anchor in slugs, f"{where}: no heading with the anchor #{anchor}"


@pytest.mark.parametrize("name", DOCS)
def test_cross_references_name_real_headings(name):
    text = read(name)
    refs = re.findall(r"\((README\.md|AGENTS\.md|CONTRIBUTING\.md), \"([^\"]+)\"\)", text)
    for doc, title in refs:
        titles = [s.title for s in sections(read(doc)) if s.level]
        assert any(title in t for t in titles), f"{name} refers to ({doc}, \"{title}\"), which has no such heading"


def test_path_policy_message_points_to_the_naming_rules():
    """contracts/path-policy.yaml's bad-solution-path message says 'see CONTRIBUTING.md'."""
    policy = read("contracts/path-policy.yaml")
    assert "see CONTRIBUTING.md" in policy
    naming = next(s for s in sections(read("CONTRIBUTING.md")) if s.title == "Solution files")
    assert "`problems/<family>/solutions/<instance>/<login>/<YYYY-MM-DD>-<h7>.json`" in naming.text
    assert "`problems/<family>/solutions/v<version>/<login>.lean`" in naming.text
