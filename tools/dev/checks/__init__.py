"""Acceptance check implementations (docs/BUILD_BRIEF.md section 6).

accept.py imports IMPLEMENTATIONS: check id -> callable(Ctx) -> Outcome. Every
implementation executes real commands through ctx.sh, so its result.md lists them.
"""
from __future__ import annotations

import re
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

import accept  # tools/dev/accept.py (on sys.path; accept.py runs as __main__, so fetch types from it)

REPO = Path(__file__).resolve().parents[3]
_DUR = re.compile(r" in \d+(\.\d+)?s( \([^)]*\))?")


def _types():
    import __main__
    mod = __main__ if hasattr(__main__, "Outcome") else accept
    return mod.Outcome, mod.PASS, mod.FAIL


def pytest_marker(ctx, marker: str, required: list[str], extra_paths: list[str] | None = None):
    """Run the tests carrying `marker`; PASS iff all pass and every required node-id substring was collected."""
    Outcome, PASS, FAIL = _types()
    with tempfile.TemporaryDirectory() as td:
        xml = Path(td) / "junit.xml"
        cmd = ["uv", "run", "pytest", "-m", marker, "-p", "no:cacheprovider", f"--junitxml={xml}", "-q"]
        cmd += extra_paths or []
        p = ctx.sh(cmd, timeout=1800)
        cases = []
        if xml.exists():
            for tc in ET.parse(xml).getroot().iter("testcase"):
                nid = f"{tc.get('classname')}::{tc.get('name')}"
                st = "PASS"
                for child in tc:
                    if child.tag in ("failure", "error"):
                        st = "FAIL"
                    elif child.tag == "skipped":
                        st = "SKIP"
                cases.append((nid, st))
    cases.sort()
    evidence = [f"{st} {nid}" for nid, st in cases]
    missing = [r for r in required if not any(r in nid for nid, _ in cases)]
    bad = [nid for nid, st in cases if st != "PASS"]
    if p.returncode != 0 or bad or missing or not cases:
        why = []
        if p.returncode != 0:
            why.append(f"pytest exit {p.returncode}")
        if bad:
            why.append(f"{len(bad)} not passing (a skip counts as failing)")
        if missing:
            why.append(f"required tests not collected: {missing}")
        if not cases:
            why.append("no tests collected")
        return Outcome(FAIL, "; ".join(why), evidence=evidence)
    return Outcome(PASS, f"{len(cases)} tests marked {marker} passed; {len(required)} required present",
                   evidence=evidence)


def check_w6(ctx):
    Outcome, PASS, FAIL = _types()
    wf = REPO / ".github" / "workflows"
    need = ["check-pr.yml", "record.yml", "build-deploy.yml", "audit.yml"]
    present = sorted(p.name for p in wf.glob("*.y*ml")) if wf.exists() else []
    scan = ctx.sh(["uv", "run", "tools/dev/checks/w6.py", ".github/workflows"])
    unit = pytest_marker(ctx, "W6", ["test_good_workflows_pass", "test_each_rule_bites",
                                     "test_record_write_job_must_not_run_judge"], ["tests/dev/test_w6_scan.py"])
    lines = [l for l in scan.stdout.decode().splitlines() if l.startswith(("scanned", "VIOLATION"))]
    evidence = lines + [f"scanner self-test: {e}" for e in unit.evidence]
    missing = [n for n in need if n not in present]
    if missing:
        return Outcome(FAIL, f"production workflows missing: {missing}", evidence=evidence)
    if scan.returncode != 0:
        return Outcome(FAIL, f"scanner found violations (exit {scan.returncode})", evidence=evidence)
    if unit.status != PASS:
        return Outcome(FAIL, f"scanner self-test failed: {unit.detail}", evidence=evidence)
    return Outcome(PASS, f"{len(present)} workflows scanned, 0 violations; scanner rules self-tested", evidence=evidence)


