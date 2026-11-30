# /// script
# requires-python = ">=3.12"
# dependencies = ["pyyaml==6.0.2"]
# [tool.uv]
# exclude-newer = "2026-11-01T00:00:00Z"
# ///
"""W6: workflows are safe by construction (static scan, closed world).

    uv run tools/dev/checks/w6.py [DIR ...]   # default .github/workflows; exit 1 on any violation,
                                              # on a missing or empty directory, or on a ci.py breach

The scan accepts only the shapes it models; anything else is a violation (re-review P2R4: four rounds
of bypasses came from shapes a deny-list did not model). Rules:
  R0  structure: strict YAML (no duplicate keys, anchors, aliases or merge keys); workflow, job and
      step keys from closed, case-exact sets (no `container`, no `services`); `steps` a non-empty list
      of mappings, each with exactly one of `uses` and `run`; `with`/`env` mappings of scalars; `shell`
      and `defaults.run.shell` only `bash`; triggers from a closed set; a job-level `uses` names a
      workflow file in the same directory.
  R1  explicit permissions: top level exactly `{}`; every job a mapping of the scopes contents,
      issues, pull-requests and actions with read/none, and write only for contents and issues.
  R2  no `pull_request_target` and no `workflow_run` trigger.
  R3  every step `uses` is exactly one of the D-012 pins (name and commit); a job `uses` is local.
  R4  no `${{ ... }}` inside a `run` script; `${{ }}` inside `env`/`with` values uses only context
      paths, `||`, `&&`, `==`, `!=`, `!`, parentheses, `toJSON(...)` and plain quoted words.
  R5  a job that executes submission code (every job of a pull_request(-review) workflow, any job
      whose id contains "judge", any job running a judge, a verifier or Lean, any job downloading an
      artifact that is not on SAFE_DOWNLOADS) holds no write permission, references no secret, uses
      no deployment environment and passes no secrets to a reusable workflow.
  R6  a job holding any write permission runs no judge, verifier, Lean or `uv run --script` on
      repository content other than `tools/`.
  R7  every job sets `timeout-minutes`; every job with steps runs on `ubuntu-24.04` (D-005).
  R8  nothing enables auto-merge.
  R9  the literals `inadvisably`, `no-sandbox` and `--unsandboxed` appear nowhere in the file
      (comments included), and no run script invokes `lake`, `lean` or `comparator` directly:
      the Lean judge runs only through `tools/judge_lean.py`, which always passes `--paranoid`.
  R11 no cache and no cross-run read (RULES 12, DECISIONS D-023): actions only from ALLOWED_ACTIONS,
      each with a closed set of case-exact inputs; checkout sets `persist-credentials: false`;
      setup-uv sets `enable-cache: false`; download-artifact takes only a literal known `name` and a
      `path`; upload names are known; the file never names the GitHub API, the artifact, cache or
      runtime services, or `gh` subcommands that read runs (text ban, comments included).
      In `tools/ci.py`, the only code that lists or downloads another run's artifacts or jobs is
      CROSS_RUN_FUNCS, called only from `cmd_verdict` (RULES 6, 12).
  R12 tokens: `github.token` appears only as the value `${{ github.token }}` of a step `env` key
      `GH_TOKEN`, on a step whose `run` is one line `uv run <p>/tools/ci.py <sub> ...` with no
      `working-directory` and no `shell`, where `<p>` is the path of a checkout of a trusted ref in
      the same job, and whose other env keys are on TOKEN_ENV. In a job that executes submission code
      every token step comes before every other run step. `secrets.GITHUB_TOKEN` never appears; other
      secrets only from ALLOWED_SECRETS, only in step `env`.
  R13 closed world for what runs (SEC-02): every `run` is either (a) exactly one line
      `uv run <p>/tools/ci.py <sub> <args>`, where `<p>` is a checkout of a trusted ref in the same job,
      `<sub>` is a ci.py subcommand (CI_SUBCOMMANDS) and each argument is a plain word or `"$VAR"` as
      the value of the `--flag` before it (shlex tokens must agree with the raw text), or (b) a script
      whose sha256 is on HASHED_SCRIPTS for that `<file>:<job>`. The subcommands that run submission
      code (`judge`, `platform-checks`, `problem-checks` without `--no-tests`) never run in a job that
      holds a token, a write permission or a secret. Every checkout is of a trusted ref, or, in a
      pull_request workflow, exactly the PR head (data, never `<p>`), or of a records commit a trusted
      job pinned. `needs.<job>.outputs.*` is trusted only from a job of the same workflow that runs no
      submission code. Every `env` key is on ENV_KEYS.
  R14 reusable workflows: only the calls on CALLS (caller file, callee file), with exactly the inputs
      it names: `kind` a literal and every SHA input built only from trusted `needs` outputs. A call
      job never passes `secrets`; a call to a callee that executes submission code holds no write
      permission. A file with a `workflow_call` trigger is a known callee.
  R15 artifacts are bound to the job that makes them: a job uploads only the names of its class
      (UPLOAD_CLASSES, by job id), and a job that runs submission code uploads none of the trusted
      hand-off artifacts (gate, targets, plan, pending, site, reverify).
  R16 a job `verdict` runs with exactly `if: always()` and needs every other job of its workflow.
"""
from __future__ import annotations

import ast
import hashlib
import re
import shlex
import sys
from dataclasses import dataclass
from pathlib import Path

import yaml

# D-012 pins: the full `uses` string, compared exactly (re-review P2R4-01).
PINS = {
    "actions/checkout": "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1",
    "actions/upload-artifact": "actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9",
    "actions/download-artifact": "actions/download-artifact@9000827ccba6bdab643e8b6fd33ac0654aef8333",
    "astral-sh/setup-uv": "astral-sh/setup-uv@1db35dd8eee11c5894872e0b383ae6c406cf738d",
}
ALLOWED_ACTIONS = tuple(PINS)
ACTION_INPUTS = {
    "actions/checkout": {"ref", "path", "fetch-depth", "persist-credentials"},
    "actions/upload-artifact": {"name", "path", "if-no-files-found", "retention-days"},
    "actions/download-artifact": {"name", "path", "skip-decompress"},
    "astral-sh/setup-uv": {"enable-cache", "version"},
}
UV_VERSION = "0.13.4"           # setup-uv always pins this uv (SEC-05)
# SEC-11: deploy reads the `site` archive as uploaded (to check its digest); no other download may
# skip decompression.
RAW_DOWNLOADS = {"site"}
# Artifact names. A download of anything outside SAFE_DOWNLOADS (above all `targets`) makes the job
# executing (R5). Uploads and downloads must name a KNOWN artifact.
SAFE_DOWNLOADS = {"plan", "gate", "pending", "site", "numeric-reports", "lean-reports", "reverify"}
SAFE_DOWNLOAD_RE = re.compile(r"^numeric-reports-[0-9]{1,2}$")
KNOWN_ARTIFACTS = SAFE_DOWNLOADS | {"targets", "lean-judge-logs"}
UPLOAD_EXPR_NAMES = {"numeric-reports-${{ matrix.partition }}"}
ALLOWED_SECRETS = {"NETLIFY_AUTH_TOKEN", "NETLIFY_SITE_ID"}
TRIGGERS = {"pull_request", "pull_request_review", "push", "schedule", "workflow_dispatch", "workflow_call"}
PR_TRIGGERS = {"pull_request", "pull_request_review"}
WORKFLOW_KEYS = {"name", "on", "permissions", "concurrency", "jobs"}
JOB_KEYS = {"name", "runs-on", "timeout-minutes", "permissions", "outputs", "steps", "needs", "if", "strategy",
            "environment", "uses", "with", "secrets", "defaults", "env", "concurrency", "continue-on-error"}
