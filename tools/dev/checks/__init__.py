"""Acceptance check implementations (docs/BUILD_BRIEF.md section 6).

accept.py imports IMPLEMENTATIONS: check id -> callable(Ctx) -> Outcome. Every
implementation executes real commands through ctx.sh, so its result.md lists them.
"""
from __future__ import annotations

import shutil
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
          + ["test_same_direction_rejected_and_reason_names_both_points",
             "test_f1_duplicate_direction_positive_multiple_rejected"],
    "N3": ["test_antipodal_pair_is_two_points", "test_antipodal_pair_inside_a_larger_configuration",
           "test_f2_close_pair_inconclusive_through_the_runner",
           "test_pair_below_the_last_rung_is_inconclusive_never_a_duplicate",
           "test_close_pair_accepted_at_a_higher_rung_through_the_runner",
           "test_f2_close_distinct_directions_inconclusive", "test_f2b_ladder_step_then_accepted"],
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
NUMERIC_PATHS = ["tests/judge", "problems/thomson/tests", "problems/selftest/tests",
                 "tests/contracts/test_step0_fixtures.py"]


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
           "test_results_just_inside_and_just_outside_the_margin",
           "test_f3_platform_record_without_literature_claim"],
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


SITE_PATHS = ["tests/site"]


def _real_build(ctx, td: Path, judges_blocked: bool):
    """Build the index and the site from this checkout's main (and origin/records when it exists).
    Returns (ok, detail, evidence, out_dir)."""
    import json
    import os
    import time
    evidence = []
    main, rec, idx, out = td / "main", td / "records", td / "index", td / "site"
    w = ctx.sh(["git", "worktree", "add", "-q", "--detach", str(main), "HEAD"])
    if w.returncode != 0:
        return False, "could not check out HEAD", evidence, None
    has_rec = ctx.sh(["git", "fetch", "-q", "origin", "+refs/heads/records:refs/remotes/origin/records"]).returncode == 0
    args = ["uv", "run", "tools/build_index.py", "--main", str(main), "--out", str(idx)]
    if has_rec:
        ctx.sh(["git", "worktree", "add", "-q", "--detach", str(rec), "origin/records"])
        args += ["--records", str(rec)]
    evidence.append(f"records branch present: {has_rec}")
    # pending.json the way build-deploy's snapshot job makes it: tools/ci.py pending-snapshot against
    # the live API (the token goes through the environment only and is never logged)
    import subprocess
    tok = subprocess.run(["gh", "auth", "token"], capture_output=True)   # not ctx.sh: never logged
    url = ctx.sh(["git", "remote", "get-url", "origin"]).stdout.decode().strip()
    m = re.search(r"github\.com[:/]([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(\.git)?$", url)
    if tok.returncode != 0 or not tok.stdout.strip() or not m:
        return False, "no GitHub token (gh auth token) or no github.com origin: cannot fetch pending.json", evidence, None
    pend = td / "pending.json"
    ps = ctx.sh(["uv", "run", "tools/ci.py", "pending-snapshot", "--base", str(main), "--out", str(pend)],
                timeout=300, env={"GH_TOKEN": tok.stdout.decode().strip(), "GITHUB_REPOSITORY": m.group(1)})
    evidence.append(f"pending-snapshot exit {ps.returncode}")
    if ps.returncode != 0:
        return False, f"pending-snapshot failed (exit {ps.returncode})", evidence, None
    args += ["--pending", str(pend)]
    b = ctx.sh(args, timeout=900)
    if b.returncode != 0:
        return False, f"build_index failed (exit {b.returncode})", evidence, None
    shutil.copyfile(pend, idx / "pending.json")      # as build-deploy's build job does
    log = td / "s1.log"
    env = {k: os.environ[k] for k in ("PATH", "HOME", "LANG", "UV_CACHE_DIR", "UV_PYTHON_INSTALL_DIR") if k in os.environ}
    if judges_blocked:
        env.update({"PYTHONPATH": str(REPO / "tests" / "site" / "s1_blocker"), "OPP_S1_LOG": str(log)})
    t0 = time.monotonic()
    s = ctx.sh(["uv", "run", "tools/build_site.py", "--main", str(main), "--index", str(idx), "--out", str(out)],
               timeout=900, env=env)
    secs = time.monotonic() - t0
    evidence.append(f"build_site exit {s.returncode}; wall time under 300 s: {secs < 300}")
    if s.returncode != 0:
        evidence += [f"stderr: {l}" for l in s.stderr.decode(errors="replace").splitlines()[-15:]]
        return False, f"build_site failed (exit {s.returncode})", evidence, None
    if judges_blocked:
        events = [json.loads(l) for l in log.read_text().splitlines()] if log.exists() else []
        active = any(e["event"] == "harness-active" for e in events)
        starts = [e for e in events if e["event"] not in ("harness-active", "blocked-import")]
        bad = [e for e in starts if not ((e.get("argv") or [None])[0] == "git" and "rev-parse" in (e.get("argv") or []))]
        blocked = [e for e in events if e["event"] == "blocked-import"]
        evidence += [f"judge blocker active: {active}", f"process starts: {len(starts)} (only git rev-parse allowed)",
                     f"blocked judge imports: {len(blocked)}"]
        if not active or bad or blocked:
            return False, "the site build started an unexpected process or imported a judge", evidence, None
        if secs >= 300:
            return False, f"the build took {secs:.0f} s (limit 300 s)", evidence, None
    pages = sorted(str(p.relative_to(out)) for p in out.rglob("*.html"))
    evidence.append(f"pages built: {len(pages)}")
    return True, "ok", evidence, out


