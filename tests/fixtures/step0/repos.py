"""Step 0 fixture repositories (review P2-12; see README.md in this folder).

The fixture is one story kept in two forms. generate.py writes it as committed
source trees (main/, main-v2/, open-pr/, records/, pending.json). This module
replays those trees as real git history with fixed identities and dates, so
every commit id inside the fixture data names a real, reproducible commit:

    make_repos(tmp_path, version="v1"|"v2") -> (main_dir, records_dir, main_sha, records_sha)
    fresh_clone(src, dst) -> dst
    SUB_F4, SUB_F5, SUB_F6, SUB_F8_EARLY, SUB_F8_LATE, SUB_OPEN   ("sha256:<hex>" of the real files)

The cast (SUBMISSIONS) and the timeline (MAIN_EVENTS, RUNS) live here and
nowhere else; generate.py imports them.

Standard library only. Git runs in an isolated environment: no GIT_* variable,
no global or system configuration, template, hook, ignore or attributes file
of the caller reaches it, so the result never depends on the enclosing
repository or on the machine.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
FAMILY = "selftest"
IDENTITY = ("Step 0 Fixture", "step0-fixture@opp.invalid")
MAIN_BRANCH = "main"
RECORDS_BRANCH = "records"
VERSIONS = ("v1", "v2")


class FixtureError(RuntimeError):
    """The committed fixture trees and the timeline in this module disagree."""


@dataclass(frozen=True)
class Submission:
    role: str            # the Step 0 fixture this file serves (OPEN: the open PR in pending.json)
    instance: str
    login: str
    pr: int
    opened: str          # PR created_at; PR numbers grow with it
    file_date: str       # the date in the file name: the author's label (RULES 3.1)
    pushed: str          # commit time of the PR head that carries the final file
    first_seen: str      # created_at of the earliest check-pr run on that head (RULES 5.6)
    merged_at: str | None  # squash-merge time; None while the PR is open

    @property
    def problem(self) -> str:
        return f"{FAMILY}/{self.instance}"

    @property
    def folder(self) -> str:
        return f"problems/{FAMILY}/solutions/{self.instance}/{self.login}/"


# PR 5 (late) was opened on 11-02 with another file; the final file was pushed on 11-04,
# so its first_seen is later than that of PR 7 (early), although its number is lower and
# it was merged and recorded first. PR 6 is a number taken by something else.
SUBMISSIONS = (
    Submission("F4", "n-0002", "ada", 1, "2026-11-01T08:00:10Z", "2026-11-01",
               "2026-11-01T08:00:00Z", "2026-11-01T08:00:30Z", "2026-11-01T12:00:00Z"),
    Submission("F5", "n-0004", "eve", 2, "2026-11-01T09:00:10Z", "2026-11-01",
               "2026-11-01T09:00:00Z", "2026-11-01T09:00:30Z", "2026-11-01T13:00:00Z"),
    Submission("OPEN", "n-0004", "pat", 3, "2026-11-01T10:00:10Z", "2026-11-01",
               "2026-11-01T10:00:00Z", "2026-11-01T10:00:30Z", None),
    Submission("F6", "n-0004", "sam", 4, "2026-11-01T11:00:10Z", "2026-11-01",
               "2026-11-01T11:00:00Z", "2026-11-01T11:00:30Z", "2026-11-01T14:00:00Z"),
    Submission("F8_LATE", "n-0002", "late", 5, "2026-11-02T08:00:10Z", "2026-11-02",
               "2026-11-04T08:00:00Z", "2026-11-04T08:00:30Z", "2026-11-05T09:00:00Z"),
    Submission("F8_EARLY", "n-0002", "early", 7, "2026-11-03T08:00:10Z", "2026-11-03",
               "2026-11-03T08:00:00Z", "2026-11-03T08:00:30Z", "2026-11-06T09:00:00Z"),
)
ROLES = {s.role: s for s in SUBMISSIONS}

FAMILY_COMMITTED = "2026-10-31T12:00:00Z"   # main: the family without solutions
BUMP_COMMITTED = "2026-11-10T12:00:00Z"     # main-v2: verifier bytes changed, version 2
PENDING_FETCHED_AT = "2026-11-08T04:00:00Z"


@dataclass(frozen=True)
class Run:
    run_id: str
    kind: str            # record | audit | reverify
    version: str         # the main tree it judged under (v1: main/, v2: main-v2/)
    ran_from: str        # the main event whose commit the run checked out (key of make_main's result)
    written: str         # commit time of the records commit its write job made


RUNS = (
    Run("gh-1001-1", "record", "v1", "merge:F4", "2026-11-01T12:05:00Z"),
    Run("gh-1002-1", "record", "v1", "merge:F5", "2026-11-01T13:05:00Z"),
    Run("gh-1003-1", "record", "v1", "merge:F6", "2026-11-01T14:05:00Z"),
    Run("gh-1004-1", "record", "v1", "merge:F8_LATE", "2026-11-05T09:05:00Z"),
    Run("gh-1005-1", "record", "v1", "merge:F8_EARLY", "2026-11-06T09:05:00Z"),
    Run("gh-2001-1", "audit", "v1", "merge:F8_EARLY", "2026-11-08T03:30:00Z"),
    Run("gh-3001-1", "reverify", "v2", "bump", "2026-11-10T12:35:00Z"),
)


def runs(version: str = "v2") -> tuple[Run, ...]:
    _check_version(version)
    return tuple(r for r in RUNS if version == "v2" or r.version == "v1")


def records_time(version: str = "v1") -> str:
    """Commit time (UTC) of the records head make_repos builds for `version`."""
    return runs(version)[-1].written


def main_events(version: str = "v1") -> list[tuple[str, str, str | None]]:
    """(time, event, role) in time order. Events: family, head:<role>, merge:<role>, bump."""
    _check_version(version)
    ev: list[tuple[str, str, str | None]] = [(FAMILY_COMMITTED, "family", None)]
    for s in SUBMISSIONS:
        ev.append((s.pushed, "head:" + s.role, s.role))
        if s.merged_at:
            ev.append((s.merged_at, "merge:" + s.role, s.role))
    if version == "v2":
        ev.append((BUMP_COMMITTED, "bump", None))
    ev.sort(key=lambda e: e[0])
    return ev


# ---------------------------------------------------------------------------
# Files
# ---------------------------------------------------------------------------

def _check_version(version: str) -> None:
    if version not in VERSIONS:
        raise ValueError(f"version must be one of {VERSIONS}, not {version!r}")


def tree_files(root: Path) -> dict[str, bytes]:
    """Every regular file under root (repository-relative POSIX path -> bytes), .git excluded."""
    root = Path(root)
    if not root.is_dir():
        raise FixtureError(f"missing fixture tree {root}; run generate.py")
    out: dict[str, bytes] = {}
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        if rel.parts[0] == ".git":
            continue
        if p.is_symlink():
            raise FixtureError(f"symlink in fixture tree: {p}")
        if p.is_file():
            out[rel.as_posix()] = p.read_bytes()
    return out


def _write(repo: Path, files: dict[str, bytes]) -> None:
    for rel, data in files.items():
        dst = repo / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)


def _clear_worktree(repo: Path) -> None:
    for p in sorted(repo.rglob("*"), reverse=True):
        rel = p.relative_to(repo)
        if rel.parts[0] == ".git":
            continue
        if p.is_dir():
            p.rmdir()
        else:
            p.unlink()


def solution(role: str, src: Path = HERE) -> tuple[str, bytes]:
    """(repository path, bytes) of a role's solution file. Merged files are read from
    main/, the open PR's from open-pr/; each login folder holds exactly one file."""
    s = ROLES[role]
    tree = tree_files(Path(src) / ("open-pr" if s.merged_at is None else "main"))
    hits = [(p, b) for p, b in tree.items() if p.startswith(s.folder)]
    if len(hits) != 1:
        raise FixtureError(f"{role}: expected one file under {s.folder}, found {len(hits)}")
    return hits[0]


