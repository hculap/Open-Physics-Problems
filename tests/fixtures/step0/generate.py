# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "pyyaml==6.0.2",
#   "jsonschema==4.23.0",
#   "referencing==0.35.1",
# ]
# ///
"""Generate the frozen Step 0 fixture data for F4, F5, F6, F8 and F10 (review P2-12).

    uv run tests/fixtures/step0/generate.py            # rewrite the committed trees in place
    uv run tests/fixtures/step0/generate.py --out DIR  # write the same trees under DIR

Deterministic: no clock, no randomness, no network. The cast and the timeline come
from repos.py. Every hash is computed with tools/oppcore.py from the files written
here: submission hashes from the solution bytes, spec_id and env_id from the main
trees, and commit ids from the real repositories repos.make_main replays. Every
record, manifest and the pending snapshot is validated against contracts/schemas
before it is written; a violation stops the run.

The scores are fixture numbers for the pipeline, not science (README.md).
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(HERE))

import oppcore as o  # noqa: E402
import repos as R  # noqa: E402

GENERATED = ("main", "main-v2", "open-pr", "records", "pending.json")
FAM = f"problems/{R.FAMILY}"
PENDING_REPO = "opp-fixture/step0"
RUN_URL = "https://github.com/opp-fixture/step0/actions/runs/{run}/attempts/{attempt}"
MAINTAINER = "opp-maintainer"

PROBLEM_YAML = """\
# Step 0 fixture family (tests/fixtures/step0/README.md): pipeline data, not a physics problem.
id: selftest
title: Self-test family (Step 0 fixture)
kind: record
track: numeric
objective: minimize
assurance: certified
fields:
  - electromagnetism
source: community
difficulty: 1
state: draft
scientific_status: open
status_checked: "2026-10-31"
selftest: true
version: {version}
verifier:
  entry: verifier.py
  time_limit_s: 60
  max_solution_bytes: 100000
  python: "3.12.8"
comparison:
  min_improvement: "0.01"
proposer: null
verifier_author: null
reviewers: []
references:
  - "Step 0 fixture data, not a scientific reference (tests/fixtures/step0/README.md)"
license: CC-BY-4.0
issue: null
instances:
  - id: n-0002
    params:
      n: 2
    kind: record
    baseline: baselines/n-0002.yaml
  - id: n-0004
    params:
      n: 4
    kind: record
    baseline: baselines/n-0004.yaml
"""

# The stub's PEP 723 block is assembled here so this file keeps a single metadata block for uv.
_VERIFIER_META = ("/// script", 'requires-python = ">=3.12"', "dependencies = [", '  "mpmath==1.3.0",',
                  '  "python-flint==0.7.1",', "]", "[tool.uv]", 'exclude-newer = "2026-11-01T00:00:00Z"', "///")
VERIFIER = "".join(f"# {line}\n" for line in _VERIFIER_META) + '''\
"""Step 0 fixture verifier stub, version {version} (tests/fixtures/step0/README.md).

Never executed: only its bytes are hashed into spec_id. Run anyway, it prints
nothing and exits 2, which the numeric runner reads as `error`.
"""
import sys

FIXTURE_VERIFIER_VERSION = {version}


def verify(params: dict, payload: dict) -> dict:
    raise RuntimeError("Step 0 fixture stub: not a verifier")


if __name__ == "__main__":
    sys.exit(2)
'''

STATEMENT = """\
# Self-test family (Step 0 fixture)

