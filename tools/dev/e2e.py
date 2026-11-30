# /// script
# requires-python = ">=3.12"
# dependencies = ["pyyaml==6.0.2", "jsonschema==4.23.0", "referencing==0.35.1"]
# ///
"""Live end-to-end driver for the remote acceptance checks (docs/BUILD_BRIEF.md section 6, Phase 6).

    uv run tools/dev/e2e.py <scenario> [--keep]

Each scenario acts for real on the GitHub repository (OPP_GH_REPO, default hculap/Open-Physics-Problems)
through the `gh` CLI and the user's existing login. No token is ever read or printed by this script:
`gh` holds it. Self-test PRs come from branches of the repository itself (not forks; forks are W9),
are titled `selftest: <scenario> <timestamp>` and only touch the self-test families, a draft catalog
entry, a decision file or one comment line (W3). Real Thomson instances get no results.

    w1     a self-test solution PR: check-pr runs and `verdict` succeeds on the head commit
    w2     a second and a third commit: the earlier verdict never satisfies the new head; a re-run of
           the old run stays on the old commit
    lean   the formal label flow (W2 formal part, W4 skipped / wrong revision / cancelled, W7 workflow_call)
    w3     one PR per route (catalog, decision, problem, formal-env, platform) and a mixed PR; none merged
    w4     a cancelled numeric judge fails `verdict`; `tools/ci.py verdict` replayed on the real artifacts
           of two real runs refuses a judge report from another revision
    w5     squash-merge a self-test solution PR and follow the record run to `records` and the site
    i3     a version bump of the self-test family, merged: new spec_id, old evaluations kept, pending
           then re-verified, manifest rebuild, site-only commit
    w7     dispatch lean-judge.yml on main (fixture mode) and keep the W7 test output
    w8     dispatch audit.yml on main once records exist
    w9     the fork flow with OPP_E2E_OUTSIDE_TOKEN (an account outside the repository)

Every scenario writes docs/build/evidence/<check>/e2e*.json with the run URLs, job ids, conclusions, head
SHAs, the main SHA it ran against and `trusted_sha256` (see `fingerprint`). Unless --keep is given it
closes the PRs and deletes the branches it opened; merged self-test results stay, as the canary.
Polling is at most once every 15 s, with a 75-minute cap per run (RUN_CAP_S).

Helpers used by tools/dev/checks/e2e_checks.py (no GitHub writes):

    fingerprint [--sha SHA]           trusted_sha256 of a commit (default: the working tree)
    spec-ids --main DIR               {problem_id: spec_id} of every instance in a main checkout
    validate-record FILE              exit 0 iff FILE validates against contracts/schemas/record.schema.json
    manifest-spec-id FILE             recompute the spec_id of a stored manifest (specs/<hex>.json)

The module imports only the standard library at the top: the acceptance runner imports it without the
script's dependencies. oppcore (yaml, jsonschema) is imported inside the functions that need it.
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Any, Callable, Iterable

REPO = Path(__file__).resolve().parents[2]
EVIDENCE = REPO / "docs" / "build" / "evidence"
GH_REPO = os.environ.get("OPP_GH_REPO", "hculap/Open-Physics-Problems")
CONTRACT = "opp-e2e/1"

CHECK_PR = ".github/workflows/check-pr.yml"
RECORD = ".github/workflows/record.yml"
BUILD_DEPLOY = ".github/workflows/build-deploy.yml"
LEAN_JUDGE = ".github/workflows/lean-judge.yml"
AUDIT = ".github/workflows/audit.yml"

POLL_S = 15                      # never poll faster than this
W8_CANCEL_TRIES = 4              # audits dispatched to catch one cancelled mid-judge
RUN_CAP_S = 75 * 60              # per run: above the longest job limit in check-pr.yml (60 min) plus queueing
JUDGE_LABEL = "judge"
OTHER_LABEL = "selftest"         # a label that is not `judge` (RULES 6: it never starts the Lean judge)

# check-pr's `verdict` needs (the job names the API lists for the latest attempt)
VERDICT_NEEDS = ("gate", "numeric-judge", "lean-judge", "problem-approvals", "problem-tests", "formal-env-approvals",
                 "formal-env-checks", "catalog", "decision", "platform-checks")
# The jobs each non-solution route runs. A problem PR and a formal-env PR are each checked by two (SEC-01,
# E2E-03): the approvals job holds the token and runs no PR code, the other runs the PR's code with no token.
ROUTE_JOBS: dict[str, tuple[str, ...]] = {"problem": ("problem-approvals", "problem-tests"),
                                          "formal-env": ("formal-env-approvals", "formal-env-checks"), "catalog": ("catalog",),
                                          "decision": ("decision",), "platform": ("platform-checks",)}


# W5: the jobs of a `record` run that build and deploy the site (the API's job names). Since E2E-10 the
# deploy is record.yml's own `deploy` job (a reusable call gets no environment secrets); the called
# build-deploy only builds, and its own deploy job is skipped in a call. Only the new name is accepted.
RECORD_BUILD_JOB = "publish / build"
RECORD_DEPLOY_JOB = "deploy"


def route_job_names() -> list[str]:
    """Every route job of check-pr, in table order."""
    return [n for jobs in ROUTE_JOBS.values() for n in jobs]

# Which scenario writes which evidence file (the acceptance check reads it back).
EVIDENCE_FILES = {
    "w1": ("W1", "e2e.json"), "w2": ("W2", "e2e.json"), "lean": ("W2", "e2e-lean.json"),
    "w3": ("W3", "e2e.json"), "w4": ("W4", "e2e.json"), "w5": ("W5", "e2e.json"), "i3": ("I3", "e2e.json"),
    "w7": ("W7", "e2e.json"), "w8": ("W8", "e2e.json"), "w9": ("W9", "e2e.json"),
}


def evidence_path(scenario: str) -> Path:
    d, name = EVIDENCE_FILES[scenario]
    return EVIDENCE / d / name


# ---------------------------------------------------------------------------
# Fingerprint (brief e2e design item 3)
# ---------------------------------------------------------------------------
#
# sha256 over (path, sha256 of bytes) of every file in scope, sorted by path:
#   .github/workflows/*   (direct children)
#   tools/*.py            (direct children)
#   contracts/**
#   problems/selftest*/** except problems/selftest*/solutions/**
# Solution files are excluded: they are submission data, never trusted inputs, and they are what the
# scenarios themselves add. Counting them would make every canary merge (W5) and the version bump (I3)
# stale the other's evidence, so the two could never both be fresh.

FINGERPRINT_SCOPE = (".github/workflows/*", "tools/*.py", "contracts/**",
                     "problems/selftest*/** except problems/selftest*/solutions/**")


def in_scope(path: str) -> bool:
    parts = path.split("/")
    if len(parts) == 3 and parts[0] == ".github" and parts[1] == "workflows":
        return True
    if len(parts) == 2 and parts[0] == "tools" and parts[1].endswith(".py"):
        return True
    if parts[0] == "contracts" and len(parts) >= 2:
        return True
    if len(parts) >= 3 and parts[0] == "problems" and parts[1].startswith("selftest"):
        return parts[2] != "solutions"
    return False


def fingerprint_entries(entries: Iterable[tuple[str, bytes]]) -> str:
    h = hashlib.sha256()
    seen = set()
    for path, data in sorted(entries, key=lambda e: e[0]):
        if not in_scope(path) or path in seen:
            continue
        seen.add(path)
        h.update(path.encode("utf-8", "surrogateescape") + b"\0" + hashlib.sha256(data).digest())
    return "sha256:" + h.hexdigest()


def _git(*args: str, cwd: Path = REPO, check: bool = True, input_bytes: bytes | None = None) -> bytes:
    p = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, input=input_bytes)
    if check and p.returncode != 0:
        raise RuntimeError(f"git {' '.join(args[:3])}: {p.stderr.decode(errors='replace').strip()[:300]}")
    return p.stdout


def tree_files(sha: str, cwd: Path = REPO) -> list[tuple[str, bytes]]:
    """(path, bytes) of every in-scope blob of a commit, read from git objects."""
    out = _git("ls-tree", "-r", "-z", "--full-tree", sha, cwd=cwd)
    oids = []
    for rec in out.split(b"\0"):
        if not rec:
            continue
        meta, path = rec.split(b"\t", 1)
        mode, typ, oid = meta.decode().split()
        p = path.decode("utf-8", "surrogateescape")
        if typ == "blob" and in_scope(p):
            oids.append((p, oid))
    if not oids:
        return []
    batch = _git("cat-file", "--batch", cwd=cwd, input_bytes=("\n".join(o for _, o in oids) + "\n").encode())
    files, pos = [], 0
    for p, oid in oids:
        nl = batch.index(b"\n", pos)
        header = batch[pos:nl].decode().split()
        if header[0] != oid:
            raise RuntimeError(f"git cat-file returned {header[0]} for {oid}")
        size = int(header[2])
        files.append((p, batch[nl + 1:nl + 1 + size]))
        pos = nl + 1 + size + 1
    return files


def worktree_files(root: Path = REPO) -> list[tuple[str, bytes]]:
    """(path, bytes) of every tracked in-scope file of a checkout, read from disk (the current tree)."""
    out = _git("ls-files", "-z", cwd=root)
    files = []
    for raw in out.split(b"\0"):
        if not raw:
            continue
        p = raw.decode("utf-8", "surrogateescape")
        if not in_scope(p):
            continue
        fp = root / p
        if fp.is_symlink():
            files.append((p, b"<symlink>" + os.readlink(fp).encode("utf-8", "surrogateescape")))
        elif fp.is_file():
            files.append((p, fp.read_bytes()))
        else:
            files.append((p, b"<absent>"))
    return files


def fingerprint_at(sha: str, cwd: Path = REPO) -> str:
    return fingerprint_entries(tree_files(sha, cwd))


def fingerprint_worktree(root: Path = REPO) -> str:
    return fingerprint_entries(worktree_files(root))


# ---------------------------------------------------------------------------
# GitHub through `gh api` (the user's login; no token passes through this script)
# ---------------------------------------------------------------------------

class ApiError(RuntimeError):
    def __init__(self, status: int | None, message: str):
        super().__init__(f"HTTP {status}: {message}" if status else message)
        self.status = status


_STATUS = re.compile(r"\(HTTP (\d{3})\)")


def _run(cmd: list[str], input_bytes: bytes | None = None, **_: Any) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, input=input_bytes, timeout=300)


class Api:
    """REST calls as `gh api` subprocesses. `sh` is a callable(cmd, input_bytes=...) returning a
    CompletedProcess (subprocess.run here, Ctx.sh in the acceptance checks)."""

    def __init__(self, repo: str = GH_REPO, sh: Callable[..., subprocess.CompletedProcess] | None = None):
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
            raise ValueError("bad repository name")
        self.repo = repo
        self.sh = sh or _run

    def call(self, method: str, path: str, body: Any = None, accept: str | None = None) -> bytes:
        cmd = ["gh", "api", "-X", method, path, "-H", "X-GitHub-Api-Version: 2022-11-28"]
        if accept:
            cmd += ["-H", f"Accept: {accept}"]
        inp = None
        if body is not None:
            cmd += ["--input", "-"]
            inp = json.dumps(body).encode()
        p = self.sh(cmd, input_bytes=inp)
        if p.returncode != 0:
            err = (p.stderr or b"").decode("utf-8", "replace") + (p.stdout or b"")[:2000].decode("utf-8", "replace")
            m = _STATUS.search(err)
            raise ApiError(int(m.group(1)) if m else None, err.strip()[:500])
        return p.stdout or b""

    def rel(self, path: str, params: dict | None = None) -> str:
        q = ""
        if params:
            from urllib.parse import urlencode
            q = "?" + urlencode(params)
        return f"repos/{self.repo}{path}{q}"

    def get(self, path: str, params: dict | None = None) -> Any:
        return json.loads(self.call("GET", self.rel(path, params)) or b"null")

    def get_or_none(self, path: str, params: dict | None = None) -> Any:
        try:
            return self.get(path, params)
        except ApiError as exc:
            if exc.status == 404:
                return None
            raise

    def post(self, path: str, body: Any) -> Any:
        return json.loads(self.call("POST", self.rel(path), body) or b"null")

    def patch(self, path: str, body: Any) -> Any:
        return json.loads(self.call("PATCH", self.rel(path), body) or b"null")

    def put(self, path: str, body: Any) -> Any:
        return json.loads(self.call("PUT", self.rel(path), body) or b"null")

    def delete(self, path: str) -> None:
        self.call("DELETE", self.rel(path))

    def raw(self, path: str) -> bytes:
        return self.call("GET", self.rel(path))

    def pages(self, path: str, key: str | None = None, params: dict | None = None, max_pages: int = 20) -> list:
        out: list = []
        for page in range(1, max_pages + 1):
            q = dict(params or {}, per_page=100, page=page)
            doc = self.get(path, q)
            items = doc.get(key, []) if key else doc
            if not isinstance(items, list):
                raise ApiError(None, f"{path}: not a list")
            out += items
            if len(items) < 100:
                break
        return out

    def login(self) -> str:
        u = json.loads(self.call("GET", "user"))
        login = u.get("login") if isinstance(u, dict) else None
        if not isinstance(login, str) or not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}", login):
            raise ApiError(None, "no GitHub login (is `gh` logged in?)")
        return login


# ---------------------------------------------------------------------------
# Pure parsing (unit-tested offline in tests/dev/test_e2e_*.py)
# ---------------------------------------------------------------------------

_TS = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z ?")


def log_lines(text: str) -> list[str]:
    """Job log lines without the leading timestamps."""
    return [_TS.sub("", line.rstrip("\r")) for line in text.splitlines()]


def log_group(text: str, title: str) -> list[str]:
    """The lines inside `##[group]<title>` ... `##[endgroup]` (first occurrence)."""
    lines = log_lines(text)
    out, inside = [], False
    for line in lines:
        if not inside and line.strip() in (f"##[group]{title}", f"##[group] {title}"):
            inside = True
            continue
        if inside:
            if line.strip() == "##[endgroup]":
                return out
            out.append(line.strip())
    return out if inside else []


def token_permissions(text: str) -> dict[str, str]:
    """The job log's `GITHUB_TOKEN Permissions` block as {scope: level}."""
    perms = {}
    for line in log_group(text, "GITHUB_TOKEN Permissions"):
        m = re.fullmatch(r"([A-Za-z][A-Za-z ]*): (read|write|none)", line)
        if m:
            perms[m.group(1)] = m.group(2)
    return perms


