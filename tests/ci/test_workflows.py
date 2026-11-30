"""The four production workflows as data (PLAN 2.5-2.7, RULES 6 and 12, W6): triggers, permissions,
job order, secret scope, pinned actions, and the deploy job's behaviour without its secrets."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys

import pytest
import yaml
from ci_helpers import REPO, FakeGitHub, ci, git, o

sys.path.insert(0, str(REPO / "tools" / "dev" / "checks"))
import w6  # noqa: E402  (main's scanner, tools/dev/checks/w6.py)

WF = REPO / ".github" / "workflows"
NAMES = ("check-pr", "record", "build-deploy", "audit")
PINS = {  # DECISIONS D-012
    "actions/checkout": "3d3c42e5aac5ba805825da76410c181273ba90b1",
    "actions/upload-artifact": "cf430e030ddbb5b0abf93d22962f4752f3646cd9",
    "actions/download-artifact": "9000827ccba6bdab643e8b6fd33ac0654aef8333",
    "astral-sh/setup-uv": "1db35dd8eee11c5894872e0b383ae6c406cf738d",
}
WRITERS = {("record", "write"), ("record", "reference-write"), ("audit", "report")}


def load(name: str) -> dict:
    return yaml.safe_load((WF / f"{name}.yml").read_text())


def text(name: str) -> str:
    return (WF / f"{name}.yml").read_text()


def triggers(doc: dict) -> dict:
    on = doc.get("on", doc.get(True))      # PyYAML reads the key `on` as True
    return on if isinstance(on, dict) else {k: None for k in ([on] if isinstance(on, str) else on)}


def jobs(name: str) -> dict:
    return load(name)["jobs"]


def all_jobs():
    for n in NAMES:
        for jid, job in jobs(n).items():
            yield n, jid, job


def steps(job: dict) -> list[dict]:
    return job.get("steps") or []


def runs(job: dict) -> str:
    return "\n".join(str(s.get("run", "")) for s in steps(job))


def perms(job: dict) -> dict:
    p = job.get("permissions")
    assert isinstance(p, dict), "every job states its permissions"
    return p


def downloads(job: dict) -> list[str]:
    return [str((s.get("with") or {}).get("name")) for s in steps(job)
            if str(s.get("uses", "")).startswith("actions/download-artifact@")]


# ---------------------------------------------------------------------------
# Layout and the W6 scan
# ---------------------------------------------------------------------------

@pytest.mark.req("R-B-81")
def test_the_four_workflows_exist():
    assert {p.stem for p in WF.glob("*.yml")} >= set(NAMES)


@pytest.mark.W6
@pytest.mark.req("R-D-90", "R-A-174", "R-E-151", "R-B-48", "R-B-49", "R-A-180")
def test_the_w6_scan_finds_no_violation():
    """W6 R1-R11 over every workflow, including the R11 allowlist (no cache anywhere, own-run
    artifacts only) and R9 (no unsandboxed Lean)."""
    files, violations = w6.scan_dir(WF)
    assert len(files) >= 4 and violations == [], [f"{v.rule} {v.file}:{v.job} {v.message}" for v in violations]
    p = subprocess.run(["uv", "run", str(REPO / "tools" / "dev" / "checks" / "w6.py"), str(WF)],
                       capture_output=True, text=True, timeout=300)
    assert p.returncode == 0 and "0 violation(s)" in p.stdout, p.stdout + p.stderr


@pytest.mark.W6
@pytest.mark.req("R-B-48", "R-B-49", "R-A-180")
@pytest.mark.parametrize("name", NAMES)
def test_no_step_caches_or_reads_another_run(name):
    t = text(name)
    assert "actions/cache" not in t and "--inadvisably-no-sandbox" not in t
    assert not re.search(r"gh\s+run\s+download|actions/runs/[^\s]*/artifacts|actions/artifacts/", t)
    for _, jid, job in ((name, j, x) for j, x in jobs(name).items()):
        for s in steps(job):
            u = str(s.get("uses", ""))
            w = s.get("with") or {}
            if u.startswith("astral-sh/setup-uv@"):
                assert w.get("enable-cache") is False, jid
            if u.startswith("actions/download-artifact@"):
                allowed = {"name", "path"}
                if (name, jid, w.get("name")) in (("build-deploy", "deploy", "site"), ("record", "deploy", "site")):
                    allowed |= {"skip-decompress"}         # SEC-11: the archive, for its digest
                assert set(w) <= allowed and isinstance(w.get("name"), str), (jid, w)


@pytest.mark.W6
@pytest.mark.parametrize("name", NAMES)
def test_every_action_is_on_the_allowlist_and_pinned_by_sha(name):
    for jid, job in jobs(name).items():
        for s in steps(job):
            u = s.get("uses")
            if u is None:
                continue
            action, _, ref = str(u).partition("@")
            assert action in PINS and ref == PINS[action], (name, jid, u)


@pytest.mark.req("R-A-37", "R-B-13", "R-C-98")
@pytest.mark.parametrize("name", NAMES)
def test_every_job_runs_on_the_hosted_runner_with_a_timeout(name):
    for jid, job in jobs(name).items():
        if "uses" in job:            # a reusable workflow call: its own jobs are checked in its file
            assert str(job["uses"]).startswith("./.github/workflows/"), jid
            continue
        assert job.get("runs-on") == "ubuntu-24.04", jid
        assert isinstance(job.get("timeout-minutes"), int) and job["timeout-minutes"] > 0, jid


@pytest.mark.W6
@pytest.mark.parametrize("name", NAMES)
def test_no_dangerous_trigger_and_no_auto_merge(name):
    t = text(name)
    assert "pull_request_target" not in t and "workflow_run" not in t
    assert not re.search(r"auto-?merge|--auto\b|enablePullRequestAutoMerge", t, re.I)
    assert load(name).get("permissions") == {}, "workflow-level permissions are empty; each job asks for its own"


def _pep723(path) -> dict:
    import tomllib
    m = re.search(r"(?ms)^# /// script\n(.*?)^# ///$", path.read_text(encoding="utf-8"))
    assert m, f"{path} has no PEP 723 block"
    return tomllib.loads("\n".join(line[2:] for line in m.group(1).splitlines()))


def test_every_tool_a_workflow_runs_resolves_no_newer_than_the_verifiers():
    """SEC-06: the PEP 723 block of each tool a workflow runs (and of W6, which platform-checks runs, and
    of the two runners) pins `[tool.uv] exclude-newer` to the verifiers' date, so the transitive
    dependencies of a write or build job cannot float. build_index and build_site run in build-deploy's
    `build` job, whose output is deployed, so they are covered like every other tool."""
    want = {_pep723(REPO / "problems" / fam / "verifier.py")["tool"]["uv"]["exclude-newer"] for fam in ("thomson",)}
    assert len(want) == 1
    ran = {m.group(1) for n in (*NAMES, "lean-judge") for m in
           re.finditer(r"uv run (?:[a-z]+/)?(tools/[A-Za-z0-9_/]+\.py)", text(n))}
    assert {"tools/ci.py", "tools/judge_lean.py", "tools/build_index.py", "tools/build_site.py"} <= ran
    tools = ran | {"tools/dev/checks/w6.py", "tools/judge_numeric.py", "tools/dev/lockdown.py"}
    for t in sorted(tools):
        meta = _pep723(REPO / t)
        assert meta.get("tool", {}).get("uv", {}).get("exclude-newer") in want, t
        assert all("==" in d for d in meta["dependencies"]), t


@pytest.mark.req("R-F-101")
@pytest.mark.parametrize("name", NAMES)
def test_no_workflow_passes_the_selftest_switch(name):
    assert "--include-selftest" not in text(name)


@pytest.mark.req("R-B-24")
@pytest.mark.parametrize("name", NAMES)
def test_nothing_outside_github_but_the_netlify_api(name):
    hosts = {m.group(1) for m in re.finditer(r"https?://([A-Za-z0-9.-]+)", text(name))}
    assert hosts <= {"api.netlify.com", "github.com", "api.github.com"}, hosts


# ---------------------------------------------------------------------------
# Triggers
# ---------------------------------------------------------------------------

@pytest.mark.req("R-C-05", "R-C-06", "R-D-152")
def test_check_pr_triggers():
    on = triggers(load("check-pr"))
    assert set(on) == {"pull_request", "pull_request_review", "workflow_dispatch"}
    assert {"opened", "synchronize", "labeled"} <= set(on["pull_request"]["types"])
    assert set(on["pull_request_review"]["types"]) == {"submitted", "dismissed"}


@pytest.mark.req("R-C-13")
def test_record_runs_its_chain_only_on_a_push_to_main():
    doc = load("record")
    on = triggers(doc)
    assert set(on) == {"push", "workflow_dispatch"} and on["push"] == {"branches": ["main"]}
    assert set(on["workflow_dispatch"]["inputs"]) == {"reference"}
    assert doc["jobs"]["plan"]["if"] == "github.event_name == 'push'"
    ref = doc["jobs"]["reference-plan"]["if"]
    assert "workflow_dispatch" in ref and "refs/heads/main" in ref
    # the input reaches the script through env only, quoted, never in a run line
    rp = doc["jobs"]["reference-plan"]
    assert "${{" not in runs(rp) and any((s.get("env") or {}).get("OPP_REFERENCE") == "${{ inputs.reference }}"
                                         for s in steps(rp))


@pytest.mark.req("R-C-26")
def test_build_deploy_triggers():
    on = triggers(load("build-deploy"))
    assert set(on) == {"workflow_call", "schedule", "workflow_dispatch"}
    assert set(on["workflow_call"]["inputs"]) == {"main_sha", "records_sha", "called"}
    assert on["workflow_call"]["inputs"]["called"] == {
        "description": "true from record.yml, whose own deploy job deploys the site this call builds",
        "required": True, "type": "boolean"}
    assert on["workflow_call"]["outputs"] == {"site_digest": {
        "description": "the sha256 of the `site` artifact as the build job uploaded it (SEC-11)",
        "value": "${{ jobs.build.outputs.site_digest }}"}}
    (cron,) = [c["cron"] for c in on["schedule"]]
    minute, hour, *rest = cron.split()
    assert minute.isdigit() and hour == "*" and rest == ["*", "*", "*"], "hourly"


@pytest.mark.req("R-C-35", "R-A-49", "R-B-31")
def test_audit_triggers():
    on = triggers(load("audit"))
    assert set(on) == {"schedule", "workflow_dispatch"} and on["schedule"]


@pytest.mark.req("R-B-31", "R-E-179")
def test_the_audit_is_off_the_publication_path():
    for name in ("record", "build-deploy"):
        assert "audit" not in text(name).replace("audit evaluation", ""), name
    assert "build-deploy" not in text("audit")
    for jid, job in jobs("record").items():
        assert "audit" not in str(job.get("uses", "")) and "audit" not in str(job.get("needs", "")), jid


# ---------------------------------------------------------------------------
# check-pr shape (RULES 6)
# ---------------------------------------------------------------------------

@pytest.mark.req("R-B-36")
def test_every_check_pr_job_needs_the_gate():
    for jid, job in jobs("check-pr").items():
        if jid != "gate":
            needs = job["needs"] if isinstance(job["needs"], list) else [job["needs"]]
            assert "gate" in needs, jid


@pytest.mark.req("R-B-36")
def test_the_gate_exports_every_field_the_verdict_trusts():
    """SEC-01: the verdict reads the route, the routes, the judge, ok, the head and main commits and the
    solution from the gate job's outputs, which only the gate job (base tools, no PR code) sets."""
    out = jobs("check-pr")["gate"]["outputs"]
    assert out == {k: f"${{{{ steps.gate.outputs.{k} }}}}" for k in ci.GATE_OUTPUTS}
    assert set(ci.GATE_OUTPUTS) >= {"route", "routes", "judge", "problem_id", "path", "sha256"}


