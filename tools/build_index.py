# /// script
# requires-python = ">=3.12"
# dependencies = ["pyyaml==6.0.2", "jsonschema==4.23.0", "referencing==0.35.1"]
# [tool.uv]
# exclude-newer = "2026-11-01T00:00:00Z"
# ///
"""Index builder (docs/build/PLAN.md section 2.4, contracts/RULES.md section 7).

    uv run tools/build_index.py --main DIR [--records DIR] --out DIR [--pending FILE] [--include-selftest]
                                [--base-url https://host/path/]

turns a `main` checkout and a `records` checkout (plus an optional pending.json snapshot of
open PRs) into problems.json, leaderboard.json and feed.xml. It runs no judge and reads no
earlier output: every claim is derived again from

- `main` at HEAD: problem.yaml, baselines, the solution files, decisions/ and catalog/;
- `records` at HEAD: the record files under records/ (specs/ is not needed);
- the exact bytes of pending.json.

Files on `main` are read from the working tree only where tools/oppcore.py needs a path
(problem.yaml, baselines, verifier, schema, formal/); the builder refuses a checkout whose
tracked files under those paths differ from HEAD. Solution files, decisions, catalog entries
and records are listed with `git ls-tree` and read as blobs of HEAD, so untracked or ignored
files never count and a symlink is never followed.

Reproducibility (check I1): `main_sha` and `records_sha` are `git rev-parse HEAD`;
`generated` is the committer time of `records_sha` (of `main_sha` without records); the date
of a "new problem" event is the committer time of the first commit in which the family's
problem.yaml was published, so `main` must be a full clone. JSON is oppcore.canonical_json;
the Atom 1.0 feed is written in a fixed element order, with links relative to the site root
or, given --base-url, absolute under it. Nothing reads the clock.

Everything in a solution file, a record, a decision or the pending snapshot is treated as
hostile data: JSON through oppcore.load_untrusted_json, YAML through oppcore.load_yaml_text,
schema validation before use, path binding checked against the content. A record that fails
any check is not used; it is reported on its result as an evaluation with outcome `error` and
code `unparseable-record`, and the build goes on. A broken problem.yaml, baseline, decision
or catalog entry on `main` (all reviewed files) fails the build instead, because skipping one
could hide a revocation or show a stronger claim than the evidence.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import logging
import os
import re
import subprocess
import sys
import urllib.parse
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import oppcore as o  # noqa: E402

log = logging.getLogger("build_index")

INDEX_CONTRACT = "opp-index/1"
PROBLEMS_CONTRACT = "opp-problems/1"
# The repository the "report an error" links point at. Moving the repository (DECISIONS D-002)
# changes this constant; it is not read from the environment so that two builds stay identical.
REPOSITORY = "hculap/Open-Physics-Problems"
# The feed is Atom 1.0 (RFC 4287; DECISIONS D-029 as corrected). Its ids and the namespace of its
# extension elements are tag: URIs (RFC 4151) under the fixed authority FEED_AUTHORITY (DECISIONS
# D-039 d): a name and the date its minter held it, written once and never derived from REPOSITORY,
# so a repository transfer or a site move changes no entry id. Nothing has to resolve.
FEED_AUTHORITY = "hculap.github.io,2026-11-30"
FEED_TAG = f"tag:{FEED_AUTHORITY}:open-physics-problems"
FEED_ID = f"{FEED_TAG}:recent-results"
FEED_NS = f"{FEED_TAG}:ns:index:1"
FEED_TYPES = ("record", "formalized", "resolved", "new-problem", "revoked")
FEED_LIMIT = 200

MAX_RECORD_BYTES = 1_000_000
MAX_DECISION_BYTES = 1_000_000
MAX_CATALOG_BYTES = 1_000_000
MAX_PENDING_BYTES = 64 * 1024 * 1024
UNPARSEABLE = "unparseable-record"
REASON_MAX = 500
LAST = "9999-12-31T23:59:59Z"           # sorts after every real UTC timestamp

_HEX64 = "[0-9a-f]{64}"
_ID = "[a-z0-9][a-z0-9-]{0,62}"
_RUN = r"gh-[0-9]{1,20}-[0-9]{1,6}"
SUB_RECORD = re.compile(rf"records/({_ID})/({_ID})/({_HEX64})/({_HEX64})\.({_RUN})\.([0-9a-f]{{12}})\.json")
REF_RECORD = re.compile(rf"records/({_ID})/({_ID})/reference/({_HEX64})\.({_RUN})\.json")
DECISION = re.compile(rf"decisions/({_ID})/({_ID})/({_HEX64}|instance)\.yaml")
CATALOG = re.compile(rf"catalog/([a-z0-9][a-z0-9-]{{0,80}})\.yaml")
READ_PATHS = ("problems", "formal", "contracts")   # paths oppcore reads from the working tree


class IndexError_(o.ContractError):
    """The inputs cannot produce an index (not a repository, dirty checkout, broken main file)."""


# ---------------------------------------------------------------------------
# git, isolated from the caller's GIT_* variables
# ---------------------------------------------------------------------------

def _git_env() -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_TERMINAL_PROMPT="0", LC_ALL="C", TZ="UTC")
    return env


def _git(repo: Path, *args: str, data: bytes | None = None) -> bytes:
    p = subprocess.run(["git", "-C", str(repo), *args], env=_git_env(), input=data,
                       capture_output=True, check=False)
    if p.returncode != 0:
        msg = p.stderr.decode("utf-8", "replace").strip().splitlines()
        raise IndexError_(f"git {args[0]} failed in {repo}: {msg[-1] if msg else 'exit ' + str(p.returncode)}")
    return p.stdout


def _git_text(repo: Path, *args: str) -> str:
    return _git(repo, *args).decode("utf-8", "replace").strip()


def _utc(epoch: str) -> str:
    return _dt.datetime.fromtimestamp(int(epoch), _dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class Checkout:
    """One repository at HEAD: its commit, commit time and tracked files."""
    root: Path
    sha: str
    time: str
    files: dict[str, tuple[str, str, int]]   # path -> (mode, blob id, size)

    @staticmethod
    def open(root: Path, what: str, clean: tuple[str, ...] = ()) -> "Checkout":
        root = Path(root)
        if not root.is_dir():
            raise IndexError_(f"{what} checkout {root} is not a directory")
        top = _git_text(root, "rev-parse", "--show-toplevel")
        if Path(top).resolve() != root.resolve():
            raise IndexError_(f"{what} checkout {root} is not the top of its own git repository (found {top})")
        sha = _git_text(root, "rev-parse", "--verify", "HEAD^{commit}")
        if not re.fullmatch(r"[0-9a-f]{40}", sha):
            raise IndexError_(f"{what} checkout {root}: HEAD is not a SHA-1 commit id ({sha[:80]!r})")
        time = _utc(_git_text(root, "show", "-s", "--format=%ct", sha))
        if clean:
            dirty = _git(root, "status", "--porcelain=v1", "-z", "--untracked-files=no", "--", *clean)
            if dirty.strip(b"\0"):
                first = dirty.split(b"\0")[0].decode("utf-8", "replace")
                raise IndexError_(f"{what} checkout {root} has tracked files that differ from HEAD ({first}); "
                                  "the index must describe exactly the commit it names")
        files: dict[str, tuple[str, str, int]] = {}
        out = _git(root, "ls-tree", "-r", "-l", "-z", "--full-tree", sha)
        for entry in out.split(b"\0"):
            if not entry:
                continue
            meta, _, path = entry.partition(b"\t")
            mode, _type, oid, size = meta.decode("ascii").split()
            files[path.decode("utf-8", "surrogateescape")] = (mode, oid, int(size) if size.isdigit() else -1)
        return Checkout(root, sha, time, files)

    def blobs(self, paths: list[str], limit: int) -> dict[str, bytes | None]:
        """Bytes of regular-file blobs at HEAD; None for a symlink, submodule or oversized blob."""
        want = []
        out: dict[str, bytes | None] = {}
        for p in paths:
            mode, oid, size = self.files[p]
            if mode not in ("100644", "100755") or size < 0 or size > limit:
                out[p] = None
            else:
                want.append((p, oid))
        if want:
            raw = _git(self.root, "cat-file", "--batch", data="".join(oid + "\n" for _, oid in want).encode())
            pos = 0
            for p, oid in want:
                nl = raw.index(b"\n", pos)
                header = raw[pos:nl].decode("ascii").split()
                size = int(header[2])
                out[p] = raw[nl + 1: nl + 1 + size]
                pos = nl + 1 + size + 1
        return out

    def under(self, prefix: str) -> list[str]:
        return sorted(p for p in self.files if p.startswith(prefix))


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def _dec_text(x: Fraction) -> str:
    """Exact decimal text of a rational with a terminating expansion (oppcore.dec grammar)."""
    d, k2, k5 = x.denominator, 0, 0
    while d % 2 == 0:
        d, k2 = d // 2, k2 + 1
    while d % 5 == 0:
        d, k5 = d // 5, k5 + 1
    if d != 1:
        raise o.ContractError(f"{x} has no finite decimal expansion")
    k = max(k2, k5)
    n = x.numerator * 10 ** k // x.denominator
    sign, digits = ("-" if n < 0 else ""), str(abs(n)).rjust(k + 1, "0")
    whole, frac = (digits[:-k], digits[-k:].rstrip("0")) if k else (digits, "")
    text = f"{sign}{whole}.{frac}" if frac else f"{sign}{whole}"
    assert o.dec(text) == x
    return text


def _score(e: o.Enclosure | None) -> dict | None:
    return None if e is None else {"lo": _dec_text(e.lo), "hi": _dec_text(e.hi)}


def _score_of(d: dict | None) -> dict | None:
    return None if not d else {"lo": d["lo"], "hi": d["hi"]}


def _p12(path: str) -> str:
    return o.sha256_hex(path.encode("utf-8"))[:12]


def _clip(text: str | None, limit: int = REASON_MAX) -> str | None:
    if text is None:
        return None
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _report_url(subject: str) -> str:
    return (f"https://github.com/{REPOSITORY}/issues/new?title="
            + urllib.parse.quote(f"Report an error: {subject}", safe=""))


def _no_meta() -> dict:
    return {"agent": "", "model": "", "human_role": ""}


# ---------------------------------------------------------------------------
# The model
# ---------------------------------------------------------------------------

@dataclass
class Entry:
    """One decision entry, with the file it came from."""
    kind: str
    data: dict
    path: str          # repository path of the decision file
    index: int         # position in the file's entries list


@dataclass
class Res:
    pid: str
    path: str
    sha: str
    login: str
    meta: dict
    derived_from: str | None
    records: list[dict] = field(default_factory=list)
    broken: list[dict] = field(default_factory=list)
    decisions: list[Entry] = field(default_factory=list)
    # derived
    first_seen: str | None = None
    first_seen_basis: str | None = None
    pr: int | None = None
    status: str = "awaiting-record"
    score: o.Enclosure | None = None
    score_text: dict | None = None
    deciding_run: str | None = None
    audit_flag: str | None = None
    revoked: bool = False
    sets_record: bool = False
    holds_record: bool = False
    duplicate_of: str | None = None
    claims: dict = field(default_factory=dict)

    @property
    def in_effect(self) -> bool:
        return self.status == "in-effect"

    @property
    def key(self) -> tuple[str, str]:
        return (self.sha, self.path)

    def priority(self) -> tuple:
        return (self.first_seen or LAST, self.pr if self.pr is not None else 10 ** 12, self.sha, self.path)

    def as_result(self) -> o.Result:
        return o.Result(self.login, self.sha, self.first_seen or LAST, self.pr, self.score, None, self.path)

    def file_ref(self) -> dict:
        return {"path": self.path, "submission_sha256": self.sha, "login": self.login}

    def event_id(self) -> str:
        return f"{self.pid}/{o.bare_hex(self.sha)}/{_p12(self.path)}"


@dataclass
class Inst:
    inst: o.Instance
    prob: dict
    selftest: bool
    counted: bool          # in lists, counters and events
    ranked: bool           # counted and not a warm-up
    spec_id: str = ""
    policy_id: str = ""
    objective: str = ""
    delta: Fraction = Fraction(0)
    baseline: dict | None = None
    reference: o.Enclosure | None = None
    reference_state: str = "none"
    results: list[Res] = field(default_factory=list)
    ref_records: list[dict] = field(default_factory=list)
    instance_decisions: list[Entry] = field(default_factory=list)
    pending: list[dict] = field(default_factory=list)
    holder: Res | None = None
    provisional: bool = False
    history: list[dict] = field(default_factory=list)

    @property
    def pid(self) -> str:
        return self.inst.problem_id

    @property
    def track(self) -> str:
        return self.prob["track"]

    @property
    def kind(self) -> str:
        return self.inst.kind

    @property
    def ordered(self) -> bool:
        return self.track == "numeric" and self.objective in ("minimize", "maximize")

    @property
    def reviewed_statement(self) -> bool:
        return self.track == "formal" and self.prob["statement"]["review"] == "reviewed"


# ---------------------------------------------------------------------------
# Reading main
# ---------------------------------------------------------------------------

def _families(main: Checkout) -> list[str]:
    fams = set()
    for p in main.files:
        m = re.fullmatch(rf"problems/({_ID})/problem\.yaml", p)
        if m:
            fams.add(m.group(1))
    return sorted(fams)


def _solution_meta(prob: dict, parsed: dict, data: bytes | None, family: str) -> tuple[dict, str | None]:
    """Self-reported agent, model, human_role and derived_from of a solution file (hostile)."""
    if data is None:
        return _no_meta(), None
    try:
        if parsed["track"] == "numeric":
            doc = o.load_untrusted_json(data, prob["verifier"]["max_solution_bytes"])
            if o.validate(doc, "solution"):
                return _no_meta(), None
            meta = doc["meta"]
            return ({"agent": meta["agent"], "model": meta["model"], "human_role": meta["human_role"]},
                    meta.get("derived_from"))
        if len(data) > prob["formal"]["max_solution_bytes"]:
            return _no_meta(), None
        head = o.parse_lean_header(data.decode("utf-8", errors="strict"), family, parsed["version"])
        derived = None if head["derived_from"] == "none" else head["derived_from"]
        return {"agent": head["agent"], "model": head["model"], "human_role": head["human_role"]}, derived
    except (o.ContractError, UnicodeDecodeError):
        return _no_meta(), None


def _load_decisions(main: Checkout) -> tuple[dict[tuple[str, str], list[Entry]], dict[str, list[Entry]]]:
    """decisions/<family>/<instance>/<sub hex>.yaml and .../instance.yaml, path-bound (RULES 3.3)."""
    per_sub: dict[tuple[str, str], list[Entry]] = {}
    per_inst: dict[str, list[Entry]] = {}
    paths = main.under("decisions/")
    blobs = main.blobs(paths, MAX_DECISION_BYTES)
    for path in paths:
        m = DECISION.fullmatch(path)
        if not m:
            log.warning("ignoring %s: not a decision file path (RULES 3.3)", path)
            continue
        data = blobs[path]
        if data is None:
            raise IndexError_(f"{path}: not a regular file within {MAX_DECISION_BYTES} bytes")
        try:
            doc = o.load_yaml_text(data.decode("utf-8", errors="strict"), path)
        except UnicodeDecodeError:
            raise IndexError_(f"{path}: not valid UTF-8") from None
        errs = o.validate(doc, "decision")
        if errs:
            raise IndexError_(f"{path}: " + "; ".join(errs[:5]))
        pid = f"{m.group(1)}/{m.group(2)}"
        if doc["problem"] != pid:
            raise IndexError_(f"{path}: names problem {doc['problem']!r}, its path names {pid}")
        name = m.group(3)
        want = None if name == "instance" else "sha256:" + name
        if doc["submission_sha256"] != want:
            raise IndexError_(f"{path}: submission_sha256 does not match the file name")
        entries = [Entry(e["kind"], e, path, i) for i, e in enumerate(doc["entries"])]
        if want is None:
            per_inst.setdefault(pid, []).extend(entries)
        else:
            per_sub.setdefault((pid, want), []).extend(entries)
    return per_sub, per_inst


def _load_catalog(main: Checkout) -> list[dict]:
    paths = [p for p in main.under("catalog/") if "/" not in p[len("catalog/"):]]
    blobs = main.blobs(paths, MAX_CATALOG_BYTES)
    out = []
    for path in paths:
        m = CATALOG.fullmatch(path)
        if not m:
            log.warning("ignoring %s: not a catalog entry path", path)
            continue
        data = blobs[path]
        if data is None:
            raise IndexError_(f"{path}: not a regular file within {MAX_CATALOG_BYTES} bytes")
        try:
            doc = o.load_yaml_text(data.decode("utf-8", errors="strict"), path)
        except UnicodeDecodeError:
            raise IndexError_(f"{path}: not valid UTF-8") from None
        errs = o.validate(doc, "catalog")
        if errs:
            raise IndexError_(f"{path}: " + "; ".join(errs[:5]))
        if doc["id"] != m.group(1):
            raise IndexError_(f"{path}: id {doc['id']!r} does not match the file name")
        out.append(doc)
    return out


def _published_date(main: Checkout, family: str) -> str:
    """Committer time of the first commit whose problems/<family>/problem.yaml is published or
    reviewed (the "new problem" date). Needs the full history of main."""
    rel = f"problems/{family}/problem.yaml"
    for line in _git_text(main.root, "log", "--reverse", "--format=%H %ct", main.sha, "--", rel).splitlines():
        commit, epoch = line.split()
        try:
            text = _git(main.root, "show", f"{commit}:{rel}").decode("utf-8", errors="strict")
            if o.load_yaml_text(text, rel).get("state") in ("published", "reviewed"):
                return _utc(epoch)
        except (IndexError_, o.ContractError, UnicodeDecodeError, AttributeError):
            continue
    return main.time


# ---------------------------------------------------------------------------
# Reading records
# ---------------------------------------------------------------------------

def _broken_evaluation(spec_hex: str, run_id: str, data: bytes | None, current_spec: str | None) -> dict:
    kind = "audit"
    if data is not None:
        try:
            doc = o.load_untrusted_json(data, MAX_RECORD_BYTES)
            k = doc.get("run", {}).get("kind") if isinstance(doc, dict) and isinstance(doc.get("run"), dict) else None
            if k in ("record", "reverify", "audit"):
                kind = k
        except o.ContractError:
            pass
    spec = "sha256:" + spec_hex
    return {"spec_id": spec, "run_id": run_id, "kind": kind, "outcome": "error", "score": None, "url": "",
            "current_spec": spec == current_spec, "code": UNPARSEABLE}


def _check_record(doc: Any, rel: str, reference: bool) -> str | None:
    """Why a parsed record file cannot be used, or None (schema, path binding, score)."""
    errs = o.validate(doc, "record")
    if errs:
        return "schema: " + errs[0]
    try:
        if reference:
            if doc["run"]["kind"] != "reference":
                return "a file under reference/ is not of kind reference"
            want = o.reference_record_path(doc["problem"], doc["spec"]["spec_id"], doc["run"]["run_id"])
        else:
            if doc["run"]["kind"] == "reference":
                return "a reference record outside reference/"
            sub = doc["submission"]
            want = o.record_path(doc["problem"], sub["sha256"], doc["spec"]["spec_id"], doc["run"]["run_id"],
                                 sub["path"])
        if want != rel:
            return f"its content belongs at {want}"
        o.run_order(doc["run"]["run_id"])
        if doc["result"].get("score"):
            o.Enclosure.of(doc["result"]["score"])
    except o.ContractError as exc:
        return str(exc)
    return None


@dataclass
class RecordSet:
    by_result: dict[tuple[str, str, str], list[dict]] = field(default_factory=dict)   # (pid, path, sha)
    broken: dict[tuple[str, str, str], list[tuple[str, str, bytes | None]]] = field(default_factory=dict)
    references: dict[str, list[dict]] = field(default_factory=dict)                   # pid -> reference records


def _load_records(records: Checkout | None) -> RecordSet:
    rs = RecordSet()
    if records is None:
        return rs
    paths = records.under("records/")
    blobs = records.blobs(paths, MAX_RECORD_BYTES)
    for rel in paths:
        m_sub, m_ref = SUB_RECORD.fullmatch(rel), REF_RECORD.fullmatch(rel)
        if not (m_sub or m_ref):
            log.warning("ignoring %s: not a record path (RULES 3.2)", rel)
            continue
        data = blobs[rel]
        doc, why = None, "not a regular file within the size limit"
        if data is not None:
            try:
                doc = o.load_untrusted_json(data, MAX_RECORD_BYTES)
                why = _check_record(doc, rel, reference=bool(m_ref))
            except o.ContractError as exc:
                why = str(exc)
        if m_ref:
            if why:
                log.warning("reference record %s is not used: %s", rel, why)
                continue
            rs.references.setdefault(f"{m_ref.group(1)}/{m_ref.group(2)}", []).append(doc)
            continue
        pid = f"{m_sub.group(1)}/{m_sub.group(2)}"
        if why:
            log.warning("record %s is not used: %s", rel, why)
            key = (pid, "sha256:" + m_sub.group(3), m_sub.group(6))
            rs.broken.setdefault(key, []).append((m_sub.group(4), m_sub.group(5), data))
            continue
        sub = doc["submission"]
        rs.by_result.setdefault((pid, sub["path"], sub["sha256"]), []).append(doc)
    return rs


def _load_pending(pending: bytes | None) -> dict | None:
    if pending is None:
        return None
    if not isinstance(pending, (bytes, bytearray)):
        raise TypeError("pending must be the exact bytes of the pending.json snapshot (PLAN 2.4)")
    doc = o.load_untrusted_json(bytes(pending), MAX_PENDING_BYTES)
    errs = o.validate(doc, "pending")
    if errs:
        raise IndexError_("pending.json: " + "; ".join(errs[:5]))
    return doc


# ---------------------------------------------------------------------------
# Derivation
# ---------------------------------------------------------------------------

def _evaluation(rec: dict, current_spec: str) -> dict:
    r = rec["result"]
    return {"spec_id": rec["spec"]["spec_id"], "run_id": rec["run"]["run_id"], "kind": rec["run"]["kind"],
            "outcome": r["outcome"], "score": _score_of(r.get("score")), "url": rec["run"]["url"],
            "current_spec": rec["spec"]["spec_id"] == current_spec, "code": r.get("code")}


def _derive_result(r: Res, current_spec: str) -> None:
    recs = sorted(r.records, key=lambda d: (o.run_order(d["run"]["run_id"]), d["spec"]["spec_id"]))
    r.records = recs
    if recs:   # RULES 5.6: the first_seen of the earliest record file, by run order
        first = recs[0]["submission"]
        r.first_seen, r.first_seen_basis, r.pr = first["first_seen"], first["first_seen_basis"], first["pr"]
    rc = o.reconcile(recs, current_spec)
    r.audit_flag = rc["audit_flag"]
    state = rc["state"]
    if state == "in-effect":
        score = rc["deciding"]["result"].get("score")
        r.score = o.Enclosure.of(score) if score else None
        r.score_text = _score_of(score)          # the record's own decimal text, never re-rendered
        r.deciding_run = rc["deciding"]["run"]["run_id"]
    status = {"in-effect": "in-effect", "rejected": "rejected", "record-failed": "record-failed"}.get(state)
    if status is None:
        earlier = any(d["run"]["kind"] in ("record", "reverify") and d["spec"]["spec_id"] != current_spec
                      for d in recs)
        status = "pending-reverification" if earlier else "awaiting-record"
    # RULES 3.3, through the frozen helper (the latest applicable entry, in list order, decides)
    r.revoked = o.is_revoked([dict(e.data, kind=e.kind) for e in r.decisions], r.path)
    r.status = "revoked" if r.revoked else status


def _applies(entries: list[Entry], kind: str) -> list[Entry]:
    return [e for e in entries if e.kind == kind]


def _replay(it: Inst, results: list[Res]) -> tuple[set[tuple[str, str]], Res | None]:
    """Record-setters and holder of `results` under the instance's policy (RULES 5.4 / 5.7).

    On the formal track nobody sets or holds anything while the statement is not `reviewed`: a
    proof of a provisional statement is recorded and shown as valid only, and credit starts at
    review (PRD L252, RULES 1.2, R-A-188; CONF4-02). So the instance has no `record`, no result
    `holds_record` or `sets_record`, and the history gets no `record` or `credit-change` entry,
    in leaderboard.json and problems.json alike. Once it is reviewed, the first proof holds."""
    if it.track == "formal" and not it.reviewed_statement:
        return set(), None
    by_key = {r.key: r for r in results}
    objs = [r.as_result() for r in results]
    if it.ordered:
        steps, holder = o.replay(it.objective, objs, it.reference, it.delta, reference_state=it.reference_state)
        setters = {(s.result.submission_sha256, s.result.path) for s in steps if s.result and s.sets_record}
    else:
        _, holder = o.first_wins(objs)
        setters = {(holder.submission_sha256, holder.path)} if holder else set()
    return setters, (by_key[(holder.submission_sha256, holder.path)] if holder else None)


def _history_item(kind: str, r: Res | None, reason: str, decision: str | None = None,
                  reference: dict | None = None) -> dict:
    """One history entry about result `r`, or about the reference (r None, its enclosure given)."""
    if r is None:
        return {"seq": 0, "kind": kind, "login": None, "path": None, "submission_sha256": None,
                "score": reference, "first_seen": None, "reason": _clip(reason), "decision": decision}
    return {"seq": 0, "kind": kind, "login": r.login, "path": r.path, "submission_sha256": r.sha,
            "score": r.score_text, "first_seen": r.first_seen, "reason": _clip(reason), "decision": decision}


def _derive_instance(it: Inst) -> None:
    for r in it.results:
        _derive_result(r, it.spec_id)
    # duplicates (RULES 2.1): the later copy by priority names the earliest file with the same bytes
    by_sha: dict[str, list[Res]] = {}
    for r in it.results:
        by_sha.setdefault(r.sha, []).append(r)
    for group in by_sha.values():
        group.sort(key=Res.priority)
        for r in group[1:]:
            r.duplicate_of = group[0].path

    # RULES 2.1 as amended by D-033: a copy never sets or holds a record and is never credited, also
    # once the earlier file is revoked by path. It stays in effect and visible with its evaluations,
    # but it takes no part in the replay, the credit history or any count.
    eff = sorted((r for r in it.results if r.in_effect and r.duplicate_of is None), key=Res.priority)
    setters, holder = _replay(it, eff)
    for r in eff:
        r.sets_record = r.key in setters
        r.holds_record = holder is r
    it.holder = holder
    if holder is not None:     # RULES 5.4.7: an earlier open PR on the instance makes the holding provisional
        it.provisional = any(p["earliest_run"] is not None and p["earliest_run"] < holder.first_seen
                             for p in it.pending)

    resolved_instance = bool(_applies(it.instance_decisions, "resolved"))
    for r in it.results:
        confirmed = bool(_applies(r.decisions, "literature-confirmed"))
        credited = r.in_effect and r.duplicate_of is None     # D-033: a copy is valid and claims nothing more
        literature = "none"
        if credited and it.ordered and r.score is not None:
            literature = o.literature_claim(it.objective, r.score, it.baseline, it.delta, confirmed,
                                            reference_current=it.reference_state == "current")
        formalized = "none"
        if credited and it.track == "formal":
            formalized = "formalized" if it.reviewed_statement else "valid-provisional-statement"
        resolved = credited and (
            bool(_applies(r.decisions, "resolved")) or (resolved_instance and r.holds_record and not it.ordered))
        if it.track == "formal" and not it.reviewed_statement:
            resolved = False          # PRD Formal track: no credit before the statement is reviewed
        r.claims = {"valid": r.in_effect, "platform_record": it.ordered and r.holds_record,
                    "literature": literature, "formalized": formalized, "resolved": resolved}
        derivative = _applies(r.decisions, "derivative")
        if derivative and derivative[-1].data.get("derived_from"):
            r.derived_from = derivative[-1].data["derived_from"]
    _history(it, eff, setters)


def _history(it: Inst, eff: list[Res], setters: set[tuple[str, str]]) -> None:
    h: list[dict] = []
    rec = (it.baseline or {}).get("recomputed")
    if it.reference_state == "current":
        h.append(_history_item("literature", None, "recomputed reference: our judge on the published configuration",
                               reference=_score_of(rec)))
    elif it.reference_state in ("stale", "unverified"):
        # RULES 5.3: both states show "reference pending re-verification" and set no record
        if it.reference_state == "stale":
            why = "recomputed under an earlier spec_id"
        elif rec is None:
            why = "the baseline names a reference configuration that has not been recomputed yet"
        else:
            why = ("no accepted reference record on records backs the recomputed values "
                   "(same spec, run, configuration hash and source, same enclosure)")
        h.append(_history_item(f"reference-{it.reference_state}", None,
                               f"reference pending re-verification: {why}; "
                               "no result sets a record until it is recomputed", reference=_score_of(rec)))
    delta = _dec_text(it.delta)
    for r in eff:
        if r.key in setters:
            reason = (f"beats the best earlier bound by more than min_improvement {delta}" if it.ordered
                      else "first accepted result by priority")
            h.append(_history_item("record", r, reason))
    # credit changes in the order the results were recorded (review order): a result recorded
    # later with earlier priority takes the record from one recorded before it (RULES 5.4, F8)
    arrival = sorted(eff, key=lambda r: (o.run_order(r.deciding_run), r.priority()))
    seen: list[Res] = []
    before: set[tuple[str, str]] = set()
    for r in arrival:
        seen.append(r)
        now, _ = _replay(it, sorted(seen, key=Res.priority))
        for lost in sorted((x for x in seen if x.key in before - now), key=Res.priority):
            h.append(_history_item("credit-change", lost,
                                   f"record credit withdrawn: {r.login}'s result (first seen {r.first_seen}) "
                                   "was recorded later but has priority"))
        before = now
    # revocations and reinstatements, and the credit they move
    revoked = [r for r in it.results if r.revoked and r.score is not None and r.duplicate_of is None]
    if revoked:
        with_all, _ = _replay(it, sorted(eff + revoked, key=Res.priority))
        gained = sorted((r for r in eff if r.key in setters - with_all), key=Res.priority)
        cause = next((x for x in sorted(revoked, key=Res.priority) if x.key in with_all), revoked[0])
        cause_decision = _applies(cause.decisions, "revocation")[-1].path
        for r in gained:
            h.append(_history_item("credit-change", r, f"record credit after the revocation of {cause.login}'s result",
                                   decision=cause_decision))
    items = [(e.path, e.index, r) for r in it.results for e in r.decisions
             if e.kind in ("revocation", "reinstatement")]
    for path, index, r in sorted(items, key=lambda t: (t[0], t[1], t[2].path)):
        e = next(x for x in r.decisions if x.path == path and x.index == index)
        h.append(_history_item("revoked" if e.kind == "revocation" else "reinstated", r, e.data["reason"],
                               decision=path))
    for i, item in enumerate(h):
        item["seq"] = i
    it.history = h


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

def _baseline_out(it: Inst) -> dict | None:
    b = it.baseline
    if b is None:
        return None
    interval = None
    if b.get("published"):
        interval = _score(o.published_interval(b["published"], it.objective))
    return {"published": b["published"], "published_interval": interval, "recomputed": _score_of(b.get("recomputed")),
            "reference_state": it.reference_state, "discrepancy_note": b.get("discrepancy_note")}


def _record_out(it: Inst) -> dict | None:
    h = it.holder
    if h is None:
        return None
    return {"score": h.score_text, "login": h.login, "first_seen": h.first_seen, "provisional": it.provisional,
            "claims": h.claims, "submission_sha256": h.sha, "path": h.path}


def _result_out(r: Res, current_spec: str) -> dict:
    evals = [_evaluation(d, current_spec) for d in r.records] + r.broken
    evals.sort(key=lambda e: (o.run_order(e["run_id"]), e["spec_id"], e["kind"], e["code"] or ""))
    return {"path": r.path, "submission_sha256": r.sha, "login": r.login, "pr": r.pr, "first_seen": r.first_seen,
            "first_seen_basis": r.first_seen_basis, "status": r.status, "in_effect": r.in_effect,
            "score": r.score_text, "sets_record": r.sets_record, "holds_record": r.holds_record,
            "claims": r.claims, "audit_flag": r.audit_flag, "duplicate_of": r.duplicate_of,
            "derived_from": r.derived_from, "meta": r.meta, "evaluations": evals}


def _instance_out(it: Inst) -> dict:
    results = sorted(it.results, key=Res.priority)
    return {"id": it.pid, "family": it.inst.family, "kind": it.kind, "spec_id": it.spec_id,
            "policy_id": it.policy_id, "selftest": it.selftest, "baseline": _baseline_out(it),
            "record": _record_out(it), "history": it.history,
            "results": [_result_out(r, it.spec_id) for r in results],
            "pending": [{k: p[k] for k in ("pr", "login", "path", "earliest_run")} for p in it.pending],
            "pending_reverification": [r.file_ref() for r in sorted(results, key=lambda x: x.path)
                                       if r.status == "pending-reverification"],
            "awaiting_record": [r.file_ref() for r in sorted(results, key=lambda x: x.path)
                                if r.status == "awaiting-record"]}


def declares_derivation(r: Res) -> bool:
    """DECISIONS D-039 (a), amending D-031: a result is an improvement when it declares that it builds
    on something, whatever it names: a merged result, `literature:<family>/<instance>`, or a hash
    that no file on main carries (that breaks the open-PR rule, but the derivation was declared).
    It is an original only when `derived_from` is none, after any `derivative` decision. This splits
    the results that count; which results count at all is `origin`'s rule (D-047)."""
    return bool(r.derived_from)