STEP_KEYS = {"id", "name", "if", "uses", "with", "run", "env", "continue-on-error", "timeout-minutes",
             "working-directory", "shell"}
PERM_SCOPES = {"contents", "issues", "pull-requests", "actions"}
WRITE_SCOPES = {"contents", "issues"}
# A checkout ref is trusted when every context it names is one of these (github.sha only outside
# pull_request workflows, where it is the merge commit).
TRUSTED_REF_CONTEXTS = {"github.event.pull_request.base.sha", "github.event.repository.default_branch",
                        "inputs.main_sha"}
TRUSTED_REF_NEEDS = re.compile(r"^needs\.[a-z0-9-]+\.outputs\.main_sha$")
CROSS_RUN_FUNCS = {"earlier_lean_report", "_artifact_json"}
CROSS_RUN_CALLERS = CROSS_RUN_FUNCS | {"cmd_verdict"}
CROSS_RUN_PATH_RE = re.compile(r"/artifacts|/jobs|/logs")

LOCAL_WF_RE = re.compile(r"^\./\.github/workflows/([A-Za-z0-9_.-]+\.ya?ml)$")
EXPR_RE = re.compile(r"\$\{\{(.*?)\}\}", re.S)
EXPR_TOKEN_RE = re.compile(r"\s+|\|\||&&|==|!=|!|\(|\)|toJSON(?=\()|'[A-Za-z0-9_.]*'|[0-9]+|"
                           r"[A-Za-z_][A-Za-z0-9_-]*(\.[A-Za-z_*][A-Za-z0-9_-]*)*")
EXEC_RE = re.compile(r"judge_numeric|judge_lean|ci\.py\s+judge\b|lake\s|lake$|lean\s|verifier\.py|"
                     r"opp(\.py)?\s+verify|pytest|uv\s+run\s+(--[^\s]+\s+)*--script\s+(?!tools/)")
AUTO_MERGE_RE = re.compile(r"merge\s+[^\n]*--auto\b|enablePullRequestAutoMerge|auto-merge|automerge", re.I)
SANDBOX_TEXT_RE = re.compile(r"inadvisably|no-sandbox|--unsandboxed", re.I)
WRAPPERS = {"sudo", "env", "exec", "time", "nice", "command", "xargs", "nohup", "timeout", "!", "if", "while", "until"}
LEAN_COMMANDS = {"lake", "lean", "leanchecker", "comparator"}
VAR_COMMANDS = {"$OPP_BWRAP"}   # the sandbox binary, installed by path in lean-judge.yml
NESTED_SHELLS = {"eval", "bash", "sh", "dash", "zsh", "source", "."}
CROSS_RUN_TEXT_RE = re.compile(
    r"\bgh\s+(run|api|cache|workflow|release)\b|api\.github\.com|GITHUB_API_URL|/actions/(runs|artifacts|jobs|caches)"
    r"|_apis/|ACTIONS_(CACHE|RESULTS|RUNTIME|ID_TOKEN)_|CacheService|@actions/(cache|artifact|github)\b"
    r"|actions/cache\b|github-script", re.I)
TOKEN_RE = re.compile(r"github\.token|secrets\.GITHUB_TOKEN|secrets\s*\[", re.I)
TOKEN_STEP_RE = re.compile(r'^uv run ([a-z0-9-]+)/tools/ci\.py [a-z][a-z-]*( ([A-Za-z0-9_./=-]+|"\$[A-Z_][A-Z0-9_]*"))*$')
CI_LINE_RE = re.compile(r'^uv run ([a-z0-9-]+)/tools/ci\.py ([a-z][a-z-]*)((?: (?:[A-Za-z0-9_./=-]+|"\$[A-Z_][A-Z0-9_]*"))*)$')
ALLOWED_RUNNER = "ubuntu-24.04"
RESERVED_ENV_RE = re.compile(r"^(INPUT_|ACTIONS_|GITHUB_|RUNNER_|CI$)", re.I)

# R13: the ci.py subcommands (tools/ci.py build_parser; tests/dev/test_w6_scan.py keeps them equal).
CI_SUBCOMMANDS = {"gate", "judge", "verdict", "problem-checks", "formal-env-checks", "catalog-checks",
                  "decision-checks", "platform-checks", "plan-record", "plan-reference", "write-records",
                  "audit-report", "first-seen", "pending-snapshot", "resolve-pins", "stage-site", "audit-plan",
                  "browser-setup"}
