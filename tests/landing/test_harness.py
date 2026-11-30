"""The measuring harness itself: a missing browser is a failure with the install command, never a
skip and never an empty measurement."""
from __future__ import annotations

import os
import subprocess

from landingcheck import ENV_KEEP, INSTALL_CMD, REPO, SHOOT


def test_shoot_fails_with_the_install_command_when_chromium_is_missing(tmp_path):
    empty = tmp_path / "no-browsers"
    empty.mkdir()
    out = tmp_path / "probe.json"
    env = {k: os.environ[k] for k in ENV_KEEP if k in os.environ}
    env["PLAYWRIGHT_BROWSERS_PATH"] = str(empty)
    p = subprocess.run(["uv", "run", "--quiet", str(SHOOT), "check", "--json", str(out)],
                       cwd=REPO, env=env, capture_output=True, text=True, timeout=600)
    assert p.returncode != 0
    assert "Chromium did not start" in p.stderr
    assert INSTALL_CMD in p.stderr
    assert not out.exists()
