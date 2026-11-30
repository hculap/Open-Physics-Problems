"""Helpers for the Lean judge tests: paths, fixtures, the recorded spike run, temporary repositories."""
from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO / "tools") not in sys.path:
    sys.path.insert(0, str(REPO / "tools"))

import judge_lean as jl  # noqa: E402
import oppcore as o  # noqa: E402

__all__ = ["REPO", "FIXTURES", "PROBLEM", "THEOREM", "HEAD", "jl", "o"]

FIXTURES = REPO / "tests" / "lean"
PROBLEM = "selftest-lean/v1"
THEOREM = "OpenPhysicsProblems.Warmup.hoLengthSq"
# A pr-check names the PR revision; temporary repositories have no git HEAD of their own.
HEAD = "0123456789abcdef0123456789abcdef01234567"
HEADER = ("/- open-physics-problems\nproblem: selftest-lean@1\nagent: opp-judge-fixture\nmodel: none\n"
          "human_role: none\nderived_from: none\n-/\n")

SPIKE_LOG = REPO / "docs" / "build" / "evidence" / "spike-lean" / "run-46324481685.log.txt"
SPIKE_CASES = {  # step name in the recorded log -> fixture, in run order
    "Case 1, valid proof (expect exit 0)": "valid",
    "Case 2, changed statement (expect rejection)": "changed-statement",
    "Case 3, forbidden axiom (expect rejection)": "forbidden-axiom",
    "Case 4, incomplete proof (expect rejection)": "incomplete-proof",
    "Case 5, hostile build-time code (expect every attempt denied)": "hostile",
}


def fixture_bytes(name: str) -> bytes:
    return (FIXTURES / name / "Solution.lean").read_bytes()


def solution_file(tmp: Path, body: str, header: str = HEADER, name: str = "Solution.lean") -> Path:
    path = tmp / name
    path.write_bytes((header + body).encode("utf-8"))
    return path


def make_formal_repo(root: Path, **formal_overrides) -> Path:
    """A repository holding formal/ (the four environment files and the challenge) and the
    selftest-lean family, with `formal_overrides` applied to its `formal:` block."""
    (root / "formal").mkdir(parents=True)
    for name in ("lean-toolchain", "lake-manifest.json", "lakefile.toml", "comparator.json", "Challenge.lean"):
        shutil.copyfile(REPO / "formal" / name, root / "formal" / name)
    fam = root / "problems" / "selftest-lean"
    shutil.copytree(REPO / "problems" / "selftest-lean", fam, ignore=shutil.ignore_patterns("tests", "__pycache__"))
    if formal_overrides:
        text = (fam / "problem.yaml").read_text(encoding="utf-8")
        for key, value in formal_overrides.items():
            text, n = re.subn(rf"(?m)^  {key}: .*$", f"  {key}: {value}", text)
            assert n == 1, key
        (fam / "problem.yaml").write_text(text, encoding="utf-8")
    return root


def spike_runs() -> dict[str, dict]:
    """The five comparator runs of spike run 46324481685, as recorded in the committed log:
    exit status, the `error:` lines, whether Lake announced the Solution build, and the trusted
    wrapper's bwrap command lines (artifact bwrap-calls.log, 11 + 5 + 5 + 5 + 11 lines)."""
    if not SPIKE_LOG.is_file():
        raise AssertionError(f"the recorded spike log {SPIKE_LOG} is missing")
    lines = SPIKE_LOG.read_text(encoding="utf-8").splitlines()
    runs: dict[str, dict] = {}
    for line in lines:
        step, sep, rest = line.partition("\t")
        if not sep or step not in SPIKE_CASES:
            continue
        text = rest.lstrip("﻿").split(" ", 1)[1] if " " in rest else ""
        run = runs.setdefault(SPIKE_CASES[step], {"stdout": [], "stderr": [], "exit": None})
        m = re.fullmatch(r"case=\S+ exit=(\d+) seconds=\d+ bwrap_calls=(\d+)", text)
        if m:
            run["exit"], run["calls_count"] = int(m.group(1)), int(m.group(2))
        elif text.startswith("error: "):
            run["stderr"].append(text)
        else:
            run["stdout"].append(text)
    calls = [ln[len("bwrap-call:"):].split() for ln in lines if ln.startswith("bwrap-call:")]
    pos = 0
    for name in SPIKE_CASES.values():
        n = runs[name]["calls_count"]
        runs[name]["calls"] = calls[pos:pos + n]
        pos += n
    if pos != len(calls):
        raise AssertionError(f"the recorded log has {len(calls)} bwrap calls, the cases account for {pos}")
    return runs


def as_run(rec: dict, *, seen: bool | None = None, stdout_extra: list[str] = ()) -> dict:
    """A recorded run in the shape judge_lean.run_supervised returns."""
    out = rec["stdout"] + list(stdout_extra)
    building = "Building Solution" in out if seen is None else seen
    return {"exit": rec["exit"], "timed_out": False, "memory_exceeded": False, "peak_memory": 0,
            "stdout": "\n".join(out).encode(), "stderr": "\n".join(rec["stderr"]).encode() + b"\n",
            "seen": {b"Building Solution"} if building else set()}
