"""Shared fixtures for the landing tests.

Two sites are built in-process with tools/build_site.py, the way tests/site builds them:
- `rich`: the Step 0 fixture main plus the synthetic overlay and committed index of
  tests/site (fixture_data.py), with its stand-in AGENTS.md;
- `empty`: the launch shape of tests/site/test_launch_shape.py (no published problem, no result).
Nothing in either is a real problem, value or citation.

Browser measurements come from one run of `uv run tools/dev/shoot.py check`, a PEP 723 script
with Playwright for Python and headless Chromium, started as a subprocess with a minimal
environment. A missing browser or a failed run FAILS every browser test; nothing is skipped.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
for p in (HERE, REPO / "tools", REPO / "tests" / "site", REPO / "tests" / "fixtures" / "step0"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import build_site  # noqa: E402
import fixture_data as fd  # noqa: E402
from sitecheck import BASE_URL, Site  # noqa: E402

from landingcheck import ENV_KEEP, SHOOT  # noqa: E402

EMPTY_BASE_URL = "https://example.invalid/launch/"


@pytest.fixture(scope="session")
def rich(tmp_path_factory):
    """(site, main_dir): the tests/site fixture built with the deployed-address agent line."""
    tmp = tmp_path_factory.mktemp("landing-rich")
    main, _records, _ms, _rs = fd.make_repos(tmp / "repos")
    out = tmp / "site"
    return Site(out, build_site.build(main, fd.DATA, out, base_url=BASE_URL)), main


@pytest.fixture(scope="session")
def empty(tmp_path_factory):
    """(site, index_dir): the launch shape with nothing published and no result."""
    import test_launch_shape as ls  # tests/site/test_launch_shape.py: the launch-shape builders
    tmp = tmp_path_factory.mktemp("landing-empty")
    main, main_sha, records_sha = ls._launch_main(tmp / "repos")
    index = fd.write_index(ls._launch_index(main, main_sha, records_sha, pending=True), tmp / "index")
    out = tmp / "site"
    return Site(out, build_site.build(main, index, out, base_url=EMPTY_BASE_URL)), index


@pytest.fixture(scope="session")
def probe(rich, empty, tmp_path_factory):
    """Every browser measurement, from one real headless-Chromium run of shoot.py check."""
    out = tmp_path_factory.mktemp("landing-probe") / "probe.json"
    env = {k: os.environ[k] for k in ENV_KEEP if k in os.environ}
    cmd = ["uv", "run", "--quiet", str(SHOOT), "check", "--json", str(out),
           "--site", f"rich={rich[0].out}", "--site", f"empty={empty[0].out}"]
    try:
        p = subprocess.run(cmd, cwd=REPO, env=env, capture_output=True, text=True, timeout=1500)
    except subprocess.TimeoutExpired:
        pytest.fail("shoot.py check did not finish within 25 minutes")
    if p.returncode != 0:
        pytest.fail(f"shoot.py check failed (exit {p.returncode}); a real browser is required, see "
                    f"tools/dev/shoot.py for the install command:\n{p.stderr[-2000:]}")
    return json.loads(out.read_text(encoding="utf-8"))