def workflow_inputs(text: str) -> dict[str, str]:
    """A reusable workflow job's ` Inputs` group: {name: value} (an empty value stays '')."""
    out = {}
    for line in log_group(text, "Inputs"):
        m = re.fullmatch(r"([A-Za-z0-9_-]+):(?: (.*))?", line)
        if m:
            out[m.group(1)] = (m.group(2) or "").strip()
    return out


def error_lines(text: str) -> list[str]:
    return [line.split("##[error]", 1)[1].strip() for line in log_lines(text) if "##[error]" in line]


def unmd(text: str) -> str:
    """Undo tools/ci.py `md()` escaping."""
    return re.sub(r"\\([\\`*_{}\[\]<>()#+!|])", r"\1", text)


def report_blocks(text: str) -> list[dict]:
    """The report each `tools/ci.py` step prints last (`_report`): per `##[group]Run` step, the last
    `## <title>` block made only of `- ` lines up to its `**PASS**` / `**FAIL**` line. Report-shaped
    text printed earlier in the same step (platform-checks runs the unit tests, whose captured output
    holds such blocks) is not the step's report and is ignored."""
    steps: list[list[str]] = [[]]
    for line in log_lines(text):
        if line.startswith("##[group]Run "):
            steps.append([])
        steps[-1].append(line)
    out = []
    for lines in steps:
        last = None
        for i, line in enumerate(lines):
            if not line.startswith("## ") or line.startswith("##["):
                continue
            body = []
            for nxt in lines[i + 1:]:
                if nxt.strip() in ("**PASS**", "**FAIL**"):
                    last = {"title": line[3:].strip(), "lines": body, "outcome": nxt.strip().strip("*")}
                    break
                if nxt.strip() and not nxt.startswith("- "):
                    break
                if nxt.strip():
                    body.append(nxt)
        if last:
            out.append(last)
    return out


def report_fail_lines(text: str) -> list[str]:
    """The `- FAIL: ...` lines of the reports the job's tools/ci.py steps printed (unescaped)."""
    return [unmd(line[len("- FAIL: "):]) for b in report_blocks(text) for line in b["lines"]
            if line.startswith("- FAIL: ")]


def failed_tests(text: str) -> list[str]:
    """pytest `FAILED <node id>` lines in a job log, read from the outermost run's short test summary only:
    the last `short test summary info` section. Nested pytest output that a test captured comes before
    it and is never counted (a fixture family's own FAILED line, W3 run 46440858812)."""
    out = []
    lines = log_lines(text)
    heads = [i for i, line in enumerate(lines) if re.fullmatch(r"=+ short test summary info =+", line.strip())]
    for line in lines[heads[-1] + 1:] if heads else lines:
        m = re.match(r"FAILED (\S+)", line)
        if m and m.group(1) not in out:
            out.append(m.group(1))
    return out


W7_FILE = "tests/lean_judge/hosted_w7.py"
TIMING_FILE = "tests/judge/test_timing.py"   # R-B-54: the largest live instance within the budget
OUTCOMES = ("PASSED", "FAILED", "ERROR", "SKIPPED", "XFAIL", "XPASS")
_OUT = "|".join(OUTCOMES)
_STATS = re.compile(r"(?:=+ )?(\d+ (?:passed|failed|errors?|skipped|xfailed|xpassed|deselected|warnings?)\b.*) "
                    r"in [0-9.]+s(?: \([0-9:]+\))?(?: =+)?")


def pytest_outcomes(text: str, test_file: str = W7_FILE) -> dict:
    """What a job log says about one pytest file: the progress characters of a quiet run (`.` pass, `F`
    fail, ...), the verbose `<id> PASSED` lines and the counts of the final `N passed ... in Xs` line.
    The hosted W7 step runs `-vv`, which with the repository's addopts `-q` nets to `-v`: one line per
    test and no progress line."""
    lines = log_lines(text)
    progress = "".join(m.group(1) for l in lines
                       if (m := re.fullmatch(re.escape(test_file) + r" ([.FEsxX]+)\s*(?:\[\s*\d+%\])?", l.strip())))
    verbose = [l.strip() for l in lines if l.strip().startswith(f"{test_file}::")
               and re.search(rf" ({_OUT})(?: +\[ *\d+%\])?$", l.strip())]
    counts: dict[str, int] = {}
    summary = [l.strip() for l in lines if _STATS.fullmatch(l.strip())]
    if summary:
        for n, what in re.findall(r"(\d+) (passed|failed|errors?|skipped|xfailed|xpassed|deselected|warnings?)",
                                  summary[-1]):
            counts[what.rstrip("s") if what.startswith(("error", "warning")) else what] = int(n)
    return {"progress": progress, "verbose": verbose, "summary": summary[-1] if summary else None, "counts": counts}


def short_summary(text: str) -> list[str]:
    """The lines of the last `short test summary info` block of a job log (what `-rA` lists, one
    `<OUTCOME> <id>` line per test), up to the final counts line. Only the last block: captured output
    in the PASSES section above it can hold whole nested pytest runs (the ci tests run pytest)."""
    lines = [l.strip() for l in log_lines(text)]
    starts = [k for k, l in enumerate(lines) if re.fullmatch(r"=+ short test summary info =+", l)]
    if not starts:
        return []
    out = []
    for l in lines[starts[-1] + 1:]:
        if _STATS.fullmatch(l) or re.fullmatch(r"=+( .*)?", l) or l.startswith("##["):
            break
        out.append(l)
    return out


def named_results(text: str, test_file: str, ids: list[str] | None, shape: str) -> dict:
    """The results a job log gives each expected test of `test_file`, matched by its full node id
    (ids hold spaces, colons and quotes, so nothing is parsed out of the line and compared loosely).
    shape `verbose`: `<id> PASSED [ NN%]` lines anywhere in the log (pytest `-v`); shape `summary`:
    `PASSED <id>` lines of the last short test summary block (pytest `-rA`). `ok` holds when at least
    one test is expected and each has exactly one line, PASSED, and no line names a test of the file
    that is not expected. A teardown error adds a second line for the same id, so it is not ok."""
    ids = list(ids or [])
    scope = short_summary(text) if shape == "summary" else [l.strip() for l in log_lines(text)]
    if shape == "verbose":
        pats = {i: re.compile(re.escape(i) + rf" ({_OUT})(?: +\[ *\d+%\])?") for i in ids}
        generic = re.compile(re.escape(test_file) + rf"::.+ ({_OUT})(?: +\[ *\d+%\])?")
    elif shape == "summary":
        pats = {i: re.compile(rf"({_OUT}) " + re.escape(i) + r"(?: - .*)?") for i in ids}
        generic = re.compile(rf"({_OUT}) " + re.escape(test_file) + r"::.+")
    else:
        raise ValueError(shape)
    results: dict[str, list[str]] = {i: [] for i in ids}
    lines: list[str] = []
    unexpected: list[str] = []
    for l in scope:
        hit = next(((i, m.group(1)) for i, p in pats.items() if (m := p.fullmatch(l))), None)
        if hit:
            results[hit[0]].append(hit[1])
            lines.append(l)
        elif generic.fullmatch(l):
            unexpected.append(l)
    missing = [i for i, outs in results.items() if not outs]
    other = [f"{i}: {' '.join(outs)}" for i, outs in results.items() if outs and outs != ["PASSED"]]
    return {"expected": ids, "results": results, "lines": lines[:60], "missing": missing, "other": other,
            "unexpected": unexpected[:20], "ok": bool(ids) and not missing and not other and not unexpected}


def passes_output(text: str, names: list[str]) -> dict[str, list[str]]:
    """The captured output `-rA` prints for each passed test in `names` (the part of the node id after
    `::`): the lines under its `____ <name> ____` header, up to the next header or `====` line, before
    the last short test summary block. The last section per name wins, and the PASSES banner itself is
    not used: captured output of earlier tests can hold a nested run's own PASSES banner and summary.
    Information only: R-B-54's printed timing."""
    lines = [l.strip() for l in log_lines(text)]
    starts = [k for k, l in enumerate(lines) if re.fullmatch(r"=+ short test summary info =+", l)]
    out: dict[str, list[str]] = {}
    cur, buf = None, []
    for s in lines[:starts[-1] if starts else 0] + ["=" * 8]:
        m = re.fullmatch(r"_+ (.+?) _+", s)
        if m or re.fullmatch(r"=+( .*)?", s) or s.startswith("##["):
            if cur is not None:
                out[cur] = buf
            cur, buf = (m.group(1) if m and m.group(1) in names else None), []
            continue
        if cur is not None and s and not re.fullmatch(r"-+ Captured .* -+", s):
            buf.append(s)
    return out


def collected_ids(root: Path, run: Callable[..., subprocess.CompletedProcess] | None = None,
                  test_file: str | None = None) -> list[str] | None:
    """The node ids pytest collects in `root` (all of them, or those of `test_file`) with the
    repository's configuration, in run order. Only the verbosity of the addopts is overridden
    (`-q --import-mode=importlib` -> `--import-mode=importlib`) so that ids, not per-file counts, are
    printed. None when the collection fails or finds nothing."""
    run = run or (lambda cmd, cwd: subprocess.run(cmd, cwd=cwd, capture_output=True, timeout=900))
    p = run(["uv", "run", "--frozen", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider",
             "-o", "addopts=--import-mode=importlib"] + ([test_file] if test_file else []), root)
    out = (p.stdout or b"").decode("utf-8", "replace") if isinstance(p.stdout, bytes) else (p.stdout or "")
    ids = [l.strip() for l in out.splitlines() if "::" in l and not l.startswith(" ")
           and (test_file is None or l.startswith(f"{test_file}::"))]
    return ids if p.returncode == 0 and ids else None


# W3: the red lines a route job may show for a reason outside the route itself. Anything else on a
# route PR fails the scenario and the check. Each entry: (job, line pattern, reason). The entries are
# per job, not per route: a family-test line in `problem-approvals` would mean PR code ran in the job
# that holds the token, so it is unexpected there.
SELFTEST_COPY_TEST = ("problems/selftest/tests/test_selftest_family.py::"
                      "test_verifier_and_schema_are_byte_identical_copies_of_thomson")
W3_EXPECTED_RED = [
    ("decision", r"reviewer `[A-Za-z0-9-]+` named in a new entry has not approved this head commit",
     "the only roster member is the PR author, and GitHub refuses an approval from the PR author"),
    ("problem-approvals",
     r"`selftest` needs an approving review on this head commit from a roster reviewer with role `scientific`",
     "contracts/roster.yaml has no reviewer with role scientific"),
    ("problem-tests", r"`selftest`: family tests exit 1",
     "only the family test that keeps the self-test verifier a byte copy of thomson's fails; W3 cannot "
     "change thomson, so any verifier change on the self-test family trips it"),
    ("formal-env-approvals",
     r"a formal/ change needs an approving review on this head commit from a roster reviewer with role `lean`",
     "contracts/roster.yaml has no reviewer with role lean"),
]


def w3_unexpected(job: str, fail_lines: list[str], log_text: str) -> list[str]:
    """The red lines of a W3 route job (`job` is its check-pr job name, `log_text` its own log) that
    W3_EXPECTED_RED does not explain."""
    bad = []
    for line in fail_lines:
        hit = next((e for e in W3_EXPECTED_RED if e[0] == job and re.fullmatch(e[1], line)), None)
        if hit and "family tests" in hit[1] and failed_tests(log_text) != [SELFTEST_COPY_TEST]:
            hit = None
        if hit is None:
            bad.append(line)
    return bad


def run_entry(run: dict, role: str) -> dict:
    return {"role": role, "id": run["id"], "attempt": run.get("run_attempt", 1), "url": run["html_url"],
            "workflow": run.get("path"), "event": run.get("event"), "head_sha": run.get("head_sha"),
            "status": run.get("status"), "conclusion": run.get("conclusion"), "created_at": run.get("created_at")}


def job_entries(jobs: list[dict], run_role: str) -> list[dict]:
    return [{"run_role": run_role, "id": j["id"], "run_id": j.get("run_id"), "name": j.get("name"),
             "conclusion": j.get("conclusion"), "head_sha": j.get("head_sha"), "url": j.get("html_url")}
            for j in sorted(jobs, key=lambda j: (j.get("name") or "", j["id"]))]