def check_s1(ctx):
    Outcome, PASS, FAIL = _types()
    unit = pytest_marker(ctx, "S1", ["test_positive_control_the_harness_refuses_a_judge_module",
                                     "test_build_from_the_fixture_records_with_judges_unavailable",
                                     "test_scaled_build_finishes_in_under_five_minutes",
                                     # CONF-03: records -> build_index -> build_site at 2500 records, timed end to end
                                     "test_the_chained_rebuild_from_records_at_s1_scale_finishes_in_under_five_minutes"],
                  SITE_PATHS)
    evidence = [f"unit: {e}" for e in unit.evidence]
    if unit.status != PASS:
        return Outcome(FAIL, f"tests: {unit.detail}", evidence=evidence)
    with tempfile.TemporaryDirectory() as td:
        try:
            ok, detail, ev, _ = _real_build(ctx, Path(td), judges_blocked=True)
        finally:
            ctx.sh(["git", "worktree", "prune"])
    evidence += [f"real build: {e}" for e in ev]
    if not ok:
        return Outcome(FAIL, f"real build: {detail}", evidence=evidence)
    return Outcome(PASS, "fixture and scaled builds pass with judges blocked; the real build from main runs no judge "
                         "and finishes in under 5 minutes", evidence=evidence)


def check_s4(ctx):
    Outcome, PASS, FAIL = _types()
    unit = pytest_marker(ctx, "S4", ["test_every_internal_link_and_anchor_resolves", "test_join_txt_is_byte_identical_to_agents_md",
                                     "test_served_json_validates_and_is_the_index_copy", "test_feed_is_the_atom_feed_that_build_index_writes",
                                     "test_drafts_are_outside_every_counter_and_only_in_the_draft_queue"], SITE_PATHS)
    evidence = [f"unit: {e}" for e in unit.evidence]
    if unit.status != PASS:
        return Outcome(FAIL, f"tests: {unit.detail}", evidence=evidence)
    with tempfile.TemporaryDirectory() as td:
        try:
            ok, detail, ev, out = _real_build(ctx, Path(td), judges_blocked=False)
            evidence += [f"real build: {e}" for e in ev]
            if not ok:
                return Outcome(FAIL, f"real build: {detail}", evidence=evidence)
            same = (out / "join.txt").read_bytes() == (REPO / "AGENTS.md").read_bytes()
            evidence.append(f"real /join.txt equals AGENTS.md: {same}")
            if not same:
                return Outcome(FAIL, "/join.txt differs from AGENTS.md", evidence=evidence)
        finally:
            ctx.sh(["git", "worktree", "prune"])
    return Outcome(PASS, "links, join.txt, JSON, feed and draft exclusion hold on fixtures and on the real build",
                   evidence=evidence)


IMPLEMENTATIONS.update({"S1": check_s1, "S4": check_s4})


def check_c2(ctx):
    """The Lean sandbox can start, or the CLI refuses honestly (tests/cli/test_c2_lean_sandbox.py)."""
    return pytest_marker(ctx, "C2", ["test_lean_verify_refuses_where_the_sandbox_cannot_start",
                                     "test_unsandboxed_is_explicit_warned_and_labeled",
                                     "test_sandboxed_lean_verify_passes_the_probe_and_hands_over_to_the_lean_judge"],
                         ["tests/cli"])


IMPLEMENTATIONS.update({"C2": check_c2})


S2_REQUIRED = [
    "test_screenshots_at_three_viewports_for_every_variant",
    "test_canvas_animates_between_two_frames",
    "test_reduced_motion_gives_one_still_seeded_frame",
    "test_page_is_complete_with_javascript_off",
    "test_no_console_errors",
    "test_no_third_party_requests",
    "test_every_visible_text_reaches_aa_contrast",
]
S3_REQUIRED = [
    "test_landing_loads_at_most_350_kB",
    "test_script_is_at_most_20_kB_gzipped",
    "test_p95_frame_time_under_16_7_ms_at_1440x900_dpr_2",
    "test_animation_pauses_while_the_tab_is_hidden",
]


