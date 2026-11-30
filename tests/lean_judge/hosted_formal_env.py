"""The formal-env route's judge fixtures (E2E-03; PRD L592, RULES 6): run on the hosted runner by the
`formal-env-checks` job of check-pr.yml, after `tools/ci.py formal-env-checks --install-env` staged
the PR head's validated environment files over the trusted checkout's formal/ and the prefetch built
that environment and every formal challenge in it. lean-judge.yml also runs it in fixture mode, where
the environment is the checked-out commit's own.

    uv run pytest tests/lean_judge/hosted_formal_env.py

The file name does not match `test_*.py`, so the default test run never collects it. Unlike
hosted_w7.py it assumes nothing about the environment it runs in (no Lean version, no checkout
layout): the judge code, the challenge and the fixtures are the trusted checkout's, and the outcomes
must be the ones W7 pins (hosted_w7.EXPECTED). Logs go to pytest's temporary directory; the job
uploads nothing, so a failure prints the comparator's tail.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import lean_helpers as h
import pytest
from hosted_w7 import EXPECTED
from lean_helpers import PROBLEM, REPO, jl, o


def _need(cond: bool, what: str) -> None:
    if not cond:
        pytest.fail(f"hosted formal-env prerequisite missing: {what}", pytrace=False)


@pytest.fixture(scope="module")
def env() -> dict:
    lake, bwrap = os.environ.get("OPP_LAKE"), os.environ.get("OPP_BWRAP")
    _need(bool(lake) and os.access(lake, os.X_OK), "OPP_LAKE (the toolchain the staged lean-toolchain names)")
    _need(bool(bwrap) and os.access(bwrap, os.X_OK), "OPP_BWRAP (bubblewrap 0.12.0)")
    _need(jl.packages_dir(REPO).is_dir(), f"the prefetched packages at {jl.packages_dir(REPO)}")
    return {"lake": Path(lake), "bwrap": Path(bwrap), "packages": jl.packages_dir(REPO).resolve()}


def _tail(log_dir: Path) -> str:
    out = []
    for name in ("comparator.stdout", "comparator.stderr"):
        p = log_dir / name
        if p.is_file():
            out.append(f"--- {name} (last 3000 characters)\n" + p.read_text(encoding="utf-8", errors="replace")[-3000:])
    return "\n".join(out)


@pytest.mark.req("R-C-64")
def test_the_staged_environment_is_the_one_in_place(env):
    """The toolchain and the packages on disk are the ones formal/ names now (the staged files)."""
    version = jl.toolchain_version(REPO)
    assert jl.check_lake(REPO, str(env["lake"])) == version
    jl.check_packages(REPO, env["packages"])
    r = subprocess.run([str(env["lake"]), "help", "comparator"], capture_output=True, text=True, check=False,
                       cwd=REPO / "formal")
    assert r.returncode == 0 and "--paranoid" in r.stdout, r.stdout[-2000:] + r.stderr[-2000:]
    assert jl.sandbox_starts(str(env["bwrap"]))
    print(f"environment: Lean {version}, env_id {o.env_id(o.formal_env(REPO))}")


@pytest.mark.req("R-C-65")
@pytest.mark.parametrize("name", list(EXPECTED))
def test_run_lean_on_the_fixtures_in_the_new_environment(env, name, tmp_path):
    """The valid proof is accepted and the known bad ones are rejected, each for the reason W7 pins."""
    head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True,
                          check=True).stdout.strip()
    log_dir = tmp_path / "logs"
    out = jl.run_lean(REPO, PROBLEM, h.FIXTURES / name / "Solution.lean", "pr-check", head_sha=head, log_dir=log_dir)
    assert o.validate(out, "judge-output") == []
    assert (out["outcome"], out["code"], out["reason"]) == EXPECTED[name], f"{out}\n{_tail(log_dir)}"
    assert out["spec_id"] == o.spec_id(REPO, PROBLEM)      # the spec of the staged environment
    if out["code"] in ("gate", "header"):
        assert out["summary"] is None
        return
    assert out["summary"]["sandbox"] == "sandboxed" and out["summary"]["lean"] == jl.toolchain_version(REPO)
    stdout = (log_dir / "comparator.stdout").read_text(encoding="utf-8")
    assert "Built Mathlib." not in stdout, "no Mathlib module may be compiled per submission"
    if name == "valid":
        assert "Your solution is okay!" in stdout, _tail(log_dir)


@pytest.mark.req("R-C-65")
@pytest.mark.parametrize("name,line", [
    ("forbidden-axiom", "error: Illegal axiom detected: 'OpenPhysicsProblems.Warmup.hoLengthSqAxiom'"),
    ("incomplete-proof", "error: Illegal axiom detected: 'sorryAx'"),
])
def test_the_comparator_of_the_new_environment_rejects_what_the_gate_stops(env, name, line, tmp_path):
    """Past the gate, the comparator built in the new environment rejects both files itself."""
    log_dir = tmp_path / "logs"
    r = jl.comparator_stage(REPO, PROBLEM, h.fixture_bytes(name), log_dir=log_dir)
    assert (r["outcome"], r["code"], r["reason"]) == ("rejected", "comparator", line), f"{r}\n{_tail(log_dir)}"
