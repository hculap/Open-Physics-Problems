"""N5: determinism and purity. The verifier gives identical bytes for the same input, runs with
the network off and a read-only filesystem, and writes nothing. Never skipped: if bubblewrap
cannot start, the test fails and says so."""
from __future__ import annotations

import errno
import functools
import json
import shutil
import subprocess

import judge_helpers as h
import pytest
from judge_helpers import REPO, jn, tc

VERIFIER = (h.SELFTEST / "verifier.py").resolve()
PYTHON = "3.12.15"
SANDBOX_ENV = {"PATH": "/usr/bin:/bin"}

PROBE = r"""
import errno, json, socket, sys
out = {}
try:
    with open(sys.argv[1], "w") as fh:
        fh.write("x")
    out["write"] = "succeeded"
except OSError as exc:
    out["write"] = exc.errno
try:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(5)
    s.connect(("192.0.2.1", 9))      # TEST-NET-1, never routed
    out["connect"] = "succeeded"
except OSError as exc:
    out["connect"] = exc.errno
print(json.dumps(out))
"""


def _request(points) -> bytes:
    return json.dumps({"params": {"n": len(points)}, "payload": {"points": points}}).encode()


@functools.cache
def _env_python() -> str:
    env = jn._child_env()
    subprocess.run(["uv", "sync", "--script", str(VERIFIER), "--python", PYTHON], env=env, capture_output=True,
                   timeout=600, check=True)
    found = subprocess.run(["uv", "python", "find", "--script", str(VERIFIER)], env=env, capture_output=True,
                           text=True, timeout=120, check=True).stdout.strip()
    assert found, "uv did not report the script environment's interpreter"
    return found


def _bwrap(host_tmp, *argv, stdin: bytes = b"") -> subprocess.CompletedProcess:
    bwrap = shutil.which("bwrap")
    if not bwrap:
        pytest.fail("N5 needs bubblewrap (bwrap) on PATH to run the verifier with the network off; it is missing")
    cmd = [bwrap, "--unshare-all", "--die-with-parent", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc",
           "--bind", str(host_tmp), "/tmp", "--chdir", "/tmp", *argv]
    return subprocess.run(cmd, input=stdin, capture_output=True, env=SANDBOX_ENV, timeout=300, check=False)


def _unsandboxed(request: bytes) -> bytes:
    _env_python()      # the timed command runs --offline, so resolve the environment first
    r = subprocess.run(jn.verifier_command("uv", PYTHON, VERIFIER), input=request, capture_output=True,
                       env=jn._child_env(), timeout=300, check=False)
    assert r.returncode == 0, r.stderr[-2000:]
    return r.stdout


CASES = {
    "exact-n4": tc.EXACT[4][0],
    "scaled-n6": tc.SCALED[6],
    "f2b-rung2": tc.close_pair(tc.RUNG2_K),
    "f2-inconclusive": tc.close_pair(tc.F2_K),
    "duplicate": [["1", "0", "0"], ["2", "0", "0"], ["0", "1", "0"]],
}


@pytest.mark.N5
@pytest.mark.req("R-A-119", "R-A-121")
@pytest.mark.parametrize("name", sorted(CASES))
def test_same_input_gives_identical_bytes(name):
    request = _request(CASES[name])
    first, second = _unsandboxed(request), _unsandboxed(request)
    assert first == second
    assert first.endswith(b"\n") and first.count(b"\n") == 1
    json.loads(first)


@pytest.mark.N5
@pytest.mark.req("R-A-121")
def test_judge_output_is_reproducible_apart_from_the_clock(tmp_path):
    sol = h.solution_file(tmp_path, "selftest/n-0003", tc.close_pair(tc.RUNG3_K))
    a = jn.run_numeric(REPO, "selftest/n-0003", sol, "audit")
    b = jn.run_numeric(REPO, "selftest/n-0003", sol, "audit")
    a.pop("seconds")
    b.pop("seconds")
    assert a == b


@pytest.mark.N5
@pytest.mark.host_sandbox
@pytest.mark.req("R-A-122", "R-A-123", "R-E-136")
def test_verifier_runs_with_network_off_and_read_only_filesystem_and_writes_nothing(tmp_path):
    host_tmp = tmp_path / "sandbox-tmp"
    host_tmp.mkdir()
    started = _bwrap(host_tmp, "/bin/true")
    if started.returncode != 0:
        pytest.fail(f"bubblewrap cannot start here (exit {started.returncode}): "
                    f"{started.stderr.decode('utf-8', 'replace')[-500:]}")
    python = _env_python()
    family_before = sorted(p.name for p in VERIFIER.parent.rglob("*"))
    verifier_bytes = VERIFIER.read_bytes()

    # Control probes, same sandbox flags: a write outside /tmp and a connection must both be refused,
    # with the specific errors a read-only bind and an empty network namespace give.
    target = REPO / "n5-write-probe.txt"
    probe = _bwrap(host_tmp, python, "-I", "-c", PROBE, str(target))
    assert probe.returncode == 0, probe.stderr[-2000:]
    refused = json.loads(probe.stdout)
    assert refused["write"] == errno.EROFS, refused            # "Read-only file system"
    assert refused["connect"] == errno.ENETUNREACH, refused   # "Network is unreachable"
    assert not target.exists()

    for name, points in CASES.items():
        request = _request(points)
        boxed = _bwrap(host_tmp, python, "-I", str(VERIFIER), stdin=request)
        assert boxed.returncode == 0, (name, boxed.stderr[-2000:])
        assert boxed.stdout == _unsandboxed(request), name
    assert list(host_tmp.iterdir()) == [], "the verifier wrote into the writable /tmp"
    assert sorted(p.name for p in VERIFIER.parent.rglob("*")) == family_before
    assert VERIFIER.read_bytes() == verifier_bytes


@pytest.mark.N5
@pytest.mark.req("R-A-124", "R-E-136")
@pytest.mark.parametrize("path", [tc.THOMSON_VERIFIER, tc.SELFTEST_VERIFIER], ids=["thomson", "selftest"])
def test_static_scan_finds_no_clock_randomness_environment_files_or_network(path):
    assert tc.purity_findings(path) == []
    assert tc.numeric_core_findings(path) == []
