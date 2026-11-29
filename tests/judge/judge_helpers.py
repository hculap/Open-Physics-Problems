"""Helpers for the numeric judge tests: paths, a minimal family repository, process checks."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
for p in (REPO / "tools", REPO / "problems" / "thomson" / "tests", Path(__file__).resolve().parent):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import judge_numeric as jn
import oppcore as o
import thomson_cases as tc

__all__ = ["REPO", "SELFTEST", "jn", "o", "tc"]

SELFTEST = REPO / "problems" / "selftest"
# Every verifier run happens in a fresh directory with this prefix (the runner's staging copy).
STAGE = os.path.join(tempfile.gettempdir(), jn.STAGE_PREFIX)


def make_family_repo(root: Path, instances: dict[str, int], time_limit_s: int = 60,
                     max_solution_bytes: int = 200000, python: str = "3.12.15",
                     verifier_text: str | None = None) -> Path:
    """A repository holding only problems/selftest/{problem.yaml, schema.json, verifier.py}.
    The verifier is a symlink to the real self-test verifier (the runner reads its bytes and
    runs a copy) unless verifier_text gives other content."""
    fam = root / "problems" / "selftest"
    fam.mkdir(parents=True)
    (fam / "schema.json").write_bytes((SELFTEST / "schema.json").read_bytes())
    if verifier_text is None:
        (fam / "verifier.py").symlink_to(SELFTEST / "verifier.py")
    else:
        (fam / "verifier.py").write_text(verifier_text, encoding="utf-8")
    lines = [
        "id: selftest", 'title: "Pipeline self-test (test copy)"', "kind: record", "track: numeric",
        "objective: minimize", "assurance: certified", "fields: [electromagnetism]", "source: community",
        "difficulty: 1", "state: draft", "selftest: true", "version: 1", "verifier:", "  entry: verifier.py",
        f"  time_limit_s: {time_limit_s}", f"  max_solution_bytes: {max_solution_bytes}", f'  python: "{python}"',
        "comparison:", '  min_improvement: "1e-9"', 'references: ["Pipeline self-test (test copy)."]',
        "license: CC-BY-4.0", "instances:",
    ]
    for iid, n in instances.items():
        lines += [f"  - id: {iid}", f"    params: {{n: {n}}}", "    kind: record"]
    (fam / "problem.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return root


def solution_file(tmp: Path, problem: str, points, name: str = "solution.json") -> Path:
    return tc.write_solution(tmp / name, problem, points)


def raw_file(tmp: Path, data: bytes, name: str = "raw.json") -> Path:
    p = tmp / name
    p.write_bytes(data)
    return p


def check_output(out: dict) -> dict:
    """Every judge output validates, and no traceback ever appears in it."""
    assert o.validate(out, "judge-output") == [], o.validate(out, "judge-output")
    text = json.dumps(out)
    assert "Traceback" not in text and 'File "' not in text
    return out


def live_processes_mentioning(needle: str) -> list[int]:
    """PIDs whose command line contains needle (zombies have an empty command line)."""
    found = []
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit() or int(entry.name) == os.getpid():
            continue
        try:
            cmd = (entry / "cmdline").read_bytes().replace(b"\0", b" ").decode("utf-8", "replace")
        except OSError:
            continue
        if needle in cmd:
            found.append(int(entry.name))
    return found


def wait_until_gone(needle: str, seconds: float = 5.0) -> list[int]:
    deadline = time.monotonic() + seconds
    while True:
        left = live_processes_mentioning(needle)
        if not left or time.monotonic() > deadline:
            return left
        time.sleep(0.05)
