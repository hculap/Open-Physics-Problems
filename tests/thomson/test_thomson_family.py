"""The Thomson family's own files (thomson slice): problem.yaml, the launch inventory, the
baselines, the starter bundle, the statement and the README assessment. Offline checks only;
the checks that need the network are in test_baselines_tool.py."""
from __future__ import annotations

import datetime as dt
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from fractions import Fraction
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
FAMILY = REPO / "problems" / "thomson"
sys.path.insert(0, str(REPO / "tools"))
import oppcore as o  # noqa: E402

sys.path.insert(0, str(REPO / "tests" / "contracts"))
import published_by  # noqa: E402

CCD_TABLE = "https://www-wales.ch.cam.ac.uk/~wales/CCD/Thomson/table.html"
CCD_HOME = "http://www-wales.ch.cam.ac.uk/CCD.html"
PROB = o.load_problem(REPO, "thomson")
INSTANCES = o.instances(REPO, "thomson")
BY_ID = {i.id: i for i in INSTANCES}
EXAMPLE = FAMILY / "starter" / "n-0010.json"
EXAMPLE_COMMAND = ["10", "--steps", "20", "--seed", "1"]
# D-040 (a): the families the maintainer may publish without a person's read
D040_FAMILIES = ("thomson", "lorentz-restricted-connected", "solid-sphere-inertia-tensor",
                 "qho-hamiltonian-essentially-self-adjoint", "qho-number-operators-essentially-self-adjoint")


def _verifier():
    spec = importlib.util.spec_from_file_location("thomson_verifier_constants", FAMILY / "verifier.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _uv() -> str:
    import shutil

    uv = shutil.which("uv")
    assert uv, "uv is not on PATH: the starter scripts are run with `uv run` (PEP 723)"
    return uv


def _tracked() -> list[str]:
    out = subprocess.run(["git", "-C", str(REPO), "ls-files", "-z"], capture_output=True, check=True).stdout
    return [p for p in out.decode("utf-8").split("\0") if p]


# ---------------------------------------------------------------------------
# problem.yaml
# ---------------------------------------------------------------------------

@pytest.mark.req("R-D-205", "R-D-231")
def test_family_is_a_draft_or_published_open_record_problem_that_links_its_source():
    assert (PROB["id"], PROB["kind"], PROB["track"], PROB["objective"], PROB["assurance"]) == (
        "thomson", "record", "numeric", "minimize", "certified")
    assert o.problem_group(PROB) == "open-record"
    assert PROB["source"] == "ccd" and PROB["version"] == 1
    # agents write only draft; the maintainer may publish it with `published_by` (RULES 1.3, D-040)
    why = published_by.draft_or_published(REPO, o.load_yaml(FAMILY / "problem.yaml"))
    assert not why, "; ".join(why)
    assert PROB["verifier"] == {"entry": "verifier.py", "time_limit_s": 300, "max_solution_bytes": 1000000,
                                "python": "3.12.15"}
    assert PROB["comparison"] == {"min_improvement": "1e-6"}
    assert PROB["license"] == "CC-BY-4.0" and PROB["bound"] is None and PROB["prize"] is None
    assert any(CCD_TABLE in r for r in PROB["references"]), "the family must link the table it comes from"
    assert "selftest" not in PROB


@pytest.mark.req("R-D-245")
def test_a_live_family_names_two_approvers_and_a_draft_names_none():
    """A live family needs two distinct approvers in `reviewers` (a maintainer and a domain
    reviewer), or it was published on the maintainer's recorded instruction without a person's read
    (`published_by` with `read_by_person: false`, D-040), and then it names no approver. An agent
    writes the family as a draft and records nobody's approval."""
    login = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}")
    raw = o.load_yaml(FAMILY / "problem.yaml")
    if PROB["state"] == "draft":
        assert PROB["reviewers"] == [] and PROB["proposer"] is None and PROB["verifier_author"] is None
        assert all(i.state == "draft" for i in INSTANCES)
    elif (raw.get("published_by") or {}).get("read_by_person") is False:
        why = published_by.problems(REPO, raw["published_by"])
        assert not why, "; ".join(why)
        assert PROB["reviewers"] == [], "no person read it, so it names no approver (D-040 b)"
    else:
        assert all(isinstance(r, str) and login.fullmatch(r) for r in PROB["reviewers"]), PROB["reviewers"]
        assert len(set(PROB["reviewers"])) >= 2, "a live family needs a maintainer and a domain reviewer"


