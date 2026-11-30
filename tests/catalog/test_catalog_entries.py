"""The committed catalog under catalog/: every file passes the check, every agent-written entry
is a draft or was published on the maintainer's recorded instruction (D-040), the rows that name
specific entries (R-A-15, R-A-85, R-D-215, R-D-216), the research sweep's coverage (R-D-220), and
the fetched-sources table in catalog/README.md.

Contributors add entries by one-file PRs and maintainers publish them (human gate 4), so the
assertions about state, notes and the README tables cover the entries an agent wrote
(`added_by: agent`), not every future file.

test_live_* requests every source over the network; without the network it fails with the
request error, it never skips."""
from __future__ import annotations

import datetime as _dt
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from catalog_helpers import CATALOG, REPO, cc, o  # noqa: E402

sys.path.insert(0, str(REPO / "tests" / "contracts"))
import published_by  # noqa: E402

REPORT = cc.check_catalog(CATALOG)
ENTRIES = {name[: -len(".yaml")]: doc for name, doc in REPORT.entries.items()}
AGENT = {cid: doc for cid, doc in ENTRIES.items() if doc["added_by"] == "agent"}
README = (CATALOG / "README.md").read_text(encoding="utf-8")

# PRD "Launch problem set": the sources the research sweep covers (R-D-220).
SWEEP = {
    "Wikipedia's list of unsolved problems in physics": "https://en.wikipedia.org/wiki/List_of_unsolved_problems_in_physics",
    "Baez, Open Questions in Physics": "https://math.ucr.edu/home/baez/open_questions.html",
    "Coley, Open problems in mathematical physics": "https://arxiv.org/abs/1710.02105",
    "Horodecki, Rudnicki, Zyczkowski, five open problems": "https://arxiv.org/abs/2002.03233",
    "Physlib to-do list": "https://physlib.io/todo",
}


def cited(prefix: str, entries: dict | None = None) -> list[str]:
    entries = ENTRIES if entries is None else entries
    return sorted(cid for cid, doc in entries.items() if any(s.startswith(prefix) for s in doc["sources"]))


@pytest.mark.req("R-B-75", "R-A-86")
def test_the_committed_catalog_passes_the_check():
    assert REPORT.errors == []
    on_disk = sorted(p.name for p in CATALOG.iterdir())
    assert on_disk == sorted(["README.md", *(f"{cid}.yaml" for cid in ENTRIES)])
    assert all(doc["id"] == cid for cid, doc in ENTRIES.items())


@pytest.mark.req("R-A-86", "R-A-83", "R-E-169")
def test_agent_entries_are_drafts_or_published_on_the_maintainer_s_instruction():
    assert AGENT, "the agent-researched seed entries are missing"
    for cid, doc in AGENT.items():
        # agents write only draft; the maintainer may publish a seed entry without a person's read,
        # with `published_by` in the entry (RULES 1.3, D-040). An entry credited to `agent` is never
        # reviewed: that needs a person's decision.
        why = published_by.draft_or_published(REPO, doc)
        assert not why, f"{cid}: {'; '.join(why)}"
        assert doc["sources"], cid


@pytest.mark.req("R-A-83", "R-E-170")
def test_no_agent_entry_claims_a_resolution_on_its_own():
    for cid, doc in AGENT.items():
        assert doc["status"] != "resolved", f"{cid}: only a reviewed decision resolves a problem"
        if doc["status"] in ("claimed-resolution", "needs-refresh"):
            assert len(doc["status_note"] or "") > 40, f"{cid}: say who claims what"


@pytest.mark.req("R-B-189")
def test_status_checked_is_a_past_iso_date():
    today = _dt.datetime.now(_dt.timezone.utc).date()
    for cid, doc in ENTRIES.items():
        checked = _dt.date.fromisoformat(doc["status_checked"])
        assert checked <= today + _dt.timedelta(days=1), cid


