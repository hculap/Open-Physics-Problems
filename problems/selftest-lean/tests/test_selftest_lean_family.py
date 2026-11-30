"""The formal pipeline self-test family: the warm-up challenge of formal/, draft and provisional."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

FAMILY = Path(__file__).resolve().parents[1]
REPO = FAMILY.parents[1]
sys.path.insert(0, str(REPO / "tools"))
import judge_lean as jl  # noqa: E402
import oppcore as o  # noqa: E402

THEOREM = "OpenPhysicsProblems.Warmup.hoLengthSq"
PHYSLIB = "7d983883c51c3b2519026b9fff4a1d9d6bc44ad2"


@pytest.mark.req("R-B-160", "R-B-162", "R-E-156")
def test_problem_definition():
    prob = o.load_problem(REPO, "selftest-lean")
    assert o.validate(prob, "problem") == []
    assert (prob["state"], prob["selftest"], prob["statement"]["review"]) == ("draft", True, "provisional")
    assert (prob["kind"], prob["track"], prob["objective"], prob["source"]) == ("warmup", "formal", "satisfy", "physlib")
    assert prob["version"] == prob["statement"]["version"] == 1
    assert prob["formal"] == {"theorem": THEOREM, "time_limit_s": 600, "max_solution_bytes": 50000,
                              "permitted_axioms": ["Classical.choice", "Quot.sound", "propext"]}
    assert "verifier" not in prob and "instances" not in prob
    assert prob["license"] == "Apache-2.0"
    assert PHYSLIB in prob["statement"]["upstream"] and "ξ_sq" in prob["statement"]["upstream"]
    assert any("not a research problem" in r for r in prob["references"])
    assert [i.problem_id for i in o.instances(REPO, "selftest-lean")] == ["selftest-lean/v1"]


@pytest.mark.req("R-B-73", "R-D-141", "R-A-166")
def test_the_challenge_is_the_formal_projects_challenge():
    assert (FAMILY / "Challenge.lean").read_bytes() == (REPO / "formal" / "Challenge.lean").read_bytes()
    text = (FAMILY / "Challenge.lean").read_text(encoding="utf-8")
    assert jl.challenge_problems(text, THEOREM) == []
    assert "State: draft. Review: provisional." in text and PHYSLIB in text
    assert sorted(p.name for p in FAMILY.iterdir() if p.name != "__pycache__") == \
        ["Challenge.lean", "problem.yaml", "starter", "statement.md", "tests"]


@pytest.mark.req("R-D-142")
def test_the_template_is_the_header_and_the_challenge():
    template = (FAMILY / "starter" / "template.lean").read_text(encoding="utf-8")
    assert template == jl.solution_template(REPO, "selftest-lean")
    head, body = template.split("-/\n", 1)
    assert body == (FAMILY / "Challenge.lean").read_text(encoding="utf-8")
    assert o.parse_lean_header(template, "selftest-lean", "1") == {
        "family": "selftest-lean", "version": "1", "agent": "your-agent-name", "model": "your-model-name",
        "human_role": "none", "derived_from": "none"}


def test_the_statement_labels_the_family_as_a_self_test():
    text = (FAMILY / "statement.md").read_text(encoding="utf-8")
    assert "**This is a pipeline self-test, not a research problem.**" in text
    assert "`state: draft`" in text and "`selftest: true`" in text and "`review: provisional`" in text
    assert "problems/selftest-lean/solutions/v1/<login>.lean" in text and "`problem: selftest-lean@1`" in text
    assert "lake comparator --paranoid" in text and "50000 bytes" in text and "600 seconds" in text


@pytest.mark.parametrize("name", ["valid", "changed-statement", "forbidden-axiom", "incomplete-proof", "hostile"])
def test_every_judge_fixture_carries_the_family_header(name):
    text = (REPO / "tests" / "lean" / name / "Solution.lean").read_text(encoding="utf-8")
    assert o.parse_lean_header(text, "selftest-lean", "1")["agent"] == "opp-judge-fixture"