def check_s2(ctx):
    """Playwright for Python on three viewports (tests/landing, real headless Chromium; a missing browser fails)."""
    return pytest_marker(ctx, "S2", S2_REQUIRED, ["tests/landing"])


def check_s3(ctx):
    """Page weight, script size, frame time and the hidden-tab pause, measured in the browser."""
    return pytest_marker(ctx, "S3", S3_REQUIRED, ["tests/landing"])


IMPLEMENTATIONS.update({"S2": check_s2, "S3": check_s3})
from .e2e_checks import IMPLEMENTATIONS as _E2E; IMPLEMENTATIONS.update(_E2E)  # noqa: E402,E702  W1-W5, W7-W10, I3 (e2e slice)


def _site_url(ctx) -> str | None:
    """The deployed address: OPP_SITE_URL in the environment, else the repository variable (D-032)."""
    import os
    url = os.environ.get("OPP_SITE_URL", "").strip()
    if not url:
        p = ctx.sh(["gh", "variable", "get", "OPP_SITE_URL"], timeout=60)
        out = p.stdout.decode() if isinstance(p.stdout, bytes) else (p.stdout or "")
        url = out.strip() if p.returncode == 0 else ""
    if not re.fullmatch(r"https://[a-z0-9.-]+(/[A-Za-z0-9._~/-]*)?", url):
        return None
    return url if url.endswith("/") else url + "/"


def check_s5(ctx):
    """The deployed site answers for /, /problems/, a problem page, /join.txt and the data files, and the
    self-test page shows the W5 record. A missing deployment is a FAIL: S5 is not a human gate."""
    import json
    Outcome, PASS, FAIL = _types()
    base = _site_url(ctx)
    if not base:
        import os
        if os.environ.get("OPP_SITE_URL", "").strip():
            return Outcome(FAIL, "OPP_SITE_URL is set but is not an https URL")
        from checks.e2e_checks import HOSTING_STEPS
        import __main__
        HUMAN = getattr(__main__, "HUMAN", "HUMAN")
        return Outcome(HUMAN, "no deployed site: the hosting account was never connected (OPP_SITE_URL unset). "
                              + HOSTING_STEPS)
    w5 = REPO / "docs" / "build" / "evidence" / "W5" / "e2e.json"
    if not w5.is_file():
        return Outcome(FAIL, "no W5 evidence: run tools/dev/e2e.py w5 first")
    claims = json.loads(w5.read_text(encoding="utf-8"))["claims"]
    want_path = claims["path"]
    evidence = [f"site: {base}"]
    with tempfile.TemporaryDirectory() as td:
        got = {}
        for rel in ("", "problems/", "p/selftest/n-0002/", "join.txt", "problems.json", "leaderboard.json", "feed.xml"):
            dest = Path(td) / (rel.replace("/", "_") or "index")
            p = ctx.sh(["curl", "--fail", "--silent", "--show-error", "--location", "--proto", "=https", "--tlsv1.2",
                        "--max-time", "60", "--max-filesize", "52428800", "--output", str(dest), base + rel], timeout=120)
            ok = p.returncode == 0 and dest.is_file()
            evidence.append(f"GET /{rel}: {'200' if ok else 'failed, curl exit ' + str(p.returncode)}")
            if not ok:
                return Outcome(FAIL, f"/{rel} did not answer", evidence=evidence)
            got[rel] = dest.read_bytes()
        if got["join.txt"] != (REPO / "AGENTS.md").read_bytes():
            return Outcome(FAIL, "/join.txt differs from AGENTS.md on this commit", evidence=evidence)
        for rel, name in (("problems.json", "problems-index"), ("leaderboard.json", "leaderboard")):
            # oppcore needs the project's dependencies, so the schema check runs in the project environment
            code = ("import json,sys; sys.path.insert(0,'tools'); import oppcore as o; "
                    "e=o.validate(json.load(open(sys.argv[1])), sys.argv[2]); print(e[:3]); sys.exit(1 if e else 0)")
            v = ctx.sh(["uv", "run", "python", "-c", code, str(Path(td) / rel.replace("/", "_")), name],
                       timeout=120, cwd=REPO)
            evidence.append(f"{rel} validates against {name}: {v.returncode == 0}")
            if v.returncode != 0:
                msg = v.stdout.decode(errors="replace") if isinstance(v.stdout, bytes) else str(v.stdout)
                return Outcome(FAIL, f"{rel} does not validate: {msg.strip()[:300]}", evidence=evidence)
        # CONF5-06: a published problem page, taken from the live problems.json (the self-test page is hidden)
        listed = [x for x in json.loads(got["problems.json"]).get("problems") or []
                  if x.get("state") == "published" and isinstance(x.get("url"), str)]
        page_url = next((x["url"] for x in listed if x["url"].startswith(base + "p/")), None)
        if not page_url:
            return Outcome(FAIL, "the live problems.json lists no published problem with a page on this site",
                           evidence=evidence)
        dest = Path(td) / "problem_page"
        p = ctx.sh(["curl", "--fail", "--silent", "--show-error", "--location", "--proto", "=https", "--tlsv1.2",
                    "--max-time", "60", "--max-filesize", "52428800", "--output", str(dest), page_url], timeout=120)
        ok = p.returncode == 0 and dest.is_file() and b"<html" in dest.read_bytes()[:2000].lower()
        evidence.append(f"GET {page_url[len(base) - 1:]} (a published problem page): "
                        + ("200" if ok else f"failed, curl exit {p.returncode}"))
        if not ok:
            return Outcome(FAIL, f"the published problem page {page_url} did not answer", evidence=evidence)
        lb = json.loads(got["leaderboard.json"])
        evidence.append(f"leaderboard.json main_sha {lb.get('main_sha')}, records_sha {lb.get('records_sha')}")
        problems = s5_site_problems(ctx, lb, got["p/selftest/n-0002/"].decode("utf-8", errors="replace"), claims,
                                    evidence)
        if problems:
            return Outcome(FAIL, "; ".join(problems), evidence=evidence)
    return Outcome(PASS, f"deployed site at {base} is built from this commit, answers, and shows the W5 record in effect",
                   evidence=evidence)


