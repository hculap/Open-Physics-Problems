"""`opp submit`: the exact commands to fork, branch, add one file and open the PR.

The tests never run the gh steps or the push (no live PR): they run every local step the command
printed, exactly as printed, in a temporary clone, and check the commit that results. gh is "signed
in" through GH_TOKEN with an empty configuration directory, which `gh auth token` accepts offline.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import shlex
import subprocess

import pytest
from cli_helpers import (
    SELFTEST,
    add_formal_family,
    base_env,
    commit_all,
    git,
    make_clone,
    o,
    opp,
    tool_path,
)

UPSTREAM = "upstream-owner/Open-Physics-Problems"
TITLE = "Add a solution for selftest/n-0002"


@pytest.fixture
def repo(tmp_path):
    clone = make_clone(tmp_path / "clone")
    add_formal_family(clone, "cli-formal", selftest=True)
    commit_all(clone, "test: add a formal fixture family")
    git(clone, "branch", "opp-test-base")
    return clone


def signed_in(tmp_path, **extra):
    return base_env(tmp_path, GH_TOKEN="opp-test-placeholder-not-a-token", **extra)


def submit(repo, tmp_path, *args, env=None):
    return opp(repo, "submit", *args, "--upstream", UPSTREAM, "--base", "opp-test-base",
               env=env or signed_in(tmp_path))


def printed(result) -> list[list[str]]:
    assert result.returncode == 0, result.stderr
    lines = result.stdout.splitlines()
    assert lines[0].startswith("# Run these from ")
    return [shlex.split(line) for line in lines[1:]]


def run_local_steps(repo, steps, tmp_path):
    """Run every printed step except gh and the push, argv exactly as printed."""
    for argv in steps:
        if argv[0] == "gh" or argv[:2] == ["git", "push"]:
            continue
        exe = {"git": tool_path("git"), "uv": tool_path("uv")}.get(argv[0], argv[0])
        r = subprocess.run([exe, *argv[1:]], cwd=repo, env=base_env(tmp_path), capture_output=True, text=True,
                           timeout=900, check=False)
        assert r.returncode == 0, (argv, r.stdout, r.stderr)


@pytest.mark.req("R-D-130", "R-D-136")
def test_submit_needs_gh_signed_in_and_says_so(repo, tmp_path):
    sol = SELFTEST / "starter" / "n-0002.json"
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name in ("git", "uv"):
        (bin_dir / name).symlink_to(tool_path(name))
    r = submit(repo, tmp_path, str(sol), "--login", "tester", env=signed_in(tmp_path, PATH=str(bin_dir)))
    assert r.returncode == 2
    assert "opp submit needs the GitHub CLI (gh), signed in; it is not installed" in r.stderr
    r = submit(repo, tmp_path, str(sol), "--login", "tester", env=base_env(tmp_path))     # gh, no sign-in
    assert r.returncode == 2
    assert "opp submit needs a signed-in gh; gh is not signed in to github.com: run `gh auth login`" in r.stderr
    assert r.stdout == ""


@pytest.mark.req("R-D-126", "R-D-127", "R-D-128", "R-D-129")
def test_submit_prints_the_exact_commands_and_they_commit_exactly_one_file(repo, tmp_path):
    r = opp(repo, "new", "selftest/n-0002", "--agent", "a", "--model", "m", "--human-role", "none",
            "--login", "solver", env=base_env(tmp_path))
    src = repo / r.stdout.strip()
    # an edit after `opp new` makes the name stale; submit names the file from its final bytes
    src.write_text(src.read_text().replace('"method": ""', '"method": "hand-tuned"'))
    data = src.read_bytes()
    h7 = hashlib.sha256(data).hexdigest()[:7]
    today = dt.datetime.now(dt.UTC).date().isoformat()
    dest = f"problems/selftest/solutions/n-0002/solver/{today}-{h7}.json"
    branch = f"opp/selftest-n-0002-{h7}"
    steps = printed(submit(repo, tmp_path, str(src), "--login", "solver"))
    stage = f".opp/submit/{hashlib.sha256(data).hexdigest()[:16]}.json"
    body = f".opp/submit/pr-body-{hashlib.sha256(data).hexdigest()[:16]}.md"
    assert steps == [
        ["gh", "repo", "fork", UPSTREAM, "--clone=false", "--remote=false"],
        ["mkdir", "-p", ".opp/submit"],
        ["cp", "--", src.relative_to(repo).as_posix(), stage],
        ["git", "switch", "--create", branch, "opp-test-base"],
        ["mkdir", "-p", dest.rsplit("/", 1)[0]],
        ["cp", "--", stage, dest],
        ["git", "add", "--", dest],
        ["git", "commit", "--only", "--message", TITLE, "--", dest],
        # this test runs the checkout's opp.py with --repo <clone>, so the step names the clone
        ["uv", "run", str(opp_script()), "check-pr", "--committed", "--base", "opp-test-base", "--login", "solver",
         "--repo", str(repo)],
        ["git", "push", "https://github.com/solver/Open-Physics-Problems.git", f"HEAD:refs/heads/{branch}"],
        ["gh", "pr", "create", "--repo", UPSTREAM, "--base", "main", "--head", f"solver:{branch}", "--title", TITLE,
         "--body-file", body],
    ]
    assert o.parse_solution_path(dest, o.load_path_policy(repo)) and o.solution_name_ok(dest, data)
    body_text = (repo / body).read_text()
    assert f"- file: `{dest}`" in body_text and f"- sha256: `{hashlib.sha256(data).hexdigest()}`" in body_text
    # an unrelated staged change must not ride along
    (repo / "README.extra").write_text("not part of the PR\n")
    git(repo, "add", "README.extra")
    run_local_steps(repo, steps, tmp_path)
    assert git(repo, "rev-parse", "--abbrev-ref", "HEAD").strip() == branch
    assert git(repo, "diff", "--name-status", "opp-test-base", "HEAD") == f"A\t{dest}\n"
    assert git(repo, "log", "--format=%s", "opp-test-base..HEAD") == TITLE + "\n"
    assert (repo / dest).read_bytes() == data


def opp_script():
    from cli_helpers import TOOLS
    return TOOLS / "opp.py"


def test_the_title_never_carries_file_content_and_every_line_is_shell_safe(repo, tmp_path):
    doc = json.loads((SELFTEST / "starter" / "n-0002.json").read_text())
    doc["meta"].update(agent="$(touch pwned); `id`", model="'; rm -rf ~ #", method="\"quoted\" & ok")
    src = tmp_path / "hostile meta.json"
    src.write_text(json.dumps(doc))
    r = submit(repo, tmp_path, str(src), "--login", "solver")
    steps = printed(r)
    for argv, line in zip(steps, r.stdout.splitlines()[1:]):
        assert shlex.join(argv) == line
    titles = {argv[argv.index("--title") + 1] for argv in steps if "--title" in argv}
    titles |= {argv[argv.index("--message") + 1] for argv in steps if "--message" in argv}
    assert titles == {TITLE}
    assert "pwned" not in r.stdout and "rm -rf" not in r.stdout


def test_same_repository_submission_needs_no_fork(repo, tmp_path):
    steps = printed(submit(repo, tmp_path, str(SELFTEST / "starter" / "n-0002.json"), "--login", "upstream-owner"))
    assert steps[0][:3] != ["gh", "repo", "fork"]
    create = steps[-1]
    assert create[create.index("--head") + 1].startswith("opp/selftest-n-0002-")
    assert steps[-2][2] == f"https://github.com/{UPSTREAM}.git"


@pytest.mark.req("R-D-127", "R-D-88")
def test_a_lean_file_goes_to_the_statement_version_path(repo, tmp_path):
    r = opp(repo, "new", "cli-formal/v1", "--agent", "a", "--model", "m", "--human-role", "none",
            "--login", "draftname", env=base_env(tmp_path))
    work = tmp_path / "Solution.lean"
    work.write_bytes((repo / r.stdout.strip()).read_bytes())
    steps = printed(submit(repo, tmp_path, str(work), "--login", "prover"))
    assert ["git", "add", "--", "problems/cli-formal/solutions/v1/prover.lean"] in steps
    create = steps[-1]
    assert create[create.index("--title") + 1] == "Add a solution for cli-formal/v1"


@pytest.mark.parametrize("make,words", [
    (lambda p: p.write_text(json.dumps(dict(json.loads((SELFTEST / "starter/n-0002.json").read_text()),
                                            problem="selftest/n-0003"))),
     "names problem selftest/n-0003, not selftest/n-0002"),
    (lambda p: p.write_text("{}"), "does not match the solution schema"),
], ids=["other-problem", "not-a-solution"])
def test_submit_refuses_a_file_that_is_not_a_solution_for_the_id(repo, tmp_path, make, words):
    src = tmp_path / "s.json"
    make(src)
    r = submit(repo, tmp_path, "selftest/n-0002", str(src), "--login", "solver")
    assert r.returncode == 2 and words in r.stderr, r.stderr


def test_submit_includes_the_matching_local_receipt_in_the_body(repo, tmp_path):
    src = SELFTEST / "starter" / "n-0003.json"
    r = opp(repo, "verify", str(src), env=base_env(tmp_path))
    assert r.returncode == 0, r.stderr
    steps = printed(submit(repo, tmp_path, str(src), "--login", "solver"))
    body = repo / steps[-1][steps[-1].index("--body-file") + 1]
    text = body.read_text()
    assert "Local receipt from `opp verify` (diagnostic only, never authoritative" in text
    local = json.loads(r.stdout)
    pasted = json.loads(text.split("```json\n", 1)[1].split("\n```", 1)[0])
    assert pasted == dict(local, host={"run_id": local["host"]["run_id"]})
    assert o.validate(pasted, "receipt") == []
    # nothing about the solver's machine goes into the public PR body
    assert str(SELFTEST) not in text and local["host"]["machine"] not in text and "opp_python" not in text


def test_run_stops_at_the_first_failing_step_and_commits_nothing(repo, tmp_path):
    """--run executes the same steps; here `git switch --create` fails because the branch exists, so
    nothing is committed and nothing reaches the network (no fork step for a same-repository login;
    no global git configuration or credential prompt)."""
    src = SELFTEST / "starter" / "n-0002.json"
    branch = f"opp/selftest-n-0002-{hashlib.sha256(src.read_bytes()).hexdigest()[:7]}"
    git(repo, "branch", branch, "opp-test-base")
    head = git(repo, "rev-parse", "HEAD").strip()
    env = signed_in(tmp_path, GIT_CONFIG_GLOBAL="/dev/null", GIT_TERMINAL_PROMPT="0")
    r = opp(repo, "submit", str(src), "--login", "upstream-owner", "--upstream", UPSTREAM, "--base", "opp-test-base",
            "--run", env=env)
    assert r.returncode == 2, r.stdout + r.stderr
    assert f"+ git switch --create {branch} opp-test-base" in r.stdout
    assert "failed with exit status 128; stopped there" in r.stderr
    assert "+ git push" not in r.stdout and "+ gh" not in r.stdout
    assert git(repo, "rev-parse", "HEAD").strip() == head
    assert git(repo, "rev-parse", "--abbrev-ref", "HEAD").strip() != branch