# and problem-checks without --no-tests; browser-setup runs code fetched at run time (Playwright, its
# Chromium, apt packages through sudo), so it is held to the same rule: no write permission, no secret
CI_EXECUTING = {"judge", "platform-checks", "browser-setup"}
# R13 (b): every other script, pinned by the sha256 of its exact text to the `<file>:<job>` places it
# may run in, and whether it runs submission code. A change to one of these scripts is a review item:
# the scanner prints the new hash in its violation.
_LJ = frozenset({"lean-judge.yml:lean-judge"})
_FE = frozenset({"check-pr.yml:formal-env-checks"})
HASHED_SCRIPTS: dict[str, tuple[frozenset[str], bool]] = {
    # lean-judge.yml: the main_sha guard, runner facts, bubblewrap build, userns gate, toolchain, prefetch;
    # check-pr.yml formal-env-checks runs the bubblewrap build and the userns gate unchanged
    "ad0d13aed57bc8b1ef8c1f16219440aa8b2e57c4db11aab8af47be3829ad7017": (_LJ, False),
    "769fa8f3d1d625a955ef101f820287b333dece871efcf52c3c6b10b72930963e": (_LJ, False),
    "664b33285fb94387a78fbfaeaaaf91dc4c0b27f9fd8768494660b45362cc5393": (_LJ | _FE, False),
    "84dfb143dc7386d1ef82cc8b6f7bcbecae9240ca4ce58350ef9203979207ea59": (_LJ | _FE, False),
    "57b47f20cdc485e3b590a5eaa7665a55edebeff839dd953593bde5de02da73c3": (_LJ, False),
    "d67c876611214a463e6928c8f9672f454f8414b47fe17ed5716201387e075133": (_LJ, False),
    # lean-judge.yml: the credential fixture (writes the marker file, runs nothing)
    "08206b25a6ef1a59ff9ab674119bb73f4371785a9bf6ac6552aec0e3e48521f6": (_LJ, False),
    # lean-judge.yml: judging the targets, and the W7 fixtures through run_lean (submission code)
    "c81e1c149abb03c7ff796f80911e30810f9637d69beccf8e97a29bae9bc330c8": (_LJ, True),
    "dfd42057d45c33a585f3f9076fe86eeb27cbdad8afd22e6df05a02e6e63fac0f": (_LJ, True),
    # lean-judge.yml: the formal-env route's fixture test in fixture mode (submission code: the fixtures)
    "c5e56b544d8b09895243a9e1c4b50a6e99bd1f4c85eccc9482968bdf1a50099a": (_LJ, True),
    # check-pr.yml formal-env-checks (E2E-03), after ci.py staged the PR head's validated environment
    # files over base/formal: runner facts and free disk, the toolchain the staged lean-toolchain names
    # (tarball pinned by sha256 on base), then the prefetch (it fetches and builds the PR-named package
    # commits, so it runs PR-named code) and the judge fixtures through run_lean in that environment
    "fbc83c115afe451f574e33c96d9e509e5c77c9aa358ed78b3b7af31746ed0a8a": (_FE, False),
    "006869b97cd8c7618e093176fdd4b1cf45803a20fea0814dbc853978fd8ae6ad": (_FE, False),
    "195f173f85e2040dcb79158804b30efc2d99dcd2da2d4dc19e7eef2da26f862a": (_FE, True),
    "9cbe172367da74ee49b8efb5272db4c5c88e00dee14e0c2f11db11eed51321a3": (_FE, True),
    # build-deploy.yml build: the site address check (the repository variable OPP_SITE_URL, through env),
    # then build_index and build_site from main at the pinned commit with that address as --base-url
    "62a2c5dcf2e1a371d67b9c3c1887e5cea473c0055057290d2c4a5694b5b53c55": (frozenset({"build-deploy.yml:build"}), False),
    "cd797f4d97677d5d1a143154440d78e6d941d97f2924d1cff7b3f70775e3efb0": (frozenset({"build-deploy.yml:build"}), False),
    # the deploy jobs (build-deploy.yml's, and record.yml's for a record run, E2E-10): the secret check,
    # the site digest check (SEC-11), the Netlify deploy
    "0262077101c8c1c37cabda8c1a6284b3a0aa155f78ee8b9aae1c1659ab1ad3e4":
        (frozenset({"build-deploy.yml:deploy", "record.yml:deploy"}), False),
    "ac783762aa63925e17e598a9b24cd278fc645470375a072d28501b7da9a2f577":
        (frozenset({"build-deploy.yml:deploy", "record.yml:deploy"}), False),
    "ef641e730f285b2bece6550bc3d44ab2b2854e9b9f521c72c325fb02b08789e8":
        (frozenset({"build-deploy.yml:deploy", "record.yml:deploy"}), False),
}
CHECKOUT_PATH_RE = re.compile(r"^[A-Za-z0-9_-]+$")
# An artifact lands in its own directory: relative and plain, or under the runner's temp directory. It
# never lands in or over a checkout (an artifact a job running submission code uploaded, unpacked over
# base/tools, would be run by the next ci.py step).
DOWNLOAD_PATH_RE = re.compile(r"^(\$\{\{ runner\.temp \}\}/)?[A-Za-z0-9_-]+(/[A-Za-z0-9_-]+)*$")
PR_HEAD_REF = "${{ github.event.pull_request.head.sha || github.sha }}"
TRUSTED_NEEDS_OUTPUT = re.compile(r"^needs\.([a-z0-9-]+)\.outputs\.(main_sha|records_sha)$")
FIXTURE_IF = "${{ !inputs.kind }}"
# R12/R13: env keys. A token step carries only TOKEN_ENV; any env mapping only ENV_KEYS (no BASH_ENV,
# LD_PRELOAD, PYTHONPATH, UV_* or other loader and interpreter hooks).
TOKEN_ENV = {"GH_TOKEN", "OPP_NEEDS", "OPP_MAIN_SHA", "OPP_RECORDS_SHA", "OPP_PARTITIONS", "OPP_REFERENCE",
             "MAIN_SHA", "RECORDS_SHA"}
ENV_KEYS = TOKEN_ENV | {"PARTITION", "PARTITIONS", "NETLIFY_AUTH_TOKEN", "NETLIFY_SITE_ID", "BWRAP_VERSION",
                        "BWRAP_SHA256", "OPP_BWRAP", "JUDGE_KIND", "OPP_W7_OUT", "OPP_W7_MARKER_FILE",
                        "OPP_SITE_URL", "OPP_SITE_DIGEST"}
# R14: the reusable calls. TRUSTED marks an input that must be built only from trusted needs outputs.
TRUSTED = object()
CALLS = {
    ("check-pr.yml", "lean-judge.yml"): {"kind": "pr-check", "main_sha": TRUSTED},
    ("record.yml", "lean-judge.yml"): {"kind": "record", "main_sha": TRUSTED},
    ("audit.yml", "lean-judge.yml"): {"kind": "audit", "main_sha": TRUSTED},
    ("record.yml", "build-deploy.yml"): {"main_sha": TRUSTED, "records_sha": TRUSTED, "called": True},
}
CALL_REQUIRED = {"lean-judge.yml": {"kind", "main_sha"}, "build-deploy.yml": {"main_sha", "called"}}
CALLEES = {"lean-judge.yml", "build-deploy.yml"}
EXECUTING_CALLEES = {"lean-judge.yml"}
PR_CALLED = {callee for (caller, callee) in CALLS if caller == "check-pr.yml"}
# R15: upload names per job class (job id); the trusted hand-offs never come from a job that runs
# submission code.
UPLOAD_CLASSES = [
    (re.compile(r"^gate$"), {"gate", "targets"}),
    (re.compile(r"^([a-z]+-)?plan$"), {"plan", "targets"}),
    (re.compile(r"^snapshot$"), {"pending"}),
    (re.compile(r"^build$"), {"site"}),
    (re.compile(r"^problem-approvals$"), {"reverify"}),
    (re.compile(r"judge"), {"numeric-reports", "lean-reports", "lean-judge-logs"} | UPLOAD_EXPR_NAMES),
]
HANDOFF_ARTIFACTS = {"gate", "targets", "plan", "pending", "site", "reverify"}