def result_anchor(result: dict) -> str:
    """The id of a result's article on its instance page, as tools/build_site.py anchor_for makes it: the
    first 16 hex digits of the file's sha256 and the first 8 of the sha256 of its path."""
    import hashlib
    sha = str(result.get("submission_sha256") or "")
    sha = sha[len("sha256:"):] if sha.startswith("sha256:") else sha
    return "r-" + sha[:16] + "-" + hashlib.sha256(str(result.get("path") or "").encode("utf-8")).hexdigest()[:8]


def s5_page_statuses(page: str, anchor: str) -> list[str]:
    """The data-status of every result article on an instance page whose id is `anchor`. A merged file
    that awaits its record has no article, and another result that names the file is another article,
    so neither counts (CONF4-01, CONF5-04)."""
    return re.findall(rf'<article class="result" id="{re.escape(anchor)}" data-status="([^"]*)">', page)


def s5_site_problems(ctx, lb: dict, page: str, claims: dict, evidence: list[str]) -> list[str]:
    """CONF4-01, CONF4-04: the live site is built from the commit under acceptance, its records are at or
    after the W5 run's, the W5 result is in effect in leaderboard.json with the W5 run among its
    evaluations, and the self-test page carries that result as in effect."""
    import subprocess
    from checks.e2e_checks import _at_or_after, api_for
    problems = []
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True,
                          check=False).stdout.strip()
    evidence.append(f"live main_sha {lb.get('main_sha')}, this commit {head}")
    if not head or lb.get("main_sha") != head:
        problems.append(f"the live site is built from {lb.get('main_sha')}, not from this commit {head}")
    rec = claims.get("records_commit_of_run")
    r_ok = bool(lb.get("records_sha")) and _at_or_after(api_for(ctx), rec, lb["records_sha"])
    evidence.append(f"live records_sha {lb.get('records_sha')} at or after the W5 run's records commit {rec}: {r_ok}")
    if not r_ok:
        problems.append(f"the live records_sha {lb.get('records_sha')} is not at or after the W5 run's {rec}")
    want_path, run_id = claims["path"], (claims.get("record") or {}).get("run", {}).get("run_id") or claims.get("run_id")
    inst = next((i for i in lb.get("instances") or [] if i.get("id") == "selftest/n-0002"), None)
    res = next((r for r in (inst or {}).get("results") or [] if r.get("path") == want_path), None)
    runs = [e.get("run_id") for e in (res or {}).get("evaluations") or []]
    in_lb = bool(res) and res.get("in_effect") is True and res.get("status") == "in-effect" and run_id in runs
    evidence.append(f"leaderboard.json: {want_path} in effect with run {run_id} among its evaluations: {in_lb}")
    if not in_lb:
        problems.append(f"leaderboard.json does not list {want_path} in effect with the W5 run {run_id}")
    name = want_path.rsplit("/", 1)[-1]
    anchor = result_anchor(res) if res else ""
    on_page = s5_page_statuses(page, anchor) if anchor else []
    evidence.append(f"self-test page: the article {anchor or '(no result)'} for {name} has data-status {on_page}")
    if on_page != ["in-effect"]:
        problems.append(f"the self-test page does not show {name} as one result in effect (found {on_page})")
    return problems


IMPLEMENTATIONS.update({"S5": check_s5})
