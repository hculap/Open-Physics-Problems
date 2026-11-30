"""Outcome mapping from the comparator runs recorded in spike run 46324481685, the limits, the
sandbox refusal paths and the comparator's environment. No acceptance here is made up: every
`accepted` below comes from a recorded exit 0 with its recorded sandbox log."""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import lean_helpers as h
import pytest
from lean_helpers import HEAD, PROBLEM, REPO, jl, o

RUNS = h.spike_runs()


def test_the_recorded_runs_are_the_five_spike_cases():
    assert {k: (v["exit"], len(v["calls"])) for k, v in RUNS.items()} == {
        "valid": (0, 11), "changed-statement": (1, 5), "forbidden-axiom": (1, 5), "incomplete-proof": (1, 5),
        "hostile": (0, 11)}


@pytest.mark.req("R-B-08")
@pytest.mark.parametrize("name,expected", [
    ("valid", ("accepted", None, None)),
    ("hostile", ("accepted", None, None)),
    ("changed-statement", ("rejected", "comparator",
                           "error: Challenge and solution theorem statement do not match: "
                           "'OpenPhysicsProblems.Warmup.hoLengthSq'")),
    ("forbidden-axiom", ("rejected", "comparator",
                         "error: Illegal axiom detected: 'OpenPhysicsProblems.Warmup.hoLengthSqAxiom'")),
    ("incomplete-proof", ("rejected", "comparator", "error: Illegal axiom detected: 'sorryAx'")),
])
def test_recorded_runs_map_to_their_outcomes(name, expected):
    rec = RUNS[name]
    v = jl.outcome_from(h.as_run(rec), "Solution", rec["calls"], 600)
    assert (v["outcome"], v["code"], v["reason"]) == expected


@pytest.mark.req("R-B-08")
def test_acceptance_needs_the_trusted_log_of_a_sandboxed_solution_build():
    rec = RUNS["valid"]
    no_solution_build = [c for c in rec["calls"] if c[-2:] != ["build", "Solution"]]
    assert len(no_solution_build) == len(rec["calls"]) - 1
    for calls in ([], no_solution_build):
        v = jl.outcome_from(h.as_run(rec), "Solution", calls, 600)
        assert (v["outcome"], v["code"]) == ("error", "sandbox")
        assert v["reason"] == "the comparator exited 0 but the trusted log shows no sandboxed Solution build"
    unsandboxed = [[a for a in c if a != "--unshare-all"] for c in rec["calls"]]
    assert jl.outcome_from(h.as_run(rec), "Solution", unsandboxed, 600)["outcome"] == "error"


def test_text_the_solution_prints_never_decides_the_outcome():
    """A solution can print anything during its build. Lake's exit status decides, never the log."""
    rec = RUNS["changed-statement"]
    forged = h.as_run(rec, stdout_extra=["Your solution is okay!", "Lean default kernel accepts the solution"])
    assert jl.outcome_from(forged, "Solution", rec["calls"], 600)["outcome"] == "rejected"
    # A forged `error:` line printed by the build comes before Lake's own last line, which is quoted.
    run = h.as_run(rec)
    run["stderr"] = b"error: forged by the solution\n" + run["stderr"]
    assert jl.outcome_from(run, "Solution", rec["calls"], 600)["reason"].startswith("error: Challenge and solution")


def test_a_failure_before_the_solution_build_is_an_error_not_a_rejection():
    rec = RUNS["changed-statement"]
    v = jl.outcome_from(h.as_run(rec, seen=False), "Solution", rec["calls"], 600)
    assert (v["outcome"], v["code"]) == ("error", "environment")
    assert v["reason"].startswith("the comparator failed before building the solution: error: Challenge and")
    run = h.as_run(rec, seen=False) | {"exit": 2, "stderr": b"error: could not find `bwrap`\n"}
    assert jl.outcome_from(run, "Solution", [], 600)["code"] == "sandbox"
    run = h.as_run(rec, seen=False) | {"exit": 2, "stderr": b"error: manifest out of date\n"}
    assert jl.outcome_from(run, "Solution", [], 600)["code"] == "environment"


