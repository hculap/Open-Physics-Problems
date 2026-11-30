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

import re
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


# ---------------------------------------------------------------------------
# The contract freeze (R-A-11, R-E-01, R-E-162)
# ---------------------------------------------------------------------------

# The Phase 2 exit: the last main commit before the first Phase 4 slice root. The index, Thomson,
# cli and site slices all branch from it (their merges 22e04b6, 9cc19e4, bc5d0f6 and 4f05b43). The
# Phase 3 hard-path merges (numeric judge 8fdd345, Step 0 fixtures b02bcb9) are its ancestors.
FREEZE = "3a8773fa598c5b9b986e6a7c5a7fb7212d7b163e"
FIRST_SLICE_MERGES = ("22e04b6", "9cc19e4", "bc5d0f6", "4f05b43")

# Every commit after the freeze that changed contracts/, with the DECISIONS entries that amend the
# contracts by it. A new contract change fails this test until it names its D entry here.
# D-045 records the contracts-followup amendments (the brief planned D-035, and D-035 to D-044 went
# to other decisions). It also covers 7b225b7, which no earlier entry names (RULES 3.3
# `instance.yaml` path null and the RULES 7 index rules).
AMENDED_BY = {
    "fb1905f9b95bffe18a739e4c2fb79430d05c9c03": ("D-023", "D-024"),   # named in D-024
    "7b225b77e2039e435ce8a2e64577a4b8d93978e4": ("D-045",),           # index contract questions
    "1bdc2ebb628691a5a398d92a78e1e76c379f2189": ("D-024",),           # named in D-024
    "18e854fe25cca5807372e0481f814c473d07c316": ("D-024",),           # "the P2R4 fix commit"
    "e519fa0f442ad1b594eb53d8c18e40c850a6048d": ("D-024",),           # the Lean runner's first pin
    "499c9b686976aebda8f572b4b0ad5335d646884e": ("D-024", "D-030"),   # wave-2 answers, RecursionError
    "ed0140b4f586e86ebef1e898dabf46687f9c37ef": ("D-024", "D-030"),   # deep YAML (runners.json)
    "1c9e0535452e1476de5b0a20ef8cf4f75a6acdd1": ("D-033",),
    "61ca83c1ef1725358e1ce7dbb827f2cede66e5ba": ("D-030",),           # catalog/README.md as platform
    "b68db5d65fd9045a92267492f49b409d26213535": ("D-030",),           # formal docs as platform, per D-030
    "c433ebc68190da147d13917d27e9b834f4e23a6c": ("D-031",),           # leaderboard: origin and improvement
    "817230f59fb3a7697a30eda2a1a8d4ebbe199370": ("D-045",),           # contracts-followup: problem.yaml
    "09a01a7a06dc06cc31f25ab9043b47968c1f693a": ("D-045",),           # contracts-followup: record
    "61507c9a0b557478b648284e039ce84bb0c137e4": ("D-045",),           # contracts-followup: decisions
    "36ddb6017076c331d23c078c34d5f14f9f43c170": ("D-045",),           # contracts-followup: satisfy score
    "5b460fd22767f3cf521386e872dfe8ed439d5167": ("D-040", "D-045"),   # published_by; no `published` kind
    "c4ae205a3c787174a8c233e915f6b2a09d5239a2": ("D-040",),           # known_gaps (D-040 c)
    "86d0566b5cb1a104e9fa306e11e3eca9358ecbe8": ("D-040",),           # published_by: the two rules only
    "b1fcc7a5d01bc9af392c6ad132034bbab8e5d89a": ("D-040",),           # known_gaps items up to 1200 chars
    "9368117e35e02b54af496ef4cb230f7bc513b0f2": ("D-040",),           # publish flip: formal track open (D-040 e)
    "0488ce6d8fe459f02abb1ef89d187a84c1dd1027": ("D-039", "D-047"),  # leaderboard schema: count descriptions
    "7227552e990f847d56c61af78d719b39b1159f3b": ("D-047",),  # leaderboard schema: first-wins and reviewed-statement counting
    "6a69e1e5cd1b31d4476d5bb26a8dad7c7c8ccdcb": ("D-033", "D-047"),  # leaderboard schema: copy, warm-up, self-test exclusions
    "a33af7c9cb82fc8d8312318614d8b4633557cc24": ("D-039", "D-047"),  # RULES 8: unresolved derived_from is a declared derivation
    "0ca5536229cf2c8852deadb7589400ce81dec9a3": ("D-024",),           # lean-env-route runner re-pin (lean_project refactor)
    "6f8e54ab2438dc34de26ea541f19c31e42319c0a": ("D-039",),           # site-followup: RULES 7 --base-url, OPP_SITE_URL
    "3f03ae4d0371a641fa453bb333239b0fb93ef3ff": ("D-040",),           # site-followup: reviewed_by_person in problems-index
    "913869acf5fef2186ac559353b0188cbfa007080": ("D-040",),           # site-followup: known_gaps in problems-index
    "d45436354fd10413274ebb6bea567e713c33430d": ("D-043",),           # reviewed_by_person description follows D-043
    "91673ac345fa652e7d4fbbc6d2c8311ac37a1e91": ("D-024", "D-044"),   # sec-fixes runner re-pin (D-044 7)
    "021ffbaaa84bd4e561ac4a5b53d8f8286eb8a854": ("D-049",),           # RULES 5.6: a reverify copies the earliest record (SR6-01)
}


