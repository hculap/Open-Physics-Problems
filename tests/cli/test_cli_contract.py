"""The shape of tools/opp.py: its subcommands, one file run through uv, the tools each command needs,
and formal problem ids on every command."""
from __future__ import annotations

import ast
import json
import re
import sys

import pytest
from cli_helpers import (
    TOOLS,
    add_formal_family,
    base_env,
    commit_all,
    git,
    make_clone,
    o,
    opp,
    receipt_of,
    tool_path,
)

COMMANDS = ("list", "show", "get", "setup", "new", "verify", "submit", "check-pr")


@pytest.mark.req("R-B-77")
def test_opp_provides_the_eight_subcommands(tmp_path):
    clone = make_clone(tmp_path / "clone")
    r = opp(clone, "--help", env=base_env(tmp_path))
    assert r.returncode == 0, r.stderr
    listed = re.findall(r"^    (\S+)\s{2,}", r.stdout, re.MULTILINE)
    assert tuple(listed) == COMMANDS
    for cmd in COMMANDS:
        r = opp(clone, cmd, "--help", env=base_env(tmp_path))
        assert r.returncode == 0 and r.stdout.startswith(f"usage: opp {cmd}"), (cmd, r.stderr)


@pytest.mark.req("R-D-104")
def test_opp_is_one_file_with_pinned_inline_metadata_run_through_uv(tmp_path):
    text = (TOOLS / "opp.py").read_text(encoding="utf-8")
    meta = o.parse_pep723(text)
    assert meta["requires-python"] == ">=3.12"
    assert meta["dependencies"] and all(re.fullmatch(r"[a-z0-9-]+==[0-9.]+", d) for d in meta["dependencies"])
    # Everything it imports is the standard library or the frozen contract module next to it; the judges
    # are loaded on demand from the same folder.
    tree = ast.parse(text)
    modules = {n.names[0].name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import)}
    modules |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    assert modules - set(sys.stdlib_module_names) == {"oppcore"}
    assert "judge_numeric" in text and "judge_lean" in text
    clone = make_clone(tmp_path / "clone")
    r = opp(clone, "--help", own=True, env=base_env(tmp_path))
    assert r.returncode == 0 and "usage: opp" in r.stdout


@pytest.mark.req("R-D-136", "R-D-135")
def test_only_submit_needs_gh(tmp_path):
    """With git and uv as the only tools on PATH, every command but submit works."""
    clone = make_clone(tmp_path / "clone")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name in ("git", "uv"):
        (bin_dir / name).symlink_to(tool_path(name))
    env = base_env(tmp_path, PATH=str(bin_dir))
    base = git(clone, "rev-parse", "HEAD").strip()
    assert opp(clone, "list", env=env).returncode == 0
    assert opp(clone, "show", "selftest/n-0002", env=env).returncode == 0
    assert opp(clone, "get", "selftest", "--dir", str(tmp_path / "got"), env=env).returncode == 0
    r = opp(clone, "setup", env=env)
    assert r.returncode == 0 and "absent   gh (only `opp submit` needs it): not installed" in r.stdout, r.stdout
    r = opp(clone, "new", "selftest/n-0002", "--agent", "a", "--model", "m", "--human-role", "none",
            "--login", "no-gh", env=env)
    assert r.returncode == 0, r.stderr
    rel = r.stdout.strip()
    r = opp(clone, "verify", rel, env=env)
    assert r.returncode == 0 and receipt_of(r)["outcome"] == "accepted", r.stderr
    r = opp(clone, "check-pr", "--base", base, env=env)
    assert r.returncode == 0 and "gate: pass" in r.stdout, r.stdout + r.stderr
    r = opp(clone, "submit", rel, "--login", "no-gh", "--upstream", "o/r", "--base", base, env=env)
    assert r.returncode == 2 and "opp submit needs the GitHub CLI (gh)" in r.stderr


@pytest.mark.req("R-D-88")
def test_every_command_accepts_a_formal_problem_id(tmp_path):
    clone = make_clone(tmp_path / "clone")
    add_formal_family(clone, "cli-formal", selftest=True)
    add_formal_family(clone, "cli-formal-draft", selftest=False, state="draft")
    commit_all(clone, "test: add formal fixture families")
    base = git(clone, "rev-parse", "HEAD").strip()
    env = base_env(tmp_path)
    r = opp(clone, "list", "--track", "formal", "--drafts", "--json", env=env)
    # the real repository carries draft formal families too (formal shortlist), so look at the fixtures only
    ids = [p["id"] for p in json.loads(r.stdout)["problems"]]
    assert [i for i in ids if i.startswith("cli-formal")] == ["cli-formal-draft/v1"], ids
    assert all(p["track"] == "formal" for p in json.loads(r.stdout)["problems"])
    for pid in ("cli-formal/v1", "cli-formal@1", "cli-formal"):
        r = opp(clone, "show", pid, "--json", env=env)
        assert r.returncode == 0, r.stderr
        (info,) = json.loads(r.stdout)["instances"]
        assert info["id"] == "cli-formal/v1" and info["spec_id"] == o.spec_id(clone, "cli-formal/v1")
    assert opp(clone, "get", "cli-formal@1", "--dir", str(tmp_path / "got"), env=env).returncode == 0
    r = opp(clone, "new", "cli-formal@1", "--agent", "a", "--model", "m", "--human-role", "none",
            "--login", "prover", env=env)
    assert r.returncode == 0 and r.stdout.strip() == "problems/cli-formal/solutions/v1/prover.lean", r.stderr
    r = opp(clone, "verify", "cli-formal/v1", r.stdout.strip(), env=env)
    assert receipt_of(r)["problem"] == "cli-formal/v1"
    r = opp(clone, "check-pr", "--base", base, env=env)
    assert r.returncode == 0 and "route: solution-formal" in r.stdout, r.stdout
    r = opp(clone, "submit", "cli-formal/v1", "problems/cli-formal/solutions/v1/prover.lean", "--login", "prover",
            "--upstream", "o/r", "--base", base, env=base_env(tmp_path, GH_TOKEN="opp-test-placeholder"))
    assert r.returncode == 0 and "git add -- problems/cli-formal/solutions/v1/prover.lean" in r.stdout, r.stderr