def solution_path(role: str, src: Path = HERE) -> str:
    return solution(role, src)[0]


def submission_sha256(role: str, src: Path = HERE) -> str:
    return "sha256:" + hashlib.sha256(solution(role, src)[1]).hexdigest()


def __getattr__(name: str) -> str:
    """SUB_<role>: the submission hash of that role's real file, read when asked."""
    if name.startswith("SUB_") and name[4:] in ROLES:
        return submission_sha256(name[4:])
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


# ---------------------------------------------------------------------------
# Git, isolated
# ---------------------------------------------------------------------------

_OPTS = ["-c", "core.excludesFile=" + os.devnull, "-c", "core.attributesFile=" + os.devnull,
         "-c", "core.hooksPath=" + os.devnull, "-c", "core.autocrlf=false", "-c", "core.safecrlf=false",
         "-c", "commit.gpgSign=false", "-c", "gc.auto=0", "-c", "maintenance.auto=false"]


def _epoch(utc: str) -> str:
    t = _dt.datetime.strptime(utc, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=_dt.timezone.utc)
    return f"{int(t.timestamp())} +0000"


def _env(cwd: Path, when: str | None, extra: dict | None) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    name, email = IDENTITY
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_CEILING_DIRECTORIES=str(Path(cwd).resolve().parent), GIT_TERMINAL_PROMPT="0",
               GIT_AUTHOR_NAME=name, GIT_AUTHOR_EMAIL=email, GIT_COMMITTER_NAME=name, GIT_COMMITTER_EMAIL=email,
               LC_ALL="C", TZ="UTC")
    if when:
        env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = _epoch(when)
    env.update(extra or {})
    return env


