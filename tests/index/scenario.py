"""Test-time `main` and `records` repositories for the index tests.

Each test writes the situation it needs into a temporary directory: real git
repositories with fixed identities and dates, problem files that tools/oppcore.py
loads and hashes, solution files whose names carry their real hash, records at
`oppcore.record_path`, decisions, catalog entries and a pending.json snapshot as
exact bytes. Nothing here is committed to the repository.

The numbers are synthetic pipeline values chosen to exercise the replay rules.
They are not energies, bounds or published results, no verifier computed them,
and the "published" baselines name no publication (their URL is example.invalid).
The stub verifier is hashed into spec_id and never run.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
if str(REPO / "tools") not in sys.path:
    sys.path.insert(0, str(REPO / "tools"))

import oppcore as o  # noqa: E402

# a published fixture family or entry carries the record of who published it (RULES 1.3, D-040 b)
PUBLISHED_BY = {"login": "opp-maintainer", "decision": "D-040", "read_by_person": False,
                "agent_check": "docs/build/evidence/content-check/fixture.yaml"}
IDENTITY = ("Index Test", "index-test@opp.invalid")
RUN_URL = "https://github.com/opp-test/index/actions/runs/{n}/attempts/{a}"
CONFIG_SOURCE = "https://example.invalid/config.txt"
FORMAL_FILES = {"formal/lean-toolchain": "leanprover/lean4:v4.35.0\n",
                "formal/lake-manifest.json": '{"packages": [], "version": "1.1.0"}\n',
                "formal/lakefile.toml": 'name = "IndexTest"\n',
                "formal/comparator.json": '{"note": "index test stub"}\n'}
VERIFIER = '''# /// script
# requires-python = ">=3.12"
# dependencies = ["mpmath==1.3.0"]
# [tool.uv]
# exclude-newer = "2026-11-01T00:00:00Z"
# ///
"""Index test stub: only its bytes are hashed into spec_id; it is never run ({tag})."""
'''


def _git_env(when: str | None) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    name, email = IDENTITY
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0",
               GIT_AUTHOR_NAME=name, GIT_AUTHOR_EMAIL=email, GIT_COMMITTER_NAME=name, GIT_COMMITTER_EMAIL=email,
               LC_ALL="C", TZ="UTC")
    if when:
        env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = when
    return env


def git(repo: Path, *args: str, when: str | None = None) -> str:
    p = subprocess.run(["git", "-c", "core.hooksPath=" + os.devnull, "-c", "commit.gpgSign=false",
                        "-c", "core.autocrlf=false", *args], cwd=repo, env=_git_env(when),
                       capture_output=True, text=True, check=False)
    if p.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed in {repo}: {p.stderr.strip()}")
    return p.stdout.strip()


@dataclass(frozen=True)
class Sol:
    pid: str
    path: str
    sha: str
    login: str


class Scenario:
    """A main and a records repository under `root`, built step by step."""

    def __init__(self, root: Path):
        self.root = Path(root)
        self.main = self.root / "main"
        self.records = self.root / "records"
        self.probs: dict[str, dict] = {}
        self.decisions: dict[str, dict] = {}
        self._clock = 1_793_000_000            # 2026-10-26, advanced one hour per commit
        for repo, branch in ((self.main, "main"), (self.records, "records")):
            repo.mkdir(parents=True)
            git(repo, "init", "-q", "--template=", "--object-format=sha1", "-b", branch)
            self._commit(repo, "chore: start", allow_empty=True)

    # -- git -----------------------------------------------------------------

    def _commit(self, repo: Path, message: str, allow_empty: bool = False) -> str | None:
        git(repo, "add", "-A")
        if not allow_empty and not git(repo, "status", "--porcelain"):
            return None
        self._clock += 3600
        git(repo, "commit", "-q", "--no-verify", *(["--allow-empty"] if allow_empty else []), "-m", message,
            when=f"{self._clock} +0000")
        return git(repo, "rev-parse", "HEAD")

    def commit(self, message: str = "test: update") -> None:
        self._commit(self.main, message)
        self._commit(self.records, message)

    def head(self, repo: Path) -> str:
        return git(repo, "rev-parse", "HEAD")

    # -- files ---------------------------------------------------------------

    def write(self, repo: Path, rel: str, data: bytes | str) -> Path:
        p = repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data.encode("utf-8") if isinstance(data, str) else data)
        return p

    def _write_family(self, fid: str) -> None:
        self.write(self.main, f"problems/{fid}/problem.yaml", yaml.safe_dump(self.probs[fid], sort_keys=False))

    def family(self, fid: str, *, track: str = "numeric", objective: str = "minimize", kind: str = "record",
               state: str = "published", instances: tuple[str, ...] = ("n-0001",), min_improvement: str = "0.01",
               selftest: bool = False, proposer: str | None = None, verifier_author: str | None = None,
               review: str = "provisional", bound: dict | None = None, tag: str = "v1") -> None:
        base = {"id": fid, "title": f"Index test family {fid}", "kind": kind, "track": track, "objective": objective}
        common = {"fields": ["electromagnetism"], "source": "community", "difficulty": 1, "state": state}
        if state == "published":
            common["published_by"] = dict(PUBLISHED_BY)
        if selftest:
            common["selftest"] = True
        if track == "numeric":
            doc = {**base, "assurance": "certified", **common, "version": 1,
                   "verifier": {"entry": "verifier.py", "time_limit_s": 10, "max_solution_bytes": 100000,
                                "python": "3.12.15"},
                   "comparison": {"min_improvement": min_improvement}, "bound": bound, "proposer": proposer,
                   "verifier_author": verifier_author, "reviewers": [],
                   "references": ["Index test fixture; not a scientific problem."], "prize": None,
                   "license": "CC-BY-4.0",
                   "instances": [{"id": i, "params": {"n": n + 2}, "kind": "record" if kind == "record" else kind}
                                 for n, i in enumerate(instances)]}
            self.write(self.main, f"problems/{fid}/verifier.py", VERIFIER.format(tag=tag))
            self.write(self.main, f"problems/{fid}/schema.json", '{"type": "object"}\n')
        else:
            doc = {**base, **common, "version": 1,
                   "formal": {"theorem": "IndexTest.statement", "time_limit_s": 10, "max_solution_bytes": 100000,
                              "permitted_axioms": ["propext"]},
                   "statement": {"version": 1, "review": review}, "proposer": proposer, "reviewers": [],
                   "references": ["Index test fixture; not a scientific problem."], "license": "Apache-2.0"}
            self.write(self.main, f"problems/{fid}/Challenge.lean", f"theorem IndexTest.statement : True := sorry -- {tag}\n")
            for rel, text in FORMAL_FILES.items():
                if not (self.main / rel).exists():
                    self.write(self.main, rel, text)
        self.write(self.main, f"problems/{fid}/statement.md", f"# {fid}\n\nIndex test fixture.\n")
        self.probs[fid] = doc
        self._write_family(fid)

    def set_family(self, fid: str, **fields) -> None:
        self.probs[fid].update(fields)
        self._write_family(fid)

    def set_instance(self, pid: str, **fields) -> None:
        fid, iid = pid.split("/")
        inst = next(i for i in self.probs[fid]["instances"] if i["id"] == iid)
        inst.update(fields)
        self._write_family(fid)

    def bump(self, fid: str, tag: str) -> None:
        """A new statement version: the verifier bytes change, so every spec_id of the family changes."""
        doc = self.probs[fid]
        doc["version"] += 1
        if doc["track"] == "numeric":
            self.write(self.main, f"problems/{fid}/verifier.py", VERIFIER.format(tag=tag))
        else:
            doc["statement"]["version"] = doc["version"]
            self.write(self.main, f"problems/{fid}/Challenge.lean", f"theorem IndexTest.statement : True := sorry -- {tag}\n")
        self._write_family(fid)

    def spec(self, pid: str) -> str:
        return o.spec_id(self.main, pid)

    def env(self, pid: str) -> str:
        return o.spec_manifest(self.main, pid)[0]["env_id"]

    # -- baselines -------------------------------------------------------------

    def baseline(self, pid: str, *, published: str | None = None, decimals: int | None = None,
                 basis: str = "assumed-rounding", half_width: str | None = None,
                 recomputed: tuple[str, str] | None = None, reference_spec: str | None = None,
                 reference_run: str = "gh-500-1", backed: bool = True, discrepancy_note: str | None = None,
                 configured: bool = False, record_source: str = CONFIG_SOURCE,
                 recomputed_config: str | None = None) -> None:
        """Write baselines/<instance>.yaml; with `recomputed`, also the `reference` record that backs it.
        `configured` names a reference configuration with no `recomputed` yet; `record_source` and
        `recomputed_config` let the backing record or the copied hash disagree with `reference_config`."""
        fid, iid = pid.split("/")
        pub = None
        if published is not None:
            d = decimals if decimals is not None else (len(published.split(".")[1]) if "." in published else 0)
            hw = half_width or {"assumed-rounding": f"5e-{d + 1}", "assumed-truncation": f"1e-{d}"}[basis]
            pub = {"value": published, "decimals": d, "uncertainty": {"basis": basis, "half_width": hw},
                   "source": "synthetic index test value, not a publication", "url": "https://example.invalid/table",
                   "retrieved": "2026-11-01"}
        rec = ref_cfg = None
        config = o.sha256_id(f"config for {pid}".encode())
        if recomputed is not None or configured:
            ref_cfg = {"source": CONFIG_SOURCE, "sha256": config, "format": "xyz", "redistributed": False,
                       "path": None}
        if recomputed is not None:
            spec = reference_spec or self.spec(pid)
            rec = {"lo": recomputed[0], "hi": recomputed[1], "spec_id": spec, "run_id": reference_run,
                   "config_sha256": recomputed_config or config}
            if backed:
                self.reference_record(pid, recomputed, run=reference_run, spec=spec,
                                      config=recomputed_config or config, source=record_source)
        doc = {"published": pub, "reference_config": ref_cfg, "recomputed": rec,
               "discrepancy_note": discrepancy_note, "notes": "index test fixture", "version": 1}
        self.write(self.main, f"problems/{fid}/baselines/{iid}.yaml", yaml.safe_dump(doc, sort_keys=False))
        self.set_instance(pid, baseline=f"baselines/{iid}.yaml")

    def reference_record(self, pid: str, score: tuple[str, str], *, run: str, spec: str, config: str,
                         source: str = CONFIG_SOURCE) -> None:
        doc = self._record_doc(pid, None, run=run, kind="reference", outcome="accepted", score=score, spec=spec)
        doc["reference"] = {"config_sha256": config, "config_source": source,
                            "payload_sha256": o.sha256_id(f"converted payload of {config}".encode())}
        self.write(self.records, o.reference_record_path(pid, spec, run), json.dumps(doc, indent=2, sort_keys=True))

    # -- solutions -------------------------------------------------------------

    def solution(self, pid: str, login: str, tag: str, *, agent: str = "index-agent", model: str = "index-model",
                 human_role: str = "none", derived_from: str | None = None, claimed_score: str | None = None,
                 date: str = "2026-11-01", version: int | None = None) -> Sol:
        fid, iid = pid.split("/")
        doc = self.probs[fid]
        if doc["track"] == "numeric":
            body = {"problem": pid, "payload": {"points": [["0", "0", "1"], ["0", "0", "-1"]]},
                    "claimed_score": claimed_score,
                    "meta": {"agent": agent, "model": model, "human_role": human_role,
                             "method": f"index test fixture {tag}", "derived_from": derived_from, "notes": None}}
            data = json.dumps(body, sort_keys=True, indent=1).encode()
            path = f"problems/{fid}/solutions/{iid}/{login}/{date}-{o.sha256_hex(data)[:7]}.json"
        else:
            v = version or doc["statement"]["version"]
            header = (f"/- open-physics-problems\nproblem: {fid}@{v}\nagent: {agent}\nmodel: {model}\n"
                      f"human_role: {human_role}\nderived_from: {derived_from or 'none'}\n-/\n")
            data = (header + f"theorem IndexTest.statement : True := trivial -- {tag}\n").encode()
            path = f"problems/{fid}/solutions/v{v}/{login}.lean"
            pid = f"{fid}/v{v}"
        self.write(self.main, path, data)
        return Sol(pid, path, o.sha256_id(data), login)

    def copy(self, sol: Sol, login: str, date: str = "2026-11-02") -> Sol:
        """The same bytes at another login's path (RULES 2.1: a second result, a copy)."""
        data = (self.main / sol.path).read_bytes()
        fid, _, iid = sol.path.split("/")[1:4]
        path = f"problems/{fid}/solutions/{iid}/{login}/{date}-{o.sha256_hex(data)[:7]}.json"
        self.write(self.main, path, data)
        return Sol(sol.pid, path, sol.sha, login)

    # -- records -----------------------------------------------------------------

    def _record_doc(self, pid: str, sol: Sol | None, *, run: str, kind: str, outcome: str,
                    score: tuple[str, str] | None, spec: str, first_seen: str = "2026-11-01T00:00:00Z",
                    pr: int | None = 1, basis: str = "check-run", summary: dict | None = None) -> dict:
        n, a = run[3:].split("-")
        result = {"outcome": outcome, "code": None, "reason": None, "summary": summary,
                  "score": {"lo": score[0], "hi": score[1]} if score else None}
        if outcome == "rejected":
            result.update(code="constraint", reason="The configuration breaks a constraint (index test).")
        elif outcome in ("error", "inconclusive"):
            result.update(code="infrastructure" if outcome == "error" else "budget", reason=f"index test {outcome}")
        submission = None
        if sol is not None:
            submission = {"sha256": sol.sha, "path": sol.path, "author": sol.login, "pr": pr, "head_sha": None,
                          "first_seen": first_seen, "first_seen_basis": basis, "meta": None}
        return {"contract": "opp-record/1", "problem": pid, "submission": submission,
                "spec": {"spec_id": spec, "env_id": self.env(pid), "main_sha": "0" * 40},
                "run": {"run_id": run, "kind": kind, "url": RUN_URL.format(n=n, a=a), "seconds": 1, "budget_s": None},
                "result": result, "review": None, "reference": None}

    def record(self, sol: Sol, score: tuple[str, str] | None = ("1.0", "1.1"), *, run: str, kind: str = "record",
               outcome: str = "accepted", first_seen: str = "2026-11-01T00:00:00Z", pr: int | None = 1,
               spec: str | None = None, basis: str = "check-run", summary: dict | None = None) -> str:
        spec = spec or self.spec(sol.pid)
        if outcome != "accepted":
            score = None
        doc = self._record_doc(sol.pid, sol, run=run, kind=kind, outcome=outcome, score=score, spec=spec,
                               first_seen=first_seen, pr=pr, basis=basis, summary=summary)
        rel = o.record_path(sol.pid, sol.sha, spec, run, sol.path)
        self.write(self.records, rel, json.dumps(doc, indent=2, sort_keys=True))
        return rel

    # -- decisions, catalog, pending -----------------------------------------------

    def decision(self, pid: str, sha: str | None, kind: str, *, reason: str = "index test decision",
                 reviewer: str = "hculap", date: str = "2026-11-20", **extra) -> str:
        fid, iid = pid.split("/")
        rel = f"decisions/{fid}/{iid}/{o.bare_hex(sha) if sha else 'instance'}.yaml"
        doc = self.decisions.setdefault(rel, {"problem": pid, "submission_sha256": sha, "entries": []})
        doc["entries"].append({"kind": kind, "date": date, "reviewer": reviewer, "reason": reason, **extra})
        self.write(self.main, rel, yaml.safe_dump(doc, sort_keys=False))
        return rel

    def catalog(self, cid: str, *, state: str = "published", added_by: str = "carol") -> None:
        doc = {"id": cid, "title": f"Index test catalog entry {cid}", "kind": "unverifiable",
               "fields": ["quantum-information"], "state": state, "status": "open",
               "summary": "A synthetic catalog entry for the index tests.", "sources": ["https://example.invalid/src"],
               "verifiable_slice": "None; this entry exists only for the index tests.",
               "status_checked": "2026-11-01", "added_by": added_by}
        if state == "published":
            doc["published_by"] = dict(PUBLISHED_BY)
        self.write(self.main, f"catalog/{cid}.yaml", yaml.safe_dump(doc, sort_keys=False))

    @staticmethod
    def open_pr(number: int, author: str, path: str, sha: str | None, problem: str | None,
                earliest_run: str | None, created_at: str = "2026-11-01T00:00:00Z") -> dict:
        return {"number": number, "author": author, "head_sha": "a" * 40, "created_at": created_at, "draft": False,
                "judge_label": False, "files": [{"path": path, "status": "A", "sha256": sha, "problem": problem,
                                                 "earliest_run": earliest_run}]}

    @staticmethod
    def pending(*prs: dict, fetched_at: str = "2026-11-30T00:00:00Z") -> bytes:
        return o.canonical_json({"contract": "opp-pending/1", "repo": "opp-test/index", "fetched_at": fetched_at,
                                 "prs": list(prs)})

    # -- build -----------------------------------------------------------------------

    def build(self, pending: bytes | None = None, include_selftest: bool = False, records: bool = True) -> "Out":
        import build_index

        self.commit()
        raw = build_index.build(self.main, self.records if records else None, pending, include_selftest)
        return Out(raw)


