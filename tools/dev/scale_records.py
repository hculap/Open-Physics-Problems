# /// script
# requires-python = ">=3.12"
# dependencies = ["pyyaml==6.0.2", "jsonschema==4.23.0", "referencing==0.35.1"]
# ///
"""A synthetic `main` and `records` pair at scale, for timing the index and site builds (CONF-03).

    uv run tools/dev/scale_records.py --out DIR --families F --instances I --results R

writes, under DIR (absent or empty):

    main/          a git repository on branch `main`: AGENTS.md, the frozen contracts/path-policy.yaml,
                   and F self-test-style families `scale-NNN`, each with I instances and R merged
                   solution files per instance
    records/       a git repository on branch `records` with one accepted `record` evaluation per
                   solution file, at `oppcore.record_path`
    pending.json   an empty pending snapshot naming the repository (build_site reads the repository
                   name from it, because self-test families give the index no report links)

Self-test style means what problems/selftest is: `selftest: true`, `state: draft`, and a
byte-identical copy of its verifier.py and schema.json, so the families are built (pages, index
entries, replay, history) but never listed, counted or ranked. Every document is built as data and
checked before it is written: problem.yaml against the problem schema, each solution against the
solution schema, the family's schema.json and the solution path rules, each record against the
record schema. A failed check stops the run with exit 1; nothing is hand-formatted.

The numbers are synthetic pipeline values. No verifier computed them: the scores only decrease
from result to result so that every result sets a record, and each later result names the earlier
one in `derived_from`. They are not energies, bounds or published results. Git runs with a fixed
identity and fixed dates and without the caller's configuration, so the same arguments give the
same commit ids.

Chain it into the builders the way build-deploy does:

    uv run tools/build_index.py --main DIR/main --records DIR/records --pending DIR/pending.json --out IDX
    cp DIR/pending.json IDX/pending.json
    uv run tools/build_site.py --main DIR/main --index IDX --out SITE
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))

import oppcore as o  # noqa: E402

REPOSITORY = "hculap/Open-Physics-Problems"        # tools/build_index.py REPOSITORY
IDENTITY = ("Scale Records", "scale-records@opp.invalid")
EPOCH = 1_793_000_000                              # 2026-10-26T07:33:20Z; every date is derived from it
SOURCE_FAMILY = REPO / "problems" / "selftest"
AGENTS_MD = "# Agent protocol (scale test)\n\nSynthetic AGENTS.md for a timing run; not the real protocol.\n"


class ScaleError(RuntimeError):
    pass


def _git_env(when: int) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    name, email = IDENTITY
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0",
               GIT_AUTHOR_NAME=name, GIT_AUTHOR_EMAIL=email, GIT_COMMITTER_NAME=name, GIT_COMMITTER_EMAIL=email,
               GIT_AUTHOR_DATE=f"{when} +0000", GIT_COMMITTER_DATE=f"{when} +0000", LC_ALL="C", TZ="UTC")
    return env


def git(repo: Path, *args: str, when: int = EPOCH) -> str:
    p = subprocess.run(["git", "-c", "core.hooksPath=" + os.devnull, "-c", "commit.gpgSign=false",
                        "-c", "core.autocrlf=false", *args], cwd=repo, env=_git_env(when),
                       capture_output=True, text=True, check=False)
    if p.returncode != 0:
        raise ScaleError(f"git {' '.join(args[:2])} failed in {repo.name}: {p.stderr.strip()[:300]}")
    return p.stdout.strip()


def _init(repo: Path, branch: str) -> None:
    repo.mkdir(parents=True)
    git(repo, "init", "-q", "--template=", "--object-format=sha1", "-b", branch)


def _commit(repo: Path, message: str, when: int) -> str:
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--no-verify", "-m", message, when=when)
    return git(repo, "rev-parse", "HEAD")


def _write(root: Path, rel: str, data: bytes) -> None:
    dest = root / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)


def _check(errors: list[str], what: str) -> None:
    if errors:
        raise ScaleError(f"{what} does not validate: {errors[0]}")


def _iso(seconds: int) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(seconds))


def problem_doc(fid: str, n_inst: int) -> dict:
    return {
        "id": fid, "title": f"Scale test family {fid} (synthetic, self-test style)", "kind": "record",
        "track": "numeric", "objective": "minimize", "assurance": "certified", "fields": ["electromagnetism"],
        "source": "community", "difficulty": 1, "state": "draft", "selftest": True, "version": 1,
        "verifier": {"entry": "verifier.py", "time_limit_s": 60, "max_solution_bytes": 200000, "python": "3.12.15"},
        "comparison": {"min_improvement": "1e-9"}, "bound": None, "proposer": None, "verifier_author": None,
        "reviewers": [], "references": ["Synthetic family for a build timing run (tools/dev/scale_records.py); "
                                        "not a scientific problem."],
        "prize": None, "license": "CC-BY-4.0", "issue": None,
        "instances": [{"id": f"n-{i + 1:04d}", "params": {"n": 2 + i % 5}, "kind": "record"} for i in range(n_inst)],
    }


def solution_doc(pid: str, n: int, k: int, derived_from: str | None) -> dict:
    points = [[str(j + 1), str(k + 1), "1"] for j in range(n)]          # synthetic directions, all distinct
    return {"problem": pid, "payload": {"points": points}, "claimed_score": None,
            "meta": {"agent": f"scale-agent-{k % 3}", "model": f"scale-model-{k % 2}", "human_role": "none",
                     "method": f"synthetic scale result {k}", "derived_from": derived_from, "notes": None}}


def record_doc(pid: str, sha: str, path: str, login: str, pr: int, first_seen: str, spec: str, env: str,
               main_sha: str, run: str, score: tuple[str, str], meta: dict) -> dict:
    n = run.split("-")[1]
    return {"contract": "opp-record/1", "problem": pid,
            "submission": {"sha256": sha, "path": path, "author": login, "pr": pr, "head_sha": None,
                           "first_seen": first_seen, "first_seen_basis": "check-run", "meta": meta},
            "spec": {"spec_id": spec, "env_id": env, "main_sha": main_sha},
            "run": {"run_id": run, "kind": "record", "url": f"https://github.com/{REPOSITORY}/actions/runs/{n}/attempts/1",
                    "seconds": 1, "budget_s": None},
            "result": {"outcome": "accepted", "code": None, "reason": None, "summary": None,
                       "score": {"lo": score[0], "hi": score[1]}},
            "review": None, "reference": None}


def make(out: Path, families: int, instances: int, results: int) -> dict:
    if families < 1 or instances < 1 or results < 1 or families > 999 or instances > 9999:
        raise ScaleError("--families 1..999, --instances 1..9999 and --results >= 1")
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ScaleError(f"--out {out} must be absent or an empty directory")
    verifier = (SOURCE_FAMILY / "verifier.py").read_bytes()
    schema_bytes = (SOURCE_FAMILY / "schema.json").read_bytes()
    family_schema = json.loads(schema_bytes)
    main, records = out / "main", out / "records"
    _init(main, "main")
    _write(main, "AGENTS.md", AGENTS_MD.encode())
    _write(main, "contracts/path-policy.yaml", (REPO / "contracts" / "path-policy.yaml").read_bytes())
    policy = o.load_path_policy(main)
    fids = [f"scale-{f + 1:03d}" for f in range(families)]
    for fid in fids:
        doc = problem_doc(fid, instances)
        _check(o.validate(doc, "problem"), f"problems/{fid}/problem.yaml")
        _write(main, f"problems/{fid}/problem.yaml", yaml.safe_dump(doc, sort_keys=False).encode())
        _write(main, f"problems/{fid}/verifier.py", verifier)
        _write(main, f"problems/{fid}/schema.json", schema_bytes)
        _write(main, f"problems/{fid}/statement.md",
               f"# {fid}\n\nSynthetic family for a build timing run. Not a physics problem.\n".encode())
    # the solutions, each later one derived from the one before it on its instance
    sols = []
    pr = 0
    for fid in fids:
        for inst in problem_doc(fid, instances)["instances"]:
            pid, prev = f"{fid}/{inst['id']}", None
            for k in range(results):
                pr += 1
                doc = solution_doc(pid, inst["params"]["n"], k, prev)
                _check(o.validate(doc, "solution"), f"solution {k} of {pid}")
                _check(o.validate_with(doc["payload"], family_schema), f"payload {k} of {pid}")
                data = (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode()
                login = f"scale-user-{k + 1}"
                when = EPOCH + 60 * pr
                path = f"problems/{fid}/solutions/{inst['id']}/{login}/{_iso(when)[:10]}-{o.sha256_hex(data)[:7]}.json"
                if o.parse_solution_path(path, policy) is None:
                    raise ScaleError(f"{path} breaks the solution path rules")
                _write(main, path, data)
                sha = o.sha256_id(data)
                sols.append((pid, path, sha, login, pr, _iso(when), k, doc["meta"]))
                prev = f"{pid}/{o.bare_hex(sha)}"
    main_sha = _commit(main, "chore: synthetic scale families", EPOCH + 60 * (pr + 1))
    # the records, judged on that main
    _init(records, "records")
    specs: dict[str, tuple[str, str]] = {}
    for run_n, (pid, path, sha, login, pr_n, first_seen, k, meta) in enumerate(sols, start=1):
        if pid not in specs:
            manifest, _env = o.spec_manifest(main, pid)
            specs[pid] = (o.sha256_id(o.canonical_json(manifest)), manifest["env_id"])
        spec, env = specs[pid]
        top = 1000 - 10 * k                                              # synthetic, decreasing per result
        doc = record_doc(pid, sha, path, login, pr_n, first_seen, spec, env, main_sha, f"gh-{100000 + run_n}-1",
                         (f"{top}.000", f"{top}.001"), meta)
        _check(o.validate(doc, "record"), f"the record of {path}")
        rel = o.record_path(pid, sha, spec, doc["run"]["run_id"], path)
        _write(records, rel, (json.dumps(doc, indent=2, sort_keys=True) + "\n").encode())
    records_sha = _commit(records, "chore: synthetic scale records", EPOCH + 60 * (pr + 2))
    pending = {"contract": "opp-pending/1", "repo": REPOSITORY, "fetched_at": _iso(EPOCH + 60 * (pr + 3)),
               "prs": []}
    _check(o.validate(pending, "pending"), "pending.json")
    (out / "pending.json").write_bytes(o.canonical_json(pending))
    return {"families": families, "instances": families * instances, "results": len(sols),
            "main_sha": main_sha, "records_sha": records_sha}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Write a synthetic main and records pair for timing the builds.")
    ap.add_argument("--out", required=True, type=Path, help="output directory (absent or empty)")
    ap.add_argument("--families", required=True, type=int)
    ap.add_argument("--instances", required=True, type=int, help="instances per family")
    ap.add_argument("--results", required=True, type=int, help="solution files (and records) per instance")
    a = ap.parse_args(argv)
    t0 = time.monotonic()
    try:
        info = make(a.out, a.families, a.instances, a.results)
    except (ScaleError, o.ContractError) as exc:
        print(f"scale_records: {exc}", file=sys.stderr)
        return 1
    print(f"scale_records: {info['families']} families, {info['instances']} instances, {info['results']} results; "
          f"main {info['main_sha'][:12]}, records {info['records_sha'][:12]}; {time.monotonic() - t0:.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