def git(repo: Path, *args: str, when: str | None = None, data: bytes | None = None,
        env: dict | None = None) -> bytes:
    """Run git in `repo` with the isolated environment; return stdout bytes; raise on failure."""
    repo = Path(repo)
    p = subprocess.run(["git", *_OPTS, *args], cwd=repo, env=_env(repo, when, env), input=data,
                       capture_output=True, check=False)
    if p.returncode != 0:
        raise FixtureError(f"git {' '.join(args)} failed in {repo}: {p.stderr.decode(errors='replace').strip()}")
    return p.stdout


def _out(repo: Path, *args: str, **kw) -> str:
    return git(repo, *args, **kw).decode().strip()


def _init(repo: Path, branch: str) -> None:
    repo.mkdir(parents=True)
    git(repo, "init", "-q", "--template=", "--object-format=sha1", "-b", branch)


def _commit(repo: Path, message: str, when: str) -> str:
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--no-verify", "-m", message, when=when)
    return _out(repo, "rev-parse", "HEAD")


def _pr_head(repo: Path, base: str, path: str, data: bytes, s: Submission, when: str) -> str:
    """A PR head commit on top of `base` adding one file, built with plumbing so the
    worktree is never switched; kept at refs/pull/<n>/head as GitHub keeps it."""
    blob = _out(repo, "hash-object", "-w", "--no-filters", "--stdin", data=data)
    index = {"GIT_INDEX_FILE": str(repo / ".git" / f"fixture-pr-{s.pr}.index")}
    try:
        git(repo, "read-tree", base, env=index)
        git(repo, "update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", env=index)
        tree = _out(repo, "write-tree", env=index)
    finally:
        Path(index["GIT_INDEX_FILE"]).unlink(missing_ok=True)
    head = _out(repo, "commit-tree", tree, "-p", base, "-m", f"Add {s.login}'s solution for {s.problem}",
                when=when)
    git(repo, "update-ref", f"refs/pull/{s.pr}/head", head)
    return head


def _assert_checkout(repo: Path, branch: str, expected: dict[str, bytes]) -> None:
    """The index builder reads the working tree: it must equal the committed source tree
    byte for byte, be clean, and sit on the named branch."""
    if tree_files(repo) != expected:
        raise FixtureError(f"{repo}: replayed tree differs from the committed fixture tree")
    if _out(repo, "status", "--porcelain", "--untracked-files=all"):
        raise FixtureError(f"{repo}: working tree is not clean after the replay")
    if sorted(p for p in _out(repo, "ls-files", "-z").split("\0") if p) != sorted(expected):
        raise FixtureError(f"{repo}: tracked files differ from the fixture tree")
    if _out(repo, "symbolic-ref", "--short", "HEAD") != branch:
        raise FixtureError(f"{repo}: HEAD is not on {branch}")


# ---------------------------------------------------------------------------
# The repositories
# ---------------------------------------------------------------------------

