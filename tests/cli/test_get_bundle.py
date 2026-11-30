"""`opp get <family> --site <https URL>`: the bundle download (PRD Downloads L742, L752; R-D-86,
R-D-117; DECISIONS D-028), against a real site.

The site is the real pipeline's output: a fresh clone of this repository, `tools/build_index.py`
and `tools/build_site.py` run on it, served over https on 127.0.0.1 with a throwaway certificate
authority that the client trusts only through SSL_CERT_FILE. opp runs as a solver without a clone
would: a copy of opp.py, oppcore.py and contracts/ in a folder outside any git checkout, with no
git on PATH."""
from __future__ import annotations

import hashlib
import io
import json
import re
import shutil
import stat
import subprocess
import warnings
import zipfile
from pathlib import Path

import pytest
from cli_helpers import REPO, base_env, git, tool_path
from tls_site import Server, https_env, system_bundle

@pytest.fixture(scope="module")
def site(real_site):
    return real_site


@pytest.fixture(scope="module")
def no_clone(tmp_path_factory, site):
    """opp as a solver without a clone runs it: opp.py, oppcore.py and contracts/ (all it imports)
    copied from the clone into a folder outside any git checkout, and a PATH holding only uv."""
    clone = site[0]
    root = tmp_path_factory.mktemp("no-clone")
    (root / "tools").mkdir()
    for name in ("opp.py", "oppcore.py"):
        shutil.copyfile(clone / "tools" / name, root / "tools" / name)
    shutil.copytree(clone / "contracts", root / "contracts")
    bin_dir = root / "bin"
    bin_dir.mkdir()
    (bin_dir / "uv").symlink_to(tool_path("uv"))
    r = subprocess.run([tool_path("git"), "-C", str(root), "rev-parse", "--git-dir"], capture_output=True, text=True,
                       check=False)
    assert r.returncode != 0, f"{root} must not be inside a git checkout"
    return root, bin_dir


def run_get(no_clone, work: Path, *args: str, trust: Path, command: str = "get",
            out: bool = True) -> subprocess.CompletedProcess:
    """opp from the no-clone copy, with only uv on PATH, trusting exactly the CA bundle `trust`
    (which uv reads too), and the local server reached directly, never through a proxy."""
    root, bin_dir = no_clone
    work.mkdir(parents=True, exist_ok=True)
    env = https_env(base_env(work.parent / "env", PATH=str(bin_dir)), trust)
    argv = [tool_path("uv"), "run", "--quiet", str(root / "tools" / "opp.py"), command, *args,
            *(["--dir", str(work)] if out else [])]
    return subprocess.run(argv, cwd=str(work), env=env, capture_output=True, text=True, timeout=600, check=False)


def files_under(folder: Path) -> dict[str, bytes]:
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


def nothing_written(work: Path, family: str = "selftest") -> bool:
    return not (work / family).exists() and not (work / f"{family}.bundle.json").exists() \
        and not [p for p in work.iterdir() if p.name.startswith(".opp-get-")]


@pytest.mark.req("R-D-117", "R-D-86")
@pytest.mark.parametrize("family", ["selftest", "selftest-lean"])
def test_opp_get_bundle(site, no_clone, tmp_path, family):
    """unit:opp-get-bundle: outside any git checkout and with no git on PATH, `opp get <family>
    --site` downloads /bundles/<family>.zip of the real built site, unpacks exactly its entries
    into ./<family>/ and records the download's sha256, which equals the site's file."""
    clone, out, (ca, cert, key) = site
    zip_bytes = (out / "bundles" / f"{family}.zip").read_bytes()
    work = tmp_path / "work"
    with Server(cert, key, root=out) as srv:
        r = run_get(no_clone, work, family, "--site", srv.url + "/", trust=ca)
        assert r.returncode == 0, r.stdout + r.stderr
        assert srv.requests == [f"/bundles/{family}.zip"]
    bundle = zipfile.ZipFile(io.BytesIO(zip_bytes))
    expected = {i.filename[len(family) + 1:]: bundle.read(i) for i in bundle.infolist() if not i.is_dir()}
    got = files_under(work / family)
    assert got == expected                                  # byte for byte, no more and no fewer files
    for rel, data in got.items():
        if rel in ("lakefile.toml", "lake-manifest.json", "lean-toolchain"):   # the judge's project (D-039(f))
            assert data == (clone / "formal" / rel).read_bytes(), rel
        elif rel == "comparator.json":                      # the family's own comparator configuration
            prob = (clone / "problems" / family / "problem.yaml").read_text(encoding="utf-8")
            assert json.loads(data)["theorem_names"] == [re.search(r"(?m)^  theorem: (\S+)", prob).group(1)]
        elif rel != "records.json":                         # records.json comes from the index
            assert data == (clone / "problems" / family / rel).read_bytes(), rel
        mode = stat.S_IMODE((work / family / rel).stat().st_mode)
        assert not mode & 0o111, f"{rel} must not be executable"
    record = json.loads((work / f"{family}.bundle.json").read_text(encoding="utf-8"))
    assert record["sha256"] == "sha256:" + hashlib.sha256(zip_bytes).hexdigest()
    assert record["bytes"] == len(zip_bytes) and record["url"] == f"{srv.url}/bundles/{family}.zip"
    assert record["main_sha"] == git(clone, "rev-parse", "HEAD").strip() and record["records_sha"] is None
    assert record["files"] == sorted(expected)
    assert f"sha256 {hashlib.sha256(zip_bytes).hexdigest()}" in r.stdout
    assert sorted(p.name for p in work.iterdir()) == sorted([family, f"{family}.bundle.json"])