def check_i4(ctx):
    """Records are append-only: across the whole history of `records`, no file under
    records/ or specs/ was ever modified, deleted, renamed or had its type changed."""
    Outcome, PASS, FAIL = _types()
    f = ctx.sh(["git", "fetch", "-q", "origin", "+refs/heads/records:refs/remotes/origin/records"])
    if f.returncode != 0:
        return Outcome(FAIL, "the `records` branch does not exist on origin yet")
    bad = ctx.sh(["git", "log", "--no-renames", "--diff-filter=MDTUXB", "--name-status", "--format=commit %H",
                  "origin/records", "--", "records", "specs"])
    added = ctx.sh(["git", "log", "--no-renames", "--diff-filter=A", "--name-only", "--format=",
                    "origin/records", "--", "records", "specs"])
    count = ctx.sh(["git", "rev-list", "--count", "origin/records"])
    head = ctx.sh(["git", "rev-parse", "origin/records"])
    bad_lines = [l for l in bad.stdout.decode().splitlines() if l.strip()]
    adds = sorted({l for l in added.stdout.decode().splitlines() if l.strip()})
    evidence = [f"records head {head.stdout.decode().strip()}, {count.stdout.decode().strip()} commits",
                f"files ever added under records/ and specs/: {len(adds)}"] + [f"added {a}" for a in adds[:200]]
    evidence += [f"NON-ADD {l}" for l in bad_lines]
    if bad.returncode != 0 or added.returncode != 0:
        return Outcome(FAIL, "git log failed", evidence=evidence)
    if bad_lines:
        return Outcome(FAIL, f"{len(bad_lines)} non-additive changes under records/ or specs/", evidence=evidence)
    if not adds:
        return Outcome(FAIL, "no record or spec file on `records` yet", evidence=evidence)
    return Outcome(PASS, f"{len(adds)} files only ever added, none modified or deleted", evidence=evidence)


IMPLEMENTATIONS = {"W6": check_w6, "I4": check_i4}


# Numeric judge checks (brief section 6): the marked tests plus the node ids each check's text names.
NUMERIC_REQUIRED = {
    "N1": [f"test_exact_configuration_enclosure_contains_exact_energy[{n}]" for n in (2, 3, 4, 6)]
          + ["test_closed_forms_agree_with_the_independent_bracket_engine",
             "test_starter_example_accepted_with_the_exact_energy"],
    "N2": [f"test_invalid_objects_rejected_through_the_runner[{c}]"
           for c in ("wrong-count", "zero-vector", "exact-duplicate", "positive-multiple")]
          + ["test_same_direction_rejected_and_reason_names_both_points"],
    "N3": ["test_antipodal_pair_is_two_points", "test_antipodal_pair_inside_a_larger_configuration",
           "test_f2_close_pair_inconclusive_through_the_runner",
           "test_pair_below_the_last_rung_is_inconclusive_never_a_duplicate",
           "test_close_pair_accepted_at_a_higher_rung_through_the_runner"],
    "N4": [f"test_hostile_input_rejected_quickly_without_traceback[{c}]"
           for c in ("oversized", "10000-digit-literal", "NaN", "Infinity", "-Infinity", "deep-nesting",
                     "duplicate-keys", "invalid-utf8", "lone-surrogate")],
    "N5": ["test_same_input_gives_identical_bytes",
           "test_verifier_runs_with_network_off_and_read_only_filesystem_and_writes_nothing",
           "test_static_scan_finds_no_clock_randomness_environment_files_or_network"],
    "N7": ["test_mpmath_enclosure_overlaps_arb_and_both_contain_the_exact_value",
           "test_mpmath_cannot_separate_what_arb_leaves_inconclusive",
           "test_both_libraries_certify_a_ladder_step_case_on_the_same_rung"],
}
NUMERIC_PATHS = ["tests/judge", "problems/thomson/tests", "problems/selftest/tests"]


def _numeric(check_id):
    def run(ctx):
        return pytest_marker(ctx, check_id, NUMERIC_REQUIRED[check_id], NUMERIC_PATHS)
    run.__name__ = f"check_{check_id.lower()}"
    return run


IMPLEMENTATIONS.update({cid: _numeric(cid) for cid in NUMERIC_REQUIRED})


# Index checks (brief section 6). I2 and N6 are properties of the builder, shown by its tests on real
# git repositories. I1 adds a real rebuild from origin/main and origin/records.
INDEX_REQUIRED = {
    "I1": ["test_rebuilds_from_the_same_commits_are_byte_identical_and_name_both_commits",
           "test_f10_index_names_commits_and_is_reproducible"],
    "I2": ["test_review_order_does_not_change_credit", "test_f8_review_order_does_not_change_credit",
           "test_tie_break_lower_pr_number_then_smaller_submission_hash"],
    "N6": ["test_beats_the_recomputed_reference_not_the_published_value_platform_record_without_literature_claim",
           "test_results_just_inside_and_just_outside_the_margin"],
}
INDEX_PATHS = ["tests/index", "tests/contracts/test_step0_fixtures.py", "tests/fixtures/step0"]


def check_n6(ctx):
    return pytest_marker(ctx, "N6", INDEX_REQUIRED["N6"], INDEX_PATHS)


def check_i2(ctx):
    return pytest_marker(ctx, "I2", INDEX_REQUIRED["I2"], INDEX_PATHS)


