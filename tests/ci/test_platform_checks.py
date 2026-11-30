"""platform-checks (RULES 6 platform route) as the hosted job runs it: the PR's unit tests without the
host-sandbox ones (D-035), every result in the log, and a smoke site build that calls no API (E2E-01)."""
from __future__ import annotations

import os
import re
import subprocess
import sys
import time

import pytest
import yaml
from ci_helpers import REPO, ci, git, o

TS = "2026-11-30T00:00:00Z"


def test_the_host_sandbox_tests_are_exactly_the_ones_main_lists():
    """D-035: the repository marks exactly ci.HOST_SANDBOX_TESTS `host_sandbox`, and each one names
    the acceptance check that runs it on a host with Bubblewrap."""
    p = subprocess.run(["uv", "run", "--frozen", "pytest", "--collect-only", "-m", ci.HOST_SANDBOX_MARK,
                        "-p", "no:cacheprovider"], cwd=REPO, capture_output=True, text=True, timeout=900)
    assert p.returncode == 0, p.stdout[-2000:] + p.stderr[-2000:]
    assert ci.collected_ids(p.stdout) == sorted(ci.HOST_SANDBOX_TESTS)
    for node in ci.HOST_SANDBOX_TESTS:
        path, name = node.split("::")
        text = (REPO / path).read_text(encoding="utf-8")
        head = text[:text.index(f"def {name}(")].rsplit("\n\n", 1)[-1]
        assert "@pytest.mark.host_sandbox" in head and ("@pytest.mark.C2" in head or "@pytest.mark.N5" in head), node


@pytest.mark.parametrize("stdout, ids", [
    ("tests/a.py::test_x\ntests/b.py::test_y[1 2]\ntests/b.py::test_y[3]\n\n2/9 tests collected (7 deselected) in 0.1s\n",
     ["tests/a.py::test_x", "tests/b.py::test_y"]),
    ("no tests ran in 0.01s\n", []),
    ("  tests/a.py::test_x  \nwarning: something :: else\n", ["tests/a.py::test_x"]),
])
def test_collected_ids_reads_pytests_node_ids(stdout, ids):
    assert ci.collected_ids(stdout) == ids


@pytest.fixture(scope="module")
def mini(tmp_path_factory):
    """A small project with one plain test and one host-sandbox test, locked like the repository."""
    root = tmp_path_factory.mktemp("mini")
    (root / "tests").mkdir()
    (root / "pyproject.toml").write_text(
        '[project]\nname = "mini"\nversion = "0"\nrequires-python = ">=3.12"\ndependencies = ["pytest==8.3.4"]\n\n'
        '[tool.pytest.ini_options]\naddopts = "-q"\nmarkers = ["host_sandbox: needs Bubblewrap"]\n')
    (root / "tests" / "test_a.py").write_text(
        "import pytest\n\n\ndef test_plain():\n    pass\n\n\n@pytest.mark.host_sandbox\n"
        "def test_needs_bwrap():\n    raise AssertionError('a host-sandbox test ran in platform-checks')\n")
    p = subprocess.run(["uv", "lock", "-q"], cwd=root, capture_output=True, text=True, timeout=300)
    assert p.returncode == 0, p.stderr
    return root


def test_platform_tests_deselect_only_the_listed_host_sandbox_tests(mini, monkeypatch, capfd):
    monkeypatch.setattr(ci, "HOST_SANDBOX_TESTS", frozenset({"tests/test_a.py::test_needs_bwrap"}))
    oks, errors = ci.platform_tests(mini)
    out = capfd.readouterr().out
    assert errors == [], errors
    assert "unit tests: exit 0" in oks
    assert f"tests/test_a.py::test_needs_bwrap: {ci.HOST_SANDBOX_NOTE}" in oks
    assert f"deselected ({ci.HOST_SANDBOX_NOTE}): tests/test_a.py::test_needs_bwrap" in out
    assert "PASSED tests/test_a.py::test_plain" in out, "-rA names every result in the job log (R-B-54)"


def test_a_test_marked_host_sandbox_that_main_does_not_list_fails_the_job(mini):
    """The deselected set does not drift: the list is main's (ci.py), not the PR's, and any other test
    marked `host_sandbox` fails the job (a drift guard; the PR still controls its own tests)."""
    oks, errors = ci.platform_tests(mini)
    assert any("tests marked `host_sandbox` that main does not list" in e and "tests/test_a.py::test_needs_bwrap" in e
               for e in errors), errors
    assert "unit tests: exit 0" in oks          # the rest still ran


