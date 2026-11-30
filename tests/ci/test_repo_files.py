"""CODEOWNERS and the PR and issue templates (R-B-64, R-D-268, R-E-69)."""
from __future__ import annotations

import json

import pytest
import yaml
from ci_helpers import REPO, ci, o

TEMPLATES = REPO / ".github" / "ISSUE_TEMPLATE"


def maintainers() -> set[str]:
    roster = ci.load_roster(REPO)
    return {p["login"].casefold() for p in roster["people"] if "maintainer" in p["roles"]}


@pytest.mark.req("R-B-64", "R-D-268", "R-C-63", "R-B-62")
def test_codeowners_gives_the_maintainers_every_path():
    rules = [line.split() for line in (REPO / "CODEOWNERS").read_text().splitlines()
             if line.strip() and not line.lstrip().startswith("#")]
    assert rules and rules[0][0] == "*", "the first rule is the catch-all, so later rules cannot drop an owner"
    owners = {o.removeprefix("@").casefold() for o in rules[0][1:]}
    assert owners and owners <= maintainers()
    for rule in rules[1:]:                      # any narrower rule keeps a maintainer as owner
        assert {o.removeprefix("@").casefold() for o in rule[1:]} & maintainers(), rule


@pytest.mark.req("R-E-69", "R-B-82", "R-D-281")
def test_the_pr_template_has_the_license_agreement_and_names_no_evidence_but_ci():
    t = (REPO / ".github" / "PULL_REQUEST_TEMPLATE.md").read_text()
    assert "- [ ] I license my contribution" in t and "CC BY 4.0" in t and "Apache-2.0" in t
    assert "- [ ] I own the account that opens this PR" in t
    assert "only the `verdict` check and the `record` workflow produce results" in t
    assert "A solution mixed with any other change fails" in t


@pytest.mark.req("R-E-69", "R-B-82", "R-A-36")
@pytest.mark.parametrize("name, label", [("problem-proposal", "problem-proposal"),
                                         ("verifier-bug", "verifier-bug"), ("catalog-error", "catalog-error")])
def test_the_issue_forms_parse_and_ask_for_what_they_need(name, label):
    doc = yaml.safe_load((TEMPLATES / f"{name}.yml").read_text())
    assert set(doc) == {"name", "description", "title", "labels", "body"} and doc["labels"] == [label]
    ids = [b["id"] for b in doc["body"] if b["type"] != "markdown"]
    assert len(ids) == len(set(ids)) and all(b["type"] in {"markdown", "input", "textarea", "dropdown", "checkboxes"}
                                             for b in doc["body"])
    assert any((b.get("validations") or {}).get("required") for b in doc["body"])


def test_a_forgery_bug_can_be_reported_privately_first():
    doc = yaml.safe_load((TEMPLATES / "verifier-bug.yml").read_text())
    assert "reported privately first" in doc["body"][0]["attributes"]["value"]


def _team() -> set[str]:
    return {p["login"].casefold() for p in ci.load_roster(REPO)["people"]} | {"github-actions", "github-actions[bot]"}


def _selftest(family: str) -> bool:
    return o.load_problem(REPO, family).get("selftest") is True


@pytest.mark.req("R-A-03")
def test_no_solution_on_a_real_instance_is_by_the_team_or_a_build_agent():
    """"We do not solve the problems": every committed solution file of a non-self-test family is by
    someone outside the roster and the automation, and so is every record for one on `records` (when
    this clone has the branch)."""
    policy = o.load_path_policy(REPO)
    files = ci.git(REPO, "ls-files", "-z", "problems").decode().split("\0")
    for f in files:
        parsed = o.parse_solution_path(f, policy) if f else None
        if parsed and not _selftest(f.split("/")[1]):
            assert parsed["login"].casefold() not in _team(), f
    ref = ci.git(REPO, "rev-parse", "--verify", "--quiet", "refs/remotes/origin/records", check=False).strip()
    names = ci.git(REPO, "ls-tree", "-r", "--name-only", "refs/remotes/origin/records", "--", "records/",
                   check=False).decode().split() if ref else []
    for n in names:
        if n.startswith("records/") and n.endswith(".json") and "/reference/" not in n:
            if _selftest(n.split("/")[1]):
                continue
            doc = json.loads(ci.git(REPO, "show", f"refs/remotes/origin/records:{n}"))
            login = (o.parse_solution_path(doc["submission"]["path"], policy) or {}).get("login", "")
            assert login.casefold() not in _team(), n
