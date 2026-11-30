"""Static checks of .github/workflows/lean-judge.yml (PLAN 2.7, RULES 12, the spike recipe)."""
from __future__ import annotations

import re
import subprocess
import sys

import pytest
import yaml
from lean_helpers import REPO

sys.path.insert(0, str(REPO / "tools" / "dev" / "checks"))
import w6  # noqa: E402

WF = REPO / ".github" / "workflows" / "lean-judge.yml"
TEXT = WF.read_text(encoding="utf-8")
DOC = yaml.safe_load(TEXT)
JOB = DOC["jobs"]["lean-judge"]
STEPS = JOB["steps"]
PINS = {
    "actions/checkout": "3d3c42e5aac5ba805825da76410c181273ba90b1",
    "actions/upload-artifact": "cf430e030ddbb5b0abf93d22962f4752f3646cd9",
    "actions/download-artifact": "9000827ccba6bdab643e8b6fd33ac0654aef8333",
    "astral-sh/setup-uv": "1db35dd8eee11c5894872e0b383ae6c406cf738d",
}


def step(fragment: str) -> int:
    idx = [i for i, s in enumerate(STEPS) if fragment in s.get("name", "")]
    assert len(idx) == 1, fragment
    return idx[0]


@pytest.mark.req("R-B-08", "R-C-120")
def test_the_w6_scan_finds_no_violation():
    assert w6.scan_text(TEXT, "lean-judge.yml") == []


@pytest.mark.req("R-B-30", "R-C-120")
def test_the_job_shape():
    assert DOC["permissions"] == {} and list(DOC["jobs"]) == ["lean-judge"]
    assert JOB["permissions"] == {"contents": "read"}
    assert JOB["timeout-minutes"] == 30 and JOB["runs-on"] == "ubuntu-24.04"
    assert "container" not in JOB and "services" not in JOB and "environment" not in JOB
    assert not re.search(r"\bsecrets\.", TEXT) and "secrets" not in JOB and "id-token" not in TEXT
    inputs = DOC[True]["workflow_call"]["inputs"]
    assert set(inputs) == {"kind", "main_sha"}
    assert all(i["required"] is True and i["type"] == "string" for i in inputs.values())
    assert DOC[True]["workflow_dispatch"] is None, "workflow_dispatch takes no inputs"


def test_the_triggers_are_the_call_and_a_manual_dispatch():
    """Called by check-pr, record and audit; dispatched by hand for the fixtures. No push, pull_request
    or pull_request_target trigger (the branch push used while building the slice is gone)."""
    assert set(DOC[True]) == {"workflow_call", "workflow_dispatch"}
    assert "pull_request" not in TEXT


def test_actions_are_pinned_and_allowlisted():
    for s in STEPS:
        if "uses" in s:
            base, sha = s["uses"].split("@")
            assert PINS[base] == sha, s["uses"]
    checkouts = [s for s in STEPS if s.get("uses", "").startswith("actions/checkout@")]
    assert all(c["with"]["persist-credentials"] is False for c in checkouts)
    assert STEPS[step("Set up uv")]["with"] == {"version": "0.13.4", "enable-cache": False}
    download = STEPS[step("Download the targets")]
    assert download["with"] == {"name": "targets", "path": "${{ runner.temp }}/targets"}


@pytest.mark.req("R-B-08")
def test_judge_mode_checks_out_exactly_the_pinned_main_commit():
    """SEC-05: a call judges with the runner at the caller's `main_sha` (never the branch name `main`,
    which can move during the run, and never the caller's commit, which is the PR merge commit for
    check-pr). The pin is checked before the checkout, and HEAD is checked after it."""
    checkouts = [(i, s) for i, s in enumerate(STEPS) if s.get("uses", "").startswith("actions/checkout@")]
    assert [(s.get("if"), s["with"]["ref"], s["with"].get("path")) for _, s in checkouts] == [
        ("inputs.kind", "${{ inputs.main_sha }}", None), ("${{ !inputs.kind }}", "${{ github.sha }}", None)]
    guard = step("Check the pinned main commit")
    assert guard == 0 and STEPS[guard]["if"] == "inputs.kind"
    assert JOB["env"]["OPP_MAIN_SHA"] == "${{ inputs.main_sha }}"
    facts = STEPS[step("Runner facts")]["run"]
    assert 'if [ -n "${JUDGE_KIND:-}" ]; then test "$(git rev-parse HEAD)" = "$OPP_MAIN_SHA"; fi' in facts
    assert "'main'" not in TEXT


@pytest.mark.parametrize("value,rc", [
    ("a" * 40, 0), ("0123456789abcdef0123456789abcdef01234567", 0), ("", 1), ("main", 1), ("A" * 40, 1),
    ("a" * 39, 1), ("a" * 41, 1), ("a" * 40 + "\n", 1), ("a" * 40 + " ", 1), ("$(id)", 1),
])
def test_the_main_sha_guard_accepts_only_40_hex(value, rc):
    """The guard script, run under bash as the runner runs it."""
    p = subprocess.run(["bash", "-e", "-c", STEPS[step("Check the pinned main commit")]["run"]], capture_output=True,
                       text=True, env={"PATH": "/usr/bin:/bin", "OPP_MAIN_SHA": value}, timeout=30)
    assert p.returncode == rc, p.stdout + p.stderr
    if rc:
        assert "main_sha must be 40 hex" in p.stderr