@pytest.mark.req("R-A-85", "R-D-215")
def test_mutually_unbiased_bases_in_dimension_6():
    doc = ENTRIES["mub-dimension-6"]
    assert doc["status"] == "claimed-resolution"
    note = doc["status_note"]
    assert "24 September 2026" in note
    assert "maximum number of mutually unbiased bases in dimension 6 is three" in note
    assert "not formalized" in note
    assert "upper bound of five that has a Lean proof" in note
    assert "https://github.com/google-deepmind/formal-conjectures/issues/6918" in doc["sources"]
    assert any("formal-conjectures/src/FormalConjectures/OpenQuantumProblems" in s for s in doc["sources"])
    slice_ = doc["verifiable_slice"]
    assert slice_.startswith("Two separate challenges:")
    assert "certified residual for four approximate bases" in slice_
    assert "exact construction" in slice_


@pytest.mark.req("R-D-216")
def test_quantum_codes_entry_is_a_seed_entry():
    doc = AGENT["quantum-codes-better-parameters"]
    assert doc["title"].startswith("Quantum codes with better parameters")
    assert not published_by.draft_or_published(REPO, doc), "draft, or published with published_by (D-040)"
    assert doc["kind"] == "unverifiable"
    assert "quantum-information" in doc["fields"]


@pytest.mark.req("R-A-15")
@pytest.mark.parametrize("cid", ["dark-matter", "quantum-gravity"])
def test_grand_questions_are_catalog_entries(cid):
    doc = ENTRIES[cid]
    assert doc["kind"] == "unverifiable"
    # a catalog entry with no live family of the same id sits in the "Open · not yet verifiable"
    # group (RULES 1, oppcore.GROUPS; build_index places published entries there)
    assert o.GROUPS["open-unverifiable"] == "Open · not yet verifiable"
    assert not (REPO / "problems" / cid).exists()
    assert doc["verifiable_slice"].startswith("None.")


@pytest.mark.req("R-D-220")
@pytest.mark.parametrize("name", sorted(SWEEP))
def test_the_research_sweep_is_cited(name):
    assert cited(SWEEP[name]), f"no entry cites {name} ({SWEEP[name]})"


@pytest.mark.req("R-D-220")
def test_physlib_entries_ask_for_lean_proofs():
    physlib = cited("https://physlib.io/todo", AGENT)
    assert len(physlib) >= 1
    for cid in physlib:
        doc = AGENT[cid]
        assert doc["source_kind"] == "physlib"
        assert doc["title"].startswith("Lean proof: ")
        assert "makes no claim that the" in doc["status_note"]


@pytest.mark.req("R-D-220", "R-D-224")
def test_every_source_is_in_the_fetched_sources_table():
    section = README.split("## Sources fetched for the draft queue", 1)
    assert len(section) == 2, "catalog/README.md needs the section 'Sources fetched for the draft queue'"
    rows = dict((url, int(code)) for code, url in re.findall(r"^\| (\d{3}) \| (https://\S+) \|$", section[1], re.M))
    for cid, doc in AGENT.items():
        for src in doc["sources"]:
            assert src in rows, f"{cid}: {src} is not in the fetched-sources table"
            assert 200 <= rows[src] < 400, f"{cid}: {src} was recorded with HTTP {rows[src]}"


def test_readme_queue_table_lists_the_agent_entries():
    section = README.split("## The draft queue", 1)[1].split("\n## ", 1)[0]
    rows = re.findall(r"^\| ([a-z0-9-]+) \| ([a-z-]+) \| ([a-z, -]+) \|$", section, re.M)
    assert rows[:2] == [("id", "status", "fields"), ("---", "---", "---")]
    listed = {cid for cid, _, _ in rows[2:]}
    assert set(AGENT) <= listed, sorted(set(AGENT) - listed)


@pytest.mark.req("R-B-187")
def test_live_every_source_resolves():
    probes = cc.check_online(REPORT.entries)
    failed = [p.line() for p in probes if not p.ok]
    assert probes and not failed, "\n".join(failed)
