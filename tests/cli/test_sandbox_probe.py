"""The sandbox probe of `opp setup --lean` and `opp verify` (cli-followup item 3; R-D-151): it checks
the Bubblewrap the Lean judge will start, chosen as tools/judge_lean.py chooses it (OPP_BWRAP, else
`bwrap` on PATH, with no fallback when OPP_BWRAP is set), and runs it under `env -i`, as Lake starts
the sandbox. The `bwrap` binaries here are two-line shell scripts: they stand in for the binary only
to show which one is run and in which environment. And off Linux, the refusal names the other
routes only as planned and not confirmed (AGENTS.md wording)."""
from __future__ import annotations

from pathlib import Path

import pytest
from cli_helpers import base_env, make_clone, opp, tool_path

import opp as cli

MARKER = "OPP_PROBE_MARKER"


@pytest.fixture(scope="module")
def clone(tmp_path_factory):
    return make_clone(tmp_path_factory.mktemp("probe") / "clone")


def script(path: Path, body: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\n" + body + "\n", encoding="ascii")
    path.chmod(0o755)
    return path


def setup_lean(clone: Path, tmp_path: Path, path_bwrap: Path | None, **extra: str):
    """`opp setup --lean` with git, uv and (if given) a `bwrap` on PATH."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    for name in ("git", "uv"):
        (bin_dir / name).symlink_to(tool_path(name))
    if path_bwrap is not None:
        (bin_dir / "bwrap").symlink_to(path_bwrap)
    return opp(clone, "setup", "--lean", env=base_env(tmp_path, PATH=str(bin_dir), **extra))


@pytest.mark.req("R-D-151")
def test_opp_bwrap_is_honoured_with_no_fallback_to_path(clone, tmp_path):
    starts = script(tmp_path / "ok" / "bwrap", "exit 0")
    r = setup_lean(clone, tmp_path, starts, OPP_BWRAP="/nonexistent/opp-test/bwrap")
    assert "MISSING  sandbox: Bubblewrap was not found at /nonexistent/opp-test/bwrap" in r.stdout, r.stdout
    assert "check-env: sandbox: bwrap not found cannot start" in r.stdout      # the judge: no fallback either
    assert f"{starts} starts" not in r.stdout and "Bubblewrap can start" not in r.stdout
    assert r.returncode == 2


@pytest.mark.req("R-D-151")
def test_the_probe_runs_opp_bwrap_under_env_i(clone, tmp_path):
    """The script starts only where MARKER is absent, and MARKER is set in opp's own environment: the
    probe passes only because it runs under `env -i`. The mirror script, which needs MARKER, fails."""
    clean = script(tmp_path / "clean" / "bwrap", f'[ -z "${MARKER}" ] || exit 7\nexit 0')
    r = setup_lean(clone, tmp_path / "a", None, OPP_BWRAP=str(clean), **{MARKER: "set"})
    assert "ok       sandbox: Bubblewrap can start" in r.stdout, r.stdout
    assert f"check-env: sandbox: {clean} starts" in r.stdout
    inherited = script(tmp_path / "inherited" / "bwrap", f'[ -n "${MARKER}" ] || exit 7\nexit 0')
    r = setup_lean(clone, tmp_path / "b", None, OPP_BWRAP=str(inherited), **{MARKER: "set"})
    assert (f"MISSING  sandbox: Bubblewrap at {inherited} could not start a sandbox (`bwrap --ro-bind / / "
            "--unshare-all true` exited 7), run under `env -i` as Lake runs it") in r.stdout, r.stdout


@pytest.mark.req("R-D-151")
def test_bwrap_on_path_is_used_when_opp_bwrap_is_unset(clone, tmp_path):
    failing = script(tmp_path / "fail" / "bwrap", "exit 3")
    r = setup_lean(clone, tmp_path, failing)
    assert (f"MISSING  sandbox: Bubblewrap at {tmp_path / 'bin' / 'bwrap'} could not start a sandbox "
            "(`bwrap --ro-bind / / --unshare-all true` exited 3)") in r.stdout, r.stdout


@pytest.mark.parametrize("platform", ["darwin", "win32"])
def test_off_linux_the_refusal_names_the_other_routes_as_not_confirmed(monkeypatch, platform):
    """AGENTS.md: routes for a machine without Linux "are planned but not confirmed yet. Do not rely
    on them." The refusal never recommends one as working."""
    monkeypatch.setattr(cli.sys, "platform", platform)
    why = cli.sandbox_problem()
    assert why == (f"the Lean sandbox (Bubblewrap) runs only on Linux, and this machine is {platform}. Routes "
                   "for a machine without Linux (WSL2 on Windows, a Linux virtual machine on macOS, or check-pr "
                   "started by hand in the Actions of your own fork) are planned but not confirmed yet")
    source = (Path(cli.__file__)).read_text(encoding="utf-8")
    assert source.count("WSL") == 1, "WSL may appear in opp.py only inside the not-confirmed sentence"