# `origin` returns one of COUNTED, or the reason a result counts in no ranking (one of UNCOUNTED).
# build_site labels every result with the same call on leaderboard.json, so a page never shows an
# origin that the counts do not hold (CONF3-02).
COUNTED = ("original", "improvement")
UNCOUNTED = ("not-in-effect", "copy", "self-test", "warm-up", "no-record", "provisional-statement", "not-first")


def origin_facts(prob: dict, kind: str, ranked: bool) -> dict:
    """The instance facts `origin` needs, from problem.yaml and the instance kind. `ranked` is
    "counted and not a warm-up": the index passes its own flag (self-tests count only with
    --include-selftest); the site passes `not selftest and kind != "warmup"`, as the deployed
    index is built without that switch (RULES 7)."""
    return {"ranked": ranked, "warmup": kind == "warmup",
            "ordered": prob["track"] == "numeric" and prob["objective"] in ("minimize", "maximize"),
            "provisional_statement": (prob["track"] == "formal"
                                      and (prob.get("statement") or {}).get("review") != "reviewed")}


def origin(*, in_effect: bool, duplicate_of: str | None, sets_record: bool, holds_record: bool,
           derived_from: str | None, ranked: bool, warmup: bool, ordered: bool,
           provisional_statement: bool) -> str:
    """How one result counts in the origin split: "original" or "improvement" (COUNTED), or why it
    counts in no ranking (UNCOUNTED). DECISIONS D-031 as amended by D-039 (a) and D-047; RULES 5.7.

    - Only a result in effect counts, and a byte copy of an earlier file (RULES 2.1) is neither:
      it discovered nothing and improved nothing (D-033).
    - Warm-ups and self-tests (without the switch) count in no ranking.
    - On a minimize or maximize instance only a result that set a record in the priority-order
      replay counts (D-047): a baseline reproduction, or any result that set no record, counts in
      no ranking, whatever its derived_from says.
    - On a satisfy, theorem or formalize instance the first correct result holds the credit and a
      later one is valid and counted in no ranking (RULES 5.7, `oppcore.first_wins`: the holder
      `_derive_instance` already computed). On the formal track nothing counts before the
      statement is `reviewed` (PRD L252: credit starts then): `_replay` names no holder until
      then, and every proof gets the reason "provisional-statement", not "not-first".

    The result and instance facts are plain values, so build_index (from its model) and build_site
    (from leaderboard.json and problem.yaml) apply this one rule."""
    if not in_effect:
        return "not-in-effect"
    if duplicate_of is not None:
        return "copy"
    if not ranked:
        return "warm-up" if warmup else "self-test"
    if ordered:
        if not sets_record:
            return "no-record"
    elif provisional_statement:
        return "provisional-statement"
    elif not holds_record:
        return "not-first"
    return "improvement" if derived_from else "original"


