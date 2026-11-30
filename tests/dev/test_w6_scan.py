"""The W6 scanner itself: a safe workflow passes, and each rule catches its violation."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "dev" / "checks"))
import w6  # noqa: E402

SHA = "3d3c42e5aac5ba805825da76410c181273ba90b1"
UV = "1db35dd8eee11c5894872e0b383ae6c406cf738d"

GOOD = f"""
name: check-pr
on:
  pull_request:
    types: [opened, synchronize, reopened, labeled]
permissions: {{}}
concurrency:
  group: check-pr-${{{{ github.event.pull_request.number }}}}
  cancel-in-progress: true
jobs:
  gate:
    runs-on: ubuntu-24.04
    timeout-minutes: 5
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@{SHA}
        with:
          persist-credentials: false
      - uses: astral-sh/setup-uv@{UV}
        with:
          enable-cache: false
      - name: gate
        env:
          HEAD_SHA: ${{{{ github.event.pull_request.head.sha }}}}
        run: uv run tools/ci.py gate --head "$HEAD_SHA"
  numeric-judge:
    needs: gate
    runs-on: ubuntu-24.04
    timeout-minutes: 20
    permissions:
      contents: read
    steps:
      - run: uv run tools/judge_numeric.py selftest/n-0002 sol.json
  verdict:
    if: always()
    needs: [gate, numeric-judge]
    runs-on: ubuntu-24.04
    timeout-minutes: 5
    permissions: {{}}
    steps:
      - run: uv run tools/ci.py verdict
"""

GOOD_RECORD = f"""
name: record
on:
  push:
    branches: [main]
permissions: {{}}
jobs:
  judge:
    runs-on: ubuntu-24.04
    timeout-minutes: 30
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@{SHA}
      - run: uv run tools/judge_numeric.py x y
  write:
    needs: judge
    runs-on: ubuntu-24.04
    timeout-minutes: 10
    permissions:
      contents: write
    steps:
      - run: uv run tools/ci.py write-records
  publish:
    needs: write
    permissions:
      contents: read
    uses: ./.github/workflows/build-deploy.yml
    with:
      main_sha: abc
