"""RT-04 (goal 4): on a review or non-judge label event, the verdict reuses an earlier lean-judge
success without binding that run to the current base.

`ci.earlier_lean_report` checks the earlier run's workflow path, event, head SHA, PR number (only when
the API lists one: fork runs list none), and that its gate artifact names this PR, head, problem, path
and file hash. It never compares the earlier gate's `base_sha` with the current one, and never looks at
the base branch of the listed PR. For `pull_request` runs, GitHub takes the workflow file from the
merge with the base branch, and check-pr runs the tools of `base.sha`. A PR opened against another
upstream branch (a `slice/*` or `spike/*` branch with an older check-pr.yml or tools), judged there,
then retargeted to main keeps its head SHA and number, so that run's artifacts authorize the verdict
on main. No upstream branch in the repository today has a check-pr.yml whose lean-judge passes a
solution main would reject (slice/workflows is an ancestor of main whose lean-judge always fails), so
this is latent. The record workflow re-judges on main, so no record follows from it.

Expected: an earlier run counts only when its gate ran on the same base as the current gate (or on a
commit of main the current base contains).
"""
from __future__ import annotations

import pytest
from ci_helpers import check_run
from test_verdict import (FORMAL_NEEDS, HEAD, gate_doc, lean_api, lean_report, needs_of,  # noqa: F401
                          numeric_report, run_verdict)

OTHER_BASE = "4" * 40      # the tip of another upstream branch, not a commit of main


def _earlier_run_on(numeric_report, base_sha: str, base_ref: str):
    rep = lean_report(numeric_report)
    current_gate = gate_doc(rep, route="solution-formal")             # base_sha "3" * 40: main
    earlier_gate = dict(current_gate, base_sha=base_sha)
    run = dict(check_run(4001, HEAD, "2026-11-20T10:00:00Z"),
               pull_requests=[{"number": 7, "base": {"ref": base_ref, "sha": base_sha}}])
    return current_gate, lean_api(rep, gate=earlier_gate, run=run)


def test_control_an_earlier_run_on_the_same_base_counts(tmp_path, numeric_report):
    gate, api = _earlier_run_on(numeric_report, "3" * 40, "main")
    rc, text = run_verdict(tmp_path, gate, {}, needs_of(FORMAL_NEEDS), event="pull_request_review",
                           action="submitted", api=api)
    assert rc == 0, text


@pytest.mark.xfail(strict=True, reason="RT-04 open")
def test_an_earlier_run_against_another_base_branch_never_counts(tmp_path, numeric_report):
    gate, api = _earlier_run_on(numeric_report, OTHER_BASE, "slice/old")
    rc, text = run_verdict(tmp_path, gate, {}, needs_of(FORMAL_NEEDS), event="pull_request_review",
                           action="submitted", api=api)
    assert rc == 1 and "**FAIL**" in text, text