@pytest.mark.req("R-B-07")
def test_problem_checks_are_split_into_approvals_and_tests():
    """SEC-01: the job with the token runs no PR code and is the only one that uploads; the job that
    runs the PR's family tests holds no token and uploads nothing. Nothing downloads `reverify`."""
    js = jobs("check-pr")
    assert "problem-checks" not in js
    a, t = js["problem-approvals"], js["problem-tests"]
    for j in (a, t):
        assert j["needs"] == "gate" and j["if"] == "contains(needs.gate.outputs.routes, '\"problem\"')"
    assert perms(a) == {"contents": "read", "pull-requests": "read"} and perms(t) == {"contents": "read"}
    a_runs = [s for s in steps(a) if "run" in s]
    assert [s["run"] for s in a_runs] == [
        "uv run base/tools/ci.py problem-checks --base base --head head --out problem-out --no-tests"]
    assert a_runs[0]["env"] == {"GH_TOKEN": "${{ github.token }}"}
    t_runs = [s for s in steps(t) if "run" in s]
    assert [s["run"] for s in t_runs] == [
        "uv run base/tools/ci.py problem-checks --base base --head head --out problem-out --no-approvals"]
    assert "github.token" not in yaml.safe_dump(t) and all("env" not in s for s in steps(t))
    assert not [s for s in steps(t) if str(s.get("uses", "")).startswith("actions/upload-artifact@")]
    ups = [s["with"]["name"] for s in steps(a) if str(s.get("uses", "")).startswith("actions/upload-artifact@")]
    assert ups == ["reverify"]
    assert all("reverify" not in downloads(job) for _, _, job in all_jobs())
    assert ci.REQUIREMENTS["problem"] == ("gate", "problem-approvals", "problem-tests")