@dataclass(frozen=True)
class Violation:
    file: str
    job: str
    rule: str
    message: str

    def __str__(self) -> str:
        return f"{self.file}:{self.job or '-'}: {self.rule} {self.message}"


class StrictLoader(yaml.SafeLoader):
    """Safe YAML with no duplicate keys, anchors, aliases or merge keys."""

    def compose_node(self, parent, index):
        ev = self.peek_event()
        if isinstance(ev, yaml.AliasEvent):
            raise yaml.YAMLError("YAML aliases are not allowed")
        if getattr(ev, "anchor", None):
            raise yaml.YAMLError("YAML anchors are not allowed")
        return super().compose_node(parent, index)

    def construct_mapping(self, node, deep=False):
        seen = set()
        for k, _ in node.value:
            if k.tag == "tag:yaml.org,2002:merge":
                raise yaml.YAMLError("YAML merge keys are not allowed")
            key = self.construct_object(k, deep=True)
            if key in seen:
                raise yaml.YAMLError(f"duplicate key {key!r}")
            seen.add(key)
        return super().construct_mapping(node, deep)


def _scalar(x) -> bool:
    return isinstance(x, (str, int, float, bool)) and not isinstance(x, type(None))


def _expr_ok(value: str) -> bool:
    """Every ${{ }} in value uses only the R4 expression grammar."""
    for m in EXPR_RE.finditer(value):
        body, pos = m.group(1), 0
        while pos < len(body):
            t = EXPR_TOKEN_RE.match(body, pos)
            if not t or t.end() == pos:
                return False
            pos = t.end()
    return value.count("${{") == len(EXPR_RE.findall(value))


def _contexts(value: str) -> set[str]:
    out = set()
    for m in EXPR_RE.finditer(value):
        out |= {t for t in re.findall(r"[A-Za-z_][A-Za-z0-9_-]*(?:\.[A-Za-z_*][A-Za-z0-9_-]*)+", m.group(1))}
    return out


def _logical_lines(script: str) -> list[str]:
    return script.replace("\\\n", " ").splitlines()


def scan_text(text: str, name: str, siblings: set[str] | None = None) -> list[Violation]:
    v: list[Violation] = []

    def add(job, rule, msg):
        v.append(Violation(name, job, rule, msg))

    try:
        doc = yaml.load(text, Loader=StrictLoader)  # noqa: S506 (StrictLoader is a SafeLoader)
    except yaml.YAMLError as exc:
        return [Violation(name, "", "R0", f"not strict YAML: {exc}")]
    if not isinstance(doc, dict):
        return [Violation(name, "", "R0", "not a workflow mapping")]
    # file-wide text bans
    if AUTO_MERGE_RE.search(text):
        add("", "R8", "auto-merge must never be enabled")
    for m in SANDBOX_TEXT_RE.finditer(text):
        add("", "R9", f"the literal {m.group(0)!r} is banned in workflows (the Lean judge always sandboxes)")
    for m in CROSS_RUN_TEXT_RE.finditer(text):
        add("", "R11", f"{m.group(0)!r}: workflows never reach the GitHub API, other runs, caches or the runtime "
                       "services directly (only tools/ci.py does)")
    for m in re.finditer(r"secrets\.([A-Za-z0-9_]+)", text):
        if m.group(1) not in ALLOWED_SECRETS:
            add("", "R12", f"secret {m.group(1)} is not allowed")
    if re.search(r"secrets\.GITHUB_TOKEN|secrets\s*\[", text, re.I):
        add("", "R12", "use `${{ github.token }}` on a ci.py step, never secrets.GITHUB_TOKEN or secrets[...]")
    # workflow keys
    keys = {("on" if k is True else k) for k in doc}
    for k in doc:
        if k is not True and not isinstance(k, str):
            add("", "R0", f"non-string workflow key {k!r}")
    for k in sorted(str(k) for k in keys - WORKFLOW_KEYS):
        add("", "R0", f"workflow key `{k}` is not allowed")
    on = doc.get(True, doc.get("on"))
    if isinstance(on, str):
        trig = {on}
    elif isinstance(on, list):
        trig = {str(x) for x in on}
    elif isinstance(on, dict):
        trig = {str(k) for k in on}
    else:
        trig = set()
        add("", "R0", "no triggers")
    for bad in ("pull_request_target", "workflow_run"):
        if bad in trig:
            add("", "R2", f"trigger `{bad}` is forbidden")
    for t in sorted(trig - TRIGGERS - {"pull_request_target", "workflow_run"}):
        add("", "R0", f"trigger `{t}` is not allowed")
    pr_workflow = bool(trig & PR_TRIGGERS)
    if "workflow_call" in trig and name not in CALLEES:
        add("", "R14", f"`{name}` has a workflow_call trigger but is not a known callee {sorted(CALLEES)}")
    if "permissions" not in doc:
        add("", "R1", "no top-level `permissions`")
    elif doc["permissions"] != {}:
        add("", "R1", f"top-level permissions must be {{}}, are {doc['permissions']!r}")
    jobs = doc.get("jobs")
    if not isinstance(jobs, dict) or not jobs:
        add("", "R0", "no jobs")
        return v
    trusted_jobs = {j for j, job in jobs.items() if isinstance(j, str) and isinstance(job, dict)
                    and not _runs_submission_code(j, job)}
    ctx = {"name": name, "pr": pr_workflow, "trusted_jobs": trusted_jobs, "jobs": jobs,
           "pr_called": name in PR_CALLED}
    for jid, job in jobs.items():
        if not isinstance(jid, str):
            add(str(jid), "R0", "non-string job id")
            continue
        if not isinstance(job, dict):
            add(jid, "R0", "job is not a mapping")
            continue
        _scan_job(jid, job, pr_workflow, siblings, add, ctx)
    return v


def ci_line(script) -> tuple[str, str, list[str]] | None:
    """R13 (a): (<p>, <sub>, args) of a one-line `uv run <p>/tools/ci.py <sub> <args>`, or None. The raw
    words and the shell's words (shlex) must agree, and `"$VAR"` only follows a `--flag`."""
    if not isinstance(script, str):
        return None
    s = script.strip()
    m = CI_LINE_RE.match(s)
    if not m or "\n" in s:
        return None
    raw = s.split(" ")
    try:
        if shlex.split(s) != [t[1:-1] if t.startswith('"') else t for t in raw]:
            return None
    except ValueError:
        return None
    args = raw[4:]
    for i, a in enumerate(args):
        if a.startswith('"') and (i == 0 or not args[i - 1].startswith("--") or "=" in args[i - 1]):
            return None
    return m.group(1), m.group(2), args


