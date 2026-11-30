"""`opp setup --lean` and `--yes` (PRD Downloads L753, L764; R-D-118, R-D-119; CONF-05).

What these tests show on this machine, without a Lean install:
- plain `setup --lean` changes nothing: it names the pinned release, its URL and SHA-256 (taken
  from tools/judge_lean.py) and the folder it would unpack into, plans the trusted prefetch, and
  creates neither .opp/lean/ nor formal/.lake;
- OPP_LAKE is honoured as the judge honours it: a set OPP_LAKE is never replaced, opp installs
  nothing while it is set, and the version check is the judge's exact one (Lean 14.36.0 is not
  4.36.0). The `lake` there is a two-line shell script that prints a version line: it stands in
  for `lake --version` only, and the comparison itself is judge_lean.check_lake;
- the download and unpacking of a release tarball, its SHA-256 check and the https-only redirects,
  with a small real .tar.zst served over https on 127.0.0.1.
The real install (609 MB tarball, then the prefetch) was run by hand for the slice report; it is
too large for the suite."""
from __future__ import annotations

import hashlib
import os
import platform
import shutil
import subprocess
from pathlib import Path

import pytest
from cli_helpers import base_env, make_clone, opp, tool_path
from tls_site import Server, make_certificates

import judge_lean as jl
import opp as cli


SESSION_OPP_LAKE = os.environ.get("OPP_LAKE")


@pytest.fixture(scope="module")
def clone(tmp_path_factory):
    return make_clone(tmp_path_factory.mktemp("setup-lean") / "clone")


