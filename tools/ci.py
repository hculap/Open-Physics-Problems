# /// script
# requires-python = ">=3.12"
# dependencies = ["pyyaml==6.0.2", "jsonschema==4.23.0", "referencing==0.35.1"]
# [tool.uv]
# exclude-newer = "2026-11-01T00:00:00Z"
# ///
"""Trusted CI entry point for the four production workflows (docs/build/PLAN.md 2.5, 2.7).

    uv run tools/ci.py <subcommand> [options]

Subcommands (each one is a step in .github/workflows/*.yml):

    gate               check-pr: classify the PR from its changed paths and run the route's cheap checks
    judge              check-pr / record / audit: judge downloaded targets with the main-branch numeric runner
    verdict            check-pr: the one required check, bound to the PR head SHA
    problem-checks     check-pr: problem route (spec validation, version bump, family tests, re-verify list, approval)
    formal-env-checks  check-pr: formal-env route (validate the PR head's environment files as data, the
                       re-verification list, the `lean` approval; --install-env stages them for the build)
    catalog-checks     check-pr: catalog route
    decision-checks    check-pr: decision route (append-only, path binding, referenced submission and record, approvals)
    platform-checks    check-pr: platform route (lint, W6 scan, unit tests, site build)
    plan-record        record: the target set (RULES 4) as a `targets` artifact
    plan-reference     record: the reference chain's plan (download reference_config.source, check its sha256)
    write-records      record: validate judge output as data, write manifests and records on `records`
    first-seen         record: print RULES 5.6 first_seen for one merged solution path (diagnostic)
    pending-snapshot   build-deploy: pending.json from the API
    resolve-pins       build-deploy: the main and records commit ids to build from
    stage-site         build-deploy: publish pending.json next to leaderboard.json and check its hash
    audit-plan         audit: every in-effect result, assigned to partitions
    audit-report       audit: write `audit` evaluations and open issues from validated data

Trust model. This file runs from a trusted checkout of `main` (the PR's base commit in check-pr).
Every value that a contributor controls (solution bytes, paths, PR fields, API response text,
judge reports) is read from files, git objects or the API, validated before use, and never placed
in a shell line: subprocesses get argument lists. Workflow steps pass only GitHub-set values (SHAs,
run ids) through `env:`. Free text from a judge report or the API never reaches an issue or a job
summary as Markdown; only validated ids, enums and codes do. The one exception is the judge
summary (R-C-79): it shows a report's reason as inert text inside a code span (printable characters
only, no backticks, one line, at most 200 characters), the report's summary numbers after a type
check, and a picture drawn by this file from solution bytes that passed the judge's input checks.
"""
from __future__ import annotations

import argparse
import base64
import contextlib
import datetime as _dt
import hashlib
import importlib.util
import io
import json
import math
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import tomllib
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import Path
from typing import Any, Callable, Iterable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import oppcore as o  # noqa: E402
import publication  # noqa: E402  (tools/publication.py: the D-040 publication guard, SR3-04)

REPO = Path(__file__).resolve().parent.parent
CHECK_PR_PATH = ".github/workflows/check-pr.yml"
CATALOG_CHECKER = REPO / "tools" / "dev" / "catalog_check.py"
JUDGE_LABEL = "judge"
MAX_ATTEMPTS = 3                     # RULES 4: record failed results are retried at most 3 times
MAX_API_BYTES = 50 * 1024 * 1024
MAX_EVENT_BYTES = 25 * 1024 * 1024
MAX_REPORT_BYTES = 1024 * 1024
MAX_REFERENCE_BYTES = 50 * 1024 * 1024
MAX_TARGETS = 5000
PATH_COMMIT_CAP = 10                 # SEC-03: commits read per path when ordering another author's PR
# SR3-01: the API budget of one gate run and of one record's origin (GITHUB_TOKEN: 1,000 calls per hour per
# repository, shared with the hourly pending snapshot's SNAPSHOT_CALLS). A solution PR adds one file and
# may have at most PR_COMMIT_CAP commits (read in one call; the gate refuses more), and the duplicate
# check reads at most OPEN_PR_SCAN other open PRs. GATE_CALLS is pinned by a test of the legitimate
# worst case (a PR at the commit cap with GATE_REVIEW_PAGES * 100 - 1 reviews, OPEN_PR_SCAN other open
# PRs, three copies with the longest path history SEC-03 reads: 158 calls, 5 of them the review count of
# SR7-01); five such runs and one snapshot stay under 1,000 an hour. A typical
# gate makes fewer than ten. ORIGIN_CALLS is three times a merged PR's origin at the commit cap (45).
PR_COMMIT_CAP = 20
OPEN_PR_SCAN = 40
GATE_CALLS = 160
ORIGIN_CALLS = 150
# SR2-02: API calls one pending snapshot may make (GITHUB_TOKEN: 1,000 per hour per repository), and
# calls per open PR: its file listing, the blob, the path's commits, then /contents and /actions/runs
# for the head and each of those commits.
SNAPSHOT_CALLS = 150
PR_SNAPSHOT_CALLS = 2 * PATH_COMMIT_CAP + 5
# SR4-01: GitHub serves at most 1,000 runs of an Actions run listing filtered by `event` or `head_sha`
# (10 pages of 100; page 11 comes back empty with total_count 0, observed on python/cpython on
# 2026-11-30). Reaching it is a read limit.
RUN_LISTING_CAP = 1000
# SR4-06: record blobs the gate reads per (path, hash) of a copy on main, in run order, before it stops at
# a read limit. The first valid one answers and only the trusted writer writes records, so one read is
# the rule; the rest is room for a damaged file. GitHub's contents API lists at most 1,000 entries of a
# folder ("This API has an upper limit of 1,000 files for a directory", REST docs, Get repository content).
RECORD_READS = 5
CONTENTS_LISTING_CAP = 1000
# SR5-02: the verdict's lookup of an earlier lean-judge run examines the newest LEAN_LOOKUP_RUNS check-pr
# runs on the head (this run and other PRs' runs set aside) in at most LEAN_LOOKUP_CALLS calls: the run
# listing (at most 10 pages, RUN_LISTING_CAP) and five calls a run (its jobs, its artifacts, two
# artifact downloads, one compare). Not finding the report within them fails the verdict.
LEAN_LOOKUP_RUNS = 5
LEAN_LOOKUP_CALLS = 40
# SR5 sweep: anyone can review a public PR, so the route checks read at most REVIEW_PAGES pages of a PR's
# reviews (100 a page), once a job and within as many calls; a longer listing is a read limit.
REVIEW_PAGES = 10
# SR7-01: the writer reads a merged solution PR's reviews up to its merge, at most REVIEW_PAGES pages
# (merge_approvals), and anyone can review a public PR. The gate of a solution PR refuses once the PR's
# review listing reaches GATE_REVIEW_PAGES full pages, strictly fewer. Every review starts a check-pr run
# whose gate counts the listing again, so to reach the writer's limit by the merge, more than
# (REVIEW_PAGES - GATE_REVIEW_PAGES) * 100 reviews would have to come after the last green run, each one
# starting a run that turns the head red. The reviews the gate cannot see, drafts created before the merge
# and submitted after it (a pending draft starts no run), never count toward that limit: any review
# submitted after the merge ends the writer's read at the end of its page (SR8-01).
GATE_REVIEW_PAGES = 5
# SR5-03: the writer lists its own open issues (opened by BOT_NAME) once a run, at most ISSUE_PAGES pages.
ISSUE_PAGES = 10
BOT_NAME = "github-actions[bot]"
BOT_EMAIL = "41898282+github-actions[bot]@users.noreply.github.com"

SHA40 = re.compile(r"[0-9a-f]{40}")
SHA256_ID = re.compile(r"sha256:[0-9a-f]{64}")
UTC = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
LOGIN = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}")
BOT_LOGIN = re.compile(r"[A-Za-z0-9-]{1,39}\[bot\]")     # SEC-10: an app account; never credited, never a reviewer
# SEC-11: the one host family an artifact download may redirect to (GitHub's artifact blob storage, read
# from a real 302 on 2026-11-30); the token is never sent there and a second redirect is never followed.
ARTIFACT_HOST = re.compile(r"productionresultssa[0-9]{1,3}\.blob\.core\.windows\.net")
RUN_ID = re.compile(r"gh-[0-9]{1,20}-[0-9]{1,6}")
CODE = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")
JUDGE_KINDS = ("pr-check", "record", "reverify", "audit", "reference")
TRACK_RUNNER = {"numeric": o.RUNNER_NUMERIC, "formal": o.RUNNER_LEAN}

# PLAN 2.5: the requirements `verdict` checks, per route.
REQUIREMENTS = {
    "solution-numeric": ("gate", "numeric-judge"),
    "solution-formal": ("gate", "lean-judge"),
    "problem": ("gate", "problem-approvals", "problem-tests"),      # SEC-01: token job, then PR-code job
    "formal-env": ("gate", "formal-env-approvals", "formal-env-checks"),   # E2E-03: token job, then build job
    "catalog": ("gate", "catalog"),
    "decision": ("gate", "decision"),
    "platform": ("gate", "platform-checks"),
}
# SEC-01: what the gate job exports (check-pr.yml `gate.outputs`). verdict authorizes on these values
# only; the `gate` artifact must equal them field by field.
GATE_OUTPUTS = ("route", "routes", "judge", "ok", "head_sha", "main_sha", "problem_id", "path", "sha256")
# SR4-05: gate_outputs writes these non-empty on every route, so GitHub never leaves them out; and the
# file identity on a solution route whose gate passed. Only these may be absent: problem_id, path and
# sha256 on any other route, or on a solution route whose gate failed before it read the file.
GATE_OUTPUTS_REQUIRED = ("route", "routes", "judge", "ok", "head_sha", "main_sha")
GATE_OUTPUTS_SOLUTION = ("problem_id", "path", "sha256")
GATE_BOUND = ("route", "routes", "judge", "ok", "head_sha", "base_sha", "problem_id", "path", "sha256")
SPLIT_PLATFORM = ("This PR mixes a decision or formal/ change with a platform change. Split it: one PR for the "
                  "decision or formal/ change, one for everything else.")
JUDGE_JOB = {"solution-numeric": ("numeric-judge", o.RUNNER_NUMERIC),
             "solution-formal": ("lean-judge", o.RUNNER_LEAN)}

# Lean cheap gate (PLAN 2.3, PRD "Keeping the Lean judge from eating that capacity", lean spike item 8).
# Conservative: a token counts wherever it appears after the header, comments and strings included,
# because a false rejection costs a resubmission and a false pass costs a sandboxed Lean run.
LEAN_BANNED = ("sorry", "axiom", "native_decide", "unsafe", "implemented_by", "extern", "#eval", "run_cmd",
               "run_elab", "run_meta", "elab", "macro", "syntax", "initialize", "builtin_initialize", "IO")
_LEAN_TOKEN = re.compile(r"(?<![A-Za-z0-9_'])(" + "|".join(re.escape(t) for t in sorted(LEAN_BANNED, key=len, reverse=True))
                         + r")(?![A-Za-z0-9'])")

FAMILY_ROOT_FILES = {"problem.yaml", "statement.md", "verifier.py", "Challenge.lean", "schema.json", "README.md"}
FAMILY_ROOT_DIRS = {"baselines", "tests", "starter", "solutions"}
PROBLEM_ROLES = {"numeric": ("scientific",), "formal": ("scientific", "lean")}   # RULES 6, problem route


class CIError(RuntimeError):
    """A failure the step reports and exits non-zero on. The message is ours and safe to print."""


class APIError(CIError):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


class ReadLimit(APIError):
    """SR3-01: a read stopped by one of our own limits (`call_budget`, the pages `paginate` reads, the
    commits a PR may have), or by one of GitHub's (SR4-01, SR4-06: the 1,000 runs of a filtered run
    listing, the 1,000 entries of a contents listing, a listing shorter than its total_count). What was
    not read could have changed the answer, so this is never read as "unknown": the gate refuses, the
    write job fails, and nobody is credited."""


class TooManyCommits(ReadLimit):
    pass


class BudgetSpent(ReadLimit):
    """A call refused by `call_budget` (SR6-01: the writer names this stop apart from a listing's own limit)."""


# ---------------------------------------------------------------------------
# Validation of hostile values
# ---------------------------------------------------------------------------

