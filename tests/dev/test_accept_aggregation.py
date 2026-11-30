"""R-E-90: how the acceptance runner (tools/dev/accept.py) aggregates check statuses.

The real `accept.main` runs over the real inventory (every check id, title and `where`), with each
check's body replaced by one that executes a real command through `ctx.sh` (so a PASS has evidence)
and returns the status under test. `_load_implementations` is disabled so the real checks are not
swapped back in, and the subject id (a hash of every tracked file) is computed once, not per run.
Nothing is written (`--no-write`).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "dev"))
import accept  # noqa: E402

IDS = [c.id for c in accept.CHECKS]


@pytest.fixture
def run_all(monkeypatch, capsys):
    subject = accept.subject_id()
    monkeypatch.setattr(accept, "_load_implementations", lambda: None)
    monkeypatch.setattr(accept, "subject_id", lambda: subject)
    original = list(accept.CHECKS)

    def go(statuses: dict[str, str], evidence: bool = True) -> tuple[int, str, dict[str, str]]:
        def body(cid):
            def run(ctx):
                if evidence:
                    ctx.sh(["git", "--version"])
                return accept.Outcome(statuses.get(cid, accept.PASS), f"stub status for {cid}")
            return run
        monkeypatch.setattr(accept, "CHECKS", [accept.Check(c.id, c.title, c.where, body(c.id)) for c in original])
        capsys.readouterr()
        code = accept.main(["--all", "--no-write"])
        out = capsys.readouterr().out.splitlines()
        shown = {line.split()[0]: line.split()[1] for line in out
                 if line.split() and line.split()[0] in IDS and len(line.split()) > 1}
        return code, out[-1], shown
    return go


def test_the_inventory_has_the_checks_the_closed_lists_name():
    brief = (REPO / "docs" / "BUILD_BRIEF.md").read_text(encoding="utf-8")
    table = re.findall(r"^\| ([NCWIS]\d+) \|", brief, re.MULTILINE)
    assert len(IDS) == len(set(IDS)) and set(IDS) == set(table), sorted(set(IDS) ^ set(table))
    assert set(accept.HUMAN_ALLOWED) == {"W9", "W10"} and set(accept.FALLBACK_ALLOWED) == {"W7"}
    assert {"W7", "W9", "W10"} <= set(IDS)


@pytest.mark.req("R-E-90")
def test_w7_at_fallback_with_everything_else_pass_gives_acceptance_pass(run_all):
    code, last, shown = run_all({"W7": accept.FALLBACK})
    assert (code, last) == (0, "ACCEPTANCE: PASS")
    assert shown["W7"] == "FALLBACK" and all(s == "PASS" for cid, s in shown.items() if cid != "W7")
    assert set(shown) == set(IDS)


def test_everything_pass_gives_acceptance_pass(run_all):
    assert run_all({})[:2] == (0, "ACCEPTANCE: PASS")


@pytest.mark.req("R-E-90")
@pytest.mark.parametrize("status", ["FAIL", "NOT-RUN"])
def test_any_fail_or_not_run_gives_a_non_pass_result(run_all, status):
    for cid in IDS:
        code, last, shown = run_all({cid: status, "W7": accept.FALLBACK} if cid != "W7" else {cid: status})
        assert (code, last) == (1, "ACCEPTANCE: FAIL"), cid
        assert shown[cid] == status, cid


@pytest.mark.req("R-E-90")
def test_human_is_allowed_only_for_w9_and_w10(run_all):
    for cid in IDS:
        code, last, shown = run_all({cid: accept.HUMAN})
        if cid in ("W9", "W10"):
            assert (code, last, shown[cid]) == (0, "ACCEPTANCE: PASS", "HUMAN"), cid
        else:
            assert (code, last, shown[cid]) == (1, "ACCEPTANCE: FAIL", "FAIL"), cid
    code, last, shown = run_all({"W9": accept.HUMAN, "W10": accept.HUMAN, "W7": accept.FALLBACK})
    assert (code, last) == (0, "ACCEPTANCE: PASS")


def test_fallback_is_allowed_only_for_w7(run_all):
    for cid in IDS:
        code, last, shown = run_all({cid: accept.FALLBACK})
        expected = (0, "ACCEPTANCE: PASS", "FALLBACK") if cid == "W7" else (1, "ACCEPTANCE: FAIL", "FAIL")
        assert (code, last, shown[cid]) == expected, cid


def test_a_pass_without_evidence_is_a_fail(run_all):
    code, last, shown = run_all({}, evidence=False)
    assert (code, last) == (1, "ACCEPTANCE: FAIL")
    assert set(shown.values()) == {"FAIL"}


def test_a_crashing_check_is_a_failing_check(run_all, monkeypatch):
    original = list(accept.CHECKS)

    def boom(ctx):
        raise RuntimeError("check body crashed")
    _code, last, _ = run_all({})
    assert last == "ACCEPTANCE: PASS"
    monkeypatch.setattr(accept, "CHECKS", [accept.Check(c.id, c.title, c.where, boom) for c in original])
    monkeypatch.setattr(accept, "_load_implementations", lambda: None)
    assert accept.main(["--all", "--no-write"]) == 1
