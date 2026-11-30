"""The PR template and the bug report form say what the PRD asks of them (R-C-80, R-D-252).

tests/ci/test_repo_files.py checks the license checkbox and that the issue forms parse; these tests
add the two points it does not assert.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
GITHUB = REPO / ".github"


@pytest.mark.req("R-C-80")
def test_the_pr_template_has_a_license_checkbox_and_asks_for_the_meta_fields():
    t = (GITHUB / "PULL_REQUEST_TEMPLATE.md").read_text(encoding="utf-8")
    assert re.search(r"^- \[ \] I license my contribution", t, re.M)
    [line] = [p for p in t.split("\n- ") if "`meta` block" in p]
    for field in ("agent", "model", "human's role", "`derived_from`"):
        assert field in line, field
    assert "the header (Lean)" in line


@pytest.mark.req("R-D-252")
def test_a_verifier_or_statement_bug_has_an_issue_form_and_contributing_points_to_it():
    form = yaml.safe_load((GITHUB / "ISSUE_TEMPLATE" / "verifier-bug.yml").read_text(encoding="utf-8"))
    assert form["name"] == "Verifier or statement bug" and form["labels"] == ["verifier-bug"]
    assert "verifier" in form["description"] and "Lean statement" in form["description"]
    contributing = (REPO / "CONTRIBUTING.md").read_text(encoding="utf-8")
    assert "Open an Issue with the verifier bug template." in contributing


def review_rows() -> list[dict[str, str]]:
    lines = (REPO / "docs/build/REVIEW.md").read_text(encoding="utf-8").splitlines()
    head = next(i for i, line in enumerate(lines) if line.startswith("| id | pass | severity |"))
    names = [c.strip() for c in lines[head].strip("|").split("|")]
    rows = []
    for line in lines[head + 2:]:
        if not line.startswith("| "):
            break
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        assert len(cells) == len(names), line[:80]
        rows.append(dict(zip(names, cells)))
    return rows


@pytest.mark.req("R-E-05")
def test_the_contract_review_has_no_open_blocker():
    """The unit half of R-E-05: every blocker the Phase 2 contract reviews raised is closed by a commit
    in this history. The person's sign-off the PRD asks for is not on the brief's gate list; the lead
    raises it in HANDOVER (the row says so)."""
    import subprocess
    rows = [r for r in review_rows() if r["pass"].startswith("phase2")]
    assert len(rows) >= 50, "the Phase 2 review table must be read"
    blockers = [r for r in rows if r["severity"] == "blocker"]
    assert blockers
    for r in blockers:
        assert r["status"] == "closed", (r["id"], r["status"])
        for sha in re.findall(r"\b[0-9a-f]{7,40}\b", r["fix commit"]):
            ok = subprocess.run(["git", "-C", str(REPO), "cat-file", "-e", f"{sha}^{{commit}}"]).returncode == 0
            assert ok, (r["id"], sha)
        assert re.search(r"\b[0-9a-f]{7,40}\b", r["fix commit"]), r["id"]


DEFERRED = re.compile(r"profile|prize|sponsor|einstein\s*arena|dataset|export|backend|migrat", re.I)


def deferred_mentions(texts: dict[str, str]) -> list[str]:
    return [f"{name}:{n}: {line.strip()[:120]}" for name, text in texts.items()
            for n, line in enumerate(text.splitlines(), 1) if DEFERRED.search(line)]


@pytest.mark.req("R-E-135")
def test_no_acceptance_check_depends_on_deferred_scope():
    """PRD "After launch": person profiles, a prizes and sponsors page, export in EinsteinArena format
    or as a dataset, and a backend migration are deferred. Neither the inventory nor any check
    implementation names them."""
    sources = [REPO / "tools/dev/accept.py", *sorted((REPO / "tools/dev/checks").glob("*.py"))]
    assert len(sources) >= 2
    texts = {p.relative_to(REPO).as_posix(): p.read_text(encoding="utf-8") for p in sources}
    assert "CHECKS: list[Check] = [" in texts["tools/dev/accept.py"]
    found = deferred_mentions(texts)
    assert not found, "\n".join(found)
    assert deferred_mentions({"planted": 'Check("X1", "Person profiles render")'})   # the scan bites
