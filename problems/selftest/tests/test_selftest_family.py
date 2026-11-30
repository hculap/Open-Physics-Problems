"""The pipeline self-test family: a byte-identical copy of the Thomson verifier on N = 2, 3, 4, 6."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

FAMILY = Path(__file__).resolve().parents[1]
REPO = FAMILY.parents[1]
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO / "problems" / "thomson" / "tests"))
import oppcore as o
import thomson_cases as tc

INSTANCES = {"n-0002": 2, "n-0003": 3, "n-0004": 4, "n-0006": 6}
V = tc.load_verifier(FAMILY / "verifier.py", "selftest_verifier_under_test")


@pytest.mark.req("R-F-91")
def test_verifier_and_schema_are_byte_identical_copies_of_thomson():
    assert (FAMILY / "verifier.py").read_bytes() == (REPO / "problems/thomson/verifier.py").read_bytes()
    assert (FAMILY / "schema.json").read_bytes() == (REPO / "problems/thomson/schema.json").read_bytes()


@pytest.mark.req("R-F-91", "R-F-92")
def test_problem_definition():
    prob = o.load_problem(REPO, "selftest")
    assert prob["state"] == "draft" and prob["selftest"] is True
    assert (prob["kind"], prob["track"], prob["objective"], prob["assurance"]) == ("record", "numeric", "minimize",
                                                                                    "certified")
    assert prob["verifier"] == {"entry": "verifier.py", "time_limit_s": 60, "max_solution_bytes": 200000,
                                "python": "3.12.15"}
    assert prob["comparison"] == {"min_improvement": "1e-9"}
    assert {i["id"]: i["params"]["n"] for i in prob["instances"]} == INSTANCES
    assert all(i["kind"] == "record" and i["baseline"] == f"baselines/{i['id']}.yaml" for i in prob["instances"])
    assert any("pipeline self-test" in r.lower() and "not a scientific problem" in r.lower()
               for r in prob["references"])


def test_statement_labels_the_family_as_a_pipeline_self_test():
    text = (FAMILY / "statement.md").read_text(encoding="utf-8")
    assert "pipeline self-test" in text.lower() and "not a scientific problem" in text.lower()
    assert "excluded from every list, counter and ranking" in text


def test_statement_states_the_verifier_constants():
    """The prose names the ladder and the length cap the verifier actually uses."""
    text = (FAMILY / "statement.md").read_text(encoding="utf-8")
    ladder = ", ".join(str(b) for b in V.PRECISION_BITS)
    assert f"precision ladder ({ladder} bits)" in text
    assert f"at most {V.MAX_COORDINATE_CHARS} characters" in text
    assert "componentwise" in text


@pytest.mark.N8
@pytest.mark.parametrize("iid", sorted(INSTANCES))
def test_baseline_is_the_printed_wikipedia_value_and_brackets_the_exact_energy(iid):
    base = o.load_baseline(REPO, f"selftest/{iid}")
    pub = base["published"]
    assert pub["source"] == "Wikipedia, Thomson problem, table of configurations"
    assert pub["url"] == "https://en.wikipedia.org/wiki/Thomson_problem"
    assert pub["uncertainty"] == {"basis": "assumed-rounding", "half_width": "5e-10"} and pub["decimals"] == 9
    assert f"row: {INSTANCES[iid]} | {pub['value']} |" in pub["quote"]
    assert base["recomputed"] is None and base["discrepancy_note"] is None and base["version"] == 1
    assert base["notes"] == ("Pipeline self-test: no recomputed reference, so the first result seeds the "
                             "frontier and a later better result sets a record.")
    # the published interval holds the exact optimum, and the verifier's enclosure on the starter overlaps it
    interval = o.published_interval(pub, "minimize")
    lo, hi = tc.closed_form_bracket(*tc.EXACT[INSTANCES[iid]][1])
    assert interval.lo <= lo and hi <= interval.hi
    starter = json.loads((FAMILY / "starter" / f"{iid}.json").read_text(encoding="utf-8"))
    score = V.verify({"n": INSTANCES[iid]}, starter["payload"])["score"]
    assert o.overlaps(interval, o.Enclosure.of(score))


@pytest.mark.parametrize("iid", sorted(INSTANCES))
def test_starter_validates_against_both_schemas(iid):
    doc = o.load_untrusted_json((FAMILY / "starter" / f"{iid}.json").read_bytes(), 200000)
    assert o.validate(doc, "solution") == []
    assert o.validate_with(doc["payload"], json.loads((FAMILY / "schema.json").read_text())) == []
    assert doc["problem"] == f"selftest/{iid}" and len(doc["payload"]["points"]) == INSTANCES[iid]


def test_selftest_spec_ids_are_distinct_per_instance():
    ids = {o.spec_id(REPO, f"selftest/{iid}") for iid in INSTANCES}
    assert len(ids) == len(INSTANCES)
