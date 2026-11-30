"""`opp check-pr`: the gate's classification (tools/ci.py's classify, which is oppcore.classify with
the base's path policy plus the catalog/README.md rule of DECISIONS D-030) on the working tree, plus
the solution-file rules that need no GitHub API."""
from __future__ import annotations

import hashlib
import re

import pytest
from cli_helpers import (
    SELFTEST,
    add_formal_family,
    add_numeric_family,
    base_env,
    commit_all,
    git,
    make_clone,
    o,
    opp,
)

NEW = ("--agent", "a", "--model", "m", "--human-role", "none")


@pytest.fixture
def repo(tmp_path):
    clone = make_clone(tmp_path / "clone")
    add_numeric_family(clone, "cli-draft", state="draft")
    add_formal_family(clone, "cli-formal", selftest=True)
    commit_all(clone, "test: add fixture families")
    git(clone, "branch", "opp-test-base")
    return clone


def check(repo, tmp_path, *args):
    return opp(repo, "check-pr", "--base", "opp-test-base", *args, env=base_env(tmp_path))


def route_of(result) -> str:
    m = re.search(r"^route: (\S+)$", result.stdout, re.MULTILINE)
    assert m, result.stdout + result.stderr
    return m.group(1)


def new_solution(repo, tmp_path, problem="selftest/n-0002", login="gate-user"):
    r = opp(repo, "new", problem, *NEW, "--login", login, env=base_env(tmp_path))
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


CASES = {     # case id: (the route the CI gate gives, the change)
    "solution-numeric": ("solution-numeric", lambda repo: None),
    "platform": ("platform", lambda repo: (repo / "tools" / "extra.py").write_text("x = 1\n")),
    "problem": ("problem", lambda repo: (repo / "problems" / "selftest" / "statement.md").write_text("changed\n")),
    "formal-env": ("formal-env", lambda repo: (repo / "formal" / "comparator.json").write_text("{}\n")),
    "catalog": ("catalog", lambda repo: ((repo / "catalog").mkdir(exist_ok=True),
                                         (repo / "catalog" / "x.yaml").write_text("id: x\n"))),
    "decision": ("decision", lambda repo: ((repo / "decisions").mkdir(exist_ok=True),
                                           (repo / "decisions" / "x.yaml").write_text("a: 1\n"))),
    "catalog+platform": ("catalog+platform", lambda repo: ((repo / "catalog").mkdir(exist_ok=True),
                                                           (repo / "catalog" / "x.yaml").write_text("id: x\n"),
                                                           (repo / "README.extra").write_text("x\n"))),
    "catalog-readme": ("platform", lambda repo: ((repo / "catalog").mkdir(exist_ok=True),
                                                 (repo / "catalog" / "README.md").write_text("changed\n"))),
}


@pytest.mark.req("R-D-131")
@pytest.mark.parametrize("case", sorted(CASES))
def test_route_matches_the_ci_classification_of_the_same_commits(repo, tmp_path, case):
    """With the change committed, check-pr's route equals tools/ci.py's classify over
    oppcore.git_changes with the base commit's path policy: the code and inputs the CI gate uses.
    A change to catalog/README.md alone routes as platform there (D-030), and so it does here."""
    import ci
    expected, make = CASES[case]
    if case == "solution-numeric":
        new_solution(repo, tmp_path)
    else:
        make(repo)
    commit_all(repo, "test: the change under test")
    base_sha = git(repo, "rev-parse", "opp-test-base").strip()
    policy = o.load_yaml_text(git(repo, "show", f"{base_sha}:contracts/path-policy.yaml"))
    ci_route = ci.o.classify(o.git_changes(repo, base_sha, "HEAD"), policy)
    r = check(repo, tmp_path)
    assert route_of(r) == ci_route.route == expected
    assert r.returncode == (0 if ci_route.ok else 1), r.stdout
    # an untracked file does not change what --committed checks
    (repo / "untracked-note.txt").write_text("not committed\n")
    r = check(repo, tmp_path, "--committed")
    assert route_of(r) == ci_route.route and "(committed changes only)" in r.stdout


@pytest.mark.req("R-D-131")
@pytest.mark.parametrize("make,route,message", [
    (lambda repo: (repo / "README.extra").write_text("x\n"), "mixed-solution", "mixed-solution"),
    (lambda repo: (repo / "problems/selftest/solutions/n-0002/other").mkdir(parents=True) or
     (repo / "problems/selftest/solutions/n-0002/other/notes.txt").write_text("x\n"), "mixed-solution",
     "mixed-solution"),
], ids=["solution-plus-root-file", "solution-plus-stray-file"])
def test_a_solution_mixed_with_anything_fails_with_the_split_message(repo, tmp_path, make, route, message):
    new_solution(repo, tmp_path)
    make(repo)
    r = check(repo, tmp_path)
    assert r.returncode == 1 and route_of(r) == route
    assert o.load_path_policy(repo)["messages"][message] in r.stdout and "gate: fail" in r.stdout


def test_uncommitted_and_untracked_files_are_part_of_the_check(repo, tmp_path):
    rel = new_solution(repo, tmp_path)
    r = check(repo, tmp_path)
    assert r.returncode == 0 and route_of(r) == "solution-numeric", r.stdout
    assert f"  A {rel}" in r.stdout and "(includes uncommitted and untracked files)" in r.stdout


def test_modifying_a_merged_solution_is_invalid(repo, tmp_path):
    rel = new_solution(repo, tmp_path)
    commit_all(repo, "test: merge a solution")
    git(repo, "branch", "-f", "opp-test-base", "HEAD")
    (repo / rel).write_text("{}\n")
    r = check(repo, tmp_path)
    assert r.returncode == 1 and route_of(r) == "invalid"
    assert o.load_path_policy(repo)["messages"]["solution-modified"] in r.stdout


