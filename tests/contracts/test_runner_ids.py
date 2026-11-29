"""RULES 11: judge code that can change an outcome is pinned by a fingerprint per runner id."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))
import oppcore as o  # noqa: E402


@pytest.mark.req("R-E-32")
@pytest.mark.parametrize("runner", sorted(o.RUNNER_FILES))
def test_runner_fingerprint_is_current(runner):
    pinned = json.loads((REPO / "contracts" / "runners.json").read_text())["runners"][runner]
    assert pinned["files"] == list(o.RUNNER_FILES[runner])
    assert o.runner_fingerprint(REPO, runner) == pinned["fingerprint"], (
        f"judge code for {runner} changed: bump the runner id in tools/oppcore.py (every spec_id of the "
        "track changes) or confirm in the PR that no outcome can change, then update contracts/runners.json")


def test_spec_manifest_names_the_runner():
    assert o.RUNNER_NUMERIC == "opp-judge-numeric/1" and o.RUNNER_LEAN == "opp-judge-lean/1"
