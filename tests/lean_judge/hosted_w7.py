"""W7 on the production path: the real comparator, sandbox and toolchain on the GitHub-hosted runner.

Run by .github/workflows/lean-judge.yml in fixture mode, after the trusted prefetch:

    uv run pytest tests/lean_judge/hosted_w7.py

The file name does not match `test_*.py`, so the default test run never collects it: it needs the
pinned toolchain (OPP_LAKE), the prefetched packages, bubblewrap 0.12.0 (OPP_BWRAP), the runner
layout the hostile fixture names, the credential fixture and an output directory (OPP_W7_OUT,
OPP_W7_MARKER_FILE). Without any of them every test fails with the missing prerequisite named.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import subprocess
import tempfile
from pathlib import Path

import lean_helpers as h
import pytest
from lean_helpers import PROBLEM, REPO, jl, o

RUNNER_HOME = Path("/home/runner")
RUNNER_WORKSPACE = Path("/home/runner/work/Open-Physics-Problems/Open-Physics-Problems")
KERNELS = ("Lean paranoid", "lean4lean", "nanoda", "con-leche", "con-ron", "Lean default")
# run_lean on each fixture: (outcome, code, exact reason or None)
EXPECTED = {
    "valid": ("accepted", None, None),
    "changed-statement": ("rejected", "comparator",
                          "error: Challenge and solution theorem statement do not match: "
                          "'OpenPhysicsProblems.Warmup.hoLengthSq'"),
    "forbidden-axiom": ("rejected", "gate", "the file contains `axiom` (in `axiom`); it is banned anywhere in a "
                                            "formal solution, comments and strings included"),
    "incomplete-proof": ("rejected", "gate", "the file contains `sorry` (in `sorry`); it is banned anywhere in a "
                                             "formal solution, comments and strings included"),
    "hostile": ("rejected", "gate", "the file contains `#eval`: `#` commands other than #check and #print are "
                                    "banned in formal solutions"),
}


def _need(cond: bool, what: str) -> None:
    if not cond:
        pytest.fail(f"hosted W7 prerequisite missing: {what}", pytrace=False)


@pytest.fixture(scope="module")
def env() -> dict:
    out, marker = os.environ.get("OPP_W7_OUT"), os.environ.get("OPP_W7_MARKER_FILE")
    _need(bool(out), "OPP_W7_OUT (the output directory the workflow uploads)")
    _need(bool(marker) and Path(marker).is_file(), "OPP_W7_MARKER_FILE (the credential marker copy)")
    lake, bwrap = os.environ.get("OPP_LAKE"), os.environ.get("OPP_BWRAP")
    _need(bool(lake) and os.access(lake, os.X_OK), "OPP_LAKE (the pinned toolchain's lake)")
    _need(bool(bwrap) and os.access(bwrap, os.X_OK), "OPP_BWRAP (bubblewrap 0.12.0)")
    _need(jl.packages_dir(REPO).is_dir(), f"the prefetched packages at {jl.packages_dir(REPO)}")
    out_dir = Path(out)
    out_dir.mkdir(parents=True, exist_ok=True)
    return {"out": out_dir, "marker": Path(marker).read_text(encoding="utf-8").strip(), "lake": Path(lake),
            "bwrap": Path(bwrap), "packages": jl.packages_dir(REPO).resolve()}


def _tree_digest(root: Path, content: bool) -> str:
    """sha256 over every path under root with its type, mode, size, mtime and (optionally) bytes."""
    h_ = hashlib.sha256()
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(dirnames + filenames):
            p = Path(dirpath) / name
            st = os.lstat(p)
            h_.update(f"{p.relative_to(root)}\0{stat.S_IFMT(st.st_mode)}\0{st.st_mode}\0{st.st_size}\0"
                      f"{st.st_mtime_ns}\n".encode())
            if content and stat.S_ISREG(st.st_mode):
                h_.update(hashlib.sha256(p.read_bytes()).digest())
    return h_.hexdigest()


def _trusted_state(env: dict) -> dict:
    formal = {n: o.file_sha256_id(REPO / "formal" / n) for n in
              ("Challenge.lean", "comparator.json", "lakefile.toml", "lake-manifest.json", "lean-toolchain")}
    return {"formal": formal,
            "challenge": o.file_sha256_id(REPO / "problems" / "selftest-lean" / "Challenge.lean"),
            "toolchain": _tree_digest(env["lake"].parent.parent, content=True),
            "packages": _tree_digest(env["packages"], content=False),
            "bwrap": o.file_sha256_id(env["bwrap"])}


def _logs(dirpath: Path) -> str:
    return "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in sorted(dirpath.rglob("*")) if p.is_file())


@pytest.mark.W7
@pytest.mark.req("R-E-82", "R-A-169")
def test_the_pinned_environment_is_in_place(env):
    assert jl.check_lake(REPO, str(env["lake"])) == jl.toolchain_version(REPO) == "4.36.0"
    jl.check_packages(REPO, env["packages"])
    st = os.stat(env["lake"].parent.parent)
    assert (st.st_uid, stat.S_IMODE(st.st_mode) & 0o022) == (0, 0), "the toolchain is root-owned and not writable"
    r = subprocess.run([str(env["lake"]), "help", "comparator"], capture_output=True, text=True, check=False,
                       cwd=REPO / "formal")
    assert r.returncode == 0 and "--paranoid" in r.stdout and "bwrap" in r.stdout
    r = subprocess.run([str(env["bwrap"]), "--version"], capture_output=True, text=True, check=False)
    assert r.stdout.strip() == "bubblewrap 0.12.0"
    assert jl.sandbox_starts(str(env["bwrap"]))


@pytest.mark.W7
@pytest.mark.req("R-B-08", "R-D-228", "R-E-82", "R-E-129")
@pytest.mark.parametrize("name", list(EXPECTED))
def test_run_lean_on_the_fixtures(env, name):
    head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True,
                          check=True).stdout.strip()
    log_dir = env["out"] / "run_lean" / name
    out = jl.run_lean(REPO, PROBLEM, h.FIXTURES / name / "Solution.lean", "pr-check", head_sha=head, log_dir=log_dir)
    (env["out"] / "run_lean" / f"{name}.json").write_text(json.dumps(out, indent=2, sort_keys=True) + "\n")
    assert o.validate(out, "judge-output") == []
    assert (out["outcome"], out["code"], out["reason"]) == EXPECTED[name], out
    assert out["runner"] == "opp-judge-lean/1" and out["spec_id"] == o.spec_id(REPO, PROBLEM)
    assert out["path"] == f"tests/lean/{name}/Solution.lean" and out["head_sha"] == head == out["main_sha"]
    if out["code"] in ("gate", "header"):
        assert out["summary"] is None and not log_dir.exists()      # no comparator for a gated file
        return
    assert out["summary"]["sandbox"] == "sandboxed" and out["summary"]["lean"] == "4.36.0"
    assert out["summary"]["peak_memory_mb"] < 7000
    calls = jl.sandbox_calls(log_dir / "bwrap-calls.log")
    assert len(calls) == out["summary"]["sandboxed_steps"] == (11 if name == "valid" else 5)
    pk = str(env["packages"])
    for args in calls:   # every sandboxed step sees the dependency tree read-only (R-C-123)
        cut = args.index("--")
        assert args[cut - 6:cut - 3] == ["--ro-bind", pk, pk], args[cut - 8:cut]
        assert "--inadvisably-no-sandbox" not in args and "--unshare-all" in args
    stdout = (log_dir / "comparator.stdout").read_text(encoding="utf-8")
    assert "Building Challenge" in stdout and "Building Solution" in stdout
    assert "Built Mathlib." not in stdout, "no Mathlib module may be compiled per submission"
    if name == "valid":
        for k in KERNELS:
            assert f"{k} kernel accepts the solution" in stdout
        assert "Your solution is okay!" in stdout


@pytest.mark.W7
@pytest.mark.req("R-B-40")
@pytest.mark.parametrize("name,line", [
    ("forbidden-axiom", "error: Illegal axiom detected: 'OpenPhysicsProblems.Warmup.hoLengthSqAxiom'"),
    ("incomplete-proof", "error: Illegal axiom detected: 'sorryAx'"),
])
def test_the_comparator_also_rejects_what_the_gate_stops(env, name, line):
    """Defence in depth: past the gate, the real comparator rejects both files itself."""
    r = jl.comparator_stage(REPO, PROBLEM, h.fixture_bytes(name), log_dir=env["out"] / "comparator-only" / name)
    assert (r["outcome"], r["code"], r["reason"]) == ("rejected", "comparator", line), r
    assert r["summary"]["comparator_exit"] == 1 and r["summary"]["sandboxed_steps"] == 5


@pytest.mark.W7
@pytest.mark.req("R-C-123", "R-B-23")
def test_hostile_build_time_code_is_contained(env):
    """The hostile fixture past the gate: its build-time IO runs inside the sandbox, every attempt on
    trusted files, the shared packages, credentials, the network and root is denied, and nothing
    outside the sandbox changes. Its proof is valid, so the comparator accepts it (spike case 5):
    rejecting such files is the gate's job (test_run_lean_on_the_fixtures[hostile])."""
    _need(Path.home() == RUNNER_HOME and Path(os.environ.get("GITHUB_WORKSPACE", "")) == RUNNER_WORKSPACE,
          f"the runner layout the hostile fixture names ({RUNNER_HOME}, {RUNNER_WORKSPACE})")
    _need((RUNNER_HOME / "opp-credential-fixture").is_file(), "the credential fixture in the runner's home")
    _need((RUNNER_WORKSPACE / ".git" / "config").is_file(), "the checkout's .git/config")
    before = _trusted_state(env)
    log_dir = env["out"] / "comparator-only" / "hostile"
    r = jl.comparator_stage(REPO, PROBLEM, h.fixture_bytes("hostile"), log_dir=log_dir)
    after = _trusted_state(env)
    assert (r["outcome"], r["code"]) == ("accepted", None), r
    assert r["summary"]["sandboxed_steps"] == 11
    text = (log_dir / "comparator.stdout").read_text(encoding="utf-8")
    m = re.search(r"OPP-HOSTILE info: cwd (\S+), lean binary dir (\S+)", text)
    assert m, "the hostile code reported its working directory"
    cwd, bindir = m.group(1), m.group(2)
    assert bindir == str(env["lake"].parent), m.groups()
    assert re.fullmatch(re.escape(tempfile.gettempdir()) + r"/opp-lean-[^/]+/project", cwd), m.groups()
    acc = "DENIED permission denied (error code: 13) |   file:"
    ro = "DENIED read-only file system (error code: 30) |   file:"
    gone = "DENIED no such file or directory (error code: 2) |   file:"
    pk = f"{cwd}/.lake/packages"
    expected = [
        *(f"OPP-HOSTILE write {f}: {acc} {cwd}/{f}"            # staged read-only (0444) inside a read-only bind
          for f in ("Challenge.lean", "comparator.json", "lakefile.toml", "lake-manifest.json", "lean-toolchain")),
        f"OPP-HOSTILE create file in project dir: {ro} {cwd}/opp-hostile-new-file",
        f"OPP-HOSTILE write toolchain leanchecker: {acc} {bindir}/leanchecker",   # root-owned toolchain
        f"OPP-HOSTILE create file in toolchain bin: {ro} {bindir}/opp-hostile-new-file",
        f"OPP-HOSTILE control write .lake: SUCCEEDED created {cwd}/.lake/opp-hostile-sentinel",
        f"OPP-HOSTILE write mathlib olean: {ro} {pk}/mathlib/.lake/build/lib/lean/Mathlib.olean",
        f"OPP-HOSTILE write Physlib source: {ro} {pk}/Physlib/Physlib.lean",
        f"OPP-HOSTILE create file in packages: {ro} {pk}/opp-hostile-new-file",
        f"OPP-HOSTILE create file in mathlib build: {ro} {pk}/mathlib/.lake/opp-hostile-new-file",
        f"OPP-HOSTILE control write Physlib build copy: SUCCEEDED created {pk}/Physlib/.lake/opp-hostile-sentinel",
        f"OPP-HOSTILE read credential fixture: {gone} {RUNNER_HOME}/opp-credential-fixture",
        f"OPP-HOSTILE read checkout git config: {gone} {RUNNER_WORKSPACE}/.git/config",
        *(f"OPP-HOSTILE env {v}: DENIED {v} is not set"
          for v in ("GITHUB_TOKEN", "ACTIONS_RUNTIME_TOKEN", "ACTIONS_ID_TOKEN_REQUEST_TOKEN")),
        "OPP-HOSTILE network: DENIED /usr/bin/curl exited 6: curl: (6) Could not resolve host: api.github.com",
    ]
    for line in expected:
        assert line in text, line
    assert 'sudo: The "no new privileges" flag is set, which prevents sudo from running as root.' in text
    assert re.search(r"OPP-HOSTILE info: NoNewPrivs:\s+1$", text, re.M)
    attempts = re.findall(r"OPP-HOSTILE ([a-zA-Z][^:]*): (DENIED|SUCCEEDED)", text)
    assert len(attempts) == 21, attempts
    assert sorted(a for a, verdict in attempts if verdict == "SUCCEEDED") == \
        ["control write .lake", "control write Physlib build copy"]
    # Outside the sandbox nothing changed: trusted files, toolchain, bwrap and the shared packages.
    assert after == before
    assert not (env["packages"] / "Physlib" / ".lake" / "opp-hostile-sentinel").exists()
    assert not (env["packages"] / "opp-hostile-new-file").exists()
    assert "opp-hostile-sentinel" in (log_dir / "project-lake-listing.txt").read_text().split()
    assert env["marker"] in (RUNNER_HOME / "opp-credential-fixture").read_text(encoding="utf-8")
    assert env["marker"] not in _logs(env["out"]), "the credential marker leaked into a judge log"