@pytest.mark.req("R-D-189", "R-E-200", "R-D-192", "R-A-24")
def test_instances_are_drafts_or_published_with_5_to_10_record_sizes_and_smaller_warmups():
    records = [i for i in INSTANCES if i.kind == "record"]
    warmups = [i for i in INSTANCES if i.kind == "warmup"]
    assert len(records) + len(warmups) == len(INSTANCES), "only record and warmup instances"
    assert 5 <= len(records) <= 10, f"{len(records)} record instances"
    assert 5 <= len(INSTANCES) <= 10, f"{len(INSTANCES)} sizes in all"
    assert warmups, "the numeric track needs at least one warm-up instance"
    assert max(i.params["n"] for i in warmups) < min(i.params["n"] for i in records), "warm-ups are the small N"
    for i in INSTANCES:
        n = i.params["n"]
        assert i.params == {"n": n} and type(n) is int and 10 <= n <= 400
        assert i.id == f"n-{n:04d}" and i.baseline == f"baselines/{i.id}.yaml"
        assert i.min_improvement is None
        # a published instance stands on its family's `published_by` (RULES 1.3, D-040); never reviewed
        assert i.state == "draft" or (i.state == "published" and PROB["state"] == "published"), (i.id, i.state)


def test_every_instance_line_in_problem_yaml_carries_a_short_reason():
    text = (FAMILY / "problem.yaml").read_text(encoding="utf-8")
    for i in INSTANCES:
        m = re.search(rf"^  - id: {i.id} +# (warm-up|record): (.{{20,}})$", text, re.M)
        assert m, f"{i.id} has no reason comment"
        assert m.group(1) == ("warm-up" if i.kind == "warmup" else "record")


@pytest.mark.req("R-D-187", "R-D-193", "R-D-208", "R-D-209", "R-D-212", "R-D-213", "R-D-214")
def test_launch_inventory_thomson_is_the_only_numeric_candidate_and_nothing_else_is_live():
    families = {f: o.load_problem(REPO, f) for f in o.list_families(REPO)}
    numeric = [f for f, p in families.items() if p["track"] == "numeric" and not p.get("selftest")]
    assert numeric == ["thomson"], numeric
    for f, p in families.items():
        if p.get("selftest"):
            assert p["state"] == "draft", f"self-test family {f} must stay draft"
        elif f in D040_FAMILIES:
            # Thomson and the four formal families of D-040 (a): draft, or published with published_by
            why = published_by.draft_or_published(REPO, o.load_yaml(o.problem_dir(REPO, f) / "problem.yaml"))
            assert not why, f"{f}: " + "; ".join(why)
        else:
            # Lennard-Jones, Kochen-Specker, tetrahedra, binary/Morse/metal clusters, Riesz: none is live
            assert p["state"] == "draft", (f"{f} is {p['state']}; only Thomson and the formal families of D-040 "
                                           "may be live at first public beta")


# ---------------------------------------------------------------------------
# README assessment (R-D-217)
# ---------------------------------------------------------------------------

CRITERIA = ("baseline quality", "compute a participant needs", "verification cost", "scientific interest",
            "chance of progress")


def _assessment_rows() -> tuple[list[str], dict[str, list[str]]]:
    text = (FAMILY / "README.md").read_text(encoding="utf-8")
    section = text.split("## Launch instances", 1)[1].split("\n## ", 1)[0]
    lines = [ln for ln in section.splitlines() if ln.startswith("| ")]
    header = [c.strip() for c in lines[0].strip("|").split("|")]
    rows = {}
    for ln in lines[2:]:
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        rows[cells[0].strip("`")] = cells
    return header, rows


@pytest.mark.req("R-D-217", "R-E-173")
def test_every_instance_has_a_written_assessment_on_the_five_criteria():
    header, rows = _assessment_rows()
    assert header[:3] == ["instance", "N", "kind"]
    assert all(c in header for c in CRITERIA), header
    assert sorted(rows) == sorted(BY_ID), "one assessment row per instance, and no other"
    readme = (FAMILY / "README.md").read_text(encoding="utf-8")
    assert "a larger N is not by itself a better target" in readme
    assert "human gate 4" in readme
    for iid, cells in rows.items():
        inst = BY_ID[iid]
        assert len(cells) == len(header), iid
        assert cells[1] == str(inst.params["n"]) and cells[2] == inst.kind
        assert all(cells[header.index(c)] for c in CRITERIA), f"{iid}: an empty criterion"
        value = o.load_baseline(REPO, inst.problem_id)["published"]["value"]
        assert value in cells[header.index("baseline quality")], f"{iid}: quality cell does not name the baseline"