@pytest.mark.req("R-B-08")
@pytest.mark.parametrize("caller,job,source,kind", [
    ("check-pr.yml", "lean-judge", "${{ needs.gate.outputs.main_sha }}", "pr-check"),
    ("record.yml", "lean-judge", "${{ needs.plan.outputs.main_sha }}", "record"),
    ("audit.yml", "lean-rejudge", "${{ needs.plan.outputs.main_sha }}", "audit"),
])
def test_every_caller_passes_its_trusted_main_commit(caller, job, source, kind):
    doc = yaml.safe_load((REPO / ".github" / "workflows" / caller).read_text(encoding="utf-8"))
    j = doc["jobs"][job]
    assert j["uses"] == "./.github/workflows/lean-judge.yml"
    assert j["with"] == {"main_sha": source, "kind": kind}
    assert j["permissions"] == {"contents": "read"} and "secrets" not in j


@pytest.mark.req("R-E-63", "R-B-08")
def test_the_trusted_phase_comes_before_any_solution_is_staged():
    prefetch = step("Trusted prefetch")
    assert "uv run tools/judge_lean.py prefetch --require-clean" in STEPS[prefetch]["run"]
    assert step("bubblewrap") < step("Allow user namespaces") < step("Lean toolchain") < prefetch
    assert prefetch < step("Download the targets") < step("Judge the targets") < step("Upload the reports")
    assert prefetch < step("W7, the five fixtures")
    for s in STEPS[:prefetch]:
        assert "targets" not in str(s.get("with", "")) and "tests/lean" not in s.get("run", "")


@pytest.mark.req("R-B-08")
def test_every_lean_run_goes_through_the_judge_entry_point():
    """No workflow step runs lake, lean or the comparator directly: compilation happens only inside
    tools/judge_lean.py (sandboxed, --paranoid), in every workflow present."""
    for wf in sorted((REPO / ".github" / "workflows").glob("*.y*ml")):
        doc = yaml.safe_load(wf.read_text(encoding="utf-8"))
        for job in (doc.get("jobs") or {}).values():
            for s in job.get("steps") or []:
                for line in str(s.get("run", "")).splitlines():
                    if re.search(r"(^|[\s;&|(\"'/])(lake|lean)(\s|$)", line) and "--version" not in line:
                        pytest.fail(f"{wf.name}: a step runs Lean outside tools/judge_lean.py: {line.strip()}")
    judge = STEPS[step("Judge the targets")]["run"]
    assert judge.strip() == ('uv run tools/judge_lean.py targets --dir "$RUNNER_TEMP/targets" --kind "$JUDGE_KIND" '
                             '--out "$RUNNER_TEMP/lean-out"')
    assert JOB["env"]["JUDGE_KIND"] == "${{ inputs.kind }}"


def test_the_sandbox_recipe_of_the_spike():
    env = JOB["env"]
    assert env["BWRAP_VERSION"] == "0.12.0"
    assert env["BWRAP_SHA256"] == "9760d007363e3abba7c747489910f9f82d9fca53ba3bd3282e396fa3c97a3314"
    build = STEPS[step("bubblewrap")]["run"]
    assert 'sha256sum --check' in build and 'install -o root -g root -m 0755' in build
    userns = STEPS[step("Allow user namespaces")]["run"]
    assert "profile opp-bwrap $OPP_BWRAP flags=(unconfined)" in userns and "userns," in userns
    assert "sysctl -w" not in TEXT, "the sysctl is never lowered"
    assert userns.count('"$OPP_BWRAP" --ro-bind / / --unshare-all true') == 2     # before and after
    tool = STEPS[step("Lean toolchain")]["run"]
    assert 'sha256sum --check' in tool and "sudo tar --zstd --no-same-owner" in tool and "-C /opt" in tool
    disk = STEPS[step("free disk")]["run"]
    assert "sudo rm -rf /usr/local/lib/android /usr/share/dotnet" in disk


def test_the_credential_marker_is_never_written_whole_in_the_workflow():
    assert "OPPCRED" not in TEXT and "p1=OPPCR; p2=ED" in TEXT


def test_the_hosted_w7_log_names_each_fixture():
    """E2E-04: the W7 step's pytest flags, under the repository's addopts (`-q`), print one line per
    test, so the hosted log names each fixture and its outcome. Run here with the step's own flags on
    one small test of this file instead of the hosted fixtures."""
    runs = [s["run"] for s in STEPS if "hosted_w7.py" in s.get("run", "")]
    assert len(runs) == 1, runs
    words = runs[0].split()
    assert words[:3] == ["uv", "run", "pytest"] and words.count("tests/lean_judge/hosted_w7.py") == 1, words
    node = "tests/lean_judge/test_workflow.py::test_the_credential_marker_is_never_written_whole_in_the_workflow"
    args = [node if w == "tests/lean_judge/hosted_w7.py" else w for w in words[3:]]
    p = subprocess.run(["uv", "run", "--frozen", "pytest", *args], cwd=REPO, capture_output=True, text=True,
                       timeout=600)
    assert p.returncode == 0, p.stdout[-2000:] + p.stderr[-2000:]
    assert re.search(r"^" + re.escape(node) + r" PASSED\b", p.stdout, re.M), p.stdout[-2000:]