@pytest.mark.W4
def test_verdict_always_runs_and_needs_every_job():
    js = jobs("check-pr")
    v = js["verdict"]
    assert v["if"] == "always()"
    assert set(v["needs"]) == set(js) - {"verdict"}
    assert any((s.get("env") or {}).get("OPP_NEEDS") == "${{ toJSON(needs) }}" for s in steps(v))
    assert "ci.py verdict" in runs(v)


@pytest.mark.req("R-B-41", "R-E-176", "R-D-152")
def test_lean_judge_runs_only_on_the_judge_label_or_a_manual_run():
    cond = jobs("check-pr")["lean-judge"]["if"]
    assert "github.event.action == 'labeled' && github.event.label.name == 'judge'" in cond
    assert "github.event_name == 'workflow_dispatch'" in cond
    assert "opened" not in cond and "synchronize" not in cond


@pytest.mark.req("R-B-47")
def test_a_newer_run_cancels_the_older_one_on_the_same_pr():
    c = load("check-pr")["concurrency"]
    assert c["cancel-in-progress"] is True
    assert c["group"].startswith("check-pr-${{ github.event.pull_request.number ||")


@pytest.mark.req("R-C-12")
def test_no_check_pr_job_references_a_secret():
    doc = load("check-pr")
    assert "secrets." not in yaml.safe_dump(doc)
    assert all("secrets" not in job for job in doc["jobs"].values())