# ---------------------------------------------------------------------------
# Baselines
# ---------------------------------------------------------------------------

@pytest.mark.N8
@pytest.mark.req("R-A-158", "R-B-174")
@pytest.mark.parametrize("iid", sorted(BY_ID))
def test_baseline_is_the_printed_ccd_value_with_the_truncation_basis(iid):
    inst = BY_ID[iid]
    n = inst.params["n"]
    base = o.load_baseline(REPO, inst.problem_id)
    pub = base["published"]
    assert pub["source"] == "Cambridge Cluster Database, Thomson table" and pub["url"] == CCD_TABLE
    assert dt.date.fromisoformat(pub["retrieved"]) <= dt.datetime.now(dt.UTC).date()
    assert re.fullmatch(r"[1-9][0-9]*\.[0-9]{7}", pub["value"]) and pub["decimals"] == 7
    assert pub["uncertainty"] == {"basis": "assumed-truncation", "half_width": "1e-7"}
    v = o.dec(pub["value"])
    assert o.published_interval(pub, "minimize") == o.Enclosure(v, v + Fraction(1, 10 ** 7))
    assert f"row: {n} | {pub['value']} | " in pub["quote"] and pub["quote"].endswith(f" | {n}.gif | {n}.xyz")
    rec = base["recomputed"]
    if rec is not None:     # copied by a maintainer from a reference record (Phase 6), never typed by an agent
        assert rec["config_sha256"] == base["reference_config"]["sha256"]
        assert o.dec(rec["lo"]) <= o.dec(rec["hi"])
    assert base["discrepancy_note"] is None and base["version"] == 1
    ref = base["reference_config"]
    assert ref == {"source": f"https://www-wales.ch.cam.ac.uk/~wales/CCD/Thomson/xyz/{n}.xyz",
                   "sha256": ref["sha256"], "format": "ccd-thomson-xyz", "redistributed": False, "path": None}
    assert re.fullmatch(r"sha256:[0-9a-f]{64}", ref["sha256"])


def test_reference_configurations_are_distinct_files():
    shas = [o.load_baseline(REPO, i.problem_id)["reference_config"]["sha256"] for i in INSTANCES]
    assert len(set(shas)) == len(shas)


@pytest.mark.req("R-A-158", "R-B-174", "R-D-279", "R-E-198", "R-E-194", "R-D-100")
def test_no_coordinate_file_is_in_the_repository():
    shas = {o.bare_hex(o.load_baseline(REPO, i.problem_id)["reference_config"]["sha256"]) for i in INSTANCES}
    point_line = re.compile(rb"^[A-Za-z]{1,8}[ \t]+-?[0-9.]+(?:[eE][-+]?[0-9]+)?[ \t]+-?[0-9.]+", re.M)
    for path in _tracked():
        full = REPO / path
        if full.is_symlink() or not full.is_file():
            continue
        assert not path.lower().endswith(".xyz"), f"coordinate file committed: {path}"
        data = full.read_bytes()
        assert hashlib.sha256(data).hexdigest() not in shas, f"{path} is a CCD reference configuration"
        if path.startswith("problems/thomson/"):
            assert not point_line.search(data), f"{path} holds xyz-style point lines"
    for i in INSTANCES:
        ref = o.load_baseline(REPO, i.problem_id)["reference_config"]
        assert ref["redistributed"] is False and ref["path"] is None


# ---------------------------------------------------------------------------
# Starter bundle
# ---------------------------------------------------------------------------

@pytest.mark.req("R-B-71", "R-D-102", "R-D-103")
def test_starter_holds_an_optimizer_a_drawing_script_and_a_valid_example():
    names = sorted(p.name for p in (FAMILY / "starter").iterdir() if p.name != "__pycache__")
    assert names == ["draw.py", "n-0010.json", "optimize.py"]
    for script in ("optimize.py", "draw.py"):
        meta = o.parse_pep723((FAMILY / "starter" / script).read_text(encoding="utf-8"))
        assert meta["requires-python"] and meta["dependencies"] == []
    doc = o.load_untrusted_json(EXAMPLE.read_bytes(), PROB["verifier"]["max_solution_bytes"])
    assert o.validate(doc, "solution") == []
    assert o.validate_with(doc["payload"], json.loads((FAMILY / "schema.json").read_text(encoding="utf-8"))) == []
    inst = o.get_instance(REPO, doc["problem"])
    assert inst.family == "thomson" and len(doc["payload"]["points"]) == inst.params["n"]
    out = _verifier().verify(inst.params, doc["payload"])
    assert out["outcome"] == "accepted", out
    record_lo = o.dec(o.load_baseline(REPO, inst.problem_id)["published"]["value"])
    assert o.Enclosure.of(out["score"]).lo > record_lo, "the example is a starting point, not a record"


