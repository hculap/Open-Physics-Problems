"""docs/build/HANDOVER.md: the parts the brief (section 9) and the requirements ask it to hold."""
from __future__ import annotations

import re

import pytest
import oppcore as o

from docs_helpers import REPO

HANDOVER = REPO / "docs" / "build" / "HANDOVER.md"
VARIANTS = ("tracks", "lensing", "orbits")
SIZES = ("390x844", "1440x900", "1920x1080")


def text() -> str:
    return HANDOVER.read_text(encoding="utf-8")


def section(prefix: str) -> str:
    """The body of the `## <prefix>...` or `### <prefix>...` section, up to the next heading of that level."""
    t = text()
    m = re.search(rf"^(#{{2,3}}) {re.escape(prefix)}.*$", t, re.M)
    assert m, f"HANDOVER has no section {prefix!r}"
    level = m.group(1)
    rest = t[m.end():]
    end = re.search(rf"^{level} ", rest, re.M)
    return rest[:end.start()] if end else rest


@pytest.mark.req("R-F-54")
def test_handover_presents_all_three_variants_with_urls_screenshots_and_recordings():
    """Brief section 7 and 9: all three landing variants, each with its URL, its screenshots and its
    recordings. Every evidence path the section names exists in the repository."""
    body = section("4. Landing variants")
    base = "https://open-physics-problems.netlify.app/"
    for v in VARIANTS:
        assert f"{base}?bg={v}" in body, f"no URL for {v}"
        folder = REPO / "docs" / "build" / "evidence" / "landing" / v
        for size in SIZES:
            assert (folder / f"{size}.png").is_file(), (v, size)
            for dpr in (1, 2):
                assert (folder / f"{size}-dpr{dpr}-seed1-freeze900.png").is_file(), (v, size, dpr)
            for n in range(6):
                assert (folder / f"{size}-rec-{n:02d}.png").is_file(), (v, size, n)
        assert (folder / "1440x900.webm").is_file(), v
    for pattern in ("<v>/{390x844,1440x900,1920x1080}.png", "<v>/<size>-dpr{1,2}-seed1-freeze900.png",
                    "<v>/<size>-rec-00..05.png", "<v>/1440x900.webm"):
        assert pattern in body, pattern
    assert "chosen by Szymon (D-037)" in body


@pytest.mark.req("R-E-199")
def test_handover_names_the_physlib_contact_in_gate_5_and_einsteinarena_as_an_open_contact():
    """Physlib is asked about its to-do items as challenges under gate 5 (a data-source permission).
    EinsteinArena is not on the closed gate list: the handover names it as an open contact (D-013(d))."""
    gate5 = section("Gate 5: data-source permissions")
    assert "https://github.com/leanprover-community/physlib" in gate5
    assert "R-E-199" in gate5
    contacts = re.search(r"\*\*Open contacts \(not gates\)\.\*\*\n((?:- .*\n)+)", text())
    assert contacts, "HANDOVER has no open-contacts list"
    assert re.search(r"EinsteinArena.*D-013\(d\)", contacts.group(1))
    assert "not a data-source permission" in contacts.group(1)


def test_the_launch_gate_table_states_what_holds_at_this_commit():
    """CONF2-02: the PRD gate table has one row per gate, a waived gate says `not passed` and names its
    decision, and no row repeats a state the repository no longer has."""
    body = section("1. The PRD's launch gates")
    rows = {int(m.group(1)): m.group(0) for m in re.finditer(r"^\| (\d) \|.*$", body, re.M)}
    assert sorted(rows) == list(range(1, 8))
    for n, decision in ((1, "D-041"), (3, "D-041"), (6, "D-040"), (2, "D-040")):
        assert "not passed" in rows[n] and decision in rows[n], n
    formal = o.load_path_policy(REPO)["tracks"]["formal"]
    assert ("browse-only" in rows[4]) == (formal == "browse-only")
    published = any("state: published" in p.read_text(encoding="utf-8")
                    for p in list((REPO / "problems").glob("*/problem.yaml")) + list((REPO / "catalog").glob("*.yaml")))
    if published:
        for n, row in rows.items():
            assert "nothing is published" not in row and "0 published entries" not in row, n