Pipeline fixture data for the index tests (tests/fixtures/step0/README.md).
This is not a physics problem, and its scores are fixture numbers.
"""

BASELINE = """\
# Step 0 fixture: no published value, no reference configuration and no recomputed reference.
# The first in-effect result seeds the frontier without setting a record (DECISIONS D-015).
published: null
reference_config: null
recomputed: null
discrepancy_note: null
notes: "Self-test fixture: no reference."
version: 1
"""

DECIMAL = "^-?(0|[1-9][0-9]*)(\\.[0-9]+)?([eE][-+]?[0-9]{1,3})?(?![\\s\\S])"
SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "selftest payload (Step 0 fixture): unit-sphere directions as decimal strings",
    "type": "object",
    "additionalProperties": False,
    "required": ["points"],
    "properties": {
        "points": {
            "type": "array", "minItems": 1, "maxItems": 10000,
            "items": {"type": "array", "minItems": 3, "maxItems": 3,
                      "items": {"type": "string", "maxLength": 120, "pattern": DECIMAL}},
        },
    },
}

# Distinct bytes per file (RULES 2.1). The points are not judged; the scores below are not theirs.
PAYLOADS = {
    "F4": [["0", "0", "1"], ["0", "0", "-1"]],
    "F8_LATE": [["0", "1", "0"], ["0", "-1", "0"]],
    "F8_EARLY": [["1", "0", "0"], ["-1", "0", "0"]],
    "F5": [["1", "1", "1"], ["1", "-1", "-1"], ["-1", "1", "-1"], ["-1", "-1", "1"]],
    "F6": [["1", "-1", "1"], ["1", "1", "-1"], ["-1", "-1", "-1"], ["-1", "1", "1"]],
    "OPEN": [["0", "0", "1"], ["0.9428", "0", "-0.3333"], ["-0.4714", "0.8165", "-0.3333"],
             ["-0.4714", "-0.8165", "-0.3333"]],
}
META = {"agent": "step0-fixture", "model": "none", "human_role": "none",
        "method": "Step 0 fixture data for the index tests; not a scientific result.",
        "derived_from": None, "notes": None}

# run_id -> [(role, outcome, score)]. Fixture numbers (minimize, min_improvement 0.01):
#  n-0002: ada 100 seeds the frontier (no reference, D-015); early 98.995 beats it by the
#          margin; late 99.000 is within the margin of early. In priority order (first_seen)
#          early holds the record; in review order (PR number or run order) late would.
#  n-0004: eve 50 seeds; sam 40 sets and holds the record.
EVALUATIONS = {
    "gh-1001-1": [("F4", "accepted", ("100.000", "100.001"))],
    "gh-1002-1": [("F5", "accepted", ("50.000", "50.001"))],
    "gh-1003-1": [("F6", "accepted", ("40.000", "40.001"))],
    "gh-1004-1": [("F8_LATE", "accepted", ("99.000", "99.001"))],
    "gh-1005-1": [("F8_EARLY", "accepted", ("98.995", "98.996"))],
    "gh-2001-1": [("F5", "error", None), ("F6", "inconclusive", None)],
    "gh-3001-1": [("F4", "accepted", ("100.0002", "100.0008"))],
}
OUTCOME_DETAIL = {  # outcome -> (code, reason, seconds)
    "accepted": (None, None, 7),
    "error": ("environment", "The verifier environment could not be resolved.", 3),
    "inconclusive": ("budget", "The time budget ran out before a decision.", 60),
}


def _pretty(doc) -> bytes:
    return (json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")


def _put(root: Path, rel: str, data: bytes) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)


def _must(errors: list[str], what: str) -> None:
    if errors:
        raise SystemExit(f"generate.py: {what} violates its schema: " + "; ".join(errors[:5]))


def _solution_bytes(role: str) -> bytes:
    s = R.ROLES[role]
    doc = {"problem": s.problem, "payload": {"points": PAYLOADS[role]}, "claimed_score": None, "meta": META}
    return (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def _solution_path(role: str, data: bytes) -> str:
    s = R.ROLES[role]
    return f"{s.folder}{s.file_date}-{o.sha256_hex(data)[:7]}.json"


def write_main_trees(out: Path) -> None:
    main, main_v2, open_pr = out / "main", out / "main-v2", out / "open-pr"
    for root, version in ((main, 1), (main_v2, 2)):
        _put(root, f"{FAM}/problem.yaml", PROBLEM_YAML.format(version=version).encode())
        _put(root, f"{FAM}/verifier.py", VERIFIER.format(version=version).encode())
        _put(root, f"{FAM}/statement.md", STATEMENT.encode())
        _put(root, f"{FAM}/schema.json", _pretty(SCHEMA))
        for inst in ("n-0002", "n-0004"):
            _put(root, f"{FAM}/baselines/{inst}.yaml", BASELINE.encode())
        for s in R.SUBMISSIONS:
            data = _solution_bytes(s.role)
            if s.merged_at is not None:
                _put(root, _solution_path(s.role, data), data)
            elif root == main:
                _put(open_pr, _solution_path(s.role, data), data)


def check_main_trees(out: Path) -> dict[str, dict[str, str]]:
    """Load both trees with oppcore; return version -> problem id -> spec_id."""
    schema = json.loads((out / "main" / FAM / "schema.json").read_text(encoding="utf-8"))
    specs: dict[str, dict[str, str]] = {}
    for version, tree in (("v1", out / "main"), ("v2", out / "main-v2")):
        prob = o.load_problem(tree, R.FAMILY)
        specs[version] = {i.problem_id: o.spec_id(tree, i.problem_id) for i in o.instances(tree, R.FAMILY)}
        for inst in ("n-0002", "n-0004"):
            o.load_baseline(tree, f"{R.FAMILY}/{inst}")
        for s in R.SUBMISSIONS:
            path, data = R.solution(s.role, out)
            doc = o.load_untrusted_json(data, prob["verifier"]["max_solution_bytes"])
            _must(o.validate(doc, "solution"), path)
            _must(o.validate_with(doc["payload"], schema), path + " payload")
    for pid in specs["v1"]:
        if specs["v1"][pid] == specs["v2"][pid]:
            raise SystemExit(f"generate.py: the v2 bump left the spec_id of {pid} unchanged")
    return specs


def write_records(out: Path, specs: dict[str, dict[str, str]], commits: dict[str, str]) -> None:
    trees = {"v1": out / "main", "v2": out / "main-v2"}
    written: set[str] = set()
    for run in R.RUNS:
        number, attempt = run.run_id[3:].split("-")
        for role, outcome, score in EVALUATIONS[run.run_id]:
            s = R.ROLES[role]
            path, data = R.solution(role, out)
            spec = specs[run.version][s.problem]
            mpath = o.manifest_path(spec)
            if mpath not in written:
                stored = o.stored_manifest(trees[run.version], s.problem, commits[run.ran_from])
                _must(o.validate(stored, "manifest"), mpath)
                if o.manifest_spec_id(stored) != spec:
                    raise SystemExit(f"generate.py: {mpath} does not rehash to its spec_id")
                _put(out / "records", mpath, _pretty(stored))
                written.add(mpath)
            env_id = json.loads((out / "records" / mpath).read_text(encoding="utf-8"))["env_id"]
            code, reason, seconds = OUTCOME_DETAIL[outcome]
            sub = o.sha256_id(data)
            record = {
                "contract": "opp-record/1",
                "problem": s.problem,
                "submission": {"sha256": sub, "path": path, "author": s.login, "pr": s.pr,
                               "head_sha": commits["head:" + role], "first_seen": s.first_seen,
                               "first_seen_basis": "check-run", "meta": META},
                "spec": {"spec_id": spec, "env_id": env_id, "main_sha": commits[run.ran_from]},
                "run": {"run_id": run.run_id, "kind": run.kind,
                        "url": RUN_URL.format(run=number, attempt=attempt), "seconds": seconds, "budget_s": None},
                "result": {"outcome": outcome, "code": code, "reason": reason,
                           "score": {"lo": score[0], "hi": score[1]} if score else None, "summary": None},
                "review": {"approved_by": [MAINTAINER], "merged_by": MAINTAINER, "merged_at": s.merged_at},
                "reference": None,
            }
            rpath = o.record_path(s.problem, sub, spec, run.run_id, path)
            _must(o.validate(record, "record"), rpath)
            if record["result"]["score"]:
                o.Enclosure.of(record["result"]["score"])
            _put(out / "records", rpath, _pretty(record))


def write_pending(out: Path, commits: dict[str, str]) -> None:
    s = R.ROLES["OPEN"]
    path, data = R.solution("OPEN", out)
    doc = {
        "contract": "opp-pending/1",
        "repo": PENDING_REPO,
        "fetched_at": R.PENDING_FETCHED_AT,
        "prs": [{"number": s.pr, "author": s.login, "head_sha": commits["head:OPEN"], "created_at": s.opened,
                 "draft": False, "judge_label": False,
                 "files": [{"path": path, "status": "A", "sha256": o.sha256_id(data), "problem": s.problem,
                            "earliest_run": s.first_seen}]}],
    }
    _must(o.validate(doc, "pending"), "pending.json")
    # Canonical JSON (RULES 2): these bytes are also what canonical_json gives for the parsed snapshot.
    (out / "pending.json").write_bytes(o.canonical_json(doc))


def generate(out: Path) -> None:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for name in GENERATED:
        p = out / name
        if p.is_dir():
            shutil.rmtree(p)
        elif p.exists():
            p.unlink()
    write_main_trees(out)
    specs = check_main_trees(out)
    with tempfile.TemporaryDirectory() as td:
        commits = R.make_main(Path(td) / "main", "v2", src=out)
        write_records(out, specs, commits)
        write_pending(out, commits)
        for version in R.VERSIONS:      # the records tree replays into an append-only branch
            R.make_records(Path(td) / f"records-{version}", version, src=out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=HERE, help="folder to write into (default: this folder)")
    a = ap.parse_args()
    generate(a.out)
    n = sum(len(R.tree_files(a.out / name)) for name in GENERATED if name != "pending.json") + 1
    print(f"wrote {n} files under {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