def _ci_executes(sub: str, args: list[str]) -> bool:
    return sub in CI_EXECUTING or (sub == "problem-checks" and "--no-tests" not in args)


def _runs_submission_code(jid: str, job: dict) -> bool:
    """Whether a job runs submission or PR code (its outputs and uploads are then untrusted). Anything
    the scanner cannot read counts as running it."""
    if "uses" in job:
        m = LOCAL_WF_RE.match(str(job["uses"]))
        return not m or m.group(1) in EXECUTING_CALLEES
    if "judge" in jid.lower():
        return True
    steps = job.get("steps")
    if not isinstance(steps, list):
        return True
    for st in steps:
        if not isinstance(st, dict):
            return True
        if "run" in st:
            r = st["run"]
            if not isinstance(r, str) or EXEC_RE.search(r):
                return True
            line = ci_line(r)
            if line is not None and _ci_executes(line[1], line[2]):
                return True
            if line is None:
                pinned = HASHED_SCRIPTS.get(hashlib.sha256(r.encode("utf-8")).hexdigest())
                if pinned is None or pinned[1]:
                    return True
        u = str(st.get("uses", ""))
        if u.split("@", 1)[0] == "actions/download-artifact":
            nm = (st.get("with") or {}).get("name") if isinstance(st.get("with"), dict) else None
            if not (isinstance(nm, str) and (nm in SAFE_DOWNLOADS or SAFE_DOWNLOAD_RE.match(nm))):
                return True
    return False


def _needs_trusted(expr, ctx) -> bool:
    """An expression whose every context is needs.<job>.outputs.main_sha|records_sha of a job of the same
    workflow that runs no submission code."""
    if not isinstance(expr, str) or not expr.startswith("${{") or not expr.endswith("}}") or expr.count("${{") != 1 \
            or not _expr_ok(expr):
        return False
    found = _contexts(expr)
    return bool(found) and all((m := TRUSTED_NEEDS_OUTPUT.match(c)) and m.group(1) in ctx["trusted_jobs"]
                               for c in found)


