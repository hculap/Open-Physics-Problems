"""The formal families transcribed from the Physlib to-do list (formal/SHORTLIST.yaml).

Each is draft, or published on the maintainer's recorded instruction (`published_by`, D-040), and its
statement stays provisional. Each holds a theorems-only challenge that the judge's challenge lint
accepts, and ships the judge's own solution template byte for byte. The template goes through
the solution gate: it is refused for its `sorry` and for nothing else."""
from __future__ import annotations

import re
import sys
from pathlib import Path

import judge_lean as jl
import oppcore as o
import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests" / "contracts"))
import published_by  # noqa: E402

FAMILY_FILES = {"problem.yaml", "statement.md", "Challenge.lean", "starter"}
PERMITTED_AXIOMS = ["Classical.choice", "Quot.sound", "propext"]


def _families() -> list[str]:
    return [f for f in jl.formal_families(REPO) if not o.load_problem(REPO, f).get("selftest")]


FAMILIES = _families()


@pytest.mark.req("R-D-195")
def test_there_are_draft_formal_families_to_check():
    assert FAMILIES, "no formal family besides the self-test"


@pytest.mark.req("R-D-210", "R-E-156")
@pytest.mark.parametrize("fam", FAMILIES)
def test_the_family_is_a_draft_or_published_with_a_provisional_statement(fam):
    raw = o.load_yaml(o.problem_dir(REPO, fam) / "problem.yaml")
    assert o.validate(raw, "problem") == []
    prob = o.load_problem(REPO, fam)
    # agents write only draft; the maintainer may publish it with `published_by` (RULES 1.3, D-040)
    why = published_by.draft_or_published(REPO, raw)
    assert not why, "; ".join(why)
    assert prob["statement"]["review"] == "provisional", "only a Lean reviewer's decision sets reviewed"
    assert prob["track"] == "formal" and prob["objective"] == "satisfy"
    assert prob["kind"] == "formalize" and prob["source"] == "physlib"
    assert "selftest" not in raw and "scientific_status" not in raw
    assert prob["version"] == prob["statement"]["version"] == 1
    assert prob["proposer"] is None and prob["verifier_author"] is None and prob["reviewers"] == []
    assert prob["prize"] is None and prob["bound"] is None
    f = prob["formal"]
    assert f["theorem"].startswith("OpenPhysicsProblems.")
    assert f["permitted_axioms"] == PERMITTED_AXIOMS
    assert 0 < f["time_limit_s"] <= 1800 and 0 < f["max_solution_bytes"] <= 200_000


@pytest.mark.req("R-B-73", "R-D-141", "R-D-142")
@pytest.mark.parametrize("fam", FAMILIES)
def test_the_family_holds_only_the_formal_family_files(fam):
    d = o.problem_dir(REPO, fam)
    assert {p.name for p in d.iterdir()} == FAMILY_FILES
    assert [p.name for p in (d / "starter").iterdir()] == ["template.lean"]


@pytest.mark.req("R-B-73", "R-A-166", "R-A-183", "R-E-159", "R-A-189")
@pytest.mark.parametrize("fam", FAMILIES)
def test_the_challenge_passes_the_challenge_lint(fam):
    text = (o.problem_dir(REPO, fam) / "Challenge.lean").read_text(encoding="utf-8")
    theorem = o.load_problem(REPO, fam)["formal"]["theorem"]
    assert jl.challenge_problems(text, theorem) == []
    imports = re.findall(r"^import\s+(\S+)\s*$", text, re.M)
    assert imports and all(re.fullmatch(r"(?:Physlib|QuantumInfo)(?:\.\w+)+", m) for m in imports)
    code = jl.strip_comments(text)
    assert re.search(r":=\s*by\s+sorry\s+end\s", code), "the proof is `by sorry`"


@pytest.mark.req("R-B-40", "R-A-183")
@pytest.mark.parametrize("fam", FAMILIES)
def test_the_challenge_holds_no_banned_token_but_its_sorry(fam):
    data = (o.problem_dir(REPO, fam) / "Challenge.lean").read_bytes()
    limit = o.load_problem(REPO, fam)["formal"]["max_solution_bytes"]
    why = jl.gate_reason(data, limit)
    assert why is not None and "`sorry`" in why
    # doc comments included: a solution keeps them, and the gate reads comments too
    assert jl.gate_reason(data.replace(b"sorry", b"trivial"), limit) is None


@pytest.mark.req("R-D-142")
@pytest.mark.parametrize("fam", FAMILIES)
def test_the_starter_is_the_judge_template_byte_for_byte(fam):
    d = o.problem_dir(REPO, fam)
    assert (d / "starter" / "template.lean").read_bytes() == jl.solution_template(REPO, fam).encode("utf-8")


@pytest.mark.req("R-D-142", "R-B-40")
@pytest.mark.parametrize("fam", FAMILIES)
def test_the_template_passes_the_header_and_its_only_gate_finding_is_sorry(fam):
    prob = o.load_problem(REPO, fam)
    data = (o.problem_dir(REPO, fam) / "starter" / "template.lean").read_bytes()
    text = data.decode("utf-8")
    assert jl.header_reason(text, fam, prob["statement"]["version"]) is None
    assert jl.header_reason(text, fam, prob["statement"]["version"] + 1) is not None
    limit = prob["formal"]["max_solution_bytes"]
    why = jl.gate_reason(data, limit)
    assert why is not None and "`sorry`" in why
    assert text.count("sorry") == 1
    # with the hole filled, the gate finds nothing else: no banned word hides in the doc comments
    assert jl.gate_reason(data.replace(b"sorry", b"trivial"), limit) is None


@pytest.mark.req("R-D-210")
def test_the_formal_judge_runs_the_comparator_in_paranoid_mode():
    assert jl.comparator_command("lake", True)[:3] == ["lake", "comparator", "--paranoid"]


@pytest.mark.req("R-D-211")
@pytest.mark.parametrize("fam", FAMILIES)
def test_the_statement_page_says_its_state_provisional_and_cites_the_pinned_source(fam):
    prob = o.load_problem(REPO, fam)
    md = (o.problem_dir(REPO, fam) / "statement.md").read_text(encoding="utf-8")
    assert f"`state: {prob['state']}`" in md and "`review: provisional`" in md
    if prob["state"] == "published":
        assert "D-040" in md, "a family published without a person's read says so (D-040 c)"
    for heading in ("## Statement", "## Source", "## What a solution is", "## How it is judged", "## Review"):
        assert f"\n{heading}\n" in md, heading
    pin = prob["statement"]["upstream"].split()[1].rstrip(",")
    assert re.fullmatch(r"[0-9a-f]{40}", pin)
    assert f"/blob/{pin}/" in md
    assert f"problem: {fam}@{prob['statement']['version']}" in md
    assert prob["formal"]["theorem"].rsplit(".", 1)[-1] in md
    for word in sorted({"draft", "published", "reviewed"} - {prob["state"]}):
        assert not re.search(rf"\bstate:\s*{word}\b", md), word
    assert not re.search(r"\breview:\s*(?:published|reviewed)\b", md)
