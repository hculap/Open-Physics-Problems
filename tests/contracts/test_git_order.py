"""PLAN intro and PRD risks: the Step 1 evidence for the three hard paths is committed before any
inventory is built (R-E-02, the git-order part of R-E-161).

Step 1 evidence is the committed evidence folder of each hard path: the GitHub plumbing spike, the
Lean judge spike, and the numeric judge's acceptance checks. Inventory is a real problem family
(`problems/<family>/problem.yaml`, which defines its instances) or a catalog entry. The self-test
families are test fixtures (brief section 6), not inventory. The Thomson verifier and payload schema
were the numeric judge's own Step 1 object and are not counted as inventory; the family's
`problem.yaml` with its instances is.

The test reads the real history, so it needs a full clone; a shallow clone fails it.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
EVIDENCE = {
    "GitHub plumbing": "docs/build/evidence/spike-plumbing",
    "Lean judge": "docs/build/evidence/spike-lean",
    "numeric judge": "docs/build/evidence/N1",
}
SELFTEST_FAMILIES = {"selftest", "selftest-lean"}


def git(*args: str) -> str:
    r = subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True)
    if r.returncode not in (0, 1):
        pytest.fail(f"git {' '.join(args)} failed: {r.stderr.strip()[:300]}")
    return r.stdout if r.returncode == 0 else ""


def is_ancestor(a: str, b: str) -> bool:
    r = subprocess.run(["git", "-C", str(REPO), "merge-base", "--is-ancestor", a, b], capture_output=True)
    if r.returncode not in (0, 1):
        pytest.fail(f"git merge-base failed for {a} {b}: {r.stderr.decode()[:300]}")
    return r.returncode == 0


def first_add(path: str) -> str:
    out = git("log", "--diff-filter=A", "--format=%H", "--reverse", "--", path).split()
    if not out:
        pytest.fail(f"{path} was never committed")
    return out[0]


def inventory_adds() -> dict[str, list[str]]:
    """commit -> inventory files it added."""
    out = git("log", "--diff-filter=A", "--format=@%H", "--name-only", "--", "problems/*/problem.yaml",
              "catalog/*.yaml")
    adds: dict[str, list[str]] = {}
    commit = None
    for line in out.splitlines():
        if line.startswith("@"):
            commit = line[1:]
        elif line.strip():
            parts = line.split("/")
            if parts[0] == "problems" and (len(parts) != 3 or parts[1] in SELFTEST_FAMILIES):
                continue
            if parts[0] == "catalog" and len(parts) != 2:
                continue
            adds.setdefault(commit, []).append(line)
    return adds


@pytest.mark.req("R-E-02", "R-E-161")
def test_step1_evidence_for_all_three_hard_paths_precedes_every_inventory_commit():
    if git("rev-parse", "--is-shallow-repository").strip() != "false":
        pytest.fail("a shallow clone cannot show the commit order; fetch the full history")
    evidence = {name: first_add(path) for name, path in EVIDENCE.items()}
    adds = inventory_adds()
    files = [f for fs in adds.values() for f in fs]
    assert any(f.startswith("problems/") for f in files) and sum(f.startswith("catalog/") for f in files) >= 20, \
        "the scan must see the real families and the catalog"
    late = [f"{name} evidence ({sha[:8]}) is not an ancestor of {c[:8]}, which adds {', '.join(fs[:3])}"
            for c, fs in adds.items() for name, sha in evidence.items() if not is_ancestor(sha, c)]
    assert not late, "\n".join(late)


def test_the_order_check_is_not_vacuous():
    """Swapped, the check fires: the oldest inventory commit is not an ancestor of any evidence commit."""
    oldest = list(inventory_adds())[-1]                  # git log lists newest first
    for path in EVIDENCE.values():
        evidence = first_add(path)
        assert evidence != oldest and not is_ancestor(oldest, evidence), path


@pytest.mark.req("R-F-99")
def test_the_selftest_family_stays_as_the_canary():
    """Brief section 6: problems/selftest/ is on the final commit, and no commit after its creation
    deletes it. The family is its defining files; other files in the folder (tests, starters) may be
    renamed without the family going away."""
    if git("rev-parse", "--is-shallow-repository").strip() != "false":
        pytest.fail("a shallow clone cannot show the history; fetch the full history")
    defining = [f"problems/selftest/{n}" for n in ("problem.yaml", "statement.md", "verifier.py", "schema.json")]
    for rel in defining:
        assert git("cat-file", "-t", f"HEAD:{rel}").strip() == "blob", rel
        first_add(rel)
    deleted = git("log", "--no-renames", "--diff-filter=D", "--name-only", "--format=@%H", "--", *defining).split()
    assert not deleted, deleted