def _scan_job(jid, job, pr_workflow, siblings, add, ctx=None):
    ctx = ctx or {"name": "", "pr": pr_workflow, "trusted_jobs": set(), "jobs": {}, "pr_called": False}
    for k in job:
        if not isinstance(k, str) or k not in JOB_KEYS:
            add(jid, "R0", f"job key `{k}` is not allowed")
    # permissions
    perms = job.get("permissions")
    writes = []
    if "permissions" not in job:
        add(jid, "R1", "no job-level `permissions`")
    elif not isinstance(perms, dict):
        add(jid, "R1", f"job permissions must be a mapping of scopes, are {perms!r}")
    else:
        for scope, level in perms.items():
            if scope not in PERM_SCOPES:
                add(jid, "R1", f"permission scope `{scope}` is not allowed")
            elif level == "write" and scope in WRITE_SCOPES:
                writes.append(f"{scope}: write")
            elif level not in ("read", "none"):
                add(jid, "R1", f"permission `{scope}: {level}` is not allowed")
    for k in ("env", "with", "outputs"):
        if k in job:
            _mapping_of_scalars(jid, f"job {k}", job[k], add, exprs=(k != "outputs"))
    if "defaults" in job and job["defaults"] != {"run": {"shell": "bash"}}:
        add(jid, "R0", "job `defaults` may only be `run: {shell: bash}`")
    if "secrets" in job and job["secrets"] != "inherit":
        add(jid, "R0", "job `secrets` may only be `inherit`")
    if isinstance(job.get("env"), dict):
        _env_keys(jid, "job env", job["env"], add)
    # R16 the verdict
    if jid == "verdict":
        if job.get("if") != "always()":
            add(jid, "R16", f"verdict must run with exactly `if: always()`, has {job.get('if')!r}")
        needs = job.get("needs")
        needs = [needs] if isinstance(needs, str) else needs if isinstance(needs, list) else []
        others = {j for j in ctx["jobs"] if j != "verdict"}
        if set(needs) != others:
            add(jid, "R16", f"verdict must need every other job: missing {sorted(others - set(needs))}")
    # reusable call
    if "uses" in job:
        m = LOCAL_WF_RE.match(str(job["uses"]))
        if not m:
            add(jid, "R3", f"reusable workflow must be local: {job['uses']}")
        elif siblings is not None and m.group(1) not in siblings:
            add(jid, "R0", f"reusable workflow {job['uses']} is not in the scanned directory")
        if "steps" in job or "runs-on" in job:
            add(jid, "R0", "a reusable-workflow call has no steps and no runs-on")
        if pr_workflow or "judge" in jid.lower():
            if "secrets" in job:
                add(jid, "R5", "reusable call passes secrets from a submission-executing context")
        if "secrets" in job:
            add(jid, "R14", "a reusable call never passes secrets")
        if m:
            _scan_call(jid, job, m.group(1), writes, pr_workflow, add, ctx)
        return
    steps = job.get("steps")
    if not isinstance(steps, list) or not steps:
        add(jid, "R0", "`steps` must be a non-empty list")
        return
    good_steps = []
    for i, st in enumerate(steps):
        if not isinstance(st, dict):
            add(jid, "R0", f"step {i} is not a mapping")
            continue
        bad = [k for k in st if not isinstance(k, str) or k not in STEP_KEYS]
        for k in bad:
            add(jid, "R0", f"step {i}: key `{k}` is not allowed")
        if ("uses" in st) == ("run" in st):
            add(jid, "R0", f"step {i}: needs exactly one of `uses` and `run`")
            continue
        if "shell" in st and st["shell"] != "bash":
            add(jid, "R0", f"step {i}: shell must be bash")
        for k in ("with", "env"):
            if k in st:
                _mapping_of_scalars(jid, f"step {i} {k}", st[k], add, exprs=True)
        if isinstance(st.get("env"), dict):
            _env_keys(jid, f"step {i} env", st["env"], add)
        if "run" in st and not isinstance(st["run"], str):
            add(jid, "R0", f"step {i}: `run` must be a string")
            continue
        good_steps.append((i, st))
    # R3 / R11 actions
    downloads_unsafe = False
    checkouts = {}
    trusted_paths: list[str] = []
    data_paths: list[str] = []
    download_roots: list[str] = []
    for i, st in good_steps:
        if "uses" not in st:
            continue
        u = st["uses"]
        if not isinstance(u, str):
            add(jid, "R0", f"step {i}: `uses` must be a string")
            continue
        base = u.split("@", 1)[0]
        if base not in PINS:
            add(jid, "R11", f"step {i}: action {u!r} is not on the allowlist {sorted(PINS)}")
            continue
        if u != PINS[base]:
            add(jid, "R3", f"step {i}: {u!r} is not the D-012 pin {PINS[base]!r}")
        w = st.get("with") or {}
        if not isinstance(w, dict):
            continue
        for k in w:
            if k not in ACTION_INPUTS[base]:
                add(jid, "R11", f"step {i}: input `{k}` of {base} is not allowed")
        if base == "actions/checkout":
            if w.get("persist-credentials") not in (False, "false"):
                add(jid, "R11", f"step {i}: checkout needs `persist-credentials: false`")
            ref = w.get("ref")
            path = w.get("path", ".")
            if not isinstance(path, str) or not (path == "." or CHECKOUT_PATH_RE.match(path)):
                add(jid, "R13", f"step {i}: a checkout path is one plain directory name, is {path!r}")
                continue
            if _trusted_ref(ref, pr_workflow, ctx, st.get("if")):
                checkouts[path] = ref
                trusted_paths.append(path)
            elif pr_workflow and ref == PR_HEAD_REF:
                data_paths.append(path)                # the PR head: data, never the tools
            elif not pr_workflow and _needs_trusted(ref, ctx) and _contexts(ref) and all(
                    c.endswith(".records_sha") for c in _contexts(ref)):
                data_paths.append(path)                # a records commit a trusted job pinned: data
            else:
                add(jid, "R13", f"step {i}: checkout of an untrusted ref {ref!r}")
        if base == "astral-sh/setup-uv":
            if w.get("enable-cache") not in (False, "false"):
                add(jid, "R11", f"step {i}: setup-uv needs `enable-cache: false`")
            if str(w.get("version")) != UV_VERSION:
                add(jid, "R11", f"step {i}: setup-uv must pin `version: \"{UV_VERSION}\"`")
        if base == "actions/download-artifact":
            dp = w.get("path")
            if not isinstance(dp, str) or not DOWNLOAD_PATH_RE.match(dp):
                add(jid, "R13", f"step {i}: a download path is a plain relative directory or "
                                f"${{{{ runner.temp }}}}/<dir>, is {dp!r}")
            elif not dp.startswith("${{"):
                download_roots.append(dp.split("/", 1)[0])
            nm = w.get("name")
            if not isinstance(nm, str) or nm != nm.strip() or "${{" in nm or not (
                    nm in KNOWN_ARTIFACTS or SAFE_DOWNLOAD_RE.match(nm)):
                add(jid, "R11", f"step {i}: download name must be a literal known artifact name, is {nm!r}")
                downloads_unsafe = True
            elif not (nm in SAFE_DOWNLOADS or SAFE_DOWNLOAD_RE.match(nm)):
                downloads_unsafe = True
            if "skip-decompress" in w and (w["skip-decompress"] not in (True, "true") or nm not in RAW_DOWNLOADS):
                add(jid, "R11", f"step {i}: only {sorted(RAW_DOWNLOADS)} may be downloaded with `skip-decompress: true`")
        if base == "actions/upload-artifact":
            nm = w.get("name")
            if not isinstance(nm, str) or not (nm in KNOWN_ARTIFACTS or SAFE_DOWNLOAD_RE.match(nm)
                                               or nm in UPLOAD_EXPR_NAMES):
                add(jid, "R11", f"step {i}: upload name must be a known artifact name, is {nm!r}")
            else:
                allowed = set().union(*[names for pat, names in UPLOAD_CLASSES if pat.search(jid)])
                if nm not in allowed and not (SAFE_DOWNLOAD_RE.match(nm) and "judge" in jid.lower()):
                    add(jid, "R15", f"step {i}: job `{jid}` may not upload `{nm}` (its class uploads {sorted(allowed)})")
                elif nm in HANDOFF_ARTIFACTS and jid not in ctx["trusted_jobs"] and ctx["jobs"]:
                    add(jid, "R15", f"step {i}: `{nm}` never comes from a job that runs submission code")
    # R13: a data checkout never shares a directory with another checkout (the PR head written over or
    # into the trusted tools); `.` is the whole workspace
    for d in data_paths:
        if d == "." or "." in trusted_paths or d in trusted_paths or data_paths.count(d) > 1:
            add(jid, "R13", f"checkout path `{d}` of a data checkout overlaps another checkout")
            break
    for d in download_roots:
        if d in trusted_paths or d in data_paths or "." in trusted_paths or "." in data_paths:
            add(jid, "R13", f"download path `{d}` lands in or over a checkout")
    runs = [(i, st["run"]) for i, st in good_steps if "run" in st]
    run_text = "\n".join(r for _, r in runs)
    lines = {i: ci_line(r) for i, r in runs}
    hashed = {i: HASHED_SCRIPTS.get(hashlib.sha256(r.encode("utf-8")).hexdigest()) for i, r in runs if lines[i] is None}
    runs_exec_ci = any(ln is not None and _ci_executes(ln[1], ln[2]) for ln in lines.values()) or any(
        h is None or h[1] for h in hashed.values())
    executes = pr_workflow or "judge" in jid.lower() or bool(EXEC_RE.search(run_text)) or downloads_unsafe \
        or runs_exec_ci
    # R4
    for i, r in runs:
        if "${{" in r:
            add(jid, "R4", f"step {i}: `${{{{ }}}}` inside a run script; pass it through env:")
    # R9 direct Lean invocation, judged on command words
    for i, r in runs:
        for msg in _command_problems(r):
            add(jid, "R9", f"step {i}: {msg}")
    # R13 closed world: every run is a ci.py line from a trusted checkout, or a pinned script
    secret_job = bool(re.search(r"secrets\.", yaml.safe_dump(job, sort_keys=True)))
    token_job = any(TOKEN_RE.search(str(st.get("env", ""))) for _, st in good_steps)
    for i, st in good_steps:
        if "run" in st and ("working-directory" in st or "shell" in st):
            add(jid, "R13", f"step {i}: a run step takes no `working-directory` and no `shell`")
    for i, r in runs:
        ln = lines[i]
        if ln is None:
            digest = hashlib.sha256(r.encode("utf-8")).hexdigest()
            where = f"{ctx['name']}:{jid}"
            pinned = hashed[i]
            if pinned is None or where not in pinned[0]:
                add(jid, "R13", f"step {i}: a run is one line `uv run <checkout>/tools/ci.py <sub> <args>` or a "
                                f"script pinned on HASHED_SCRIPTS for {where} (this one: sha256 {digest})")
            elif pinned[1] and (token_job or writes or secret_job):
                add(jid, "R13", f"step {i}: this pinned script runs submission code, so it never runs in a job "
                                "holding a token, a write permission or a secret")
            continue
        p_, sub, args = ln
        if sub not in CI_SUBCOMMANDS:
            add(jid, "R13", f"step {i}: `{sub}` is not a ci.py subcommand")
        if p_ not in checkouts:
            add(jid, "R13", f"step {i}: ci.py runs from `{p_}/`, which is not a checkout of a trusted ref in this job")
        if _ci_executes(sub, args) and (token_job or writes or secret_job):
            add(jid, "R13", f"step {i}: `ci.py {sub}` runs submission code, so it never runs in a job holding a "
                            "token, a write permission or a secret")
    # R12 tokens
    token_steps = []
    for i, st in good_steps:
        env = st.get("env") if isinstance(st.get("env"), dict) else {}
        tok_keys = [k for k, val in env.items() if TOKEN_RE.search(str(val))]
        if not tok_keys:
            continue
        token_steps.append(i)
        ok = (tok_keys == ["GH_TOKEN"] and env["GH_TOKEN"] == "${{ github.token }}" and "run" in st
              and "working-directory" not in st and "shell" not in st)
        m = TOKEN_STEP_RE.match(st.get("run", "").strip()) if ok else None
        if not m or lines.get(i) is None:
            add(jid, "R12", f"step {i}: a token goes only as GH_TOKEN: ${{{{ github.token }}}} to one line "
                            "`uv run <checkout>/tools/ci.py <sub> ...`")
            continue
        extra = sorted(set(env) - TOKEN_ENV)
        if extra:
            add(jid, "R12", f"step {i}: a token step carries only {sorted(TOKEN_ENV)}, not {extra}")
        p = m.group(1)
        if p not in checkouts:
            add(jid, "R12", f"step {i}: ci.py runs from `{p}/`, which is not a checkout of a trusted ref in this job")
    for k in ("env", "with", "outputs"):
        if TOKEN_RE.search(str(job.get(k, ""))):
            add(jid, "R12", f"job {k} carries a token")
    for i, st in good_steps:
        if "uses" in st and TOKEN_RE.search(str(st.get("with", ""))):
            add(jid, "R12", f"step {i}: an action input carries a token")
    if executes and token_steps:
        others = [i for i, _ in runs if i not in token_steps]
        if others and min(others) < max(token_steps):
            add(jid, "R12", "in a job that executes submission code, every token step comes before every other run step")
    # R5
    secretish = re.search(r"secrets\.", yaml.safe_dump(job, sort_keys=True))
    if executes:
        if writes:
            add(jid, "R5", f"job executes submission code but holds write permission: {writes}")
        if secretish:
            add(jid, "R5", "job executes submission code but references a secret")
        if "environment" in job:
            add(jid, "R5", "job executes submission code but uses a deployment environment")
    # R6
    if writes and EXEC_RE.search(run_text):
        add(jid, "R6", "a job with write permission runs a judge, verifier, tests or Lean")
    # R7
    if "timeout-minutes" not in job:
        add(jid, "R7", "no `timeout-minutes`")
    if job.get("runs-on") != ALLOWED_RUNNER:
        add(jid, "R7", f"runs-on must be `{ALLOWED_RUNNER}`, is {job.get('runs-on')!r}")