def _origins(insts: list[Inst]) -> dict[str, dict[str, int]]:
    """Original discovery and later improvement per login, by `origin`, after every instance has
    been derived (a `derivative` decision may have replaced derived_from)."""
    out: dict[str, dict[str, int]] = {}
    for it in insts:
        facts = origin_facts(it.prob, it.kind, it.ranked)
        for r in it.results:
            kind = origin(in_effect=r.in_effect, duplicate_of=r.duplicate_of, sets_record=r.sets_record,
                          holds_record=r.holds_record, derived_from=r.derived_from, **facts)
            if kind in COUNTED:
                row = out.setdefault(r.login, {"originals": 0, "improvements": 0})
                row[kind + "s"] += 1
    return out


def _counts(insts: list[Inst], fams: dict[str, dict], counted_fam: dict[str, bool], catalog: list[dict],
            per_sub: dict, per_inst: dict) -> tuple[list[dict], list[dict]]:
    zero = {"records_held": 0, "records_set": 0, "formalized": 0, "open_resolved": 0, "problems": 0,
            "verifiers": 0, "statements": 0, "bugs": 0, "catalog": 0, "originals": 0, "improvements": 0}
    people: dict[str, dict] = {}
    agents: dict[tuple[str, str], dict] = {}

    def person(login: str) -> dict:
        return people.setdefault(login, {"login": login, **zero})

    def pair(r: Res) -> tuple[str, str] | None:
        return (r.meta["agent"], r.meta["model"]) if r.meta["agent"] or r.meta["model"] else None

    def agent(key: tuple[str, str] | None, count: str) -> None:
        if key is not None:
            row = agents.setdefault(key, {"agent": key[0], "model": key[1], "records_held": 0, "records_set": 0,
                                          "formalized": 0, "self_reported": True})
            row[count] += 1

    for it in insts:
        if not it.ranked:
            continue
        if it.ordered:     # RULES 5.4.5: distinct instances, from the replay only
            setters = [r for r in it.results if r.sets_record]
            for login in sorted({r.login for r in setters}):
                person(login)["records_set"] += 1
            for key in sorted({k for k in map(pair, setters) if k}):
                agent(key, "records_set")
            if it.holder:
                person(it.holder.login)["records_held"] += 1
                agent(pair(it.holder), "records_held")
        elif it.track == "formal" and it.kind == "formalize" and it.reviewed_statement and it.holder:
            person(it.holder.login)["formalized"] += 1
            agent(pair(it.holder), "formalized")
        for login in sorted({r.login for r in it.results if r.claims.get("resolved")}):
            person(login)["open_resolved"] += 1
    for login, row in sorted(_origins(insts).items()):
        person(login).update(row)
    for fam, prob in sorted(fams.items()):          # RULES 9
        if not counted_fam[fam]:
            continue
        if prob.get("proposer"):
            person(prob["proposer"])["problems"] += 1
            if prob["track"] == "formal":
                person(prob["proposer"])["statements"] += 1
        if prob["track"] == "numeric" and prob.get("verifier_author"):
            person(prob["verifier_author"])["verifiers"] += 1
    for entry in catalog:
        # `agent` is a reserved marker for agent-written drafts, never a GitHub login (D-030)
        if entry["state"] in ("published", "reviewed") and entry.get("added_by") not in (None, "", "agent"):
            person(entry["added_by"])["catalog"] += 1
    for entries in list(per_sub.values()) + list(per_inst.values()):
        for e in entries:
            fam = e.path.split("/")[1]
            if e.kind == "bug-credit" and e.data.get("login") and counted_fam.get(fam):
                person(e.data["login"])["bugs"] += 1
    rows = [p for p in people.values() if any(p[k] for k in zero)]
    arows = [a for a in agents.values() if a["records_held"] or a["records_set"] or a["formalized"]]
    return (sorted(rows, key=lambda p: (p["login"].lower(), p["login"])),
            sorted(arows, key=lambda a: (a["agent"], a["model"])))


