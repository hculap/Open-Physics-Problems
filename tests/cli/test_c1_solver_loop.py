"""C1: the solver loop works from nothing (docs/BUILD_BRIEF.md section 6).

In an empty directory: clone, then `opp list`, `show`, `get`, `setup`, `new`, `verify` with the exit
codes 0, 1, 2 and 3 each shown on self-test fixtures, then `check-pr`. Every command is the clone's
own `tools/opp.py`, run through `uv run`, and every judge run is the real numeric judge running the
real self-test verifier in its pinned environment.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from cli_helpers import (
    SELFTEST,
    base_env,
    git,
    make_clone,
    o,
    opp,
    receipt_of,
    tc,
    tool_path,
)

# A verifier that exits non-zero: the judge must report `error` (RULES 1.1), as in tests/judge.
CRASHING_VERIFIER = ('# /// script\n# requires-python = ">=3.12"\n# dependencies = []\n# [tool.uv]\n'
                     '# exclude-newer = "2026-11-01T00:00:00Z"\n# ///\nimport sys\nsys.exit(1)\n')


def remove_script_environment(script: Path, env: dict) -> None:
    """Remove the uv script environment a direct `uv run --script` made for this copy, as the judge
    does after each run, so the test leaves nothing in the shared uv cache."""
    r = subprocess.run([tool_path("uv"), "python", "find", "--script", str(script)], capture_output=True, text=True,
                       env=env, timeout=120, check=False)
    lines = r.stdout.strip().splitlines()
    if r.returncode == 0 and len(lines) == 1:
        env_dir = Path(lines[0]).parent.parent
        if env_dir.parent.name == "environments-v2" and env_dir.name.startswith("verifier-"):
            shutil.rmtree(env_dir, ignore_errors=True)


@pytest.mark.C1
@pytest.mark.req("R-E-70", "R-A-20", "R-A-32", "R-A-40", "R-A-51", "R-A-105", "R-B-202", "R-B-203", "R-B-204",
                 "R-B-205", "R-B-206", "R-D-87", "R-D-105", "R-D-112", "R-D-121", "R-D-123", "R-D-132", "R-D-135",
                 "R-E-92", "R-E-93")
def test_solver_loop_from_an_empty_directory(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    assert list(empty.iterdir()) == []
    clone = make_clone(empty / "Open-Physics-Problems")
    env = base_env(tmp_path)
    base = git(clone, "rev-parse", "HEAD").strip()

    # list: the grouped list; the self-test family never appears, drafts are hidden
    r = opp(clone, "list", own=True, env=env)
    assert r.returncode == 0, r.stderr
    assert "selftest" not in r.stdout and "Drafts are hidden" in r.stdout

    # show: statement, parameters, spec id, file paths
    r = opp(clone, "show", "selftest/n-0002", own=True, env=env)
    assert r.returncode == 0, r.stderr
    assert f"spec_id: {o.spec_id(clone, 'selftest/n-0002')}" in r.stdout
    assert 'parameters: {"n": 2}' in r.stdout
    assert "# Pipeline self-test (Thomson verifier)" in r.stdout
    assert "verifier: problems/selftest/verifier.py" in r.stdout

    # get: a copy of the statement, schema, starter and verifier that runs on its own
    work = empty / "work"
    r = opp(clone, "get", "selftest", "--dir", str(work), own=True, env=env, cwd=empty)
    assert r.returncode == 0, r.stderr
    got = work / "selftest"
    for rel in ("statement.md", "problem.yaml", "schema.json", "verifier.py", "starter/n-0002.json",
                "baselines/n-0002.yaml"):
        assert (got / rel).read_bytes() == (SELFTEST / rel).read_bytes(), rel
    request = json.dumps({"params": {"n": 2},
                          "payload": json.loads((got / "starter" / "n-0002.json").read_text())["payload"]})
    script = got / "verifier.py"
    try:
        v = subprocess.run([tool_path("uv"), "run", "--quiet", "--script", str(script)], input=request,
                           capture_output=True, text=True, cwd=work, timeout=600, env=env, check=False)
        assert v.returncode == 0 and json.loads(v.stdout)["outcome"] == "accepted", v.stderr
    finally:
        remove_script_environment(script, env)

    # setup: git and uv are all the numeric loop needs
    r = opp(clone, "setup", own=True, env=env)
    assert r.returncode == 0 and "setup: ready" in r.stdout, r.stdout + r.stderr

    # new: a solution file at its contract path, from the starter
    r = opp(clone, "new", "selftest/n-0002", "--agent", "Claude Code", "--model", "test-model", "--human-role",
            "none", "--login", "opp-tester", own=True, env=env)
    assert r.returncode == 0, r.stderr
    rel = r.stdout.strip()
    policy = o.load_path_policy(clone)
    parsed = o.parse_solution_path(rel, policy)
    assert parsed and parsed["track"] == "numeric" and parsed["login"] == "opp-tester", rel
    solution = clone / rel
    assert o.solution_name_ok(rel, solution.read_bytes())

    # verify: exit 0 (accepted)
    r = opp(clone, "verify", rel, own=True, env=env)
    assert r.returncode == 0, r.stderr
    receipt = receipt_of(r)
    assert receipt["outcome"] == "accepted" and receipt["problem"] == "selftest/n-0002"

    # verify: exit 1 (rejected, wrong count)
    wrong = tc.write_solution(tmp_path / "wrong-count.json", "selftest/n-0003", [["1", "0", "0"], ["0", "1", "0"]])
    r = opp(clone, "verify", "selftest/n-0003", str(wrong), own=True, env=env)
    assert r.returncode == 1, r.stderr
    receipt = receipt_of(r)
    assert (receipt["outcome"], receipt["code"]) == ("rejected", "wrong-count")

    # verify: exit 3 (inconclusive: the precision ladder runs out on the F2 close pair)
    close = tc.write_solution(tmp_path / "close-pair.json", "selftest/n-0003", tc.close_pair(tc.F2_K))
    r = opp(clone, "verify", "selftest/n-0003", str(close), own=True, env=env)
    assert r.returncode == 3, r.stderr
    receipt = receipt_of(r)
    assert (receipt["outcome"], receipt["code"]) == ("inconclusive", "precision")

    # verify: exit 2 (error: the self-test verifier crashes, so the judge reports `error`)
    verifier = clone / "problems" / "selftest" / "verifier.py"
    verifier.write_text(CRASHING_VERIFIER, encoding="utf-8")
    try:
        r = opp(clone, "verify", rel, own=True, env=env)
        assert r.returncode == 2, r.stderr
        receipt = receipt_of(r)
        assert (receipt["outcome"], receipt["code"]) == ("error", "verifier")
        assert "exited with status 1" in receipt["reason"]
    finally:
        git(clone, "checkout", "--", "problems/selftest/verifier.py")
    assert verifier.read_bytes() == (SELFTEST / "verifier.py").read_bytes()

    # check-pr: the one new file takes the numeric solution route and passes the local gate
    r = opp(clone, "check-pr", "--base", base, "--login", "opp-tester", own=True, env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "route: solution-numeric" in r.stdout and "gate: pass" in r.stdout
    assert f"A {rel}" in r.stdout


@pytest.mark.C1
@pytest.mark.req("R-D-132")
def test_check_pr_exit_code_reports_a_failing_gate(tmp_path):
    clone = make_clone(tmp_path / "clone")
    env = base_env(tmp_path)
    base = git(clone, "rev-parse", "HEAD").strip()
    r = opp(clone, "new", "selftest/n-0004", "--agent", "a", "--model", "m", "--human-role", "none",
            "--login", "opp-tester", own=True, env=env)
    assert r.returncode == 0, r.stderr
    (clone / "README-extra.md").write_text("another change\n", encoding="utf-8")
    r = opp(clone, "check-pr", "--base", base, own=True, env=env)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "route: mixed-solution" in r.stdout and "gate: fail" in r.stdout
    assert o.load_path_policy(clone)["messages"]["mixed-solution"] in r.stdout
