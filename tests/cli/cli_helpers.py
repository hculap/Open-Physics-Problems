"""Helpers for the opp CLI tests.

Every test works in a fresh `git clone --no-hardlinks` of this repository in a temporary directory.
Fixture families that the tests need (a non-draft numeric family, a formal family) are written into
that temporary clone at test time and committed there only. They are never part of the real
repository: the only families on main are the drafts its owners committed.

`opp(...)` runs the CLI as a solver would, through `uv run`. With `own=True` it runs the clone's own
`tools/opp.py`, which holds only committed code, so those tests first check that tools/, contracts/
and problems/ are committed. Otherwise it runs this checkout's `tools/opp.py` with `--repo <clone>`.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
TOOLS = REPO / "tools"
for _p in (TOOLS, REPO / "problems" / "thomson" / "tests"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import oppcore as o
import thomson_cases as tc

__all__ = [
    "REPO",
    "SELFTEST",
    "add_formal_family",
    "add_numeric_family",
    "base_env",
    "commit_all",
    "git",
    "make_clone",
    "o",
    "opp",
    "receipt_of",
    "tc",
    "tool_path",
    "write_index",
]

SELFTEST = REPO / "problems" / "selftest"
UV = shutil.which("uv")
GIT = shutil.which("git")
KEEP = ("PATH", "HOME", "LANG", "TMPDIR", "TERM", "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "http_proxy",
        "https_proxy", "no_proxy", "SSL_CERT_FILE", "SSL_CERT_DIR")
DROP = ("UV_PROJECT_ENVIRONMENT",)


def tool_path(name: str) -> str:
    path = shutil.which(name)
    if not path:
        pytest.fail(f"{name} is required by the CLI tests and is not on PATH")
    return path


def git(repo: Path, *args: str) -> str:
    r = subprocess.run([tool_path("git"), "-C", str(repo), *args], capture_output=True, text=True, check=False)
    if r.returncode != 0:
        pytest.fail(f"git {' '.join(args)} failed: {r.stderr}")
    return r.stdout


def require_committed() -> None:
    dirty = git(REPO, "status", "--porcelain", "--", "tools", "contracts", "problems")
    if dirty.strip():
        pytest.fail("this test runs the CLI from a fresh clone, which holds only committed files; commit "
                    "tools/, contracts/ and problems/ first. Uncommitted:\n" + dirty)


def make_clone(dest: Path) -> Path:
    r = subprocess.run([tool_path("git"), "clone", "--quiet", "--no-hardlinks", str(REPO), str(dest)],
                       capture_output=True, text=True, check=False)
    if r.returncode != 0:
        pytest.fail(f"git clone failed: {r.stderr}")
    for key, value in (("user.name", "opp test"), ("user.email", "opp-test@example.invalid"),
                       ("commit.gpgsign", "false")):
        git(dest, "config", key, value)
    return dest


def commit_all(repo: Path, message: str) -> str:
    git(repo, "add", "-A")
    git(repo, "commit", "--quiet", "-m", message)
    return git(repo, "rev-parse", "HEAD").strip()


class Env(dict):
    """A subprocess environment whose repr never prints its values (failure reports show fixtures)."""

    def __repr__(self) -> str:
        return f"Env({sorted(self)})"


def base_env(scratch: Path, **extra: str) -> Env:
    """A minimal environment: what git and uv need (PATH, HOME, locale, temp, XDG and UV_* location
    settings, proxies), no credentials and no OPP_* setting, and an empty gh configuration
    directory, so gh is installed but not signed in unless a test signs it in."""
    env = Env({k: v for k, v in os.environ.items()
               if (k in KEEP or k.startswith(("UV_", "XDG_", "LC_"))) and k not in DROP})
    gh_config = scratch / "gh-config-empty"
    gh_config.mkdir(parents=True, exist_ok=True)
    env["GH_CONFIG_DIR"] = str(gh_config)
    env.update(extra)
    return env


def opp(clone: Path, *args: str, own: bool = False, env: dict | None = None, cwd: Path | None = None,
        timeout: int = 900) -> subprocess.CompletedProcess:
    if own:
        require_committed()
        argv = [tool_path("uv"), "run", "--quiet", str(clone / "tools" / "opp.py"), *args]
    elif args and not args[0].startswith("-"):
        argv = [tool_path("uv"), "run", "--quiet", str(TOOLS / "opp.py"), args[0], "--repo", str(clone), *args[1:]]
    else:
        argv = [tool_path("uv"), "run", "--quiet", str(TOOLS / "opp.py"), *args]
    return subprocess.run(argv, cwd=str(cwd or clone), env=env if env is not None else base_env(clone.parent),
                          capture_output=True, text=True, timeout=timeout, check=False)


def receipt_of(result: subprocess.CompletedProcess) -> dict:
    """The receipt `opp verify` prints on stdout; it must validate against receipt.schema.json."""
    try:
        receipt = json.loads(result.stdout)
    except ValueError:
        pytest.fail(f"opp verify printed no receipt (exit {result.returncode}):\n{result.stdout}\n{result.stderr}")
    assert o.validate(receipt, "receipt") == [], o.validate(receipt, "receipt")
    assert receipt["contract"] == "opp-receipt/1" and receipt["diagnostic"] is True
    assert receipt["notice"].startswith("Diagnostic only: this receipt comes from a local run and is not the "
                                        "authoritative result.")
    assert receipt["host"]["run_id"].startswith("local-") and len(receipt["host"]["run_id"]) == 22
    int(receipt["host"]["run_id"][6:], 16)
    assert o.EXIT_CODES[receipt["outcome"]] == result.returncode
    return receipt


# ---------------------------------------------------------------------------
# Fixture families, written into a temporary clone only
# ---------------------------------------------------------------------------

# a published fixture family carries the record of who published it (RULES 1.3, D-040 b)
PUBLISHED_BY_LINES = ["published_by:", "  login: opp-maintainer", "  decision: D-040", "  read_by_person: false",
                 "  agent_check: docs/build/evidence/content-check/fixture.yaml"]


def add_numeric_family(clone: Path, name: str, *, state: str = "draft", selftest: bool = False,
                       fields: tuple[str, ...] = ("electromagnetism",), kind: str = "record",
                       instances: tuple[tuple[str, int, str], ...] = (("n-0002", 2, "published"),)) -> Path:
    """A copy of the self-test family (verifier, schema, baselines, starters) under another id.
    `instances` holds (instance id, N, instance state)."""
    fam = clone / "problems" / name
    (fam / "baselines").mkdir(parents=True)
    (fam / "starter").mkdir()
    for f in ("schema.json", "verifier.py"):
        shutil.copyfile(SELFTEST / f, fam / f)
    (fam / "statement.md").write_text(f"# CLI test fixture {name}\n\nA copy of the self-test family for the "
                                      "opp CLI tests. It is not a problem.\n", encoding="utf-8")
    lines = [
        f"id: {name}", f'title: "CLI test fixture {name} (not a problem)"', f"kind: {kind}", "track: numeric",
        "objective: minimize", "assurance: certified", f"fields: [{', '.join(fields)}]", "source: community",
        "difficulty: 1", f"state: {state}", f"selftest: {'true' if selftest else 'false'}", "version: 1",
        "verifier:", "  entry: verifier.py", "  time_limit_s: 60", "  max_solution_bytes: 200000",
        '  python: "3.12.15"', "comparison:", '  min_improvement: "1e-9"',
        'references: ["Test fixture for tests/cli only; a copy of problems/selftest."]', "license: CC-BY-4.0",
        "instances:",
    ]
    if state == "published":
        lines[10:10] = PUBLISHED_BY_LINES
    for iid, n, inst_state in instances:
        base = SELFTEST / "baselines" / f"n-{n:04d}.yaml"
        shutil.copyfile(base, fam / "baselines" / f"{iid}.yaml")
        starter = json.loads((SELFTEST / "starter" / f"n-{n:04d}.json").read_text(encoding="utf-8"))
        starter["problem"] = f"{name}/{iid}"
        (fam / "starter" / f"{iid}.json").write_text(json.dumps(starter, indent=2) + "\n", encoding="utf-8")
        lines += [f"  - id: {iid}", f"    params: {{n: {n}}}", f"    kind: {kind}",
                  f"    baseline: baselines/{iid}.yaml", f"    state: {inst_state}"]
    (fam / "problem.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")
    o.load_problem(clone, name)          # fails here if the fixture is not a valid problem.yaml
    return fam


def add_formal_family(clone: Path, name: str, *, selftest: bool = True, state: str = "draft",
                      fields: tuple[str, ...] = ("quantum-mechanics",), kind: str = "warmup") -> Path:
    """A formal family whose Challenge.lean is the formal project's warm-up challenge. `kind` is
    the family's (and so its instance's) kind: warmup, theorem or formalize."""
    fam = clone / "problems" / name
    fam.mkdir(parents=True)
    shutil.copyfile(clone / "formal" / "Challenge.lean", fam / "Challenge.lean")
    (fam / "statement.md").write_text(f"# CLI test fixture {name}\n\nThe formal warm-up challenge, for the "
                                      "opp CLI tests. It is not a problem.\n", encoding="utf-8")
    lines = [
        f"id: {name}", f'title: "CLI test fixture {name} (not a problem)"', f"kind: {kind}", "track: formal",
        "objective: satisfy", f"fields: [{', '.join(fields)}]", "source: community", "difficulty: 1",
        f"state: {state}", f"selftest: {'true' if selftest else 'false'}", "version: 1",
        "statement: {version: 1, review: provisional}",
        "formal:", "  theorem: OpenPhysicsProblems.Warmup.hoLengthSq", "  time_limit_s: 1500",
        "  max_solution_bytes: 100000", "  permitted_axioms: [propext, Quot.sound, Classical.choice]",
        'references: ["Test fixture for tests/cli only; the statement is formal/Challenge.lean."]',
        "license: Apache-2.0",
    ]
    if state == "published":
        lines[9:9] = PUBLISHED_BY_LINES
    (fam / "problem.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")
    o.load_problem(clone, name)
    return fam


def write_index(path: Path, clone: Path, records: dict[str, dict | None]) -> dict:
    """A problems.json (contracts/schemas/problems-index.schema.json) naming the given records, as
    the index builder would publish it for these non-draft instances."""
    problems = []
    for pid, record in records.items():
        inst = o.get_instance(clone, pid)
        prob = inst.problem
        problems.append({
            "id": pid, "family": inst.family, "title": prob["title"], "group": o.problem_group(prob, inst.kind),
            "kind": inst.kind, "track": prob["track"], "fields": prob["fields"], "source": prob["source"],
            "difficulty": prob["difficulty"], "state": prob["state"], "scientific_status": "open",
            "activity": "has-results" if record else "untouched", "spec_id": o.spec_id(clone, pid),
            "accepts_submissions": True, "url": f"/problems/{inst.family}/{inst.id}/",
            "report_url": "https://github.com/example/issues/new", "record": record, "baseline": None,
        })
    doc = {"contract": "opp-problems/1", "generated": "2026-11-30T00:00:00Z",
           "main_sha": git(clone, "rev-parse", "HEAD").strip(), "records_sha": None,
           "counts": {"families": 1, "instances": len(problems), "catalog_published": 0}, "groups": [],
           "problems": problems, "catalog": []}
    errs = o.validate(doc, "problems-index")
    assert errs == [], errs
    path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    return doc
