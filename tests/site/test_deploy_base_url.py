"""CONF-02 (DECISIONS D-032): build-deploy builds the index and the site with --base-url from the
repository variable OPP_SITE_URL, passed through `env:` only, and refuses to build when it is unset.
The workflow file is read as data; its guard step runs under bash as the runner runs it."""
from __future__ import annotations

import re
import shlex
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml


def _tool_path() -> str:
    """A minimal PATH that still finds this host's uv: setup-uv installs it outside the usual directories
    on a hosted runner (/opt/hostedtoolcache/uv/<version>/x86_64, W3 run 46440858812)."""
    uv = shutil.which("uv")
    dirs = ([str(Path(uv).parent)] if uv else []) + ["/usr/local/bin", "/usr/bin", "/bin", str(Path.home() / ".local/bin")]
    return ":".join(dict.fromkeys(dirs))

REPO = Path(__file__).resolve().parents[2]
WF = REPO / ".github" / "workflows" / "build-deploy.yml"


def _build_job() -> dict:
    return yaml.safe_load(WF.read_text(encoding="utf-8"))["jobs"]["build"]


def _step(name: str) -> dict:
    (s,) = [s for s in _build_job()["steps"] if s.get("name") == name]
    return s


@pytest.mark.req("R-D-05")
def test_the_site_address_comes_from_the_repository_variable_through_env_only():
    job = _build_job()
    assert job["permissions"] == {"contents": "read"}
    users = [s for s in job["steps"] if "OPP_SITE_URL" in str(s.get("run", ""))]
    assert [s["name"] for s in users] == ["Check the site address", "Build the index and the site"]
    for s in users:
        assert s["env"]["OPP_SITE_URL"] == "${{ vars.OPP_SITE_URL }}"
        assert "${{" not in s["run"], s["name"]                   # never interpolated into run:
    assert job["steps"][0]["name"] == "Check the site address"     # before any checkout or build
    script = _step("Build the index and the site")["run"]
    calls = [shlex.split(line.strip()) for line in script.splitlines()
             if re.match(r"\s*uv run main/tools/build_(site|index)\.py", line)]
    site = [c for c in calls if c[2] == "main/tools/build_site.py"]
    assert len(site) == 1 and site[0][-2:] == ["--base-url", "$OPP_SITE_URL"]
    assert '--base-url "$OPP_SITE_URL"' in script.split("uv run main/tools/build_index.py")[0], \
        "the index gets the same address (its feed links)"
    assert script.count('"$OPP_SITE_URL"') == 2 and "$OPP_SITE_URL " not in script.replace('"$OPP_SITE_URL"', "")


@pytest.mark.req("R-D-05")
@pytest.mark.parametrize("value,rc,out", [
    (None, 1, "::error::build: the repository variable OPP_SITE_URL is not set."),
    ("", 1, "::error::build: the repository variable OPP_SITE_URL is not set."),
    ("https://opp.example.invalid/", 0, "Site address set."),
])
def test_an_unset_site_address_fails_the_build_before_anything_is_deployed(value, rc, out):
    env = {"PATH": "/usr/bin:/bin"}
    if value is not None:
        env["OPP_SITE_URL"] = value
    p = subprocess.run(["bash", "-e", "-c", _step("Check the site address")["run"]], capture_output=True, text=True,
                       env=env, timeout=30)
    assert p.returncode == rc and out in p.stdout, p.stdout + p.stderr
    deploy = yaml.safe_load(WF.read_text(encoding="utf-8"))["jobs"]["deploy"]
    assert deploy["needs"] == "build"                              # deploy never runs after a failed build


def test_the_workflow_passes_w6():
    p = subprocess.run(["uv", "run", "--quiet", str(REPO / "tools/dev/checks/w6.py")], cwd=REPO, capture_output=True,
                       text=True, timeout=600, env={"PATH": _tool_path(),
                                                    "HOME": str(Path.home()), "LANG": "C.UTF-8"})
    assert p.returncode == 0 and " 0 violation(s)" in p.stdout, p.stdout + p.stderr