@pytest.mark.req("R-B-07", "R-B-05")
def test_jobs_that_run_submission_code_hold_no_write_permission():
    """Every check-pr job, the judges and any job that downloads `targets` (W6 R5): read-only, and
    they hand on only data artifacts."""
    for name, jid, job in all_jobs():
        executes = name == "check-pr" or "judge" in jid or "targets" in downloads(job)
        if not executes:
            continue
        p = job.get("permissions", {})
        assert all(v in ("read", "none") for v in p.values()), (name, jid, p)
        assert "secrets." not in yaml.safe_dump(job), (name, jid)


@pytest.mark.req("R-B-57", "R-B-07")
def test_only_the_writers_hold_write_permission_and_they_run_no_submission_code():
    for name, jid, job in all_jobs():
        p = job.get("permissions", {}) if "uses" not in job else job.get("permissions", {})
        writes = {k for k, v in p.items() if v == "write"}
        if (name, jid) in WRITERS:
            assert "contents" in writes, (name, jid)
            assert "targets" not in downloads(job) and "judge" not in jid
            assert not re.search(r"judge_numeric|judge_lean|verifier\.py|\blake\b|pytest", runs(job)), (name, jid)
        else:
            assert writes == set(), (name, jid, p)


# ---------------------------------------------------------------------------
# build-deploy shape (R-C-27, R-C-33, R-C-34)
# ---------------------------------------------------------------------------