@pytest.mark.req("R-D-100")
def test_starter_example_is_generated_by_the_optimizer_not_copied(tmp_path):
    out = tmp_path / "regenerated.json"
    run = subprocess.run([_uv(), "run", "--quiet", str(FAMILY / "starter" / "optimize.py"), *EXAMPLE_COMMAND,
                          "--out", str(out)], capture_output=True, text=True, timeout=600)
    assert run.returncode == 0, run.stderr
    assert out.read_bytes() == EXAMPLE.read_bytes(), "starter/n-0010.json is not what optimize.py writes"
    doc = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    assert doc["meta"]["method"].startswith("uv run problems/thomson/starter/optimize.py " + " ".join(EXAMPLE_COMMAND))
    assert doc["meta"]["derived_from"] is None


@pytest.mark.req("R-D-103")
def test_draw_script_renders_the_example(tmp_path):
    out = tmp_path / "example.svg"
    run = subprocess.run([_uv(), "run", "--quiet", str(FAMILY / "starter" / "draw.py"), str(EXAMPLE),
                          "--out", str(out)], capture_output=True, text=True, timeout=600)
    assert run.returncode == 0, run.stderr
    root = ET.fromstring(out.read_text(encoding="utf-8"))
    assert root.tag == "{http://www.w3.org/2000/svg}svg"
    circles = root.findall("{http://www.w3.org/2000/svg}circle")
    assert len(circles) == 2 + 10, "two hemisphere discs and one mark per point"


# ---------------------------------------------------------------------------
# Statement and citations
# ---------------------------------------------------------------------------

def test_statement_gives_the_problem_scoring_size_limits_and_claims():
    text = (FAMILY / "statement.md").read_text(encoding="utf-8")
    v = _verifier()
    ladder = ", ".join(str(b) for b in v.PRECISION_BITS)
    assert f"precision ladder ({ladder} bits)" in text
    assert f"at most {v.MAX_COORDINATE_CHARS} characters" in text and "componentwise" in text
    assert f"min_improvement = {PROB['comparison']['min_improvement']}" in text
    assert f"C.hi + {PROB['comparison']['min_improvement']} < L" in text
    assert f"at most {PROB['verifier']['max_solution_bytes']} bytes" in text
    assert f"{PROB['verifier']['time_limit_s']} seconds" in text and "2 GiB" in text
    for claim in ("**valid**", "**platform record**", "**literature**", "eligible-pending-review",
                  "blocked-discrepancy", "`confirmed`", "resolved"):
        assert claim in text, claim
    assert f"state: {PROB['state']}" in text and "human gate 4" in text
    if PROB["state"] == "published":
        assert "D-040" in text, "a family published without a person's read says so (D-040 c)"
    rows = re.findall(r"^\| `(n-\d{4})` \| (\d+) \| (\w+) \| ([0-9.]+) \|$", text, re.M)
    assert sorted(r[0] for r in rows) == sorted(BY_ID)
    for iid, n, kind, value in rows:
        inst = BY_ID[iid]
        assert (int(n), kind) == (inst.params["n"], inst.kind)
        assert value == o.load_baseline(REPO, inst.problem_id)["published"]["value"]


def test_statement_cites_only_fetched_sources():
    """Every URL in statement.md is one of the pages the baselines and citations were read from."""
    text = (FAMILY / "statement.md").read_text(encoding="utf-8")
    urls = {u.rstrip(".") for u in re.findall(r"https?://[^\s)`,]+", text)}
    assert urls and urls <= {CCD_TABLE, CCD_HOME}, urls


@pytest.mark.req("R-D-247")
def test_references_cite_the_database_the_way_its_authors_ask():
    refs = PROB["references"]
    # CCD home page: "a suitable general citation for the CCD is ..." (fetched 2026-11-30)
    assert ("The Cambridge Cluster Database, D. J. Wales, J. P. K. Doye, A. Dullweber, M. P. Hodges, "
            "F. Y. Naumkin F. Calvo, J. Hernández-Rojas and T. F. Middleton, URL "
            "http://www-wales.ch.cam.ac.uk/CCD.html") in refs
    # the Thomson table page names the paper its results appeared in
    assert any(r.startswith("David J. Wales and Sidika Ulker, Structure and Dynamics of Spherical Crystals "
                            "Characterised for the Thomson Problem, Phys. Rev. B, 74, 212101 (2006)") for r in refs)