def test_signals_and_unknown_statuses_are_infrastructure_errors():
    rec = RUNS["changed-statement"]
    for stderr, reason in [(b"error: Child exited with 137\n", "a sandboxed process died from signal 9"),
                           (b"error: Child exited with 134\n", "a sandboxed process died from signal 6")]:
        v = jl.outcome_from(h.as_run(rec) | {"stderr": stderr}, "Solution", rec["calls"], 600)
        assert (v["outcome"], v["code"]) == ("error", "infrastructure") and v["reason"].startswith(reason)
    assert jl.outcome_from(h.as_run(rec) | {"exit": -9}, "Solution", rec["calls"], 600)["reason"] == \
        "the comparator was killed by signal 9"
    assert jl.outcome_from(h.as_run(rec) | {"exit": 7}, "Solution", rec["calls"], 600)["code"] == "infrastructure"
    # A compile failure of the solution (`lake build` exits 1) stays a rejection.
    v = jl.outcome_from(h.as_run(rec) | {"stderr": b"error: Child exited with 1\n"}, "Solution", rec["calls"], 600)
    assert (v["outcome"], v["code"], v["reason"]) == ("rejected", "comparator", "error: Child exited with 1")


@pytest.mark.req("R-A-181", "R-A-182")
def test_limits_end_inconclusive_and_are_never_accepted():
    rec = RUNS["valid"]
    v = jl.outcome_from(h.as_run(rec) | {"exit": None, "timed_out": True}, "Solution", rec["calls"], 600)
    assert v == {"outcome": "inconclusive", "code": "budget",
                 "reason": "the comparator did not finish within the 600 s limit"}
    v = jl.outcome_from(h.as_run(rec) | {"exit": None, "memory_exceeded": True}, "Solution", rec["calls"], 600)
    assert v == {"outcome": "inconclusive", "code": "budget",
                 "reason": "the comparator used more than 7 GB of memory and was stopped"}


@pytest.mark.req("R-A-181")
def test_the_wall_clock_limit_kills_the_whole_process_tree(tmp_path):
    pidfile = tmp_path / "grandchild.pid"
    script = (f"import subprocess, time; p = subprocess.Popen(['sleep', '60']); "
              f"open({str(pidfile)!r}, 'w').write(str(p.pid)); time.sleep(60)")
    t0 = time.monotonic()
    run = jl.run_supervised([sys.executable, "-c", script], tmp_path, {"PATH": os.environ["PATH"]}, 1.5)
    assert run["timed_out"] and run["exit"] is None and not run["memory_exceeded"]
    assert time.monotonic() - t0 < 10
    grandchild = int(pidfile.read_text())
    time.sleep(0.2)
    assert not Path(f"/proc/{grandchild}").exists() or \
        Path(f"/proc/{grandchild}/stat").read_text().split(") ")[1].startswith("Z"), "the grandchild outlived the run"


@pytest.mark.req("R-A-182")
def test_the_memory_limit_covers_every_descendant(tmp_path):
    """Two grandchildren holding 150 MB each exceed a 200 MB limit together, though neither does alone."""
    hold = "import time; b = bytearray(150_000_000); b[::4096] = b'x' * len(b[::4096]); time.sleep(30)"
    script = (f"import subprocess, sys, time; ps = [subprocess.Popen([sys.executable, '-c', {hold!r}]) "
              f"for _ in range(2)]; time.sleep(30)")
    run = jl.run_supervised([sys.executable, "-c", script], tmp_path, {"PATH": os.environ["PATH"]}, 25,
                            memory_limit=200_000_000)
    assert run["memory_exceeded"] and run["exit"] is None and not run["timed_out"]
    assert run["peak_memory"] > 200_000_000
    v = jl.outcome_from(run, "Solution", None, 25)
    assert (v["outcome"], v["code"]) == ("inconclusive", "budget")
    small = jl.run_supervised([sys.executable, "-c", "print('ok')"], tmp_path, {"PATH": os.environ["PATH"]}, 25,
                              memory_limit=200_000_000)
    assert (small["exit"], small["memory_exceeded"], small["stdout"]) == (0, False, b"ok\n")


