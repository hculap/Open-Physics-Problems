"""Checks every numeric family in the repository must pass (today: selftest; thomson once its
problem.yaml lands). Nothing here is family-specific, so a new family is checked automatically."""
from __future__ import annotations

import json
import re
import subprocess
from fractions import Fraction

import judge_helpers as h
import pytest
from judge_helpers import REPO, jn, o, tc

NUMERIC = [f for f in o.list_families(REPO) if o.load_problem(REPO, f)["track"] == "numeric"]
VERIFIERS = sorted(p.parent.name for p in (REPO / "problems").glob("*/verifier.py"))
BASELINES = [(f, i.id) for f in NUMERIC for i in o.instances(REPO, f)]
STARTERS = [(f, p.name) for f in NUMERIC for p in sorted((REPO / "problems" / f / "starter").glob("*.json"))]


def test_there_is_at_least_one_numeric_family():
    assert "selftest" in NUMERIC


@pytest.mark.req("R-A-120")
@pytest.mark.parametrize("family", NUMERIC)
def test_family_layout(family):
    d = REPO / "problems" / family
    prob = o.load_problem(REPO, family)
    assert prob["objective"] in ("minimize", "maximize", "satisfy")
    assert (d / "statement.md").read_text(encoding="utf-8").strip()
    schema = json.loads((d / "schema.json").read_text(encoding="utf-8"))
    from jsonschema import Draft202012Validator

    Draft202012Validator.check_schema(schema)
    assert (d / prob["verifier"]["entry"]).is_file()
    assert list((d / "tests").glob("test_*.py")), "the family has no tests"
    # RULES 6 (problem route): nothing else at the family root, in particular no other .py
    # module the verifier could import
    allowed = {"problem.yaml", "statement.md", "verifier.py", "schema.json", "README.md",
               "baselines", "tests", "starter", "solutions"}
    extra = sorted(p.name for p in d.iterdir() if p.name not in allowed and p.name != "__pycache__")
    assert not extra, f"unexpected files at the family root: {extra}"


@pytest.mark.req("R-A-28")
@pytest.mark.parametrize("family", NUMERIC)
def test_judge_inputs_tests_and_baselines_are_committed(family):
    d = f"problems/{family}"
    prob = o.load_problem(REPO, family)
    paths = [f"{d}/problem.yaml", f"{d}/statement.md", f"{d}/schema.json", f"{d}/{prob['verifier']['entry']}"]
    paths += [f"{d}/{i['baseline']}" for i in prob["instances"] if i.get("baseline")]
    tracked = subprocess.run(["git", "-C", str(REPO), "ls-files", "--", *paths, f"{d}/tests"],
                             capture_output=True, text=True, check=True).stdout.split()
    missing = [p for p in paths if p not in tracked]
    assert not missing, f"not committed: {missing}"
    assert any(t.startswith(f"{d}/tests/test_") for t in tracked)


STATEMENT_TOPICS = {
    "R-A-125/R-D-232 what the input represents": r"represent",
    "R-A-125/R-D-233 which inputs are equivalent": r"equivalen",
    "R-A-125/R-D-234 number formats": r"number format",
    "R-D-235 units": r"\bunits?\b",
    "R-D-236 normalization": r"normali[sz]",
    "R-D-237 allowed symmetries": r"symmetr",
}


@pytest.mark.req("R-A-125", "R-D-232", "R-D-233", "R-D-234", "R-D-235", "R-D-236", "R-D-237")
@pytest.mark.parametrize("family", NUMERIC)
def test_statement_states_object_equivalence_formats_units_normalization_symmetries(family):
    text = (REPO / "problems" / family / "statement.md").read_text(encoding="utf-8").lower()
    headings = "\n".join(line for line in text.splitlines() if line.startswith("#"))
    missing = [topic for topic, pat in STATEMENT_TOPICS.items() if not re.search(pat, text)]
    assert not missing, missing
    for pat in (r"represent", r"equivalen", r"number format"):
        assert re.search(pat, headings), f"no section heading for {pat!r}"


@pytest.mark.N8
@pytest.mark.req("R-D-238", "R-E-105", "R-E-142", "R-E-98")
@pytest.mark.parametrize("family,instance", BASELINES)
def test_baseline_has_provenance_and_a_kind(family, instance):
    pid = f"{family}/{instance}"
    base = o.load_baseline(REPO, pid)
    assert base is not None, f"{pid} has no baseline file"
    assert base["published"] is not None or base["recomputed"] is not None, "a baseline must name its kind"
    pub = base["published"]
    if pub is not None:
        frac = pub["value"].split(".")[1] if "." in pub["value"] else ""
        assert len(frac) == pub["decimals"], "decimals must count the printed fraction digits"
        hw = o.dec(pub["uncertainty"]["half_width"])
        if pub["uncertainty"]["basis"] == "assumed-rounding":
            assert hw == Fraction(1, 2 * 10 ** pub["decimals"])
        assert pub["url"].startswith("https://") and pub["source"] and pub["retrieved"]
        assert pub.get("quote") and pub["value"] in pub["quote"], "the quote must hold the printed value"
    if base["recomputed"] is not None:
        rec = base["recomputed"]
        assert o.dec(rec["lo"]) <= o.dec(rec["hi"])


@pytest.mark.req("R-D-99")
@pytest.mark.parametrize("family,name", STARTERS)
def test_starter_example_is_accepted_by_the_judge(family, name):
    path = REPO / "problems" / family / "starter" / name
    doc = json.loads(path.read_text(encoding="utf-8"))
    out = h.check_output(jn.run_numeric(REPO, doc["problem"], path, "pr-check"))
    assert out["outcome"] == "accepted" and o.EXIT_CODES[out["outcome"]] == 0, out


@pytest.mark.req("R-E-136", "R-B-68")
@pytest.mark.parametrize("family", VERIFIERS)
def test_every_verifier_meets_the_static_parts_of_the_verifier_standard(family):
    path = REPO / "problems" / family / "verifier.py"
    meta = o.parse_pep723(path.read_text(encoding="utf-8"))
    assert meta.get("requires-python")
    assert all(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*==[0-9][A-Za-z0-9.+!-]*", d) for d in meta["dependencies"])
    # RULES 2.2: transitive resolution frozen by [tool.uv] exclude-newer
    assert re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", meta["tool"]["uv"]["exclude-newer"])
    assert tc.purity_findings(path) == []
