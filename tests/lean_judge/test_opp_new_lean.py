"""`opp new` on the formal self-test family writes the judge's solution template (header + challenge),
and the file it writes goes through the Lean gate: it still holds the challenge's `sorry`."""
from __future__ import annotations

import os
import shutil
import subprocess

import pytest
from lean_helpers import HEAD, REPO, jl, o


@pytest.mark.req("R-D-122", "R-D-142")
def test_opp_new_writes_the_header_and_the_challenge_theorem(tmp_path):
    git, uv = shutil.which("git"), shutil.which("uv")
    if not (git and uv):
        pytest.fail("git and uv are needed to run opp from a clone")
    dirty = subprocess.run([git, "-C", str(REPO), "status", "--porcelain", "--", "tools", "problems", "contracts"],
                           capture_output=True, text=True, check=True).stdout
    if dirty.strip():
        pytest.fail("this test runs opp on a clone, which holds only committed files; commit first:\n" + dirty)
    clone = tmp_path / "clone"
    subprocess.run([git, "clone", "--quiet", "--no-hardlinks", str(REPO), str(clone)], check=True)
    env = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "LANG", "TMPDIR") or k.startswith("UV_")}
    r = subprocess.run([uv, "run", "--quiet", str(REPO / "tools" / "opp.py"), "new", "selftest-lean/v1", "--repo",
                        str(clone), "--agent", "Claude Code", "--model", "test-model", "--human-role", "guided",
                        "--login", "opp-new-test"], capture_output=True, text=True, env=env, check=False,
                       timeout=600)
    assert r.returncode == 0, r.stdout + r.stderr
    rel = r.stdout.strip().splitlines()[-1]
    assert rel == "problems/selftest-lean/solutions/v1/opp-new-test.lean"
    text = (clone / rel).read_text(encoding="utf-8")
    assert text == jl.solution_template(clone, "selftest-lean", agent="Claude Code", model="test-model",
                                        human_role="guided")
    assert text.endswith((REPO / "problems/selftest-lean/Challenge.lean").read_text(encoding="utf-8"))
    out = jl.run_lean(clone, "selftest-lean/v1", clone / rel, "pr-check", head_sha=HEAD)
    assert (out["outcome"], out["code"]) == ("rejected", "gate") and "`sorry`" in out["reason"]
    assert out["path"] == rel and o.validate(out, "judge-output") == []