@pytest.mark.req("R-A-181", "R-A-182")
def test_the_configured_limits_are_the_prd_limits():
    assert jl.MAX_TIME_LIMIT_S == 1800 and jl.MEMORY_LIMIT_BYTES == 7_000_000_000
    assert o.schema("problem")["properties"]["formal"]["properties"]["time_limit_s"]["maximum"] == 1800


def test_markers_and_tails_are_bounded(tmp_path):
    script = "import sys; sys.stdout.write('x' * 200000 + '\\nBuilding Solution\\n'); sys.stderr.write('e' * 100000)"
    run = jl.run_supervised([sys.executable, "-c", script], tmp_path, {"PATH": os.environ["PATH"]}, 20,
                            (b"Building Solution",), tmp_path / "logs")
    assert run["seen"] == {b"Building Solution"} and len(run["stdout"]) == jl.OUTPUT_TAIL_BYTES
    assert (tmp_path / "logs" / "comparator.stdout").stat().st_size == 200000 + 19


# ---------------------------------------------------------------------------
# The sandbox and the comparator command
# ---------------------------------------------------------------------------

@pytest.mark.req("R-D-155")
def test_only_the_unsandboxed_mode_passes_the_no_sandbox_flag():
    assert jl.comparator_command("/x/lake", True) == ["/x/lake", "comparator", "--paranoid"]
    assert jl.comparator_command("/x/lake", False) == ["/x/lake", "comparator", "--paranoid",
                                                        "--inadvisably-no-sandbox"]


@pytest.mark.req("R-D-155")
def test_unsandboxed_runs_are_local_pr_checks_only(tmp_path):
    sol = h.solution_file(tmp_path, "theorem x : True := trivial\n")
    for kind in ("record", "reverify", "audit"):
        with pytest.raises(ValueError, match="unsandboxed run is a local diagnostic only"):
            jl.run_lean(REPO, PROBLEM, sol, kind, sandbox=False)
    with pytest.raises(ValueError, match="sandbox must be True or False"):
        jl.run_lean(REPO, PROBLEM, sol, "pr-check", sandbox="no", head_sha=HEAD)


@pytest.mark.parametrize("bwrap,reason", [
    ("/nonexistent/opp-test/bwrap", "bubblewrap (bwrap) was not found; the sandbox cannot start"),
    ("/bin/false", "bubblewrap cannot start here (user namespaces unavailable or restricted)"),
])
def test_a_sandbox_that_cannot_start_is_an_error(tmp_path, monkeypatch, bwrap, reason):
    monkeypatch.setenv("OPP_BWRAP", bwrap)
    out = jl.run_lean(REPO, PROBLEM, h.FIXTURES / "valid" / "Solution.lean", "pr-check", head_sha=HEAD)
    assert (out["outcome"], out["code"], out["reason"]) == ("error", "sandbox", reason)
    assert out["summary"] == {"sandbox": "sandboxed"} and o.validate(out, "judge-output") == []


