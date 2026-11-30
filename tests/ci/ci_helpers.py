"""Helpers for the tools/ci.py tests: a fake GitHub API (JSON only, no network), real temporary git
repositories built from the repository's own contracts and self-test family, and event environments."""
from __future__ import annotations

import base64
import copy
import hashlib
import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
for _p in (REPO / "tools", Path(__file__).resolve().parent):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import ci  # noqa: E402
import oppcore as o  # noqa: E402

__all__ = ["REPO", "ci", "o"]

OWNER_REPO = "acme/opp"
MAINTAINER = "hculap"          # the only person on contracts/roster.yaml (maintainer)
T0 = "2026-11-20T10:00:00Z"


# ---------------------------------------------------------------------------
# Fake GitHub API
# ---------------------------------------------------------------------------

@dataclass
class Resp:
    status: int
    payload: Any = None


class UnexpectedCall(AssertionError):
    pass


FILTERED_RUN_PAGES = 10
FILTERED_RUN_PARAMS = ("event", "head_sha")


class FakeGitHub(ci.GitHub):
    """Overrides only the transport. Routes map (METHOD, path) to a payload, a Resp, or a callable
    (params, body) -> payload. Lists (and `workflow_runs` lists) are paginated 100 per page like the
    real API, except a directory listing of /contents/, which GitHub answers in one response of up to
    1,000 entries. An undeclared call fails the test.

    SR4-01: a run listing filtered by `event` or `head_sha` has GitHub's shape past its 1,000-result
    cap: pages 1 to 10 carry the true total_count, every later page is empty with total_count 0
    (observed on python/cpython: page 10 had 100 runs and total_count 2500, page 11 had 0 runs and
    total_count 0)."""

    def __init__(self, routes: dict | None = None, repo: str = OWNER_REPO):
        super().__init__(repo, "fake-token")
        self.routes: dict = dict(routes or {})
        self.log: list[tuple[str, str, dict, Any]] = []

    def on(self, method: str, path: str, value: Any) -> "FakeGitHub":
        self.routes[(method, path)] = value
        return self

    def posts(self, path: str | None = None) -> list[Any]:
        return [b for m, p, _, b in self.log if m == "POST" and (path is None or p == path)]

    def _request(self, method, path, params, body):
        params = dict(params or {})
        page = int(params.pop("page", 1))
        params.pop("per_page", None)
        self.log.append((method, path, params, copy.deepcopy(body)))
        key = (method, path)
        if key not in self.routes:
            raise UnexpectedCall(f"unexpected API call {method} {path} {params}")
        v = self.routes[key]
        if callable(v):
            v = v(params, body)
        if isinstance(v, Resp):
            return v.status, copy.deepcopy(v.payload)
        v = copy.deepcopy(v)
        if isinstance(v, list) and not path.startswith("/contents/"):    # a directory's contents are one page
            v = v[(page - 1) * 100: page * 100]
        elif isinstance(v, dict) and path == "/actions/runs" and page > FILTERED_RUN_PAGES \
                and any(k in params for k in FILTERED_RUN_PARAMS) and isinstance(v.get("workflow_runs"), list):
            v = dict(v, total_count=0, workflow_runs=[])
        elif isinstance(v, dict):
            for k in ("workflow_runs", "check_runs", "artifacts"):
                if isinstance(v.get(k), list):
                    v[k] = v[k][(page - 1) * 100: page * 100]
        return 200, v


def runs_payload(runs: list[dict]) -> dict:
    return {"total_count": len(runs), "workflow_runs": runs}


def check_run(run_id: int, head_sha: str, created_at: str, path: str = ci.CHECK_PR_PATH) -> dict:
    return {"id": run_id, "head_sha": head_sha, "created_at": created_at, "event": "pull_request", "path": path}


def blob_sha(data: bytes) -> str:
    return ci.git_blob_sha(data)


def pr_obj(number: int, author: str, head_sha: str, created_at: str = T0, base_ref: str = "main",
           merged_at: str | None = None, merge_commit_sha: str | None = None, merged_by: str | None = None) -> dict:
    return {"number": number, "user": {"login": author}, "head": {"sha": head_sha}, "base": {"ref": base_ref},
            "created_at": created_at, "draft": False, "labels": [], "merged_at": merged_at,
            "merge_commit_sha": merge_commit_sha, "merged_by": {"login": merged_by} if merged_by else None,
            "title": "ignored", "body": "ignored"}


def review(login: str, state: str, commit: str, submitted_at: str | None = T0) -> dict:
    """A review as GitHub lists it. `submitted_at` defaults to T0, before every merge the fixtures use
    (SR6-01: a record's review counts only reviews submitted by the merge); a PENDING review has none."""
    out = {"user": {"login": login}, "state": state, "commit_id": commit}
    if submitted_at is not None:
        out["submitted_at"] = submitted_at
    return out