@pytest.fixture(scope="module")
def sleepy(mini, tmp_path_factory):
    """The mini project (same lock) with one test that writes its pid and then sleeps."""
    root = tmp_path_factory.mktemp("sleepy")
    for name in ("pyproject.toml", "uv.lock"):
        (root / name).write_bytes((mini / name).read_bytes())
    (root / "tests").mkdir()
    (root / "tests" / "test_s.py").write_text(
        "import os, time\n\n\ndef test_sleeps():\n"
        "    open(os.environ['OPP_PID_FILE'], 'w').write(str(os.getpid()))\n"
        "    time.sleep(float(os.environ['OPP_SLEEP_S']))\n")
    return root


def test_a_stuck_test_run_ends_at_the_budget_and_nothing_it_started_survives(sleepy, tmp_path, monkeypatch):
    """E2E-06: hosted run 46422692427 sat in the unit tests until the job's 60-minute limit and GitHub
    kept no log. The tests now end at the platform-checks budget with a FAIL line, and the whole process
    group (uv, pytest) is killed, so nothing is left holding the job's output."""
    pid_file = tmp_path / "pid"
    monkeypatch.setenv("OPP_PID_FILE", str(pid_file))
    monkeypatch.setenv("OPP_SLEEP_S", "600")
    t0 = time.monotonic()
    oks, errors = ci.platform_tests(sleepy, deadline=time.monotonic() + 30)
    assert time.monotonic() - t0 < 60
    assert errors == [ci._stopped("unit tests")], errors
    pid = int(pid_file.read_text())
    for _ in range(50):
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            break
        time.sleep(0.1)
    else:
        pytest.fail(f"the stuck pytest process {pid} survived the budget")


# SR4-03: a child that starts a process in a session of its own (setsid), which keeps the captured output
# open for ESCAPEE_S, prints that process's pid and then sleeps for argv[1] seconds.
ESCAPEE_S = 30
ESCAPEE = ("import subprocess, sys, time\n"
           f"p = subprocess.Popen([sys.executable, '-c', 'import os, time; os.setsid(); time.sleep({ESCAPEE_S})'])\n"
           "print(p.pid, flush=True)\n"
           "time.sleep(float(sys.argv[1]))\n")


def _kill_escapee(out: bytes) -> None:
    for word in out.split()[:1]:
        try:
            os.kill(int(word), 9)
        except (ValueError, ProcessLookupError):
            pass


@pytest.mark.parametrize("child_s, want_rc", [(600, None), (0, 0)], ids=["stuck-child", "finished-child"])
def test_a_process_that_left_the_group_never_holds_run_bounded_past_its_deadline(tmp_path, child_s, want_rc):
    """SR4-03: run_bounded read its capture through a pipe, and after killing the group it waited on the
    pipe with no timeout. A process that left the group with setsid still held the pipe, so a 3 s deadline
    returned only when that process exited (30 s here). The capture now goes to a file: a stuck child
    returns at its deadline, and a child that finished returns its own exit code at once."""
    t0 = time.monotonic()
    rc, out = ci.run_bounded([sys.executable, "-c", ESCAPEE, str(child_s)], tmp_path, time.monotonic() + 3,
                             capture=True)
    took = time.monotonic() - t0
    _kill_escapee(out)
    assert took < 3 + 5, f"returned {took:.1f} s after the start, the deadline was 3 s"
    assert rc == want_rc, (rc, out)
    assert out.split() and out.split()[0].isdigit(), out          # what the child printed is kept


def test_a_slow_test_prints_every_threads_stack_and_the_run_goes_on(sleepy, tmp_path, monkeypatch, capfd):
    monkeypatch.setattr(ci, "PLATFORM_TEST_STALL_S", 2)
    monkeypatch.setenv("OPP_PID_FILE", str(tmp_path / "pid"))
    monkeypatch.setenv("OPP_SLEEP_S", "5")
    oks, errors = ci.platform_tests(sleepy)
    out = capfd.readouterr()
    assert errors == [] and "unit tests: exit 0" in oks, errors
    assert any(l.startswith("disk free for the tests' files: ") for l in oks), oks
    assert "Timeout (0:00:02)!" in out.out + out.err and "test_s.py" in out.out + out.err


def test_an_empty_pending_snapshot_validates_and_names_the_repository():
    doc = ci.empty_pending_snapshot("acme/opp", TS)
    assert doc == {"contract": "opp-pending/1", "repo": "acme/opp", "fetched_at": TS, "prs": []}
    assert o.validate(doc, "pending") == []
    for bad in ("", "acme", "acme/opp/x", "acme/opp\n", "../x/y", "a b/c"):
        with pytest.raises(ci.CIError, match="GITHUB_REPOSITORY is not owner/name"):
            ci.empty_pending_snapshot(bad, TS)