def check_i1(ctx):
    """Unit evidence plus two real builds from the same origin/main and origin/records commits."""
    import json
    Outcome, PASS, FAIL = _types()
    unit = pytest_marker(ctx, "I1", INDEX_REQUIRED["I1"], INDEX_PATHS)
    evidence = [f"unit: {e}" for e in unit.evidence]
    if unit.status != PASS:
        return Outcome(FAIL, f"unit tests: {unit.detail}", evidence=evidence)
    f = ctx.sh(["git", "fetch", "-q", "origin", "+refs/heads/records:refs/remotes/origin/records",
                "+refs/heads/main:refs/remotes/origin/main"])
    if f.returncode != 0:
        return Outcome(FAIL, "the `records` branch does not exist on origin yet", evidence=evidence)
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        main, rec = td / "main", td / "records"
        for d, ref in ((main, "origin/main"), (rec, "origin/records")):
            w = ctx.sh(["git", "worktree", "add", "-q", "--detach", str(d), ref])
            if w.returncode != 0:
                return Outcome(FAIL, f"could not check out {ref}", evidence=evidence)
        try:
            outs = []
            for n in (1, 2):
                out = td / f"out{n}"
                b = ctx.sh(["uv", "run", "tools/build_index.py", "--main", str(main), "--records", str(rec),
                            "--out", str(out)], timeout=900)
                if b.returncode != 0:
                    return Outcome(FAIL, f"build {n} failed (exit {b.returncode})", evidence=evidence)
                outs.append({n_: (out / n_).read_bytes() for n_ in ("problems.json", "leaderboard.json", "feed.xml")})
            heads = {r: ctx.sh(["git", "rev-parse", r]).stdout.decode().strip() for r in ("origin/main", "origin/records")}
            lb = json.loads(outs[0]["leaderboard.json"])
            evidence += [f"main {heads['origin/main']}, records {heads['origin/records']}",
                         f"leaderboard names main_sha {lb.get('main_sha')}, records_sha {lb.get('records_sha')}"]
            evidence += [f"{k}: build 1 == build 2: {outs[0][k] == outs[1][k]} ({len(outs[0][k])} bytes)" for k in outs[0]]
            if outs[0] != outs[1]:
                return Outcome(FAIL, "two builds from the same commits differ", evidence=evidence)
            if lb.get("main_sha") != heads["origin/main"] or lb.get("records_sha") != heads["origin/records"]:
                return Outcome(FAIL, "the index does not name the commits it was built from", evidence=evidence)
        finally:
            for d in (main, rec):
                ctx.sh(["git", "worktree", "remove", "--force", str(d)])
    return Outcome(PASS, "unit tests pass; two real builds from origin/main and origin/records are byte-identical "
                         "and name both commits", evidence=evidence)


IMPLEMENTATIONS.update({"I1": check_i1, "I2": check_i2, "N6": check_n6})


def check_c1(ctx):
    """The solver loop from an empty directory (clone, list, show, get, new, verify 0/1/2/3, check-pr)."""
    return pytest_marker(ctx, "C1", ["test_solver_loop_from_an_empty_directory",
                                     "test_check_pr_exit_code_reports_a_failing_gate"], ["tests/cli"])


IMPLEMENTATIONS.update({"C1": check_c1})


def check_n8(ctx):
    """Each baseline value is fetched again from its source URL and matches (live), plus the tool's
    own tests; then the live verifier is run directly so its output is the evidence."""
    Outcome, PASS, FAIL = _types()
    unit = pytest_marker(ctx, "N8", ["test_live_verify_matches_every_published_value",
                                     "test_verify_fails_when_one_digit_of_one_value_changes",
                                     "test_verify_checks_decimals_basis_date_and_quote"],
                         ["tests/thomson", "problems"])
    live = ctx.sh(["uv", "run", "tools/dev/baselines.py", "--verify"], timeout=900)
    lines = [l for l in live.stdout.decode(errors="replace").splitlines() if l.strip()]
    evidence = [f"unit: {e}" for e in unit.evidence] + [f"live: {l}" for l in lines[-60:]]
    if unit.status != PASS:
        return Outcome(FAIL, f"tests: {unit.detail}", evidence=evidence)
    if live.returncode != 0:
        return Outcome(FAIL, f"live re-fetch failed (exit {live.returncode})", evidence=evidence)
    return Outcome(PASS, "every baseline re-fetched from its source and matched; date, decimals and basis checked",
                   evidence=evidence)


IMPLEMENTATIONS.update({"N8": check_n8})