def setup_env(tmp_path: Path, **extra: str):
    """git and uv only on PATH (no lake, so the result does not depend on this machine), and no
    OPP_* setting unless given."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    for name in ("git", "uv"):
        if not (bin_dir / name).exists():
            (bin_dir / name).symlink_to(tool_path(name))
    return base_env(tmp_path, PATH=str(bin_dir), **extra)


def stub_lake(folder: Path, lean_version: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    lake = folder / "lake"
    lake.write_text(f"#!/bin/sh\necho 'Lake version 5.0.0-src (Lean version {lean_version})'\n", encoding="ascii")
    lake.chmod(0o755)
    return lake


def untouched(clone: Path) -> bool:
    return not (clone / ".opp" / "lean").exists() and not (clone / "formal" / ".lake").exists()


@pytest.mark.req("R-D-118", "R-D-119")
def test_setup_lean_without_yes_says_what_and_where_and_changes_nothing(clone, tmp_path):
    info = jl.tarball(clone, platform.machine())
    version = jl.toolchain_version(clone)
    r = opp(clone, "setup", "--lean", env=setup_env(tmp_path))
    assert r.returncode == 2, r.stdout + r.stderr
    out = r.stdout
    assert f"ok       pinned Lean toolchain (formal/lean-toolchain): leanprover/lean4:v{version}" in out
    assert "MISSING  lake: lake was not found (none on PATH, and opp has not installed the pinned toolchain)" in out
    assert (f"would install Lean {version} for {platform.machine()}: download {info['LEAN_URL']} over https, check "
            f"it against the pinned SHA-256 {info['LEAN_SHA256']} (tools/judge_lean.py), and unpack it into "
            f"{clone / '.opp' / 'lean' / info['LEAN_DIRNAME']}. Nothing was downloaded; rerun with --yes to install."
            ) in out
    assert info["LEAN_URL"].startswith("https://github.com/leanprover/lean4/releases/download/v" + version + "/")
    assert "would then run the trusted prefetch (tools/judge_lean.py prefetch), before any solution file exists" in out
    assert "so Mathlib is never compiled here" in out
    assert "check-env: lean: lake was not found" in out          # the judge's own check-env, reported
    assert "installing:" not in out and "setup: not ready" in out
    assert untouched(clone)


@pytest.mark.req("R-D-118")
def test_opp_lake_is_honoured_and_its_version_compared_exactly(clone, tmp_path):
    """Lean 14.36.0 contains the text 4.36.0; the old substring check passed it. --yes installs
    nothing while OPP_LAKE is set."""
    lake = stub_lake(tmp_path / "other", "1" + jl.toolchain_version(clone))
    with pytest.raises(jl._Finished) as fin:
        jl.check_lake(clone, str(lake))
    r = opp(clone, "setup", "--lean", "--yes", env=setup_env(tmp_path, OPP_LAKE=str(lake)))
    assert r.returncode == 2, r.stdout + r.stderr
    assert (f"MISSING  lake: OPP_LAKE={lake}: {fin.value.reason}. opp installs nothing while OPP_LAKE is set: point "
            "it at the pinned toolchain or unset it") in r.stdout
    assert "installing:" not in r.stdout and "running the trusted prefetch" not in r.stdout
    assert untouched(clone)


@pytest.mark.req("R-D-118")
def test_an_opp_lake_that_names_nothing_is_not_replaced(clone, tmp_path):
    r = opp(clone, "setup", "--lean", "--yes", env=setup_env(tmp_path, OPP_LAKE="/nonexistent/opp-test/lake"))
    assert r.returncode == 2, r.stdout + r.stderr
    assert ("MISSING  lake: OPP_LAKE=/nonexistent/opp-test/lake: OPP_LAKE does not name an executable file. opp "
            "installs nothing while OPP_LAKE is set") in r.stdout
    assert "installing:" not in r.stdout and untouched(clone)


@pytest.mark.req("R-D-119")
def test_a_lake_of_the_pinned_version_is_accepted_and_the_prefetch_planned(clone, tmp_path):
    version = jl.toolchain_version(clone)
    lake = stub_lake(tmp_path / "pinned", version)
    r = opp(clone, "setup", "--lean", env=setup_env(tmp_path, OPP_LAKE=str(lake)))
    assert r.returncode == 2, r.stdout + r.stderr
    assert f"ok       lake: {lake} (OPP_LAKE), Lean {version} as pinned" in r.stdout
    packages = clone / "formal" / ".lake" / "packages"
    assert (f"MISSING  prebuilt dependencies: the prefetched dependency tree {packages} is missing; run "
            "`judge_lean.py prefetch`") in r.stdout
    assert ("would run the trusted prefetch (tools/judge_lean.py prefetch), before any solution file exists"
            in r.stdout and "Nothing was changed; rerun with --yes to run it." in r.stdout)
    assert f"check-env: lean: {version} ({lake})" in r.stdout
    assert untouched(clone)


def test_yes_and_lean_dir_need_lean(clone, tmp_path):
    for args in (("--yes",), ("--lean-dir", str(tmp_path / "x"))):
        r = opp(clone, "setup", *args, env=setup_env(tmp_path))
        assert r.returncode == 2 and "opp setup: --yes and --lean-dir apply only with --lean" in r.stderr
    assert not (tmp_path / "x").exists()


@pytest.mark.req("R-D-118")
def test_the_installed_toolchain_is_what_verify_hands_the_judge(clone, tmp_path, monkeypatch):
    """Without OPP_LAKE, a lake on PATH of the pinned version wins (elan's); else the toolchain under
    .opp/lean/ that `setup --lean --yes` installed, passed to the judge as OPP_LAKE."""
    version = jl.toolchain_version(clone)
    installed = cli.installed_lake(clone, jl)
    assert installed == clone / ".opp" / "lean" / jl.tarball(clone, platform.machine())["LEAN_DIRNAME"] / "bin" / "lake"
    monkeypatch.setenv("OPP_LAKE", "unset-below")     # recorded first, so teardown restores the session's value
    monkeypatch.delenv("OPP_LAKE")                     # (use_installed_lake writes os.environ itself)
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    try:
        assert cli.judge_lake(clone, jl) == (None, "none")
        stub_lake(installed.parent, version)
        assert cli.judge_lake(clone, jl) == (str(installed), f"installed by opp setup --lean in {installed.parent.parent}")
        other = stub_lake(tmp_path / "path-other", "0.0.1")
        monkeypatch.setenv("PATH", str(other.parent))
        assert cli.judge_lake(clone, jl)[0] == str(installed)        # a PATH lake of another version loses
        pinned = stub_lake(tmp_path / "path-pinned", version)
        monkeypatch.setenv("PATH", str(pinned.parent))
        assert cli.judge_lake(clone, jl) == (str(pinned), "on PATH")
        monkeypatch.setenv("PATH", str(tmp_path / "empty"))
        cli.use_installed_lake(clone)
        assert os.environ["OPP_LAKE"] == str(installed)
        monkeypatch.setenv("OPP_LAKE", "/nonexistent/opp-test/lake")
        assert cli.judge_lake(clone, jl) == (None, "OPP_LAKE")
        cli.use_installed_lake(clone)
        assert os.environ["OPP_LAKE"] == "/nonexistent/opp-test/lake"   # a set OPP_LAKE is never replaced
    finally:
        shutil.rmtree(clone / ".opp" / "lean", ignore_errors=True)


def test_no_opp_lake_is_left_behind_in_this_session():
    """Runs after the test above: whatever it set, teardown restored the session's own environment."""
    assert os.environ.get("OPP_LAKE") in (None, SESSION_OPP_LAKE)


# --- the download and unpacking, in process, against a local https server -------------------------

@pytest.fixture(scope="module")
def certs(tmp_path_factory):
    return make_certificates(tmp_path_factory.mktemp("setup-certs"))


def release(tmp_path: Path, dirname: str = "lean-test-linux", with_lake: bool = True) -> bytes:
    """A small real Lean-shaped release: <dirname>/bin/{lean,lake}, as a .tar.zst."""
    src = tmp_path / "release-src"
    (src / dirname / "bin").mkdir(parents=True)
    for name in ("lean",) + (("lake",) if with_lake else ()):
        f = src / dirname / "bin" / name
        f.write_text("#!/bin/sh\necho 'Lake version 5.0.0-src (Lean version 0.0.1)'\n", encoding="ascii")
        f.chmod(0o755)
    out = tmp_path / "release.tar.zst"
    r = subprocess.run([tool_path("tar"), "--zstd", "-cf", str(out), "-C", str(src), dirname], capture_output=True,
                       text=True, check=False)
    assert r.returncode == 0, r.stderr
    shutil.rmtree(src)
    return out.read_bytes()


def served(certs, body: bytes):
    _trust, cert, key = certs
    srv = Server(cert, key, routes={"/lean.tar.zst": (200, {"Content-Type": "application/zstd"}, body)})
    srv.routes["/redirect"] = (302, {"Location": srv.url + "/lean.tar.zst"}, b"")
    srv.routes["/to-http"] = (302, {"Location": srv.url.replace("https:", "http:") + "/lean.tar.zst"}, b"")
    return srv


@pytest.fixture
def trusted(certs, monkeypatch):
    monkeypatch.setenv("SSL_CERT_FILE", str(certs[0]))
    monkeypatch.delenv("SSL_CERT_DIR", raising=False)
    for k in ("NO_PROXY", "no_proxy"):
        monkeypatch.setenv(k, "127.0.0.1,localhost")


def leftovers(folder: Path) -> list[str]:
    return sorted(p.name for p in folder.iterdir() if p.name.startswith(".opp-lean-")) if folder.exists() else []


@pytest.mark.req("R-D-118")
def test_the_release_is_checked_against_its_sha256_unpacked_and_moved_into_place(certs, trusted, tmp_path):
    body = release(tmp_path)
    info = {"LEAN_URL": "", "LEAN_SHA256": hashlib.sha256(body).hexdigest(), "LEAN_DIRNAME": "lean-test-linux"}
    with served(certs, body) as srv:
        info["LEAN_URL"] = srv.url + "/redirect"           # an https redirect, as GitHub's release download gives
        lake = cli.install_toolchain(info, tmp_path / "lean")
        assert srv.requests == ["/redirect", "/lean.tar.zst"]
    assert lake == tmp_path / "lean" / "lean-test-linux" / "bin" / "lake"
    assert lake.is_file() and os.access(lake, os.X_OK)
    assert sorted(p.name for p in (tmp_path / "lean").iterdir()) == ["lean-test-linux"]
    with pytest.raises(cli.Fail, match="exists but is not the pinned toolchain; remove it and rerun"):
        cli.install_toolchain(info, tmp_path / "lean")


@pytest.mark.req("R-D-118")
def test_a_release_with_the_wrong_sha256_is_never_unpacked(certs, trusted, tmp_path):
    body = release(tmp_path)
    wrong = "0" * 64
    with served(certs, body) as srv:
        info = {"LEAN_URL": srv.url + "/lean.tar.zst", "LEAN_SHA256": wrong, "LEAN_DIRNAME": "lean-test-linux"}
        with pytest.raises(cli.Fail) as exc:
            cli.install_toolchain(info, tmp_path / "lean")
    assert str(exc.value) == (f"the download's SHA-256 is {hashlib.sha256(body).hexdigest()}, not the pinned {wrong}; "
                              "nothing was installed")
    assert list((tmp_path / "lean").iterdir()) == []


@pytest.mark.req("R-D-118")
def test_a_redirect_to_plain_http_is_refused(certs, trusted, tmp_path):
    body = release(tmp_path)
    with served(certs, body) as srv:
        info = {"LEAN_URL": srv.url + "/to-http", "LEAN_SHA256": hashlib.sha256(body).hexdigest(),
                "LEAN_DIRNAME": "lean-test-linux"}
        with pytest.raises(cli.Fail, match=r"refusing a redirect from https://127\.0\.0\.1:\d+/to-http to a URL that "
                                           r"is not https"):
            cli.install_toolchain(info, tmp_path / "lean")
        assert srv.requests == ["/to-http"]
    assert list((tmp_path / "lean").iterdir()) == []


def test_a_release_without_lake_is_refused(certs, trusted, tmp_path):
    body = release(tmp_path, with_lake=False)
    with served(certs, body) as srv:
        info = {"LEAN_URL": srv.url + "/lean.tar.zst", "LEAN_SHA256": hashlib.sha256(body).hexdigest(),
                "LEAN_DIRNAME": "lean-test-linux"}
        with pytest.raises(cli.Fail, match="the Lean release has no executable lean-test-linux/bin/lake"):
            cli.install_toolchain(info, tmp_path / "lean")
    assert list((tmp_path / "lean").iterdir()) == []