def make_main(dst: Path, version: str = "v1", src: Path = HERE) -> dict[str, str]:
    """Replay main: the family, then each PR's head (refs/pull/<n>/head) and squash
    merge in time order, then for v2 the verifier bump. Returns event -> commit id
    (keys: family, head:<role>, merge:<role>, bump)."""
    _check_version(version)
    src, dst = Path(src), Path(dst)
    v1 = tree_files(src / "main")
    final = v1 if version == "v1" else tree_files(src / "main-v2")
    _init(dst, MAIN_BRANCH)
    commits: dict[str, str] = {}
    tip = ""
    for when, event, role in main_events(version):
        if event == "family":
            _write(dst, {p: b for p, b in v1.items() if "/solutions/" not in p})
            tip = commits[event] = _commit(dst, "feat: add the selftest fixture family", when)
        elif event == "bump":
            _clear_worktree(dst)
            _write(dst, final)
            tip = commits[event] = _commit(dst, "feat: bump the selftest verifier to version 2", when)
        else:
            s = ROLES[role]
            path, data = solution(role, src)
            if event.startswith("head:"):
                commits[event] = _pr_head(dst, tip, path, data, s, when)
            else:
                _write(dst, {path: data})
                tip = commits[event] = _commit(dst, f"Add {s.login}'s solution for {s.problem} (#{s.pr})", when)
    _assert_checkout(dst, MAIN_BRANCH, final)
    return commits


def run_files(src: Path = HERE) -> dict[str, list[str]]:
    """run_id -> the files its write job added to records: its record files
    (`<spec hex>.<run_id>.<p12>.json`, RULES 3.2) plus the manifests of specs it used
    first. Every file of the records tree belongs to exactly one run."""
    tree = tree_files(Path(src) / "records")
    names = {p: p.rsplit("/", 1)[1].split(".") for p in tree if p.startswith("records/")}
    out: dict[str, list[str]] = {}
    seen: set[str] = set()
    for run in RUNS:
        recs = sorted(p for p, parts in names.items() if len(parts) >= 3 and parts[1] == run.run_id)
        if not recs:
            raise FixtureError(f"no record files for run {run.run_id}")
        specs = sorted({f"specs/{names[p][0]}.json" for p in recs} - seen)
        missing = [p for p in specs if p not in tree]
        if missing:
            raise FixtureError(f"run {run.run_id} uses specs with no manifest: {missing}")
        out[run.run_id] = specs + recs
        seen.update(specs + recs)
    if seen != set(tree):
        raise FixtureError(f"records files that belong to no run: {sorted(set(tree) - seen)}")
    return out


def make_records(dst: Path, version: str = "v1", src: Path = HERE) -> str:
    """Replay the append-only records branch: one commit per write job, in run order.
    v1 stops before the reverify run; v2 includes it. Returns the head commit id."""
    _check_version(version)
    src, dst = Path(src), Path(dst)
    tree = tree_files(src / "records")
    per_run = run_files(src)
    _init(dst, RECORDS_BRANCH)
    expected: dict[str, bytes] = {}
    head = ""
    for run in runs(version):
        files = {p: tree[p] for p in per_run[run.run_id]}
        _write(dst, files)
        expected.update(files)
        n = sum(p.startswith("records/") for p in files)
        head = _commit(dst, f"{run.kind}: {n} evaluation(s) from {run.run_id}", run.written)
    _assert_checkout(dst, RECORDS_BRANCH, expected)
    return head


def make_repos(tmp_path: Path, version: str = "v1") -> tuple[Path, Path, str, str]:
    """Real `main` and `records` repositories at `version`, under tmp_path/main and
    tmp_path/records. The commit ids depend only on the committed fixture trees."""
    main_dir, records_dir = Path(tmp_path) / "main", Path(tmp_path) / "records"
    make_main(main_dir, version)
    records_sha = make_records(records_dir, version)
    return main_dir, records_dir, _out(main_dir, "rev-parse", "HEAD"), records_sha


def fresh_clone(src: Path, dst: Path) -> Path:
    """A from-scratch clone of a made repository (no shared objects)."""
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    git(dst.parent, "clone", "-q", "--no-hardlinks", str(Path(src).resolve()), str(dst.resolve()))
    return dst