"""


def rules(text: str) -> set[str]:
    return {v.rule for v in w6.scan_text(text, "t.yml")}


@pytest.mark.W6
def test_good_workflows_pass():
    assert w6.scan_text(GOOD, "check-pr.yml") == []
    assert w6.scan_text(GOOD_RECORD, "record.yml") == []


@pytest.mark.W6
@pytest.mark.parametrize("old,new,rule", [
    ("permissions: {}\nconcurrency", "concurrency", "R1"),
    ("    permissions: {}\n    steps:\n      - run: uv run tools/ci.py verdict", "    steps:\n      - run: uv run tools/ci.py verdict", "R1"),
    ("on:\n  pull_request:", "on:\n  pull_request_target:", "R2"),
    (f"actions/checkout@{SHA}", "actions/checkout@v4", "R3"),
    (f"actions/checkout@{SHA}", f"actions/checkout@{SHA[:12]}", "R3"),
    ('run: uv run tools/ci.py gate --head "$HEAD_SHA"', "run: uv run tools/ci.py gate --title '${{ github.event.pull_request.title }}'", "R4"),
    ("    permissions:\n      contents: read\n    steps:\n      - run: uv run tools/judge_numeric.py",
     "    permissions:\n      contents: write\n    steps:\n      - run: uv run tools/judge_numeric.py", "R5"),
    ("      - run: uv run tools/judge_numeric.py selftest/n-0002 sol.json",
     "      - run: uv run tools/judge_numeric.py selftest/n-0002 sol.json\n        env:\n          T: ${{ secrets.NETLIFY_AUTH_TOKEN }}", "R5"),
    ("    timeout-minutes: 20\n", "", "R7"),
    ("runs-on: ubuntu-24.04\n    timeout-minutes: 20", "runs-on: ubuntu-latest\n    timeout-minutes: 20", "R7"),
    ("      - run: uv run tools/ci.py verdict", "      - run: gh pr merge --auto --squash 1", "R8"),
    ("enable-cache: false", "enable-cache: true", "R10"),
])
def test_each_rule_bites(old, new, rule):
    assert old in GOOD, old
    assert rule in rules(GOOD.replace(old, new, 1))


@pytest.mark.W6
def test_record_write_job_must_not_run_judge():
    bad = GOOD_RECORD.replace("uv run tools/ci.py write-records", "uv run tools/judge_numeric.py a b")
    assert "R6" in rules(bad)


@pytest.mark.W6
def test_reusable_call_must_be_local_and_lean_must_be_paranoid():
    assert "R3" in rules(GOOD_RECORD.replace("./.github/workflows/build-deploy.yml", "evil/repo/.github/workflows/x.yml@main"))
    lean = GOOD.replace("uv run tools/judge_numeric.py selftest/n-0002 sol.json", "lake comparator")
    assert "R9" in rules(lean)
    assert "R9" in rules(GOOD.replace("uv run tools/judge_numeric.py selftest/n-0002 sol.json",
                                      "lake comparator --paranoid --inadvisably-no-sandbox"))
    assert "R9" not in rules(GOOD.replace("uv run tools/judge_numeric.py selftest/n-0002 sol.json", "lake comparator --paranoid"))


@pytest.mark.W6
def test_workflow_run_and_write_all_rejected():
    assert "R2" in rules(GOOD.replace("on:\n  pull_request:", "on:\n  workflow_run:"))
    assert "R1" in rules(GOOD_RECORD.replace("permissions: {}\njobs", "permissions: write-all\njobs"))
    assert "R5" in rules(GOOD.replace("    permissions: {}\n    steps:\n      - run: uv run tools/ci.py verdict",
                                      "    permissions:\n      pull-requests: write\n    steps:\n      - run: uv run tools/ci.py verdict"))


@pytest.mark.W6
def test_push_judge_job_may_not_use_cache():
    cached = GOOD_RECORD.replace("      - run: uv run tools/judge_numeric.py x y",
                                 "      - uses: actions/cache/restore@" + SHA + "\n      - run: uv run tools/judge_numeric.py x y")
    assert "R11" in rules(cached)
    uv = GOOD_RECORD.replace("      - run: uv run tools/judge_numeric.py x y",
                             "      - uses: astral-sh/setup-uv@" + UV + "\n      - run: uv run tools/judge_numeric.py x y")
    assert "R11" in rules(uv)


@pytest.mark.W6
def test_executing_job_action_allowlist():
    py = GOOD_RECORD.replace("      - run: uv run tools/judge_numeric.py x y",
                             "      - uses: actions/setup-python@" + SHA + "\n        with:\n          cache: pip\n      - run: uv run tools/judge_numeric.py x y")
    assert "R11" in rules(py)
    lean = GOOD.replace("      - run: uv run tools/judge_numeric.py selftest/n-0002 sol.json",
                        "      - uses: leanprover/lean-action@" + SHA + "\n      - run: lake comparator --paranoid")
    assert "R11" in rules(lean)


@pytest.mark.W6
def test_caches_and_local_actions_are_banned_in_every_job():
    write_cache = GOOD_RECORD.replace("      - run: uv run tools/ci.py write-records",
                                      "      - uses: actions/cache/restore@" + SHA + "\n      - run: uv run tools/ci.py write-records")
    assert write_cache != GOOD_RECORD
    assert "R11" in rules(write_cache)
    local = GOOD.replace("      - run: uv run tools/ci.py verdict", "      - uses: ./.github/actions/restore-lake\n      - run: uv run tools/ci.py verdict")
    assert "R11" in rules(local)
    uv_default = GOOD_RECORD.replace("      - run: uv run tools/judge_numeric.py x y",
                                     "      - uses: astral-sh/setup-uv@" + UV + "\n      - run: uv run tools/judge_numeric.py x y")
    assert "R11" in rules(uv_default)


@pytest.mark.W6
def test_targets_download_marks_a_job_as_executing_and_cross_run_download_is_banned():
    plan_like = GOOD_RECORD.replace("  judge:", "  reference:").replace(
        "      - run: uv run tools/judge_numeric.py x y",
        "      - uses: actions/download-artifact@" + SHA + "\n        with:\n          name: targets\n          run-id: 1\n"
        "          github-token: x\n      - run: uv run tools/ci.py reference-judge")
    assert "R11" in rules(plan_like)


def _step(uses_line: str, with_lines: str = "") -> str:
    """GOOD_RECORD with one extra step in the write job (holds contents: write)."""
    step = f"      - {uses_line}\n" + "".join(f"          {l}\n" for l in with_lines.splitlines() if l)
    if with_lines:
        step = f"      - {uses_line}\n        with:\n" + "".join(f"          {l}\n" for l in with_lines.splitlines() if l)
    return GOOD_RECORD.replace("      - run: uv run tools/ci.py write-records", step + "      - run: uv run tools/ci.py write-records")


@pytest.mark.W6
@pytest.mark.parametrize("uses,with_", [
    (f"uses: docker/build-push-action@{SHA}", "cache-from: type=gha\ncache-to: type=gha"),
    (f"uses: actions/setup-go@{SHA}", ""),
    (f"uses: leanprover/lean-action@{SHA}", ""),
    (f"uses: Actions/cache/restore@{SHA}", "path: x\nkey: k"),
    (f"uses: Astral-sh/setup-uv@{UV}", ""),
    (f"uses: astral-sh/setup-uv@{UV}", "Enable-Cache: true"),
    (f"uses: actions/download-artifact@{SHA}", "pattern: targets*"),
    (f"uses: actions/download-artifact@{SHA}", "Name: x\nRun-Id: 1\nGitHub-Token: t"),
    ("run: gh run download 123 -n targets", ""),
    ("run: curl -sL https://api.github.com/repos/o/r/actions/runs/1/artifacts", ""),
])
def test_allowlist_catches_rereview_3_bypasses(uses, with_):
    text = _step(uses, with_)
    assert text != GOOD_RECORD
    assert "R11" in rules(text) or "R5" in rules(text), rules(text)


@pytest.mark.W6
def test_unnamed_download_counts_as_targets_and_makes_a_write_job_executing():
    text = _step(f"uses: actions/download-artifact@{SHA}", "path: in")
    assert "R5" in rules(text)
    named = _step(f"uses: actions/download-artifact@{SHA}", "name: numeric-reports\npath: in")
    assert rules(named) == set(), rules(named)


@pytest.mark.W6
def test_r9_ignores_labels_and_checks_lake_command_lines():
    label = GOOD.replace("      - run: uv run tools/ci.py verdict",
                         '      - run: check "comparator ran with no --inadvisably-no-sandbox" test -z "$X"\n      - run: uv run tools/ci.py verdict')
    assert "R9" not in rules(label)
    flagged = GOOD.replace("      - run: uv run tools/ci.py verdict",
                           "      - run: cd formal && lake env lake comparator --inadvisably-no-sandbox c.json\n      - run: uv run tools/ci.py verdict")
    assert "R9" in rules(flagged)