def _full_history() -> None:
    if git("rev-parse", "--is-shallow-repository").strip() != "false":
        pytest.fail("a shallow clone cannot show the commit order; fetch the full history")
    if git("cat-file", "-t", FREEZE).strip() != "commit":
        pytest.fail(f"the freeze commit {FREEZE[:12]} is not in this clone")


def branch_roots() -> dict[str, list[str]]:
    """merge -> the first commits of the branches it merged: the commits of `M^1..M^k` none of
    whose parents are in that set. Only merges after the freeze."""
    roots: dict[str, list[str]] = {}
    for m in git("rev-list", "--merges", f"{FREEZE}..HEAD").split():
        parents = git("rev-list", "--parents", "-n", "1", m).split()[1:]
        for p in parents[1:]:
            own = git("rev-list", f"{parents[0]}..{p}").split()
            ownset = set(own)
            for c in own:
                if not any(q in ownset for q in git("rev-list", "--parents", "-n", "1", c).split()[1:]):
                    roots.setdefault(m, []).append(c)
    return roots


@pytest.mark.req("R-A-11", "R-E-01", "R-E-162")
def test_every_slice_branched_after_the_contract_freeze():
    _full_history()
    roots = branch_roots()
    assert len(roots) >= 10, "the scan must see the Phase 4 slice merges"
    early = [f"merge {m[:8]}: branch root {c[:8]} does not descend from the freeze {FREEZE[:8]}"
             for m, cs in roots.items() for c in cs if not is_ancestor(FREEZE, c)]
    assert not early, "\n".join(early)


def test_the_freeze_is_the_fork_point_of_the_first_slices():
    """Not vacuous: the first Phase 4 slices fork exactly at the freeze, so no later main commit
    could be named instead, and the Phase 3 hard-path merges precede it."""
    _full_history()
    roots = branch_roots()
    for m in FIRST_SLICE_MERGES:
        merge = git("rev-parse", m).strip()
        parents = {p for c in roots[merge] for p in git("rev-list", "--parents", "-n", "1", c).split()[1:]}
        assert parents == {FREEZE}, (m, sorted(parents))
    for m in ("8fdd345", "b02bcb9"):
        assert is_ancestor(m, FREEZE), m
    # the main commit after the freeze is not an ancestor of those roots: a later freeze would fail
    child = git("rev-list", "--first-parent", "--reverse", f"{FREEZE}..{FIRST_SLICE_MERGES[0]}").split()[0]
    assert not any(is_ancestor(child, c) for m in FIRST_SLICE_MERGES for c in roots[git("rev-parse", m).strip()])


def contract_commits() -> list[str]:
    """Every non-merge commit after the freeze that changed contracts/, and every merge that made a
    contracts/ change of its own: a hunk in its combined diff, which differs from every parent
    (a conflict resolution or an edit inside the merge)."""
    plain = git("log", "--full-history", "--no-merges", "--format=%H", f"{FREEZE}..HEAD", "--", "contracts/").split()
    own = [m for m in git("rev-list", "--merges", f"{FREEZE}..HEAD").split()
           if git("diff-tree", "--cc", "--format=", m, "--", "contracts/").strip()]
    return plain + own


@pytest.mark.req("R-A-11", "R-E-01", "R-E-162")
def test_every_contract_change_after_the_freeze_names_the_decision_that_amends_it():
    _full_history()
    changed = contract_commits()
    assert len(changed) >= 10, "the scan must see the known amendments"
    unnamed = [f"{c[:12]} {git('log', '-1', '--format=%s', c).strip()[:90]}" for c in changed if c not in AMENDED_BY]
    assert not unnamed, "contract changes after the freeze with no DECISIONS entry in AMENDED_BY:\n" + "\n".join(unnamed)
    decisions = (REPO / "docs" / "build" / "DECISIONS.md").read_text(encoding="utf-8")
    headings = set(re.findall(r"^## (D-\d{3})\b", decisions, re.MULTILINE))
    missing = sorted({d for c in changed for d in AMENDED_BY[c]} - headings)
    assert not missing, f"AMENDED_BY names decisions that DECISIONS.md does not have: {missing}"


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