CREDIT_KEYS = ("records_held", "records_set", "formalized", "open_resolved", "problems", "verifiers", "statements",
               "bugs", "catalog")


class Out:
    """Parsed index output with lookups by problem, submission and login."""

    def __init__(self, raw: dict[str, bytes]):
        self.raw = raw
        self.lb = json.loads(raw["leaderboard.json"])
        self.problems = json.loads(raw["problems.json"])
        self.feed = raw["feed.xml"].decode("utf-8")

    def inst(self, pid: str) -> dict:
        return next(i for i in self.lb["instances"] if i["id"] == pid)

    def result(self, sol: Sol) -> dict:
        return next(r for r in self.inst(sol.pid)["results"] if r["path"] == sol.path)

    def person(self, login: str) -> dict | None:
        return next((p for p in self.lb["people"] if p["login"] == login), None)

    def credit(self, login: str) -> dict:
        """The person's non-zero counts other than the D-031 origin split (`originals` and
        `improvements` count the in-effect results that set a record on a minimize or maximize
        instance, D-047, and the first-wins holder on any other ranked instance, on the formal track
        only once the statement is reviewed, RULES 5.7): {} when nothing is credited."""
        p = self.person(login) or {}
        return {k: p[k] for k in CREDIT_KEYS if p.get(k)}

    def credited(self) -> list[str]:
        return [p["login"] for p in self.lb["people"] if self.credit(p["login"])]

    def events(self, kind: str) -> list[dict]:
        return [e for e in self.lb["events"] if e["type"] == kind]

    def holder(self, pid: str) -> str | None:
        rec = self.inst(pid)["record"]
        return rec["login"] if rec else None