def _events(main: Checkout, insts: list[Inst], fams: dict[str, dict], listed_fam: dict[str, bool]) -> list[dict]:
    ev: list[dict] = []
    for it in insts:
        if not it.counted:
            continue
        for r in it.results:
            if r.in_effect:
                if r.sets_record and it.ordered:
                    ev.append({"type": "record", "id": r.event_id(), "login": r.login, "date": r.first_seen,
                               "detail": f"{it.pid}: [{r.score_text['lo']}, {r.score_text['hi']}]"})
                elif (r.holds_record and it.track == "formal" and it.kind == "formalize"
                      and it.reviewed_statement):
                    ev.append({"type": "formalized", "id": r.event_id(), "login": r.login, "date": r.first_seen,
                               "detail": it.pid})
                else:
                    ev.append({"type": "result", "id": r.event_id(), "login": r.login, "date": r.first_seen,
                               "detail": it.pid})
            for e in r.decisions:
                if e.kind == "revocation":
                    ev.append({"type": "revoked", "id": f"{e.path}#{e.index}/{_p12(r.path)}", "login": r.login,
                               "date": e.data["date"], "detail": _clip(e.data["reason"], 200)})
                if e.kind == "resolved" and r.claims.get("resolved"):
                    ev.append({"type": "resolved", "id": f"{e.path}#{e.index}/{_p12(r.path)}", "login": r.login,
                               "date": e.data["date"], "detail": it.pid})
        for e in it.instance_decisions:
            if e.kind == "resolved":
                ev.append({"type": "resolved", "id": f"{e.path}#{e.index}", "login": None,
                           "date": e.data["date"], "detail": it.pid})
        for p in it.pending:
            ev.append({"type": "pending-review", "id": f"{it.pid}/pr-{p['pr']}/{_p12(p['path'])}", "login": p["login"],
                       "date": p["earliest_run"] or p["created_at"], "detail": it.pid})
    for fam, prob in sorted(fams.items()):
        if listed_fam.get(fam):
            ev.append({"type": "new-problem", "id": fam, "login": prob.get("proposer"),
                       "date": _published_date(main, fam), "detail": prob["title"]})
    ev.sort(key=lambda e: (e["date"], e["type"], e["id"]))
    ev.reverse()
    return ev


