"""C2: Lean never runs unsandboxed by accident (docs/BUILD_BRIEF.md section 6).

What these tests show on this checkout:
- where Bubblewrap cannot start, `opp verify` refuses a Lean file with a message naming what is
  missing, runs nothing and exits 2 (the probe is pointed at a missing or failing binary through
  OPP_TEST_BWRAP_PATH, an environment variable only tests use);
- `--unsandboxed` is an explicit flag: it prints the agent-protocol warning, and the receipt says
  `sandbox: unsandboxed`;
- while tools/judge_lean.py is not installed, `opp verify` exits 2 with "this judge is not
  installed yet" and never fakes an outcome.
Accepted and rejected Lean outcomes need the real Lean judge (slice lean) and are not shown here.
"""
from __future__ import annotations

import pytest
from cli_helpers import (
    TOOLS,
    add_formal_family,
    base_env,
    commit_all,
    make_clone,
    opp,
    receipt_of,
)

FAMILY = "cli-formal"


@pytest.fixture(scope="module")
def formal_clone(tmp_path_factory):
    root = tmp_path_factory.mktemp("c2")
    clone = make_clone(root / "clone")
    add_formal_family(clone, FAMILY, selftest=True)
    commit_all(clone, "test: add a formal fixture family")
    return clone


def _new_lean(clone, env, login):
    r = opp(clone, "new", f"{FAMILY}/v1", "--agent", "Claude Code", "--model", "test-model", "--human-role",
            "none", "--login", login, env=env)
    assert r.returncode == 0, r.stderr
    rel = r.stdout.strip()
    assert rel == f"problems/{FAMILY}/solutions/v1/{login}.lean"
    return rel


def _judge_lean_installed() -> bool:
    return (TOOLS / "judge_lean.py").is_file()


@pytest.mark.C2
@pytest.mark.req("R-A-175", "R-E-153", "R-A-53")
@pytest.mark.parametrize("login,bwrap,words", [
    ("refuse-missing", "/nonexistent/opp-test/bwrap", "Bubblewrap was not found at /nonexistent/opp-test/bwrap"),
    ("refuse-failing", "/bin/false", "Bubblewrap at /bin/false could not start a sandbox"),
], ids=["missing-binary", "cannot-start"])
def test_lean_verify_refuses_where_the_sandbox_cannot_start(formal_clone, tmp_path, login, bwrap, words):
    env = base_env(tmp_path, OPP_TEST_BWRAP_PATH=bwrap)
    rel = _new_lean(formal_clone, env, login)
    r = opp(formal_clone, "verify", rel, env=env)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "opp verify: refusing to judge this Lean file: " + words in r.stderr
    assert "Lean files are judged only inside the sandbox, and nothing was run" in r.stderr
    assert "WARNING: --unsandboxed" not in r.stderr
    receipt = receipt_of(r)
    assert (receipt["outcome"], receipt["code"], receipt["sandbox"]) == ("error", "sandbox", "sandboxed")
    assert words in receipt["reason"]
    assert "UNSANDBOXED" not in receipt["notice"]


@pytest.mark.C2
@pytest.mark.req("R-A-176", "R-E-154", "R-A-53", "R-B-207", "R-D-124")
def test_unsandboxed_is_explicit_warned_and_labeled(formal_clone, tmp_path):
    # Even with a sandbox that cannot start, --unsandboxed is the solver's explicit choice: no probe.
    env = base_env(tmp_path, OPP_TEST_BWRAP_PATH="/nonexistent/opp-test/bwrap")
    rel = _new_lean(formal_clone, env, "unsandboxed-author")
    r = opp(formal_clone, "verify", rel, "--unsandboxed", env=env)
    assert ("WARNING: --unsandboxed runs this Lean file with your own permissions, outside the sandbox. A Lean "
            "file is a program that runs while it is checked. The agent protocol (AGENTS.md, Safety) forbids "
            "this for any file the agent did not write itself.") in r.stderr
    assert "refusing" not in r.stderr
    receipt = receipt_of(r)
    assert receipt["sandbox"] == "unsandboxed"
    assert receipt["notice"].endswith("UNSANDBOXED: the solver asked for --unsandboxed; in this mode the Lean judge "
                                      "runs the file with the solver's own permissions, outside the sandbox.")
    assert receipt["problem"] == f"{FAMILY}/v1" and receipt["host"]["runner"] == "opp-judge-lean/1"
    if not _judge_lean_installed():
        assert r.returncode == 2
        assert "this judge is not installed yet: tools/judge_lean.py (the Lean judge) is missing" in r.stderr
        assert (receipt["outcome"], receipt["code"]) == ("error", "environment")


@pytest.mark.C2
@pytest.mark.host_sandbox
@pytest.mark.req("R-E-84")
def test_sandboxed_lean_verify_passes_the_probe_and_hands_over_to_the_lean_judge(formal_clone, tmp_path):
    env = base_env(tmp_path)       # the real Bubblewrap on PATH
    rel = _new_lean(formal_clone, env, "sandboxed-author")
    r = opp(formal_clone, "verify", rel, env=env)
    assert "refusing" not in r.stderr, "Bubblewrap must be able to start on this Linux machine: " + r.stderr
    receipt = receipt_of(r)
    assert receipt["sandbox"] == "sandboxed" and receipt["host"]["runner"] == "opp-judge-lean/1"
    if _judge_lean_installed():
        assert "not installed yet" not in r.stderr
    else:
        # The judge is missing: exit 2 with the message, and no outcome is made up.
        assert r.returncode == 2, r.stdout + r.stderr
        assert "opp verify: this judge is not installed yet: tools/judge_lean.py (the Lean judge) is missing; " \
               "nothing was judged" in r.stderr
        assert (receipt["outcome"], receipt["code"]) == ("error", "environment")
        assert receipt["score"] is None


@pytest.mark.C2
def test_unsandboxed_is_refused_for_numeric_files(tmp_path):
    clone = make_clone(tmp_path / "clone")
    r = opp(clone, "verify", "problems/selftest/starter/n-0002.json", "--unsandboxed", env=base_env(tmp_path))
    assert r.returncode == 2 and "--unsandboxed applies only to Lean files" in r.stderr
