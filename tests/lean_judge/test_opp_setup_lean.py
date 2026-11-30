"""`opp setup --lean` reports whether the Bubblewrap sandbox can start (PRD Downloads L753).
The probe binary is chosen through OPP_TEST_BWRAP_PATH, the CLI's test-only hook: a missing path and
/bin/false cannot start a sandbox, /bin/true stands in for a bwrap whose probe exits 0."""
from __future__ import annotations

import os
import shutil
import subprocess

import pytest
from lean_helpers import REPO


def setup_lean(tmp_path, bwrap: str) -> subprocess.CompletedProcess:
    uv = shutil.which("uv")
    if not uv:
        pytest.fail("uv is needed to run opp")
    gh_config = tmp_path / "gh-config-empty"
    gh_config.mkdir(exist_ok=True)
    env = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "LANG", "TMPDIR") or k.startswith("UV_")}
    env |= {"OPP_TEST_BWRAP_PATH": bwrap, "GH_CONFIG_DIR": str(gh_config)}
    return subprocess.run([uv, "run", "--quiet", str(REPO / "tools" / "opp.py"), "setup", "--lean", "--repo",
                           str(REPO)], capture_output=True, text=True, env=env, check=False, timeout=600)


@pytest.mark.req("R-D-120")
@pytest.mark.parametrize("bwrap,expected", [
    ("/nonexistent/bwrap", "sandbox: Bubblewrap was not found at /nonexistent/bwrap"),
    ("/bin/false", "sandbox: Bubblewrap at /bin/false could not start a sandbox (`bwrap --ro-bind / / "
                   "--unshare-all true` exited 1)"),
])
def test_setup_lean_says_the_sandbox_cannot_start_and_is_not_ready(tmp_path, bwrap, expected):
    r = setup_lean(tmp_path, bwrap)
    assert expected in r.stdout, r.stdout + r.stderr
    assert r.returncode == 2 and "setup: not ready" in r.stdout


@pytest.mark.req("R-D-120")
def test_setup_lean_says_the_sandbox_starts(tmp_path):
    r = setup_lean(tmp_path, "/bin/true")
    assert "sandbox: Bubblewrap can start" in r.stdout, r.stdout + r.stderr
    assert "Lean judge: tools/judge_lean.py" in r.stdout and "not installed yet" not in r.stdout