@pytest.mark.req("R-C-27")
def test_snapshot_and_build_are_read_only_and_build_pins_both_commits():
    js = jobs("build-deploy")
    assert perms(js["build"]) == {"contents": "read"}
    assert all(v == "read" for v in perms(js["snapshot"]).values())
    checkouts = [s for s in steps(js["build"]) if str(s.get("uses", "")).startswith("actions/checkout@")]
    assert [c["with"]["ref"] for c in checkouts] == ["${{ needs.snapshot.outputs.main_sha }}",
                                                       "${{ needs.snapshot.outputs.records_sha }}"]
    assert checkouts[0]["with"]["fetch-depth"] == 0, "the index refuses a shallow main"


DEPLOY_JOBS = (("build-deploy", "deploy"), ("record", "deploy"))   # E2E-06: the record run deploys itself


@pytest.mark.req("R-C-33", "R-B-05", "R-E-189")
def test_the_netlify_secrets_are_referenced_only_by_deploy():
    """The one secret pair in the system (D-001); no other job of any workflow names a secret."""
    for name, jid, job in all_jobs():
        dumped = yaml.safe_dump(job)
        found = set(re.findall(r"secrets\.([A-Za-z0-9_]+)", dumped))
        if (name, jid) in DEPLOY_JOBS:
            assert found == {"NETLIFY_AUTH_TOKEN", "NETLIFY_SITE_ID"}
            for s in steps(job):
                assert "secrets." not in str(s.get("run", "")), "secrets reach the script only through env"
        else:
            assert not found and job.get("secrets") is None, (name, jid)


@pytest.mark.req("R-C-34")
def test_deploy_checks_the_site_archive_against_the_build_jobs_digest():
    """SEC-11: the build job exports its upload step's `artifact-digest`; deploy downloads the archive
    as uploaded and checks its sha256 before it unpacks and zips it for Netlify."""
    js = jobs("build-deploy")
    b, d = js["build"], js["deploy"]
    assert b["outputs"] == {"site_digest": "${{ steps.upload-site.outputs.artifact-digest }}"}
    (up,) = [s for s in steps(b) if str(s.get("uses", "")).startswith("actions/upload-artifact@")]
    assert up["id"] == "upload-site" and up["with"]["name"] == "site"
    names = [s.get("name") or s["uses"].split("@")[0] for s in steps(d)]
    assert names == ["Check the Netlify secrets", "actions/download-artifact",
                     "Check the site archive against the build job's digest", "Deploy to Netlify"]
    dl = steps(d)[1]
    assert dl["with"] == {"name": "site", "path": "site-zip", "skip-decompress": True}
    check = steps(d)[2]
    assert check["env"] == {"OPP_SITE_DIGEST": "${{ needs.build.outputs.site_digest }}"}


def _digest_check_script(name: str = "build-deploy") -> str:
    (s,) = [s for s in steps(jobs(name)["deploy"]) if s.get("name", "").startswith("Check the site archive")]
    return s["run"]


