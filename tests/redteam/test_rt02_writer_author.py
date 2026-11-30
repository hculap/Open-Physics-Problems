"""RT-02 (goal 3): the record writer credits the login in the solution path without checking it
against the merged PR's author.

`submission_origin` reads the merged PR and computes `pr_author`, but `build_writes` never uses it:
`submission.author` is the path login. The gate is the only place where "path login equals the PR
author" is enforced (RULES 3.1). A file that reaches main without that gate check (a PR whose
`verdict` was forced green by a reviewed workflow change, a gate bug, a protection change) is
credited to whoever's login is in the path, and the record says so permanently on the append-only
`records` branch. Expected: the writer refuses to credit a path login that is not the merged PR's
author (writes no record for that target, or fails the job), as the trusted second check.
"""
from __future__ import annotations

import json

import pytest
from ci_helpers import pr_obj, summary_text
from test_records import PR_N, Pipeline


def _write_with_pr_author(tmp_path, author: str):
    pl = Pipeline(tmp_path)              # the solution path names alice
    plan_out, _ = pl.plan()
    rdir = pl.judge(plan_out)
    api = pl.api()
    pull = pr_obj(PR_N, author, pl.pr_head, merged_at="2026-11-24T12:00:00Z", merge_commit_sha=pl.merge_sha,
                  merged_by="hculap")
    api.on("GET", f"/commits/{pl.merge_sha}/pulls", [pull])
    api.on("GET", f"/pulls/{PR_N}", pull)
    rc, env, _ = pl.write(plan_out, rdir, api=api)
    records = [json.loads(b) for b in pl.records().values()]
    credited = [r["submission"]["author"] for r in records
                if isinstance(r, dict) and r.get("contract") == "opp-record/1" and r.get("submission")]
    return rc, credited, summary_text(env)


def test_control_the_pr_author_is_credited_when_it_matches_the_path(tmp_path):
    rc, credited, text = _write_with_pr_author(tmp_path, "alice")
    assert rc == 0, text
    assert credited == ["alice"]


@pytest.mark.xfail(strict=True, reason="RT-02 open")
def test_a_path_login_that_is_not_the_pr_author_is_never_credited(tmp_path):
    rc, credited, _ = _write_with_pr_author(tmp_path, "mallory")
    # PR #12 was opened by mallory; the path says alice. No record may credit alice for it.
    assert "alice" not in credited