def test_the_policy_comes_from_the_base_commit_not_the_working_tree(repo, tmp_path):
    policy_file = repo / "contracts" / "path-policy.yaml"
    policy_file.write_text(policy_file.read_text().replace("Split it:", "Merge it anyway:"))
    new_solution(repo, tmp_path)
    r = check(repo, tmp_path)
    assert r.returncode == 1 and route_of(r) == "mixed-solution"
    assert "Split it: one PR for the solution file only" in r.stdout and "Merge it anyway" not in r.stdout


def test_a_stale_hash_in_the_file_name_fails_and_names_the_right_one(repo, tmp_path):
    rel = new_solution(repo, tmp_path)
    path = repo / rel
    path.write_text(path.read_text().replace('"method": ""', '"method": "edited after opp new"'))
    want = hashlib.sha256(path.read_bytes()).hexdigest()[:7]
    r = check(repo, tmp_path)
    assert r.returncode == 1 and route_of(r) == "solution-numeric"
    assert f"FAIL: the file name must end in the first 7 hex characters of its SHA-256 ({want})" in r.stdout


def test_a_draft_family_is_not_open(repo, tmp_path):
    new_solution(repo, tmp_path, "cli-draft/n-0002")
    r = check(repo, tmp_path)
    assert r.returncode == 1 and o.load_path_policy(repo)["messages"]["not-open"] in r.stdout


def test_the_not_open_line_is_printed_once(repo, tmp_path):
    """CONF-19: a draft instance of a draft family breaks two rules with the same message; the
    summary names it once."""
    new_solution(repo, tmp_path, "cli-draft/n-0002")
    assert o.get_instance(repo, "cli-draft/n-0002").problem["state"] == "draft"
    r = check(repo, tmp_path)
    not_open = o.load_path_policy(repo)["messages"]["not-open"]
    assert r.returncode == 1 and r.stdout.count(not_open) == 1, r.stdout
    fails = [line for line in r.stdout.splitlines() if line.startswith("FAIL")]
    assert len(fails) == len(set(fails)), fails


def test_a_copy_of_a_merged_file_is_refused(repo, tmp_path):
    rel = new_solution(repo, tmp_path, login="first")
    commit_all(repo, "test: merge the original")
    git(repo, "branch", "-f", "opp-test-base", "HEAD")
    copy = rel.replace("/first/", "/second/")
    (repo / copy).parent.mkdir(parents=True)
    (repo / copy).write_bytes((repo / rel).read_bytes())
    r = check(repo, tmp_path)
    assert r.returncode == 1
    assert o.load_path_policy(repo)["messages"]["duplicate-content"] + f" ({rel})" in r.stdout


def test_the_login_in_the_path_is_checked_when_given(repo, tmp_path):
    new_solution(repo, tmp_path, login="someone")
    r = check(repo, tmp_path, "--login", "someone-else")
    assert r.returncode == 1 and "the login in the path (someone) is not someone-else" in r.stdout
    assert check(repo, tmp_path, "--login", "someone").returncode == 0


def test_a_payload_that_breaks_the_family_schema_fails(repo, tmp_path):
    src = SELFTEST / "starter" / "n-0002.json"
    bad = src.read_text().replace('"0", "0", "1"', '"0", "0", "one"')
    folder = repo / "problems/selftest/solutions/n-0002/schema-user"
    folder.mkdir(parents=True)
    name = f"2026-11-30-{hashlib.sha256(bad.encode()).hexdigest()[:7]}.json"
    (folder / name).write_text(bad)
    r = check(repo, tmp_path)
    assert r.returncode == 1 and "the payload does not match problems/selftest/schema.json" in r.stdout


@pytest.mark.req("R-D-88")
def test_formal_solutions_take_the_formal_route_and_check_the_header(repo, tmp_path):
    rel = new_solution(repo, tmp_path, "cli-formal/v1", login="prover")
    r = check(repo, tmp_path)
    assert r.returncode == 0 and route_of(r) == "solution-formal", r.stdout
    path = repo / rel
    path.write_text(path.read_text().replace("problem: cli-formal@1", "problem: other-family@1"))
    r = check(repo, tmp_path)
    assert r.returncode == 1 and o.load_path_policy(repo)["messages"]["header-mismatch"] in r.stdout


def test_main_falls_back_to_origin_main_in_a_fresh_clone(tmp_path):
    """A clone of a fork has `origin/main` and no local `main` unless main was checked out. Build that
    state inside the clone, whatever branch the source checkout is on."""
    clone = make_clone(tmp_path / "clone")
    git(clone, "switch", "--quiet", "-c", "opp-test-work")
    if git(clone, "branch", "--list", "main").strip():
        git(clone, "branch", "-D", "main")
    git(clone, "update-ref", "refs/remotes/origin/main", "HEAD")
    head = git(clone, "rev-parse", "HEAD").strip()
    r = opp(clone, "check-pr", env=base_env(tmp_path))
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.startswith(f"base: origin/main ({head[:12]})")
    assert "route: platform" in r.stdout and "message: no changed files" in r.stdout
    git(clone, "branch", "main", "HEAD")
    assert opp(clone, "check-pr", env=base_env(tmp_path)).stdout.startswith(f"base: main ({head[:12]})")
    r = opp(clone, "check-pr", "--base", "no-such-branch", env=base_env(tmp_path))
    assert r.returncode == 2 and "base 'no-such-branch' not found" in r.stderr
    r = opp(clone, "check-pr", "--base", "--upload-pack=x", env=base_env(tmp_path))
    assert r.returncode == 2
