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
  R9  every `lake comparator` call passes `--paranoid`; `--inadvisably-no-sandbox` never appears.
  R10 a pull_request-triggered workflow saves no cache: `astral-sh/setup-uv` sets `enable-cache: false`,
      and `actions/cache` (save) is not used (only `actions/cache/restore`).
  R11 no job in any workflow saves or restores a cache (RULES 12): no `actions/cache*`, every
      `astral-sh/setup-uv` sets `enable-cache: false`, no step passes a `cache` input, and no step uses
      a local action (`uses: ./...`), which this scan cannot see into. A job that executes submission
      code (R5, or any job that downloads the `targets` artifact) uses only actions/checkout,
      actions/upload-artifact, actions/download-artifact and astral-sh/setup-uv, and its
      download-artifact steps take no `run-id` or `github-token` (no channel from another run).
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
EXEC_ALLOWED_ACTIONS = ("actions/checkout", "actions/upload-artifact", "actions/download-artifact", "astral-sh/setup-uv")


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
    if "--inadvisably-no-sandbox" in text:
        v.append(Violation(name, "", "R9", "`--inadvisably-no-sandbox` is forbidden"))
    for m in COMPARATOR_RE.finditer(text):
        if "--paranoid" not in m.group(1):
            v.append(Violation(name, "", "R9", "`lake comparator` without `--paranoid`"))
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
        # R5 / R6
        runs = "\n".join(_runs(job))
        downloads_targets = any(str(st.get("uses", "")).startswith("actions/download-artifact@")
                                and str((st.get("with") or {}).get("name", "")) == "targets" for st in _steps(job))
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
            for st in _steps(job):
                u = str(st.get("uses", ""))
                base = u.split("@", 1)[0]
                if u and not u.startswith("./") and base not in EXEC_ALLOWED_ACTIONS:
                    v.append(Violation(name, jid, "R11", f"action {base} is not allowed in a job that executes submission code"))
                if base == "actions/download-artifact" and \
                        {"run-id", "github-token", "repository"} & set((st.get("with") or {})):
                    v.append(Violation(name, jid, "R11", "download-artifact from another run in a job that executes submission code"))
        # R11, every job
        for st in _steps(job):
            u = str(st.get("uses", ""))
            w = st.get("with") or {}
            if u.startswith("./"):
                v.append(Violation(name, jid, "R11", f"local step action {u} is not allowed (the scan cannot see into it)"))
            if u.startswith("actions/cache"):
                v.append(Violation(name, jid, "R11", "no workflow may save or restore a cache"))
            if u.startswith("astral-sh/setup-uv@") and str(w.get("enable-cache", "")).lower() != "false":
                v.append(Violation(name, jid, "R11", "setup-uv needs `enable-cache: false`"))
            if isinstance(w, dict) and any(str(k).lower() in ("cache", "cache-dependency-path", "use-cache")
                                           and str(val).lower() not in ("false", "") for k, val in w.items()):
                v.append(Violation(name, jid, "R11", f"step {u or st.get('name', '?')} passes a cache input"))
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