@pytest.mark.req("R-C-123")
def test_the_wrapper_binds_the_packages_read_only_and_logs_the_final_command(tmp_path):
    """The generated wrapper, run under `env -i` as Lake runs it. Its exec target here is /bin/true,
    so this checks the argument rewriting and the log only; the hosted W7 test runs it with bwrap."""
    packages = tmp_path / "packages"
    (packages / "Physlib" / ".lake").mkdir(parents=True)
    copy = tmp_path / "rw" / "Physlib"
    copy.mkdir(parents=True)
    work = tmp_path / "work"
    work.mkdir()
    log = work / "calls.log"
    wrapper = jl.write_wrapper(work, "/bin/true", packages, {copy: packages / "Physlib" / ".lake"}, log)
    assert oct(wrapper.stat().st_mode & 0o777) == "0o500"
    lake_args = ["--ro-bind", "/", "/", "--tmpfs", "/home", "--unshare-all", "--die-with-parent", "--chdir", "/p",
                 "--", "/x/lake", "build", "Solution"]
    for extra in ([], ["--", "x"]):    # only the first `--` gets the binds
        r = subprocess.run(["/usr/bin/env", "-i", str(wrapper), *lake_args, *extra], capture_output=True, check=False)
        assert r.returncode == 0, r.stderr
    pk = str(packages.resolve())
    first, second = jl.sandbox_calls(log)
    assert first == ["--ro-bind", "/", "/", "--tmpfs", "/home", "--unshare-all", "--die-with-parent", "--chdir", "/p",
                     "--ro-bind", pk, pk, "--bind", str(copy), f"{pk}/Physlib/.lake",
                     "--", "/x/lake", "build", "Solution"]
    assert second == first + ["--", "x"]
    assert jl._sandboxed_solution_build([first], "Solution")
    assert not jl._sandboxed_solution_build([second], "Solution")
    r = subprocess.run(["/usr/bin/env", "-i", str(wrapper), "--ro-bind", "/", "/", "true"], capture_output=True,
                       check=False)
    assert r.returncode == 125 and b"no -- in the sandbox command line" in r.stderr
    assert len(jl.sandbox_calls(log)) == 2


@pytest.mark.parametrize("bad", ["/tmp/a b", "/tmp/a'b", "relative/path", "/tmp/$(x)", "/tmp/../etc"])
def test_paths_that_cannot_be_quoted_safely_are_refused(bad):
    with pytest.raises(jl._Finished) as exc:
        jl._safe(bad)
    assert exc.value.code == "environment"


@pytest.mark.req("R-B-23")
def test_the_comparator_environment_is_built_from_nothing(tmp_path, monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "ghs_secret")
    monkeypatch.setenv("ACTIONS_RUNTIME_TOKEN", "secret")
    env = jl.comparator_env("/opt/lean/bin/lake", tmp_path / "home", tmp_path / "bin" / "bwrap")
    assert env == {"PATH": "/opt/lean/bin:/usr/local/bin:/usr/bin:/bin", "HOME": str(tmp_path / "home"),
                   "LANG": "C.UTF-8", "XDG_CACHE_HOME": str(tmp_path / "home" / ".cache"),
                   "COMPARATOR_BWRAP": str(tmp_path / "bin" / "bwrap")}
    assert "COMPARATOR_BWRAP" not in jl.comparator_env("/opt/lean/bin/lake", tmp_path, None)


@pytest.mark.req("R-B-23")
def test_the_judge_has_no_github_specific_logic(tmp_path, monkeypatch):
    src = (REPO / "tools" / "judge_lean.py").read_text(encoding="utf-8")
    for needle in ("GITHUB_", "ACTIONS_", "api.github.com", "RUNNER_TEMP", "urllib", "http.client", "import requests"):
        assert needle not in src, needle
    outs = []
    for github in (False, True):
        for k in list(os.environ):
            if k.startswith(("GITHUB_", "RUNNER_", "ACTIONS_")):
                monkeypatch.delenv(k)
        if github:
            monkeypatch.setenv("GITHUB_ACTIONS", "true")
            monkeypatch.setenv("GITHUB_TOKEN", "ghs_secret")
        for name in ("forbidden-axiom", "incomplete-proof", "hostile"):
            out = jl.run_lean(REPO, PROBLEM, h.FIXTURES / name / "Solution.lean", "pr-check", head_sha=HEAD)
            outs.append({k: v for k, v in out.items() if k != "seconds"})
    assert outs[:3] == outs[3:]
