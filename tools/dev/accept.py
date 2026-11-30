# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Acceptance runner for Open Physics Problems (docs/BUILD_BRIEF.md section 6).

    uv run tools/dev/accept.py --list          # the full inventory
    uv run tools/dev/accept.py --all           # run every check
    uv run tools/dev/accept.py --only N1,W6    # run some checks

Statuses: PASS, FAIL, NOT-RUN, HUMAN (only the closed list in brief section 8),
FALLBACK (only the Lean judge under the PRD's own fallback). The last line is
`ACCEPTANCE: PASS` only when nothing is FAIL or NOT-RUN, and the exit code is 0
only then.

Local checks are executed again on every run. Remote checks re-validate the
GitHub runs recorded under docs/build/evidence/<id>/runs.json through the API
every time: the run concluded as required, on the expected commit, and the
files it exercised have not changed since that commit.

Each run writes, per check (both committed):
- docs/build/evidence/<id>/result.md: status, detail, the subject id, every
  command executed with its exit code, the check's evidence lines and the GitHub
  run URLs it validated. It holds no clock, duration, commit id or temp path, so
  a rerun on the same content reproduces it byte for byte.
- docs/build/evidence/<id>/run.log: the brief's evidence record (section 6,
  Evidence): exact commands, exit codes, UTC timestamp, commit, subject id and
  trimmed output. Token-shaped strings and the values of *TOKEN*/*SECRET*
  environment variables are redacted.
The subject id is the sha256 over every tracked file except docs/build/evidence/
and docs/build/ACCEPTANCE.md (path and content), so evidence produced on commit
X still names the content of the commit that adds it on top of X.
It also writes docs/build/ACCEPTANCE.md, whose content depends only on the statuses.

A PASS with no executed command and no validated GitHub run URL is turned into
FAIL ("PASS without evidence"). A HUMAN or FALLBACK outside the closed lists is
turned into FAIL.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shlex
import tempfile
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

REPO = Path(__file__).resolve().parents[2]
EVIDENCE = REPO / "docs" / "build" / "evidence"
ACCEPTANCE_MD = REPO / "docs" / "build" / "ACCEPTANCE.md"
GH_REPO = os.environ.get("OPP_GH_REPO", "hculap/Open-Physics-Problems")

PASS, FAIL, NOT_RUN, HUMAN, FALLBACK = "PASS", "FAIL", "NOT-RUN", "HUMAN", "FALLBACK"
# Closed list (brief section 8): which checks may ever be HUMAN, and under which gate.
HUMAN_ALLOWED = {
    "W9": "gate 1: outside-account loop and fork tests, when no second token was provided",
    "W10": "gate 2: repository settings, when admin rights are missing",
    # gate 6 (domain, DNS and the hosting, "enabling Pages if you cannot"; Netlify replaces Pages, D-001, D-036):
    # only when the hosting account was never connected, and only after everything before the deploy holds
    "S5": "gate 6: the hosting account (Netlify site and secrets), when it was never connected",
    "W5": "gate 6: the deploy step only, when the hosting account was never connected and everything else holds",
}
FALLBACK_ALLOWED = {"W7": "PRD fallback: the formal track is browse-only until the Lean judge passes Step 1"}


@dataclass
class Outcome:
    status: str
    detail: str
    log: list[str] = field(default_factory=list)
    evidence: list[str] = field(default_factory=list)   # deterministic lines for result.md
    runs: list[str] = field(default_factory=list)       # GitHub run URLs validated by this check


@dataclass
class Check:
    id: str
    title: str
    where: str                      # local | remote | mixed
    run: Callable[["Ctx"], Outcome]


@dataclass
class Ctx:
    commit: str
    subject: str = ""
    log: list[str] = field(default_factory=list)
    commands: list[tuple[str, int]] = field(default_factory=list)

    def sh(self, cmd: list[str], timeout: int = 900, env: dict | None = None, cwd: Path | None = None,
           input_bytes: bytes | None = None) -> subprocess.CompletedProcess:
        """Run a command (argument list, never a shell string) and log it."""
        t0 = time.monotonic()
        full_env = dict(os.environ)
        full_env.pop("VIRTUAL_ENV", None)
        if env:
            full_env.update(env)
        try:
            p = subprocess.run(cmd, cwd=cwd or REPO, capture_output=True, timeout=timeout, env=full_env,
                               input=input_bytes)
        except subprocess.TimeoutExpired as exc:
            self.log.append(f"$ {shlex.join(cmd)}\n[timeout after {timeout}s]")
            raise RuntimeError(f"timeout: {shlex.join(cmd)}") from exc
        out = (p.stdout or b"").decode("utf-8", "replace")
        err = (p.stderr or b"").decode("utf-8", "replace")
        self.log.append(f"$ {shlex.join(cmd)}\nexit: {p.returncode} ({time.monotonic() - t0:.1f}s)\n"
                        f"{_trim(out)}{_trim(err, 'stderr')}")
        self.commands.append((normalise(shlex.join(cmd)), p.returncode))
        return p


_TMP_RE = re.compile(r"(?:/private)?(?:/tmp|/var/folders|" + re.escape(tempfile.gettempdir()) + r")/[^\s'\"]*")


_TOKEN_RE = re.compile(r"(gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|nfp_[A-Za-z0-9]{20,})")


def redact(text: str) -> str:
    for k, v in os.environ.items():
        if v and len(v) >= 8 and any(w in k.upper() for w in ("TOKEN", "SECRET", "PASSWORD")):
            text = text.replace(v, f"<redacted {k}>")
    return _TOKEN_RE.sub("<redacted token>", text)


def subject_id() -> str:
    """sha256 over (path, content) of every tracked file outside the evidence area."""
    import hashlib
    try:
        files = subprocess.run(["git", "-C", str(REPO), "ls-files", "-z"], capture_output=True, check=True).stdout
    except Exception:
        return "unknown"
    h = hashlib.sha256()
    for raw in sorted(f for f in files.split(b"\0") if f):
        path = raw.decode("utf-8", "surrogateescape")
        if path.startswith("docs/build/evidence/") or path == "docs/build/ACCEPTANCE.md":
            continue
        fp = REPO / path
        data = fp.read_bytes() if fp.is_file() and not fp.is_symlink() else b"<absent>"
        h.update(raw + b"\0" + hashlib.sha256(data).digest())
    return "sha256:" + h.hexdigest()


def normalise(text: str) -> str:
    """Strip what differs between runs on the same tree: the checkout path and temp paths."""
    text = text.replace(str(REPO), ".")
    return _TMP_RE.sub("<tmp>", text)


def _trim(text: str, label: str = "stdout", limit: int = 6000) -> str:
    if not text:
        return ""
    if len(text) > limit:
        text = text[: limit // 2] + "\n[... trimmed ...]\n" + text[-limit // 2:]
    return f"--- {label}\n{text.rstrip()}\n"


def not_run(reason: str) -> Callable[[Ctx], Outcome]:
    def _run(ctx: Ctx) -> Outcome:
        return Outcome(NOT_RUN, reason)
    return _run


# ---------------------------------------------------------------------------
# Check registry. Each check is implemented in tools/dev/checks/<group>.py and
# registered here; until then it reports NOT-RUN.
# ---------------------------------------------------------------------------

CHECKS: list[Check] = [
    Check("N1", "Scoring is right (exact configurations N=2,3,4,6; enclosures contain 1/2, sqrt3, 3sqrt6/2, 6sqrt2+3/2)", "local", not_run("not implemented")),
    Check("N2", "Invalid objects are rejected, with the reason", "local", not_run("not implemented")),
    Check("N3", "Closeness is not equality (antipodal, close-but-distinct, one real inconclusive)", "local", not_run("not implemented")),
    Check("N4", "Hostile input is safe (size, huge literal, NaN/Infinity, nesting, duplicate keys, encoding)", "local", not_run("not implemented")),
    Check("N5", "Determinism and purity (identical bytes, network off, writes nothing)", "local", not_run("not implemented")),
    Check("N6", "The comparison policy (just inside/outside margin; platform record without literature claim)", "local", not_run("not implemented")),
    Check("N7", "Enclosures can be trusted (second interval library agrees on every fixture)", "local", not_run("not implemented")),
    Check("N8", "Baselines are real (re-fetched from source; date, decimals, uncertainty basis present)", "local", not_run("not implemented")),
    Check("C1", "The solver loop works from nothing (clone, list, show, get, new, verify exit 0/1/2/3, check-pr)", "local", not_run("not implemented")),
    Check("C2", "Lean never runs unsandboxed by accident (sandboxed verify, refusal, --unsandboxed receipt)", "local", not_run("not implemented")),
    Check("W1", "A solution PR gets its verdict (self-test PR, verdict succeeds on head commit)", "remote", not_run("not implemented")),
    Check("W2", "A verdict belongs to one revision (new commit invalidates; Lean label re-applied)", "remote", not_run("not implemented")),
    Check("W3", "The routes (catalog, decision, verifier, formal/, platform; mixed fails with split message)", "remote", not_run("not implemented")),
    Check("W4", "No free pass (skipped, cancelled or wrong-revision judge run fails verdict)", "mixed", not_run("not implemented")),
    Check("W5", "The record pipeline (squash-merge, read-only judge token, record at contract path, first_seen, both commit ids deployed)", "remote", not_run("not implemented")),
    Check("W6", "Workflows are safe by construction (static scan)", "local", not_run("not implemented")),
    Check("W7", "The Lean judge is real (hosted runner: valid accepted, 3 bad rejected, credential unreadable, trusted inputs immutable, times)", "remote", not_run("not implemented")),
    Check("W8", "Audits add and never overwrite (error/inconclusive keep acceptance, shown; nothing revoked)", "mixed", not_run("not implemented")),
    Check("W9", "An outsider can contribute (fork, PR, first-run approval, verdict, review, merge, record, site)", "remote", not_run("not implemented")),
    Check("W10", "The repository is locked down (auto-merge off, squash only, verdict required, code-owner review, stale dismissed)", "remote", not_run("not implemented")),
    Check("I1", "The index is reproducible (two builds, identical tables, both commits named)", "local", not_run("not implemented")),
    Check("I2", "Credit does not depend on review order (and the tie-break)", "local", not_run("not implemented")),
    Check("I3", "Specification changes behave (version bump on self-test: old kept, new spec_id, pending then re-verified; manifest rebuild; site-only change)", "mixed", not_run("not implemented")),
    Check("I4", "Records are append-only (no file under records/ or specs/ ever modified or deleted)", "local", not_run("not implemented")),
    Check("S1", "The site reads records and runs no judge (full build < 5 min, judges unavailable)", "local", not_run("not implemented")),
    Check("S2", "The landing delivers (3 viewports, animates, reduced motion still, complete without JS, no console errors, no third-party requests, AA)", "local", not_run("not implemented")),
    Check("S3", "It is fast (page weight, script size, frame time, paused when hidden)", "local", not_run("not implemented")),
    Check("S4", "Published data is consistent (links resolve, join.txt == AGENTS.md, JSON and feed validate, drafts outside counters)", "local", not_run("not implemented")),
    Check("S5", "It is live (deployed /, /problems/, a problem page, /join.txt, data files; self-test page shows W5 record)", "remote", not_run("not implemented")),
]


def _load_implementations() -> None:
    """Replace NOT-RUN placeholders with implementations from tools/dev/checks/."""
    sys.path.insert(0, str(REPO / "tools" / "dev"))
    sys.path.insert(0, str(REPO / "tools"))
    try:
        import checks  # noqa: F401  (package tools/dev/checks)
    except ImportError:
        return
    impls = getattr(checks, "IMPLEMENTATIONS", {})
    for c in CHECKS:
        if c.id in impls:
            c.run = impls[c.id]


def _git_commit() -> str:
    try:
        return subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True,
                              text=True, check=True).stdout.strip()
    except Exception:
        return "unknown"


def _enforce_closed_lists(check: Check, out: Outcome, ctx: Ctx) -> Outcome:
    if out.status == PASS and not ctx.commands and not out.runs:
        return Outcome(FAIL, f"PASS without evidence (no command executed, no run URL); was: {out.detail}",
                       out.log, out.evidence, out.runs)
    if out.status == HUMAN and check.id not in HUMAN_ALLOWED:
        return Outcome(FAIL, f"HUMAN is not allowed for {check.id} (not on the closed list); was: {out.detail}", out.log)
    if out.status == FALLBACK and check.id not in FALLBACK_ALLOWED:
        return Outcome(FAIL, f"FALLBACK is not allowed for {check.id}; was: {out.detail}", out.log)
    if out.status not in (PASS, FAIL, NOT_RUN, HUMAN, FALLBACK):
        return Outcome(FAIL, f"unknown status {out.status!r}", out.log)
    return out


def _write_log(check: Check, ctx: Ctx, out: Outcome, started: str, seconds: float) -> Path:
    d = EVIDENCE / check.id
    d.mkdir(parents=True, exist_ok=True)
    p = d / "run.log"
    body = [f"check: {check.id} {check.title}", f"status: {out.status}", f"detail: {out.detail}",
            f"commit: {ctx.commit}", f"subject: {ctx.subject}", f"started_utc: {started}",
            f"seconds: {seconds:.1f}", ""]
    body += [f"run: {u}" for u in out.runs]
    body += ctx.log + out.log
    p.write_text(redact("\n".join(body)) + "\n", encoding="utf-8")
    return p


def _write_result(check: Check, ctx: Ctx, out: Outcome) -> Path:
    d = EVIDENCE / check.id
    d.mkdir(parents=True, exist_ok=True)
    p = d / "result.md"
    lines = [f"# {check.id}: {check.title}", "",
             f"- status: **{out.status}**", f"- detail: {normalise(out.detail)}", f"- where: {check.where}",
             f"- subject: `{ctx.subject}`", "- raw log with commit and timestamp: [run.log](run.log)", "",
             "## Commands", ""]
    lines += [f"- `{c}` → exit {code}" for c, code in ctx.commands] or ["- none"]
    lines += ["", "## GitHub runs", ""]
    lines += [f"- {u}" for u in out.runs] or ["- none"]
    lines += ["", "## Evidence", ""]
    lines += [f"    {normalise(e)}" for e in out.evidence] or ["- none"]
    p.write_text(redact("\n".join(lines)) + "\n", encoding="utf-8")
    return p


def _write_acceptance_md(results: list[tuple[Check, Outcome]], final: str) -> None:
    lines = ["# Acceptance", "",
             "Written by `uv run tools/dev/accept.py`. This file depends only on the statuses. Per check, the committed",
             "evidence (commands, exit codes, evidence lines, GitHub run URLs) is `docs/build/evidence/<id>/result.md`;",
             "the raw log with commit id and timestamp is `docs/build/evidence/<id>/run.log`.", "",
             "| id | check | where | status | evidence |", "| --- | --- | --- | --- | --- |"]
    for c, o in results:
        lines.append(f"| {c.id} | {c.title} | {c.where} | {o.status} | [result](evidence/{c.id}/result.md) |")
    lines += ["", f"`ACCEPTANCE: {final}`", ""]
    ACCEPTANCE_MD.write_text("\n".join(lines), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--list", action="store_true", help="print the inventory and exit")
    g.add_argument("--all", action="store_true", help="run every check")
    g.add_argument("--only", help="comma-separated check ids")
    ap.add_argument("--no-write", action="store_true", help="do not write ACCEPTANCE.md or logs")
    args = ap.parse_args(argv)

    _load_implementations()
    if args.list:
        for c in CHECKS:
            extra = ""
            if c.id in HUMAN_ALLOWED:
                extra = f"  [may be HUMAN: {HUMAN_ALLOWED[c.id]}]"
            if c.id in FALLBACK_ALLOWED:
                extra = f"  [may be FALLBACK: {FALLBACK_ALLOWED[c.id]}]"
            print(f"{c.id:<4} {c.where:<6} {c.title}{extra}")
        print(f"{len(CHECKS)} checks")
        return 0

    wanted = [c for c in CHECKS] if args.all else [c for c in CHECKS if c.id in set(args.only.split(","))]
    commit = _git_commit()
    subject = subject_id()
    results: list[tuple[Check, Outcome]] = []
    for c in wanted:
        ctx = Ctx(commit=commit, subject=subject)
        started = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        t0 = time.monotonic()
        try:
            out = c.run(ctx)
        except Exception as exc:  # a crashing check is a failing check
            out = Outcome(FAIL, f"check crashed: {type(exc).__name__}: {str(exc)[:300]}")
        out = _enforce_closed_lists(c, out, ctx)
        secs = time.monotonic() - t0
        if not args.no_write:
            _write_log(c, ctx, out, started, secs)
            _write_result(c, ctx, out)
        print(f"{c.id:<4} {out.status:<8} {c.title} — {out.detail}", flush=True)
        results.append((c, out))

    counts = {s: sum(1 for _, o in results if o.status == s) for s in (PASS, FAIL, NOT_RUN, HUMAN, FALLBACK)}
    clean = counts[FAIL] == 0 and counts[NOT_RUN] == 0
    final = ("PASS" if clean else "FAIL") if args.all else ("PARTIAL" if clean else "FAIL")
    print(f"summary: {counts[PASS]} PASS · {counts[FAIL]} FAIL · {counts[NOT_RUN]} NOT-RUN · "
          f"{counts[HUMAN]} HUMAN · {counts[FALLBACK]} FALLBACK of {len(results)}")
    if args.all and not args.no_write:
        _write_acceptance_md(results, final)
    print(f"ACCEPTANCE: {final}")
    return 0 if final in ("PASS", "PARTIAL") else 1


if __name__ == "__main__":
    sys.exit(main())