def test_the_record_run_deploys_in_its_own_job_with_the_environment():
    """E2E-06: a called workflow's job gets no `production` secrets when the caller passes none (and
    no call passes any, W6 R14). So record.yml deploys in its own job: environment `production`, no
    token, after `publish` succeeded, with build-deploy's deploy steps byte for byte and the digest
    that build-deploy's build job returned through the call's output."""
    r, b = jobs("record")["deploy"], jobs("build-deploy")["deploy"]
    assert r["environment"] == "production" and r["permissions"] == {} and r["needs"] == "publish"
    assert r["if"] == "${{ !cancelled() && needs.publish.result == 'success' }}"
    assert r["runs-on"] == b["runs-on"] and r["timeout-minutes"] == b["timeout-minutes"]
    rs, bs = steps(r), steps(b)
    assert [s.get("run") for s in rs] == [s.get("run") for s in bs], "the same scripts: W6 pins one hash for both"
    assert [s.get("uses") for s in rs] == [s.get("uses") for s in bs] and [s.get("with") for s in rs] == \
        [s.get("with") for s in bs]
    assert [s.get("env") for s in rs if "OPP_SITE_DIGEST" not in (s.get("env") or {})] == \
        [s.get("env") for s in bs if "OPP_SITE_DIGEST" not in (s.get("env") or {})]
    (check,) = [s for s in rs if "OPP_SITE_DIGEST" in (s.get("env") or {})]
    assert check["env"] == {"OPP_SITE_DIGEST": "${{ needs.publish.outputs.site_digest }}"}
    assert downloads(r) == ["site"] and "uv run" not in runs(r) and "tools/" not in runs(r)
    pub = jobs("record")["publish"]
    assert pub["uses"] == "./.github/workflows/build-deploy.yml" and "secrets" not in pub


def test_the_callee_never_deploys_when_it_is_called():
    """build-deploy's own deploy job runs on schedule and dispatch only: it is off whenever `called` is
    true, and every call of build-deploy passes `called: true`."""
    assert jobs("build-deploy")["deploy"]["if"] == "${{ !inputs.called }}"
    calls = [(name, jid, job) for name, jid, job in all_jobs()
             if str(job.get("uses", "")).endswith("/build-deploy.yml")]
    assert [(n, j) for n, j, _ in calls] == [("record", "publish")]
    assert all(job["with"].get("called") is True for _, _, job in calls)
    # no other job of build-deploy holds the environment or a secret, so nothing else needs the guard
    for jid, job in jobs("build-deploy").items():
        if jid != "deploy":
            assert "environment" not in job and "secrets." not in yaml.safe_dump(job), jid


@pytest.mark.parametrize("name", ["build-deploy", "record"])
def test_both_deploy_jobs_run_the_same_digest_check(name):
    assert _digest_check_script(name) == _digest_check_script("build-deploy")


@pytest.mark.parametrize("case,rc,out", [
    ("match", 0, "matches the build job's upload"),
    ("other-archive", 1, "the site archive is not the one the build job uploaded"),
    ("no-digest", 1, "the build job returned no site digest"),
    ("bad-digest", 1, "the build job returned no site digest"),
    ("two-files", 1, "expected exactly one site archive"),
    ("no-file", 1, "expected exactly one site archive"),
    ("symlink", 1, "expected exactly one site archive"),
])
@pytest.mark.parametrize("wf", ["build-deploy", "record"])
def test_the_digest_check_deploys_only_the_built_archive(tmp_path, case, rc, out, wf):
    """Each deploy job's digest step, run under bash as the runner runs it, on a real zip."""
    import hashlib
    import zipfile
    src = tmp_path / "zips"
    src.mkdir()
    good = src / "site.zip"
    with zipfile.ZipFile(good, "w") as z:
        z.writestr("index.html", "<!doctype html><title>OPP</title>\n")
    forged = src / "forged.zip"
    with zipfile.ZipFile(forged, "w") as z:
        z.writestr("index.html", "<!doctype html><title>forged</title>\n")
    work = tmp_path / "w"
    (work / "site-zip").mkdir(parents=True)
    digest = hashlib.sha256(good.read_bytes()).hexdigest()
    if case in ("match", "no-digest", "bad-digest"):
        (work / "site-zip" / "site.zip").write_bytes(good.read_bytes())
    elif case == "other-archive":
        (work / "site-zip" / "site.zip").write_bytes(forged.read_bytes())
    elif case == "two-files":
        (work / "site-zip" / "site.zip").write_bytes(good.read_bytes())
        (work / "site-zip" / ".extra").write_bytes(b"x")
    elif case == "symlink":
        (work / "site-zip" / "site.zip").symlink_to(good)
    env = {"PATH": "/usr/bin:/bin", "OPP_SITE_DIGEST": {"no-digest": "", "bad-digest": "sha256:" + digest}.get(case, digest)}
    p = subprocess.run(["bash", "-e", "-c", _digest_check_script(wf)], cwd=work, capture_output=True, text=True,
                       env=env, timeout=60)
    assert p.returncode == rc and out in p.stdout, p.stdout + p.stderr
    if rc == 0:
        assert (work / "site" / "index.html").read_text() == "<!doctype html><title>OPP</title>\n"
    else:
        assert not (work / "site").exists(), "nothing is unpacked unless the digest matches"