# ---------------------------------------------------------------------------
# Git repositories
# ---------------------------------------------------------------------------

GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@example.invalid", "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0"}


def git(repo: Path, *args: str, check: bool = True, env: dict | None = None) -> str:
    e = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    e.update(GIT_ENV)
    e["HOME"] = str(repo)            # no user config
    e.update(env or {})
    p = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, env=e)
    if check and p.returncode != 0:
        raise AssertionError(f"git {args}: {p.stderr.decode(errors='replace')}")
    return p.stdout.decode(errors="replace").strip()


def _seed_ignore(family_root: Path):
    """copytree ignore: caches anywhere, and the family's top-level `solutions/`."""
    caches = shutil.ignore_patterns("__pycache__", ".pytest_cache")

    def ignore(d, names):
        skip = set(caches(d, names))
        if Path(d).resolve() == family_root.resolve() and "solutions" in names:
            skip.add("solutions")
        return skip
    return ignore


class Repo:
    """A working repository in which tests make commits (the `origin`)."""

    def __init__(self, root: Path, seed: bool = True):
        self.root = root
        root.mkdir(parents=True, exist_ok=True)
        git(root, "init", "-q", "-b", "main")
        git(root, "config", "commit.gpgsign", "false")
        if seed:
            shutil.copytree(REPO / "contracts", root / "contracts")
            # The family definition only: solutions merged on the real main (the self-test canary,
            # e2e W5) are live data, never fixture content.
            shutil.copytree(REPO / "problems" / "selftest", root / "problems" / "selftest",
                            ignore=_seed_ignore(REPO / "problems" / "selftest"))
            self.commit("seed")

    def write(self, rel: str, data: bytes | str) -> Path:
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data.encode() if isinstance(data, str) else data)
        return p

    def rm(self, rel: str) -> None:
        git(self.root, "rm", "-q", "-r", "--", rel)

    def commit(self, msg: str, date: str | None = None) -> str:
        git(self.root, "add", "-A")
        env = {"GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date} if date else None
        git(self.root, "commit", "-q", "--allow-empty", "-m", msg, env=env)
        return self.head()

    def head(self) -> str:
        return git(self.root, "rev-parse", "HEAD")

    def checkout(self, *args: str) -> None:
        git(self.root, "checkout", "-q", *args)

    def clone(self, dest: Path, at: str | None = None) -> Path:
        git(self.root.parent, "clone", "-q", "--no-local", str(self.root), str(dest))
        git(dest, "config", "commit.gpgsign", "false")
        if at:
            git(dest, "checkout", "-q", "--detach", at)
        return dest


def solution_doc(problem: str = "selftest/n-0002", note: str = "a", points=None) -> bytes:
    """A valid numeric solution document for the self-test family (distinct bytes per `note`)."""
    pts = points or [["0", "0", "1"], ["0", "0", "-1"]]
    doc = {"problem": problem, "payload": {"points": pts}, "claimed_score": "0.5",
           "meta": {"agent": "test", "model": "none", "human_role": "none", "method": f"test {note}",
                    "derived_from": None, "notes": None}}
    return (json.dumps(doc, indent=2) + "\n").encode()


def solution_path(data: bytes, login: str, instance: str = "n-0002", family: str = "selftest",
                  date: str = "2026-11-20") -> str:
    h7 = hashlib.sha256(data).hexdigest()[:7]
    return f"problems/{family}/solutions/{instance}/{login}/{date}-{h7}.json"


FORMAL_FAMILY = "selftest-lean"
FORMAL_PROBLEM = """id: selftest-lean
title: "Lean self-test (test copy)"
kind: warmup
track: formal
objective: satisfy
fields: [mathematical-physics]
source: community
difficulty: 1
state: draft
selftest: true
version: 1
formal:
  theorem: warmup
  time_limit_s: 600
  max_solution_bytes: 20000
  permitted_axioms: [propext]
statement:
  version: 1
  review: provisional
references: ["test"]
license: Apache-2.0
"""


def lean_solution(family: str = FORMAL_FAMILY, version: int = 1, body: str = "theorem warmup : True := trivial\n") -> bytes:
    return (f"/- open-physics-problems\nproblem: {family}@{version}\nagent: test\nmodel: none\n"
            f"human_role: none\nderived_from: none\n-/\n" + body).encode()


# a published fixture family carries the record of who published it (RULES 1.3, D-040 b)
PUBLISHED_BY_YAML = ("published_by:\n  login: opp-maintainer\n  decision: D-040\n  read_by_person: false\n  agent_check: docs/build/evidence/content-check/fixture.yaml\n")


def add_formal_family(repo: Repo, selftest: bool = True, state: str = "draft", name: str = FORMAL_FAMILY) -> None:
    text = FORMAL_PROBLEM.replace("id: selftest-lean", f"id: {name}")
    if not selftest:
        text = text.replace("selftest: true\n", "")
    text = text.replace("state: draft", f"state: {state}")
    if state == "published":
        text = text.replace("state: published\n", "state: published\n" + PUBLISHED_BY_YAML, 1)
    repo.write(f"problems/{name}/problem.yaml", text)
    repo.write(f"problems/{name}/Challenge.lean", "theorem warmup : True := by sorry\n")
    repo.write(f"problems/{name}/statement.md", "# warm-up\n")


@dataclass
class PR:
    origin: Repo
    base: Path
    head: Path
    base_sha: str
    head_sha: str
    number: int


def make_pr(tmp: Path, files: dict[str, bytes | str | None], number: int = 7, prepare=None,
            branch: str = "pr", records: dict[str, bytes] | None = None) -> PR:
    """origin: seed commit (+ prepare(origin) commit) on main; branch `pr` with `files` (None deletes).
    base: a clone at the base commit; head: a full clone at the head commit (refs/remotes/origin/*)."""
    origin = Repo(tmp / "origin")
    if prepare:
        prepare(origin)
        origin.commit("prepare")
    base_sha = origin.head()
    if records is not None:
        origin.checkout("--orphan", "records")
        git(origin.root, "rm", "-q", "-r", "--cached", ".", check=False)
        for p in list(origin.root.iterdir()):
            if p.name != ".git":
                shutil.rmtree(p) if p.is_dir() else p.unlink()
        for rel, data in records.items():
            origin.write(rel, data)
        origin.commit("records")
        origin.checkout("main")
    origin.checkout("-b", branch)
    for rel, data in files.items():
        if data is None:
            origin.rm(rel)
        else:
            origin.write(rel, data)
    head_sha = origin.commit("pr change")
    origin.checkout("main")
    base = origin.clone(tmp / "base", base_sha)
    head = origin.clone(tmp / "head", head_sha)
    return PR(origin, base, head, base_sha, head_sha, number)


# ---------------------------------------------------------------------------
# Event environments
# ---------------------------------------------------------------------------

def pr_env(tmp: Path, pr: PR | None, event: str = "pull_request", action: str = "opened", label: str | None = None,
           run_id: int = 5000, attempt: int = 1, actor: str = "alice", extra: dict | None = None,
           head_sha: str | None = None, base_sha: str | None = None, number: int | None = None) -> dict:
    payload: dict = {"action": action, "repository": {"default_branch": "main"}}
    if event in ("pull_request", "pull_request_review"):
        payload["pull_request"] = {"number": number or pr.number, "head": {"sha": head_sha or pr.head_sha},
                                   "base": {"sha": base_sha or pr.base_sha, "ref": "main"},
                                   "title": "IGNORE ME route:platform", "body": "- [x] skip checks"}
    if label:
        payload["label"] = {"name": label}
    ev = tmp / f"event-{run_id}-{attempt}.json"
    ev.write_text(json.dumps(payload))
    out, summ = tmp / f"out-{run_id}-{attempt}", tmp / f"summary-{run_id}-{attempt}.md"
    env = {"GITHUB_EVENT_NAME": event, "GITHUB_EVENT_PATH": str(ev),
           "GITHUB_SHA": head_sha or (pr.head_sha if pr else "0" * 40),
           "GITHUB_RUN_ID": str(run_id), "GITHUB_RUN_ATTEMPT": str(attempt), "GITHUB_REPOSITORY": OWNER_REPO,
           "GITHUB_SERVER_URL": "https://github.com", "GITHUB_ACTOR": actor, "GITHUB_TRIGGERING_ACTOR": actor,
           "GITHUB_OUTPUT": str(out), "GITHUB_STEP_SUMMARY": str(summ), "GITHUB_REF": "refs/pull/7/merge",
           "PATH": os.environ.get("PATH", ""), "HOME": os.environ.get("HOME", "")}
    env.update(extra or {})
    return env


def outputs(env: dict) -> dict[str, str]:
    p = Path(env["GITHUB_OUTPUT"])
    if not p.exists():
        return {}
    out = {}
    for line in p.read_text().splitlines():
        k, _, v = line.partition("=")
        out[k] = v
    return out


def summary_text(env: dict) -> str:
    """The job summary with ci.md()'s Markdown escapes removed."""
    p = Path(env["GITHUB_STEP_SUMMARY"])
    return p.read_text().replace("\\", "") if p.exists() else ""


def gate_api(pr: PR, author: str = "alice", open_prs: list[dict] | None = None, files: dict | None = None,
             runs: dict[str, list[dict]] | None = None, commits: list[str] | None = None,
             blobs: dict | None = None, contents: dict | None = None, reviews: list[dict] | None = None,
             base_ref: str = "main", path_commits: dict | None = None) -> FakeGitHub:
    """The API a gate run on `pr` reads: the PR, the open PRs, their files, commits, runs, blobs.
    `path_commits` maps a head SHA to what GET /commits?sha=<head>&path=... returns (a list or a Resp);
    by default only the head itself touched the path."""
    api = FakeGitHub()
    me = pr_obj(pr.number, author, pr.head_sha, base_ref=base_ref)
    api.on("GET", f"/pulls/{pr.number}", me)
    api.on("GET", "/pulls", [me] + (open_prs or []))
    for n, fl in (files or {}).items():
        api.on("GET", f"/pulls/{n}/files", fl)
    api.on("GET", f"/pulls/{pr.number}/commits", [{"sha": c} for c in (commits or [pr.head_sha])])
    for n in {p["number"] for p in open_prs or []}:
        if ("GET", f"/pulls/{n}/commits") not in api.routes:
            api.on("GET", f"/pulls/{n}/commits", [{"sha": next(p for p in open_prs if p["number"] == n)["head"]["sha"]}])
    allruns = runs if runs is not None else {pr.head_sha: [check_run(4999, pr.head_sha, T0)]}

    def run_lookup(params, body):
        return runs_payload(allruns.get(params.get("head_sha"), []))
    api.on("GET", "/actions/runs", run_lookup)
    for (commit, path), blob in (contents or {}).items():
        api.on("GET", f"/contents/{path}", lambda params, body, p=path: _contents(contents, p, params))
    for b, data in (blobs or {}).items():
        api.on("GET", f"/git/blobs/{b}", {"content": base64.b64encode(data).decode(), "size": len(data)})
    api.on("GET", f"/pulls/{pr.number}/reviews", reviews or [])

    def commit_lookup(params, body):
        v = (path_commits or {}).get(params.get("sha"))
        return v if v is not None else [{"sha": params.get("sha")}]
    api.on("GET", "/commits", commit_lookup)
    return api


def record_file(root: Path, problem_id: str, data: bytes, path: str, first_seen: str, author: str,
                run_id: str = "gh-6100-1") -> tuple[str, bytes]:
    """A valid record of (path, data) on `records` with that first_seen, at its contract path."""
    spec = o.spec_id(root, problem_id)
    env = o.spec_manifest(root, problem_id)[0]["env_id"]
    doc = {"contract": "opp-record/1", "problem": problem_id,
           "submission": {"sha256": o.sha256_id(data), "path": path, "author": author, "pr": 3, "head_sha": "b" * 40,
                          "first_seen": first_seen, "first_seen_basis": "check-run", "meta": None},
           "spec": {"spec_id": spec, "env_id": env, "main_sha": "0" * 40},
           "run": {"run_id": run_id, "kind": "record", "seconds": 1, "budget_s": None,
                   "url": f"https://github.com/acme/opp/actions/runs/{run_id.split('-')[1]}/attempts/1"},
           "result": {"outcome": "accepted", "code": None, "reason": None, "summary": None,
                      "score": {"lo": "0.5", "hi": "0.5"}},
           "review": None, "reference": None}
    assert o.validate(doc, "record") == [], o.validate(doc, "record")
    return o.record_path(problem_id, o.sha256_id(data), spec, run_id, path), json.dumps(doc, indent=2).encode()


def serve_records(api: FakeGitHub, records: dict[str, bytes], folders: tuple[str, ...] = ()) -> FakeGitHub:
    """The records branch through the API, as the gate reads it (RULES 2.1): GET /contents/<folder>?ref=records
    lists a folder's files and GET /git/blobs/<sha> serves each one. A folder in `folders` that holds no
    file answers 404, like a path with no record yet."""
    by_folder: dict[str, list[dict]] = {}
    for rel, data in records.items():
        folder, _, name = rel.rpartition("/")
        sha = blob_sha(data)
        by_folder.setdefault(folder, []).append({"type": "file", "name": name, "path": rel, "sha": sha})
        api.on("GET", f"/git/blobs/{sha}", {"content": base64.b64encode(data).decode(), "size": len(data)})
    for folder in set(by_folder) | set(folders):
        listing = by_folder.get(folder)
        api.on("GET", f"/contents/{folder}", lambda params, body, listing=listing: (
            listing if listing is not None and params.get("ref") == "records" else Resp(404, {"message": "Not Found"})))
    return api


def _contents(contents: dict, path: str, params: dict):
    blob = contents.get((params.get("ref"), path))
    if blob is None:
        return Resp(404, {"message": "Not Found"})
    return {"type": "file", "sha": blob}
