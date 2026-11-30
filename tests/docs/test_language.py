"""Checks over all three documents: the product name, English only, the root files, no invented figures and
no science beyond the problem files.

Some requirement rows behind these checks also cover files outside this slice (site page titles and site
text, CODEOWNERS, the Lean track page), so these tests carry no requirement marker; see the slice report."""
from __future__ import annotations

import re
import unicodedata

import pytest

from docs_helpers import ALL_DOCUMENTS, DOCS, REPO, prose, read

# Non-ASCII characters the documents may use: the group separator "·" of the PRD's group names and a
# few typographic marks. A letter outside ASCII would be a sign of text in another language.
ALLOWED_NON_ASCII = set("·–—’“”…→×≈≤≥±")


def test_root_documents_exist():
    for name in ALL_DOCUMENTS:
        assert (REPO / name).is_file(), name


@pytest.mark.parametrize("name", DOCS)
def test_product_name(name):
    first = read(name).splitlines()[0]
    assert first.startswith("# ") and "Open Physics Problems" in first, first


@pytest.mark.parametrize("name", DOCS)
def test_english_only(name):
    odd = sorted({ch for ch in read(name) if ord(ch) > 127 and ch not in ALLOWED_NON_ASCII})
    assert not odd, f"{name}: characters outside English text: {[(c, unicodedata.name(c, '?')) for c in odd]}"


@pytest.mark.parametrize("name", DOCS)
def test_no_lean_throughput_figure(name):
    """No Lean throughput is promised before it is measured (PRD "What GitHub Actions gives us")."""
    text = read(name)
    assert not re.search(r"\d+\s+(?:Lean\s+)?(?:checks|proofs|jobs)\s+(?:an|per|each)\s+hour", text, re.I)
    assert not re.search(r"throughput", text, re.I)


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
