"""Checks over all three documents: the product name, English only, the root files, no invented figures and
no science beyond the problem files.

The name, English-only and root-file rows (R-A-01, R-A-13, R-B-62) also cover files outside this slice
(site page titles and site text, CODEOWNERS), so those tests carry no requirement marker; see the slice
report. The throughput and unconfirmed-route checks read the site's text sources too, so they carry theirs."""
from __future__ import annotations

import re
import unicodedata

import pytest

from docs_helpers import ALL_DOCUMENTS, DOCS, REPO, prose, read

# Non-ASCII characters the documents may use: the group separator "·" of the PRD's group names and a
# few typographic marks. A letter outside ASCII would be a sign of text in another language.
ALLOWED_NON_ASCII = set("·–—’“”…→×≈≤≥±")


@pytest.mark.req("R-B-62")
def test_root_documents_exist():
    for name in ALL_DOCUMENTS:
        assert (REPO / name).is_file(), name


@pytest.mark.req("R-A-01")
@pytest.mark.parametrize("name", DOCS)
def test_product_name(name):
    first = read(name).splitlines()[0]
    assert first.startswith("# ") and "Open Physics Problems" in first, first


@pytest.mark.parametrize("name", DOCS)
def test_english_only(name):
    odd = sorted({ch for ch in read(name) if ord(ch) > 127 and ch not in ALLOWED_NON_ASCII})
    assert not odd, f"{name}: characters outside English text: {[(c, unicodedata.name(c, '?')) for c in odd]}"


THROUGHPUT = re.compile(r"throughput|\d+\s+(?:Lean\s+)?(?:checks|proofs|jobs)\s+(?:an|per|each)\s+(?:hour|minute)",
                        re.I)
UNCONFIRMED_ROUTE = re.compile(r"WSL|virtual machine|macOS VM|own fork", re.I)


def site_text_sources() -> list[tuple[str, str]]:
    """The files the site's text comes from: its page templates and the builder's own strings. join.txt is
    AGENTS.md itself (tests/site checks the bytes), so the documents are scanned separately."""
    templates = sorted((REPO / "site" / "templates").glob("*.html"))
    if not templates:
        pytest.fail("site/templates/*.html is missing: the site text cannot be checked")
    files = templates + [REPO / "tools" / "build_site.py"]
    return [(p.relative_to(REPO).as_posix(), p.read_text(encoding="utf-8")) for p in files]


@pytest.mark.req("R-B-35")
def test_no_lean_throughput_figure_in_the_docs_or_on_the_site():
    """No Lean throughput is promised before it is measured (PRD "What GitHub Actions gives us"). The
    README's migration trigger "more than 200 Lean checks a day" is a labelled proposal, not a throughput."""
    for name, text in [(n, read(n)) for n in DOCS] + site_text_sources():
        found = THROUGHPUT.findall(text)
        assert not found, f"{name}: a Lean throughput figure before it is measured: {found}"


@pytest.mark.req("R-E-205", "R-D-154", "R-D-149", "R-D-150")
def test_no_page_promises_an_unconfirmed_lean_route():
    """Until a recorded run shows Bubblewrap starting under WSL2 (and the outside-account test confirms
    the macOS VM and fork routes), no site page and no join.txt text promises them. The documents may
    name them only as not confirmed (test_agents_md.py checks that wording); the site does not name them."""
    for name, text in site_text_sources():
        found = UNCONFIRMED_ROUTE.findall(text)
        assert not found, f"{name}: names an unconfirmed Lean route: {found}"
    for name in DOCS:
        for p in re.split(r"\n\s*\n", read(name)):
            if UNCONFIRMED_ROUTE.search(p) and "upstream" not in p:
                assert "not confirmed" in p, f"{name}: an unconfirmed Lean route without the caveat: {p[:160]}"


@pytest.mark.parametrize("name", DOCS)
def test_no_science_beyond_the_problem_files(name):
    """No baseline value, energy or score is typed into the documents: they point to the problem files."""
    long_decimals = re.findall(r"(?<![\w.])\d+\.\d{4,}(?![\w.])", prose(read(name)))
    assert not long_decimals, f"{name}: numbers that look like scientific values: {long_decimals}"
    blocks = re.findall(r"^```[a-z]*\n(.*?)^```$", read(name), re.M | re.S)
    for block in blocks:
        found = re.findall(r"(?<![\w.])\d+\.\d{4,}(?![\w.])", block)
        assert not found, f"{name}: numbers that look like scientific values in a code block: {found}"


@pytest.mark.parametrize("name", DOCS)
def test_agents_never_set_published_or_reviewed(name):
    """The documents never tell an agent to write `state: published`, `review: reviewed` or a resolution."""
    text = read(name)
    assert "state: published" not in text.replace("(`state: published`)", "")
    assert "review: reviewed" not in text