def job_by_name(jobs: list[dict], name: str) -> dict | None:
    hits = [j for j in jobs if j.get("name") == name]
    return hits[-1] if hits else None


def needs_from_jobs(jobs: list[dict]) -> dict:
    """check-pr's OPP_NEEDS for the verdict job, rebuilt from the run's real job conclusions. The Lean
    judge is a reusable workflow: its job is `lean-judge / lean-judge`, or `lean-judge` when skipped."""
    out = {}
    for need in VERDICT_NEEDS:
        if need == "lean-judge":
            js = [j for j in jobs if j.get("name") in ("lean-judge", "lean-judge / lean-judge")]
        else:
            js = [j for j in jobs if j.get("name") == need]
        if js:
            out[need] = {"result": js[-1].get("conclusion"), "outputs": {}}
    return out


def needs_from_verdict_log(text: str) -> dict | None:
    """The OPP_NEEDS the verdict job really ran with, read from the env block GitHub prints in the
    header of its `ci.py verdict` step. Since SEC-01 verdict authorizes on the gate job's outputs
    (`needs.gate.outputs`), which the jobs API does not list, so a replay needs this value, not one
    rebuilt from job conclusions. The JSON is pretty-printed: its continuation lines carry no
    timestamp. None when the log has no such block or it does not parse."""
    raw = text.splitlines()
    for k, line in enumerate(raw):
        if not re.fullmatch(r"##\[group\]Run uv run \S*tools/ci\.py verdict\b.*", _TS.sub("", line.rstrip("\r"))):
            continue
        for j in range(k + 1, min(k + 40, len(raw))):
            body = _TS.sub("", raw[j].rstrip("\r"))
            if body.startswith("##[endgroup]"):
                break
            if body.startswith("  OPP_NEEDS: {"):
                chunk = "\n".join([body[len("  OPP_NEEDS: "):]] + [l.rstrip("\r") for l in raw[j + 1:j + 400]])
                try:
                    doc, _ = json.JSONDecoder().raw_decode(chunk)
                except ValueError:
                    return None
                return doc if isinstance(doc, dict) else None
        return None
    return None


def needs_match_jobs(needs: dict, jobs: list[dict]) -> bool:
    """The OPP_NEEDS of a verdict job names exactly check-pr's verdict needs, each with the conclusion
    the jobs API lists for it, and carries the gate job's outputs."""
    gate = needs.get("gate")
    return (sorted(needs) == sorted(VERDICT_NEEDS)
            and all(isinstance(v, dict) for v in needs.values())
            and {k: v.get("result") for k, v in needs.items()}
            == {k: v["result"] for k, v in needs_from_jobs(jobs).items()}
            and isinstance(gate, dict) and isinstance(gate.get("outputs"), dict) and bool(gate["outputs"]))


def pick_runs(runs: list[dict], workflow: str, head_sha: str, event: str | None = None,
              exclude: Iterable[int] = ()) -> list[dict]:
    ex = set(exclude)
    return sorted([r for r in runs if r.get("path") == workflow and r.get("head_sha") == head_sha
                   and (event is None or r.get("event") == event) and r.get("id") not in ex],
                  key=lambda r: (r.get("created_at") or "", r["id"]))


def earliest_check_run(pr_commits: list[str], blob_at: Callable[[str], str | None], blob: str,
                       runs_at: Callable[[str], list[dict]]) -> str | None:
    """RULES 5.6 computed independently: the created_at of the earliest check-pr `pull_request` run on a
    commit of the PR whose tree holds the path with that blob."""
    best = None
    for c in pr_commits:
        if blob_at(c) != blob:
            continue
        for r in runs_at(c):
            if r.get("path") == CHECK_PR and r.get("event") == "pull_request" and r.get("head_sha") == c:
                if best is None or r["created_at"] < best:
                    best = r["created_at"]
    return best


def zip_members(blob: bytes, limit: int = 20 * 1024 * 1024) -> dict[str, bytes]:
    """The regular members of an artifact archive (names as stored; never extracted to disk)."""
    out = {}
    with zipfile.ZipFile(io.BytesIO(blob)) as zf:
        for info in zf.infolist()[:5000]:
            if info.is_dir() or info.file_size > limit:
                continue
            out[info.filename] = zf.read(info)
    return out


