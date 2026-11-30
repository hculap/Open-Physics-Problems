"""formal/SHORTLIST.yaml: the Physlib candidates for formal challenges (PRD "Families", Physlib row).

These checks are offline: shape, pinned revisions, link form and consistency, the lean slice's
leads, and the link between shortlist entries and draft families. `check_upstream.py` in this
folder re-checks the quoted text and lines against Physlib itself."""
from __future__ import annotations

import re
import tomllib
from pathlib import Path

import judge_lean as jl
import oppcore as o
import pytest

REPO = Path(__file__).resolve().parents[2]
SHORTLIST = REPO / "formal" / "SHORTLIST.yaml"
PHYSLIB_REPO = "leanprover-community/physlib"
ITEMS = {"TODO", "informal_lemma", "informal_definition", "semiformal_result"}
CANDIDATE_KEYS = {"id", "declaration", "upstream", "todo_page", "imports", "existing", "missing_work", "kind",
                  "status", "reviewer", "family"}
OPTIONAL_KEYS = {"reason", "notes"}
PATH_RE = r"(?:Physlib|PhyslibAlpha|QuantumInfo)(?:/[A-Za-z0-9_]+)+\.lean"
MODULE_RE = re.compile(r"(?:Physlib|PhyslibAlpha|QuantumInfo)(?:\.[A-Za-z0-9_]+)+")
# The lean slice's seven leads (eight lines: the multiplication item has two) and the stale one.
LEAN_SLICE_LEADS = {
    ("Physlib/QuantumMechanics/HarmonicOscillator/Eigenstates.lean", 59),
    ("Physlib/QuantumMechanics/HarmonicOscillator/Eigenstates.lean", 57),
    ("Physlib/QuantumMechanics/HarmonicOscillator/NumberOperator.lean", 298),
    ("Physlib/QuantumMechanics/Operators/Momentum.lean", 50),
    ("Physlib/QuantumMechanics/Operators/Multiplication.lean", 621),
    ("Physlib/QuantumMechanics/Operators/Multiplication.lean", 624),
    ("Physlib/QuantumMechanics/HilbertSpaces/SpaceD/DirichletSubmodule.lean", 85),
    ("Physlib/QuantumMechanics/Operators/Examples.lean", 19),
}
LEAN_SLICE_STALE = ("Physlib/QuantumMechanics/HarmonicOscillator/Eigenstates.lean", 55)


def _shortlist() -> dict:
    return o.load_yaml(SHORTLIST)


def _pin() -> str:
    manifest = o.load_untrusted_json((REPO / "formal" / "lake-manifest.json").read_bytes(), 1_000_000)
    revs = [p["rev"] for p in manifest["packages"] if p["name"] == "Physlib"]
    assert len(revs) == 1, "formal/lake-manifest.json pins Physlib exactly once"
    return revs[0]


def _blob(rev: str) -> str:
    return re.escape(f"https://github.com/{PHYSLIB_REPO}/blob/{rev}/")


def _candidates() -> list[dict]:
    return _shortlist()["candidates"]


@pytest.mark.req("R-D-211")
def test_the_shortlist_names_the_pinned_environment():
    doc = _shortlist()
    assert set(doc) == {"version", "environment", "sources", "candidates"}
    assert doc["version"] == 1
    pin = _pin()
    assert re.fullmatch(r"[0-9a-f]{40}", pin)
    lakefile = tomllib.loads((REPO / "formal" / "lakefile.toml").read_text(encoding="utf-8"))
    assert [r["rev"] for r in lakefile["require"] if r["name"] == "Physlib"] == [pin]
    assert doc["environment"] == {"physlib_revision": pin,
                                  "lean_toolchain": (REPO / "formal" / "lean-toolchain").read_text().strip()}


@pytest.mark.req("R-D-211", "R-A-189")
def test_the_shortlist_records_its_sources():
    src = _shortlist()["sources"]
    assert set(src) == {"physlib", "todo_page", "physlib_master", "formal_conjectures"}
    assert src["physlib"]["repo"] == PHYSLIB_REPO and src["physlib"]["revision"] == _pin()
    assert src["todo_page"]["url"] == "https://physlib.io/todo"
    for name in src:
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", src[name]["retrieved"]), name
    for name in ("physlib_master", "formal_conjectures"):
        assert re.fullmatch(r"[0-9a-f]{40}", src[name]["revision"]), name
    assert src["formal_conjectures"]["repo"] == "google-deepmind/formal-conjectures"
    assert src["formal_conjectures"]["finding"].strip()


@pytest.mark.req("R-D-211")
def test_every_candidate_carries_the_fields_of_the_physlib_row():
    cands = _candidates()
    assert cands, "the shortlist is empty"
    ids = [c["id"] for c in cands]
    assert len(ids) == len(set(ids)), "duplicate ids"
    for c in cands:
        cid = c.get("id")
        assert re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", cid), cid
        assert CANDIDATE_KEYS <= set(c) <= CANDIDATE_KEYS | OPTIONAL_KEYS, (cid, sorted(c))
        d = c["declaration"]
        assert set(d) == {"item", "name", "file", "line", "text"}, cid
        assert d["item"] in ITEMS, cid
        assert re.fullmatch(PATH_RE, d["file"]) and ".." not in d["file"], cid
        assert isinstance(d["line"], int) and not isinstance(d["line"], bool) and d["line"] > 0, cid
        assert isinstance(d["text"], str) and d["text"].strip(), cid
        if d["item"] == "TODO":
            assert d["name"] is None and d["text"].startswith('TODO "'), cid
        else:
            assert isinstance(d["name"], str) and d["name"], cid
            short = d["name"].rsplit(".", 1)[-1]
            assert re.search(rf"^{d['item']}\s+(?:\"[^\"]*\"\s+)?{re.escape(short)}\b", d["text"], re.M), cid
        assert isinstance(c["imports"], list) and c["imports"], cid
        assert all(MODULE_RE.fullmatch(m) for m in c["imports"]), cid
        assert c["imports"][0] == d["file"].removesuffix(".lean").replace("/", "."), cid
        assert isinstance(c["missing_work"], str) and c["missing_work"].strip(), cid
        assert c["kind"] in ("proof", "formalize"), cid
        assert c["status"] in ("candidate", "excluded"), cid
        assert c["reviewer"] is None, cid
        assert ("reason" in c) == (c["status"] == "excluded"), cid
        page = c["todo_page"]
        assert isinstance(page["listed"], bool), cid
        if page["listed"]:
            assert set(page) == {"listed", "entry", "tag", "master_line"}, cid
            assert isinstance(page["tag"], str) and page["tag"], cid
        else:
            assert set(page) == {"listed"}, cid