def _commands(script: str):
    """(command word, args) of each simple command, after env assignments, wrappers and keywords.
    Quote-aware (shlex with shell punctuation); recurses into $(...) and backticks."""
    for line in _logical_lines(script):
        if not line.lstrip().startswith("#"):
            yield from _commands_in(line, 0)


def _commands_in(text: str, depth: int):
    if depth > 4:
        return
    lx = shlex.shlex(text, posix=True, punctuation_chars=True)
    lx.whitespace_split = True
    lx.commenters = "#"
    try:
        toks = list(lx)
    except ValueError:
        toks = text.split()
    cmd: list[str] = []
    skip = False
    for t in toks:
        if skip:
            skip = False
            continue
        if t and set(t) <= set("<>"):
            skip = True
            continue
        if t and set(t) <= set("();|&"):
            yield from _emit(cmd)
            cmd = []
            continue
        cmd.append(t)
    yield from _emit(cmd)
    for m in re.finditer(r"\$\(([^()]*)\)|`([^`]*)`", text):
        yield from _commands_in(m.group(1) if m.group(1) is not None else m.group(2), depth + 1)


def _emit(words: list[str]):
    while words and (re.match(r"^[A-Za-z_][A-Za-z0-9_]*(\[[^]]*\])?\+?=", words[0]) or words[0] in WRAPPERS
                     or words[0] in {"then", "do", "else", "elif", "{", "}"}
                     or (words[0].startswith("-") and len(words) > 1) or re.fullmatch(r"[0-9]+[smh]?", words[0])):
        words = words[1:]
    if words:
        yield words[0], words[1:], words[0]


UNSANDBOXED = "--unsandboxed"


def _unsandboxed_prefix(word: str) -> bool:
    """A word argparse could expand to --unsandboxed (`--u`, `--unsand`, `--unsandboxed=...`)."""
    w = word.split("=", 1)[0]
    return len(w) >= 3 and UNSANDBOXED.startswith(w)


def _command_problems(script: str) -> list[str]:
    out = []
    try:
        words = shlex.split(script, comments=True)
    except ValueError:
        words = script.split()
    for w in words:
        for part in re.split(r"[\s;|&()]+", w):
            if _unsandboxed_prefix(part):
                out.append(f"`{part}` is --unsandboxed or an abbreviation of it (the Lean judge always sandboxes)")
    for line in _logical_lines(script):
        if not line.lstrip().startswith("#") and re.search(r"\bcomparator\b", line):
            out.append("run scripts never name comparator (the Lean judge runs only through tools/judge_lean.py)")
            break
    for word, args, _ in _commands(script):
        base = word.rsplit("/", 1)[-1]
        if base in LEAN_COMMANDS and args != ["--version"]:
            out.append(f"run scripts never call {base} directly except `{base} --version` (use tools/judge_lean.py)")
        elif word.startswith("$") and word.strip('"') not in VAR_COMMANDS:
            out.append(f"command {word!r} comes from a variable; only {sorted(VAR_COMMANDS)} may")
        elif base in NESTED_SHELLS and (base in {"eval", "source", "."} and not _sourced_ok(args) or "-c" in args):
            out.append(f"no nested shell or eval ({base})")
    return out