@pytest.mark.req("R-C-34", "R-B-06")
def test_deploy_receives_only_the_site_artifact():
    d = jobs("build-deploy")["deploy"]
    assert d["environment"] == "production" and d["permissions"] == {} and d["needs"] == "build"
    uses = [str(s["uses"]).split("@")[0] for s in steps(d) if "uses" in s]
    assert uses == ["actions/download-artifact"] and downloads(d) == ["site"]
    assert "uv run" not in runs(d) and "tools/" not in runs(d), "no repository code runs in deploy"
    assert "curl" in runs(d) and "api.netlify.com" in runs(d)


def _secret_check_script(name: str = "build-deploy") -> str:
    (s,) = [s for s in steps(jobs(name)["deploy"]) if s.get("name") == "Check the Netlify secrets"]
    return s["run"]


@pytest.mark.parametrize("env, rc, out", [
    ({}, 1, "the production environment has no secret(s): NETLIFY_AUTH_TOKEN NETLIFY_SITE_ID. Nothing was deployed"),
    ({"NETLIFY_AUTH_TOKEN": "t"}, 1, "no secret(s): NETLIFY_SITE_ID. Nothing was deployed"),
    ({"NETLIFY_SITE_ID": "opp"}, 1, "no secret(s): NETLIFY_AUTH_TOKEN. Nothing was deployed"),
    ({"NETLIFY_AUTH_TOKEN": "", "NETLIFY_SITE_ID": ""}, 1, "no secret(s): NETLIFY_AUTH_TOKEN NETLIFY_SITE_ID"),
    ({"NETLIFY_AUTH_TOKEN": "t", "NETLIFY_SITE_ID": "opp/../x"}, 1, "NETLIFY_SITE_ID is not a site id or name"),
    ({"NETLIFY_AUTH_TOKEN": "t", "NETLIFY_SITE_ID": "0f6c-site.example"}, 0, "Netlify secrets present."),
])
@pytest.mark.parametrize("wf", ["build-deploy", "record"])
def test_deploy_fails_clearly_without_its_secrets(env, rc, out, wf):
    """Each deploy job's first step, run under bash as the runner runs it: it never pretends success."""
    p = subprocess.run(["bash", "-e", "-c", _secret_check_script(wf)], capture_output=True, text=True,
                       env={"PATH": "/usr/bin:/bin", **env}, timeout=30)
    assert p.returncode == rc and out in p.stdout, p.stdout + p.stderr


def _build_script() -> str:
    (s,) = [s for s in steps(jobs("build-deploy")["build"]) if s.get("name") == "Build the index and the site"]
    return s["run"]


