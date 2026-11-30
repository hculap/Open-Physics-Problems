"""S1 (BUILD_BRIEF section 6): the site builds from stored records with the judges
unavailable, starts no verifier, Lean or uv process, and finishes in under 5 minutes.

The build runs as the CLI does in CI, `uv run tools/build_site.py`, in a child process whose
interpreter loads tests/site/s1_blocker/sitecustomize.py through PYTHONPATH: judge modules
cannot be imported there and every process start is logged. A positive control shows the
harness refuses a judge module that exists on disk, under the same `uv run` environment.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

import fixture_data as fd
import pytest

pytestmark = pytest.mark.S1

REPO = Path(__file__).resolve().parents[2]
HARNESS = Path(__file__).resolve().parent / "s1_blocker"
LIMIT_S = 300
FORBIDDEN = re.compile(r"(^|/)(python[0-9.]*|uv|uvx|lean|lake|elan|leanchecker|comparator|node|npm|npx|sh|bash)$")


def _uv() -> str:
    uv = shutil.which("uv")
    assert uv, "S1 runs the builder with `uv run`; uv must be on PATH"
    return uv


def _env(log: Path) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k not in ("VIRTUAL_ENV", "PYTHONPATH", "PYTHONSTARTUP")}
    env["PYTHONPATH"] = str(HARNESS)
    env["OPP_S1_LOG"] = str(log)
    return env


def _events(log: Path) -> list[dict]:
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]


def _run_build(main: Path, index: Path, out: Path, log: Path) -> tuple[subprocess.CompletedProcess, float]:
    argv = [_uv(), "run", "tools/build_site.py", "--main", str(main), "--index", str(index), "--out", str(out),
            "--base-url", "https://example.invalid/s1/"]
    t0 = time.monotonic()
    proc = subprocess.run(argv, cwd=REPO, env=_env(log), capture_output=True, text=True, timeout=LIMIT_S + 60)
    return proc, time.monotonic() - t0


def _assert_ran_no_judge(events: list[dict]) -> None:
    starts = [e for e in events if e["event"] not in ("harness-active", "blocked-import")]
    for e in starts:
        exe = str(e.get("executable") or e.get("command") or "")
        argv = e.get("argv") or []
        assert not FORBIDDEN.search(exe), e
        assert argv and argv[0] == "git" and "rev-parse" in argv, f"unexpected process start: {e}"
    assert not [e for e in events if e["event"] == "blocked-import"], "the build tried to import a judge module"


def test_positive_control_the_harness_refuses_a_judge_module(tmp_path):
    """Same PEP 723 environment as the builder: the probe carries build_site.py's script header."""
    header = re.search(r"(?ms)^# /// script\n.*?^# ///\n", (REPO / "tools/build_site.py").read_text()).group(0)
    probe = tmp_path / "probe.py"
    probe.write_text(header + (HARNESS / "probe.py").read_text(encoding="utf-8"), encoding="utf-8")
    log = tmp_path / "probe.log"
    proc = subprocess.run([_uv(), "run", str(probe), str(REPO / "tools")], cwd=REPO, env=_env(log),
                          capture_output=True, text=True, timeout=600)
    assert proc.returncode == 3, proc.stdout + proc.stderr
    assert "judge_numeric.py on disk: True" in proc.stdout
    assert "refused: S1 blocker: judge_numeric is unavailable in this build" in proc.stdout
    events = _events(log)
    assert events[0]["event"] == "harness-active"
    assert {"event": "blocked-import", "module": "judge_numeric"} in events


@pytest.mark.req("R-A-57", "R-B-25", "R-B-26", "R-B-79", "R-C-30", "R-D-01", "R-D-85", "R-F-104", "R-F-105")
def test_build_from_the_fixture_records_with_judges_unavailable(rich, tmp_path):
    """The git fixture main (HEAD checked against the index) plus the committed index."""
    log = tmp_path / "s1.log"
    out = tmp_path / "out"
    proc, seconds = _run_build(rich[0], fd.DATA, out, log)
    assert proc.returncode == 0, proc.stderr
    print(f"\nS1 fixture build: {seconds:.1f} s wall clock; {proc.stdout.strip()}")
    assert seconds < LIMIT_S
    events = _events(log)
    active = [e for e in events if e["event"] == "harness-active"]
    assert len(active) == 1 and active[0]["argv"][0] == "tools/build_site.py", active
    _assert_ran_no_judge(events)
    # git rev-parse is the only process, and it ran: the HEAD check was not skipped.
    assert any(e["event"] == "subprocess.Popen" and "HEAD" in e["argv"] for e in events)
    assert (out / "index.html").is_file() and (out / "p/fixture-alpha/a-0001/index.html").is_file()


@pytest.mark.req("R-A-57", "R-B-26", "R-D-85", "R-F-104")
def test_scaled_build_finishes_in_under_five_minutes(rich, tmp_path):
    """A plain tree (no .git) with 20 synthetic families of 25 instances, 5 results each, on top
    of the fixture, judges still unavailable. Build cost grows with the square of the instances
    per family (oppcore.spec_manifest re-reads problem.yaml per instance), so the size is spread
    over families; one family of hundreds of instances was not measured."""
    main = fd.plain_copy(rich[0], tmp_path / "main")
    index = Path(shutil.copytree(fd.DATA, tmp_path / "index"))
    added = fd.scale(main, index, families=20, per_family=25)
    assert added == 500
    log = tmp_path / "s1.log"
    out = tmp_path / "out"
    proc, seconds = _run_build(main, index, out, log)
    assert proc.returncode == 0, proc.stderr
    pages = sum(1 for _ in out.rglob("*.html"))
    print(f"\nS1 scaled build: {pages} pages, {seconds:.1f} s wall clock (limit {LIMIT_S} s)")
    assert pages > 500
    assert seconds < LIMIT_S
    events = _events(log)
    starts = [e for e in events if e["event"] not in ("harness-active", "blocked-import")]
    assert starts == [], f"a plain tree needs no process at all: {starts}"
    assert not [e for e in events if e["event"] == "blocked-import"]
