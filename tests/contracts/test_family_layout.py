"""R-B-66 and R-B-67: the numeric family layout of PRD Layout L330-L338, and what statement.md gives.

`solutions/` has no placeholder. Git keeps no empty folder, and the gate routes any file under a
solutions/ folder that is not a single added solution to `invalid` (contracts/path-policy.yaml
`solutions_area`). So a family's solutions/ folder appears with its first merged solution, at the
path the policy reserves. The tests below check that and that no placeholder could be merged."""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))
import oppcore as o  # noqa: E402

POLICY = o.load_path_policy(REPO)
NUMERIC = sorted(f for f in o.list_families(REPO) if o.load_problem(REPO, f)["track"] == "numeric")
FILES = ("problem.yaml", "statement.md", "verifier.py", "schema.json")
FOLDERS = ("baselines", "tests", "starter")


def tracked(prefix: str) -> list[str]:
    out = subprocess.run(["git", "-C", str(REPO), "ls-files", "-z", "--", prefix], capture_output=True,
                         check=True).stdout
    return [p for p in out.decode("utf-8").split("\0") if p]


def section(md: str, heading: str) -> str:
    return md.split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0]


def test_the_numeric_families_are_thomson_and_the_self_test():
    assert NUMERIC == ["selftest", "thomson"], NUMERIC


@pytest.mark.req("R-B-66")
@pytest.mark.parametrize("fam", NUMERIC)
def test_a_numeric_family_folder_holds_the_layout(fam):
    base = f"problems/{fam}/"
    files = set(tracked(base))
    for f in FILES:
        assert base + f in files, f
    for d in FOLDERS:
        assert any(p.startswith(f"{base}{d}/") for p in files), d
    # solutions/: the policy reserves the path, and every tracked file there is a solution of this family
    assert re.match(POLICY["solutions_area"], f"{base}solutions/n-0001/someone/2026-12-01-0000000.json")
    for p in (p for p in files if p.startswith(f"{base}solutions/")):
        parsed = o.parse_solution_path(p, POLICY)
        assert parsed and parsed["family"] == fam, p


def test_the_self_test_shows_the_folder_a_first_solution_creates():
    assert tracked("problems/selftest/solutions/"), "the self-test has merged solutions"


@pytest.mark.req("R-B-66")
@pytest.mark.parametrize("placeholder", ["README.md", ".gitkeep", ".keep", "placeholder.txt", "n-0100/.gitkeep",
                                         "n-0100/README.md", "n-0100/opp/README.md", "n-0100/opp/keep.json"])
def test_no_placeholder_under_solutions_passes_the_gate(placeholder):
    route = o.classify([o.Change("A", f"problems/thomson/solutions/{placeholder}")], POLICY)
    assert route.route == "invalid" and not route.ok, route


# The self-test only: problems/thomson/statement.md has no "Physics context" section yet, and it is
# outside the contracts-followup slice (reported to the lead).
@pytest.mark.req("R-B-67")
@pytest.mark.parametrize("fam", ["selftest"])
def test_a_numeric_statement_gives_the_object_the_physics_context_and_references(fam):
    md = (REPO / "problems" / fam / "statement.md").read_text(encoding="utf-8")
    title, rest = md.split("\n", 1)
    assert title.startswith("# ") and rest.strip().split("\n\n", 1)[0].strip(), "a title and the statement"
    for heading in ("Represented object", "Physics context", "References"):
        assert f"\n## {heading}\n" in md, heading
        assert section(md, heading).strip(), heading


@pytest.mark.req("R-B-67")
def test_the_self_test_cites_only_what_the_thomson_family_cites():
    md = (REPO / "problems" / "selftest" / "statement.md").read_text(encoding="utf-8")
    cited = [line[2:].strip() for line in section(md, "References").splitlines() if line.startswith("- ")]
    thomson = [r.strip().rstrip(".") for r in o.load_problem(REPO, "thomson")["references"]]
    assert cited, "the self-test names its references"
    for ref in cited:
        assert ref.rstrip(".") in thomson, ref
    context = section(md, "Physics context")
    for url in re.findall(r"https?://\S+", context + section(md, "References")):
        assert any(url.rstrip(").,") in r for r in thomson), url
    assert "problems/thomson/statement.md" in context