@pytest.mark.req("R-D-90")
@pytest.mark.parametrize("with_records", [True, False])
def test_the_build_step_builds_the_site_from_a_clean_full_clone(tmp_path, with_records):
    """The build job's script, run as the runner runs it, on a fresh clone of this commit: the index and
    the site are built in CI from the repository (never committed), and pending.json is published
    byte for byte next to the leaderboard that names it."""
    work = tmp_path / "w"
    work.mkdir()
    git(tmp_path, "clone", "-q", "--no-local", str(REPO), str(work / "main"))
    if not (work / "main" / "AGENTS.md").is_file():
        # the docs slice adds AGENTS.md (build_site publishes it as /join.txt); until then this fixture
        # commit stands in for it, so the test exercises the build job and not the docs
        (work / "main" / "AGENTS.md").write_text("# Agents\n\nFixture text for the build-step test.\n")
        git(work / "main", "add", "AGENTS.md")
        git(work / "main", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "AGENTS.md")
    main_sha = git(work / "main", "rev-parse", "HEAD").strip()
    records_sha = ""
    if with_records:
        git(tmp_path, "init", "-q", "-b", "records", str(work / "records"))
        git(work / "records", "commit", "-q", "--allow-empty", "-m", "records")
        records_sha = git(work / "records", "rev-parse", "HEAD").strip()
    api = FakeGitHub().on("GET", "/pulls", [])
    pending = work / "snapshot" / "pending.json"
    ci.write_json(pending, ci.pending_snapshot(api, "hculap/Open-Physics-Problems", o.load_path_policy(REPO),
                                               "2026-11-30T00:00:00Z"))
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GITHUB_", "OPP_", "VIRTUAL_ENV"))}
    site_url = "https://opp-ci.example.invalid/"          # vars.OPP_SITE_URL in the real job (D-032)
    p = subprocess.run(["bash", "-e", "-c", _build_script()], cwd=work, capture_output=True, text=True,
                       env={**env, "MAIN_SHA": main_sha, "RECORDS_SHA": records_sha, "OPP_SITE_URL": site_url},
                       timeout=1200)
    assert p.returncode == 0, p.stdout[-3000:] + p.stderr[-3000:]
    site = work / "site"
    assert (site / "index.html").is_file() and (site / "pending.json").read_bytes() == pending.read_bytes()
    assert f"Read {site_url}join.txt and follow it." in (site / "index.html").read_text()
    lb = json.loads((site / "leaderboard.json").read_text())
    assert lb["pending_snapshot"] == o.sha256_id(pending.read_bytes())
    assert lb["main_sha"] == main_sha and lb["records_sha"] == (records_sha or None)
    assert git(work / "main", "status", "--porcelain") == ""          # nothing was written into main


def test_the_site_still_uploads_when_deploy_cannot_run():
    """The build job uploads the site artifact before, and independently of, the deploy job."""
    b = jobs("build-deploy")["build"]
    up = [s for s in steps(b) if str(s.get("uses", "")).startswith("actions/upload-artifact@")]
    assert [u["with"]["name"] for u in up] == ["site"] and up[0]["with"]["if-no-files-found"] == "error"


# ---------------------------------------------------------------------------
# audit shape
# ---------------------------------------------------------------------------

@pytest.mark.W8
def test_audit_rejudge_is_a_read_only_matrix_and_report_reads_every_partition():
    js = jobs("audit")
    rj = js["rejudge"]
    assert perms(rj) == {"contents": "read"}
    assert rj["strategy"]["matrix"]["partition"] == "${{ fromJSON(needs.plan.outputs.partitions) }}"
    assert rj["strategy"]["fail-fast"] is False
    names = [n for n in downloads(js["report"]) if n.startswith("numeric-reports-")]
    import ci
    assert names == [f"numeric-reports-{i}" for i in range(ci.MAX_PARTITIONS)]
    assert "audit-report" in runs(js["report"])


@pytest.mark.W8
def test_audit_report_reads_the_lean_rejudge_reports():
    """SR2-03: lean-rejudge uploads `lean-reports`; the report job downloads it into reports/lean-reports,
    the one directory whose reports count for a formal target (SR2-01)."""
    js = jobs("audit")
    assert "lean-rejudge" in js["report"]["needs"]
    lean = [s for s in steps(js["report"]) if str(s.get("uses", "")).startswith("actions/download-artifact@")
            and (s.get("with") or {}).get("name") == "lean-reports"]
    assert len(lean) == 1, lean
    (s,) = lean
    assert s["with"] == {"name": "lean-reports", "path": "reports/lean-reports"}
    assert s["if"] == "needs.lean-rejudge.result != 'skipped'" and s["continue-on-error"] is True


@pytest.mark.req("R-B-128")
def test_audit_report_may_open_issues():
    assert perms(jobs("audit")["report"]).get("issues") == "write"