def _xml(text: str) -> str:
    return (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;"))


def _event_page(e: dict) -> str:
    """Site-relative path of the page an event is about (build_site's layout: p/<family>/ and
    p/<family>/<instance>/). Ids: <pid>/..., decisions/<f>/<i>/..., <family>."""
    parts = e["id"].split("/")
    if e["type"] == "new-problem":
        return f"p/{parts[0]}/"
    if parts[0] == "decisions":
        parts = parts[1:]
    return f"p/{parts[0]}/{parts[1]}/"


_HOST_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
_PATH_SEGMENT = re.compile(r"[A-Za-z0-9._~-]{1,100}")
_NUMERIC_LABEL = re.compile(r"[0-9]+|0x[0-9a-f]*")


def normalize_base_url(base_url: str | None) -> str | None:
    """The deployed address as `https://host[/path]/` (DECISIONS D-032), or None when none is given.
    A missing final slash is added. Refused: any other scheme, credentials, a port, a query or a
    fragment, an empty string, and characters outside a lowercase DNS host and plain path segments."""
    if base_url is None:
        return None
    if not isinstance(base_url, str) or len(base_url) > 300:
        raise IndexError_("--base-url must be https://host[/path]/")
    m = re.fullmatch(r"https://([^/]+)((?:/[^/]+)*)/?", base_url)
    labels = m.group(1).split(".") if m else []
    segments = m.group(2).split("/")[1:] if m else []
    # D-039 (e): a DNS host name. A host whose last label is a number (decimal or 0x hex) is an IPv4
    # address to a browser (the WHATWG URL "ends in a number" rule), in every spelling the label
    # pattern lets through; IPv6 literals, userinfo, a port, a query and a fragment already fail the
    # label and segment patterns.
    if not m or len(labels) < 2 or not all(_HOST_LABEL.fullmatch(x) for x in labels) \
            or _NUMERIC_LABEL.fullmatch(labels[-1]) \
            or not all(_PATH_SEGMENT.fullmatch(s) and s not in (".", "..") for s in segments):
        raise IndexError_(f"--base-url must be https://host[/path]/ (a lowercase DNS host name, not an IP "
                          f"address; no port, userinfo, query or fragment), got {base_url[:80]!r}")
    return f"https://{m.group(1)}{m.group(2)}/"


def _feed(generated: str, main_sha: str, records_sha: str | None, events: list[dict],
          base_url: str | None = None) -> bytes:
    """Atom 1.0. Links are absolute under `base_url`; without it they are relative to the feed's own
    address, which is the site root where build_site publishes feed.xml. Ids never depend on it."""
    titles = {"record": "New platform record", "formalized": "Known result formalized",
              "resolved": "Open problem resolved", "new-problem": "New problem", "revoked": "Result revoked"}
    base = base_url or ""
    lines = ['<?xml version="1.0" encoding="utf-8"?>',
             f'<feed xmlns="http://www.w3.org/2005/Atom" xmlns:opp="{FEED_NS}">',
             f"<id>{FEED_ID}</id>",
             "<title>Open Physics Problems: Recent results</title>",
             f"<updated>{generated}</updated>",
             "<author><name>Open Physics Problems</name></author>",
             f'<link rel="alternate" type="text/html" href="{_xml(base or "./")}"/>',
             f'<link rel="self" type="application/atom+xml" href="{_xml(base + "feed.xml")}"/>',
             f'<generator version="{INDEX_CONTRACT}">tools/build_index.py</generator>',
             f"<opp:main_sha>{main_sha}</opp:main_sha>",
             f"<opp:records_sha>{records_sha or ''}</opp:records_sha>"]
    shown = [e for e in events if e["type"] in FEED_TYPES][:FEED_LIMIT]
    for e in shown:
        when = e["date"] if "T" in e["date"] else e["date"] + "T00:00:00Z"
        subject = e["detail"] or ""
        lines += ["<entry>",
                  f"<id>{_xml(FEED_ID + ':' + e['type'] + ':' + e['id'])}</id>",
                  f"<title>{_xml(titles[e['type']] + (': ' + subject if subject else ''))}</title>",
                  f"<updated>{_xml(when)}</updated>",
                  f'<category term="{_xml(e["type"])}"/>']
        if e.get("login"):
            lines.append(f"<author><name>{_xml(e['login'])}</name></author>")
        lines += [f'<link rel="alternate" type="text/html" href="{_xml(base + _event_page(e))}"/>',
                  f"<summary>{_xml(e['detail'] or titles[e['type']])}</summary>",
                  "</entry>"]
    lines.append("</feed>")
    return ("\n".join(lines) + "\n").encode("utf-8")


# ---------------------------------------------------------------------------
# build()
# ---------------------------------------------------------------------------

def build(main_dir: Path, records_dir: Path | None, pending: bytes | None = None,
          include_selftest: bool = False, *, base_url: str | None = None) -> dict[str, bytes]:
    """PLAN 2.4. Returns {"problems.json", "leaderboard.json", "feed.xml"} as bytes.

    `base_url` (the deployed address, DECISIONS D-032) makes the feed's links and the `url` of every
    problems.json item absolute (D-039 b); it changes no byte of leaderboard.json and no feed id.
    Without it those links are relative to the site root, where build_site publishes both files."""
    base_url = normalize_base_url(base_url)
    main = Checkout.open(Path(main_dir), "main", clean=READ_PATHS)
    if _git_text(main.root, "rev-parse", "--is-shallow-repository") == "true":
        raise IndexError_(f"main checkout {main.root} is shallow; the index needs its full history "
                          "(the date a problem was published)")
    records = Checkout.open(Path(records_dir), "records") if records_dir is not None else None
    snapshot = _load_pending(pending)
    generated = records.time if records else main.time
    # the solution path rules and track switches of the main being indexed; the frozen copy next
    # to oppcore when that checkout carries no contracts/ (the Step 0 fixture repositories)
    policy = o.load_path_policy(main.root if "contracts/path-policy.yaml" in main.files else None)
    per_sub, per_inst = _load_decisions(main)
    rs = _load_records(records)
    catalog = _load_catalog(main)

    fams: dict[str, dict] = {}
    counted_fam: dict[str, bool] = {}
    listed_fam: dict[str, bool] = {}
    insts: list[Inst] = []
    for fam in _families(main):
        prob = o.load_problem(main.root, fam)
        fams[fam] = prob
        selftest = prob.get("selftest") is True
        draft = prob["state"] == "draft"
        built = selftest or not draft
        counted_fam[fam] = (selftest and include_selftest) or (not selftest and not draft)
        listed_fam[fam] = not selftest and not draft
        if not built:
            continue
        for inst in o.instances(main.root, fam):
            if inst.state == "draft" and not selftest:
                continue
            warm = inst.kind == "warmup"
            it = Inst(inst, prob, selftest, counted_fam[fam], counted_fam[fam] and not warm)
            pid = inst.problem_id
            it.spec_id = o.spec_id(main.root, pid)
            pre = o.policy_preimage(main.root, pid)
            it.policy_id = o.sha256_id(o.canonical_json(pre))
            it.objective, it.delta = pre["objective"], o.dec(pre["min_improvement"])
            it.baseline = o.load_baseline(main.root, pid)
            it.ref_records = rs.references.get(pid, [])
            it.reference, it.reference_state = o.reference_state(it.baseline, it.spec_id, it.ref_records)
            it.instance_decisions = per_inst.get(pid, [])
            insts.append(it)
    by_pid = {it.pid: it for it in insts}

    # results: the solution files on main at HEAD (RULES 4: a record counts only for a file on main)
    for fam in sorted(fams):
        prob = fams[fam]
        paths = main.under(f"problems/{fam}/solutions/")
        limit = (prob["verifier"]["max_solution_bytes"] if prob["track"] == "numeric"
                 else prob["formal"]["max_solution_bytes"])
        blobs = main.blobs(paths, max(limit, MAX_RECORD_BYTES))
        for path in paths:
            parsed = o.parse_solution_path(path, policy)
            if not parsed or parsed["family"] != fam or parsed["track"] != prob["track"]:
                log.warning("ignoring %s: not a solution path of %s", path, fam)
                continue
            iid = parsed["instance"] if parsed["track"] == "numeric" else f"v{parsed['version']}"
            it = by_pid.get(f"{fam}/{iid}")
            if it is None:     # a draft instance, an unknown one, or an earlier statement version (R-B-246)
                continue
            data = blobs[path]
            if data is None:
                log.warning("ignoring %s: not a regular file within the size limit", path)
                continue
            meta, derived = _solution_meta(prob, parsed, data, fam)
            r = Res(it.pid, path, o.sha256_id(data), parsed["login"], meta, derived)
            r.records = rs.by_result.pop((it.pid, path, r.sha), [])
            for spec_hex, run_id, raw in rs.broken.pop((it.pid, r.sha, _p12(path)), []):
                r.broken.append(_broken_evaluation(spec_hex, run_id, raw, it.spec_id))
            subs = per_sub.get((it.pid, r.sha), [])
            keep = {id(d) for d in o.applicable_entries([e.data for e in subs], path)}
            r.decisions = [e for e in subs if id(e.data) in keep]
            it.results.append(r)
    for (pid, path, sha), recs in sorted(rs.by_result.items()):
        log.warning("%d record(s) for %s (%s) count for nothing: that file is not on main with that hash",
                    len(recs), path, sha)

    # open PRs from the snapshot (RULES 5.4.7, 5.6)
    for pr in (snapshot or {}).get("prs", []):
        for f in pr["files"]:
            it = by_pid.get(f["problem"] or "")
            parsed = o.parse_solution_path(f["path"], policy)
            if it is None or f["status"] != "A" or not parsed:
                continue
            iid = parsed["instance"] if parsed["track"] == "numeric" else f"v{parsed['version']}"
            if f"{parsed['family']}/{iid}" != it.pid:
                continue
            it.pending.append({"pr": pr["number"], "login": pr["author"], "path": f["path"],
                               "earliest_run": f["earliest_run"], "created_at": pr["created_at"]})
    for it in insts:
        it.pending.sort(key=lambda p: (p["earliest_run"] or LAST, p["pr"], p["path"]))
        _derive_instance(it)

    people, agents = _counts(insts, fams, counted_fam, catalog, per_sub, per_inst)
    events = _events(main, insts, fams, listed_fam)
    records_sha = records.sha if records else None
    leaderboard = {"contract": INDEX_CONTRACT, "generated": generated, "main_sha": main.sha,
                   "records_sha": records_sha,
                   "pending_snapshot": o.sha256_id(bytes(pending)) if pending is not None else None,
                   "people": people, "agents": agents,
                   "instances": [_instance_out(it) for it in sorted(insts, key=lambda i: i.pid)],
                   "events": events}
    problems = _problems_index(main, generated, records_sha, policy, fams, listed_fam, insts, catalog, base_url)
    for doc, name in ((leaderboard, "leaderboard"), (problems, "problems-index")):
        errs = o.validate(doc, name)
        if errs:
            raise IndexError_(f"{name} output does not validate: " + "; ".join(errs[:5]))
    return {"problems.json": o.canonical_json(problems), "leaderboard.json": o.canonical_json(leaderboard),
            "feed.xml": _feed(generated, main.sha, records_sha, events, base_url)}


def known_gaps(doc: dict, where: str) -> list[str]:
    """D-040 (c): the gaps the agents' source check found, as the file lists them (`known_gaps`,
    plain strings). Copied, never filled in; none is an empty list."""
    gaps = doc.get("known_gaps") if isinstance(doc, dict) else None
    if gaps is None:
        return []
    if not isinstance(gaps, list) or not all(isinstance(g, str) for g in gaps):
        raise IndexError_(f"{where}: known_gaps must be a list of strings")
    return list(gaps)


def reviewed_by_person(state: str) -> bool:
    """problems.json `reviewed_by_person` (DECISIONS D-040 c, D-043): true exactly for `state:
    reviewed`, which only a person's review decision sets (RULES 1.3), whatever an older
    `published_by` block says. A published item is never reviewed by a person; when its
    `published_by.read_by_person` is false its pages also carry the label (build_site)."""
    return state == "reviewed"


def _problems_index(main: Checkout, generated: str, records_sha: str | None, policy: dict, fams: dict[str, dict],
                    listed_fam: dict[str, bool], insts: list[Inst], catalog: list[dict],
                    base_url: str | None = None) -> dict:
    base = base_url or ""     # D-039 (b): `url` is the page build_site writes, under --base-url when given
    tracks = policy.get("tracks", {})
    open_track = {t: tracks.get(t) == "open" for t in ("numeric", "formal")}
    items = []
    group_fams: dict[str, set] = {g: set() for g in o.GROUPS}
    group_insts: dict[str, int] = {g: 0 for g in o.GROUPS}
    drafts = 0
    for fam, prob in fams.items():
        if prob.get("selftest"):
            continue
        if prob["state"] == "draft":
            drafts += 1
        elif prob["track"] == "numeric":
            drafts += sum(1 for i in prob["instances"] if i.get("state") == "draft")
    for it in sorted(insts, key=lambda i: i.pid):
        if not listed_fam.get(it.inst.family):
            continue
        prob = it.prob
        group = o.problem_group(prob, it.kind)
        group_fams[group].add(it.inst.family)
        group_insts[group] += 1
        in_effect = [r for r in it.results if r.in_effect]
        activity = ("has-results" if in_effect else "pending-review" if it.pending
                    else "attempted" if it.results else "untouched")
        h = it.holder
        items.append({
            "id": it.pid, "family": it.inst.family, "title": prob["title"], "group": group, "kind": it.kind,
            "track": prob["track"], "fields": prob["fields"], "source": prob["source"],
            "difficulty": prob["difficulty"], "state": prob["state"],
            "reviewed_by_person": reviewed_by_person(prob["state"]),   # the family's published_by covers it
            "known_gaps": known_gaps(prob, f"problems/{it.inst.family}/problem.yaml"),
            "scientific_status": prob.get("scientific_status", "open"), "activity": activity,
            "prize": prob.get("prize") is not None, "spec_id": it.spec_id, "policy_id": it.policy_id,
            "accepts_submissions": open_track[prob["track"]] and it.inst.state != "draft",
            "statement_review": prob["statement"]["review"] if prob["track"] == "formal" else None,
            "record": None if h is None else {"login": h.login, "score": h.score_text,
                                              "provisional": it.provisional, "first_seen": h.first_seen},
            "baseline": _baseline_out(it), "url": f"{base}p/{it.pid}/", "bundle": None,
            "report_url": _report_url(it.pid)})
    cat_out = []
    live = {f for f, ok in listed_fam.items() if ok}
    unverifiable = 0
    for entry in sorted(catalog, key=lambda e: e["id"]):
        if entry["state"] == "draft":
            drafts += 1
            continue
        if entry["id"] not in live:         # R-A-59: a catalog entry with a live family leaves this group
            unverifiable += 1
        cat_out.append({"id": entry["id"], "title": entry["title"], "state": entry["state"],
                        "reviewed_by_person": reviewed_by_person(entry["state"]),
                        "known_gaps": known_gaps(entry, f"catalog/{entry['id']}.yaml"),
                        "status": entry["status"], "status_checked": entry["status_checked"],
                        "fields": entry["fields"], "sources": entry["sources"], "url": f"{base}catalog/{entry['id']}/",
                        "report_url": _report_url("catalog/" + entry["id"])})
    accepts = {"open-record": open_track["numeric"], "open-object": open_track["numeric"],
               "open-theorem": open_track["formal"], "known-formalize": open_track["formal"],
               "open-unverifiable": False, "warmup": open_track["numeric"] or open_track["formal"]}
    groups = []
    for gid, title in o.GROUPS.items():
        n_f, n_i = (unverifiable, unverifiable) if gid == "open-unverifiable" else \
            (len(group_fams[gid]), group_insts[gid])
        groups.append({"id": gid, "title": title, "families": n_f, "instances": n_i, "accepts_submissions": accepts[gid]})
    return {"contract": PROBLEMS_CONTRACT, "generated": generated, "main_sha": main.sha, "records_sha": records_sha,
            "counts": {"families": len({i["family"] for i in items}), "instances": len(items),
                       "catalog_published": len(cat_out), "drafts": drafts},
            "groups": groups, "problems": items, "catalog": cat_out}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build problems.json, leaderboard.json and feed.xml from main and records.")
    ap.add_argument("--main", required=True, type=Path, help="checkout of main (full history)")
    ap.add_argument("--records", type=Path, default=None, help="checkout of the records branch")
    ap.add_argument("--out", required=True, type=Path, help="directory to write the three files into")
    ap.add_argument("--pending", type=Path, default=None, help="pending.json snapshot of open PRs")
    ap.add_argument("--include-selftest", action="store_true",
                    help="test only: count the self-test families in lists, counters and rankings")
    ap.add_argument("--base-url", default=None,
                    help="deployed address https://host[/path]/; makes the feed links absolute (nothing else)")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.WARNING, format="build_index: %(message)s", stream=sys.stderr)
    try:
        pending = a.pending.read_bytes() if a.pending else None
        out = build(a.main, a.records, pending, a.include_selftest, base_url=a.base_url)
    except (o.ContractError, OSError) as exc:
        print(f"build_index: {exc}", file=sys.stderr)
        return 1
    a.out.mkdir(parents=True, exist_ok=True)
    for name, data in sorted(out.items()):
        (a.out / name).write_bytes(data)
    print(f"wrote {', '.join(sorted(out))} to {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