def _no_dup(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise CIError("duplicate key in JSON")
        out[k] = v
    return out


def _no_constant(name):
    raise CIError(f"non-finite JSON value {name}")


def load_api_json(data: bytes, limit: int = MAX_API_BYTES) -> Any:
    """GitHub API and event JSON. It carries contributor text (PR bodies, commit messages) that
    `oppcore.load_untrusted_json` would refuse over one control character, which would let any open
    PR break every gate. So: size cap, strict UTF-8, no duplicate keys, no NaN, bounded depth; and
    only the fields we read are validated, each with its own pattern."""
    if len(data) > limit:
        raise CIError(f"API response is {len(data)} bytes; the limit is {limit}")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise CIError("API response is not UTF-8") from None
    try:
        o._depth_ok(text, 64)
        return json.loads(text, object_pairs_hook=_no_dup, parse_constant=_no_constant)
    except o.ContractError as exc:
        raise CIError(f"API response rejected: {exc}") from None
    except (json.JSONDecodeError, RecursionError):
        raise CIError("API response is not valid JSON") from None


def v_sha40(x: Any, what: str = "commit id") -> str:
    if not isinstance(x, str) or not SHA40.fullmatch(x):
        raise CIError(f"{what} is not a 40-hex commit id")
    return x


def v_login(x: Any, what: str = "login") -> str:
    if not isinstance(x, str) or not LOGIN.fullmatch(x):
        raise CIError(f"{what} is not a GitHub login")
    return x


def v_actor(x: Any, what: str = "actor") -> str:
    """A login or a bot account (SEC-10): bots trigger runs, open and merge PRs. `is_bot` keeps them out
    of credit, review and the roster."""
    if isinstance(x, str) and (LOGIN.fullmatch(x) or BOT_LOGIN.fullmatch(x)):
        return x
    raise CIError(f"{what} is not a GitHub login")


def is_bot(login: Any) -> bool:
    return isinstance(login, str) and BOT_LOGIN.fullmatch(login) is not None


def v_utc(x: Any, what: str = "timestamp") -> str:
    if not isinstance(x, str) or not UTC.fullmatch(x):
        raise CIError(f"{what} is not a UTC timestamp")
    return x


def v_int(x: Any, what: str = "number", lo: int = 1) -> int:
    if type(x) is not int or x < lo:
        raise CIError(f"{what} is not an integer >= {lo}")
    return x


def safe_code(x: Any) -> str:
    return x if isinstance(x, str) and CODE.fullmatch(x) else "other"


def md(text: str) -> str:
    """Escape for a Markdown table cell or line (our own text plus validated ids only)."""
    return re.sub(r"([\\`*_{}\[\]<>()#+!|])", r"\\\1", str(text))


def now_utc() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _hygienic(path: str, policy: dict) -> bool:
    return isinstance(path, str) and o._hygienic(path, policy)


# ---------------------------------------------------------------------------
# GitHub API client (injected; tests use a subclass that serves fixture JSON)
# ---------------------------------------------------------------------------

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D401
        return None


REDIRECTS = (301, 302, 303, 307, 308)


def artifact_location_ok(location: Any) -> bool:
    """SEC-11: an artifact download may follow one redirect, only to GitHub's artifact storage over https,
    with no credentials or port in the URL."""
    if not isinstance(location, str):
        return False
    try:
        u = urllib.parse.urlsplit(location)
        port = u.port
    except ValueError:
        return False
    return (u.scheme == "https" and port is None and u.username is None and u.password is None
            and isinstance(u.hostname, str) and u.netloc == u.hostname
            and ARTIFACT_HOST.fullmatch(u.hostname) is not None)


class GitHub:
    def __init__(self, repo: str, token: str | None = None, base: str = "https://api.github.com",
                 timeout: int = 30):
        if not REPO_NAME.fullmatch(repo or ""):
            raise CIError("GITHUB_REPOSITORY is not owner/name")
        self.repo = repo
        self.token = token
        self.base = base.rstrip("/")
        self.timeout = timeout
        self.calls = 0
        self.limit: int | None = None       # SR2-02: set only by call_budget

    @classmethod
    def from_env(cls, env) -> "GitHub":
        return cls(env.get("GITHUB_REPOSITORY", ""), env.get("GH_TOKEN") or env.get("GITHUB_TOKEN"),
                   env.get("GITHUB_API_URL", "https://api.github.com"))

    def url(self, path: str) -> str:
        """A repository path (`""` is the repository itself, as tools/dev/lockdown.py reads and patches it),
        or an absolute URL under the API base (an artifact's archive_download_url). Anything else is
        refused, so the token only ever goes to the API (SEC-11)."""
        if path == "" or path.startswith("/"):
            return f"{self.base}/repos/{self.repo}{path}"
        if path.startswith(self.base + "/"):
            return path
        raise CIError("an absolute URL outside the API base is refused")

    def _request(self, method: str, path: str, params: dict | None, body: Any) -> tuple[int, Any]:
        url = self.url(path)
        if params:
            url += ("&" if "?" in url else "?") + urllib.parse.urlencode(sorted(params.items()))
        # A write without a body still sends `Content-Length: 0` (GitHub answers some bodiless PUTs,
        # such as private-vulnerability-reporting, with 411 otherwise).
        data = json.dumps(body).encode() if body is not None else (b"" if method in ("PUT", "POST", "PATCH") else None)
        headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
                   "User-Agent": "opp-ci"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        if data is not None:
            headers["Content-Type"] = "application/json"
        opener = urllib.request.build_opener(_NoRedirect)     # SEC-11: a redirect would carry the token
        for attempt in range(3):
            req = urllib.request.Request(url, data=data, method=method, headers=headers)
            try:
                with opener.open(req, timeout=self.timeout) as r:
                    raw = r.read(MAX_API_BYTES + 1)
                    return r.status, (load_api_json(raw) if raw else None)
            except urllib.error.HTTPError as exc:
                if exc.code in REDIRECTS:
                    raise APIError(f"{method} {path}: HTTP {exc.code} redirect refused", exc.code) from None
                raw = exc.read(MAX_API_BYTES + 1) if exc.fp else b""
                if exc.code in (502, 503, 504) and attempt < 2:
                    self._spend(f"{method} {path} (retry)")      # SR3-07: every attempt is a call
                    time.sleep(2 * (attempt + 1))
                    continue
                try:
                    payload = load_api_json(raw) if raw else None
                except CIError:
                    payload = None
                return exc.code, payload
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                if attempt < 2:
                    self._spend(f"{method} {path} (retry)")
                    time.sleep(2 * (attempt + 1))
                    continue
                raise APIError(f"{method} {path}: network error ({type(exc).__name__})") from None
        raise APIError(f"{method} {path}: no response")

    def _spend(self, what: str) -> None:
        """Count one API call; past `limit` (call_budget) the call is refused before it is sent."""
        if self.limit is not None and self.calls >= self.limit:
            raise BudgetSpent(f"{what}: the API call budget is spent")
        self.calls += 1

    def request(self, method: str, path: str, params: dict | None = None, body: Any = None) -> Any:
        self._spend(f"{method} {path}")
        status, payload = self._request(method, path, params, body)
        if status == 404:
            raise APIError(f"{method} {path}: HTTP 404", 404)
        if not 200 <= status < 300:
            msg = payload.get("message") if isinstance(payload, dict) else None
            detail = f" ({msg[:120]})" if isinstance(msg, str) else ""
            raise APIError(f"{method} {path}: HTTP {status}{detail}", status)
        return payload

    def get(self, path: str, params: dict | None = None) -> Any:
        return self.request("GET", path, params)

    def get_or_none(self, path: str, params: dict | None = None) -> Any:
        try:
            return self.get(path, params)
        except APIError as exc:
            if exc.status == 404:
                return None
            raise

    def post(self, path: str, body: Any) -> Any:
        return self.request("POST", path, None, body)

    def paginate(self, path: str, params: dict | None = None, key: str | None = None, max_pages: int = 50,
                 cap: int | None = None) -> list:
        """Every page of a listing, 100 a page. A listing that is not read in full raises ReadLimit:
        more than `max_pages` pages, fewer entries than the largest total_count any page reported
        (SR4-01: past its cap GitHub answers an empty page with total_count 0, so the last page's
        count proves nothing), or, with `cap`, as many entries as GitHub serves for that listing at
        most (SR4-01: `cap` entries are either the whole listing or its newest part, and nothing tells
        them apart)."""
        if cap is not None:
            max_pages = min(max_pages, -(-cap // 100))
        out: list = []
        total = None
        for page in range(1, max_pages + 1):
            p = dict(params or {})
            p.update({"per_page": 100, "page": page})
            data = self.get(path, p)
            if key is not None:
                if not isinstance(data, dict) or not isinstance(data.get(key), list):
                    raise APIError(f"GET {path}: no `{key}` list in the response")
                if isinstance(data.get("total_count"), int):
                    total = data["total_count"] if total is None else max(total, data["total_count"])
                items = data[key]
            else:
                if not isinstance(data, list):
                    raise APIError(f"GET {path}: expected a list")
                items = data
            out.extend(items)
            if cap is not None and len(out) >= cap:
                raise ReadLimit(f"GET {path}: the listing reached {len(out)} entries, the most GitHub serves for it "
                                f"({cap}), so its oldest entries may be missing")
            if len(items) < 100:
                break
        else:
            raise ReadLimit(f"GET {path}: more than {max_pages} pages; the listing would be truncated")
        if total is not None and len(out) < total:
            raise ReadLimit(f"GET {path}: the listing stopped short ({len(out)} of {total})")
        return out

    def download(self, url: str, limit: int = 20 * 1024 * 1024) -> bytes:
        """Artifact archives: the API answers with one redirect to signed storage. It is followed only to
        GitHub's artifact storage (`artifact_location_ok`), without the token, and a second redirect is
        never followed (SEC-11)."""
        self._spend("artifact download")
        headers = {"Accept": "application/vnd.github+json", "User-Agent": "opp-ci"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        opener = urllib.request.build_opener(_NoRedirect)
        try:
            with opener.open(urllib.request.Request(self.url(url), headers=headers), timeout=self.timeout) as r:
                return _read_capped(r, limit)
        except urllib.error.HTTPError as exc:
            if exc.code not in REDIRECTS:
                raise APIError(f"download: HTTP {exc.code}", exc.code) from None
            location = exc.headers.get("Location", "")
        except (urllib.error.URLError, OSError) as exc:
            raise APIError(f"download: {type(exc).__name__}") from None
        if not artifact_location_ok(location):
            raise APIError("download: the redirect does not lead to GitHub's artifact storage")
        try:
            with opener.open(urllib.request.Request(location, headers={"User-Agent": "opp-ci"}),
                             timeout=self.timeout) as r:
                return _read_capped(r, limit)
        except urllib.error.HTTPError as exc:
            raise APIError(f"download: HTTP {exc.code} from the artifact storage", exc.code) from None
        except (urllib.error.URLError, OSError) as exc:
            raise APIError(f"download: {type(exc).__name__}") from None


def _read_capped(resp, limit: int) -> bytes:
    data = resp.read(limit + 1)
    if len(data) > limit:
        raise APIError(f"download larger than {limit} bytes")
    return data


# ---------------------------------------------------------------------------
# Event context (GitHub-set files and variables only)
# ---------------------------------------------------------------------------

@dataclass
class Event:
    name: str
    repo: str
    head_sha: str
    run_id: str
    run_url: str
    action: str | None = None
    pr: int | None = None
    base_sha: str | None = None
    label: str | None = None
    actor: str | None = None
    default_branch: str = "main"
    ref: str = ""


def load_event(env) -> Event:
    name = env.get("GITHUB_EVENT_NAME", "")
    if not re.fullmatch(r"[a-z_]{1,40}", name):
        raise CIError("GITHUB_EVENT_NAME is missing")
    repo = env.get("GITHUB_REPOSITORY", "")
    rid, att = env.get("GITHUB_RUN_ID", ""), env.get("GITHUB_RUN_ATTEMPT", "1")
    if not (rid.isdigit() and att.isdigit()):
        raise CIError("GITHUB_RUN_ID / GITHUB_RUN_ATTEMPT are missing")
    run_id = f"gh-{int(rid)}-{int(att)}"
    server = env.get("GITHUB_SERVER_URL", "https://github.com")
    run_url = f"{server}/{repo}/actions/runs/{int(rid)}/attempts/{int(att)}"
    data: dict = {}
    p = env.get("GITHUB_EVENT_PATH")
    if p and Path(p).is_file():
        raw = Path(p).read_bytes()
        data = load_api_json(raw, MAX_EVENT_BYTES) or {}
        if not isinstance(data, dict):
            raise CIError("event payload is not an object")
    actor = env.get("GITHUB_TRIGGERING_ACTOR") or env.get("GITHUB_ACTOR")
    ev = Event(name=name, repo=repo, head_sha=v_sha40(env.get("GITHUB_SHA", ""), "GITHUB_SHA"), run_id=run_id,
               run_url=run_url, action=data.get("action") if isinstance(data.get("action"), str) else None,
               actor=v_actor(actor, "actor") if actor else None, ref=env.get("GITHUB_REF", ""))
    repo_obj = data.get("repository")
    if isinstance(repo_obj, dict) and isinstance(repo_obj.get("default_branch"), str) \
            and re.fullmatch(r"[A-Za-z0-9._/-]{1,100}", repo_obj["default_branch"]):
        ev.default_branch = repo_obj["default_branch"]
    pr = data.get("pull_request")
    if name in ("pull_request", "pull_request_review"):
        if not isinstance(pr, dict):
            raise CIError("pull_request event without a pull_request object")
        ev.pr = v_int(pr.get("number"), "pull request number")
        ev.head_sha = v_sha40((pr.get("head") or {}).get("sha"), "head sha")
        ev.base_sha = v_sha40((pr.get("base") or {}).get("sha"), "base sha")
        label = data.get("label")
        if isinstance(label, dict) and isinstance(label.get("name"), str):
            ev.label = label["name"][:100]
    return ev


def is_judge_label(ev: Event) -> bool:
    return ev.name == "pull_request" and ev.action == "labeled" and ev.label == JUDGE_LABEL


# ---------------------------------------------------------------------------
# Outputs and summaries
# ---------------------------------------------------------------------------

def set_output(env, key: str, value: str) -> None:
    if "\n" in value or "\r" in value:
        raise CIError("output values are single-line")
    p = env.get("GITHUB_OUTPUT")
    if p:
        with open(p, "a", encoding="utf-8") as fh:
            fh.write(f"{key}={value}\n")


def summary(env, lines: Iterable[str]) -> None:
    text = "\n".join(lines) + "\n"
    p = env.get("GITHUB_STEP_SUMMARY")
    if p:
        with open(p, "a", encoding="utf-8") as fh:
            fh.write(text)
    sys.stdout.write(text)


def write_json(path: Path, doc: Any) -> bytes:
    try:
        text = json.dumps(doc, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False)
    except ValueError:
        raise CIError(f"{path.name} would hold a non-finite number") from None      # SEC-09
    data = (text + "\n").encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return data


def to_plain(x: Any) -> Any:
    """load_untrusted_json gives Decimal for non-integers; records store JSON numbers."""
    from decimal import Decimal
    if isinstance(x, Decimal):
        return int(x) if x == x.to_integral_value() and "." not in str(x) and "e" not in str(x).lower() else float(x)
    if isinstance(x, dict):
        return {k: to_plain(v) for k, v in x.items()}
    if isinstance(x, list):
        return [to_plain(v) for v in x]
    return x


# ---------------------------------------------------------------------------
# Git, on checkouts whose content is data
# ---------------------------------------------------------------------------

def _git_env(extra: dict | None = None) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update({"GIT_TERMINAL_PROMPT": "0", "GIT_LITERAL_PATHSPECS": "1", "GIT_CONFIG_NOSYSTEM": "1",
                "LC_ALL": "C"})
    env.update(extra or {})
    return env


def git(repo: Path, *args: str, extra_env: dict | None = None, timeout: int = 300, check: bool = True) -> bytes:
    p = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, timeout=timeout,
                       env=_git_env(extra_env))
    if check and p.returncode != 0:
        raise CIError(f"git {args[0]} failed (exit {p.returncode}): {p.stderr.decode(errors='replace')[-300:]}")
    return p.stdout


def tree_entry(repo: Path, commit: str, path: str) -> tuple[str, str, str] | None:
    """(mode, type, object id) of `path` in `commit`, or None."""
    out = git(repo, "ls-tree", "-z", "--full-tree", commit, "--", path)
    for rec in out.split(b"\0"):
        if not rec:
            continue
        meta, _, name = rec.partition(b"\t")
        if name.decode("utf-8", "surrogateescape") == path:
            mode, typ, oid = meta.decode().split()
            return mode, typ, oid
    return None


def read_blob(repo: Path, oid: str, limit: int) -> bytes:
    size = int(git(repo, "cat-file", "-s", oid).strip())
    if size > limit:
        raise o.ContractError(f"the file is {size} bytes; the limit is {limit}")
    return git(repo, "cat-file", "blob", oid)


def list_tree(repo: Path, commit: str, prefix: str) -> list[tuple[str, str, str, str]]:
    """Every entry (mode, type, oid, path) under `prefix` in `commit`, recursively."""
    out = git(repo, "ls-tree", "-r", "-z", "--full-tree", commit, "--", prefix)
    res = []
    for rec in out.split(b"\0"):
        if rec:
            meta, _, name = rec.partition(b"\t")
            mode, typ, oid = meta.decode().split()
            res.append((mode, typ, oid, name.decode("utf-8", "surrogateescape")))
    return res


def export_tree(repo: Path, commit: str, prefixes: list[str], dest: Path, policy: dict) -> None:
    """Write the regular files under `prefixes` at `commit` into dest. Symlinks and submodules are
    refused, so no later read can follow a link the PR planted."""
    for prefix in prefixes:
        for mode, typ, oid, path in list_tree(repo, commit, prefix):
            if mode in ("120000", "160000") or typ != "blob":
                raise CIError("symbolic links and submodules are not allowed")
            if not _hygienic(path, policy):
                raise CIError(policy["messages"]["path-hygiene"])
            target = dest / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(read_blob(repo, oid, 5_000_000))


# ---------------------------------------------------------------------------
# Base-commit contracts
# ---------------------------------------------------------------------------

def load_roster(base: Path) -> dict:
    doc = o.load_yaml(Path(base) / "contracts" / "roster.yaml")
    if not isinstance(doc, dict) or not isinstance(doc.get("people"), list):
        raise CIError("contracts/roster.yaml has no people list")
    return doc


def roster_roles(roster: dict, login: str | None) -> set[str]:
    if not login or is_bot(login):        # SEC-10: a bot never holds a role
        return set()
    for p in roster["people"]:
        if isinstance(p, dict) and str(p.get("login", "")).casefold() == login.casefold():
            return {r for r in p.get("roles", []) if isinstance(r, str)}
    return set()


def family_open(prob: dict) -> bool:
    """D-010: a family accepts solutions when a person published it, or it is a self-test family."""
    return prob.get("selftest") is True or prob.get("state") in ("published", "reviewed")


def problem_id_of(parsed: dict) -> str:
    if parsed["track"] == "numeric":
        return f"{parsed['family']}/{parsed['instance']}"
    return f"{parsed['family']}/v{parsed['version']}"


# ---------------------------------------------------------------------------
# Priority (RULES 5.6): earliest qualifying check-pr run
# ---------------------------------------------------------------------------

class Priority:
    """API lookups shared by the gate, write-records and pending-snapshot. Every API error raises;
    nothing falls back."""

    def __init__(self, api: GitHub):
        self.api = api
        self._commits: dict[int, list[str]] = {}
        self._blob: dict[tuple[str, str], str | None] = {}
        self._runs: dict[str, list[dict]] = {}
        self._approvals: dict[int, dict[str, str]] = {}
        # SR5-01, SR6-01: the read in flight as (kind, commit or PR number): ("contents", c), ("runs", c),
        # ("commits", pr), ("reviews", pr), and the writer's ("pulls", c) and ("pull", pr). It is set before
        # the read's first call and cleared when the read succeeds, so when a read raises it names the read
        # that stopped.
        self.reading: tuple[str, Any] | None = None

    def pr_commits(self, pr: int) -> list[str]:
        """SR3-01: a PR's commits in one call. More than PR_COMMIT_CAP raises TooManyCommits: the gate
        refuses such a solution PR, so a walk over a PR's commits makes at most PR_COMMIT_CAP lookups."""
        if pr not in self._commits:
            self.reading = ("commits", pr)
            items = self.api.get(f"/pulls/{pr}/commits", {"per_page": PR_COMMIT_CAP + 1, "page": 1})
            if not isinstance(items, list):
                raise APIError(f"GET /pulls/{pr}/commits: expected a list")
            if len(items) > PR_COMMIT_CAP:
                raise TooManyCommits(f"pull request #{pr} has more than {PR_COMMIT_CAP} commits")
            self._commits[pr] = [v_sha40(c.get("sha") if isinstance(c, dict) else None) for c in items]
            self.reading = None
        return self._commits[pr]

    def approvals_at_merge(self, pr: int, merged_at: str) -> dict[str, str]:
        """SR6-01: the approvals that stood when `pr` merged (merge_approvals), read once a run."""
        if pr not in self._approvals:
            self.reading = ("reviews", pr)
            self._approvals[pr] = merge_approvals(self.api, pr, merged_at)
            self.reading = None
        return self._approvals[pr]

    def blob_at(self, commit: str, path: str) -> str | None:
        key = (commit, path)
        if key not in self._blob:
            self.reading = ("contents", commit)
            r = self.api.get_or_none(f"/contents/{urllib.parse.quote(path, safe='/')}", {"ref": commit})
            if r is None or not isinstance(r, dict) or r.get("type") != "file":
                self._blob[key] = None
            else:
                self._blob[key] = v_sha40(r.get("sha"), "blob sha")
            self.reading = None
        return self._blob[key]

    def check_runs(self, head_sha: str) -> list[dict]:
        """The check-pr `pull_request` runs on `head_sha`. SR4-01: GitHub serves at most RUN_LISTING_CAP
        runs of a filtered listing, newest first, and anyone can add runs to any commit; a listing that
        reaches the cap raises ReadLimit, never read as complete or as "unknown"."""
        if head_sha not in self._runs:
            self.reading = ("runs", head_sha)
            runs = self.api.paginate("/actions/runs", {"head_sha": head_sha, "event": "pull_request"},
                                     key="workflow_runs", cap=RUN_LISTING_CAP)
            keep = []
            for r in runs:
                if not isinstance(r, dict):
                    continue
                path = r.get("path")
                if isinstance(path, str) and (path == CHECK_PR_PATH or path.startswith(CHECK_PR_PATH + "@")) \
                        and r.get("head_sha") == head_sha and r.get("event") == "pull_request":
                    prs = r.get("pull_requests") if isinstance(r.get("pull_requests"), list) else []
                    prs = [x for x in prs if isinstance(x, dict)]
                    keep.append({"id": v_int(r.get("id"), "run id"), "created_at": v_utc(r.get("created_at")),
                                 "head_sha": head_sha, "prs": [x.get("number") for x in prs],
                                 "pr_bases": {x.get("number"): (x.get("base") or {}).get("ref")
                                              if isinstance(x.get("base"), dict) else None for x in prs}})
            self._runs[head_sha] = keep
            self.reading = None
        return self._runs[head_sha]

    def earliest_run(self, pr: int, path: str, blob_sha: str) -> str | None:
        """created_at of the earliest check-pr run (any conclusion, including runs awaiting approval)
        on a commit still in the PR whose tree has `path` with blob `blob_sha`."""
        best = None
        for c in self.pr_commits(pr):
            if self.blob_at(c, path) != blob_sha:
                continue
            for run in self.check_runs(c):
                if best is None or run["created_at"] < best:
                    best = run["created_at"]
        return best

    def earliest_run_bounded(self, path: str, blob_sha: str, head: str) -> str | None:
        """SEC-03: the RULES 5.6 earliest run for another author's PR within a fixed API budget. The
        candidates are the head and the commits of its history that change `path` (GET /commits with a
        path filter, at most PATH_COMMIT_CAP of them); a run on a commit that does not change the path
        and is not the head is missed, which only makes the answer later. More commits than the cap, or
        any API error, raises: the caller reads that as "unknown", which is never earlier."""
        listed = self.api.get("/commits", {"sha": v_sha40(head, "head sha"), "path": path,
                                           "per_page": PATH_COMMIT_CAP + 1})
        if not isinstance(listed, list):
            raise APIError("the commit listing is not a list")
        if len(listed) > PATH_COMMIT_CAP:
            raise APIError(f"more than {PATH_COMMIT_CAP} commits change {path}")
        best = None
        for c in dict.fromkeys([head] + [v_sha40(x.get("sha") if isinstance(x, dict) else None) for x in listed]):
            if self.blob_at(c, path) != blob_sha:
                continue
            for run in self.check_runs(c):
                if best is None or run["created_at"] < best:
                    best = run["created_at"]
        return best

    def first_check_run(self, pr: int) -> str | None:
        best = None
        for c in self.pr_commits(pr):
            for run in self.check_runs(c):
                if best is None or run["created_at"] < best:
                    best = run["created_at"]
        return best


def git_blob_sha(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()  # noqa: S324 (git object id)


def submission_origin(api: GitHub, prio: Priority, main: Path, main_sha: str, path: str, blob_sha: str,
                      run_created_at: str, where: dict | None = None) -> dict:
    """The PR, head commit, review and first_seen of a merged solution path (RULES 5.6, D-008), read in at
    most ORIGIN_CALLS calls (SR3-01). A merged PR over PR_COMMIT_CAP commits (the gate refuses those) or
    a read past the budget raises ReadLimit: the write job fails and is retried (RULES 5.6), and no record
    is written for this path, so nobody is credited on a partial read. `where` receives, as the read goes,
    the commit that added the path on main (`add_commit`) and the merged PR's number (`pr`), validated, so
    the writer can name them when a read stops (SR5-01)."""
    with call_budget(api, ORIGIN_CALLS):
        return _submission_origin(api, prio, main, main_sha, path, blob_sha, run_created_at,
                                  where if where is not None else {})


def _submission_origin(api: GitHub, prio: Priority, main: Path, main_sha: str, path: str, blob_sha: str,
                       run_created_at: str, where: dict) -> dict:
    out = git(main, "log", "--format=%H", "--diff-filter=A", main_sha, "--", path).decode().split()
    if not out:
        raise CIError("the solution path has no adding commit on main")
    add_commit = v_sha40(out[-1])
    where["add_commit"] = add_commit
    prio.reading = ("pulls", add_commit)
    prs = api.get(f"/commits/{add_commit}/pulls")
    if not isinstance(prs, list):
        raise APIError("commit pulls listing is not a list")
    merged = [p for p in prs if isinstance(p, dict) and p.get("merged_at")]
    exact = [p for p in merged if p.get("merge_commit_sha") == add_commit]
    pick = (exact or merged or [None])[0]
    if pick is None:
        prio.reading = None
        return {"pr": None, "head_sha": None, "first_seen": v_utc(run_created_at), "first_seen_basis": "record-run",
                "review": None, "pr_author": None}
    n = v_int(pick.get("number"), "pull request number")
    where["pr"] = n
    prio.reading = ("pull", n)
    pull = api.get(f"/pulls/{n}")
    if not isinstance(pull, dict):
        raise APIError("pull request is not an object")
    merged_at = v_utc(pull.get("merged_at"), "merged_at")
    merged_by = pull.get("merged_by")
    merged_by = v_actor(merged_by.get("login"), "merged_by") if isinstance(merged_by, dict) and merged_by.get("login") \
        else None
    if is_bot(merged_by):
        merged_by = None        # SEC-10: a bot that merged is not a reviewer
    pr_author = v_actor((pull.get("user") or {}).get("login"), "pull request author")
    head = v_sha40((pull.get("head") or {}).get("sha"), "head sha")
    prio.reading = None
    first = prio.earliest_run(n, path, blob_sha)
    if prio.blob_at(head, path) != blob_sha:
        qualifying = [c for c in prio.pr_commits(n) if prio.blob_at(c, path) == blob_sha]
        head = qualifying[-1] if qualifying else None
    approved = prio.approvals_at_merge(n, merged_at)
    return {"pr": n, "head_sha": head, "first_seen": first or merged_at,
            "first_seen_basis": "check-run" if first else "merged_at",
            "review": {"approved_by": sorted(approved), "merged_by": merged_by, "merged_at": merged_at},
            "pr_author": pr_author}


def approvals(api: GitHub, pr: int, commit: str | None = None, pages: int = 50) -> dict[str, str]:
    """login -> commit id of that login's standing approval (latest non-comment review is APPROVED).
    With `commit`, only approvals on that commit count. A listing longer than `pages` pages raises
    ReadLimit."""
    latest: dict[str, dict] = {}
    for r in api.paginate(f"/pulls/{pr}/reviews", max_pages=pages):
        if not isinstance(r, dict) or r.get("state") == "COMMENTED":
            continue
        user = (r.get("user") or {}).get("login")
        if not isinstance(user, str) or not LOGIN.fullmatch(user):
            continue
        latest[user] = r            # the listing is in chronological order
    out = {}
    for user, r in latest.items():
        cid = r.get("commit_id")
        if r.get("state") == "APPROVED" and isinstance(cid, str) and SHA40.fullmatch(cid):
            if commit is None or cid == commit:
                out[user] = cid
    return out


def merge_approvals(api: GitHub, pr: int, merged_at: str) -> dict[str, str]:
    """SR6-01, RULES 3.2: the approvals of the review that merged `pr`. A record's `review` is "the review of
    the PR that merged the solution file", so only reviews submitted by `merged_at` count: anyone can post
    reviews on a public PR, and reviews cannot be deleted, so a flood after the merge must not make the
    listing too long to read. The read stops after the first page that holds a review submitted after the
    merge (that page is read to its end, at no extra call, so a review listed a little out of time order
    still counts), or at the end of the listing. SR8-01: so a review submitted after the merge always ends
    the read, and the reviews the gate cannot see (drafts created before the merge and submitted after
    it, which start no check-pr run while pending) can never stall it. The cost, if GitHub lists reviews
    in creation order (unconfirmed): a review of the merge listed after such a draft's page is not read,
    so `approved_by` can miss an approval, or keep one that a later change request withdrew. It is
    information only (nothing that decides acceptance or credit reads it; LATER).
    A review without a valid `submitted_at` (a PENDING one has none) is skipped. Otherwise as `approvals`:
    the latest non-comment review of each login counts, as an approval when it is APPROVED on a valid
    commit id. REVIEW_PAGES full pages with no review submitted after the merge, or a read past
    REVIEW_PAGES calls, raise ReadLimit; the gate refuses a solution PR at GATE_REVIEW_PAGES full pages
    (SR7-01), so only reviews that came after its last run can get there. `merged_at` is v_utc-validated
    and so is every `submitted_at` compared with it (fixed-width UTC strings compare as times)."""
    latest: dict[str, dict] = {}
    with call_budget(api, REVIEW_PAGES):
        for page in range(1, REVIEW_PAGES + 1):
            items = api.get(f"/pulls/{pr}/reviews", {"per_page": 100, "page": page})
            if not isinstance(items, list):
                raise APIError(f"GET /pulls/{pr}/reviews: expected a list")
            after = False
            for r in items:
                if not isinstance(r, dict):
                    continue
                at = r.get("submitted_at")
                if not isinstance(at, str) or not UTC.fullmatch(at):
                    continue
                if at > merged_at:
                    after = True
                    continue
                user = (r.get("user") or {}).get("login") if isinstance(r.get("user"), dict) else None
                if r.get("state") == "COMMENTED" or not isinstance(user, str) or not LOGIN.fullmatch(user):
                    continue
                latest[user] = r            # in listing (chronological) order
            if after or len(items) < 100:
                break
        else:
            raise ReadLimit(f"GET /pulls/{pr}/reviews: {REVIEW_PAGES} or more full pages (at least "
                            f"{REVIEW_PAGES * 100:,} reviews), none of them holding a review submitted after "
                            "the merge")
    out = {}
    for user, r in latest.items():
        cid = r.get("commit_id")
        if r.get("state") == "APPROVED" and isinstance(cid, str) and SHA40.fullmatch(cid):
            out[user] = cid
    return out


def head_approvals(api: GitHub, ev: Event, seen: dict | None = None) -> dict[str, str]:
    """SR5 sweep: the approvals on the PR's head commit as a route check reads them. Anyone can review a
    public PR and every review starts a check-pr run, so the listing is read once a job (`seen` keeps it
    for the next family or role) and at most REVIEW_PAGES pages within as many calls; a longer listing
    raises ReadLimit and the check fails closed."""
    key = (ev.pr, ev.head_sha)
    if seen is not None and key in seen:
        return seen[key]
    with call_budget(api, REVIEW_PAGES):
        got = approvals(api, v_int(ev.pr, "pull request number"), ev.head_sha, pages=REVIEW_PAGES)
    if seen is not None:
        seen[key] = got
    return got


# ---------------------------------------------------------------------------
# Gate (RULES 3.1, 6; D-010, D-016, D-017)
# ---------------------------------------------------------------------------

@dataclass
class GateResult:
    route: str
    routes: list[str]
    ok: bool
    message: str | None = None
    checks: list[str] = field(default_factory=list)
    head_sha: str | None = None
    base_sha: str | None = None
    pr: int | None = None
    problem_id: str | None = None
    path: str | None = None
    sha256: str | None = None
    track: str | None = None

    @property
    def judge(self) -> str:
        if not self.ok:
            return "none"
        return {"solution-numeric": "numeric", "solution-formal": "lean"}.get(self.route, "none")

    def doc(self) -> dict:
        return {"contract": "opp-gate/1", "route": self.route, "routes": self.routes, "ok": self.ok,
                "message": self.message, "checks": self.checks, "head_sha": self.head_sha,
                "base_sha": self.base_sha, "pr": self.pr, "problem_id": self.problem_id, "path": self.path,
                "sha256": self.sha256, "track": self.track, "judge": self.judge}


class GateFail(Exception):
    pass


def gate_outputs(doc: dict) -> dict[str, str]:
    """The gate job's outputs (SEC-01). Job outputs are strings; a null field is the empty string."""
    return {"route": str(doc["route"]), "routes": json.dumps(doc["routes"]), "judge": str(doc["judge"]),
            "ok": "true" if doc["ok"] is True else "false", "head_sha": doc["head_sha"] or "",
            "main_sha": doc["base_sha"] or "", "problem_id": doc["problem_id"] or "", "path": doc["path"] or "",
            "sha256": doc["sha256"] or ""}


def lean_cheap_gate(text: str, family: str, version: str, policy: dict) -> None:
    """Header (RULES 8) and banned tokens. Raises ContractError with the reason."""
    try:
        header = o.parse_lean_header(text)
    except o.ContractError as exc:
        raise o.ContractError(str(exc)) from None
    if header["family"] != family or header["version"] != str(version):
        raise o.ContractError(policy["messages"]["header-mismatch"])
    body = text[o.LEAN_HEADER.match(text).end():]
    m = _LEAN_TOKEN.search(body)
    if m:
        raise o.ContractError(f"the file uses `{m.group(1)}`, which the Lean cheap gate does not allow")


def filename_date_ok(date_text: str, first_run: str) -> bool:
    try:
        d = _dt.date.fromisoformat(date_text)
    except ValueError:
        return False
    limit = _dt.date.fromisoformat(first_run[:10]) + _dt.timedelta(days=1)
    return d <= limit


def run_gate(base: Path, head: Path, ev: Event, api: GitHub | None, now: str | None = None) -> tuple[GateResult, bytes | None]:
    """Classify the PR and run its route's cheap checks. Returns (result, solution bytes)."""
    policy = o.load_path_policy(base)
    roster = load_roster(base)
    head_sha = ev.head_sha
    base_sha = ev.base_sha
    if base_sha is None:      # manual run: compare with the default branch
        base_sha = v_sha40(git(head, "rev-parse", f"refs/remotes/origin/{ev.default_branch}").decode().strip())
    if git(base, "rev-parse", "HEAD").decode().strip() != base_sha:
        raise CIError("the trusted checkout is not the PR's base commit")
    changes = o.git_changes(head, base_sha, head_sha)
    r = o.classify(changes, policy)
    res = GateResult(r.route, list(r.routes), r.ok, r.message, head_sha=head_sha, base_sha=base_sha, pr=ev.pr)
    res.checks.append(f"{len(changes)} changed path(s); route {r.route}")
    data: bytes | None = None
    prio = Priority(api) if api is not None else None
    author = None
    try:
        # SR3-01: one run reads at most GATE_CALLS; a read past it, or past any other read limit, refuses.
        with call_budget(api, GATE_CALLS) if api is not None else contextlib.nullcontext():
            if not r.ok:
                raise GateFail(r.message)
            if "platform" in r.routes and {"decision", "formal-env"} & set(r.routes):
                raise GateFail(SPLIT_PLATFORM)
            if ev.pr is not None:
                if api is None:
                    raise GateFail("the gate needs the GitHub API for a pull request")
                pull = api.get(f"/pulls/{ev.pr}")
                author = v_actor((pull.get("user") or {}).get("login") if isinstance(pull, dict) else None, "PR author")
                if (pull.get("base") or {}).get("ref") != ev.default_branch:
                    raise GateFail(f"a pull request must target `{ev.default_branch}`")
            else:
                author = ev.actor
            if r.solution is not None and is_bot(author):
                raise GateFail("a bot account cannot submit a solution")
            if r.solution is not None:
                data = _solution_checks(base, head, head_sha, changes[0], r.solution, author, ev, policy, res, prio, now)
            if ev.pr is not None:
                listing = _limit_checks(api, ev.pr, author, roster, policy, r.route, res)
                if r.solution is not None and data is not None:
                    _open_pr_duplicates(api, prio, ev.pr, res, data, policy, listing)
    except GateFail as exc:
        res.ok = False
        res.message = str(exc)
    except ReadLimit as exc:
        res.ok = False
        res.message = (f"the gate stopped at a read limit before it finished ({exc}; at most {GATE_CALLS} API "
                       "calls a run), so nothing was accepted. Re-run the check later; if it stops again, a "
                       "maintainer can look at the open pull requests it reads")
    except (o.ContractError, CIError) as exc:
        res.ok = False
        res.message = str(exc)
    return res, data


def _solution_checks(base: Path, head: Path, head_sha: str, change: o.Change, parsed: dict, author: str | None,
                     ev: Event, policy: dict, res: GateResult, prio: Priority | None, now: str | None) -> bytes:
    msgs = policy["messages"]
    path = change.path
    track = parsed["track"]
    family = parsed["family"]
    res.path, res.track = path, track
    fam_dir = o.problem_dir(base, family)
    if not (fam_dir / "problem.yaml").is_file():
        raise GateFail(f"problem family `{family}` does not exist on main (a catalog entry or an unknown "
                       "family has no judge and accepts no solution)")
    prob = o.load_problem(base, family)
    if prob["track"] != track:
        raise GateFail(f"`{family}` is a {prob['track']} family; this file is a {track} solution")
    if track == "numeric":
        insts = {i.id: i for i in o.instances(base, family)}
        inst = insts.get(parsed["instance"])
        if inst is None:
            raise GateFail(f"instance `{family}/{parsed['instance']}` does not exist on main")
        if not (fam_dir / prob["verifier"]["entry"]).is_file() or not (fam_dir / "schema.json").is_file():
            raise GateFail(f"`{family}` has no verifier on main, so it accepts no solution")
        max_bytes = prob["verifier"]["max_solution_bytes"]
        inst_state = inst.state
    else:
        if str(prob["statement"]["version"]) != parsed["version"]:
            raise GateFail(f"`{family}` is at statement version {prob['statement']['version']}; "
                           f"solutions go under solutions/v{prob['statement']['version']}/")
        if not (fam_dir / "Challenge.lean").is_file():
            raise GateFail(f"`{family}` has no Challenge.lean on main, so it accepts no solution")
        max_bytes = prob["formal"]["max_solution_bytes"]
        inst_state = "published"
    pid = problem_id_of(parsed)
    res.problem_id = pid
    res.checks.append(f"problem {pid} exists on main ({track})")
    if not family_open(prob) or inst_state == "draft":
        raise GateFail(msgs["not-open"])
    if policy["tracks"].get(track) != "open" and prob.get("selftest") is not True:
        raise GateFail(msgs["track-closed"])
    res.checks.append("family and instance open; track switch " + str(policy["tracks"].get(track))
                      + (" (self-test family exempt)" if prob.get("selftest") is True else ""))
    if author is None or parsed["login"] != author:
        raise GateFail("the login in the solution path must equal the PR author's GitHub login exactly")
    res.checks.append("path login equals the PR author")
    if prio is not None and ev.pr is not None:
        try:      # SR3-01: the PR's own history is read in one call, on both tracks
            count = len(prio.pr_commits(ev.pr))
        except TooManyCommits:
            raise GateFail(f"a solution pull request may have at most {PR_COMMIT_CAP} commits; squash them into "
                           "one commit and push again") from None
        res.checks.append(f"{count} commit(s) in the pull request (at most {PR_COMMIT_CAP})")
    if ev.pr is not None:
        if prio is None:
            raise GateFail("the gate needs the GitHub API to count the reviews of a pull request")
        _review_count_check(prio.api, ev.pr, res)
    entry = tree_entry(head, head_sha, path)
    if entry is None or entry[1] != "blob" or entry[0] not in ("100644", "100755"):
        raise GateFail(msgs["symlink"])
    try:
        data = read_blob(head, entry[2], max_bytes)
    except o.ContractError as exc:
        raise GateFail(f"size: {exc}") from None
    res.sha256 = o.sha256_id(data)
    res.checks.append(f"size {len(data)} bytes (limit {max_bytes})")
    if track == "numeric":
        try:
            doc = o.load_untrusted_json(data, max_bytes)
        except o.ContractError as exc:
            raise GateFail(f"the solution file is not acceptable JSON: {exc}") from None
        errs = o.validate(doc, "solution")
        if errs:
            raise GateFail("the solution file does not match the solution contract at: "
                           + ", ".join(sorted({e.split(':', 1)[0] for e in errs})[:5]))
        if doc["problem"] != pid:
            raise GateFail(f"the file's `problem` field does not name {pid}")
        fam_schema = json.loads((fam_dir / "schema.json").read_text(encoding="utf-8"))
        errs = o.validate_with(doc["payload"], fam_schema)
        if errs:
            raise GateFail(f"the payload does not match problems/{family}/schema.json at: "
                           + ", ".join(sorted({e.split(':', 1)[0] for e in errs})[:5]))
        if not o.solution_name_ok(path, data):
            raise GateFail("the file name must end in the first 7 hex characters of the file's SHA-256")
        first = None
        if prio is not None and ev.pr is not None:
            first = prio.first_check_run(ev.pr)
        first = first or now or now_utc()
        if not filename_date_ok(parsed["date"], first):
            raise GateFail("the date in the file name must be a valid date no later than the PR's first check run plus one day")
        res.checks.append("solution contract, family schema, name hash and date")
    else:
        try:
            text = data.decode("utf-8")
            o._check_strings(text)
        except (UnicodeDecodeError, o.ContractError):
            raise GateFail("the Lean file must be UTF-8 without control or bidirectional-override characters") from None
        try:
            lean_cheap_gate(text, family, parsed["version"], policy)
        except o.ContractError as exc:
            raise GateFail(str(exc)) from None
        res.checks.append("Lean header and cheap gate (banned tokens)")
    if track == "numeric":
        same = o.same_content_paths(base, pid, data)
    else:
        same = [p for p in _formal_solutions(base, family, parsed["version"]) if o.sha256_hex((base / p).read_bytes()) == o.sha256_hex(data)]
    if same:
        _base_copies(prio, ev, path, data, pid, res, same, msgs, now)
    else:
        res.checks.append("no identical file under this instance on main")
    return data


RECORD_NAME = re.compile(r"[0-9a-f]{64}\.gh-[0-9]{1,20}-[0-9]{1,6}\.[0-9a-f]{12}\.json")


def _record_order(name: str) -> tuple[tuple[int, int], str]:
    """A record file name (RECORD_NAME: <spec hex>.<run_id>.<p12>.json) as the index orders record files
    (build_index._derive_result): run order, then spec. Never the name's string order (gh-1000-1 sorts
    before gh-999-1)."""
    spec, run_id, _ = name.split(".", 2)
    return o.run_order(run_id), spec


def record_first_seen(api: GitHub, problem_id: str, sha256: str, path: str,
                      listings: dict[str, list | None] | None = None) -> str | None:
    """RULES 2.1 (D-033), 5.6: the priority of a file on main, the `first_seen` of its earliest valid record
    file of (path, hash) by run order on `records`, as the index takes it; read through the API (never from
    the PR). SR4-06: the files are read in run order (from their names) and the first valid one answers,
    so a growing audit history costs no reads. None when the path has no record yet. An API error raises;
    RECORD_READS files without a valid record, or a folder listed at the contents API's cap, raise
    ReadLimit. `listings` caches the folder listing (one folder holds every path with these bytes)."""
    family, _, inst = problem_id.partition("/")
    folder = f"records/{family}/{inst}/{o.bare_hex(sha256)}"
    if listings is not None and folder in listings:
        listing = listings[folder]
    else:
        listing = api.get_or_none(f"/contents/{folder}", {"ref": "records"})
        if listings is not None:
            listings[folder] = listing
    if listing is None:
        return None
    if not isinstance(listing, list):
        raise APIError("the records listing is not a list")
    if len(listing) >= CONTENTS_LISTING_CAP:
        raise ReadLimit(f"the records folder of {path} lists {len(listing)} entries, the most GitHub's contents "
                        "API lists for a folder, so its earliest record may be missing")
    p12 = o.sha256_hex(path.encode("utf-8"))[:12]
    files = [e for e in listing if isinstance(e, dict) and e.get("type") == "file" and isinstance(e.get("name"), str)
             and RECORD_NAME.fullmatch(e["name"]) and e["name"].endswith(f".{p12}.json")]
    for n, e in enumerate(sorted(files, key=lambda e: _record_order(e["name"]))):
        if n == RECORD_READS:
            raise ReadLimit(f"the first {RECORD_READS} record files of {path} by run order hold no valid record")
        b = api.get(f"/git/blobs/{v_sha40(e.get('sha'), 'record blob sha')}")
        if not isinstance(b, dict) or not isinstance(b.get("content"), str):
            raise APIError("a record blob has no content")
        try:
            doc = o.load_untrusted_json(base64.b64decode(b["content"]), 2_000_000)
        except (o.ContractError, ValueError):
            continue
        if o.validate(doc, "record") or doc["run"]["kind"] == "reference":
            continue
        sub = doc["submission"]
        try:
            want = o.record_path(doc["problem"], sub["sha256"], doc["spec"]["spec_id"], doc["run"]["run_id"], sub["path"])
        except o.ContractError:
            continue
        if want == f"{folder}/{e['name']}" and doc["problem"] == problem_id and sub["path"] == path \
                and sub["sha256"] == sha256:
            return v_utc(sub["first_seen"], "first_seen")
    return None


def _review_count_check(api: GitHub, pr: int, res: GateResult) -> None:
    """SR7-01: a solution PR whose review listing reaches GATE_REVIEW_PAGES full pages is refused. The
    listing is read page by page, at most GATE_REVIEW_PAGES pages within as many calls (a separate budget
    inside GATE_CALLS), and every entry counts whatever its state. An API error, or a budget spent on
    retries, fails the gate closed like any other read."""
    count = 0
    with call_budget(api, GATE_REVIEW_PAGES):
        for page in range(1, GATE_REVIEW_PAGES + 1):
            items = api.get(f"/pulls/{pr}/reviews", {"per_page": 100, "page": page})
            if not isinstance(items, list):
                raise APIError(f"GET /pulls/{pr}/reviews: expected a list")
            count += len(items)
            if len(items) < 100:
                break
        else:
            raise GateFail(f"this pull request has {GATE_REVIEW_PAGES * 100} or more reviews (its review listing "
                           f"reached {GATE_REVIEW_PAGES} full pages), and a solution pull request with that many is "
                           "refused: once merged, the trusted writer could not read the review of its merge "
                           "(RULES 3.2). Close it and open a new pull request with the same file; maintainers can "
                           "set interaction limits on the repository to stop a flood of reviews")
    res.checks.append(f"{count} review(s) on the pull request (fewer than {GATE_REVIEW_PAGES * 100})")


def _base_copies(prio: Priority | None, ev: Event, path: str, data: bytes, pid: str, res: GateResult,
                 same: list[str], msgs: dict, now: str | None) -> None:
    """RULES 2.1 (a), D-033: a file with these bytes already on main blocks this PR only when its priority
    (its record's first_seen) is not later than this PR's earliest run. A file with no record yet fails
    with the re-run message; a later copy never blocks the original."""
    if prio is None:
        raise GateFail("the gate needs the GitHub API to read the records of an identical file on main")
    mine = prio.earliest_run(ev.pr, path, git_blob_sha(data)) if ev.pr is not None else None
    mine = mine or now or now_utc()
    listings: dict[str, list | None] = {}
    for other in same:
        first = record_first_seen(prio.api, pid, res.sha256, other, listings)
        if first is None:
            raise GateFail(f"an identical file at {other} is waiting for its record; re-run the check once it is written")
        if first <= mine:
            raise GateFail(msgs["duplicate-content"])
    res.checks.append(f"{len(same)} identical file(s) on main came later by priority (first seen after {mine}); "
                      "replay marks them as copies")


def _formal_solutions(base: Path, family: str, version: str) -> list[str]:
    folder = o.problem_dir(base, family) / "solutions" / f"v{version}"
    if not folder.is_dir():
        return []
    return [str(f.relative_to(base)) for f in sorted(folder.iterdir()) if f.is_file() and not f.is_symlink()]


def _open_prs(api: GitHub) -> list[dict]:
    return [p for p in api.paginate("/pulls", {"state": "open"}) if isinstance(p, dict)]


def _limit_checks(api: GitHub, pr: int, author: str, roster: dict, policy: dict, route: str,
                  res: GateResult) -> list[dict] | None:
    """D-016: at most 3 open PRs per author not on the roster, at most one formal solution. Returns the
    open-PR listing when it was read, for the duplicate check (SR3-01: one listing a run)."""
    if roster_roles(roster, author):
        res.checks.append("PR limits: author is on the roster (exempt)")
        return None
    listing = _open_prs(api)
    mine = []
    for p in listing:
        if p.get("number") == pr:
            continue
        login = (p.get("user") or {}).get("login")
        if isinstance(login, str) and login == author:
            mine.append(v_int(p.get("number"), "pull request number"))
    if len(mine) >= 3:
        raise GateFail(policy["messages"]["pr-limit"])
    if route == "solution-formal":
        pat = re.compile(policy["solution_patterns"]["formal"])
        for n in mine:      # SR3-01: the first page of each; a full page without a match cannot be judged
            files = api.get(f"/pulls/{n}/files", {"per_page": 100, "page": 1})
            if not isinstance(files, list):
                raise APIError(f"GET /pulls/{n}/files: expected a list")
            if any(isinstance(f, dict) and isinstance(f.get("filename"), str) and pat.fullmatch(f["filename"])
                   for f in files):
                raise GateFail(policy["messages"]["pr-limit"])
            if len(files) >= 100:
                raise GateFail(f"your open pull request #{n} changes 100 or more files, so the gate cannot check "
                               "the limit of one formal solution (D-016); close it or make it smaller")
    res.checks.append(f"PR limits: {len(mine)} other open PR(s) by the author")
    return listing


def _open_pr_duplicates(api: GitHub, prio: Priority, pr: int, res: GateResult, data: bytes, policy: dict,
                        listing: list[dict] | None) -> None:
    """RULES 2.1 (b): a file whose bytes equal a file in another open solution PR that came first.

    SR3-01: one call reads the first entries of each other open PR's file listing, and only a PR whose
    one changed file is an added solution path (oppcore.classify), naming its author (SR3-02), of this
    problem and with these bytes, is ordered against this one. More than OPEN_PR_SCAN other open PRs, or
    a read stopped by a limit (ReadLimit: our budget, a listing past the pages it reads, a run listing at
    GitHub's 1,000-run cap (SR4-01), or GitHub's rate limit, HTTP 403 or 429), refuses the gate: RULES 2.1
    (b) fails the gate on an API error, and passing on what was not read could accept a later copy. Run
    listings are kept by commit, so anyone can lengthen another PR's. Any other failure of that PR's lookup (its path history unreadable or past
    PATH_COMMIT_CAP, which only its author writes, or a server error) stays "unknown, never earlier"
    (SEC-03)."""
    if listing is None:
        listing = _open_prs(api)
    others = []
    for p in listing:
        login = (p.get("user") or {}).get("login")
        if p.get("number") == pr or not isinstance(login, str):
            continue
        others.append((v_int(p.get("number"), "pull request number"), login, p))
    if len(others) > OPEN_PR_SCAN:
        raise GateFail(f"there are more than {OPEN_PR_SCAN} other open pull requests, more than the gate reads "
                       "to rule out an earlier identical file (RULES 2.1), so nothing was accepted. Re-run the "
                       "check when fewer are open")
    blob = git_blob_sha(data)
    sol_area = re.compile(policy["solutions_area"])
    raw = mine_er = None
    for n, login, p in sorted(others, key=lambda x: x[0]):
        files = api.get(f"/pulls/{n}/files", {"per_page": 2, "page": 1})
        if not isinstance(files, list):
            raise APIError(f"GET /pulls/{n}/files: expected a list")
        if len(files) != 1 or not isinstance(files[0], dict):
            continue          # no file, or more than one: its gate refuses it as it stands (RULES 6)
        f = files[0]
        name = f.get("filename")
        if f.get("status") != "added" or f.get("sha") != blob or not isinstance(name, str) \
                or not sol_area.match(name):
            continue
        parsed = o.parse_solution_path(name, policy)
        if not parsed or problem_id_of(parsed) != res.problem_id or parsed["login"] != login:
            continue          # SR3-02: a path naming someone else is refused on every revision
        if raw is None:
            content = api.get(f"/git/blobs/{blob}")
            raw = base64.b64decode(content.get("content", "")) if isinstance(content, dict) else b""
        if o.sha256_id(raw) != res.sha256:
            continue
        try:
            theirs = prio.earliest_run_bounded(name, blob, (p.get("head") or {}).get("sha"))
        except ReadLimit:
            raise
        except APIError as exc:
            if exc.status in (403, 429):
                raise ReadLimit(f"{exc}, GitHub's rate limit") from None
            theirs = None     # SEC-03: unknown, never earlier
        except CIError:
            theirs = None
        if mine_er is None:
            mine_er = prio.earliest_run(pr, res.path, blob) or now_utc()
        if theirs is not None and (theirs, n) < (mine_er, pr):
            raise GateFail(policy["messages"]["duplicate-content"])
    res.checks.append(f"no earlier open PR with identical bytes ({len(others)} other open PR(s) read)")


def write_targets(out: Path, head_sha: str | None, kind: str, targets: list[dict], files: dict[str, bytes],
                  policy: dict) -> dict:
    doc = {"head_sha": head_sha, "kind": kind, "targets": targets}
    validate_targets(doc, policy)
    for t in targets:
        if o.sha256_id(files[t["path"]]) != t["sha256"]:
            raise CIError("internal: target bytes do not match their hash")
        dest = out / "files" / t["path"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(files[t["path"]])
    write_json(out / "targets.json", doc)
    return doc


def validate_targets(doc: Any, policy: dict) -> dict:
    """PLAN 2.7 hand-off. Optional per-target `kind` (record | reverify) refines the record kind."""
    if not isinstance(doc, dict) or set(doc) != {"head_sha", "kind", "targets"}:
        raise CIError("targets.json must have exactly head_sha, kind and targets")
    if doc["head_sha"] is not None:
        v_sha40(doc["head_sha"], "targets head_sha")
    if doc["kind"] not in JUDGE_KINDS:
        raise CIError("targets.json kind is not a judge kind")
    if doc["kind"] == "pr-check" and doc["head_sha"] is None:
        raise CIError("pr-check targets need head_sha")
    ts = doc["targets"]
    if not isinstance(ts, list) or len(ts) > MAX_TARGETS:
        raise CIError("targets.json targets must be a list of at most 5000")
    seen = set()
    for t in ts:
        if not isinstance(t, dict) or not {"problem_id", "path", "sha256", "track"} <= set(t) \
                or not set(t) <= {"problem_id", "path", "sha256", "track", "kind"}:
            raise CIError("a target must have problem_id, path, sha256, track (and optionally kind)")
        if t["track"] not in TRACK_RUNNER:
            raise CIError("target track must be numeric or formal")
        if not isinstance(t["sha256"], str) or not SHA256_ID.fullmatch(t["sha256"]):
            raise CIError("target sha256 is not a sha256 id")
        if not isinstance(t["problem_id"], str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}/[a-z0-9][a-z0-9-]{0,62}", t["problem_id"]):
            raise CIError("target problem_id is not <family>/<instance>")
        if "kind" in t and (doc["kind"] not in ("record", "reverify") or t["kind"] not in ("record", "reverify")):
            raise CIError("a per-target kind is only record or reverify, in a record run")
        _target_path_ok(t, doc["kind"], policy)
        if t["path"] in seen:
            raise CIError("a path appears twice in targets.json")
        seen.add(t["path"])
    return doc


def reference_target_path(problem_id: str) -> str:
    fam, inst = problem_id.split("/")
    return f"reference/{fam}/{inst}.json"


def _target_path_ok(t: dict, kind: str, policy: dict) -> None:
    path = t["path"]
    if kind == "reference":
        if path != reference_target_path(t["problem_id"]):
            raise CIError("a reference target path must be reference/<family>/<instance>.json")
        return
    if not _hygienic(path, policy):
        raise CIError(policy["messages"]["path-hygiene"])
    parsed = o.parse_solution_path(path, policy)
    if not parsed or parsed["track"] != t["track"] or problem_id_of(parsed) != t["problem_id"]:
        raise CIError("a target path is not a solution path of its problem and track")


def cmd_gate(a, env, api) -> int:
    ev = load_event(env)
    base, head, out = Path(a.base), Path(a.head), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    res, data = run_gate(base, head, ev, api)
    if res.ok and res.judge != "none":
        policy = o.load_path_policy(base)
        write_targets(out / "targets", res.head_sha, "pr-check",
                      [{"problem_id": res.problem_id, "path": res.path, "sha256": res.sha256, "track": res.track}],
                      {res.path: data}, policy)
    doc = res.doc()
    write_json(out / "gate.json", doc)
    for key, value in gate_outputs(doc).items():
        set_output(env, key, value)
    lines = ["## gate", "", f"- route: `{md(res.route)}` ({', '.join(md(x) for x in res.routes) or 'none'})",
             f"- head: `{res.head_sha}`", f"- result: {'pass' if res.ok else 'FAIL'}"]
    if res.message:
        lines.append(f"- reason: {md(res.message)}")
    lines += [f"- {md(c)}" for c in res.checks]
    lines.append(f"- took {time.monotonic() - started:.1f} s")
    summary(env, lines)
    return 0 if res.ok else 1


# ---------------------------------------------------------------------------
# Judge (PLAN 2.7): judge downloaded targets with the main-branch runner
# ---------------------------------------------------------------------------

MAX_PARTITIONS = 8     # audit.yml's report job has one download step per partition (W6 R11)


def partition_of(path: str, partitions: int) -> int:
    """Audit partition key (R-C-37): the first 8 hex of sha256(path), modulo the partition count."""
    return int(o.sha256_hex(path.encode("utf-8"))[:8], 16) % partitions


def load_targets(tdir: Path, policy: dict, check_files: bool = True) -> dict:
    doc = o.load_untrusted_json((tdir / "targets.json").read_bytes(), 10_000_000)
    validate_targets(doc, policy)
    if check_files:
        for t in doc["targets"]:
            f = tdir / "files" / t["path"]
            if f.is_symlink() or not f.is_file():
                raise CIError(f"target file missing from the targets artifact (target {t['problem_id']})")
            if o.file_sha256_id(f) != t["sha256"]:
                raise CIError(f"target file hash does not match targets.json (target {t['problem_id']})")
    return doc


def _place(repo: Path, rel: str, data: bytes) -> Path:
    """Put the target bytes at repo/rel (the judge's display path is repo-relative). Existing parents
    must be real directories; an existing file must already hold these bytes."""
    dest = repo / rel
    cur = repo
    for part in Path(rel).parts[:-1]:
        cur = cur / part
        if cur.is_symlink() or (cur.exists() and not cur.is_dir()):
            raise CIError("a target path crosses a symbolic link or a file")
    if dest.is_symlink():
        raise CIError("a target path is a symbolic link")
    if dest.exists():
        if dest.read_bytes() != data:
            raise CIError("the checkout holds different bytes at a target path")
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return dest


# -- the judge job summary (R-C-79, PRD L607) ---------------------------------
# Per judged target: the outcome, the code and reason, the score and the report's `summary` numbers,
# and for a point configuration (a family whose schema.json is the Thomson schema of this checkout)
# a picture of the submitted points: an inline SVG and the same projection as a character grid. The
# points come from the target's solution bytes after the checks the judge applies before its
# verifier (size, untrusted JSON, solution schema, problem id, family schema), never from verifier
# output, and only numbers this code formats reach the picture.

SUMMARY_KEY = re.compile(r"[a-z][a-z0-9_]{0,39}")
DECIMAL_TEXT = re.compile(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][-+]?[0-9]{1,4})?")
MAX_DRAWN_POINTS = 2000
MAX_SUMMARY_BYTES = 900_000         # GitHub keeps a step summary only up to 1 MiB
GRID_W, GRID_H = 33, 17


def _inert(text: Any, limit: int = 200) -> str:
    """Free text as a code span: printable characters only, no backtick, one line, capped."""
    if text is None:
        return "none"
    s = "".join(c if c.isprintable() else " " for c in str(text)).replace("`", "'")
    s = " ".join(s.split())
    s = s if len(s) <= limit else s[: limit - 1] + "\u2026"
    return f"`{s}`" if s else "none"


def _decimal_text(x: Any) -> str | None:
    return x if isinstance(x, str) and len(x) <= 120 and DECIMAL_TEXT.fullmatch(x) else None


def summary_value(v: Any) -> str:
    """A report summary value as plain text: integers, decimal strings, {lo, hi} enclosures, lists
    of integers, booleans and null are shown; any other shape is named, never echoed."""
    if v is None:
        return "none"
    if isinstance(v, bool):
        return "true" if v else "false"
    if type(v) is int:
        return str(v) if len(str(v)) <= 40 else "(not shown: more than 40 digits)"
    if _decimal_text(v) is not None:
        return v
    if isinstance(v, dict) and set(v) == {"lo", "hi"} and _decimal_text(v["lo"]) and _decimal_text(v["hi"]):
        return f"[{v['lo']}, {v['hi']}]"
    if isinstance(v, list) and len(v) <= 16 and all(type(x) is int and len(str(x)) <= 20 for x in v):
        return ", ".join(str(x) for x in v) if v else "(empty list)"
    return "(not shown: not a number, an enclosure or a list of integers)"


def checked_points(repo: Path, problem_id: str, data: bytes) -> list[list[str]] | None:
    """The submitted points when the family is a point configuration and the bytes pass the judge's
    input checks; None otherwise (the picture is then left out)."""
    family = problem_id.split("/")[0]
    try:
        schema_bytes = (repo / "problems" / family / "schema.json").read_bytes()
        thomson = (repo / "problems" / "thomson" / "schema.json").read_bytes()
        if schema_bytes != thomson:
            return None
        max_bytes = o.load_problem(repo, family)["verifier"]["max_solution_bytes"]
        if len(data) > max_bytes or data.startswith(b"\xef\xbb\xbf"):
            return None
        doc = o.load_untrusted_json(data, max_bytes)
        if o.validate(doc, "solution") or doc["problem"] != problem_id:
            return None
        if o.validate_with(doc["payload"], json.loads(schema_bytes)):
            return None
    except (OSError, ValueError, KeyError, TypeError, o.ContractError):
        return None
    return doc["payload"]["points"]


def unit_directions(points: list[list[str]]) -> tuple[list[tuple[float, float, float]], int]:
    """Each vector scaled exactly by its largest coordinate, then normalised in floating point (the
    picture only); zero vectors have no direction and are counted instead."""
    dirs, zero = [], 0
    for p in points:
        try:
            ds = [Decimal(c) for c in p]
        except InvalidOperation:
            zero += 1
            continue
        m = max(abs(d) for d in ds)
        if m == 0:
            zero += 1
            continue
        with localcontext() as ctx:
            ctx.prec = 30
            xs = [float(d / m) for d in ds]
        r = math.sqrt(sum(x * x for x in xs))
        dirs.append((xs[0] / r, xs[1] / r, xs[2] / r))
    return dirs, zero


def _place_on_disc(d: tuple[float, float, float]) -> tuple[int, float, float]:
    """(hemisphere, u, v): z >= 0 seen from +z; z < 0 seen from -z, so x is mirrored."""
    x, y, z = d
    return (0, x, y) if z >= 0 else (1, -x, y)


def points_svg(dirs: list[tuple[float, float, float]]) -> str:
    radius, cy, centres = 100, 112, (112, 332)
    dot = 3 if len(dirs) <= 100 else 2 if len(dirs) <= 500 else 1.2
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="444" height="244" viewBox="0 0 444 244" role="img" '
             'aria-label="Submitted points on the unit sphere, two hemispheres">']
    for cx in centres:
        parts.append(f'<circle cx="{cx}" cy="{cy}" r="{radius}" fill="none" stroke="#888888" stroke-width="1"/>')
    parts.append('<text x="112" y="236" text-anchor="middle" font-size="12">z &#8805; 0, seen from +z</text>')
    parts.append('<text x="332" y="236" text-anchor="middle" font-size="12">z &lt; 0, seen from &#8722;z</text>')
    for d in dirs[:MAX_DRAWN_POINTS]:
        half, u, v = _place_on_disc(d)
        parts.append(f'<circle cx="{centres[half] + radius * u:.1f}" cy="{cy - radius * v:.1f}" r="{dot}" '
                     'fill="#2B4BFF" fill-opacity="0.7"/>')
    parts.append("</svg>")
    return "".join(parts)


def points_grid(dirs: list[tuple[float, float, float]]) -> str:
    """The same projection as text: a digit is the number of points in a cell (# for ten or
    more), so coincident or clustered points show as a count above 1."""
    grids = [[[0] * GRID_W for _ in range(GRID_H)] for _ in range(2)]
    for d in dirs:
        half, u, v = _place_on_disc(d)
        col = min(GRID_W - 1, max(0, int((u + 1) / 2 * GRID_W)))
        row = min(GRID_H - 1, max(0, int((1 - v) / 2 * GRID_H)))
        grids[half][row][col] += 1
    lines = []
    for row in range(GRID_H):
        cells = []
        for g in grids:
            text = ""
            for col in range(GRID_W):
                c = g[row][col]
                u, v = (col + 0.5) / GRID_W * 2 - 1, 1 - (row + 0.5) / GRID_H * 2
                text += (str(c) if c < 10 else "#") if c else ("." if u * u + v * v <= 1 else " ")
            cells.append(text)
        lines.append("   ".join(cells).rstrip())
    return "\n".join(lines)


def judge_details(n: int, t: dict, report: dict, points: list[list[str]] | None) -> list[str]:
    outcome = report.get("outcome") if report.get("outcome") in o.OUTCOMES else "other"
    out = ["", f"### target {n}: {md(t['problem_id'])}", "",
           f"- outcome: {outcome}",
           f"- code: {md(safe_code(report['code'])) if report.get('code') is not None else 'none'}",
           f"- reason: {_inert(report.get('reason'))}",
           f"- score: {md(summary_value(report.get('score')))}"]
    summ = report.get("summary")
    if isinstance(summ, dict) and summ:
        shown = [(k, v) for k, v in summ.items() if isinstance(k, str) and SUMMARY_KEY.fullmatch(k)][:20]
        out += ["", "| summary | value |", "| --- | --- |"]
        out += [f"| {md(k)} | {md(summary_value(v))} |" for k, v in shown]
        if len(shown) < len(summ):
            out.append(f"| (fields not shown) | {len(summ) - len(shown)} |")
        out.append("")
    else:
        out.append("- summary: none")
    if points is None:
        out.append("- picture: none (not a point configuration, or the file did not pass the input checks)")
        return out
    dirs, zero = unit_directions(points)
    drawn = min(len(dirs), MAX_DRAWN_POINTS)
    out += [f"- points: {len(points)} submitted, {zero} zero vector(s) without a direction, {drawn} drawn"
            + (f" (the first {MAX_DRAWN_POINTS})" if len(dirs) > MAX_DRAWN_POINTS else ""),
            "", "Projection of the submitted points onto the unit sphere (from the solution file):", "",
            points_svg(dirs), "", "```text", points_grid(dirs[:MAX_DRAWN_POINTS]), "```"]
    return out


def cmd_judge(a, env, api) -> int:
    repo, tdir, out = Path(a.repo), Path(a.targets), Path(a.out)
    policy = o.load_path_policy(repo)
    doc = load_targets(tdir, policy)
    out.mkdir(parents=True, exist_ok=True)
    if a.track != "numeric":
        raise CIError("this entry point judges the numeric track; the formal track uses lean-judge.yml")
    import judge_numeric  # the main-branch runner, from the same trusted checkout

    failures = 0
    judged = 0
    lines = ["## judge", ""]
    blocks: list[tuple[list[str], int]] = []     # per-target details, kept while they could still fit
    block_bytes = 0
    left_out = 0
    for n, t in enumerate(doc["targets"]):
        if t["track"] != a.track:
            continue
        if a.partitions > 1 and partition_of(t["path"], a.partitions) != a.partition:
            continue
        data = (tdir / "files" / t["path"]).read_bytes()
        dest = _place(repo, t["path"], data)
        kind = t.get("kind", doc["kind"])
        head = doc["head_sha"] if kind == "pr-check" else None
        try:
            if kind == "reference":
                # RULES 3.2: the runner sets path to reference_config.source and head_sha to null
                rc = (o.load_baseline(repo, t["problem_id"]) or {}).get("reference_config") or {}
                report = judge_numeric.run_numeric(repo, t["problem_id"], dest, kind, source=rc.get("source"))
            else:
                report = judge_numeric.run_numeric(repo, t["problem_id"], dest, kind, head_sha=head)
        except (o.ContractError, ValueError) as exc:
            failures += 1
            lines.append(f"- target {n} ({md(t['problem_id'])}): the runner refused it: {md(str(exc)[:200])}")
            continue
        write_json(out / f"{n}.json", report)
        judged += 1
        lines.append(f"- target {n} ({md(t['problem_id'])}): {report['outcome']}"
                     + (f" ({md(safe_code(report.get('code')))})" if report.get("code") else ""))
        if block_bytes <= MAX_SUMMARY_BYTES:
            block = judge_details(n, t, report, checked_points(repo, t["problem_id"], data))
            blocks.append((block, sum(len(x.encode("utf-8")) + 1 for x in block)))
            block_bytes += blocks[-1][1]
        else:
            left_out += 1
    lines.append(f"- judged {judged}, refused {failures}")
    # every target line stays; the details of the last targets go first when the whole would not fit
    head = sum(len(x.encode("utf-8")) + 1 for x in lines) + 200
    while blocks and head + block_bytes > MAX_SUMMARY_BYTES:
        block_bytes -= blocks.pop()[1]
        left_out += 1
    for block, _size in blocks:
        lines += block
    if left_out:
        lines += ["", f"Details for {left_out} more target(s) are left out: the summary size limit was reached."]
    summary(env, lines)
    return 1 if failures else 0


# ---------------------------------------------------------------------------
# Verdict (RULES 6)
# ---------------------------------------------------------------------------

VERDICT_SEP = "; "      # CONF4-03: between the reasons on the verdict's **FAIL** line (no reason contains it)


def verdict_reasons(routes: list[str], jobs: dict[str, str], head_sha: str, gate_file_sha256: str | None,
                    judge_reports: dict | None = None) -> list[str]:
    """Why the route(s) did not pass: every requirement that did not succeed and, for a solution route,
    every way the judge report fails to name this head SHA, the gate's file hash and outcome `accepted`
    (CONF4-03: all of them, never only the first). Empty only on a full pass. Fails closed on anything
    missing, skipped, cancelled, neutral or unknown. A route set that cannot be read, a missing report
    and a report that does not validate leave nothing further to check."""
    if not isinstance(routes, list) or not routes:
        return ["the gate produced no route"]
    unknown = [r for r in routes if r not in REQUIREMENTS]
    if unknown:
        return [f"unknown route(s): {', '.join(map(str, unknown))[:200]}"]
    solution = [r for r in routes if r in JUDGE_JOB]
    if solution and len(routes) != 1:
        return ["a solution route cannot be combined with another route"]
    need: list[str] = []
    for r in routes:
        for j in REQUIREMENTS[r]:
            if j not in need:
                need.append(j)
    jobs = jobs if isinstance(jobs, dict) else {}
    reasons = [f"required job `{j}` is {jobs.get(j) if isinstance(jobs.get(j), str) else 'missing'}"
               for j in need if jobs.get(j) != "success"]
    if solution:
        job, runner = JUDGE_JOB[solution[0]]
        head_ok = isinstance(head_sha, str) and SHA40.fullmatch(head_sha) is not None
        file_ok = isinstance(gate_file_sha256, str) and SHA256_ID.fullmatch(gate_file_sha256) is not None
        if not head_ok:
            reasons.append("no head SHA to bind the verdict to")
        if not file_ok:
            reasons.append("the gate did not record the solution file hash")
        rep = (judge_reports or {}).get(job)
        if not isinstance(rep, dict):
            reasons.append(f"no judge report from `{job}`")
        elif o.validate(rep, "judge-output"):
            reasons.append(f"the `{job}` report does not validate against judge-output.schema.json")
        else:
            if rep.get("kind") != "pr-check" or rep.get("runner") != runner:
                reasons.append(f"the `{job}` report is not a {runner} pr-check")
            if head_ok and rep.get("head_sha") != head_sha:
                reasons.append(f"the `{job}` report judged another revision")
            if file_ok and rep.get("submission_sha256") != gate_file_sha256:
                reasons.append(f"the `{job}` report judged a different file")
            if rep.get("outcome") != "accepted":
                reasons.append(f"the judge outcome is {rep.get('outcome')}"
                               + (f" ({safe_code(rep.get('code'))})" if rep.get("code") else ""))
    return reasons


def verdict_decision(routes: list[str], jobs: dict[str, str], head_sha: str, gate_file_sha256: str | None,
                     judge_reports: dict | None = None) -> tuple[bool, str]:
    """True only if every requirement of the route(s) succeeded (verdict_reasons is empty); otherwise
    False and every reason, joined by VERDICT_SEP."""
    reasons = verdict_reasons(routes, jobs, head_sha, gate_file_sha256, judge_reports)
    if reasons:
        return False, VERDICT_SEP.join(reasons)
    return True, f"route {'+'.join(routes)}: every requirement passed on {head_sha}"


def _read_reports(d: Path | None) -> list[dict]:
    out = []
    if d and d.is_dir():
        for f in sorted(d.rglob("*.json")):
            if f.is_file() and not f.is_symlink():
                try:
                    out.append(o.load_untrusted_json(f.read_bytes(), MAX_REPORT_BYTES))
                except o.ContractError:
                    out.append({"invalid": True})
    return out


def _ancestor(api: GitHub, older: str, newer: str) -> bool:
    """True when `older` is `newer` or an ancestor of it (GET /compare). A 404 (a commit the repository
    does not have) is False; any other API error raises."""
    if older == newer:
        return True
    cmp_ = api.get_or_none(f"/compare/{older}...{newer}")
    return isinstance(cmp_, dict) and cmp_.get("status") in ("ahead", "identical") \
        and isinstance(cmp_.get("merge_base_commit"), dict) and cmp_["merge_base_commit"].get("sha") == older


def earlier_lean_report(api: GitHub, pr: int, head_sha: str, gate: dict, current_run: int | None,
                        default_branch: str = "main") -> dict | None:
    """RULES 6 and 12: on a non-judge label or a review event, a lean-judge success from an earlier
    check-pr run counts. This is the one cross-run read in the system, and it lives only here, never
    in a workflow step (W6 R11). `gate` is the current gate as its job exported it (SEC-01). A run
    counts only when every check holds:
      - it is a `pull_request` run of .github/workflows/check-pr.yml on the same head SHA (and, when
        the API lists its pull requests, one of them is this PR and its base branch is the default
        branch: RT-04);
      - its own `gate` artifact passed and names this PR number, head SHA, problem, path and file hash,
        and its base commit is the current gate's base or an ancestor of it (SEC-08, RT-04);
      - its `gate` and `lean-judge` jobs succeeded;
      - its `lean-reports` artifact holds exactly one report, an accepted opp-judge-lean/1 pr-check
        for this head SHA, problem, path and file hash.
    A run that fails a check is not used; with no run left the result is None and the verdict fails.
    Any API error raises (fails closed).

    SR5-02: anyone can add runs to a commit (a PR of their own from it), and each review starts this
    lookup, so it reads at most LEAN_LOOKUP_CALLS calls and examines only the newest LEAN_LOOKUP_RUNS
    candidate runs. The run listing keeps GitHub's 1,000-run cap (a ReadLimit, SR4-01). A report not
    found within them is None, and a read past the budget raises ReadLimit: both fail the verdict."""
    want = {"pr": pr, "head_sha": head_sha, "problem_id": gate.get("problem_id"), "path": gate.get("path"),
            "sha256": gate.get("sha256")}
    if not isinstance(pr, int) or any(not isinstance(v, (str, int)) for v in want.values()):
        return None
    base = gate.get("base_sha")
    if not isinstance(base, str) or not SHA40.fullmatch(base):
        return None
    prio = Priority(api)
    with call_budget(api, LEAN_LOOKUP_CALLS):
        for run in _newest_candidate_runs(prio.check_runs(head_sha), pr, current_run, default_branch):
            jobs = api.paginate(f"/actions/runs/{run['id']}/jobs", key="jobs")
            concl: dict[str, list] = {}
            for j in jobs:
                if isinstance(j, dict) and isinstance(j.get("name"), str):
                    name = "lean-judge" if j["name"].startswith("lean-judge / ") else j["name"]
                    concl.setdefault(name, []).append(j.get("conclusion"))
            if concl.get("gate") != ["success"] or not concl.get("lean-judge") \
                    or any(c != "success" for c in concl["lean-judge"]):
                continue
            arts: dict[str, list] = {}
            for art in api.paginate(f"/actions/runs/{run['id']}/artifacts", key="artifacts"):
                if isinstance(art, dict) and isinstance(art.get("name"), str):
                    arts.setdefault(art["name"], []).append(art)
            gate_docs = _artifact_json(api, arts.get("gate"), "gate.json")
            if len(gate_docs) != 1:
                continue
            g = gate_docs[0]
            if g.get("ok") is not True or g.get("routes") != ["solution-formal"] \
                    or any(g.get(k) != v for k, v in want.items()):
                continue
            g_base = g.get("base_sha")
            if not isinstance(g_base, str) or not SHA40.fullmatch(g_base) or not _ancestor(api, g_base, base):
                continue          # SEC-08: that run's tools and policy were not the current base or an ancestor
            reps = _artifact_json(api, arts.get("lean-reports"), None)
            if len(reps) != 1:
                continue
            rep = reps[0]
            if not o.validate(rep, "judge-output") and rep.get("head_sha") == head_sha \
                    and rep.get("submission_sha256") == want["sha256"] and rep.get("problem") == want["problem_id"] \
                    and rep.get("path") == want["path"] and rep.get("outcome") == "accepted" \
                    and rep.get("runner") == o.RUNNER_LEAN and rep.get("kind") == "pr-check":
                return rep
    return None


def _newest_candidate_runs(runs: list[dict], pr: int, current_run: int | None, default_branch: str) -> list[dict]:
    """SR5-02: the check-pr runs an earlier-run lookup may use, newest first, at most LEAN_LOOKUP_RUNS:
    never this run, never another PR's run, never a run judged against another upstream branch (RT-04)."""
    out = []
    for run in sorted(runs, key=lambda r: r["created_at"], reverse=True):
        if run["id"] == current_run or (run["prs"] and pr not in run["prs"]):
            continue
        if run["prs"] and run["pr_bases"].get(pr) != default_branch:
            continue          # RT-04: judged against another upstream branch
        out.append(run)
    return out[:LEAN_LOOKUP_RUNS]


def _artifact_json(api: GitHub, arts: list | None, name: str | None) -> list[dict]:
    """The JSON files of one unexpired artifact of this repository (exactly one by that name), or [].
    `name` picks one file at the archive root; None takes every .json file."""
    if not arts or len(arts) != 1 or arts[0].get("expired"):
        return []
    art = arts[0]
    aid = art.get("id")
    url = art.get("archive_download_url")
    if not isinstance(aid, int) or url != f"{api.base}/repos/{api.repo}/actions/artifacts/{aid}/zip":
        return []
    docs = _zip_reports(api.download(url), name)
    return [d for d in docs if isinstance(d, dict)]


def _zip_reports(blob: bytes, only: str | None = None) -> list[dict]:
    out = []
    try:
        zf = zipfile.ZipFile(io.BytesIO(blob))
    except zipfile.BadZipFile:
        return out
    for info in zf.infolist()[:100]:
        if info.is_dir() or not info.filename.endswith(".json") or info.file_size > MAX_REPORT_BYTES \
                or (only is not None and info.filename != only):
            continue
        try:
            out.append(o.load_untrusted_json(zf.read(info), MAX_REPORT_BYTES))
        except (o.ContractError, zipfile.BadZipFile, KeyError):
            out.append({"invalid": True})       # counted, so a corrupt file never leaves "exactly one"
    return out


def trusted_gate(needs: Any) -> tuple[dict | None, str]:
    """SEC-01: the gate's result as the gate job exported it (needs.gate.outputs, set by the workflow,
    never by a later job). Returns the gate.json-shaped fields, or None and why."""
    g = needs.get("gate") if isinstance(needs, dict) else None
    out = g.get("outputs") if isinstance(g, dict) else None
    if not isinstance(out, dict) or not out:
        return None, "the gate job exported no outputs"
    # GitHub leaves an output whose value is empty out of needs.<job>.outputs, so an absent key is the
    # empty string the gate wrote. SR4-05: that holds only where the gate writes an empty value
    # (GATE_OUTPUTS_SOLUTION off a passed solution route); any other absent or empty output is refused.
    # Only the gate job sets these outputs; the checks below and in verdict_decision fail closed on any
    # value a route needs that is empty.
    if any(k in out and not isinstance(out[k], str) for k in GATE_OUTPUTS):
        return None, "the gate job's outputs are malformed"
    missing = [k for k in GATE_OUTPUTS_REQUIRED if not out.get(k)]
    if missing:
        return None, f"the gate job's outputs are incomplete (no `{missing[0]}`)"
    out = {k: out.get(k, "") for k in GATE_OUTPUTS}
    try:
        routes = load_api_json(out["routes"].encode("utf-8"), 100_000)
    except CIError:
        routes = None
    if not isinstance(routes, list) or not all(isinstance(x, str) for x in routes) or out["ok"] not in ("true", "false"):
        return None, "the gate job's outputs are malformed"
    if out["ok"] == "true" and (out["route"] in JUDGE_JOB or any(r in JUDGE_JOB for r in routes)):
        missing = [k for k in GATE_OUTPUTS_SOLUTION if not out[k]]
        if missing:
            return None, f"the gate job's outputs are incomplete (no `{missing[0]}` on a solution route)"
    return {"route": out["route"], "routes": routes, "judge": out["judge"], "ok": out["ok"] == "true",
            "head_sha": out["head_sha"] or None, "base_sha": out["main_sha"] or None,
            "problem_id": out["problem_id"] or None, "path": out["path"] or None,
            "sha256": out["sha256"] or None}, ""


def cmd_verdict(a, env, api) -> int:
    ev = load_event(env)
    head_sha = ev.head_sha
    try:
        needs = load_api_json((env.get("OPP_NEEDS", "") or "null").encode("utf-8"), MAX_EVENT_BYTES)
    except CIError:
        needs = None
    jobs = {k: v.get("result") for k, v in needs.items() if isinstance(v, dict)} if isinstance(needs, dict) else {}
    gate, why_gate = trusted_gate(needs)
    artifact = None
    gf = Path(a.gate) / "gate.json"
    if gf.is_file() and not gf.is_symlink():
        try:
            artifact = o.load_untrusted_json(gf.read_bytes(), 1_000_000)
        except o.ContractError:
            artifact = None
    routes = gate["routes"] if gate else None
    file_sha = gate["sha256"] if gate else None
    reports: dict = {}
    # CONF4-03: every failing reason is collected and reported, never only the first
    extra: list[str] = []
    if gate is None:
        extra.append(why_gate)
    else:
        if not isinstance(artifact, dict):
            extra.append("no gate result")
        else:
            differ = [k for k in GATE_BOUND if artifact.get(k) != gate[k]]
            if differ:
                extra.append("the gate artifact differs from the gate job's outputs ("
                             + ", ".join(f"`{k}`" for k in differ) + ")")
        if gate["head_sha"] != head_sha:
            extra.append("the gate ran on another revision")
        if gate["ok"] is not True:
            extra.append("the gate failed")
    for job, sub in (("numeric-judge", "numeric-reports"), ("lean-judge", "lean-reports")):
        reps = _read_reports(Path(a.reports) / sub)
        if len(reps) == 1:
            reports[job] = reps[0]
        elif len(reps) > 1:
            extra.append(f"`{job}` produced {len(reps)} reports for one solution")
        if reports.get(job) is not None and gate is not None:
            if reports[job].get("problem") != gate["problem_id"] or reports[job].get("path") != gate["path"]:
                extra.append(f"the `{job}` report is for another problem or path")
    # SR5-02: the lookup is made only when nothing else already fails the verdict (the gate passed, its
    # job succeeded, no other reason), and within its budget; a lookup that stops fails the verdict.
    if gate is not None and gate["ok"] is True and not extra and jobs.get("gate") == "success" \
            and routes == ["solution-formal"] and jobs.get("lean-judge") == "skipped" \
            and ev.pr is not None and not is_judge_label(ev) \
            and (ev.name == "pull_request_review" or (ev.name == "pull_request" and ev.action == "labeled")):
        if api is None:
            raise CIError("the verdict needs the GitHub API to look up an earlier Lean judge run")
        try:
            rep = earlier_lean_report(api, ev.pr, head_sha, gate, int(env.get("GITHUB_RUN_ID", "0") or 0),
                                      ev.default_branch)
        except APIError as exc:
            rep = None
            extra.append(f"the lookup of an earlier `lean-judge` run stopped ({exc}), so no earlier run counts")
        if rep is not None:
            jobs["lean-judge"] = "success"
            reports["lean-judge"] = rep
    # Without trusted gate outputs there is no route to check, so its only reason is why_gate.
    reasons = verdict_reasons(routes, jobs, head_sha, file_sha, reports) if gate is not None else []
    reasons += extra
    ok = not reasons
    msg = VERDICT_SEP.join(reasons) if reasons else \
        f"route {'+'.join(routes)}: every requirement passed on {head_sha}"
    need = []
    for r in routes if isinstance(routes, list) else []:
        need += [j for j in REQUIREMENTS.get(r, ()) if j not in need]
    lines = ["## verdict", "", f"- head: `{head_sha}`",
             f"- route: `{md('+'.join(routes) if isinstance(routes, list) and routes else 'none')}`", "",
             "| required check | result |", "| --- | --- |"]
    lines += [f"| {md(j)} | {md(str(jobs.get(j, 'missing')))} |" for j in need] or ["| (none) | |"]
    if isinstance(artifact, dict) and isinstance(artifact.get("message"), str) and artifact["message"]:
        lines.append(f"\n- gate: {md(artifact['message'][:500])}")
    lines.append(f"\n**{'PASS' if ok else 'FAIL'}**: {md(msg)}")
    summary(env, lines)
    return 0 if ok else 1


# ---------------------------------------------------------------------------
# Route checks (check-pr jobs other than the judges)
# ---------------------------------------------------------------------------

def _changes_for(a, env) -> tuple[Event, dict, list[o.Change]]:
    ev = load_event(env)
    base, head = Path(a.base), Path(a.head)
    policy = o.load_path_policy(base)
    base_sha = ev.base_sha or v_sha40(git(head, "rev-parse", f"refs/remotes/origin/{ev.default_branch}").decode().strip())
    ev.base_sha = base_sha
    if git(base, "rev-parse", "HEAD").decode().strip() != base_sha:
        raise CIError("the trusted checkout is not the PR's base commit")
    return ev, policy, o.git_changes(head, base_sha, ev.head_sha)


def _report(env, title: str, ok_lines: list[str], errors: list[str]) -> int:
    lines = [f"## {title}", ""] + [f"- {md(x)}" for x in ok_lines] + [f"- FAIL: {md(x)}" for x in errors]
    lines.append(f"\n**{'PASS' if not errors else 'FAIL'}**")
    summary(env, lines)
    return 0 if not errors else 1


def _role_approval(api: GitHub | None, ev: Event, roster: dict, role: str, errors: list[str], what: str,
                   seen: dict | None = None) -> None:
    if ev.pr is None:
        errors.append(f"{what}: a manual run has no reviews; the PR's own run checks the {role} approval")
        return
    if api is None:
        errors.append("the approval check needs the GitHub API")
        return
    approved = head_approvals(api, ev, seen)
    if not any(role in roster_roles(roster, u) for u in approved):
        errors.append(f"{what} needs an approving review on this head commit from a roster reviewer with role `{role}`")


def problem_route_check(base: Path, head: Path, ev: Event, changes: list[o.Change], policy: dict,
                        api: GitHub | None, run_tests: bool = True, check_approvals: bool = True,
                        deadline: float | None = None) -> tuple[list[str], list[str], dict]:
    """RULES 6 problem route. The workflow runs it twice: once with the API token and no tests (the
    approvals), then without any token with the PR's family tests, so PR code never runs next to a token.
    Every family's tests share one `deadline` (default: PROBLEM_TESTS_BUDGET_S from now, SR4-04)."""
    deadline = time.monotonic() + PROBLEM_TESTS_BUDGET_S if deadline is None else deadline
    roster = load_roster(base)
    oks: list[str] = []
    errors: list[str] = []
    reverify: dict = {"results": [], "stale_references": []}
    families = sorted({c.path.split("/")[1] for c in changes if c.path.startswith("problems/") and c.path.count("/") >= 2})
    seen: dict = {}       # SR5 sweep: the reviews are read once, not once per family and role
    with tempfile.TemporaryDirectory() as td:
        tree = Path(td) / "head"
        tree.mkdir()
        if list_tree(head, ev.head_sha, "formal"):
            export_tree(head, ev.head_sha, ["formal"], tree, policy)
        for fam in families:
            if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", fam):
                errors.append("a family folder name is not a family id")
                continue
            entries = list_tree(head, ev.head_sha, f"problems/{fam}")
            on_base = (o.problem_dir(base, fam) / "problem.yaml").is_file()
            if not entries:
                errors.append(f"`{fam}`: a PR may not delete a family")
                continue
            bad = [p for _, _, _, p in entries
                   if (p.count("/") == 2 and p.split("/")[2] not in FAMILY_ROOT_FILES)
                   or (p.count("/") > 2 and p.split("/")[2] not in FAMILY_ROOT_DIRS)]
            if bad:
                errors.append(f"`{fam}`: the family root may hold only problem.yaml, statement.md, verifier.py or "
                              "Challenge.lean, schema.json, README.md and baselines/, tests/, starter/, solutions/")
                continue
            try:
                export_tree(head, ev.head_sha, [f"problems/{fam}"], tree, policy)
                new = o.load_problem(tree, fam)
                insts = o.instances(tree, fam)
                for i in insts:
                    o.spec_manifest(tree, i.problem_id)
                    o.load_baseline(tree, i.problem_id)
            except (o.ContractError, CIError, OSError, KeyError) as exc:
                errors.append(f"`{fam}`: specification does not validate: {str(exc)[:200]}")
                continue
            oks.append(f"`{fam}`: specification validates ({len(insts)} instance(s))")
            rel = f"problems/{fam}/problem.yaml"
            if any(c.path == rel and c.status != "D" for c in changes):
                # SR3-04: publication holds against the base's roster, DECISIONS and agent checks
                errors += [_one_line(e, 600) for e in publication.route_problems(base, rel, new)]
            if on_base:
                old = o.load_problem(base, fam)
                old_insts = {i.id: i for i in o.instances(base, fam)}
                new_insts = {i.id: i for i in insts}
                if old["track"] != new["track"]:
                    errors.append(f"`{fam}`: a family may not change track")
                    continue
                if old["track"] == "numeric":
                    gone = sorted(set(old_insts) - set(new_insts))
                    if gone:
                        errors.append(f"`{fam}`: a PR may not remove an instance ({', '.join(gone)})")
                    pairs = [(old_insts[i].problem_id, new_insts[i].problem_id) for i in sorted(new_insts) if i in old_insts]
                else:
                    pairs = [(next(iter(old_insts.values())).problem_id, insts[0].problem_id)]
                # E2E-02: an instance gets a new spec_id when any field of its hashed manifest changes
                # (RULES 2.3, statement_version included); `version` must increase when a hashed input
                # other than the version itself changes, and never decreases (that would bring back an
                # earlier statement_version, so an earlier spec_id)
                changed, inputs_changed = [], False
                for old_id, new_id in pairs:
                    m_old, _ = o.spec_manifest(base, old_id)
                    m_new, _ = o.spec_manifest(tree, new_id)
                    if any(m_old[k] != m_new[k] for k in ("inputs", "judge", "params", "env_id")):
                        inputs_changed = True
                    old_spec = o.sha256_id(o.canonical_json(m_old))
                    if old_spec != o.sha256_id(o.canonical_json(m_new)):
                        changed.append((old_id, old_spec))
                if inputs_changed and new["version"] <= old["version"]:
                    errors.append(f"`{fam}`: a hashed input (schema.json, verifier.py or Challenge.lean, the judge "
                                  f"block or instance params) changed, so `version` must increase (is {new['version']})")
                elif new["version"] < old["version"]:
                    errors.append(f"`{fam}`: `version` may not decrease (was {old['version']}, is {new['version']})")
                for old_id, old_spec in changed:
                    _reverify_entries(base, old_id, old_spec, reverify)
                oks.append(f"`{fam}`: {len(changed)} instance(s) get a new spec_id" if changed
                           else f"`{fam}`: no hashed input changed")
            if run_tests:
                tests = [p for _, _, _, p in entries if p.startswith(f"problems/{fam}/tests/") and p.endswith(".py")]
                if new["track"] == "numeric" and not tests:
                    errors.append(f"`{fam}`: a numeric family needs tests/ (valid, invalid, duplicate, close-but-distinct, near-threshold)")
                elif tests:
                    rc = _run_family_tests(head, fam, deadline)
                    if rc is None:
                        errors.append(f"`{fam}`: family tests stopped at the {PROBLEM_TESTS_BUDGET_S // 60}-minute "
                                      "budget of problem-tests (inside the job's limit)")
                    else:
                        (oks if rc == 0 else errors).append(f"`{fam}`: family tests exit {rc}")
            if check_approvals:
                for role in PROBLEM_ROLES[new["track"]]:
                    _role_approval(api, ev, roster, role, errors, f"`{fam}`", seen)
    return oks, errors, reverify


def _reverify_entries(base: Path, problem_id: str, old_spec: str, reverify: dict) -> None:
    inst = o.get_instance(base, problem_id)
    folder = o.problem_dir(base, inst.family) / "solutions" / inst.id      # n-XXXX, or v<n> for formal
    if folder.is_dir():
        for f in sorted(folder.rglob("*")):
            if f.is_file() and not f.is_symlink():
                reverify["results"].append({"problem": problem_id, "path": f.relative_to(base).as_posix(),
                                            "sha256": o.file_sha256_id(f), "old_spec_id": old_spec})
    try:
        bl = o.load_baseline(base, problem_id)
    except o.ContractError:
        bl = None
    if bl and bl.get("recomputed") and bl["recomputed"].get("spec_id") == old_spec:
        reverify["stale_references"].append({"problem": problem_id, "spec_id": old_spec})


def _run_family_tests(head: Path, family: str, deadline: float) -> int | None:
    """The PR's own family tests, in the PR's environment (a read-only job with no secrets), in their own
    process group until `deadline` (SR4-04: the whole group is killed there, not only `uv`). Returns
    the exit code, or None when the deadline stopped them or came before they started."""
    cmd = ["uv", "run", "--frozen", "pytest", "-q", "-p", "no:cacheprovider", f"problems/{family}/tests"]
    rc, _ = run_bounded(cmd, head, deadline)
    return rc


def cmd_problem_checks(a, env, api) -> int:
    ev, policy, changes = _changes_for(a, env)
    if not a.no_tests and (env.get("GH_TOKEN") or env.get("GITHUB_TOKEN")):
        raise CIError("the family tests run the PR's code: run them in a step without a token (--no-approvals)")
    deadline = time.monotonic() + PROBLEM_TESTS_BUDGET_S       # SR4-04: one budget for every family
    oks, errors, reverify = problem_route_check(Path(a.base), Path(a.head), ev, changes, policy, api,
                                                run_tests=not a.no_tests, check_approvals=not a.no_approvals,
                                                deadline=deadline)
    write_json(Path(a.out) / "reverify.json", reverify)
    lines = [f"re-verification list: {len(reverify['results'])} result(s), "
             f"{len(reverify['stale_references'])} reference(s) that become stale"]
    lines += [f"re-verify {r['problem']} {r['path']}" for r in reverify["results"][:100]]
    return _report(env, "problem checks", oks + lines, errors)


def formal_reverify(base: Path) -> dict:
    out = {"results": [], "stale_references": []}
    for fam in o.list_families(base):
        prob = o.load_problem(base, fam)
        if prob["track"] != "formal":
            continue
        pid = o.instances(base, fam)[0].problem_id
        _reverify_entries(base, pid, o.spec_id(base, pid), out)
    return out


# E2E-03: the formal-env route. The PR head's four environment files (RULES 2.2) are read from git
# objects as data and checked here, in trusted code that runs nothing from the PR, before any build.
# Every Lake package they may name: Physlib and its pinned upstream dependencies, at the URLs of
# formal/lake-manifest.json on main (2026-11-30). A package outside this map, at another URL, of another
# type or at a revision that is not a commit is refused; a new dependency comes here first, in a
# platform PR. The allowlist bounds the repository, not the commit: a 40-hex revision can name any
# commit GitHub serves under that URL, so the build job holds no token, no secret and no cache, and
# the `lean` reviewer checks the revisions (D-027).
FORMAL_PACKAGES = {
    "Physlib": "https://github.com/leanprover-community/physlib.git",
    "mathlib": "https://github.com/leanprover-community/mathlib4.git",
    "plausible": "https://github.com/leanprover-community/plausible",
    "LeanSearchClient": "https://github.com/leanprover-community/LeanSearchClient",
    "importGraph": "https://github.com/leanprover-community/import-graph",
    "proofwidgets": "https://github.com/leanprover-community/ProofWidgets4",
    "aesop": "https://github.com/leanprover-community/aesop",
    "Qq": "https://github.com/leanprover-community/quote4",
    "batteries": "https://github.com/leanprover-community/batteries",
    "Cli": "https://github.com/leanprover/lean4-cli",
}
FORMAL_ROOT_PACKAGE = "Physlib"              # the one `[[require]]` of formal/lakefile.toml
FORMAL_PROJECT = "OPPJudge"
FORMAL_LIBS = [{"name": "Challenge"}, {"name": "Solution"}]
FORMAL_ENV_LIMITS = {"formal/lean-toolchain": 200, "formal/lake-manifest.json": 1_000_000,
                     "formal/lakefile.toml": 64_000, "formal/comparator.json": 100_000}
MANIFEST_KEYS = {"version", "packagesDir", "packages", "name", "lakeDir", "fixedToolchain"}
PACKAGE_KEYS = {"url", "type", "subDir", "scope", "rev", "name", "manifestFile", "inputRev", "inherited", "configFile"}
PACKAGE_CONFIGS = ("lakefile.toml", "lakefile.lean")
STANDARD_AXIOMS = {"propext", "Quot.sound", "Classical.choice"}     # PRD Lean track
REF_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,99}")
LEAN_DECL = re.compile(r"[^\s\x00-\x1f\x7f\"`]{1,200}")
RUNNER_MACHINE = "x86_64"                     # the hosted runner the route builds on (ubuntu-24.04)


def _quote(x: Any, limit: int = 60) -> str:
    """A hostile value inside our own message: printable, one line, clipped (md() escapes it later)."""
    text = "".join(ch if ch.isprintable() else "?" for ch in str(x))
    return text if len(text) <= limit else text[: limit - 1] + "…"


def head_env_files(head: Path, head_sha: str) -> tuple[dict[str, bytes], list[str]]:
    """The four environment files at the PR head, read from git objects (never the working tree), each
    a regular blob under its size limit: ({path: bytes}, problems)."""
    files, problems = {}, []
    for rel in o.FORMAL_ENV_FILES:
        entry = tree_entry(head, head_sha, rel)
        if entry is None:
            problems.append(f"`{rel}` is missing at the head commit")
            continue
        mode, typ, oid = entry
        if typ != "blob" or mode != "100644":
            problems.append(f"`{rel}` must be a regular, non-executable file (no symbolic link or submodule)")
            continue
        try:
            files[rel] = read_blob(head, oid, FORMAL_ENV_LIMITS[rel])
        except o.ContractError as exc:
            problems.append(f"`{rel}`: {exc}")
    return files, problems


def formal_change_problems(changes: list[o.Change], policy: dict) -> list[str]:
    """The route's paths (path policy `formal-env`) may only be the four environment files, edited in
    place: the build stages exactly those, so any other file under formal/ (a lakefile.lean that Lake
    would prefer, a new module, a deletion) would merge unbuilt and unvalidated."""
    pattern = re.compile(next(r["pattern"] for r in policy["routes"] if r["id"] == "formal-env"))
    out = []
    for c in changes:
        for path in dict.fromkeys(p for p in (c.path, c.old_path) if p):
            if not pattern.match(path):
                continue
            if path not in o.FORMAL_ENV_FILES or c.status != "M" or c.mode != "100644":
                out.append(f"`{_quote(path, 120)}`: a formal/ PR may only edit the four environment files in place "
                           f"({', '.join(o.FORMAL_ENV_FILES)}); this change ({c.status}) is not one")
    return out


def _text(data: bytes, rel: str, problems: list[str]) -> str | None:
    if data.startswith(b"\xef\xbb\xbf"):
        problems.append(f"`{rel}` starts with a byte order mark")
        return None
    try:
        return data.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        problems.append(f"`{rel}` is not valid UTF-8")
        return None


def _toolchain_problems(data: bytes, problems: list[str]) -> str | None:
    import judge_lean as jl               # the trusted runner of this checkout: its release pins
    text = _text(data, "formal/lean-toolchain", problems)
    m = jl.TOOLCHAIN_RE.fullmatch(text) if text is not None else None
    if text is not None and not m:
        problems.append(f"`formal/lean-toolchain` must be an official release `leanprover/lean4:v<x.y.z>`, "
                        f"is `{_quote(text.strip())}`")
        return None
    if m is None:
        return None
    version = m.group("v")
    if RUNNER_MACHINE not in jl.LEAN_TARBALLS.get(version, {}):
        problems.append(f"Lean {version} has no pinned release tarball in tools/judge_lean.py on main "
                        "(LEAN_TARBALLS); add its sha256 in a platform PR first")
    return version


def _manifest_problems(data: bytes, problems: list[str]) -> dict[str, dict]:
    """Package name -> entry of a lake-manifest.json that names only allowlisted git commits."""
    try:
        man = o.load_untrusted_json(data, FORMAL_ENV_LIMITS["formal/lake-manifest.json"])
    except o.ContractError as exc:
        problems.append(f"`formal/lake-manifest.json` is not strict JSON: {exc}")
        return {}
    where = "`formal/lake-manifest.json`"
    if not isinstance(man, dict) or set(man) != MANIFEST_KEYS:
        problems.append(f"{where} must hold exactly the keys {', '.join(sorted(MANIFEST_KEYS))}")
        return {}
    if not (isinstance(man["version"], str) and re.fullmatch(r"[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}", man["version"])):
        problems.append(f"{where}: `version` must be a manifest version such as 1.3.0")
    for key, want in (("packagesDir", ".lake/packages"), ("lakeDir", ".lake"), ("name", FORMAL_PROJECT),
                      ("fixedToolchain", False)):
        if man[key] != want or type(man[key]) is not type(want):
            problems.append(f"{where}: `{key}` must be {json.dumps(want)}")
    pkgs = man["packages"]
    if not isinstance(pkgs, list) or not 1 <= len(pkgs) <= 100:
        problems.append(f"{where}: `packages` must be a list of 1 to 100 packages (each on the allowlist, once)")
        return {}
    out: dict[str, dict] = {}
    for n, p in enumerate(pkgs):
        if not isinstance(p, dict) or set(p) != PACKAGE_KEYS:
            problems.append(f"{where}: package {n} must hold exactly the keys {', '.join(sorted(PACKAGE_KEYS))} "
                            "(a git package; path packages are not allowed)")
            continue
        name = p["name"]
        if not isinstance(name, str) or name not in FORMAL_PACKAGES:
            problems.append(f"{where}: package `{_quote(name)}` is not on the allowlist (Physlib and its pinned "
                            "dependencies); a new package is added to tools/ci.py FORMAL_PACKAGES in a platform PR")
            continue
        if name in out:
            problems.append(f"{where}: package `{name}` is listed twice")
            continue
        bad = []
        if p["type"] != "git":
            bad.append("`type` must be git")
        if p["url"] != FORMAL_PACKAGES[name]:
            bad.append(f"`url` must be {FORMAL_PACKAGES[name]}, is `{_quote(p['url'])}`")
        if not (isinstance(p["rev"], str) and SHA40.fullmatch(p["rev"])):
            bad.append(f"`rev` must be a 40-hex commit id, is `{_quote(p['rev'])}`")
        if p["subDir"] is not None:
            bad.append("`subDir` must be null")
        if not (isinstance(p["scope"], str) and re.fullmatch(r"[A-Za-z0-9_-]{0,64}", p["scope"])):
            bad.append("`scope` must be a plain name")
        if p["manifestFile"] != "lake-manifest.json":
            bad.append("`manifestFile` must be lake-manifest.json")
        if p["configFile"] not in PACKAGE_CONFIGS:
            bad.append(f"`configFile` must be one of {', '.join(PACKAGE_CONFIGS)}")
        if not (isinstance(p["inputRev"], str) and REF_NAME.fullmatch(p["inputRev"])):
            bad.append("`inputRev` must be a plain ref name")
        if not isinstance(p["inherited"], bool) or p["inherited"] != (name != FORMAL_ROOT_PACKAGE):
            bad.append(f"`inherited` must be {'false' if name == FORMAL_ROOT_PACKAGE else 'true'}")
        for b in bad:
            problems.append(f"{where}: package `{name}`: {b}")
        out[name] = p
    if FORMAL_ROOT_PACKAGE not in out and not any(FORMAL_ROOT_PACKAGE in x for x in problems):
        problems.append(f"{where} must list {FORMAL_ROOT_PACKAGE}")
    return out


def _lakefile_problems(data: bytes, pkgs: dict[str, dict], problems: list[str]) -> None:
    where = "`formal/lakefile.toml`"
    text = _text(data, "formal/lakefile.toml", problems)
    if text is None:
        return
    try:
        doc = tomllib.loads(text)
    except (tomllib.TOMLDecodeError, RecursionError) as exc:
        problems.append(f"{where} is not valid TOML: {_quote(exc, 120)}")
        return
    root = pkgs.get(FORMAL_ROOT_PACKAGE)
    req = doc.get("require")
    rev = req[0].get("rev") if isinstance(req, list) and len(req) == 1 and isinstance(req[0], dict) else None
    want = {"name": FORMAL_PROJECT, "require": [{"name": FORMAL_ROOT_PACKAGE, "git": FORMAL_PACKAGES[FORMAL_ROOT_PACKAGE],
                                                 "rev": rev}], "lean_lib": FORMAL_LIBS}
    if doc != want or not (isinstance(rev, str) and SHA40.fullmatch(rev)):
        problems.append(f"{where} may change only comments and the {FORMAL_ROOT_PACKAGE} `rev` (a 40-hex commit): "
                        f"name {FORMAL_PROJECT}, one [[require]] of {FORMAL_ROOT_PACKAGE} at "
                        f"{FORMAL_PACKAGES[FORMAL_ROOT_PACKAGE]}, and the libraries Challenge and Solution")
    elif root is not None and not (rev == root["rev"] == root["inputRev"]):
        problems.append(f"{where}: the {FORMAL_ROOT_PACKAGE} `rev` must equal its `rev` and `inputRev` in "
                        "formal/lake-manifest.json")


def _comparator_problems(data: bytes, problems: list[str]) -> None:
    import lean_project as lp
    where = "`formal/comparator.json`"
    try:
        tmpl = o.load_untrusted_json(data, FORMAL_ENV_LIMITS["formal/comparator.json"])
    except o.ContractError as exc:
        problems.append(f"{where} is not strict JSON: {exc}")
        return
    why = lp.template_problem(tmpl)
    if why is None and set(tmpl) != lp.TEMPLATE_KEYS:
        why = f"{where} must hold exactly the keys {', '.join(sorted(lp.TEMPLATE_KEYS))}"
    if why:
        problems.append(why)
        return
    names, axioms = tmpl["theorem_names"], tmpl["permitted_axioms"]
    if not (isinstance(names, list) and 1 <= len(names) <= 50 and all(isinstance(x, str) and LEAN_DECL.fullmatch(x)
                                                                      for x in names)):
        problems.append(f"{where}: `theorem_names` must list 1 to 50 declaration names")
    if not (isinstance(axioms, list) and len(set(map(str, axioms))) == len(axioms)
            and all(isinstance(x, str) and x in STANDARD_AXIOMS for x in axioms)):
        problems.append(f"{where}: `permitted_axioms` may list only {', '.join(sorted(STANDARD_AXIOMS))}, once each")


def formal_env_problems(files: dict[str, bytes]) -> tuple[list[str], dict]:
    """E2E-03: why the PR head's environment files cannot be built, checked as data before any build
    ([] when they may be), and what they pin: {"lean": version, "packages": {name: rev}}."""
    problems: list[str] = []
    pins: dict = {"lean": None, "packages": {}}
    if "formal/lean-toolchain" in files:
        pins["lean"] = _toolchain_problems(files["formal/lean-toolchain"], problems)
    pkgs = _manifest_problems(files["formal/lake-manifest.json"], problems) \
        if "formal/lake-manifest.json" in files else {}
    pins["packages"] = {k: v["rev"] for k, v in pkgs.items() if isinstance(v.get("rev"), str)}
    if "formal/lakefile.toml" in files:
        _lakefile_problems(files["formal/lakefile.toml"], pkgs, problems)
    if "formal/comparator.json" in files:
        _comparator_problems(files["formal/comparator.json"], problems)
    return problems, pins


def _base_pins(base: Path) -> dict:
    files = {rel: (base / rel).read_bytes() for rel in o.FORMAL_ENV_FILES if (base / rel).is_file()}
    try:
        return formal_env_problems(files)[1]
    except (OSError, o.ContractError):
        return {"lean": None, "packages": {}}


def install_env(files: dict[str, bytes], dest: Path) -> list[str]:
    """Write the validated environment files over the trusted checkout's formal/ (the build job's
    project): the judge code and the fixtures stay main's. Only these four files come from the PR."""
    if not dest.is_dir() or dest.is_symlink() or (dest / ".lake").exists():
        raise CIError("the trusted checkout has no clean formal/ to stage the environment into")
    for rel, data in files.items():
        target = dest / Path(rel).name
        if target.is_symlink():
            raise CIError(f"{rel}: the trusted checkout holds a symbolic link")
        target.write_bytes(data)
    return [f"staged {rel} ({len(data)} bytes, {o.sha256_id(data)[:19]}…)" for rel, data in sorted(files.items())]


def cmd_formal_env_checks(a, env, api) -> int:
    """E2E-03 (PRD L592, RULES 6). Two jobs run this (SEC-01): `formal-env-approvals` with the token and
    no PR content (validation, re-verification list, the `lean` approval), and `formal-env-checks`
    without any token (--no-approvals --install-env: validation, then the validated files are staged
    over the base checkout's formal/ for the build and the judge fixtures that follow in that job)."""
    if a.install_env and (env.get("GH_TOKEN") or env.get("GITHUB_TOKEN")):
        raise CIError("the environment build runs PR-named code: stage it in a job without a token (--no-approvals)")
    if a.install_env and not a.no_approvals:
        raise CIError("--install-env is for the build job, which checks no approval (--no-approvals)")
    ev, policy, changes = _changes_for(a, env)
    base, head = Path(a.base), Path(a.head)
    roster = load_roster(base)
    errors: list[str] = []
    oks = [f"changed under formal/: {_quote(', '.join(c.path for c in changes if c.path.startswith('formal/')), 600)}"]
    problems = formal_change_problems(changes, policy)
    files, more = head_env_files(head, ev.head_sha)
    problems += more
    if not problems:
        more, pins = formal_env_problems(files)
        problems += more
    errors += problems
    if not problems:
        was = _base_pins(base)
        oks.append(f"environment files at {ev.head_sha[:12]} validate as data: Lean {pins['lean']} (pinned release "
                   f"tarball), {len(pins['packages'])} package(s) on the allowlist, each at a commit")
        if was["lean"] != pins["lean"]:
            oks.append(f"Lean {was['lean']} -> {pins['lean']}")
        for name in sorted(set(was["packages"]) | set(pins["packages"])):
            old, new = was["packages"].get(name), pins["packages"].get(name)
            if old != new:
                oks.append(f"{name}: {old[:12] if old else 'absent'} -> {new[:12] if new else 'removed'}")
    reverify = formal_reverify(base)
    write_json(Path(a.out) / "reverify.json", reverify)
    oks.append(f"re-verification list: every formal result ({len(reverify['results'])}), because env_id changes")
    oks += [f"re-verify {r['problem']} {r['path']}" for r in reverify["results"][:100]]
    if a.install_env and not problems:
        oks += install_env(files, base / "formal")
    if not a.no_approvals:
        _role_approval(api, ev, roster, "lean", errors, "a formal/ change")
    return _report(env, "formal-env checks", oks, errors)


def catalog_checker():
    """tools/dev/catalog_check.py of this trusted checkout (never the PR head's copy), loaded once."""
    mod = sys.modules.get("catalog_check")
    if mod is None or Path(getattr(mod, "__file__", "") or "").resolve() != CATALOG_CHECKER.resolve():
        spec = importlib.util.spec_from_file_location("catalog_check", CATALOG_CHECKER)
        if spec is None or spec.loader is None:
            raise CIError("cannot load tools/dev/catalog_check.py")
        mod = importlib.util.module_from_spec(spec)
        sys.modules["catalog_check"] = mod
        spec.loader.exec_module(mod)
    return mod


def export_catalog(head: Path, commit: str, dest: Path, max_entry_bytes: int, max_files: int) -> None:
    """Write catalog/ of `commit` into `dest`, from git objects, in the shape the catalog checker
    reads: one level of entries. A nested path becomes an empty folder, a symbolic link a dangling
    link and a submodule an empty folder, so the checker itself refuses each one; no link target is
    followed. A blob over the size cap becomes a sparse file of its size, which the checker refuses
    by size without reading it."""
    dest.mkdir(parents=True)
    names = 0
    for mode, typ, oid, path in list_tree(head, commit, "catalog"):
        name, nested, _ = path[len("catalog/"):].partition("/")
        if not name or name in (".", "..") or "\0" in name:
            raise CIError("a catalog path has an empty, `.` or `..` segment")
        target = dest / name
        if target.exists() or target.is_symlink():
            continue                      # a further path in the same nested folder
        names += 1
        if names > max_files + 1:
            break                         # enough for the checker's own "more than N files" refusal
        if nested or mode == "160000" or typ != "blob":
            target.mkdir()
        elif mode == "120000":
            os.symlink("opp-catalog-link-not-followed", target)
        else:
            size = int(git(head, "cat-file", "-s", oid).strip())
            with open(target, "xb") as fh:
                if size > max_entry_bytes:
                    fh.truncate(size)
                else:
                    fh.write(git(head, "cat-file", "blob", oid))


def _one_line(text: str, limit: int = 300) -> str:
    """A checker message (it can quote contributor text) as one capped line of printable ASCII."""
    s = "".join(ch if " " <= ch <= "~" else "?" for ch in str(text))
    return s if len(s) <= limit else s[: limit - 3] + "..."


def catalog_route_check(base: Path, head: Path, ev: Event, changes: list[o.Change],
                        policy: dict) -> tuple[list[str], list[str]]:
    """Run tools/dev/catalog_check.py's offline checks over the whole catalog/ of the PR head, so the
    route is never weaker than the checker. Any finding fails the route, also one in a file the PR
    did not touch. A changed entry with `state: published` must also hold as published against the
    base checkout's roster, DECISIONS and agent checks (SR3-04, D-040 b-d: tools/publication.py), so a
    PR cannot add the decision or the check that backs its own publication."""
    checker = catalog_checker()
    oks: list[str] = []
    changed = sorted({c.path for c in changes if c.path.startswith("catalog/") and c.status != "D"})
    with tempfile.TemporaryDirectory(prefix="opp-catalog-") as tmp:
        folder = Path(tmp) / "catalog"
        export_catalog(head, ev.head_sha, folder, checker.MAX_ENTRY_BYTES, checker.MAX_FILES)
        rep = checker.check_catalog(folder, login_pattern=policy["login_pattern"])
    errors = [_one_line(e) for e in rep.errors]
    for path in changed:
        doc = rep.entries.get(path[len("catalog/"):])      # a valid entry only; the checker names the rest
        errors += [_one_line(e, 600) for e in publication.route_problems(base, path, doc)]
    oks.append(f"catalog check (tools/dev/catalog_check.py): {len(rep.entries)} entries valid, "
               f"{len(rep.errors)} findings")
    oks += [_one_line(line) for line in rep.oks if any(line.startswith(p + ": ") for p in changed)]
    for c in changes:
        if c.path.startswith("catalog/") and c.status == "D":
            oks.append(f"{_one_line(c.path)}: removed")
    return oks, errors


def cmd_catalog_checks(a, env, api) -> int:
    ev, policy, changes = _changes_for(a, env)
    oks, errors = catalog_route_check(Path(a.base), Path(a.head), ev, changes, policy)
    return _report(env, "catalog checks", oks, errors)


DECISION_PATH = re.compile(r"decisions/(?P<family>[a-z0-9][a-z0-9-]{0,62})/(?P<instance>[a-z0-9][a-z0-9-]{0,62})/"
                           r"(?P<name>[0-9a-f]{64}|instance)\.yaml")


def decision_route_check(base: Path, head: Path, ev: Event, changes: list[o.Change], policy: dict,
                         api: GitHub | None, records_ref: str = "refs/remotes/origin/records") -> tuple[list[str], list[str]]:
    roster = load_roster(base)
    oks, errors = [], []
    reviewers: dict[str, set[str]] = {}
    for c in changes:
        if not c.path.startswith("decisions/"):
            continue
        if c.status != "A" and c.status != "M":
            errors.append(f"{c.path}: a decision file is never deleted, renamed or retyped")
            continue
        m = DECISION_PATH.fullmatch(c.path)
        if not m:
            errors.append(f"{c.path}: decision files live at decisions/<family>/<instance>/<submission hex>.yaml or instance.yaml")
            continue
        entry = tree_entry(head, ev.head_sha, c.path)
        if entry is None or entry[0] not in ("100644", "100755"):
            errors.append(f"{c.path}: {policy['messages']['symlink']}")
            continue
        try:
            doc = o.load_yaml_text(read_blob(head, entry[2], 1_000_000).decode("utf-8"), c.path)
        except (o.ContractError, UnicodeDecodeError) as exc:
            errors.append(f"{c.path}: {str(exc)[:200]}")
            continue
        errs = o.validate(doc, "decision")
        if errs:
            errors.append(f"{c.path}: decision schema: " + ", ".join(sorted({e.split(':', 1)[0] for e in errs})[:5]))
            continue
        pid = f"{m['family']}/{m['instance']}"
        want_sub = None if m["name"] == "instance" else "sha256:" + m["name"]
        if doc["problem"] != pid or doc["submission_sha256"] != want_sub:
            errors.append(f"{c.path}: the file's problem and submission_sha256 must match its path")
            continue
        old_entries: list = []
        base_file = base / c.path
        if base_file.is_file():
            try:
                old_entries = o.load_yaml(base_file)["entries"]
            except (o.ContractError, KeyError, TypeError):
                errors.append(f"{c.path}: the version on main does not parse")
                continue
        if doc["entries"][:len(old_entries)] != old_entries:
            errors.append(f"{c.path}: entries are append-only; the entries on main must be an exact prefix")
            continue
        new_entries = doc["entries"][len(old_entries):]
        try:
            o.get_instance(base, pid)
        except (o.ContractError, OSError):
            errors.append(f"{c.path}: {pid} does not exist on main")
            continue
        if want_sub is not None:
            paths = _paths_with_hash(base, pid, want_sub)
            if not paths:
                errors.append(f"{c.path}: no solution file on main has that sha256")
                continue
            bad_path = [e for e in new_entries if e.get("path") is not None and e["path"] not in paths]
            if bad_path:
                errors.append(f"{c.path}: an entry names a path that does not hold that submission")
                continue
            rec_dir = f"records/{m['family']}/{m['instance']}/{m['name']}"
            has_ref = git(head, "rev-parse", "--verify", "--quiet", records_ref, check=False).strip()
            names = git(head, "ls-tree", "--name-only", records_ref, "--", rec_dir + "/", check=False).decode() \
                if has_ref else ""
            recorded = {p for p in paths if any(n.endswith(f".{o.sha256_hex(p.encode('utf-8'))[:12]}.json")
                                                for n in names.split())}
            if not recorded:
                errors.append(f"{c.path}: no record for that submission exists on `records`")
                continue
            # RULES 3.3/6: a path-bound entry references the result at that path, so that path needs a record
            # of its own; an entry with `path: null` references the submission, which has one
            unrecorded = sorted({e["path"] for e in new_entries if e.get("path") is not None} - recorded)
            if unrecorded:
                errors.append(f"{c.path}: an entry names {unrecorded[0]}, which has no record on `records`")
                continue
            for p in paths:
                oks.append(f"{c.path}: after this PR, {p} is {'revoked' if o.is_revoked(doc['entries'], p) else 'not revoked'}")
        for e in new_entries:
            role = (roster.get("decision_roles") or {}).get(e["kind"])
            if role is None or role not in roster_roles(roster, e["reviewer"]):
                errors.append(f"{c.path}: reviewer of a `{e['kind']}` entry must be on the roster with role `{role}`")
                continue
            reviewers.setdefault(e["reviewer"], set()).add(e["kind"])
        oks.append(f"{c.path}: valid, append-only ({len(new_entries)} new entr{'y' if len(new_entries) == 1 else 'ies'})")
    if reviewers:
        if ev.pr is None or api is None:
            errors.append("named reviewers' approvals can only be checked on a pull request")
        else:
            approved = {u.casefold() for u in head_approvals(api, ev)}
            for r in sorted(reviewers):
                if r.casefold() not in approved:
                    errors.append(f"reviewer `{r}` named in a new entry has not approved this head commit")
                else:
                    oks.append(f"reviewer `{r}` approved this head commit")
    return oks, errors


def _paths_with_hash(base: Path, problem_id: str, sha: str) -> list[str]:
    inst = o.get_instance(base, problem_id)
    folder = o.problem_dir(base, inst.family) / "solutions" / inst.id
    out = []
    if folder.is_dir():
        for f in sorted(folder.rglob("*")):
            if f.is_file() and not f.is_symlink() and o.file_sha256_id(f) == sha:
                out.append(f.relative_to(base).as_posix())
    return out


def cmd_decision_checks(a, env, api) -> int:
    ev, policy, changes = _changes_for(a, env)
    oks, errors = decision_route_check(Path(a.base), Path(a.head), ev, changes, policy, api)
    return _report(env, "decision checks", oks, errors)


REPO_NAME = re.compile(r"[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}")
# D-035: the tests that need Bubblewrap on the host. platform-checks deselects exactly these (the hosted
# runner has none); accept C2 and N5 run them on a host that has it. This list is read from main's
# ci.py and any other test marked `host_sandbox` fails the job, so the mark cannot drift onto further
# tests unnoticed. It is a drift guard, not a boundary: the PR controls its own tests, conftest and
# addopts, and the code owner's review is what covers those.
HOST_SANDBOX_MARK = "host_sandbox"
HOST_SANDBOX_TESTS = frozenset({
    "tests/cli/test_c2_lean_sandbox.py::test_sandboxed_lean_verify_passes_the_probe_and_hands_over_to_the_lean_judge",
    "tests/judge/test_purity_sandbox.py::test_verifier_runs_with_network_off_and_read_only_filesystem_and_writes_nothing",
})
HOST_SANDBOX_NOTE = "not run here; run by accept C2 and N5 on a host with Bubblewrap"


# E2E-01: platform-checks runs the PR's whole suite, and the site and landing tests drive Playwright's
# headless Chromium, which a hosted runner lacks (a missing browser fails those tests, never skips
# them). `browser-setup` installs it in its own step, from main's ci.py, before any PR code runs: the
# Playwright the tests pin, resolved no newer than the verifiers' date, with no uv configuration read
# from any checkout, and the system libraries Chromium needs (`--with-deps`: apt through sudo on the
# runner). The job holds no token and saves no cache; the browser lands in the runner's home.
PLAYWRIGHT_VERSION = "1.64.1"
BROWSER_EXCLUDE_NEWER = "2026-11-01T00:00:00Z"


def browser_setup_command(with_deps: bool = True) -> list[str]:
    return (["uv", "run", "--no-project", "--no-config", "--exclude-newer", BROWSER_EXCLUDE_NEWER,
             "--with", f"playwright=={PLAYWRIGHT_VERSION}", "playwright", "install"]
            + (["--with-deps"] if with_deps else []) + ["chromium"])


def browser_setup(with_deps: bool = True) -> int | None:
    """The install, through run_bounded under its own BROWSER_SETUP_BUDGET_S (SR4-04). Returns the exit
    code, or None when the budget stopped it."""
    rc, _ = run_bounded(browser_setup_command(with_deps), Path.cwd(), time.monotonic() + BROWSER_SETUP_BUDGET_S)
    return rc


def cmd_browser_setup(a, env, api) -> int:
    rc = browser_setup()
    if rc == 0:
        return _report(env, "browser setup", [f"Playwright {PLAYWRIGHT_VERSION} Chromium and its system libraries "
                                              "installed"], [])
    why = (f"stopped at the {BROWSER_SETUP_BUDGET_S // 60}-minute budget of browser-setup (inside the "
           "platform-checks job's limit)") if rc is None else f"exit {rc}"
    return _report(env, "browser setup", [], [f"playwright install: {why}"])


def empty_pending_snapshot(repo_name: str, fetched_at: str) -> dict:
    """pending.json with no PR, for a site build that must not call the API (platform-checks holds no
    token): the repository comes from GITHUB_REPOSITORY, validated."""
    if not REPO_NAME.fullmatch(repo_name or ""):
        raise CIError("GITHUB_REPOSITORY is not owner/name")
    doc = {"contract": o.CONTRACT_PENDING, "repo": repo_name, "fetched_at": v_utc(fetched_at), "prs": []}
    errs = o.validate(doc, "pending")
    if errs:
        raise CIError(f"pending.json would not validate: {errs[0][:200]}")
    return doc


def collected_ids(stdout: str) -> list[str]:
    """The node ids `pytest --collect-only -q` prints (one per line), without parameters."""
    out = []
    for line in stdout.splitlines():
        node = line.strip().split("[", 1)[0]
        if "::" in node and " " not in node and len(node) <= 400:
            out.append(node)
    return sorted(set(out))


# platform-checks runs inside check-pr.yml's 60-minute job. Every step shares one budget below that limit,
# so a slow or stuck step ends with a FAIL line and the job keeps its log (E2E-06: run 46422692427 hit the
# job limit and GitHub kept no log at all). SR4-04: the browser setup step before it has a budget of its
# own, and the two together leave 10 minutes of the job's 60 for the checkouts, setup-uv and uv's start
# (tests/ci/test_platform_checks.py reads the limit from check-pr.yml). The PR suite takes about 12.5
# minutes on 2 CPUs. problem-tests runs every family's tests under one budget inside its 45-minute job.
BROWSER_SETUP_BUDGET_S = 10 * 60
PLATFORM_BUDGET_S = 40 * 60
PROBLEM_TESTS_BUDGET_S = 35 * 60
PLATFORM_TEST_STALL_S = 600       # pytest's faulthandler prints every thread's stack when one test runs this long
RUN_KILL_WAIT_S = 10              # SR4-03: how long run_bounded waits for a killed process group to be reaped


def platform_deadline() -> float:
    return time.monotonic() + PLATFORM_BUDGET_S


def run_bounded(cmd: list[str], cwd: Path, deadline: float, capture: bool = False,
                env: dict | None = None) -> tuple[int | None, bytes]:
    """Run cmd in its own process group, stdin closed. At the deadline the whole group is killed (uv,
    pytest and whatever they started), so nothing is left holding the job's output. Returns (exit code,
    or None when the deadline stopped it; captured stdout).

    SR4-03: the capture goes to a temporary file, never a pipe, and every wait has a timeout. A process
    that left the group (setsid) is not killed with it and may still hold the output; reading a pipe
    would wait for that process to exit, and reading a file does not."""
    left = deadline - time.monotonic()
    if left <= 0:
        return None, b""
    with tempfile.TemporaryFile() as out:
        p = subprocess.Popen(cmd, cwd=cwd, stdin=subprocess.DEVNULL, stdout=out if capture else None,
                             env=env, start_new_session=True)
        try:
            rc: int | None = p.wait(timeout=left)
        except subprocess.TimeoutExpired:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(p.pid, signal.SIGKILL)
            with contextlib.suppress(subprocess.TimeoutExpired):
                p.wait(timeout=RUN_KILL_WAIT_S)
            rc = None
        if not capture:
            return rc, b""
        out.seek(0)
        return rc, out.read()


def _stopped(what: str) -> str:
    return (f"{what}: stopped at the {PLATFORM_BUDGET_S // 60}-minute budget of platform-checks (inside the "
            f"job's limit); a test that ran over {PLATFORM_TEST_STALL_S} s has every thread's stack in the log")


def _disk_free(path: Path) -> str:
    try:
        return f"{shutil.disk_usage(path).free / 1e9:.1f} GB"
    except OSError:
        return "unknown"


def platform_tests(head: Path, deadline: float | None = None) -> tuple[list[str], list[str]]:
    """Run the PR's unit tests without the host-sandbox ones (D-035), with every result in the log
    (`-rA`), within the platform-checks budget. Returns (ok lines, error lines) for the summary."""
    deadline = platform_deadline() if deadline is None else deadline
    oks, errors = [], []
    rc, out = run_bounded(["uv", "run", "--frozen", "pytest", "--collect-only", "-m", HOST_SANDBOX_MARK,
                           "-p", "no:cacheprovider"], head, deadline, capture=True)
    if rc is None:
        errors.append(_stopped("collecting the host-sandbox tests"))
        return oks, errors
    if rc not in (0, 5):          # 5: nothing carries the mark
        errors.append(f"collecting the host-sandbox tests: exit {rc}")
        return oks, errors
    ids = collected_ids(out.decode(errors="replace"))
    extra = [i for i in ids if i not in HOST_SANDBOX_TESTS]
    if extra:
        errors.append(f"tests marked `{HOST_SANDBOX_MARK}` that main does not list (ci.py HOST_SANDBOX_TESTS): "
                      + ", ".join(extra[:20]))
    for i in ids:
        print(f"deselected ({HOST_SANDBOX_NOTE}): {i}")
    free = _disk_free(Path(tempfile.gettempdir()))
    rc, _ = run_bounded(["uv", "run", "--frozen", "pytest", "-m", f"not {HOST_SANDBOX_MARK}", "-rA",
                         "-p", "no:cacheprovider", "-o", f"faulthandler_timeout={PLATFORM_TEST_STALL_S}"],
                        head, deadline)
    oks.append(f"disk free for the tests' files: {free} before, {_disk_free(Path(tempfile.gettempdir()))} after")
    if rc is None:
        errors.append(_stopped("unit tests"))
    else:
        (oks if rc == 0 else errors).append(f"unit tests: exit {rc}")
    oks += [f"{i}: {HOST_SANDBOX_NOTE}" for i in ids if i in HOST_SANDBOX_TESTS]
    return oks, errors


def platform_site_build(head: Path, repo_name: str, fetched_at: str, deadline: float | None = None) -> int:
    """The smoke site build of platform-checks: an empty records history and an empty pending snapshot,
    passed the way build-deploy passes the real one. Never published. Returns the exit code (124 when
    the platform-checks budget stopped it)."""
    deadline = platform_deadline() if deadline is None else deadline
    with tempfile.TemporaryDirectory() as td:
        idx, site, rec, snap = Path(td) / "index", Path(td) / "site", Path(td) / "records", Path(td) / "pending.json"
        write_json(snap, empty_pending_snapshot(repo_name, fetched_at))
        rec.mkdir()
        git(rec, "init", "-q")
        git(rec, "-c", f"user.name={BOT_NAME}", "-c", f"user.email={BOT_EMAIL}", "commit", "-q",
            "--allow-empty", "-m", "empty records for the platform site build")
        rc, _ = run_bounded(["uv", "run", "tools/build_index.py", "--main", ".", "--records", str(rec),
                             "--out", str(idx), "--pending", str(snap)], head, deadline)
        if rc != 0:
            return 124 if rc is None else rc
        shutil.copyfile(snap, idx / "pending.json")      # build_site reads it next to the index, as in build-deploy
        rc, _ = run_bounded(["uv", "run", "tools/build_site.py", "--main", ".", "--index", str(idx), "--out",
                             str(site)], head, deadline)
        return 124 if rc is None else rc


def cmd_platform_checks(a, env, api) -> int:
    """Lint (byte-compile, W6 scan of the PR's workflows with main's scanner), the PR's unit tests
    (without the host-sandbox ones, D-035), and a site build. Runs the PR's code in a read-only job
    that holds no secret, and calls no API."""
    base, head = Path(a.base), Path(a.head)
    if not a.no_tests and (env.get("GH_TOKEN") or env.get("GITHUB_TOKEN")):
        raise CIError("platform checks run the PR's code: run them in a step without a token")
    oks, errors = [], []
    deadline = platform_deadline()
    dirs = [d for d in ("tools", "tests") if (head / d).is_dir()]
    with tempfile.TemporaryDirectory() as td:
        rc, _ = run_bounded([sys.executable, "-m", "compileall", "-q", *dirs], head, deadline, capture=True,
                            env={**os.environ, "PYTHONPYCACHEPREFIX": td})
    what = f"byte-compile {', '.join(dirs) or 'nothing'}"
    (oks if rc == 0 else errors).append(_stopped(what) if rc is None else f"{what}: exit {rc}")
    scanner = base / "tools" / "dev" / "checks" / "w6.py"
    if (head / ".github" / "workflows").is_dir():
        rc, out = run_bounded(["uv", "run", str(scanner), str(head / ".github" / "workflows")], Path.cwd(), deadline,
                              capture=True)
        what = "W6 scan of the PR's workflows (main's scanner)"
        (oks if rc == 0 else errors).append(_stopped(what) if rc is None else f"{what}: exit {rc}")
        sys.stdout.write(out.decode(errors="replace")[-4000:])
    if a.no_tests:
        return _report(env, "platform checks", oks, errors)
    t_oks, t_errors = platform_tests(head, deadline)
    oks += t_oks
    errors += t_errors
    if not (head / "tools" / "build_index.py").is_file() or not (head / "tools" / "build_site.py").is_file():
        errors.append("site build: tools/build_index.py and tools/build_site.py must exist")
    else:
        rc = platform_site_build(head, env.get("GITHUB_REPOSITORY", ""), now_utc(), deadline)
        (oks if rc == 0 else errors).append(_stopped("site build") if rc == 124 else f"site build: exit {rc}")
    return _report(env, "platform checks", oks, errors)


# ---------------------------------------------------------------------------
# Records branch (RULES 3.2, 4)
# ---------------------------------------------------------------------------

def _auth_env(env) -> dict:
    token = env.get("GH_TOKEN") or env.get("GITHUB_TOKEN")
    if not token:
        return {}
    basic = base64.b64encode(f"x-access-token:{token}".encode()).decode()
    return {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "http.https://github.com/.extraheader",
            "GIT_CONFIG_VALUE_0": f"AUTHORIZATION: basic {basic}"}


def records_remote(env) -> str:
    remote = env.get("OPP_RECORDS_REMOTE")
    if remote:
        return remote
    server = env.get("GITHUB_SERVER_URL", "https://github.com")
    return f"{server}/{env.get('GITHUB_REPOSITORY', '')}.git"


def fetch_records(remote: str, dest: Path, auth: dict, branch: str = "records") -> str | None:
    """A fresh shallow copy of the records branch in dest (git repo). Returns its head, or None if the
    branch does not exist yet."""
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    git(dest, "init", "-q")
    git(dest, "config", "user.name", BOT_NAME)
    git(dest, "config", "user.email", BOT_EMAIL)
    git(dest, "config", "commit.gpgsign", "false")
    out = git(dest, "ls-remote", remote, f"refs/heads/{branch}", extra_env=auth).decode().split()
    if not out:
        git(dest, "checkout", "-q", "--orphan", branch)
        return None
    head = v_sha40(out[0])
    git(dest, "fetch", "-q", "--depth=1", remote, f"refs/heads/{branch}", extra_env=auth)
    git(dest, "checkout", "-q", "-B", branch, "FETCH_HEAD")
    if git(dest, "rev-parse", "HEAD").decode().strip() != head:
        raise CIError("the fetched records head moved during the fetch; retry")
    return head


def load_records(records_dir: Path | None) -> list[tuple[str, dict]]:
    """Every record file that parses and validates, with its repo-relative path. A file whose path does
    not match its content (R-B-85) is ignored here; the index reports it."""
    out = []
    if not records_dir or not (records_dir / "records").is_dir():
        return out
    for f in sorted((records_dir / "records").rglob("*.json")):
        if f.is_symlink() or not f.is_file():
            continue
        rel = f.relative_to(records_dir).as_posix()
        try:
            doc = o.load_untrusted_json(f.read_bytes(), 2_000_000)
        except o.ContractError:
            continue
        if o.validate(doc, "record"):
            continue
        try:
            if doc["run"]["kind"] == "reference":
                want = o.reference_record_path(doc["problem"], doc["spec"]["spec_id"], doc["run"]["run_id"])
            else:
                want = o.record_path(doc["problem"], doc["submission"]["sha256"], doc["spec"]["spec_id"],
                                     doc["run"]["run_id"], doc["submission"]["path"])
        except o.ContractError:
            continue
        if want == rel:
            out.append((rel, doc))
    return out


def records_for(records: list[tuple[str, dict]], problem_id: str, sha: str, path: str) -> list[dict]:
    return [d for _, d in records if d["run"]["kind"] != "reference" and d["problem"] == problem_id
            and d["submission"]["sha256"] == sha and d["submission"]["path"] == path]


@dataclass
class MainSolution:
    path: str
    problem_id: str
    track: str
    sha256: str
    blob: str
    login: str


def main_solutions(main: Path, policy: dict, open_only: bool = True) -> tuple[list[MainSolution], list[str]]:
    """Solution files on the main checkout that belong to a current, open instance. Returns the list
    and notes about skipped files."""
    notes: list[str] = []
    out = []
    raw = git(main, "ls-files", "-z", "-s", "--", "problems")
    sol_area = re.compile(policy["solutions_area"])
    probs: dict[str, dict | None] = {}
    for rec in raw.split(b"\0"):
        if not rec:
            continue
        meta, _, name = rec.partition(b"\t")
        mode, blob, _stage = meta.decode().split()
        path = name.decode("utf-8", "surrogateescape")
        if not sol_area.match(path):
            continue
        parsed = o.parse_solution_path(path, policy)
        if not parsed or mode not in ("100644", "100755") or not _hygienic(path, policy):
            notes.append(f"not a solution file: {path[:120]}")
            continue
        fam = parsed["family"]
        if fam not in probs:
            try:
                probs[fam] = o.load_problem(main, fam)
            except (o.ContractError, OSError):
                probs[fam] = None
        prob = probs[fam]
        if prob is None or prob["track"] != parsed["track"]:
            notes.append(f"no matching family for {path[:120]}")
            continue
        pid = problem_id_of(parsed)
        try:
            inst = o.get_instance(main, pid)
        except o.ContractError:
            notes.append(f"{path[:120]}: not a current instance (historical or removed)")
            continue
        if open_only and (not family_open(prob) or inst.state == "draft"):
            notes.append(f"{path[:120]}: family or instance not open; no record is made")
            continue
        data = (main / path).read_bytes()
        out.append(MainSolution(path, pid, parsed["track"], o.sha256_id(data), blob, parsed["login"]))
    return out, notes


def record_target_set(main: Path, records: list[tuple[str, dict]], policy: dict) -> tuple[list[dict], list[dict]]:
    """RULES 4 / PLAN 2.7: every solution path on main without a decisive record/reverify evaluation
    under its current spec_id, with fewer than 3 failed attempts. Returns (targets, exhausted)."""
    sols, _ = main_solutions(main, policy)
    targets, exhausted = [], []
    specs: dict[str, str] = {}
    for s in sols:
        if s.problem_id not in specs:
            specs[s.problem_id] = o.spec_id(main, s.problem_id)
        spec = specs[s.problem_id]
        recs = records_for(records, s.problem_id, s.sha256, s.path)
        cur = [r for r in recs if r["spec"]["spec_id"] == spec and r["run"]["kind"] in ("record", "reverify")]
        if any(r["result"]["outcome"] in ("accepted", "rejected") for r in cur):
            continue
        failed = sum(1 for r in cur if r["result"]["outcome"] in ("error", "inconclusive"))
        if failed >= MAX_ATTEMPTS:
            exhausted.append({"problem_id": s.problem_id, "path": s.path, "sha256": s.sha256, "spec_id": spec})
            continue
        earlier = any(r["spec"]["spec_id"] != spec and r["run"]["kind"] in ("record", "reverify") for r in recs)
        targets.append({"problem_id": s.problem_id, "path": s.path, "sha256": s.sha256, "track": s.track,
                        "kind": "reverify" if earlier else "record"})
    return targets, exhausted


def cmd_plan_record(a, env, api) -> int:
    main, out = Path(a.main), Path(a.out)
    policy = o.load_path_policy(main)
    main_sha = v_sha40(git(main, "rev-parse", "HEAD").decode().strip())
    with tempfile.TemporaryDirectory() as td:
        rec_dir = Path(td) / "records"
        records_sha = fetch_records(records_remote(env), rec_dir, _auth_env(env))
        records = load_records(rec_dir)
        targets, exhausted = record_target_set(main, records, policy)
    files = {t["path"]: (main / t["path"]).read_bytes() for t in targets}
    doc = write_targets(out / "targets", None, "record", targets, files, policy)
    write_json(out / "plan" / "targets.json", doc)
    tracks = {t["track"] for t in targets}
    set_output(env, "main_sha", main_sha)
    set_output(env, "records_sha", records_sha or "")
    set_output(env, "numeric", "true" if "numeric" in tracks else "false")
    set_output(env, "lean", "true" if "formal" in tracks else "false")
    set_output(env, "count", str(len(targets)))
    lines = ["## plan", "", f"- main `{main_sha}`, records `{records_sha or 'none yet'}`",
             f"- {len(targets)} target(s): " + ", ".join(f"{md(t['problem_id'])} ({t['kind']})" for t in targets[:50]),
             f"- {len(exhausted)} result(s) with {MAX_ATTEMPTS} failed attempts, left for a maintainer"]
    summary(env, lines)
    return 0


def maintainer_dispatch_ok(base: Path, env) -> bool:
    roster = load_roster(base)
    actors = {env.get("GITHUB_ACTOR"), env.get("GITHUB_TRIGGERING_ACTOR")} - {None, ""}
    return bool(actors) and all("maintainer" in roster_roles(roster, x) for x in actors)


def _https_fetch(url: str, limit: int) -> bytes:
    if not url.startswith("https://"):
        raise CIError("reference_config.source must be https")

    class _HttpsOnly(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            if not newurl.startswith("https://"):
                raise CIError("the reference source redirected away from https")
            return super().redirect_request(req, fp, code, msg, headers, newurl)

    opener = urllib.request.build_opener(_HttpsOnly)
    try:
        with opener.open(urllib.request.Request(url, headers={"User-Agent": "opp-ci"}), timeout=60) as r:
            data = r.read(limit + 1)
    except (urllib.error.URLError, OSError) as exc:
        raise CIError(f"downloading the reference configuration failed ({type(exc).__name__})") from None
    if len(data) > limit:
        raise CIError("the reference configuration is larger than the limit")
    return data


PROBLEM_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,62}/[a-z0-9][a-z0-9-]{0,62}")
REFERENCE_CONVERTER = "tools/reference_convert.py"


def load_converter(main: Path):
    """tools/reference_convert.py from the same trusted checkout (RULES 3.2, D-022): the module, with
    `convert(family, fmt, data: bytes) -> dict` and `document_bytes(doc) -> bytes`. Missing: the
    reference chain fails closed."""
    if not (main / REFERENCE_CONVERTER).is_file():
        raise CIError(f"{REFERENCE_CONVERTER} is not on main, so no reference configuration can be "
                      "converted and nothing is judged (fails closed)")
    import importlib.util

    spec = importlib.util.spec_from_file_location("reference_convert", main / REFERENCE_CONVERTER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for fn in ("convert", "document_bytes"):
        if not callable(getattr(mod, fn, None)):
            raise CIError(f"{REFERENCE_CONVERTER} has no {fn}()")
    return mod


def reference_payload(main: Path, reference: str, fetch: Callable[[str, int], bytes] = _https_fetch,
                      converter=None) -> tuple[dict, bytes]:
    """RULES 3.2: validate `reference` (a problem id, full match), download reference_config.source,
    check its sha256 and convert it. Returns (reference_config, payload bytes); the payload's sha256 is
    payload_sha256. The plan and the write job both call this, so the write job recomputes the payload
    from a fresh download instead of trusting the artifact."""
    if not isinstance(reference, str) or not PROBLEM_ID.fullmatch(reference):
        raise CIError("the `reference` input must be <family>/<instance>")
    try:
        inst = o.get_instance(main, reference)
    except (o.ContractError, OSError):
        raise CIError(f"{reference} is not an instance on main") from None
    if inst.problem["track"] != "numeric":
        raise CIError("reference configurations exist only on the numeric track")
    bl = o.load_baseline(main, reference)
    rc = (bl or {}).get("reference_config")
    if not rc:
        raise CIError(f"{reference} has no reference_config in its baseline")
    converter = converter or load_converter(main)
    data = fetch(rc["source"], MAX_REFERENCE_BYTES)
    if o.sha256_id(data) != rc["sha256"]:
        raise CIError("the downloaded reference configuration does not match reference_config.sha256")
    try:
        doc = converter.convert(inst.family, rc["format"], data)
        payload = converter.document_bytes(doc) if isinstance(doc, dict) else None
    except Exception as exc:  # noqa: BLE001 (the converter parses external data; any failure stops the chain)
        raise CIError(f"the converter refused the configuration ({type(exc).__name__})") from None
    if not isinstance(doc, dict) or o.validate(doc, "solution") or doc.get("problem") != reference \
            or not isinstance(payload, bytes):
        raise CIError("the converter did not return a solution document for this instance")
    return rc, payload


def plan_reference(main: Path, reference: str, out: Path, fetch: Callable[[str, int], bytes] = _https_fetch,
                   converter=None) -> dict:
    """The reference chain's plan: the payload goes to the judge as a `reference` target whose sha256
    is payload_sha256 (RULES 3.2)."""
    policy = o.load_path_policy(main)
    _, payload = reference_payload(main, reference, fetch, converter)
    target = {"problem_id": reference, "path": reference_target_path(reference), "sha256": o.sha256_id(payload),
              "track": "numeric"}
    return write_targets(out, None, "reference", [target], {target["path"]: payload}, policy)


def cmd_plan_reference(a, env, api) -> int:
    main = Path(a.main)
    if not maintainer_dispatch_ok(main, env):
        raise CIError("only a maintainer on contracts/roster.yaml may dispatch a reference run")
    out = Path(a.out)
    doc = plan_reference(main, env.get("OPP_REFERENCE", ""), out / "targets", a.fetch, a.converter)
    write_json(out / "plan" / "targets.json", doc)
    set_output(env, "main_sha", v_sha40(git(main, "rev-parse", "HEAD").decode().strip()))
    summary(env, ["## reference plan", "",
                  f"- {md(doc['targets'][0]['problem_id'])}: configuration downloaded, sha256 matches, converted",
                  f"- payload {doc['targets'][0]['sha256']}"])
    return 0


class Rejected(Exception):
    """A judge report that fails validation as data."""


def check_report(rep: Any, target: dict, top_kind: str, main: Path, main_sha: str, head_sha: str | None) -> dict:
    """Validate one judge report against the target the trusted plan named (R-C-18, R-C-19, R-E-149)."""
    if not isinstance(rep, dict):
        raise Rejected("not an object")
    errs = o.validate(rep, "judge-output")
    if errs:
        raise Rejected("does not validate against judge-output.schema.json")
    expected_kind = target.get("kind", top_kind)
    if rep["kind"] != expected_kind:
        raise Rejected("kind differs from the plan")
    if rep["runner"] != TRACK_RUNNER[target["track"]]:
        raise Rejected("runner does not match the track")
    if rep["problem"] != target["problem_id"] or rep["path"] != _report_path(main, top_kind, target):
        raise Rejected("problem or path differs from the plan")
    if rep["submission_sha256"] != target["sha256"]:
        raise Rejected("submission hash differs from the plan")
    manifest, env_pre = o.spec_manifest(main, target["problem_id"])
    if rep["spec_id"] != o.sha256_id(o.canonical_json(manifest)):
        raise Rejected("spec_id differs from the current specification on main")
    if rep["env_id"] != o.env_id(env_pre):
        raise Rejected("env_id differs from the specification")
    if rep["main_sha"] != main_sha:
        raise Rejected("main_sha is not the commit the plan used")
    if top_kind == "pr-check" and rep.get("head_sha") != head_sha:
        raise Rejected("head_sha differs")
    if rep.get("score") is not None:
        try:
            o.Enclosure.of(rep["score"])
        except o.ContractError:
            raise Rejected("score is not an enclosure") from None
    return rep


def _report_path(main: Path, kind: str, target: dict) -> str | None:
    """The `path` a judge report must carry: the solution path, or for a reference run the
    configuration's source URL (RULES 3.2)."""
    if kind != "reference":
        return target["path"]
    return ((o.load_baseline(main, target["problem_id"]) or {}).get("reference_config") or {}).get("source")


def _result_block(rep: dict) -> dict:
    return {"outcome": rep["outcome"], "code": rep.get("code"), "reason": rep.get("reason"),
            "score": rep.get("score"), "summary": to_plain(rep.get("summary"))}


def _run_block(rep: dict, run_id: str, run_url: str, kind: str) -> dict:
    return {"run_id": run_id, "kind": kind, "url": run_url, "seconds": to_plain(rep["seconds"]),
            "budget_s": rep.get("budget_s")}


def solution_meta(data: bytes, track: str, max_bytes: int) -> dict | None:
    """The author's self-reported meta block (numeric) or Lean header, copied as data, and only from a
    file that validates against the solution contract (SEC-09)."""
    try:
        if track == "numeric":
            doc = o.load_untrusted_json(data, max_bytes)
            if not isinstance(doc, dict) or o.validate(doc, "solution"):
                return None
            return to_plain(doc["meta"])
        h = o.parse_lean_header(data.decode("utf-8"))
        return {k: h[k] for k in ("agent", "model", "human_role", "derived_from")}
    except (o.ContractError, UnicodeDecodeError):
        return None


@dataclass
class Writes:
    files: dict[str, bytes] = field(default_factory=dict)            # new record paths
    manifests: dict[str, dict] = field(default_factory=dict)         # specs/<hex>.json -> stored manifest
    issues: list[tuple[str, list[str]]] = field(default_factory=list)
    rejected: list[str] = field(default_factory=list)
    withheld: list[str] = field(default_factory=list)     # targets written for nobody (RT-02), each with an issue
    # SR5-01: targets whose origin (RULES 5.6) could not be read: nothing written, an alert issue each,
    # the job fails and the next run retries them
    stuck: list[dict] = field(default_factory=list)
    # SR5-01 credit window: record/reverify targets of a stuck target's instance, not written in that run
    held: list[dict] = field(default_factory=list)


def manifest_conflict(existing: Any, ours: dict) -> bool:
    """RULES 3.2: compare the hashed fields and env, never main_sha."""
    if not isinstance(existing, dict):
        return True
    keys = set(ours) - {"main_sha"}
    if any(existing.get(k) != ours[k] for k in keys) or set(existing) - set(ours):
        return True
    try:
        return o.manifest_spec_id(existing) != ours["spec_id"]
    except (o.ContractError, KeyError, TypeError):
        return True


def push_records(rec: Path, remote: str, auth: dict, writes: Writes, message: str, attempts: int = 5) -> str | None:
    """Commit `writes` on top of the remote records head and push without force; on a rejected push
    fetch the new head and re-apply (only unique new paths are added, so this is a safe rebase)."""
    if not writes.files:
        return None
    for attempt in range(attempts):
        if attempt:
            fetch_records(remote, rec, auth)     # a fresh copy of the new remote head, then re-apply
        for mpath, man in writes.manifests.items():
            f = rec / mpath
            if f.exists():
                if manifest_conflict(o.load_untrusted_json(f.read_bytes(), 2_000_000), man):
                    raise CIError(f"{mpath} exists with different hashed fields; refusing to rewrite it")
            else:
                write_json(f, man)
        for rpath, data in writes.files.items():
            f = rec / rpath
            if f.exists():
                raise CIError(f"{rpath} already exists; records are append-only")
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(data)
        git(rec, "add", "--", *sorted(set(writes.files) | set(writes.manifests)))
        git(rec, "commit", "-q", "-m", message)
        p = subprocess.run(["git", "-C", str(rec), "push", "-q", remote, "HEAD:refs/heads/records"],
                           capture_output=True, timeout=300, env=_git_env(auth))
        if p.returncode == 0:
            return v_sha40(git(rec, "rev-parse", "HEAD").decode().strip())
        err = p.stderr.decode(errors="replace")
        if not re.search(r"rejected|fetch first|non-fast-forward|stale info|failed to update ref|cannot lock ref", err):
            raise CIError(f"push to records failed: {err[-300:]}")
        time.sleep(min(2 ** attempt, 10))
    raise CIError(f"push to records was rejected {attempts} times")


def _current_head(rec: Path) -> str | None:
    out = git(rec, "rev-parse", "--verify", "--quiet", "HEAD", check=False).strip()
    return out.decode() if out else None


def bot_issues(api: GitHub) -> dict[str, int]:
    """SR5-03: the open issues the writer itself opened, title -> number (the newest of a title first, as
    GitHub lists them). Anyone can open an issue with the writer's title, so only an issue whose author is
    BOT_NAME counts; the listing asks GitHub for those only (`creator`, observed to filter on the bot's
    login on 2026-11-30) and checks each author again. At most ISSUE_PAGES pages within as many calls; a
    longer listing raises ReadLimit."""
    out: dict[str, int] = {}
    with call_budget(api, ISSUE_PAGES):
        listing = api.paginate("/issues", {"state": "open", "creator": BOT_NAME}, max_pages=ISSUE_PAGES)
    for issue in listing:
        if not isinstance(issue, dict) or "pull_request" in issue or not isinstance(issue.get("title"), str):
            continue
        user = issue.get("user")
        number = issue.get("number")
        if isinstance(user, dict) and user.get("login") == BOT_NAME and isinstance(number, int) and number >= 1:
            out.setdefault(issue["title"], number)
    return out


def open_issue(api: GitHub | None, title: str, body: list[str], dry: list | None = None,
               known: dict[str, int] | None = None) -> None:
    """One open issue per title; a repeat adds a comment to the writer's own open issue of that title
    (`known`, from bot_issues; listed here when not given). Title and body carry only validated ids,
    enums and codes."""
    text = "\n".join(body) + "\n"
    if dry is not None:
        dry.append((title, text))
    if api is None:
        return
    if known is None:
        known = bot_issues(api)
    n = known.get(title)
    if n is not None:
        api.post(f"/issues/{n}/comments", {"body": text})
        return
    made = api.post("/issues", {"title": title, "body": text})
    if isinstance(made, dict) and isinstance(made.get("number"), int) and made["number"] >= 1:
        known[title] = made["number"]


def open_issues(api: GitHub | None, issues: list[tuple[str, list[str]]]) -> list[str]:
    """Every issue of one write run (SR5 sweep): the writer's open issues are listed once, and each issue
    is posted on its own, so one failure never drops the others. Returns the titles that could not be
    opened or updated, with why; the caller fails the job on any."""
    if api is None or not issues:
        return []
    try:
        known = bot_issues(api)
    except APIError as exc:
        return [f"{title}: the writer's open issues could not be listed ({exc})" for title, _ in issues]
    failed = []
    for title, body in issues:
        try:
            open_issue(api, title, body, known=known)
        except APIError as exc:
            failed.append(f"{title}: {exc}")
    return failed


def _issue_lines(pid: str, path: str | None, sha: str | None, spec: str, outcome: str, code: Any, run_url: str,
                 rpath: str | None) -> list[str]:
    lines = [f"- problem: `{pid}`"]
    if path:
        lines.append(f"- solution path: `{path}`")
    if sha:
        lines.append(f"- submission: `{sha}`")
    lines += [f"- spec_id: `{spec}`", f"- outcome: `{outcome}`" + (f" (code `{safe_code(code)}`)" if code else ""),
              f"- run: {run_url}"]
    if rpath:
        lines.append(f"- record file: `{rpath}` on the `records` branch")
    lines.append("\nOpened by the trusted writing job from validated data only. Only a decision file revokes a result.")
    return lines


def build_writes(main: Path, main_sha: str, tdoc: dict, reports: list[tuple[str | None, Any]],
                 records: list[tuple[str, dict]], run_id: str, run_url: str, run_created_at: str,
                 api: GitHub | None, recomputed: dict[str, str] | None = None) -> Writes:
    """Everything one record/audit/reference run adds, validated, before anything is pushed. For a reference
    run, `recomputed` maps each problem id to the payload hash the write job computed itself from a fresh
    download (RULES 3.2).

    SR5-01: an API error or a read limit while reading one target's origin (RULES 5.6) stops that target
    only: nothing is written for it (first_seen never falls back), it goes to `stuck` with an alert issue
    naming its PR, commit and path, and the job fails and retries it on the next run. The targets of other
    instances are written. A stored manifest is added only beside a record that is written.

    The credit window: a stuck target's first_seen is unknown and may be the earliest on its instance, so
    a record or reverify record of another result on that instance, written now, could show that result as
    the holder (and not provisional) until the stuck one is recorded. So the run works in two passes: the
    first reads every target's origin and builds its record, the second writes only the records of
    instances with no stuck target. Every record/reverify target of a stuck target's instance, earlier or
    later in the run, goes to `held`, is named on the stuck target's alert issue, and is retried with it.
    The instance (problem_id) is the credit scope: build_index derives holder, record setters, provisional,
    copies, claims, origins and every count per instance, and nothing a record carries crosses instances.

    `reports` pairs each report with the track of the job directory it came from (`_gather_reports`).
    SR2-01: a report counts only for a target of that track, and a target named by two or more such
    reports gets nothing written and an issue, whichever of them would validate."""
    if not RUN_ID.fullmatch(run_id):
        raise CIError("records are written only by GitHub runs (run_id gh-<run>-<attempt>)")
    if tdoc["kind"] == "pr-check":
        raise CIError("a pr-check is advice and is never stored as an evaluation")
    if tdoc["kind"] == "reference" and recomputed is None:
        raise CIError("a reference record needs the payload hash recomputed by the write job")
    w = Writes()
    by_key = {(_report_path(main, tdoc["kind"], t), t["sha256"]): t for t in tdoc["targets"]}
    prio = Priority(api) if api is not None else None
    existing = {p for p, _ in records}
    built: dict[str, tuple[dict, bytes, dict]] = {}     # first pass: record path -> (record, bytes, manifest)
    later: list[tuple[int, str | dict]] = []            # (issue slot, record path or stuck entry), in order
    bound: dict[tuple, list[int]] = {}
    for n, (track, rep) in enumerate(reports):
        key = (rep.get("path"), rep.get("submission_sha256")) if isinstance(rep, dict) else None
        t = by_key.get(key) if key else None
        if t is None:
            w.rejected.append(f"report {n}: names no planned target")
            continue
        if track != t["track"]:
            w.rejected.append(f"report {n} ({t['problem_id']}): not from the job that judges {t['track']} targets")
            continue
        bound.setdefault(key, []).append(n)
    single: dict[int, dict] = {}
    for key, ns in bound.items():
        t = by_key[key]
        if len(ns) == 1:
            single[ns[0]] = t
            continue
        w.rejected.append(f"reports {', '.join(map(str, ns))} ({t['problem_id']}): {len(ns)} reports for one "
                          "target; nothing is written for it")
        w.issues.append((f"duplicate reports: {t['problem_id']} {o.bare_hex(t['sha256'])[:12]}", [
            f"- problem: `{t['problem_id']}`", f"- target path: `{t['path']}`", f"- submission: `{t['sha256']}`",
            f"- {len(ns)} reports from the {t['track']} judge job name this target; none of them was used",
            f"- run: {run_url}",
            "\nOpened by the trusted writing job from validated data only. Nothing was written for this "
            "target; the next run plans it again."]))
    for n in sorted(single):
        t, rep = single[n], reports[n][1]
        try:
            check_report(rep, t, tdoc["kind"], main, main_sha, tdoc["head_sha"])
        except Rejected as exc:
            w.rejected.append(f"report {n} ({t['problem_id']}): {exc}")
            continue
        stored = o.stored_manifest(main, t["problem_id"], main_sha)
        spec = stored["spec_id"]
        kind = t.get("kind", tdoc["kind"])
        if tdoc["kind"] == "reference":
            if rep["submission_sha256"] != (recomputed or {}).get(t["problem_id"]):
                w.rejected.append(f"report {n} ({t['problem_id']}): submission_sha256 is not the payload hash "
                                  "the write job recomputed from the configuration")
                continue
            bl = o.load_baseline(main, t["problem_id"]) or {}
            rc = bl.get("reference_config") or {}
            doc = {"contract": o.CONTRACT_RECORD, "problem": t["problem_id"], "submission": None,
                   "spec": {"spec_id": spec, "env_id": stored["env_id"], "main_sha": main_sha},
                   "run": _run_block(rep, run_id, run_url, "reference"), "result": _result_block(rep),
                   "review": None,
                   "reference": {"config_sha256": rc.get("sha256"), "config_source": rc.get("source"),
                                 "payload_sha256": t["sha256"]}}
            rpath = o.reference_record_path(t["problem_id"], spec, run_id)
        else:
            data = (main / t["path"]).read_bytes()
            if o.sha256_id(data) != t["sha256"]:
                w.rejected.append(f"report {n} ({t['problem_id']}): the file on main does not hash to the target")
                continue
            prob = o.get_instance(main, t["problem_id"]).problem
            max_bytes = (prob.get("verifier") or prob.get("formal"))["max_solution_bytes"]
            login = o.parse_solution_path(t["path"], o.load_path_policy(main))["login"]
            if kind in ("audit", "reverify"):
                # RULES 3.2, 5.6 (SR6-01): an audit or reverify record repeats the submission (first_seen
                # included) and the review of the result's earliest record/reverify record by run order;
                # nothing is read from the API, so no flood on the merged PR can stop a reverify
                prior = [r for r in records_for(records, t["problem_id"], t["sha256"], t["path"])
                         if r["run"]["kind"] in ("record", "reverify")]
                if not prior and kind == "audit":
                    w.rejected.append(f"report {n} ({t['problem_id']}): an audit target without a record")
                    continue
                if not prior:          # the plan makes a reverify target only beside an earlier record
                    _stuck(w, t, {}, ("records", None),
                           CIError("no valid record or reverify record of this result on records"))
                    later.append((len(w.issues), w.stuck[-1]))
                    continue
                prior.sort(key=lambda r: o.run_order(r["run"]["run_id"]))
                sub = dict(prior[0]["submission"])
                review = prior[0]["review"]
            else:
                if api is None:
                    raise CIError("first_seen needs the GitHub API")
                where: dict = {}
                prio.reading = None
                try:
                    info = submission_origin(api, prio, main, main_sha, t["path"], git_blob_sha(data),
                                             run_created_at, where)
                except CIError as exc:
                    # SR5-01, SR6-02: an API error, a read limit, or a response the parser or a validator
                    # refuses stops this target only; any other exception is a bug and fails the job
                    _stuck(w, t, where, prio.reading, exc)
                    later.append((len(w.issues), w.stuck[-1]))
                    continue
                if info["pr_author"] is not None and info["pr_author"] != login:
                    # RT-02: the gate is not the only check that the path login opened the PR
                    short = o.bare_hex(t["sha256"])[:12]
                    w.withheld.append(f"{t['problem_id']} {t['path']}: the path names {login}, the pull request "
                                      f"#{info['pr']} was opened by {info['pr_author']}")
                    w.issues.append((f"author mismatch: {t['problem_id']} {short}", [
                        f"- problem: `{t['problem_id']}`", f"- solution path: `{t['path']}`",
                        f"- submission: `{t['sha256']}`",
                        f"- the path names `{login}`, but pull request #{info['pr']} was opened by `{info['pr_author']}`",
                        f"- run: {run_url}",
                        "\nOpened by the trusted writing job from validated data only. No record was written and "
                        "nobody is credited; a maintainer resolves this with a decision file."]))
                    continue
                sub = {"sha256": t["sha256"], "path": t["path"], "author": login, "pr": info["pr"],
                       "head_sha": info["head_sha"], "first_seen": info["first_seen"],
                       "first_seen_basis": info["first_seen_basis"], "meta": solution_meta(data, t["track"], max_bytes)}
                review = info["review"]
            doc = {"contract": o.CONTRACT_RECORD, "problem": t["problem_id"], "submission": sub,
                   "spec": {"spec_id": spec, "env_id": stored["env_id"], "main_sha": main_sha},
                   "run": _run_block(rep, run_id, run_url, kind), "result": _result_block(rep),
                   "review": review, "reference": None}
            rpath = o.record_path(t["problem_id"], t["sha256"], spec, run_id, t["path"])
        errs = o.validate(doc, "record")
        if errs:
            w.rejected.append(f"report {n} ({t['problem_id']}): the record would not validate ({errs[0][:120]})")
            continue
        if doc["result"].get("score") is not None:
            o.Enclosure.of(doc["result"]["score"])
        try:
            text = json.dumps(doc, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False)
        except ValueError:
            w.rejected.append(f"report {n} ({t['problem_id']}): the record would hold a non-finite number")   # SEC-09
            continue
        if rpath in existing or rpath in built:
            raise CIError(f"{rpath} already exists; records are append-only")
        built[rpath] = (doc, (text + "\n").encode("utf-8"), stored)
        later.append((len(w.issues), rpath))
    # second pass (the credit window): nothing is written on an instance with a stuck target. The issues
    # keep the order of the first pass: each deferred one goes where the first pass would have put it.
    stuck_on = {s["problem_id"] for s in w.stuck}
    for rpath, (doc, _, _) in built.items():
        if doc["run"]["kind"] in ("record", "reverify") and doc["problem"] in stuck_on:
            sub = doc["submission"]
            w.held.append({"problem_id": doc["problem"], "path": sub["path"], "sha256": sub["sha256"],
                           "kind": doc["run"]["kind"], "rpath": rpath,
                           "waits_for": [s for s in w.stuck if s["problem_id"] == doc["problem"]]})
    held = {h["rpath"] for h in w.held}
    first, w.issues = w.issues, []
    done = 0
    for slot, item in later:
        w.issues += first[done:slot]
        done = slot
        if isinstance(item, dict):
            w.issues.append(_stuck_issue(item, [h for h in w.held if h["problem_id"] == item["problem_id"]],
                                         run_url))
        elif item not in held:
            doc, body, stored = built[item]
            w.files[item] = body
            w.manifests[o.manifest_path(doc["spec"]["spec_id"])] = stored
            _issues_for(w, doc, item, records, run_url)
    w.issues += first[done:]
    return w


def _stuck(w: Writes, t: dict, where: dict, reading: tuple[str, Any] | None, exc: CIError) -> None:
    """SR5-01: one target whose origin read stopped. Its issue (opened once the run knows which targets it
    holds back) carries only validated values and fixed text: the PR number, the commit that added the
    path on main, the read that stopped (`reading`, Priority.reading), the kind of stop and its remedy
    (SR6-01), the path and the hash; the error text goes to the job summary only."""
    pid, path, sha = t["problem_id"], t["path"], t["sha256"]
    pr, add = where.get("pr"), where.get("add_commit")
    read, stop, remedy, short = _stop_facts(reading, exc)
    if pr is not None:
        pr_line = f"- pull request: #{pr}"
    elif reading is not None and reading[0] == "records":
        pr_line = "- pull request: not read (a reverify repeats its earliest record's)"
    else:
        pr_line = "- pull request: not identified (the read stopped before it was found)"
    lines = [f"- problem: `{pid}`", f"- solution path: `{path}`", f"- submission: `{sha}`", pr_line]
    if add:
        lines.append(f"- commit that added the path on main: `{add}`")
    lines += [f"- the read that stopped: {read}", f"- stopped at: {stop}", f"- remedy: {remedy}"]
    w.stuck.append({"problem_id": pid, "path": path, "sha256": sha, "pr": pr, "read": read, "remedy": short,
                    "error": str(exc), "issue": lines})


def _stop_facts(reading: tuple[str, Any] | None, exc: CIError) -> tuple[str, str, str, str]:
    """SR6-01: (the read that stopped, why, the remedy, the remedy in a few words), from the read in flight
    and the exception's class only (never its message), so they hold only fixed text and validated ids."""
    kind, ref = reading if reading is not None else (None, None)
    read = {"runs": f"the check-pr run listing of commit {ref}",
            "contents": f"the contents of the solution path at commit {ref}",
            "commits": f"the commit listing of pull request #{ref}",
            "reviews": f"the review listing of pull request #{ref}",
            "pulls": f"the pull requests of commit {ref}",
            "pull": f"pull request #{ref}",
            "records": "the earlier records of this result on records"}.get(kind, "the history of the path on main")
    if kind == "records":
        return (read, "no valid earlier record or reverify record of this result",
                "none through the API, which a reverify never reads (RULES 5.6); the plan makes a reverify target "
                "only beside an earlier record, so a maintainer checks this result's records on `records`",
                "a maintainer checks the records branch")
    if isinstance(exc, BudgetSpent):
        return (read, f"the call budget ran out (at most {ORIGIN_CALLS} calls for one origin, {REVIEW_PAGES} of them "
                      "for its reviews; every retry of a temporary error, HTTP 502, 503 or 504 or a network "
                      "error, counts as a call)",
                "the next run retries; if the budget runs out on the same read again, a maintainer looks at what "
                "that read lists",
                "retried on the next run")
    if isinstance(exc, TooManyCommits):
        return (read, f"the pull request has more than {PR_COMMIT_CAP} commits",
                "none through the API: a merged pull request keeps its commits (the gate refuses such a pull request)",
                "no API remedy")
    if isinstance(exc, ReadLimit) and kind == "runs":
        return (read, "a read limit: the listing reached GitHub's 1,000-run cap for a filtered run listing, or came "
                      "back shorter than its count",
                f"a maintainer deletes the extra check-pr runs on commit {ref}; the next run retries",
                f"delete the extra check-pr runs on commit {ref}")
    if isinstance(exc, ReadLimit) and kind == "reviews":
        return (read, f"a read limit: the review listing has {REVIEW_PAGES} or more full pages (at least "
                      f"{REVIEW_PAGES * 100:,} reviews) and none of them holds a review submitted after the merge, "
                      f"so the reviews of the merge may go on past page {REVIEW_PAGES}, the last the writer reads",
                "none through the API: submitted reviews cannot be deleted, so this target stays stuck and holds back "
                "the record and reverify targets of its instance on every run. A maintainer can block the account so "
                "that no more reviews come; a `revocation` decision keeps the result from being credited, but the "
                "write job still plans and retries it",
                "no API remedy, reviews cannot be deleted")
    if isinstance(exc, ReadLimit):
        return read, "a read limit (a listing longer than the writer reads)", \
            "none automatic; a maintainer looks at that listing", "no automatic remedy"
    if isinstance(exc, APIError):
        return (read, "an API error " + (f"(HTTP {exc.status})" if isinstance(exc.status, int)
                                         else "(no answer, or an answer of the wrong shape)"),
                "none if it was transient: the next run retries", "retried on the next run")
    if kind is None:
        return (read, "the path's history on main could not be read",
                "a maintainer looks at the history of the path on main", "a maintainer checks the path on main")
    return (read, "an answer the writer refuses: over the 50 MB limit, not UTF-8, not valid JSON, or a value that "
                  "fails validation",
            "none if it was transient: the next run retries; if the same answer is refused again, a maintainer "
            "looks at that read", "retried on the next run")


def _stuck_issue(s: dict, held: list[dict], run_url: str) -> tuple[str, list[str]]:
    """The alert issue of stuck target `s`, naming the targets of its instance it held back."""
    lines = list(s["issue"])
    if held:
        lines.append("- held back with it, as its first_seen could move the credit on this instance (nothing "
                     "written for them; retried with it):")
        lines += [f"  - `{h['path']}` ({h['kind']}, submission `{h['sha256']}`)" for h in held]
    lines += [f"- run: {run_url}",
              "\nOpened by the trusted writing job from validated data only. No record was written for this "
              "target or for any other record or reverify target of its instance in this run, and nobody is "
              "credited; the write job fails and every run retries them (RULES 5.6), never with a fallback "
              "first_seen."]
    return f"record write stopped: {s['problem_id']} {o.bare_hex(s['sha256'])[:12]}", lines


def _issues_for(w: Writes, doc: dict, rpath: str, records: list[tuple[str, dict]], run_url: str) -> None:
    kind, res = doc["run"]["kind"], doc["result"]
    spec = doc["spec"]["spec_id"]
    pid = doc["problem"]
    if kind == "reference":
        if res["outcome"] != "accepted":
            w.issues.append((f"reference: {res['outcome']} on {pid}",
                             _issue_lines(pid, None, None, spec, res["outcome"], res.get("code"), run_url, rpath)))
        return
    sub = doc["submission"]
    allr = records_for(records, pid, sub["sha256"], sub["path"]) + [doc]
    rec = o.reconcile(allr, spec)
    short = o.bare_hex(sub["sha256"])[:12]
    if rec["audit_flag"] == "contradicted":
        w.issues.append((f"contradiction: evaluations of {pid} {short} disagree",
                         _issue_lines(pid, sub["path"], sub["sha256"], spec, res["outcome"], res.get("code"), run_url, rpath)))
    if kind in ("record", "reverify"):
        if res["outcome"] == "rejected":
            w.issues.append((f"record: the record run rejected {pid} {short}",
                             _issue_lines(pid, sub["path"], sub["sha256"], spec, res["outcome"], res.get("code"), run_url, rpath)))
        elif res["outcome"] in ("error", "inconclusive") and rec["state"] == "record-failed" \
                and rec["failed_attempts"] >= MAX_ATTEMPTS:
            w.issues.append((f"record failed: {pid} {short} after {MAX_ATTEMPTS} attempts",
                             _issue_lines(pid, sub["path"], sub["sha256"], spec, res["outcome"], res.get("code"), run_url, rpath)))


# SR2-01: the directories under --reports that the judge jobs' artifacts are downloaded into, and the
# track whose targets their reports may name (record.yml `write`, audit.yml `report`; cmd_verdict reads
# the same two). lean-reports is uploaded by a job that runs submission code, so its reports never
# count for a numeric target, and no other directory counts at all.
REPORT_DIRS = ((re.compile(r"numeric-reports(?:-[0-9]{1,2})?"), "numeric"), (re.compile(r"lean-reports"), "formal"))


def _report_track(rel: Path) -> str | None:
    top = rel.parts[0] if len(rel.parts) > 1 else ""
    return next((track for pat, track in REPORT_DIRS if pat.fullmatch(top)), None)


def _gather_reports(d: Path) -> list[tuple[str | None, Any]]:
    """Every report file under `d`, with the track of the job directory it lies in (None: no judge
    job's directory). An unparseable report is None."""
    out: list[tuple[str | None, Any]] = []
    if d.is_dir():
        for f in sorted(d.rglob("*.json")):
            if f.is_file() and not f.is_symlink():
                track = _report_track(f.relative_to(d))
                try:
                    out.append((track, o.load_untrusted_json(f.read_bytes(), MAX_REPORT_BYTES)))
                except o.ContractError:
                    out.append((track, None))
    return out


def run_created_at(api: GitHub, env) -> str:
    rid = env.get("GITHUB_RUN_ID", "")
    run = api.get(f"/actions/runs/{int(rid)}")
    return v_utc(run.get("created_at") if isinstance(run, dict) else None, "run created_at")


def write_run(a, env, api, expect_kinds: tuple[str, ...], title: str) -> int:
    main = Path(a.main)
    if env.get("GITHUB_REF") != "refs/heads/main":
        raise CIError("records are written only from runs on refs/heads/main")
    policy = o.load_path_policy(main)
    main_sha = v_sha40(env.get("OPP_MAIN_SHA", ""), "OPP_MAIN_SHA")
    if git(main, "rev-parse", "HEAD").decode().strip() != main_sha:
        raise CIError("the main checkout is not the commit the plan used")
    tdoc = load_targets(Path(a.plan), policy, check_files=False)
    if tdoc["kind"] not in expect_kinds:
        raise CIError(f"this writer takes {', '.join(expect_kinds)} targets, not {tdoc['kind']}")
    reports = _gather_reports(Path(a.reports))
    ev = load_event(env)
    created = run_created_at(api, env) if api is not None and reports else now_utc()
    rec = Path(a.work) / "records"
    remote, auth = records_remote(env), _auth_env(env)
    fetch_records(remote, rec, auth)
    records = load_records(rec)
    recomputed = None
    if tdoc["kind"] == "reference":
        # RULES 3.2: download the configuration again, check its hash and convert it again with
        # main's converter (trusted code on data; no verifier runs here)
        recomputed = {}
        for t in tdoc["targets"]:
            _, payload = reference_payload(main, t["problem_id"], a.fetch, a.converter)
            recomputed[t["problem_id"]] = o.sha256_id(payload)
    writes = build_writes(main, main_sha, tdoc, [(tr, r if r is not None else {}) for tr, r in reports], records,
                          ev.run_id, ev.run_url, created, api, recomputed)
    planned = {(t["path"], t["sha256"]) for t in tdoc["targets"]}
    missing = len(planned) - len(writes.files) - len(writes.stuck) - len(writes.held)
    new_sha = push_records(rec, remote, auth, writes,
                           f"records: add {len(writes.files)} evaluation(s) from {ev.run_id}")
    head = new_sha or _current_head(rec) or ""
    not_opened = open_issues(api, writes.issues)
    set_output(env, "records_sha", head)
    lines = [f"## {title}", "", f"- main `{main_sha}`", f"- records `{head or 'none yet'}`",
             f"- wrote {len(writes.files)} record(s) and {len(writes.manifests)} manifest(s) (new or confirmed)",
             f"- {missing} planned target(s) without a valid report (retried on the next run)",
             f"- {len(writes.issues) - len(not_opened)} issue(s) opened or updated"]
    lines += [f"- WITHHELD (nobody credited, issue opened) {md(x)}" for x in writes.withheld]
    lines += [f"- REJECTED {md(x)}" for x in writes.rejected]
    lines += [f"- STUCK (nothing written, nobody credited, retried on the next run) {md(s['problem_id'])} "
              + md(f"{s['path']}: stopped on {s['read']} (remedy: {s['remedy']}): {s['error'][:500]}")
              for s in writes.stuck]
    lines += ["- STUCK (nothing written, nobody credited, retried on the next run) held back: "
              + md(f"{h['problem_id']} {h['path']} waits for "
                   + ", ".join(f"{s['path']} (PR {_pr_text(s['pr'])}, stopped on {s['read']})"
                               for s in h["waits_for"])) for h in writes.held]
    lines += [f"- ISSUE NOT OPENED {md(x[:500])}" for x in not_opened]
    if writes.stuck:
        held = ("; and " + str(len(writes.held)) + " target(s) held back until the stuck target(s) of their "
                "instance are written: " + "; ".join(md(f"{h['problem_id']} {h['path']}") for h in writes.held)
                ) if writes.held else ""
        lines.append(f"\n**FAIL** ({md(title)}): {len(writes.stuck)} target(s) not written, their origin could not "
                     "be read (RULES 5.6; the next run retries them): "
                     + "; ".join(md(f"{s['problem_id']} {s['path']} (pull request {_pr_text(s['pr'])}, "
                                    f"stopped on {s['read']}; remedy: {s['remedy']})") for s in writes.stuck) + held)
    if not_opened:
        lines.append(f"\n**FAIL** ({md(title)}): {len(not_opened)} issue(s) could not be opened or updated")
    summary(env, lines)
    return 1 if writes.rejected or writes.stuck or writes.held or not_opened else 0


def _pr_text(pr: int | None) -> str:
    return f"#{pr}" if pr is not None else "not identified"


def cmd_write_records(a, env, api) -> int:
    return write_run(a, env, api, ("record", "reverify", "reference"), "write")


def cmd_first_seen(a, env, api) -> int:
    main = Path(a.main)
    path = a.path
    policy = o.load_path_policy(main)
    if not o.parse_solution_path(path, policy):
        raise CIError("not a solution path")
    data = (main / path).read_bytes()
    main_sha = git(main, "rev-parse", "HEAD").decode().strip()
    info = submission_origin(api, Priority(api), main, main_sha, path, git_blob_sha(data), now_utc())
    print(json.dumps({k: v for k, v in info.items()}, indent=2, sort_keys=True))
    return 0


# ---------------------------------------------------------------------------
# build-deploy: pins, pending.json, staging
# ---------------------------------------------------------------------------

STATUS = {"added": "A", "removed": "D", "modified": "M", "renamed": "R", "copied": "A", "changed": "T",
          "unchanged": "M"}


@contextlib.contextmanager
def call_budget(api: GitHub, calls: int):
    """SR2-02: inside the block `api` makes at most `calls` more calls, and never more than an
    enclosing budget still allows; a call past it raises APIError before it is sent."""
    outer = api.limit
    end = api.calls + calls
    api.limit = end if outer is None else min(outer, end)
    try:
        yield
    finally:
        api.limit = outer


def _pr_files_head(api: GitHub, pr: int, width: int) -> list:
    """SR2-02: the first `width` entries of a PR's file listing, in at most ceil(width / 100) calls. The
    gate refuses a PR with more changed files (too-many-files), so the rest is never needed."""
    out: list = []
    for page in range(1, -(-width // 100) + 1):
        data = api.get(f"/pulls/{pr}/files", {"per_page": 100, "page": page})
        if not isinstance(data, list):
            raise APIError(f"GET /pulls/{pr}/files: expected a list")
        out.extend(data)
        if len(data) < 100:
            break
    return out[:width]


def _gate_could_accept(files: list, policy: dict, author: str) -> bool:
    """SR2-02: the gate accepts a PR that touches a solutions/ folder only when its one changed file is
    an added solution path (oppcore.classify, RULES 6: anything more is `mixed-solution` or `invalid`
    on every revision that has it), and (SR3-02) only when that path's login is the PR's author. Only
    such a PR can merge as it stands, so only its file is looked up."""
    if len(files) != 1 or not isinstance(files[0], dict):
        return False
    path, status, prev = files[0].get("filename"), STATUS.get(files[0].get("status")), files[0].get("previous_filename")
    if not isinstance(path, str) or status is None:
        return False
    r = o.classify([o.Change(status, path, old_path=prev if isinstance(prev, str) else None)], policy)
    return r.ok and r.route in ("solution-numeric", "solution-formal") and r.solution is not None \
        and r.solution.get("login") == author


def _snapshot_pr(api: GitHub, prio: Priority, p: dict, n: int, author: str, head: str, created: str,
                 policy: dict, errors: list[str]) -> dict | None:
    """One open PR's pending.json entry, or None when it touches no solutions/ folder. A failed file
    listing raises; a failed lookup leaves that file's earliest_run null and is appended to `errors`."""
    width = policy["limits"]["max_changed_files"]
    files = _pr_files_head(api, n, width)
    sol_area = re.compile(policy["solutions_area"])
    if not any(isinstance(f, dict) and isinstance(f.get("filename"), str) and sol_area.match(f["filename"])
               for f in files):
        return None
    lookups = _gate_could_accept(files, policy, author)
    entries = []
    for f in files:
        if not isinstance(f, dict):
            continue
        path = f.get("filename")
        status = STATUS.get(f.get("status"))
        if not isinstance(path, str) or status is None or len(path) > 200 or not _hygienic(path, policy):
            continue
        parsed = o.parse_solution_path(path, policy) if status == "A" else None
        problem = problem_id_of(parsed) if parsed else None
        sha256 = er = None
        blob = f.get("sha")
        if lookups and parsed and isinstance(blob, str) and SHA40.fullmatch(blob):
            try:
                b = api.get(f"/git/blobs/{blob}")
                if isinstance(b, dict) and isinstance(b.get("content"), str) \
                        and isinstance(b.get("size"), int) and b["size"] <= 5_000_000:
                    sha256 = o.sha256_id(base64.b64decode(b["content"]))
                    er = prio.earliest_run_bounded(path, blob, head)
            except (CIError, ValueError) as exc:
                er = None
                errors.append(f"#{n} {path}: earliest run unknown ({str(exc)[:200]})")
        entries.append({"path": path, "status": status, "sha256": sha256, "problem": problem, "earliest_run": er})
    labels = [x.get("name") for x in p.get("labels") or [] if isinstance(x, dict)]
    return {"number": n, "author": author, "head_sha": head, "created_at": created,
            "draft": p.get("draft") is True, "judge_label": JUDGE_LABEL in labels,
            "files": sorted(entries, key=lambda e: e["path"])}


def pending_snapshot(api: GitHub, repo_name: str, policy: dict, fetched_at: str,
                     errors: list[str] | None = None) -> dict:
    """pending.json (contracts/schemas/pending.schema.json): open PRs that touch a solutions/ folder,
    with each solution file's problem (from its path), sha256 and RULES 5.6 earliest_run.

    The API budget is fixed (SEC-03, SR2-02). The whole snapshot makes at most SNAPSHOT_CALLS calls and
    each PR at most PR_SNAPSHOT_CALLS; PRs are read one per author per round (each author's lowest number
    first, authors in the order of their lowest PR), so a few authors' many PRs cannot use up the budget
    before another author's PR is read (SR3-02), and listed in number order. A PR's file listing reads at
    most max_changed_files entries, and sha256 and earliest_run are looked up only for a PR whose one
    changed file is an added solution path naming its author (`_gate_could_accept`): any other PR
    touching solutions/ fails the gate, so it is listed with both null. A lookup that fails or runs over a budget
    leaves earliest_run null, and a PR whose files cannot be read (or that the snapshot's budget no
    longer reaches) is left out. A null or missing earliest_run never makes a held record provisional
    (RULES 5.4.7 needs one earlier than the holder's first_seen), so the snapshot is only ever later,
    never earlier. Each such case is appended to `errors` (the job summary); only the open-PR listing
    failing fails the snapshot."""
    errors = errors if errors is not None else []
    prio = Priority(api)
    prs = []
    with call_budget(api, SNAPSHOT_CALLS):
        listing = api.paginate("/pulls", {"state": "open"})
        by_author: dict[str, list[tuple]] = {}
        for p in sorted((x for x in listing if isinstance(x, dict)),
                        key=lambda x: x.get("number") if isinstance(x.get("number"), int) else 0):
            try:
                n = v_int(p.get("number"), "pull request number")
                author = v_login((p.get("user") or {}).get("login"), "PR author")
                head = v_sha40((p.get("head") or {}).get("sha"), "head sha")
                created = v_utc(p.get("created_at"), "created_at")
            except CIError:
                continue
            by_author.setdefault(author, []).append((n, author, head, created, p))
        rounds = max((len(v) for v in by_author.values()), default=0)
        order = [q[k] for k in range(rounds) for q in by_author.values() if k < len(q)]   # SR3-02
        for n, author, head, created, p in order:
            try:
                with call_budget(api, PR_SNAPSHOT_CALLS):
                    entry = _snapshot_pr(api, prio, p, n, author, head, created, policy, errors)
            except CIError as exc:
                errors.append(f"#{n}: its files could not be read ({str(exc)[:200]}); left out of the snapshot")
                continue
            if entry is not None:
                prs.append(entry)
    prs.sort(key=lambda e: e["number"])
    doc = {"contract": o.CONTRACT_PENDING, "repo": repo_name, "fetched_at": v_utc(fetched_at), "prs": prs}
    errs = o.validate(doc, "pending")
    if errs:
        raise CIError(f"pending.json would not validate: {errs[0][:200]}")
    return doc


def cmd_pending_snapshot(a, env, api) -> int:
    policy = o.load_path_policy(Path(a.base))
    errors: list[str] = []
    doc = pending_snapshot(api, env.get("GITHUB_REPOSITORY", ""), policy, now_utc(), errors)
    data = write_json(Path(a.out), doc)
    summary(env, ["## pending snapshot", "", f"- {len(doc['prs'])} open solution PR(s)", f"- sha256:{o.sha256_hex(data)}",
                  f"- {api.calls} of at most {SNAPSHOT_CALLS} API call(s)",
                  f"- {len(errors)} PR(s) left out or lookup(s) left unknown (never shown as earlier)"]
            + [f"- {md(e)}" for e in errors[:200]])
    return 0


def cmd_resolve_pins(a, env, api) -> int:
    """R-C-29: a called run builds the ids it was given; a scheduled or manual run pins the current
    heads of main and records first."""
    main_sha = env.get("OPP_MAIN_SHA", "")
    records_sha = env.get("OPP_RECORDS_SHA", "")
    if main_sha:
        v_sha40(main_sha, "main_sha input")
        if records_sha:
            v_sha40(records_sha, "records_sha input")
    else:
        ref = api.get("/git/ref/heads/main")
        main_sha = v_sha40((ref.get("object") or {}).get("sha") if isinstance(ref, dict) else None)
        rref = api.get_or_none("/git/ref/heads/records")
        records_sha = v_sha40((rref.get("object") or {}).get("sha")) if isinstance(rref, dict) else ""
    set_output(env, "main_sha", main_sha)
    set_output(env, "records_sha", records_sha)
    summary(env, ["## pins", "", f"- main `{main_sha}`", f"- records `{records_sha or 'none yet'}`"])
    return 0


def stage_site(site: Path, pending: Path) -> list[str]:
    """Check that pending.json is published next to every leaderboard.json, byte for byte, and that
    each leaderboard names it (RULES 7). build_site copies it; a missing copy is added, a different
    one fails the build."""
    data = pending.read_bytes()
    want = o.sha256_id(data)
    lbs = sorted(p for p in site.rglob("leaderboard.json") if p.is_file() and not p.is_symlink())
    if not lbs:
        raise CIError("the built site has no leaderboard.json")
    done = []
    for lb in lbs:
        doc = json.loads(lb.read_text(encoding="utf-8"))
        if doc.get("pending_snapshot") != want:
            raise CIError("leaderboard.json does not name the pending.json snapshot it was built with")
        dest = lb.parent / "pending.json"
        if dest.is_symlink() or (dest.exists() and dest.read_bytes() != data):
            raise CIError(f"{dest.relative_to(site).as_posix()} is not the pending.json snapshot")
        if not dest.exists():
            dest.write_bytes(data)
        done.append(lb.parent.relative_to(site).as_posix() or ".")
    return done


def cmd_stage_site(a, env, api) -> int:
    done = stage_site(Path(a.site), Path(a.pending))
    summary(env, ["## stage", "", f"- pending.json published next to leaderboard.json in: {', '.join(done)}"])
    return 0


# ---------------------------------------------------------------------------
# Audit (R-B-32, R-C-37, R-C-40, W8)
# ---------------------------------------------------------------------------

def decision_entries(main: Path, problem_id: str, sha256: str) -> list[dict]:
    """The entries of decisions/<family>/<instance>/<submission hex>.yaml on main ([] without one).
    A file that does not validate stops the caller: every decision file on main passed the
    `decision` route, so a bad one is a fault, not data to skip."""
    fam, inst = problem_id.split("/", 1)
    rel = f"decisions/{fam}/{inst}/{sha256.removeprefix('sha256:')}.yaml"
    f = main / rel
    if not f.exists():
        return []
    if f.is_symlink() or not f.is_file():
        raise CIError(f"{rel} is not a regular file")
    doc = o.load_yaml(f)
    if o.validate(doc, "decision") or doc.get("problem") != problem_id or doc.get("submission_sha256") != sha256:
        raise CIError(f"{rel} does not validate as the decision file of that submission")
    return doc["entries"]


def audit_target_set(main: Path, records: list[tuple[str, dict]], policy: dict) -> list[dict]:
    """Every in-effect result (RULES 4): accepted under the current spec and not revoked by a decision
    file (RULES 3.3, oppcore.is_revoked)."""
    sols, _ = main_solutions(main, policy)
    out = []
    specs: dict[str, str] = {}
    for s in sols:
        if s.problem_id not in specs:
            specs[s.problem_id] = o.spec_id(main, s.problem_id)
        rec = o.reconcile(records_for(records, s.problem_id, s.sha256, s.path), specs[s.problem_id])
        if rec["state"] == "in-effect" and not o.is_revoked(decision_entries(main, s.problem_id, s.sha256), s.path):
            out.append({"problem_id": s.problem_id, "path": s.path, "sha256": s.sha256, "track": s.track})
    return out


def cmd_audit_plan(a, env, api) -> int:
    main, out = Path(a.main), Path(a.out)
    policy = o.load_path_policy(main)
    n = a.partitions
    if not 1 <= n <= MAX_PARTITIONS:
        raise CIError(f"partitions must be 1..{MAX_PARTITIONS} (audit.yml downloads each partition by name)")
    main_sha = v_sha40(git(main, "rev-parse", "HEAD").decode().strip())
    with tempfile.TemporaryDirectory() as td:
        rec_dir = Path(td) / "records"
        records_sha = fetch_records(records_remote(env), rec_dir, _auth_env(env))
        targets = audit_target_set(main, load_records(rec_dir), policy)
    files = {t["path"]: (main / t["path"]).read_bytes() for t in targets}
    doc = write_targets(out / "targets", None, "audit", targets, files, policy)
    write_json(out / "plan" / "targets.json", doc)
    tracks = {t["track"] for t in targets}
    set_output(env, "main_sha", main_sha)
    set_output(env, "partitions", json.dumps(list(range(n))))
    set_output(env, "partition_count", str(n))
    set_output(env, "count", str(len(targets)))
    set_output(env, "numeric", "true" if "numeric" in tracks else "false")
    set_output(env, "lean", "true" if "formal" in tracks else "false")
    counts = [sum(1 for t in targets if partition_of(t["path"], n) == p) for p in range(n)]
    summary(env, ["## audit plan", "", f"- main `{main_sha}`, records `{records_sha or 'none yet'}`",
                  f"- {len(targets)} in-effect result(s) in {n} partition(s): {counts}"])
    return 0


def cmd_audit_report(a, env, api) -> int:
    code = write_run(a, env, api, ("audit",), "audit report")
    policy = o.load_path_policy(Path(a.main))
    tdoc = load_targets(Path(a.plan), policy, check_files=False)
    # SR2-03: every track counts, and a report counts only from its track's job directory (SR2-01)
    got = {(r.get("path"), r.get("submission_sha256"), track) for track, r in _gather_reports(Path(a.reports))
           if isinstance(r, dict)}
    missing = [t for t in tdoc["targets"]
               if (_report_path(Path(a.main), tdoc["kind"], t), t["sha256"], t["track"]) not in got]
    if missing:
        summary(env, [f"- environment failure: {len(missing)} audit target(s) have no report "
                      "(a partition or the Lean rejudge did not finish); nothing is revoked"])
        return 1
    return code


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    # SEC-02: no option abbreviations, so a workflow line means exactly what W6 reads in it
    ap = argparse.ArgumentParser(prog="ci.py", description=__doc__.split("\n\n")[0], allow_abbrev=False)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add(name, fn, *args):
        p = sub.add_parser(name, allow_abbrev=False)
        p.set_defaults(fn=fn)
        for a in args:
            a(p)
        return p

    base = lambda p: p.add_argument("--base", default=str(REPO), help="trusted checkout of the base commit")  # noqa: E731
    head = lambda p: p.add_argument("--head", required=True, help="the PR head checkout, read as data")  # noqa: E731
    out = lambda p: p.add_argument("--out", required=True)  # noqa: E731
    main = lambda p: p.add_argument("--main", default=str(REPO))  # noqa: E731
    no_tests = lambda p: p.add_argument("--no-tests", action="store_true")  # noqa: E731
    add("gate", cmd_gate, base, head, out)
    j = add("judge", cmd_judge, out)
    j.add_argument("--repo", default=str(REPO))
    j.add_argument("--targets", required=True)
    j.add_argument("--track", default="numeric")
    j.add_argument("--partition", type=int, default=0)
    j.add_argument("--partitions", type=int, default=1)
    v = add("verdict", cmd_verdict)
    v.add_argument("--gate", required=True)
    v.add_argument("--reports", required=True)
    pc = add("problem-checks", cmd_problem_checks, base, head, out, no_tests)
    pc.add_argument("--no-approvals", action="store_true")
    fe = add("formal-env-checks", cmd_formal_env_checks, base, head, out)
    fe.add_argument("--no-approvals", action="store_true")
    fe.add_argument("--install-env", action="store_true",
                    help="after validation, write the head's environment files over <base>/formal (build job)")
    add("catalog-checks", cmd_catalog_checks, base, head)
    add("decision-checks", cmd_decision_checks, base, head)
    add("platform-checks", cmd_platform_checks, base, head, no_tests)
    add("browser-setup", cmd_browser_setup)
    add("plan-record", cmd_plan_record, main, out)
    add("plan-reference", cmd_plan_reference, main, out)
    for name, fn in (("write-records", cmd_write_records), ("audit-report", cmd_audit_report)):
        w = add(name, fn, main)
        w.add_argument("--plan", required=True, help="the plan artifact: targets.json without submission bytes")
        w.add_argument("--reports", required=True)
        w.add_argument("--work", default=".")
    fs = add("first-seen", cmd_first_seen, main)
    fs.add_argument("path")
    add("pending-snapshot", cmd_pending_snapshot, base, out)
    add("resolve-pins", cmd_resolve_pins)
    st = add("stage-site", cmd_stage_site)
    st.add_argument("--site", required=True)
    st.add_argument("--pending", required=True)
    ap_ = add("audit-plan", cmd_audit_plan, main, out)
    ap_.add_argument("--partitions", type=int, default=4)
    return ap


NEEDS_API = {"gate", "verdict", "problem-checks", "formal-env-checks", "decision-checks", "write-records",
             "audit-report", "first-seen", "pending-snapshot", "resolve-pins"}


def main(argv: list[str] | None = None, api: GitHub | None = None, env=None,
         fetch: Callable[[str, int], bytes] | None = None, converter=None) -> int:
    """`fetch` and `converter` replace the https download and tools/reference_convert.py in tests."""
    env = os.environ if env is None else env
    a = build_parser().parse_args(argv)
    a.fetch, a.converter = fetch or _https_fetch, converter
    if api is None and a.cmd in NEEDS_API and (env.get("GH_TOKEN") or env.get("GITHUB_TOKEN")):
        api = GitHub.from_env(env)
    try:
        return a.fn(a, env, api)
    except (CIError, o.ContractError) as exc:
        print(f"::error::ci.py {a.cmd}: {exc}", file=sys.stderr)
        summary(env, [f"**FAIL** ({md(a.cmd)}): {md(str(exc))}"])
        return 1


if __name__ == "__main__":
    sys.exit(main())