@pytest.mark.req("R-D-117")
def test_the_site_must_be_https(site, no_clone, tmp_path):
    _clone, out, (ca, cert, key) = site
    with Server(cert, key, root=out) as srv:
        plain = srv.url.replace("https://", "http://")
        r = run_get(no_clone, tmp_path / "work", "selftest", "--site", plain, trust=ca)
        assert srv.requests == []
    assert r.returncode == 2
    assert f"--site must be an https URL, not '{plain}': opp downloads over https only" in r.stderr
    assert nothing_written(tmp_path / "work")


@pytest.mark.req("R-D-117")
def test_an_untrusted_certificate_is_refused(site, no_clone, tmp_path):
    _clone, out, (_ca, cert, key) = site
    with Server(cert, key, root=out) as srv:
        r = run_get(no_clone, tmp_path / "work", "selftest", "--site", srv.url, trust=system_bundle())
    assert r.returncode == 2 and "CERTIFICATE_VERIFY_FAILED" in r.stderr, r.stderr
    assert nothing_written(tmp_path / "work")


def _zip(entries: list[tuple[str, bytes | None, int]]) -> bytes:
    """A zip of (name, bytes or None for a folder, unix mode)."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf, warnings.catch_warnings():
        warnings.filterwarnings("ignore", "Duplicate name", UserWarning)     # duplicates are one of the cases
        for name, data, mode in entries:
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = mode << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, data or b"")
    return buf.getvalue()


def _real(site, family: str = "selftest") -> list[tuple[str, bytes | None, int]]:
    z = zipfile.ZipFile(io.BytesIO((site[1] / "bundles" / f"{family}.zip").read_bytes()))
    return [(i.filename, None if i.is_dir() else z.read(i), i.external_attr >> 16) for i in z.infolist()]


F = 0o100644
HOSTILE = {
    "zip-slip": (lambda s: _real(s) + [("selftest/../evil.txt", b"x", F)], "has an empty, `.` or `..` path segment"),
    "absolute": (lambda s: _real(s) + [("/tmp/opp-evil.txt", b"x", F)], "is an absolute path"),
    "backslash": (lambda s: _real(s) + [("selftest\\..\\evil.txt", b"x", F)], "holds a backslash"),
    "symlink": (lambda s: _real(s) + [("selftest/starter/link", b"/etc/passwd", 0o120777)], "is a symbolic link"),
    "duplicate": (lambda s: _real(s) + [("selftest/problem.yaml", b"id: other\n", F)], "appears twice"),
    "case-duplicate": (lambda s: _real(s) + [("selftest/STATEMENT.md", b"x", F)], "appears twice"),
    "outside-family": (lambda s: _real(s) + [("other/problem.yaml", b"x", F)], "lies outside selftest/"),
    "under-a-file": (lambda s: _real(s) + [("selftest/statement.md/x", b"x", F)], "lies under a file"),
    "hidden-file": (lambda s: _real(s) + [("selftest/.env", b"x", F)], "has a name a bundle never holds"),
    "device": (lambda s: _real(s) + [("selftest/starter/fifo", b"", 0o010644)], "is not a regular file or folder"),
    "one-huge-file": (lambda s: _real(s) + [("selftest/starter/big.bin", bytes(21 * 1024 ** 2), F)],
                      "is larger than 20971520 bytes"),
    "zip-bomb": (lambda s: _real(s) + [(f"selftest/starter/big{i}.bin", bytes(16 * 1024 ** 2), F) for i in range(4)],
                 "its files hold more than 62914560 bytes"),
    "no-problem-yaml": (lambda s: [e for e in _real(s) if not e[0].endswith("/problem.yaml")],
                        "it has no selftest/problem.yaml"),
    "other-familys-problem-yaml": (lambda s: [e if not e[0].endswith("/problem.yaml") else
                                              ("selftest/problem.yaml", (REPO / "problems/selftest-lean/problem.yaml")
                                               .read_bytes(), F) for e in _real(s)],
                                   "selftest/problem.yaml is not a valid problem.yaml of selftest"),
    "no-verifier": (lambda s: [e for e in _real(s) if not e[0].endswith("/verifier.py")], "it has no verifier.py"),
}


@pytest.mark.req("R-D-117")
@pytest.mark.parametrize("case", sorted(HOSTILE))
def test_a_hostile_bundle_is_refused_before_anything_is_written(site, no_clone, tmp_path, case):
    _clone, _out, (ca, cert, key) = site
    make, words = HOSTILE[case]
    body = _zip(make(site))
    routes = {"/bundles/selftest.zip": (200, {"Content-Type": "application/zip"}, body)}
    work = tmp_path / "work"
    with Server(cert, key, routes=routes) as srv:
        r = run_get(no_clone, work, "selftest", "--site", srv.url, trust=ca)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "opp get: refusing the bundle: " in r.stderr and words in r.stderr, r.stderr
    assert "nothing was written" in r.stderr
    assert nothing_written(work)
    assert not Path("/tmp/opp-evil.txt").exists() and not (tmp_path / "evil.txt").exists()


@pytest.mark.req("R-D-117")
@pytest.mark.parametrize("answer,words", [
    ((200, {}, b"<html>this is not a zip</html>"), "the download is not a zip file; nothing was written"),
    ((404, {}, b"not found"), "/bundles/selftest.zip answered HTTP 404"),
    ((302, {"Location": "http://127.0.0.1:9/bundles/selftest.zip"}, b""),
     "/bundles/selftest.zip answered HTTP 302, a redirect to http://127.0.0.1:9/bundles/selftest.zip; opp does not "
     "follow it"),
    ((200, {"Content-Length": str(70_000_000)}, b"x"), "is 70000000 bytes, more than the 67108864-byte limit"),
], ids=["not-a-zip", "http-404", "redirect", "declared-too-large"])
def test_a_bad_answer_is_refused(site, no_clone, tmp_path, answer, words):
    _clone, _out, (ca, cert, key) = site
    work = tmp_path / "work"
    with Server(cert, key, routes={"/bundles/selftest.zip": answer}) as srv:
        r = run_get(no_clone, work, "selftest", "--site", srv.url, trust=ca)
        assert srv.requests == ["/bundles/selftest.zip"]    # the redirect target is never requested
    assert r.returncode == 2 and words in r.stderr, r.stderr
    assert nothing_written(work)


@pytest.mark.req("R-D-117")
def test_an_oversized_body_is_cut_off_at_the_cap(site, tmp_path, monkeypatch):
    """A body larger than the cap with no Content-Length is refused while streaming (in process)."""
    import opp
    _clone, _out, (ca, cert, key) = site
    monkeypatch.setenv("SSL_CERT_FILE", str(ca))
    routes = {"/big": (200, {"Content-Length": None}, bytes(3 * 1024 ** 2))}     # no length: read to the end
    with Server(cert, key, routes=routes) as srv:
        with pytest.raises(opp.Fail, match=r"/big is larger than 1048576 bytes; refusing it"):
            opp.download(srv.url + "/big", io.BytesIO(), 1024 ** 2, follow_https_redirects=False)


def test_get_never_overwrites(site, no_clone, tmp_path):
    _clone, out, (ca, cert, key) = site
    work = tmp_path / "work"
    (work / "selftest").mkdir(parents=True)
    (work / "selftest" / "mine.txt").write_text("keep\n")
    with Server(cert, key, root=out) as srv:
        r = run_get(no_clone, work, "selftest", "--site", srv.url, trust=ca)
        assert srv.requests == [], "nothing is downloaded when the target exists"
    assert r.returncode == 2 and "already exists and is not empty; choose another --dir" in r.stderr
    assert (work / "selftest" / "mine.txt").read_text() == "keep\n"


def test_a_folder_entry_becomes_an_empty_folder(site, tmp_path):
    """build_site writes an empty starter/ entry for a family with no starter (PRD Downloads)."""
    import opp
    entries, prob = opp.bundle_entries(_zip(_real(site) + [("selftest/notes/", None, 0o40755)]), "selftest")
    assert ("notes", None) in entries and prob["id"] == "selftest"
    opp.write_tree(entries, tmp_path / "selftest")
    assert (tmp_path / "selftest" / "notes").is_dir() and not any((tmp_path / "selftest" / "notes").iterdir())
    assert [p.name for p in tmp_path.iterdir()] == ["selftest"]