def test_the_platform_site_build_needs_no_api_and_builds_from_a_clean_clone(tmp_path):
    """E2E-01: the smoke build passes an empty snapshot the way build-deploy passes the real one, so
    build_site can name the repository; it makes no API call (the job holds no token)."""
    clone = tmp_path / "head"
    git(tmp_path, "clone", "-q", "--no-local", str(REPO), str(clone))
    assert ci.platform_site_build(clone, "hculap/Open-Physics-Problems", TS) == 0   # the repository the index names
    assert git(clone, "status", "--porcelain") == "", "nothing is written into the checkout"
    with pytest.raises(ci.CIError, match="GITHUB_REPOSITORY is not owner/name"):
        ci.platform_site_build(clone, "", TS)



def _pins(path: str) -> set[str]:
    return set(re.findall(r"playwright==([0-9][0-9.]*)", (REPO / path).read_text(encoding="utf-8")))


def test_the_browser_setup_installs_the_playwright_the_tests_pin():
    """E2E-01: the Chromium installed for platform-checks is the one the browser tests drive, resolved
    no newer than the verifiers, with no uv configuration read from a checkout."""
    for path in ("tests/site/table_probe.py", "tests/landing/landingcheck.py", "tools/dev/shoot.py"):
        assert _pins(path) == {ci.PLAYWRIGHT_VERSION}, path
    verifier = (REPO / "problems" / "thomson" / "verifier.py").read_text(encoding="utf-8")
    assert f'exclude-newer = "{ci.BROWSER_EXCLUDE_NEWER}"' in verifier
    assert ci.browser_setup_command() == [
        "uv", "run", "--no-project", "--no-config", "--exclude-newer", ci.BROWSER_EXCLUDE_NEWER,
        "--with", f"playwright=={ci.PLAYWRIGHT_VERSION}", "playwright", "install", "--with-deps", "chromium"]


def test_the_browser_setup_really_installs_chromium():
    """The same command without `--with-deps` (which installs system packages through sudo, a hosted
    runner's business): Playwright resolves and Chromium is in place, a no-op when it already is."""
    assert ci.browser_setup(with_deps=False) == 0


def test_the_browser_setup_stops_at_its_own_budget_with_a_fail_line(tmp_path, monkeypatch):
    """SR4-04: browser-setup ran `subprocess.run(timeout=1200)` before the platform budget started, so a
    slow install could take the job past its limit and lose the FAIL line. It runs through run_bounded
    under its own deadline and reports when that deadline stops it."""
    monkeypatch.setattr(ci, "browser_setup_command", lambda with_deps=True: [
        sys.executable, "-c", "import time; time.sleep(30)"])
    monkeypatch.setattr(ci, "BROWSER_SETUP_BUDGET_S", 2, raising=False)
    env = {"GITHUB_STEP_SUMMARY": str(tmp_path / "summary.md")}
    t0 = time.monotonic()
    rc = ci.main(["browser-setup"], env=env)
    took = time.monotonic() - t0
    assert took < 2 + 10, f"browser-setup took {took:.1f} s against a 2 s budget"
    text = (tmp_path / "summary.md").read_text()
    assert rc == 1 and "- FAIL: playwright install: stopped at the" in text.replace("\\", ""), text


# Minutes a job needs besides its budgeted steps: the checkouts (the head with its full history),
# setup-uv, and uv's own start of each step.
JOB_MARGIN_S = 10 * 60


def _job_limit_s(job: str) -> int:
    doc = yaml.safe_load((REPO / ".github" / "workflows" / "check-pr.yml").read_text(encoding="utf-8"))
    return int(doc["jobs"][job]["timeout-minutes"]) * 60


def test_the_budgets_fit_inside_their_jobs_limits_with_a_margin():
    """SR4-04: the platform budget started inside its own step, after the checkouts and a browser setup
    of up to 20 minutes, all under the job's 60 minutes; and problem-tests ran each family for up to 25
    minutes in a 45-minute job. Every budgeted step now fits under its job's limit with JOB_MARGIN_S."""
    assert ci.BROWSER_SETUP_BUDGET_S + ci.PLATFORM_BUDGET_S + JOB_MARGIN_S <= _job_limit_s("platform-checks")
    assert ci.PROBLEM_TESTS_BUDGET_S + JOB_MARGIN_S <= _job_limit_s("problem-tests")
    assert ci.PLATFORM_BUDGET_S >= 2 * 750, "the local suite takes about 12.5 minutes on 2 CPUs"


def test_the_browser_is_installed_before_any_pr_code_runs():
    doc = yaml.safe_load((REPO / ".github" / "workflows" / "check-pr.yml").read_text(encoding="utf-8"))
    runs = [s.get("run", "").strip() for s in doc["jobs"]["platform-checks"]["steps"]]
    assert "uv run base/tools/ci.py browser-setup" in runs
    setup = runs.index("uv run base/tools/ci.py browser-setup")
    assert [i for i, r in enumerate(runs) if r] == [setup, setup + 1]
    assert runs[setup + 1] == "uv run base/tools/ci.py platform-checks --base base --head head"