@pytest.mark.req("R-D-211")
def test_every_link_names_the_pinned_revision_a_path_and_a_line():
    pin = _pin()
    link_re = re.compile(_blob(pin) + rf"({PATH_RE})#L([1-9][0-9]*)")
    for c in _candidates():
        d, up = c["declaration"], c["upstream"]
        assert set(up) == {"repo", "revision", "link"}, c["id"]
        assert up["repo"] == PHYSLIB_REPO and up["revision"] == pin, c["id"]
        m = link_re.fullmatch(up["link"])
        assert m, (c["id"], up["link"])
        assert (m.group(1), int(m.group(2))) == (d["file"], d["line"]), c["id"]
        assert isinstance(c["existing"], list) and c["existing"], c["id"]
        for e in c["existing"]:
            assert set(e) == {"name", "link"} and isinstance(e["name"], str) and e["name"], c["id"]
            assert link_re.fullmatch(e["link"]), (c["id"], e["link"])


@pytest.mark.req("R-D-211")
def test_link_check_refuses_a_branch_name_or_a_short_revision():
    pin = _pin()
    link_re = re.compile(_blob(pin) + rf"({PATH_RE})#L([1-9][0-9]*)")
    good = f"https://github.com/{PHYSLIB_REPO}/blob/{pin}/Physlib/A/B.lean#L3"
    assert link_re.fullmatch(good)
    for bad in (good.replace(pin, "master"), good.replace(pin, pin[:12]), good.replace("#L3", ""),
                good.replace("#L3", "#L0"), good.replace("/Physlib/A/B.lean", "/Physlib/../B.lean")):
        assert not link_re.fullmatch(bad), bad


@pytest.mark.req("R-D-211")
def test_the_lean_slice_leads_are_listed_and_the_stale_one_is_excluded():
    by_line = {(c["declaration"]["file"], c["declaration"]["line"]): c for c in _candidates()}
    for lead in LEAN_SLICE_LEADS:
        assert lead in by_line, lead
        assert by_line[lead]["status"] == "candidate", lead
    stale = by_line[LEAN_SLICE_STALE]
    assert stale["status"] == "excluded" and stale["family"] is None
    assert "eigenstates_orthonormal" in stale["reason"]


@pytest.mark.req("R-D-211", "R-D-195")
def test_families_and_shortlist_entries_name_each_other():
    fams = [f for f in jl.formal_families(REPO) if not o.load_problem(REPO, f).get("selftest")]
    linked = {c["family"]: c for c in _candidates() if c["family"] is not None}
    assert sorted(linked) == sorted(fams)
    for fam, c in linked.items():
        assert c["status"] == "candidate" and c["id"] == fam, fam
        prob = o.load_problem(REPO, fam)
        d = c["declaration"]
        assert f"{d['file']}:{d['line']}" in prob["statement"]["upstream"], fam
        assert c["upstream"]["link"] in prob["references"][0], fam
        imports = re.findall(r"^import\s+(\S+)",
                             (o.problem_dir(REPO, fam) / "Challenge.lean").read_text(encoding="utf-8"), re.M)
        assert imports == c["imports"][:1], fam


@pytest.mark.req("R-D-195")
def test_three_to_five_formal_challenges_and_the_warm_up_or_its_recorded_cut():
    """PRD L797: the formal track launches with 3 to 5 challenges and a warm-up. The challenges must be
    published. A warm-up counts only if it is published and not a self-test; the hidden `selftest-lean`
    does not. Until one exists, DECISIONS D-048 and HANDOVER section 8 must record the cut (CONF3-03)."""
    probs = [o.load_problem(REPO, f) for f in jl.formal_families(REPO)]
    public = [p for p in probs if p["state"] in ("published", "reviewed") and not p.get("selftest")]
    warmups = [p["id"] for p in public if p["kind"] == "warmup"]
    challenges = [p["id"] for p in public if p["kind"] != "warmup"]
    assert 3 <= len(challenges) <= 5, challenges
    if not warmups:
        decisions = (REPO / "docs" / "build" / "DECISIONS.md").read_text(encoding="utf-8")
        handover = (REPO / "docs" / "build" / "HANDOVER.md").read_text(encoding="utf-8")
        assert "## D-048 The formal track launches without a public warm-up" in decisions
        cuts = handover[handover.index("## 8. What was cut"):]
        assert "public formal warm-up" in cuts.split("\n## ")[0] and "D-048" in cuts.split("\n## ")[0]
        assert "no public warm-up yet (DECISIONS D-048)" in (REPO / "AGENTS.md").read_text(encoding="utf-8")