def git_blob_sha(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()  # noqa: S324 (git object id)


# ---------------------------------------------------------------------------
# Self-test content
# ---------------------------------------------------------------------------

POINTS = {   # exact integer configurations (brief section 6, N1); the verifier normalizes directions
    "n-0002": [["0", "0", "1"], ["0", "0", "-1"]],
    "n-0003": [["1", "-1", "0"], ["0", "1", "-1"], ["-1", "0", "1"]],
    "n-0004": [["1", "1", "1"], ["1", "-1", "-1"], ["-1", "1", "-1"], ["-1", "-1", "1"]],
    "n-0006": [["1", "0", "0"], ["-1", "0", "0"], ["0", "1", "0"], ["0", "-1", "0"], ["0", "0", "1"], ["0", "0", "-1"]],
}
SUBOPTIMAL_N2 = [["0", "0", "1"], ["1", "0", "0"]]          # a right angle: energy 1/sqrt(2), valid, not optimal
ZERO_VECTOR_N2 = [["0", "0", "0"], ["0", "0", "1"]]         # rejected by the verifier (zero vector)


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def utc_stamp() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def numeric_solution(login: str, instance: str, points: list, notes: str, method: str,
                     claimed: str | None = None, family: str = "selftest") -> tuple[str, bytes]:
    """A self-test solution file and its contract path (RULES 3.1)."""
    doc = {"problem": f"{family}/{instance}", "payload": {"points": points},
           "meta": {"agent": "opp-e2e-driver", "model": "none", "human_role": "none", "method": method,
                    "derived_from": None, "notes": notes}}
    if claimed is not None:
        doc["claimed_score"] = claimed
    data = (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    h7 = hashlib.sha256(data).hexdigest()[:7]
    date = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    return f"problems/{family}/solutions/{instance}/{login}/{date}-{h7}.json", data


def lean_solution(revision: str) -> bytes:
    """The valid tests/lean fixture with this driver's header (selftest-lean@1)."""
    body = (REPO / "tests" / "lean" / "valid" / "Solution.lean").read_text(encoding="utf-8")
    body = body.replace("agent: opp-judge-fixture", f"agent: opp-e2e-driver-{revision}", 1)
    if f"opp-e2e-driver-{revision}" not in body:
        raise RuntimeError("tests/lean/valid/Solution.lean no longer has the expected header")
    return body.encode("utf-8")


# ---------------------------------------------------------------------------
# The live session
# ---------------------------------------------------------------------------

def say(msg: str) -> None:
    print(f"[{utc_now()}] {msg}", flush=True)


class Session:
    def __init__(self, scenario: str, keep: bool, api: Api | None = None):
        self.scenario = scenario
        self.keep = keep
        self.api = api or Api()
        self.login = self.api.login()
        self.started = utc_now()
        self.stamp = utc_stamp()
        self.opened_prs: list[int] = []
        self.branches: list[str] = []
        self.doc: dict = {"contract": CONTRACT, "scenario": scenario, "repo": self.api.repo,
                          "started_utc": self.started, "login": self.login, "prs": [], "runs": [], "jobs": [],
                          "claims": {}, "notes": [], "fingerprint_scope": list(FINGERPRINT_SCOPE)}
        _git("fetch", "-q", "origin", "+refs/heads/main:refs/remotes/origin/main")
        self.main_sha = _git("rev-parse", "refs/remotes/origin/main").decode().strip()
        self.doc["base_sha"] = self.main_sha
        say(f"{scenario}: origin/main is {self.main_sha}")

    # --- evidence ----------------------------------------------------------
    def pin(self, sha: str) -> None:
        """The main SHA this evidence is bound to, and its fingerprint."""
        _git("fetch", "-q", "origin", "+refs/heads/main:refs/remotes/origin/main")
        self.doc["main_sha"] = sha
        self.doc["trusted_sha256"] = fingerprint_at(sha)

    def add_run(self, run: dict, role: str, jobs: list[dict] | None = None) -> dict:
        e = run_entry(run, role)
        self.doc["runs"].append(e)
        if jobs is not None:
            self.doc["jobs"] += job_entries(jobs, role)
        say(f"  run {role}: {e['url']} {e['event']} {e['head_sha'][:10]} -> {e['conclusion']}")
        return e

    def write(self) -> Path:
        if "main_sha" not in self.doc:
            self.pin(self.main_sha)
        self.doc["finished_utc"] = utc_now()
        p = evidence_path(self.scenario)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(self.doc, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
        say(f"wrote {p.relative_to(REPO)}")
        return p

    # --- branches and commits through the Git Data API ----------------------
    def commit(self, parent: str, files: dict[str, bytes | None], message: str) -> str:
        pc = self.api.get(f"/git/commits/{parent}")
        tree = pc["tree"]["sha"]
        if files:
            items = []
            for path, data in files.items():
                if data is None:
                    items.append({"path": path, "mode": "100644", "type": "blob", "sha": None})
                else:
                    blob = self.api.post("/git/blobs", {"content": base64.b64encode(data).decode(), "encoding": "base64"})
                    items.append({"path": path, "mode": "100644", "type": "blob", "sha": blob["sha"]})
            tree = self.api.post("/git/trees", {"base_tree": tree, "tree": items})["sha"]
        return self.api.post("/git/commits", {"message": message, "tree": tree, "parents": [parent]})["sha"]

    def branch(self, name: str, sha: str) -> None:
        self.api.post("/git/refs", {"ref": f"refs/heads/{name}", "sha": sha})
        self.branches.append(name)

    def move(self, name: str, sha: str) -> None:
        self.api.patch(f"/git/refs/heads/{name}", {"sha": sha, "force": False})

    def open_pr(self, branch: str, what: str) -> dict:
        title = f"selftest: {self.scenario} {self.stamp}"
        body = (f"Pipeline self-test opened by `tools/dev/e2e.py {self.scenario}` (brief section 6). {what}\n\n"
                "Self-test content only; it is closed by the driver unless the scenario merges it.")
        pr = self.api.post("/pulls", {"title": title, "head": branch, "base": "main", "body": body,
                                      "maintainer_can_modify": False})
        self.opened_prs.append(pr["number"])
        self.doc["prs"].append({"number": pr["number"], "url": pr["html_url"], "title": title, "branch": branch,
                                "base_sha": pr["base"]["sha"], "what": what})
        say(f"  opened PR #{pr['number']} {pr['html_url']} ({what})")
        return pr

    def pr_note(self, number: int, **kv: Any) -> None:
        for p in self.doc["prs"]:
            if p["number"] == number:
                p.update(kv)

    def ensure_label(self, name: str, description: str) -> None:
        if self.api.get_or_none(f"/labels/{name}") is None:
            self.api.post("/labels", {"name": name, "color": "ededed", "description": description})
            self.doc["notes"].append(f"created the label `{name}` ({description})")
            say(f"  created label {name}")

    def label(self, number: int, name: str) -> None:
        self.api.post(f"/issues/{number}/labels", {"labels": [name]})

    def unlabel(self, number: int, name: str) -> None:
        try:
            self.api.delete(f"/issues/{number}/labels/{name}")
        except ApiError as exc:
            if exc.status != 404:
                raise

    def cleanup(self) -> None:
        if self.keep:
            say("--keep: leaving the PRs and branches open")
            return
        for n in self.opened_prs:
            pr = self.api.get(f"/pulls/{n}")
            if pr.get("state") == "open":
                self.api.patch(f"/pulls/{n}", {"state": "closed"})
                say(f"  closed PR #{n}")
            self.pr_note(n, closed_by_driver=pr.get("state") == "open", merged=bool(pr.get("merged_at")))
        for b in self.branches:
            try:
                self.api.delete(f"/git/refs/heads/{b}")
            except ApiError as exc:
                if exc.status not in (404, 422):
                    raise

    # --- runs ---------------------------------------------------------------
    def runs_at(self, head_sha: str, event: str | None = None) -> list[dict]:
        params = {"head_sha": head_sha}
        if event:
            params["event"] = event
        return self.api.pages("/actions/runs", key="workflow_runs", params=params, max_pages=5)

    def known_runs(self, head_sha: str) -> set[int]:
        return {r["id"] for r in self.runs_at(head_sha)}

    def wait_new_run(self, head_sha: str, workflow: str, event: str, known: set[int], what: str) -> dict:
        t0 = time.monotonic()
        while True:
            hits = pick_runs(self.runs_at(head_sha, event), workflow, head_sha, event, known)
            if hits:
                return hits[0]
            if time.monotonic() - t0 > RUN_CAP_S:
                raise TimeoutError(f"no {workflow} run for {what} on {head_sha} after {RUN_CAP_S // 60} min")
            time.sleep(POLL_S)

    def wait_done(self, run_id: int, attempt: int | None = None) -> dict:
        t0 = time.monotonic()
        path = f"/actions/runs/{run_id}" + (f"/attempts/{attempt}" if attempt else "")
        while True:
            run = self.api.get(path)
            if run.get("status") == "completed":
                return run
            if time.monotonic() - t0 > RUN_CAP_S:
                raise TimeoutError(f"run {run_id} not completed after {RUN_CAP_S // 60} min")
            time.sleep(POLL_S)

    def jobs(self, run_id: int, attempt: int | None = None) -> list[dict]:
        path = f"/actions/runs/{run_id}" + (f"/attempts/{attempt}" if attempt else "") + "/jobs"
        return self.api.pages(path, key="jobs", max_pages=3)

    def run_cycle(self, head_sha: str, workflow: str, event: str, known: set[int], role: str) -> tuple[dict, list[dict]]:
        run = self.wait_new_run(head_sha, workflow, event, known, role)
        say(f"  waiting for {role}: {run['html_url']}")
        run = self.wait_done(run["id"])
        jobs = self.jobs(run["id"])
        self.add_run(run, role, jobs)
        return run, jobs

    def artifact(self, run_id: int, name: str) -> dict[str, bytes] | None:
        arts = self.api.pages(f"/actions/runs/{run_id}/artifacts", key="artifacts", max_pages=2)
        hits = [a for a in arts if a.get("name") == name and not a.get("expired")]
        if len(hits) != 1:
            return None
        return zip_members(self.api.raw(f"/actions/artifacts/{hits[0]['id']}/zip"))

    def gate_doc(self, run_id: int) -> dict | None:
        m = self.artifact(run_id, "gate")
        if not m or "gate.json" not in m:
            return None
        return json.loads(m["gate.json"])

    def job_log(self, job_id: int) -> str:
        return self.api.raw(f"/actions/jobs/{job_id}/logs").decode("utf-8", "replace")

    def check_runs(self, sha: str, name: str = "verdict") -> list[dict]:
        doc = self.api.get(f"/commits/{sha}/check-runs", {"check_name": name, "filter": "all", "per_page": 100})
        return [{"id": c["id"], "conclusion": c.get("conclusion"), "status": c.get("status"),
                 "head_sha": c.get("head_sha"), "check_suite": (c.get("check_suite") or {}).get("id"),
                 "url": c.get("html_url")} for c in doc.get("check_runs", [])]

    def check_suites(self, sha: str) -> list[dict]:
        doc = self.api.get(f"/commits/{sha}/check-suites", {"per_page": 100})
        return [{"id": s["id"], "app": (s.get("app") or {}).get("slug"), "status": s.get("status"),
                 "conclusion": s.get("conclusion"), "head_sha": s.get("head_sha")}
                for s in doc.get("check_suites", [])]


def expect(cond: bool, msg: str) -> None:
    if not cond:
        raise ScenarioFailed(msg)


class ScenarioFailed(RuntimeError):
    pass


# ---------------------------------------------------------------------------
# Scenarios
# ---------------------------------------------------------------------------

def _solution_pr(s: Session, instance: str, points: list, role: str, what: str,
                 extra: dict[str, bytes | None] | None = None) -> tuple[dict, str, str, bytes, str]:
    """Open a one-file solution PR on a fresh branch from origin/main and wait for its `opened` run.
    Returns (pr, branch, path, data, head_sha)."""
    path, data = numeric_solution(s.login, instance, points, notes=f"e2e {s.scenario} {s.stamp} {role}",
                                  method=f"Pipeline self-test file written by tools/dev/e2e.py {s.scenario}.")
    files: dict[str, bytes | None] = {path: data}
    files.update(extra or {})
    head = s.commit(s.main_sha, files, f"selftest: {s.scenario} {role}")
    branch = f"selftest/e2e-{s.scenario}-{s.stamp.lower()}-{role}"
    s.branch(branch, head)
    pr = s.open_pr(branch, what)
    return pr, branch, path, data, head


def _verdict(jobs: list[dict]) -> dict | None:
    return job_by_name(jobs, "verdict")


def scenario_w1(s: Session) -> None:
    pr, branch, path, data, head = _solution_pr(s, "n-0002", POINTS["n-0002"], "w1",
                                                "A numeric self-test solution on selftest/n-0002.")
    run, jobs = s.run_cycle(head, CHECK_PR, "pull_request", set(), "opened")
    gate = s.gate_doc(run["id"])
    v = _verdict(jobs)
    j = job_by_name(jobs, "numeric-judge")
    suites = s.check_suites(head)
    verdicts = s.check_runs(head)
    s.doc["claims"] = {
        "pr": pr["number"], "head_sha": head, "path": path, "sha256": "sha256:" + hashlib.sha256(data).hexdigest(),
        "gate": gate, "verdict_job": v and {"id": v["id"], "conclusion": v["conclusion"], "head_sha": v["head_sha"]},
        "numeric_judge_job": j and {"id": j["id"], "conclusion": j["conclusion"]},
        "check_suites": suites, "verdict_check_runs": verdicts,
    }
    s.pin(s.main_sha)
    expect(gate is not None and gate.get("ok") is True and gate.get("route") == "solution-numeric",
           f"the gate did not pass the solution route: {gate and gate.get('message')}")
    expect(j is not None and j["conclusion"] == "success", "numeric-judge did not succeed")
    expect(v is not None and v["conclusion"] == "success" and v["head_sha"] == head,
           "verdict did not succeed on the head commit")


def _verdict_summary(jobs: list[dict]) -> dict | None:
    v = _verdict(jobs)
    return v and {"id": v["id"], "conclusion": v["conclusion"], "head_sha": v["head_sha"]}


def _empty_commit(s: Session, parent: str, role: str) -> str:
    return s.commit(parent, {}, f"selftest: {s.scenario} {role} (empty commit, same tree)")


def scenario_w2(s: Session) -> None:
    """A: valid; B: the file replaced by one the verifier rejects; then a re-run of A's run."""
    pr, branch, path_a, data_a, a = _solution_pr(s, "n-0003", POINTS["n-0003"], "a",
                                                 "W2: three revisions of one numeric self-test solution.")
    n = pr["number"]
    run_a, jobs_a = s.run_cycle(a, CHECK_PR, "pull_request", set(), "A-opened")
    expect(_verdict(jobs_a)["conclusion"] == "success", "verdict on revision A did not succeed")
    path_b, data_b = numeric_solution(s.login, "n-0003", ZERO_VECTOR_N3, notes=f"e2e w2 {s.stamp} b",
                                      method="Pipeline self-test file with a zero vector (the verifier rejects it).")
    b = s.commit(a, {path_a: None, path_b: data_b}, "selftest: w2 B (a file the verifier rejects)")
    s.move(branch, b)
    before_b = s.check_runs(b)              # right after the push, before B's own run completes
    run_b, jobs_b = s.run_cycle(b, CHECK_PR, "pull_request", set(), "B-synchronize")
    after_b = s.check_runs(b)
    # re-run the old revision's run after the push
    s.api.post(f"/actions/runs/{run_a['id']}/rerun", {})
    t0 = time.monotonic()
    while True:
        r = s.api.get(f"/actions/runs/{run_a['id']}")
        if r.get("run_attempt", 1) >= 2:
            break
        expect(time.monotonic() - t0 < RUN_CAP_S, "the re-run of A never started")
        time.sleep(POLL_S)
    rerun = s.wait_done(run_a["id"], 2)
    jobs_rerun = s.jobs(run_a["id"], 2)
    s.add_run(rerun, "A-rerun-after-B", jobs_rerun)
    head_now = s.api.get(f"/pulls/{n}")["head"]["sha"]
    s.doc["claims"] = {
        "pr": n, "revision_a": a, "revision_b": b, "pr_head_after": head_now,
        "path_a": path_a, "path_b": path_b,
        "verdict_a": _verdict_summary(jobs_a), "verdict_b": _verdict_summary(jobs_b),
        "verdict_a_rerun": _verdict_summary(jobs_rerun),
        "numeric_judge_b": _verdict_summary([dict(j, name="verdict") for j in jobs_b if j.get("name") == "numeric-judge"]),
        "verdict_check_runs_on_b_right_after_push": before_b,
        "verdict_check_runs_on_b_after_its_run": after_b,
        "verdict_check_runs_on_b_after_rerun_of_a": s.check_runs(b),
        "verdict_check_runs_on_a_after_rerun": s.check_runs(a),
        "verdict_b_log_fail_lines": [l for l in log_lines(s.job_log(_verdict(jobs_b)["id"]))
                                     if l.startswith("**FAIL**") or "judge outcome" in l][:5],
    }
    s.pin(s.main_sha)
    expect(_verdict(jobs_b)["conclusion"] == "failure", "verdict on revision B did not fail")
    expect(not any(c["conclusion"] == "success" for c in s.doc["claims"]["verdict_check_runs_on_b_after_rerun_of_a"]),
           "a successful verdict check run is attached to revision B")
    expect(head_now == b, "the PR head moved")
    s.doc["notes"].append("A re-run of revision A's check-pr run after the push to B concluded "
                          f"{rerun.get('conclusion')} with verdict {_verdict(jobs_rerun)['conclusion']} on A "
                          "(the event payload of the original run names A). Its check run is attached to A, not to "
                          "the PR head B, so it cannot satisfy the required check on B; compare R-C-43's strict "
                          "reading (the head SHA read when verdict runs).")


ZERO_VECTOR_N3 = [["0", "0", "0"], ["0", "1", "-1"], ["-1", "0", "1"]]


def _wait_judge_and_cancel(s: Session, run: dict, job_names: tuple[str, ...]) -> tuple[dict, list[dict], str | None]:
    """Poll the run's jobs and cancel the run while one of `job_names` is in progress. The state is set only when
    one of those jobs really ended cancelled: a judge that finished before the cancel landed gives None (W8 run
    46478469752 recorded "cancelled" for an audit whose re-judge jobs had all succeeded)."""
    t0 = time.monotonic()
    sent = False
    while True:
        jobs = s.jobs(run["id"])
        js = [j for j in jobs if j.get("name") in job_names]
        if any(j.get("status") == "in_progress" for j in js):
            s.api.post(f"/actions/runs/{run['id']}/cancel", {})
            sent = True
            break
        if js and all(j.get("status") == "completed" for j in js):
            break
        r = s.api.get(f"/actions/runs/{run['id']}")
        if r.get("status") == "completed" or time.monotonic() - t0 > RUN_CAP_S:
            break
        time.sleep(POLL_S)
    done = s.wait_done(run["id"])
    jobs = s.jobs(run["id"])
    cancelled = sorted(j["name"] for j in jobs if j.get("name") in job_names and j.get("conclusion") == "cancelled")
    state = f"cancelled while the judge was in progress ({', '.join(cancelled)} cancelled)" if sent and cancelled else None
    return done, jobs, state


def scenario_lean(s: Session) -> None:
    """The formal label flow on one PR, never merged (W2 formal part; W4 skipped, wrong revision and
    cancelled; W7 workflow_call path)."""
    s.ensure_label(JUDGE_LABEL, "Starts the Lean judge on this revision (RULES 6)")
    s.ensure_label(OTHER_LABEL, "Pipeline self-test marker (any label other than judge)")
    path = f"problems/selftest-lean/solutions/v1/{s.login}.lean"
    a1 = s.commit(s.main_sha, {path: lean_solution(s.stamp.lower())}, "selftest: lean revision 1")
    branch = f"selftest/e2e-lean-{s.stamp.lower()}"
    s.branch(branch, a1)
    pr = s.open_pr(branch, "W2/W4/W7: the formal judge label flow on selftest-lean.")
    n = pr["number"]
    steps = {}

    def step(role: str, head: str, action: Callable[[], None] | None) -> tuple[dict, list[dict]]:
        known = s.known_runs(head)
        if action:
            action()
        run, jobs = s.run_cycle(head, CHECK_PR, "pull_request", known, role)
        steps[role] = {"run": run["id"], "head": head, "verdict": _verdict_summary(jobs),
                       "lean_judge": [{"id": j["id"], "name": j["name"], "conclusion": j["conclusion"]}
                                      for j in jobs if j.get("name", "").startswith("lean-judge")]}
        return run, jobs

    # 1. opened without the label: lean-judge skipped, verdict fails (W4 skipped)
    _, j1 = step("1-opened-unlabelled", a1, None)
    g = s.gate_doc(steps["1-opened-unlabelled"]["run"])
    steps["1-opened-unlabelled"]["gate"] = g
    expect(g is not None and g.get("ok") is True and g.get("route") == "solution-formal",
           f"the gate did not pass the formal solution: {g and g.get('message')}")
    # 2. the judge label on revision 1: the Lean judge runs (workflow_call) and verdict passes
    _, j2 = step("2-judge-label-rev1", a1, lambda: s.label(n, JUDGE_LABEL))
    expect(_verdict(j2)["conclusion"] == "success", "verdict did not pass after the judge label on revision 1")
    # 3. a new revision (empty commit, same tree): the label from revision 1 no longer counts
    a2 = _empty_commit(s, a1, "lean revision 2")
    step("3-synchronize-rev2", a2, lambda: s.move(branch, a2))
    # 4. another label on revision 2: the judge success on revision 1 is not looked up (wrong revision)
    step("4-other-label-rev2", a2, lambda: s.label(n, OTHER_LABEL))
    # 5. the judge label again, cancelled while the Lean judge runs
    s.unlabel(n, JUDGE_LABEL)
    known = s.known_runs(a2)
    s.label(n, JUDGE_LABEL)
    run5 = s.wait_new_run(a2, CHECK_PR, "pull_request", known, "5-judge-label-cancelled")
    done5, j5, how = _wait_judge_and_cancel(s, run5, ("lean-judge / lean-judge",))
    s.add_run(done5, "5-judge-label-cancelled", j5)
    steps["5-judge-label-cancelled"] = {"run": done5["id"], "head": a2, "verdict": _verdict_summary(j5), "how": how,
                                        "lean_judge": [{"id": j["id"], "name": j["name"], "conclusion": j["conclusion"]}
                                                       for j in j5 if j.get("name", "").startswith("lean-judge")]}
    # 6. the judge label once more, to completion: verdict passes on revision 2
    s.unlabel(n, JUDGE_LABEL)
    _, j6 = step("6-judge-label-rev2", a2, lambda: s.label(n, JUDGE_LABEL))
    # 7. positive control: another label on revision 2 now finds the judge success of step 6
    s.unlabel(n, OTHER_LABEL)
    step("7-other-label-after-judge", a2, lambda: s.label(n, OTHER_LABEL))
    s.doc["claims"] = {"pr": n, "path": path, "revision_1": a1, "revision_2": a2, "steps": steps}
    s.pin(s.main_sha)
    v = {k: (st["verdict"] or {}).get("conclusion") for k, st in steps.items()}
    expect(v["1-opened-unlabelled"] == "failure", "verdict did not fail with the Lean judge skipped")
    expect(v["3-synchronize-rev2"] == "failure", "verdict on revision 2 did not fail before the label")
    expect(v["4-other-label-rev2"] == "failure", "a non-judge label on revision 2 passed on revision 1's judge run")
    expect(v["5-judge-label-cancelled"] != "success", "verdict passed with a cancelled Lean judge")
    expect(how is not None, "the Lean judge finished before it could be cancelled")
    expect(v["6-judge-label-rev2"] == "success", "verdict did not pass after the judge label on revision 2")
    expect(v["7-other-label-after-judge"] == "success", "a non-judge label did not find the judge run on this revision")


def _artifact_dir(members: dict[str, bytes], dest: Path) -> None:
    for name, data in members.items():
        parts = Path(name).parts
        if not parts or any(p in ("..", "") or p.startswith("/") for p in parts):
            raise RuntimeError("unsafe artifact member name")
        f = dest.joinpath(*parts)
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(data)


def verdict_replay(base_sha: str, pr: int, head_sha: str, run_id: int, needs: dict, gate: dict[str, bytes],
                   reports: dict[str, bytes], run: Callable[..., subprocess.CompletedProcess] | None = None) -> dict:
    """`tools/ci.py verdict` from a checkout of the PR's base commit, on real artifacts: the gate
    result of one run and the numeric judge reports of another (W4 wrong revision). No token is set,
    so the numeric route reads nothing from the API."""
    run = run or (lambda cmd, env: subprocess.run(cmd, capture_output=True, env=env, timeout=600))
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        wt = td / "base"
        _git("worktree", "add", "-q", "--detach", str(wt), base_sha)
        try:
            _artifact_dir(gate, td / "gate")
            _artifact_dir(reports, td / "reports" / "numeric-reports")
            event = {"action": "synchronize", "number": pr, "repository": {"default_branch": "main"},
                     "pull_request": {"number": pr, "head": {"sha": head_sha}, "base": {"sha": base_sha}}}
            (td / "event.json").write_text(json.dumps(event), encoding="utf-8")
            env = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "LANG", "UV_CACHE_DIR",
                                                                  "UV_PYTHON_INSTALL_DIR", "XDG_CACHE_HOME")}
            env.update({"GITHUB_EVENT_NAME": "pull_request", "GITHUB_REPOSITORY": GH_REPO,
                        "GITHUB_RUN_ID": str(run_id), "GITHUB_RUN_ATTEMPT": "1", "GITHUB_SHA": head_sha,
                        "GITHUB_EVENT_PATH": str(td / "event.json"), "OPP_NEEDS": json.dumps(needs)})
            cmd = ["uv", "run", str(wt / "tools" / "ci.py"), "verdict", "--gate", str(td / "gate"),
                   "--reports", str(td / "reports")]
            p = run(cmd, env)
            out = (p.stdout or b"").decode("utf-8", "replace") + (p.stderr or b"").decode("utf-8", "replace")
            return {"command": "uv run <base checkout>/tools/ci.py verdict --gate <gate artifact> --reports <reports>",
                    "exit": p.returncode,
                    "lines": [l for l in out.splitlines() if l.strip() and not l.startswith(("Installed", "Resolved"))][-12:]}
        finally:
            _git("worktree", "remove", "--force", str(wt), check=False)


def scenario_w4(s: Session) -> None:
    pr, branch, path, data, a = _solution_pr(s, "n-0004", POINTS["n-0004"], "a",
                                             "W4: a cancelled judge and a wrong-revision replay.")
    n = pr["number"]
    run_a, jobs_a = s.run_cycle(a, CHECK_PR, "pull_request", set(), "A-opened")
    expect(_verdict(jobs_a)["conclusion"] == "success", "verdict on revision A did not succeed")
    b = _empty_commit(s, a, "B")
    known = s.known_runs(b)
    s.move(branch, b)
    run_b, jobs_b = s.run_cycle(b, CHECK_PR, "pull_request", known, "B-synchronize")
    expect(_verdict(jobs_b)["conclusion"] == "success", "verdict on revision B did not succeed")
    gate_b = s.artifact(run_b["id"], "gate")
    rep_a = s.artifact(run_a["id"], "numeric-reports")
    rep_b = s.artifact(run_b["id"], "numeric-reports")
    expect(bool(gate_b and rep_a and rep_b), "an artifact of runs A or B is missing")
    vb = _verdict(jobs_b)
    needs_b = needs_from_verdict_log(s.job_log(vb["id"])) if vb else None
    expect(needs_b is not None, f"run {run_b['id']}: no OPP_NEEDS in the verdict job's log")
    expect(needs_match_jobs(needs_b, jobs_b),
           f"run {run_b['id']}: the verdict job's OPP_NEEDS {sorted(needs_b)} does not match the run's jobs")
    wrong = verdict_replay(s.main_sha, n, b, run_b["id"], needs_b, gate_b, rep_a)
    control = verdict_replay(s.main_sha, n, b, run_b["id"], needs_b, gate_b, rep_b)
    rep_a_doc = json.loads(next(v for k, v in rep_a.items() if k.endswith(".json")))
    # C: a third revision whose run is cancelled while the numeric judge runs
    cancelled = None
    c = b
    for attempt in range(3):
        c = _empty_commit(s, c, f"C{attempt}")
        known = s.known_runs(c)
        s.move(branch, c)
        run_c = s.wait_new_run(c, CHECK_PR, "pull_request", known, "C-synchronize")
        done_c, jobs_c, how = _wait_judge_and_cancel(s, run_c, ("numeric-judge",))
        s.add_run(done_c, f"C{attempt}-synchronize-cancelled", jobs_c)
        if how is not None:
            cancelled = {"run": done_c["id"], "head": c, "how": how, "verdict": _verdict_summary(jobs_c),
                         "numeric_judge": [{"id": j["id"], "conclusion": j["conclusion"]}
                                           for j in jobs_c if j.get("name") == "numeric-judge"]}
            break
        s.doc["notes"].append(f"revision C{attempt}: the numeric judge finished before it could be cancelled")
    s.doc["claims"] = {
        "pr": n, "revision_a": a, "revision_b": b, "path": path,
        "artifacts": {"gate_of_b": run_b["id"], "numeric_reports_of_a": run_a["id"], "numeric_reports_of_b": run_b["id"]},
        "report_a_head_sha": rep_a_doc.get("head_sha"), "needs_b": needs_b,
        "replay_wrong_revision": wrong, "replay_control": control, "cancelled": cancelled,
    }
    s.pin(s.main_sha)
    expect(wrong["exit"] == 1 and any("judged another revision" in l for l in wrong["lines"]),
           f"the replay with revision A's report did not fail on the revision check: {wrong}")
    expect(control["exit"] == 0, f"the control replay with revision B's own report did not pass: {control}")
    expect(cancelled is not None, "no run could be cancelled while the numeric judge ran")
    expect((cancelled["verdict"] or {}).get("conclusion") != "success", "verdict passed with a cancelled judge")


def _main_file(sha: str, path: str) -> bytes | None:
    p = subprocess.run(["git", "-C", str(REPO), "show", f"{sha}:{path}"], capture_output=True)
    return p.stdout if p.returncode == 0 else None


def _main_solutions(sha: str, prefix: str) -> list[str]:
    out = _git("ls-tree", "-r", "--name-only", "-z", sha, "--", prefix).split(b"\0")
    return sorted(x.decode() for x in out if x)


def scenario_w3(s: Session) -> None:
    """One PR per route plus a mixed PR, opened together, all closed without merging."""
    policy_msg = None
    pol = _main_file(s.main_sha, "contracts/path-policy.yaml")
    m = re.search(r'^  mixed-solution: "(.*)"$', (pol or b"").decode(), re.M)
    policy_msg = m.group(1) if m else None
    expect(policy_msg is not None, "contracts/path-policy.yaml on main has no mixed-solution message")
    note = f"route self-test {s.stamp} (W3); this PR is closed without merging"
    cases: dict[str, dict[str, bytes | None]] = {}
    # catalog: a comment line on an existing draft entry (no new science)
    cat = None
    for p in _main_solutions(s.main_sha, "catalog"):
        if p.endswith(".yaml") and re.search(rb"^state: draft\s*$", _main_file(s.main_sha, p) or b"", re.M):
            cat = p
            break
    expect(cat is not None, "no draft catalog entry on main")
    cases["catalog"] = {cat: _main_file(s.main_sha, cat) + f"# {note}\n".encode()}
    # decision: an entry for a merged canary submission (or the instance file when none is merged)
    sols = [p for p in _main_solutions(s.main_sha, "problems/selftest/solutions/n-0002") if p.endswith(".json")]
    today = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    if sols:
        sub = "sha256:" + hashlib.sha256(_main_file(s.main_sha, sols[0])).hexdigest()
        dpath = f"decisions/selftest/n-0002/{sub.removeprefix('sha256:')}.yaml"
    else:
        sub, dpath = None, "decisions/selftest/n-0002/instance.yaml"
        s.doc["notes"].append("no merged canary on main: the decision PR uses instance.yaml")
    ddoc = ("problem: selftest/n-0002\n" + (f'submission_sha256: "{sub}"\n' if sub else "submission_sha256: null\n")
            + "entries:\n  - kind: correction\n" f'    date: "{today}"\n' f"    reviewer: {s.login}\n"
            f'    reason: "Decision-route self-test (W3). Closed without merging; it records no decision."\n'
            "    path: null\n")
    cases["decision"] = {dpath: ddoc.encode()}
    # problem: a verifier change on the self-test family with a version bump
    ver = _main_file(s.main_sha, "problems/selftest/verifier.py")
    prob = _main_file(s.main_sha, "problems/selftest/problem.yaml").decode()
    vm = re.search(r"^version: (\d+)", prob, re.M)
    expect(ver is not None and vm is not None, "the self-test family has no verifier or version on main")
    cases["problem"] = {"problems/selftest/verifier.py": ver + f"# {note}\n".encode(),
                        "problems/selftest/problem.yaml":
                            (prob[:vm.start(1)] + str(int(vm.group(1)) + 1) + prob[vm.end(1):]).encode()}
    # formal-env: a comment line in formal/lakefile.toml
    lake = _main_file(s.main_sha, "formal/lakefile.toml")
    cases["formal-env"] = {"formal/lakefile.toml": lake + f"# {note}\n".encode()}
    # platform: a line in docs/build/LATER.md
    later = _main_file(s.main_sha, "docs/build/LATER.md")
    cases["platform"] = {"docs/build/LATER.md": later + f"\n<!-- {note} -->\n".encode()}
    # mixed: a solution file plus a platform file
    spath, sdata = numeric_solution(s.login, "n-0006", POINTS["n-0006"], notes=f"e2e w3 {s.stamp} mixed",
                                    method="Pipeline self-test file in a mixed PR (W3).")
    cases["mixed-solution"] = {spath: sdata, "docs/build/LATER.md": later + f"\n<!-- {note} -->\n".encode()}
    opened = {}
    for route, files in cases.items():
        head = s.commit(s.main_sha, files, f"selftest: w3 {route}")
        branch = f"selftest/e2e-w3-{s.stamp.lower()}-{route}"
        s.branch(branch, head)
        pr = s.open_pr(branch, f"W3: the {route} route.")
        opened[route] = (pr, head)
    results = {}
    for route, (pr, head) in opened.items():
        run, jobs = s.run_cycle(head, CHECK_PR, "pull_request", set(), f"{route}-opened")
        gate = s.gate_doc(run["id"])
        jobs_by = {j["name"]: j.get("conclusion") for j in jobs}
        fails, unexpected, failed = [], [], []
        for name in route_job_names():
            if jobs_by.get(name) not in (None, "skipped"):
                log = s.job_log(job_by_name(jobs, name)["id"])
                lines = report_fail_lines(log)
                fails += [f"{name}: {l}" for l in lines]
                failed += failed_tests(log)
                if name in ROUTE_JOBS.get(route, ()):
                    unexpected += [f"{name}: {l}" for l in w3_unexpected(name, lines, log)]
                else:
                    unexpected += [f"{name}: {l}" for l in lines]
                if jobs_by.get(name) == "failure" and not lines:
                    # a red job with no red line in its report: a step outside the report failed (W3 run
                    # 46513479567: the bubblewrap download after a PASS report); accept's W3 rejects it too
                    unexpected.append(f"{name}: failed with no FAIL line in its report")
        results[route] = {"pr": pr["number"], "head": head, "files": sorted(cases[route]), "run": run["id"],
                          "gate": gate and {k: gate.get(k) for k in ("route", "routes", "ok", "message", "head_sha")},
                          "jobs": jobs_by, "route_fail_lines": fails[:20], "unexpected_fail_lines": unexpected[:20],
                          "failed_tests": failed[:60]}
    # R-B-54: did the platform PR's unit tests on the hosted runner run and pass tests/judge/test_timing.py?
    rb54: dict[str, Any] = {"test_file": TIMING_FILE}
    plat = results.get("platform")
    pj = plat and job_by_name(s.jobs(plat["run"]), "platform-checks")
    if pj and pj.get("conclusion") not in (None, "skipped"):
        log = s.job_log(pj["id"])
        _git("fetch", "-q", "origin", f"refs/heads/selftest/e2e-w3-{s.stamp.lower()}-platform")
        with Worktrees() as wt:
            ids = collected_ids(wt.at(plat["head"], "platform"), test_file=TIMING_FILE)
        res = named_results(log, TIMING_FILE, ids, "summary")
        prob = _main_file(plat["head"], "problems/thomson/problem.yaml") or b""
        lim = re.search(rb"^  time_limit_s: (\d+)\s*$", prob, re.M)
        rb54.update({"job": pj["id"], "run": plat["run"], "head": plat["head"],
                     "collected_at_head": ids, "passed_lines": res["lines"], "missing": res["missing"],
                     "other": res["other"], "unexpected": res["unexpected"], "ok": res["ok"],
                     "printed": passes_output(log, [i.split("::", 1)[1] for i in ids or []]),
                     "thomson_time_limit_s": int(lim.group(1)) if lim else None,
                     "note": "platform-checks runs the unit tests with `-rA`: each test of the file collected at "
                             "the PR head must have exactly one `PASSED <id>` line in the job's short test "
                             "summary; `printed` is the test's own timing line from the PASSES section"})
        if not res["ok"]:
            s.doc["notes"].append(f"R-B-54: job {pj['id']} does not show every test of {TIMING_FILE} passing by "
                                  f"name: collected {ids}, missing {res['missing']}, other {res['other']}, "
                                  f"unexpected {res['unexpected']}")
    s.doc["claims"] = {"routes": results, "mixed_message_on_main": policy_msg, "r_b_54": rb54,
                       "expected_red": [{"job": j, "line": l, "why": w} for j, l, w in W3_EXPECTED_RED]}
    s.pin(s.main_sha)
    red = {route: r["unexpected_fail_lines"] for route, r in results.items() if r["unexpected_fail_lines"]}
    expect(not red, "a route job failed on more than its expected red lines: "
           + "; ".join(f"{route} PR #{results[route]['pr']} run {results[route]['run']}: {' | '.join(ls)}"
                       for route, ls in red.items()))
    for route, r in results.items():
        g = r["gate"] or {}
        if route == "mixed-solution":
            expect(g.get("ok") is False and g.get("route") == "mixed-solution" and g.get("message") == policy_msg,
                   f"the mixed PR did not fail with the split message: {g}")
            expect(r["jobs"].get("verdict") == "failure", "verdict did not fail on the mixed PR")
        else:
            expect(g.get("routes") == [route], f"the {route} PR took routes {g.get('routes')}")
            for own in ROUTE_JOBS[route]:
                expect(r["jobs"].get(own) in ("success", "failure"), f"{own} did not run on the {route} PR")
            others = [n for n in route_job_names() if n not in ROUTE_JOBS[route]]
            expect(all(r["jobs"].get(o) == "skipped" for o in others + ["numeric-judge", "lean-judge"]),
                   f"another route's job ran on the {route} PR: {r['jobs']}")


def _records_head(s: Session) -> str | None:
    r = s.api.get_or_none("/git/ref/heads/records")
    return r["object"]["sha"] if r else None


def fetch_refs() -> None:
    _git("fetch", "-q", "origin", "+refs/heads/main:refs/remotes/origin/main",
         "+refs/heads/records:refs/remotes/origin/records")


class Worktrees:
    """Detached checkouts at given commits, removed on exit."""

    def __init__(self):
        self.td = Path(tempfile.mkdtemp(prefix="opp-e2e-"))
        self.paths: list[Path] = []

    def at(self, sha: str, name: str) -> Path:
        p = self.td / name
        _git("worktree", "add", "-q", "--detach", str(p), sha)
        self.paths.append(p)
        return p

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        for p in self.paths:
            _git("worktree", "remove", "--force", str(p), check=False)
        _git("worktree", "prune", check=False)
        shutil.rmtree(self.td, ignore_errors=True)


def spec_ids_of(main: Path) -> dict[str, str]:
    o = _oppcore()
    return {i.problem_id: o.spec_id(main, i.problem_id) for f in o.list_families(main) for i in o.instances(main, f)}


def build_index(main: Path, records: Path | None, out: Path) -> dict:
    cmd = ["uv", "run", str(main / "tools" / "build_index.py"), "--main", str(main), "--out", str(out)]
    if records is not None:
        cmd += ["--records", str(records)]
    p = subprocess.run(cmd, capture_output=True, timeout=900)
    if p.returncode != 0:
        raise RuntimeError(f"build_index failed: {p.stderr.decode(errors='replace')[-500:]}")
    return json.loads((out / "leaderboard.json").read_bytes())


def results_of(leaderboard: dict, problem_id: str) -> list[dict]:
    """The `results` of one instance in leaderboard.json (PLAN 2.4)."""
    found = []

    def walk(x):
        if isinstance(x, dict):
            if (x.get("problem") == problem_id or x.get("id") == problem_id) and isinstance(x.get("results"), list):
                found.extend(x["results"])
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(leaderboard)
    return found


def _run_order(run_id: str) -> tuple[int, int]:
    m = re.fullmatch(r"gh-([0-9]+)-([0-9]+)", run_id or "")
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


def deciding_evaluation(result: dict) -> dict | None:
    """RULES 4: the earliest accepted record/reverify evaluation under the current spec (an audit never
    decides). The index publishes the evaluations; this picks the one whose score the result carries."""
    evs = [e for e in result.get("evaluations", []) if e.get("current_spec") and e.get("outcome") == "accepted"
           and e.get("kind") in ("record", "reverify")]
    return min(evs, key=lambda e: _run_order(e.get("run_id"))) if evs else None


def _record_files(ref: str, prefix: str = "records/") -> dict[str, str]:
    out = _git("ls-tree", "-r", "-z", ref, "--", prefix).split(b"\0")
    files = {}
    for rec in out:
        if rec:
            meta, path = rec.split(b"\t", 1)
            files[path.decode()] = meta.decode().split()[2]
    return files


def _wait_push_run(s: Session, sha: str, workflow: str, role: str) -> tuple[dict, list[dict]]:
    return s.run_cycle(sha, workflow, "push", set(), role)


def scenario_w5(s: Session) -> None:
    sub = bool(getattr(s.args, "suboptimal", False))
    points = SUBOPTIMAL_N2 if sub else POINTS["n-0002"]
    pr, branch, path, data, head = _solution_pr(
        s, "n-0002", points, "w5",
        "W5: a self-test solution to merge (" + ("a valid, non-optimal configuration" if sub else "the exact optimum") + ").")
    n = pr["number"]
    run_pr, jobs_pr = s.run_cycle(head, CHECK_PR, "pull_request", set(), "pr-opened")
    expect(_verdict(jobs_pr)["conclusion"] == "success", "verdict did not succeed; the PR is not merged")
    records_before = _records_head(s)
    merge = s.api.put(f"/pulls/{n}/merge", {"merge_method": "squash", "sha": head,
                                            "commit_title": f"selftest: w5 {s.stamp} (#{n})"})
    m = merge["sha"]
    s.pr_note(n, merged=True, merge_sha=m)
    say(f"  squash-merged PR #{n} as {m}")
    run, jobs = _wait_push_run(s, m, RECORD, "record")
    run_id = f"gh-{run['id']}-{run.get('run_attempt', 1)}"
    by = {j["name"]: j for j in jobs}
    claims: dict[str, Any] = {"pr": n, "head_sha": head, "merge_sha": m, "path": path,
                              "sha256": "sha256:" + hashlib.sha256(data).hexdigest(),
                              "suboptimal": sub, "records_before": records_before, "run_id": run_id,
                              "jobs": {k: v.get("conclusion") for k, v in by.items()}}
    s.doc["claims"] = claims
    s.pin(m)
    expect(all(by.get(k, {}).get("conclusion") == "success" for k in ("plan", "judge", "write")),
           f"the record chain did not succeed: {claims['jobs']}")
    judge_log = s.job_log(by["judge"]["id"])
    claims["judge_token_permissions_block"] = log_group(judge_log, "GITHUB_TOKEN Permissions")
    claims["judge_token_permissions"] = token_permissions(judge_log)
    fetch_refs()
    rec_head = _git("rev-parse", "refs/remotes/origin/records").decode().strip()
    with Worktrees() as wt:
        main_dir = wt.at(m, "main")
        o = _oppcore()
        spec = o.spec_id(main_dir, "selftest/n-0002")
        expected = o.record_path("selftest/n-0002", claims["sha256"], spec, run_id, path)
    writer = _git("log", "--format=%H", f"--grep={run_id}", "refs/remotes/origin/records").decode().split()
    claims.update({"spec_id": spec, "expected_record_path": expected, "records_after": rec_head,
                   "records_commit_of_run": writer[0] if writer else None})
    raw = _main_file("refs/remotes/origin/records", expected)
    expect(raw is not None, f"no record at the contract path {expected}")
    rec = json.loads(raw)
    o = _oppcore()
    claims["record_validation_errors"] = o.validate(rec, "record")
    claims["record"] = {"run": rec.get("run"), "submission": {k: rec["submission"].get(k) for k in
                        ("path", "sha256", "pr", "head_sha", "first_seen", "first_seen_basis", "author")},
                        "result": rec.get("result"), "spec": rec.get("spec")}
    # first_seen, independently from the API (RULES 5.6)
    commits = [c["sha"] for c in s.api.pages(f"/pulls/{n}/commits")]
    blob = git_blob_sha(data)

    def blob_at(c: str) -> str | None:
        r = s.api.get_or_none(f"/contents/{path}", {"ref": c})
        return r.get("sha") if isinstance(r, dict) else None

    first = earliest_check_run(commits, blob_at, blob, lambda c: s.runs_at(c, "pull_request"))
    claims["first_seen_from_api"] = first
    # build-deploy inputs and the built leaderboard.json
    build_log = s.job_log(by[RECORD_BUILD_JOB]["id"]) if RECORD_BUILD_JOB in by else ""
    claims["build_deploy_inputs"] = workflow_inputs(build_log)
    site = s.artifact(run["id"], "site") or {}
    lb_names = sorted(k for k in site if k.endswith("leaderboard.json"))
    lb = json.loads(site[lb_names[0]]) if lb_names else {}
    claims["site_leaderboard"] = {"member": lb_names[0] if lb_names else None, "main_sha": lb.get("main_sha"),
                                  "records_sha": lb.get("records_sha")}
    dep = by.get(RECORD_DEPLOY_JOB)
    claims["deploy"] = {"conclusion": dep and dep.get("conclusion"),
                        "errors": error_lines(s.job_log(dep["id"])) if dep else []}
    expect(not claims["record_validation_errors"], "the record does not validate")
    expect(claims["judge_token_permissions"] and set(claims["judge_token_permissions"].values()) == {"read"},
           f"the judge job's token is not read-only: {claims['judge_token_permissions']}")
    expect(rec["submission"]["first_seen"] == first and rec["submission"]["first_seen_basis"] == "check-run",
           f"first_seen {rec['submission']['first_seen']} != API {first}")
    expect(claims["build_deploy_inputs"].get("main_sha") == m
           and claims["build_deploy_inputs"].get("records_sha") == claims["records_commit_of_run"],
           f"build-deploy inputs {claims['build_deploy_inputs']}")
    expect(lb.get("main_sha") == m and lb.get("records_sha") == claims["records_commit_of_run"],
           "the built leaderboard.json does not name both commits")
    if (dep or {}).get("conclusion") != "success":
        s.doc["notes"].append("deploy did not succeed: " + "; ".join(claims["deploy"]["errors"])[:400])
    else:
        # The deployed leaderboard.json as it stood right after this run's deploy. Every later push to main
        # redeploys the site, so W5 checks the exact commit ids on this fetch and, live, only that the
        # site has not gone back past them (D-050).
        claims["deployed_leaderboard"] = fetch_deployed_leaderboard(s, lb_names[0] if lb_names else "leaderboard.json",
                                                                    m, claims["records_commit_of_run"])
        expect(claims["deployed_leaderboard"].get("main_sha") == m
               and claims["deployed_leaderboard"].get("records_sha") == claims["records_commit_of_run"],
               f"the deployed leaderboard.json does not name both commits: {claims['deployed_leaderboard']}")


def site_url(api: Any = None) -> str | None:
    """The deployed address: OPP_SITE_URL in the environment, else the repository variable (D-032)."""
    url = os.environ.get("OPP_SITE_URL", "").strip()
    if not url and api is not None:
        r = api.get_or_none("/actions/variables/OPP_SITE_URL")
        url = (r or {}).get("value", "").strip() if isinstance(r, dict) else ""
    if not re.fullmatch(r"https://[a-z0-9.-]+(/[A-Za-z0-9._~/-]*)?", url):
        return None
    return url if url.endswith("/") else url + "/"


def fetch_leaderboard(url: str, member: str) -> dict:
    """GET <site>/<member> over https; the parsed document's two commit ids, with where and when."""
    full = url + member.lstrip("/")
    p = subprocess.run(["curl", "-sS", "--fail", "--proto", "=https", "--max-time", "60", "-H", "Cache-Control: no-cache",
                        full], capture_output=True, timeout=90, check=False)
    out = {"url": full, "fetched_at": utc_now(), "curl_exit": p.returncode}
    if p.returncode == 0:
        out["sha256"] = hashlib.sha256(p.stdout).hexdigest()
        try:
            d = json.loads(p.stdout)
        except ValueError:
            d = {}
        out["main_sha"], out["records_sha"] = d.get("main_sha"), d.get("records_sha")
    return out


def fetch_deployed_leaderboard(s: Session, member: str, main_sha: str, records_sha: str | None,
                               wait_s: int = 300) -> dict:
    url = site_url(s.api)
    if url is None:
        return {"error": "no OPP_SITE_URL (environment or repository variable)"}
    t0, got = time.monotonic(), {}
    while time.monotonic() - t0 < wait_s:
        got = fetch_leaderboard(url, member)
        if got.get("main_sha") == main_sha and got.get("records_sha") == records_sha:
            break
        time.sleep(10)
    return got


def scenario_i3(s: Session) -> None:
    fetch_refs()
    r0 = _records_head(s)
    expect(r0 is not None, "no `records` branch yet: run w5 first")
    before = _record_files("refs/remotes/origin/records")
    canary = {p: b for p, b in before.items() if p.startswith("records/selftest/")}
    expect(bool(canary), "no self-test record on `records`: run w5 first")
    prob = _main_file(s.main_sha, "problems/selftest/problem.yaml").decode()
    vm = list(re.finditer(r"^version: (\d+)", prob, re.M))
    expect(len(vm) == 1, "problems/selftest/problem.yaml has no single top-level version line")
    old_v = int(vm[0].group(1))
    new = prob[:vm[0].start(1)] + str(old_v + 1) + prob[vm[0].end(1):]
    head = s.commit(s.main_sha, {"problems/selftest/problem.yaml": new.encode()},
                    f"selftest: i3 bump the self-test family version {old_v} -> {old_v + 1}")
    branch = f"selftest/e2e-i3-{s.stamp.lower()}"
    s.branch(branch, head)
    pr = s.open_pr(branch, f"I3: bump problems/selftest version {old_v} -> {old_v + 1} (statement_version is hashed).")
    n = pr["number"]
    run_pr, jobs_pr = s.run_cycle(head, CHECK_PR, "pull_request", set(), "pr-opened")
    gate = s.gate_doc(run_pr["id"])
    # SEC-01: two problem jobs. problem-approvals (token, no PR code) writes the re-verification list;
    # problem-tests runs the PR's family tests with no token.
    pa, pt = job_by_name(jobs_pr, "problem-approvals"), job_by_name(jobs_pr, "problem-tests")
    pa_log = s.job_log(pa["id"]) if pa else ""
    pt_log = s.job_log(pt["id"]) if pt else ""
    fails, t_fails = report_fail_lines(pa_log), report_fail_lines(pt_log)
    reverify = s.artifact(run_pr["id"], "reverify") or {}
    claims: dict[str, Any] = {
        "pr": n, "head_sha": head, "version": [old_v, old_v + 1], "records_before": r0,
        "gate": gate and {k: gate.get(k) for k in ("route", "routes", "ok")},
        "problem_approvals": pa and {"id": pa["id"], "conclusion": pa.get("conclusion")},
        "problem_approvals_fail_lines": fails,
        "problem_approvals_lines": [l for l in log_lines(pa_log) if l.startswith("- ")][:40],
        "problem_tests": pt and {"id": pt["id"], "conclusion": pt.get("conclusion")},
        "problem_tests_fail_lines": t_fails,
        "problem_tests_lines": [l for l in log_lines(pt_log) if l.startswith("- ")][:40],
        "reverify_json": json.loads(reverify["reverify.json"]) if "reverify.json" in reverify else None,
        "verdict": _verdict_summary(jobs_pr)}
    s.doc["claims"] = claims
    expect(gate is not None and gate.get("routes") == ["problem"], f"the bump PR took routes {gate and gate.get('routes')}")
    expect(pa is not None and bool(fails) and all("approving review" in f for f in fails),
           f"problem-approvals has a red line other than the missing approval: {fails}")
    expect(pt is not None and pt.get("conclusion") == "success" and not t_fails,
           f"problem-tests {pt and pt.get('conclusion')}: {t_fails}")
    s.doc["notes"].append("Merged with verdict red: problem-approvals needs an approval from a roster reviewer with "
                          "role `scientific`, and the roster names none (human gate 8); GitHub does not let the "
                          "author approve their own PR. Every other problem-approvals line passed, and "
                          "problem-tests passed.")
    with Worktrees() as wt:
        old_specs = spec_ids_of(wt.at(s.main_sha, "base"))
    merge = s.api.put(f"/pulls/{n}/merge", {"merge_method": "squash", "sha": head,
                                            "commit_title": f"selftest: i3 version bump {old_v} -> {old_v + 1} (#{n})"})
    m = merge["sha"]
    s.pr_note(n, merged=True, merge_sha=m)
    say(f"  squash-merged PR #{n} as {m}")
    run, jobs = _wait_push_run(s, m, RECORD, "record")
    run_id = f"gh-{run['id']}-{run.get('run_attempt', 1)}"
    by = {j["name"]: j.get("conclusion") for j in jobs}
    claims.update({"merge_sha": m, "record_run_id": run_id, "record_jobs": by})
    s.pin(m)
    expect(all(by.get(k) == "success" for k in ("plan", "judge", "write")), f"the re-verification chain failed: {by}")
    fetch_refs()
    r1 = _git("rev-parse", "refs/remotes/origin/records").decode().strip()
    after = _record_files("refs/remotes/origin/records")
    claims["records_after"] = r1
    claims["old_files_kept"] = {p: after.get(p) == b for p, b in canary.items()}
    with Worktrees() as wt:
        mdir = wt.at(m, "merged")
        new_specs = spec_ids_of(mdir)
        selftest = sorted(p for p in new_specs if p.startswith("selftest/"))
        claims["spec_ids"] = {p: {"before": old_specs.get(p), "after": new_specs[p]} for p in selftest}
        claims["other_spec_ids_unchanged"] = all(old_specs.get(p) == v for p, v in new_specs.items()
                                                 if not p.startswith("selftest/"))
        new_files = sorted(set(after) - set(before))
        reverified = []
        for p in new_files:
            doc = json.loads(_main_file("refs/remotes/origin/records", p))
            reverified.append({"path": p, "kind": doc["run"]["kind"], "run_id": doc["run"]["run_id"],
                               "spec_id": doc["spec"]["spec_id"], "outcome": doc["result"]["outcome"],
                               "submission": (doc.get("submission") or {}).get("path")})
        claims["new_records"] = reverified
        # the manifest of the new spec: its main_sha rebuilds the same spec_id
        manifests = {}
        o = _oppcore()
        for pid in selftest:
            sp = new_specs[pid]
            raw = _main_file("refs/remotes/origin/records", o.manifest_path(sp))
            if raw is None:
                manifests[pid] = None
                continue
            man = json.loads(raw)
            rebuilt = spec_ids_of(wt.at(man["main_sha"], f"manifest-{sp[7:19]}"))[pid] if man.get("main_sha") else None
            manifests[pid] = {"main_sha": man.get("main_sha"), "manifest_spec_id": o.manifest_spec_id(man),
                              "rebuilt_spec_id": rebuilt}
        claims["manifests"] = manifests
        # pending, then re-verified: the index at (merge, records before) and (merge, records after)
        rec0, rec1 = wt.at(r0, "records-before"), wt.at(r1, "records-after")
        lb0 = build_index(mdir, rec0, wt.td / "index-before")
        lb1 = build_index(mdir, rec1, wt.td / "index-after")
        status = {}
        for pid in selftest:
            status[pid] = {"before_reverify": [(r.get("path"), r.get("status")) for r in results_of(lb0, pid)],
                           "after_reverify": [(r.get("path"), r.get("status")) for r in results_of(lb1, pid)]}
        claims["index_status"] = {k: v for k, v in status.items() if v["before_reverify"] or v["after_reverify"]}
        claims["index_commits"] = {"before": [lb0.get("main_sha"), lb0.get("records_sha")],
                                   "after": [lb1.get("main_sha"), lb1.get("records_sha")]}
        # a commit that changes only site/ changes no spec_id
        site_only = None
        for c in _git("log", "--format=%H", "refs/remotes/origin/main", "--", "site").decode().split():
            names = _git("show", "--name-only", "--format=", c).decode().split()
            parents = _git("rev-list", "--parents", "-n", "1", c).decode().split()[1:]
            if names and all(x.startswith("site/") for x in names) and len(parents) == 1:
                site_only = (c, parents[0], names)
                break
        if site_only:
            a_ids = spec_ids_of(wt.at(site_only[0], "site-commit"))
            b_ids = spec_ids_of(wt.at(site_only[1], "site-parent"))
            claims["site_only_commit"] = {"commit": site_only[0], "parent": site_only[1], "files": site_only[2],
                                          "instances": len(a_ids), "spec_ids_equal": a_ids == b_ids}
    expect(all(claims["old_files_kept"].values()), "an earlier record file changed or vanished")
    expect(all(v["before"] != v["after"] for v in claims["spec_ids"].values()), "a self-test spec_id did not change")
    expect(claims["other_spec_ids_unchanged"], "a spec_id outside the self-test family changed")
    expect(any(r["kind"] == "reverify" and r["outcome"] == "accepted" for r in reverified),
           "no accepted reverify evaluation was written")
    expect(all(v and v["rebuilt_spec_id"] == v["manifest_spec_id"] for pid, v in manifests.items()
               if any(r["spec_id"] == new_specs[pid] for r in reverified)), "a manifest does not rebuild its spec_id")
    expect(any(any(st == "pending-reverification" for _, st in v["before_reverify"])
               for v in claims["index_status"].values()), "no result was pending re-verification before the run")
    expect(all(all(st == "in-effect" for _, st in v["after_reverify"]) for v in claims["index_status"].values()),
           "a result is not in effect after the re-verification")
    expect(site_only is not None and claims["site_only_commit"]["spec_ids_equal"],
           "no site-only commit on main, or it changed a spec_id")


def _dispatch(s: Session, workflow_file: str, inputs: dict | None, role: str) -> dict:
    wf = f".github/workflows/{workflow_file}"
    before = {r["id"] for r in s.api.pages(f"/actions/workflows/{workflow_file}/runs", key="workflow_runs",
                                           params={"event": "workflow_dispatch"}, max_pages=2)}
    body: dict = {"ref": "main"}
    if inputs:
        body["inputs"] = inputs
    s.api.post(f"/actions/workflows/{workflow_file}/dispatches", body)
    t0 = time.monotonic()
    while True:
        runs = [r for r in s.api.pages(f"/actions/workflows/{workflow_file}/runs", key="workflow_runs",
                                       params={"event": "workflow_dispatch"}, max_pages=1)
                if r["id"] not in before and r.get("path") == wf and r.get("head_branch") == "main"]
        if runs:
            run = sorted(runs, key=lambda r: r["id"])[0]
            say(f"  dispatched {role}: {run['html_url']}")
            return run
        expect(time.monotonic() - t0 < RUN_CAP_S, f"the {workflow_file} dispatch never started a run")
        time.sleep(POLL_S)


def scenario_w7(s: Session) -> None:
    run = _dispatch(s, "lean-judge.yml", None, "lean-judge fixtures")
    run = s.wait_done(run["id"])
    jobs = s.jobs(run["id"])
    s.add_run(run, "dispatch-fixtures", jobs)
    j = job_by_name(jobs, "lean-judge")
    log = s.job_log(j["id"]) if j else ""
    res = pytest_outcomes(log)
    with Worktrees() as wt:
        ids = collected_ids(wt.at(run["head_sha"], "main"), test_file=W7_FILE)
    named = named_results(log, W7_FILE, ids, "verbose")
    s.doc["claims"] = {"run": run["id"], "head_sha": run["head_sha"], "job": j and {"id": j["id"], "conclusion": j["conclusion"]},
                       "test_file": W7_FILE, "collected_at_head": ids, "tests": named["lines"],
                       "missing": named["missing"], "other": named["other"], "unexpected": named["unexpected"],
                       "progress": res["progress"], "summary": res["summary"], "counts": res["counts"],
                       "token_permissions": token_permissions(log)}
    s.pin(run["head_sha"])
    expect(j is not None and j["conclusion"] == "success", "the Lean judge fixture job did not succeed")
    expect(bool(ids), f"could not collect {W7_FILE} at {run['head_sha']}")
    # -vv (E2E-04): one `<id> PASSED` line per test collected at the run's commit, by name
    expect(named["ok"] and res["counts"] == {"passed": len(ids or [])},
           f"the hosted W7 tests did not all pass by name: missing {named['missing']}, other {named['other']}, "
           f"unexpected {named['unexpected']}; {res['summary']}, {len(ids or [])} collected")


def scenario_w8(s: Session) -> None:
    fetch_refs()
    r0 = _records_head(s)
    expect(r0 is not None, "no `records` branch yet: run w5 first")
    before = _record_files("refs/remotes/origin/records")
    run = _dispatch(s, "audit.yml", {"partitions": "2"}, "audit")
    run = s.wait_done(run["id"])
    jobs = s.jobs(run["id"])
    s.add_run(run, "audit", jobs)
    by = {j["name"]: j.get("conclusion") for j in jobs}
    s.pin(run["head_sha"])
    fetch_refs()
    r1 = _git("rev-parse", "refs/remotes/origin/records").decode().strip()
    after = _record_files("refs/remotes/origin/records")
    changed = _git("diff", "--no-renames", "--name-status", r0, r1).decode().splitlines()
    added = [l.split("\t", 1)[1] for l in changed if l.startswith("A\t")]
    non_add = [l for l in changed if not l.startswith("A\t")]
    audits = []
    for p in added:
        if p.startswith("records/"):
            d = json.loads(_main_file(r1, p))
            audits.append({"path": p, "kind": d["run"]["kind"], "outcome": d["result"]["outcome"],
                           "run_id": d["run"]["run_id"], "submission": (d.get("submission") or {}).get("path")})
    claims: dict[str, Any] = {"run": run["id"], "jobs": by, "records_before": r0, "records_after": r1,
                              "added": added, "non_additive_changes": non_add, "audit_records": audits,
                              "earlier_files_kept": all(after.get(p) == b for p, b in before.items())}
    with Worktrees() as wt:
        mdir = wt.at(run["head_sha"], "main")
        lb = build_index(mdir, wt.at(r1, "records"), wt.td / "index")
        res = []
        for a in audits:
            for r in results_of(lb, "/".join(a["path"].split("/")[1:3])):
                if r.get("path") == a["submission"]:
                    dec = deciding_evaluation(r)
                    res.append({"path": r.get("path"), "status": r.get("status"), "in_effect": r.get("in_effect"),
                                "audit_flag": r.get("audit_flag"), "score": r.get("score"),
                                "deciding": dec and {k: dec.get(k) for k in ("kind", "run_id", "score")},
                                "evaluations": [(e.get("kind"), e.get("outcome"), e.get("run_id")) for e in r.get("evaluations", [])]})
        claims["index_after_audit"] = res
    s.doc["claims"] = claims
    # a second audit, cancelled while a partition re-judges (an audit that ends in error)
    # A re-judge job can finish between two polls; then the run is not an audit cancelled mid-judge, so it is
    # recorded under another role and the audit is dispatched again, at most W8_CANCEL_TRIES times.
    for attempt in range(W8_CANCEL_TRIES):
        run2 = _dispatch(s, "audit.yml", {"partitions": "2"}, "audit-cancelled")
        done2, jobs2, how = _wait_judge_and_cancel(s, run2, ("rejudge (0)", "rejudge (1)"))
        if how is not None or attempt == W8_CANCEL_TRIES - 1:
            s.add_run(done2, "audit-cancelled", jobs2)
            break
        s.add_run(done2, "audit-cancel-missed", jobs2)
        s.doc["notes"].append(f"Audit run {done2['id']}: its re-judge jobs finished before the cancel landed "
                              f"({sorted((j['name'], j.get('conclusion')) for j in jobs2)}); dispatched again.")
    fetch_refs()
    r2 = _git("rev-parse", "refs/remotes/origin/records").decode().strip()
    changed2 = _git("diff", "--no-renames", "--name-status", r1, r2).decode().splitlines()
    claims["cancelled_audit"] = {"run": done2["id"], "how": how, "jobs": {j["name"]: j.get("conclusion") for j in jobs2},
                                 "records_after": r2, "changes": changed2,
                                 "report_lines": [l for l in log_lines(s.job_log(job_by_name(jobs2, "report")["id"]))
                                                  if l.startswith("- ")][:20] if job_by_name(jobs2, "report")
                                 and job_by_name(jobs2, "report").get("conclusion") not in (None, "skipped") else []}
    with Worktrees() as wt:
        lb2 = build_index(wt.at(run["head_sha"], "main"), wt.at(r2, "records"), wt.td / "index2")
        claims["index_after_cancelled_audit"] = [
            {"path": r.get("path"), "status": r.get("status"), "audit_flag": r.get("audit_flag")}
            for a in audits for r in results_of(lb2, "/".join(a["path"].split("/")[1:3])) if r.get("path") == a["submission"]]
    expect(by.get("plan") == "success" and by.get("report") == "success", f"the audit did not succeed: {by}")
    expect(not non_add and claims["earlier_files_kept"], "the audit modified or deleted a record")
    expect(bool(audits) and all(a["kind"] == "audit" for a in audits), "the audit added no audit evaluation")
    expect(bool(res) and all(r["status"] == "in-effect" and r["deciding"] and r["deciding"]["score"] == r["score"]
                             and any(k == "audit" for k, _, _ in r["evaluations"]) for r in res),
           "an audited result is not in effect on its record evaluation, or shows no audit evaluation")
    expect(all(r["status"] == "in-effect" for r in claims["index_after_cancelled_audit"]),
           "a result left effect after the cancelled audit")
    expect(not [l for l in changed2 if not l.startswith("A\t")], "the cancelled audit changed a record")


def scenario_w9(s: Session) -> None:
    """The fork flow with an account outside the repository (OPP_E2E_OUTSIDE_TOKEN). The token is
    handed to `gh` through the environment of its subprocesses only."""
    tok = os.environ.get("OPP_E2E_OUTSIDE_TOKEN")
    expect(bool(tok), "OPP_E2E_OUTSIDE_TOKEN is not set (W9 stays HUMAN; see the W9 check for the steps)")

    def outsider_sh(cmd, input_bytes=None, **_):
        env = dict(os.environ, GH_TOKEN=tok)
        env.pop("GITHUB_TOKEN", None)
        return subprocess.run(cmd, capture_output=True, input=input_bytes, env=env, timeout=300)

    out = Api(s.api.repo, outsider_sh)
    who = out.login()
    expect(who != s.login, "the outside token belongs to the maintainer")
    fork = json.loads(out.call("POST", f"repos/{s.api.repo}/forks", {"default_branch_only": True}))
    fork_api = Api(fork["full_name"], outsider_sh)
    t0 = time.monotonic()
    while fork_api.get_or_none("") is None:
        expect(time.monotonic() - t0 < RUN_CAP_S, "the fork never appeared")
        time.sleep(POLL_S)
    path, data = numeric_solution(who, "n-0006", POINTS["n-0006"], notes=f"e2e w9 {s.stamp}",
                                  method="Pipeline self-test file from an outside account (W9).")
    pc = fork_api.get(f"/git/commits/{s.main_sha}")
    blob = fork_api.post("/git/blobs", {"content": base64.b64encode(data).decode(), "encoding": "base64"})
    tree = fork_api.post("/git/trees", {"base_tree": pc["tree"]["sha"],
                                        "tree": [{"path": path, "mode": "100644", "type": "blob", "sha": blob["sha"]}]})
    head = fork_api.post("/git/commits", {"message": "selftest: w9 outside solution", "tree": tree["sha"],
                                          "parents": [s.main_sha]})["sha"]
    branch = f"selftest-w9-{s.stamp.lower()}"
    fork_api.post("/git/refs", {"ref": f"refs/heads/{branch}", "sha": head})
    title = f"selftest: w9 {s.stamp}"
    pr = json.loads(out.call("POST", f"repos/{s.api.repo}/pulls",
                             {"title": title, "head": f"{who}:{branch}", "base": "main",
                              "body": "Outside-account self-test (W9)."}))
    n = pr["number"]
    s.opened_prs.append(n)
    s.doc["prs"].append({"number": n, "url": pr["html_url"], "title": title, "branch": f"{who}:{branch}",
                         "base_sha": pr["base"]["sha"], "what": "W9 fork PR"})
    run = s.wait_new_run(head, CHECK_PR, "pull_request", set(), "fork-opened")
    approval = run.get("conclusion") == "action_required" or run.get("status") == "action_required"
    if approval:
        s.api.post(f"/actions/runs/{run['id']}/approve", {})
    run = s.wait_done(run["id"])
    jobs = s.jobs(run["id"])
    s.add_run(run, "fork-opened", jobs)
    expect(_verdict(jobs)["conclusion"] == "success", "verdict did not succeed on the fork PR")
    s.api.post(f"/pulls/{n}/reviews", {"event": "APPROVE", "commit_id": head, "body": "W9 maintainer review"})
    merge = s.api.put(f"/pulls/{n}/merge", {"merge_method": "squash", "sha": head, "commit_title": f"{title} (#{n})"})
    m = merge["sha"]
    rrun, rjobs = _wait_push_run(s, m, RECORD, "record")
    s.pin(m)
    by = {j["name"]: j.get("conclusion") for j in rjobs}
    s.doc["claims"] = {"outsider": who, "fork": fork["full_name"], "pr": n, "head_sha": head,
                       "first_run_needed_approval": approval, "merge_sha": m, "record_jobs": by,
                       "verdict": _verdict_summary(jobs)}
    expect(approval, "the first run of an outside contributor did not wait for approval")
    expect(all(by.get(k) == "success" for k in ("plan", "judge", "write")), f"the record chain failed: {by}")
    if not s.keep:
        try:
            out.call("DELETE", f"repos/{fork['full_name']}")
        except ApiError:
            s.doc["notes"].append("the fork could not be deleted with the outside token (needs delete_repo)")


SCENARIOS: dict[str, Callable[[Session], None]] = {
    "w1": scenario_w1, "w2": scenario_w2, "lean": scenario_lean, "w3": scenario_w3, "w4": scenario_w4,
    "w5": scenario_w5, "i3": scenario_i3, "w7": scenario_w7, "w8": scenario_w8, "w9": scenario_w9,
}


# ---------------------------------------------------------------------------
# Helpers for the acceptance checks (local, no GitHub writes)
# ---------------------------------------------------------------------------

def _oppcore():
    sys.path.insert(0, str(REPO / "tools"))
    import oppcore  # noqa: E402
    return oppcore


def cmd_fingerprint(a) -> int:
    print(fingerprint_at(a.sha) if a.sha else fingerprint_worktree())
    return 0


def cmd_spec_ids(a) -> int:
    o = _oppcore()
    main = Path(a.main)
    out = {}
    for fam in o.list_families(main):
        for inst in o.instances(main, fam):
            out[inst.problem_id] = o.spec_id(main, inst.problem_id)
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


def cmd_validate_record(a) -> int:
    o = _oppcore()
    doc = o.load_untrusted_json(Path(a.file).read_bytes(), 1_000_000)
    errs = o.validate(doc, "record")
    if doc.get("result", {}).get("score") is not None:
        o.Enclosure.of(doc["result"]["score"])
    for e in errs:
        print(f"INVALID {e}")
    print("record validates against contracts/schemas/record.schema.json" if not errs else f"{len(errs)} error(s)")
    return 0 if not errs else 1


def cmd_manifest_spec_id(a) -> int:
    o = _oppcore()
    doc = o.load_untrusted_json(Path(a.file).read_bytes(), 1_000_000)
    print(o.manifest_spec_id(doc))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="e2e.py", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in SCENARIOS:
        p = sub.add_parser(name)
        p.add_argument("--keep", action="store_true", help="leave the PRs and branches open")
        if name == "w5":
            p.add_argument("--suboptimal", action="store_true",
                           help="submit a valid non-optimal configuration (the first canary)")
    p = sub.add_parser("fingerprint")
    p.add_argument("--sha")
    p = sub.add_parser("spec-ids")
    p.add_argument("--main", required=True)
    p = sub.add_parser("validate-record")
    p.add_argument("file")
    p = sub.add_parser("manifest-spec-id")
    p.add_argument("file")
    a = ap.parse_args(argv)
    helpers = {"fingerprint": cmd_fingerprint, "spec-ids": cmd_spec_ids, "validate-record": cmd_validate_record,
               "manifest-spec-id": cmd_manifest_spec_id}
    if a.cmd in helpers:
        return helpers[a.cmd](a)
    s = Session(a.cmd, a.keep)
    s.args = a
    status = 0
    try:
        SCENARIOS[a.cmd](s)
        s.doc["result"] = "pass"
    except ScenarioFailed as exc:
        s.doc["result"] = "fail"
        s.doc["failure"] = str(exc)
        say(f"SCENARIO FAILED: {exc}")
        status = 1
    except (ApiError, TimeoutError, RuntimeError) as exc:
        s.doc["result"] = "error"
        s.doc["failure"] = f"{type(exc).__name__}: {exc}"
        say(f"SCENARIO ERROR: {type(exc).__name__}: {exc}")
        status = 2
    finally:
        try:
            s.cleanup()
        finally:
            s.write()
    return status


if __name__ == "__main__":
    sys.exit(main())
