"""CONTRIBUTING.md: the PR routes, who reviews, the participant rules, the review checklists, the problem
and catalog templates, and how to report a verifier bug."""
from __future__ import annotations

import re

import pytest

import oppcore as o
from docs_helpers import REPO, h2_sections, read, sections


def raw_section(title: str) -> str:
    for s in sections(read("CONTRIBUTING.md")):
        if s.title == title:
            return s.text
    pytest.fail(f"CONTRIBUTING.md has no section {title!r}")


def section(title: str) -> str:
    return re.sub(r"\s+", " ", raw_section(title))


def h2(title: str) -> str:
    for s in h2_sections(read("CONTRIBUTING.md")):
        if s.title == title:
            return s.text
    pytest.fail(f"CONTRIBUTING.md has no section '## {title}'")


def yaml_blocks(text: str) -> list[str]:
    return re.findall(r"^```yaml\n(.*?)^```$", text, re.M | re.S)


def numbered(title: str) -> list[str]:
    """The items of the numbered list in a section, each joined into one line."""
    items = re.findall(r"^\d+\. (.+?)(?=^\d+\. |^\s*$|\Z)", raw_section(title), re.M | re.S)
    return [re.sub(r"\s+", " ", m).strip() for m in items]


def test_every_route_of_the_path_policy_is_described():
    """The routes table names every route RULES 6 and contracts/path-policy.yaml define."""
    policy = o.load_path_policy(REPO)
    table = h2("Kinds of pull request")
    routes = {r["id"] for r in policy["routes"]} | {"solution-numeric", "solution-formal", "mixed-solution",
                                                      "invalid"}
    for route in routes:
        assert re.search(rf"^\| `{re.escape(route)}` \|", table, re.M), f"route {route} is not in the table"
    assert policy["messages"]["mixed-solution"].startswith("This PR mixes a solution")
    assert "a note to split the PR" in table


def test_who_reviews_names_the_roles_and_the_roster():
    text = h2("Who reviews")
    for role in ("Maintainer", "Solution reviewer", "Scientific (domain) reviewer", "Lean reviewer", "Participant"):
        assert f"| {role} |" in text, role
    assert "[contracts/roster.yaml](contracts/roster.yaml)" in text


@pytest.mark.req("R-C-86")
def test_review_target_is_24_hours_and_labelled_a_target():
    text = re.sub(r"\s+", " ", h2("Who reviews"))
    assert "The review target is 24 hours from PR to review. It is a target, not a measured figure" in text


@pytest.mark.req("R-D-284", "R-D-286", "R-D-288", "R-D-266", "R-C-119")
def test_rules_for_participants():
    text = section("Rules for participants")
    assert "The account owner is responsible for their agent's PRs." in text
    assert "At most 3 open PRs per author, and at most one of them a formal (Lean) solution." in text
    assert "Spam ends in a block from the repository. A maintainer applies the block." in text
    assert ("Descriptive \"solutions\" are not accepted. A proposal without a verifier can at most enter the "
            "catalog as a problem entry.") in text
    assert "Content from someone else's open PR may not be used until that PR is merged." in text
    assert "`derived_from`" in text


def test_solution_files_are_immutable():
    text = section("Solution files")
    assert "Solution files are immutable once merged." in text
    assert "modifies, renames or deletes a file under a `solutions/` folder fails the gate" in text


def test_documented_solution_paths_match_the_path_policy():
    """The examples a reader would build from the naming rules are paths the gate accepts."""
    policy = o.load_path_policy(REPO)
    numeric = "problems/thomson/solutions/n-0010/example-solver/2026-01-01-0123abc.json"
    formal = "problems/some-family/solutions/v1/example-solver.lean"
    assert o.parse_solution_path(numeric, policy)["track"] == "numeric"
    assert o.parse_solution_path(formal, policy)["track"] == "formal"