def _sourced_ok(args) -> bool:
    """`source` of a file that a trusted tools/ script just wrote under $RUNNER_TEMP."""
    return len(args) == 1 and re.fullmatch(r"\$RUNNER_TEMP/[A-Za-z0-9_./-]+\.env", args[0]) is not None


def _trusted_ref(ref, pr_workflow: bool, ctx: dict | None = None, step_if=None) -> bool:
    """A checkout ref whose every context is trusted. `github.sha` is the PR merge commit in a
    pull_request workflow and the caller's commit in a callee that check-pr calls (there it is trusted
    only on a step that runs in dispatch mode, `if: ${{ !inputs.kind }}`). With `ctx` (a scan), a
    `needs` output is trusted only from a job of the same workflow that runs no submission code."""
    pr_called = bool(ctx and ctx.get("pr_called"))
    if ref is None:
        return not pr_workflow and (not pr_called or step_if == FIXTURE_IF)
    if not isinstance(ref, str) or not ref.startswith("${{") or not ref.endswith("}}") or ref.count("${{") != 1 \
            or not _expr_ok(ref):
        return False
    found = _contexts(ref)
    sha_ok = not pr_workflow and (not pr_called or step_if == FIXTURE_IF)
    allowed = set(TRUSTED_REF_CONTEXTS) | ({"github.sha"} if sha_ok else set())

    def needs_ok(c):
        m = TRUSTED_REF_NEEDS.match(c)
        return bool(m) and (ctx is None or c.split(".")[1] in ctx["trusted_jobs"])
    return bool(found) and all(c in allowed or needs_ok(c) for c in found)


def _env_keys(jid, where, env: dict, add) -> None:
    for k in env:
        if isinstance(k, str) and k not in ENV_KEYS and not RESERVED_ENV_RE.match(k):
            add(jid, "R13", f"{where}: `{k}` is not an allowed env key {sorted(ENV_KEYS)}")


def _scan_call(jid, job, callee, writes, pr_workflow, add, ctx) -> None:
    """R14 (and R5 for the call): the fixed map of reusable calls and their inputs."""
    spec = CALLS.get((ctx["name"], callee))
    if spec is None:
        add(jid, "R14", f"`{ctx['name']}` may not call `{callee}` (allowed calls: {sorted(CALLS)})")
        return
    if callee in EXECUTING_CALLEES or pr_workflow:
        if writes:
            add(jid, "R5", f"a call to {callee} holds write permission: {writes}")
    w = job.get("with")
    if not isinstance(w, dict):
        add(jid, "R14", f"a call to {callee} passes its inputs in `with`")
        return
    for k in sorted(set(w) - set(spec)):
        add(jid, "R14", f"input `{k}` may not be passed to {callee}")
    for k in sorted(CALL_REQUIRED.get(callee, set()) - set(w)):
        add(jid, "R14", f"a call to {callee} must pass `{k}`")
    for k, want in spec.items():
        if k not in w:
            continue
        if want is TRUSTED:
            if not _needs_trusted(w[k], ctx):
                add(jid, "R14", f"`{k}` must come only from the main_sha/records_sha outputs of a trusted job, "
                                f"is {w[k]!r}")
        elif w[k] != want:
            add(jid, "R14", f"`{k}` must be {want!r} for this call, is {w[k]!r}")


def _mapping_of_scalars(jid, where, m, add, exprs: bool):
    if not isinstance(m, dict):
        add(jid, "R0", f"{where} must be a mapping")
        return
    for k, val in m.items():
        if not isinstance(k, str):
            add(jid, "R0", f"{where}: non-string key {k!r}")
        elif " env" in where and RESERVED_ENV_RE.match(k):
            add(jid, "R11", f"{where}: `{k}` overrides a runner, action-input or GitHub variable")
        if not _scalar(val):
            add(jid, "R0", f"{where}: value of {k} must be a scalar")
        elif exprs and isinstance(val, str) and "${{" in val and not _expr_ok(val):
            add(jid, "R4", f"{where}: expression in {k} is outside the allowed grammar: {val!r}")


def scan_ci(path: Path) -> list[Violation]:
    """R11 for tools/ci.py: cross-run artifact and job reads only inside CROSS_RUN_FUNCS, which only
    cmd_verdict (and they themselves) call."""
    v: list[Violation] = []
    tree = ast.parse(path.read_text(encoding="utf-8"))
    funcs = {n.name: n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}

    def owner_of(node_map):
        owner = {}
        for fname, fn in funcs.items():
            for sub in ast.walk(fn):
                owner.setdefault(id(sub), fname)
        return owner

    owner = owner_of(funcs)
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and CROSS_RUN_PATH_RE.search(node.value):
            f = owner.get(id(node))
            if f not in CROSS_RUN_FUNCS:
                v.append(Violation(path.name, f or "<module>", "R11",
                                   f"cross-run API path {node.value!r} outside {sorted(CROSS_RUN_FUNCS)}"))
        if isinstance(node, ast.Call):
            fn = node.func
            called = fn.id if isinstance(fn, ast.Name) else fn.attr if isinstance(fn, ast.Attribute) else None
            f = owner.get(id(node))
            if called in CROSS_RUN_FUNCS and f not in CROSS_RUN_CALLERS:
                v.append(Violation(path.name, f or "<module>", "R11", f"{called} is called outside cmd_verdict"))
            if called == "download" and f not in CROSS_RUN_FUNCS:
                v.append(Violation(path.name, f or "<module>", "R11", "an API download outside the verdict lookup"))
    return v


def scan_dir(d: Path) -> tuple[list[Path], list[Violation]]:
    files = sorted([*d.glob("*.yml"), *d.glob("*.yaml")])
    names = {f.name for f in files}
    out: list[Violation] = []
    for f in files:
        out += scan_text(f.read_text(encoding="utf-8"), f.name, names)
    return files, out


def main(argv: list[str]) -> int:
    dirs = [Path(a) for a in argv] or [Path(".github/workflows")]
    total = 0
    for d in dirs:
        if not d.is_dir():
            print(f"{d}: not a directory")
            return 1
        files, vs = scan_dir(d)
        if not files:
            print(f"{d}: no workflow files")
            return 1
        ci = d.resolve().parent.parent / "tools" / "ci.py"
        if ci.is_file():
            vs += scan_ci(ci)
            print(f"scanned tools/ci.py (cross-run reads)")
        for f in files:
            print(f"scanned {d.name}/{f.name}")
        for x in vs:
            print(f"VIOLATION {x}")
        total += len(vs)
        print(f"{d}: {len(files)} workflow(s), {len(vs)} violation(s)")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