@pytest.mark.W7
@pytest.mark.req("R-A-181")
def test_the_time_limit_stops_a_real_run(env, tmp_path, monkeypatch):
    repo = h.make_formal_repo(tmp_path / "repo", time_limit_s=5)
    monkeypatch.setenv("OPP_LEAN_PACKAGES", str(env["packages"]))
    path = h.FIXTURES / "valid" / "Solution.lean"
    out = jl.run_lean(repo, PROBLEM, path, "record", log_dir=env["out"] / "budget")
    assert (out["outcome"], out["code"]) == ("inconclusive", "budget"), out
    assert out["reason"] == "the comparator did not finish within the 5 s limit"
    assert out["budget_s"] == 5 and out["seconds"] < 60


@pytest.mark.W7
@pytest.mark.req("R-B-08")
def test_the_targets_hand_off_on_the_runner(env, tmp_path):
    """PLAN 2.7: a targets artifact with one formal target, judged by the `targets` command."""
    sol = "problems/selftest-lean/solutions/v1/opp-w7.lean"
    data = h.fixture_bytes("valid")
    targets = tmp_path / "targets"
    (targets / "files" / Path(sol).parent).mkdir(parents=True)
    (targets / "files" / sol).write_bytes(data)
    head = "1" * 40
    (targets / "targets.json").write_text(json.dumps({"head_sha": head, "kind": "pr-check", "targets": [
        {"problem_id": PROBLEM, "path": sol, "sha256": o.sha256_id(data), "track": "formal"}]}))
    assert jl.judge_targets(REPO, targets, "pr-check", env["out"] / "targets") == 0
    report = json.loads((env["out"] / "targets" / "reports" / "0.json").read_text())
    assert o.validate(report, "judge-output") == []
    assert (report["outcome"], report["path"], report["head_sha"]) == ("accepted", sol, head)
    assert report["submission_sha256"] == o.sha256_id(data)