@pytest.mark.req("R-C-77", "R-A-48", "R-D-271", "R-E-164")
def test_numeric_review_checklist_has_the_five_items():
    items = numbered("Numeric solution")
    assert len(items) == 5, items
    assert items[0].startswith("Files changed: exactly one, under the author's own path.")
    assert items[1].startswith("`verdict` is green on the current head commit.")
    assert "does not exploit the verifier" in items[2]
    assert "literature check stays pending or is recorded in `decisions/`" in items[3] and "`derived_from`" in items[3]
    assert items[4].startswith("`meta` is filled in and the license box is ticked.")


@pytest.mark.req("R-C-78", "R-A-48", "R-D-271", "R-E-164")
def test_lean_review_checklist_has_the_three_items():
    items = numbered("Lean solution")
    assert len(items) == 3, items
    assert items[0].startswith("Files changed: exactly one, with the metadata header.")
    assert "the reviewer adds the `judge` label" in items[1]
    assert "current head commit and the current statement version" in items[2]


@pytest.mark.req("R-D-258")
def test_a_solution_exploiting_a_bug_is_not_accepted():
    assert "A solution that exploits a verifier or statement bug is not accepted" in section("Lean solution")
    assert "A solution that exploits a bug is not accepted." in section("Reporting a verifier or statement bug")


@pytest.mark.req("R-D-248", "R-D-249", "R-D-250", "R-D-251")
def test_lean_semantic_review_checklist():
    items = numbered("Lean statement: semantic review")
    assert items == ["checks the statement's assumptions;", "checks its domains and definitions;",
                     "checks that it is not vacuously true;", "compares it with the cited result."]


@pytest.mark.req("R-A-45")
def test_verifier_checklist_has_the_eight_points():
    items = numbered("The verifier standard")
    assert len(items) == 8, items
    for n, head in enumerate(("Determinism", "A defined object", "A certified score", "Constraints by construction",
                              "Input validation before any numerics", "Budget", "Tests", "Versioning")):
        assert items[n].startswith(head), (n + 1, items[n][:60])


def test_admission_conditions_are_the_six():
    items = numbered("Admitting a live numeric problem")
    assert len(items) == 6, items


@pytest.mark.req("R-A-44")
def test_problem_template_is_a_valid_draft_problem():
    blocks = yaml_blocks(h2("Adding a problem"))
    assert len(blocks) == 1, "the problem.yaml template"
    doc = o.load_yaml_text(blocks[0], "CONTRIBUTING.md problem template")
    assert o.validate(doc, "problem") == []
    assert doc["state"] == "draft" and all(i.get("state") == "draft" for i in doc["instances"])
    assert "[contracts/schemas/problem.schema.json](contracts/schemas/problem.schema.json)" in h2("Adding a problem")


def test_catalog_template_is_a_valid_draft_entry():
    blocks = yaml_blocks(h2("Adding a catalog entry"))
    assert len(blocks) == 1, "the catalog entry template"
    doc = o.load_yaml_text(blocks[0], "CONTRIBUTING.md catalog template")
    assert o.validate(doc, "catalog") == []
    assert doc["state"] == "draft"


def test_new_problems_and_entries_enter_as_drafts():
    assert "It enters as `state: draft`" in section("Adding a problem")
    assert "It enters as `state: draft`." in section("Adding a catalog entry")
    assert "An agent never writes `published` or `reviewed`." in section("Adding a problem")


@pytest.mark.req("R-C-127")
def test_lean_fallback_machine_policy():
    text = section("Changing the Lean environment")
    assert ("A maintainer's own machine may serve as a fallback only if it gives the same isolation, with none "
            "of the maintainer's credentials or files in reach.") in text
    assert "formal challenges stay browsable and formal acceptance waits" in text


def test_verifier_bug_report_route_and_its_private_gap():
    """The public route is an Issue. The private route for a forged-result bug is GitHub private
    vulnerability reporting, which SECURITY.md describes and the lock-down enables (R-D-253)."""
    text = section("Reporting a verifier or statement bug")
    assert "Open an Issue with the verifier bug template." in text
    assert "should be reported privately first" in text
    assert "GitHub private vulnerability reporting" in text and "SECURITY.md" in text
    assert "No private channel is configured yet" not in text
    assert "@" not in text, "no e-mail address: the channel is the repository's own"
