# /// script
# requires-python = ">=3.12"
# dependencies = ["pyyaml==6.0.2"]
# ///
"""W6: workflows are safe by construction (static scan).

    uv run tools/dev/checks/w6.py [DIR ...]        # default .github/workflows; exit 1 on any violation

Rules (brief section 6 W6, plus the PRD and DECISIONS rules a static scan can see):
  R1  explicit permissions: a top-level `permissions` key and one on every job; never `write-all`.
  R2  no `pull_request_target` and no `workflow_run` trigger.
  R3  every remote `uses:` is pinned to a full 40-hex commit SHA (docker images to a sha256 digest);
      a reusable-workflow call must be local (`./.github/workflows/...`).
  R4  no `${{ ... }}` expression inside any `run:` script or `actions/github-script` `script:`
      (values reach scripts only through `env:`), so no contributor-controlled value can.
  R5  a job that executes submission code (every job of a pull_request-triggered workflow, any job
      whose id contains "judge", any job running a judge, a verifier or Lean) holds no write
      permission, references no secret, uses no deployment environment and requests no id-token.
  R6  a job holding any write permission runs no judge, verifier, Lean or `uv run --script` on
      repository content other than `tools/`.
  R7  every job sets `timeout-minutes`; every job with steps runs on `ubuntu-24.04` (D-005).
  R8  nothing enables auto-merge (`gh pr merge --auto`, `enablePullRequestAutoMerge`, `auto-merge`).
  R9  every `lake` command line that runs `comparator` passes `--paranoid`; no `lake` command line,
      `env:` value or `with:` value carries `--inadvisably-no-sandbox`.
  R10 (kept for history; subsumed by R11, DECISIONS D-023) a pull_request-triggered workflow saves no cache.
  R11 an allowlist for every step of every job in every workflow (RULES 12, DECISIONS D-023):
      `uses` (compared lowercased) is one of ALLOWED_ACTIONS; `astral-sh/setup-uv` sets
      `enable-cache: false`; `actions/download-artifact` takes only the inputs `name` and `path`
      (no `pattern`, `run-id`, `github-token` or `repository`), so it reads only its own run; no
      local step action (`uses: ./...`); and no run step reads artifacts of another run
      (`gh run download`, `actions/runs/<id>/artifacts`, `actions/artifacts/`). The one cross-run read
      RULES 6 needs, verdict's lookup of an earlier check-pr judge report for the same PR and head
      SHA, lives inside `tools/ci.py verdict` (reviewed, unit-tested Python), never in a workflow.
      A download-artifact step without a literal `name` counts as downloading `targets` (R5).
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path

import yaml

SHA_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_./-]+@[0-9a-f]{40}$")
DOCKER_RE = re.compile(r"^docker://[^@\s]+@sha256:[0-9a-f]{64}$")
LOCAL_WF_RE = re.compile(r"^\./\.github/workflows/[A-Za-z0-9_.-]+\.ya?ml$")
EXPR_RE = re.compile(r"\$\{\{")
EXEC_RE = re.compile(r"judge_numeric|judge_lean|lake\s|lake$|lean\s|verifier\.py|opp(\.py)?\s+verify|"
                     r"uv\s+run\s+(--[^\s]+\s+)*--script\s+(?!tools/)")
AUTO_MERGE_RE = re.compile(r"merge\s+[^\n]*--auto\b|enablePullRequestAutoMerge|auto-merge|automerge", re.I)
COMPARATOR_RE = re.compile(r"lake\s+comparator\b([^\n]*)")
ALLOWED_RUNNER = "ubuntu-24.04"
# R11: the only actions any workflow may use. None of them caches: checkout and the artifact actions
# have no cache; setup-uv's cache is turned off by the required `enable-cache: false`.
ALLOWED_ACTIONS = ("actions/checkout", "actions/upload-artifact", "actions/download-artifact", "astral-sh/setup-uv")
DOWNLOAD_INPUTS = {"name", "path"}
CROSS_RUN_RE = re.compile(r"gh\s+run\s+download|actions/runs/[^\s]*/artifacts|actions/artifacts/", re.I)


@dataclass(frozen=True)
class Violation:
    file: str
    job: str
    rule: str
    message: str

    def __str__(self) -> str:
        return f"{self.file}:{self.job or '-'}: {self.rule} {self.message}"


def _triggers(doc: dict) -> set[str]:
    on = doc.get("on", doc.get(True))     # PyYAML reads the bare key `on` as True
    if isinstance(on, str):
        return {on}
    if isinstance(on, list):
        return {str(x) for x in on}
    if isinstance(on, dict):
        return {str(k) for k in on}
    return set()


def _perm_writes(perms) -> list[str]:
    if perms is None:
        return []
    if isinstance(perms, str):
        return ["write-all"] if perms == "write-all" else []
    if isinstance(perms, dict):
        return [f"{k}: {v}" for k, v in perms.items() if str(v) == "write"]
    return ["unparseable permissions"]


def _steps(job: dict) -> list[dict]:
    s = job.get("steps") or []
    return [x for x in s if isinstance(x, dict)]


def _job_text(job: dict) -> str:
    return yaml.safe_dump(job, sort_keys=True)


def _runs(job: dict) -> list[str]:
    return [str(s["run"]) for s in _steps(job) if "run" in s]


def scan_text(text: str, name: str) -> list[Violation]:
    v: list[Violation] = []
    try:
        doc = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        return [Violation(name, "", "R0", f"not valid YAML: {exc}")]
    if not isinstance(doc, dict):
        return [Violation(name, "", "R0", "not a workflow mapping")]
    trig = _triggers(doc)
    pr_workflow = "pull_request" in trig
    # R2
    for bad in ("pull_request_target", "workflow_run"):
        if bad in trig:
            v.append(Violation(name, "", "R2", f"trigger `{bad}` is forbidden"))
    # R1 top level
    if "permissions" not in doc:
        v.append(Violation(name, "", "R1", "no top-level `permissions`"))
    elif _perm_writes(doc.get("permissions")):
        v.append(Violation(name, "", "R1", f"top-level permissions grant write: {_perm_writes(doc['permissions'])}"))
    # R8, R9 over the whole file
    if AUTO_MERGE_RE.search(text):
        v.append(Violation(name, "", "R8", "auto-merge must never be enabled"))
    # R9 is checked per job below, on command lines, env values and inputs only
    jobs = doc.get("jobs") or {}
    if not isinstance(jobs, dict) or not jobs:
        v.append(Violation(name, "", "R0", "no jobs"))
        return v
    for jid, job in jobs.items():
        jid = str(jid)
        if not isinstance(job, dict):
            v.append(Violation(name, jid, "R0", "job is not a mapping"))
            continue
        perms = job.get("permissions")
        writes = _perm_writes(perms)
        if "permissions" not in job:
            v.append(Violation(name, jid, "R1", "no job-level `permissions`"))
        if perms == "write-all":
            v.append(Violation(name, jid, "R1", "`write-all` is forbidden"))
        # R3
        uses_vals = []
        if "uses" in job:
            uses_vals.append(str(job["uses"]))
            if not LOCAL_WF_RE.match(str(job["uses"])):
                v.append(Violation(name, jid, "R3", f"reusable workflow must be local: {job['uses']}"))
        for s in _steps(job):
            if "uses" in s:
                u = str(s["uses"])
                uses_vals.append(u)
                if u.startswith("./"):
                    continue
                if u.startswith("docker://"):
                    if not DOCKER_RE.match(u):
                        v.append(Violation(name, jid, "R3", f"docker image not pinned by digest: {u}"))
                elif not SHA_RE.match(u):
                    v.append(Violation(name, jid, "R3", f"action not pinned to a commit SHA: {u}"))
        # R4
        for s in _steps(job):
            if "run" in s and EXPR_RE.search(str(s["run"])):
                v.append(Violation(name, jid, "R4", f"`${{{{ }}}}` inside a run script (step {s.get('name', '?')!r}); pass it through env:"))
            if "uses" in s and str(s["uses"]).startswith("actions/github-script@"):
                script = str((s.get("with") or {}).get("script", ""))
                if EXPR_RE.search(script):
                    v.append(Violation(name, jid, "R4", "`${{ }}` inside a github-script script"))
        # R9
        for st in _steps(job):
            for line in str(st.get("run", "")).splitlines():
                if re.search(r"(^|[\s;&|(])lake(\s|$)", line):
                    if "--inadvisably-no-sandbox" in line:
                        v.append(Violation(name, jid, "R9", "`--inadvisably-no-sandbox` on a lake command line"))
                    if re.search(r"\bcomparator\b", line) and "--paranoid" not in line:
                        v.append(Violation(name, jid, "R9", "`lake comparator` without `--paranoid`"))
            for k, val in list((st.get("env") or {}).items()) + list((st.get("with") or {}).items()):
                if "--inadvisably-no-sandbox" in str(val):
                    v.append(Violation(name, jid, "R9", f"`--inadvisably-no-sandbox` in {k}"))
        for k, val in (job.get("env") or {}).items():
            if "--inadvisably-no-sandbox" in str(val):
                v.append(Violation(name, jid, "R9", f"`--inadvisably-no-sandbox` in job env {k}"))
        # R5 / R6
        runs = "\n".join(_runs(job))
        def _base(u):
            return str(u).split("@", 1)[0].lower()
        downloads_targets = any(_base(st.get("uses", "")) == "actions/download-artifact"
                                and str({str(k).lower(): x for k, x in (st.get("with") or {}).items()}.get("name", "targets"))
                                .lower() == "targets" for st in _steps(job))
        executes = pr_workflow or "judge" in jid.lower() or bool(EXEC_RE.search(runs)) or downloads_targets
        jt = _job_text(job)
        if executes:
            if writes:
                v.append(Violation(name, jid, "R5", f"job executes submission code but holds write permission: {writes}"))
            if re.search(r"secrets\.", jt):
                v.append(Violation(name, jid, "R5", "job executes submission code but references a secret"))
            if "environment" in job:
                v.append(Violation(name, jid, "R5", "job executes submission code but uses a deployment environment"))
            if isinstance(perms, dict) and str(perms.get("id-token")) == "write":
                v.append(Violation(name, jid, "R5", "job executes submission code but requests an id-token"))
            if "uses" in job and str(job.get("secrets", "")) == "inherit":
                v.append(Violation(name, jid, "R5", "reusable call passes `secrets: inherit` from a submission-executing context"))
        # R11, every job
        for st in _steps(job):
            u = str(st.get("uses", "")).strip()
            w = {str(k).lower(): x for k, x in (st.get("with") or {}).items()}
            if u:
                if u.startswith("./"):
                    v.append(Violation(name, jid, "R11", f"local step action {u} is not allowed (the scan cannot see into it)"))
                elif _base(u) not in ALLOWED_ACTIONS:
                    v.append(Violation(name, jid, "R11", f"action {_base(u)} is not on the allowlist"))
                if _base(u) == "astral-sh/setup-uv" and str(w.get("enable-cache", "")).lower() != "false":
                    v.append(Violation(name, jid, "R11", "setup-uv needs `enable-cache: false`"))
                if _base(u) == "actions/download-artifact" and set(w) - DOWNLOAD_INPUTS:
                    v.append(Violation(name, jid, "R11", f"download-artifact inputs {sorted(set(w) - DOWNLOAD_INPUTS)} are not allowed (own run only)"))
            if CROSS_RUN_RE.search(str(st.get("run", ""))):
                v.append(Violation(name, jid, "R11", "a run step reads artifacts of another run"))
        if writes and EXEC_RE.search(runs):
            v.append(Violation(name, jid, "R6", "a job with write permission runs a judge, verifier or Lean"))
        # R7
        if "timeout-minutes" not in job and "uses" not in job:
            v.append(Violation(name, jid, "R7", "no `timeout-minutes`"))
        if "uses" not in job and str(job.get("runs-on")) != ALLOWED_RUNNER:
            v.append(Violation(name, jid, "R7", f"runs-on must be `{ALLOWED_RUNNER}`, is {job.get('runs-on')!r}"))
        # R10
        if pr_workflow:
            for s in _steps(job):
                u = str(s.get("uses", ""))
                if u.startswith("astral-sh/setup-uv@"):
                    if str((s.get("with") or {}).get("enable-cache", "")).lower() != "false":
                        v.append(Violation(name, jid, "R10", "setup-uv in a PR workflow must set `enable-cache: false`"))
                if u.startswith("actions/cache@") or u.startswith("actions/cache/save@"):
                    v.append(Violation(name, jid, "R10", "a PR workflow must not save a cache"))
    return v


def scan_dir(d: Path) -> tuple[list[Path], list[Violation]]:
    files = sorted([*d.glob("*.yml"), *d.glob("*.yaml")])
    out: list[Violation] = []
    for f in files:
        out += scan_text(f.read_text(encoding="utf-8"), f.name)
    return files, out


def main(argv: list[str]) -> int:
    dirs = [Path(a) for a in argv] or [Path(".github/workflows")]
    total = 0
    for d in dirs:
        files, vs = scan_dir(d)
        for f in files:
            print(f"scanned {d.name}/{f.name}")
        for x in vs:
            print(f"VIOLATION {x}")
        total += len(vs)
        print(f"{d}: {len(files)} workflow(s), {len(vs)} violation(s)")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
