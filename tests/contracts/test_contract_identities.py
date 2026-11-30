"""Identities (RULES 2): submission hash, env_id, spec_id and its manifest, policy_id, and the
invalidation matrix that says which change voids which evidence.

Every sensitivity test copies a real family into a temporary repository, changes one input and
compares identities computed by oppcore, the single implementation the judges, `record`, the index
and the CLI import.
"""
from __future__ import annotations

import re

import hashlib
import json
import shutil
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))
import oppcore as o  # noqa: E402

FIX = REPO / "tests" / "fixtures" / "step0"
NUM = "selftest/n-0002"
LEAN = "selftest-lean/v1"


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A copy of the self-test families and the formal environment, outside the real checkout."""
    for rel in ("problems/selftest", "problems/selftest-lean", "formal"):
        shutil.copytree(REPO / rel, tmp_path / rel, ignore=shutil.ignore_patterns("__pycache__", ".lake", "solutions"))
    return tmp_path


def edit(path: Path, old: str, new: str, count: int = 1) -> None:
    text = path.read_text(encoding="utf-8")
    assert old in text, (path, old)
    path.write_text(text.replace(old, new, count), encoding="utf-8")


def ids(repo: Path, pid: str = NUM) -> tuple[str, str | None, str]:
    manifest, env = o.spec_manifest(repo, pid)
    policy = o.policy_id(repo, pid) if pid == NUM else None
    return o.spec_id(repo, pid), policy, o.env_id(env)


# ---------------------------------------------------------------------------
# spec_id (RULES 2.3)
# ---------------------------------------------------------------------------

@pytest.mark.req("R-B-89")
def test_spec_id_is_the_hash_of_the_canonical_manifest_and_is_deterministic(repo):
    manifest, _ = o.spec_manifest(REPO, NUM)
    assert o.spec_id(REPO, NUM) == o.spec_id(REPO, NUM) == o.spec_id(repo, NUM)
    assert o.spec_id(REPO, NUM) == "sha256:" + hashlib.sha256(o.canonical_json(manifest)).hexdigest()
    shuffled = dict(reversed(list(manifest.items())))
    assert o.canonical_json(shuffled) == o.canonical_json(manifest)
    assert o.canonical_json(manifest) == json.dumps(manifest, sort_keys=True, separators=(",", ":"),
                                                    ensure_ascii=False).encode("utf-8")


@pytest.mark.parametrize("check", [
    pytest.param("statement_version", marks=pytest.mark.req("R-B-90")),
    pytest.param("params", marks=pytest.mark.req("R-B-91")),
    pytest.param("schema", marks=pytest.mark.req("R-B-92")),
    pytest.param("verifier", marks=pytest.mark.req("R-B-93")),
    pytest.param("judge", marks=pytest.mark.req("R-B-94")),
    pytest.param("env_id", marks=pytest.mark.req("R-B-95")),
])
def test_the_manifest_holds_each_specification_input(check):
    m, env = o.spec_manifest(REPO, NUM)
    prob = o.load_problem(REPO, "selftest")
    fam = REPO / "problems" / "selftest"
    if check == "statement_version":
        assert m["statement_version"] == prob["version"]
        assert o.spec_manifest(REPO, LEAN)[0]["statement_version"] == o.load_problem(REPO, "selftest-lean")["statement"]["version"]
    elif check == "params":
        assert m["params"] == o.get_instance(REPO, NUM).params == {"n": 2}
    elif check == "schema":
        assert m["inputs"]["problems/selftest/schema.json"] == o.file_sha256_id(fam / "schema.json")
    elif check == "verifier":
        assert m["inputs"]["problems/selftest/verifier.py"] == o.file_sha256_id(fam / "verifier.py")
        lean = o.spec_manifest(REPO, LEAN)[0]
        assert lean["inputs"] == {"problems/selftest-lean/Challenge.lean":
                                  o.file_sha256_id(REPO / "problems" / "selftest-lean" / "Challenge.lean")}
    elif check == "judge":
        v = prob["verifier"]
        assert m["judge"] == {"runner": o.RUNNER_NUMERIC, "entry": "verifier.py", "time_limit_s": v["time_limit_s"],
                              "max_solution_bytes": v["max_solution_bytes"], "python": v["python"]}
        # the precision ladder lives in verifier.py, so the verifier hash above covers it (RULES 2.3)
        assert "PRECISION_BITS = (" in (fam / "verifier.py").read_text(encoding="utf-8")
    else:
        assert m["env_id"] == o.env_id(env) == o.env_id(o.numeric_env(REPO, "selftest"))


_SELFTEST_VERSION = int(re.search(r"^version: (\d+)$", (REPO / "problems/selftest/problem.yaml")
                                .read_text(encoding="utf-8"), re.M).group(1))

SPEC_CHANGES = {
    # id: (file under the copy, old text, new text)
    # the live canary's version moves (e2e I3 bumps it), so the edit adds one to whatever it is
    "statement version": ("problems/selftest/problem.yaml", f"version: {_SELFTEST_VERSION}\n",
                          f"version: {_SELFTEST_VERSION + 1}\n"),
    "instance params": ("problems/selftest/problem.yaml", "params: {n: 2}", "params: {n: 2, k: 1}"),
    "schema.json": ("problems/selftest/schema.json", '"minItems": 2', '"minItems": 1'),
    "verifier.py": ("problems/selftest/verifier.py", "PRECISION_BITS = (128, 192, 256)", "PRECISION_BITS = (128, 256)"),
    "time limit": ("problems/selftest/problem.yaml", "time_limit_s: 60", "time_limit_s: 61"),
    "size limit": ("problems/selftest/problem.yaml", "max_solution_bytes: 200000", "max_solution_bytes: 200001"),
    "python pin": ("problems/selftest/problem.yaml", 'python: "3.12.15"', 'python: "3.12.16"'),
    "dependency pin": ("problems/selftest/verifier.py", "python-flint==0.7.1", "python-flint==0.7.0"),
    "exclude-newer": ("problems/selftest/verifier.py", 'exclude-newer = "2026-11-01T00:00:00Z"',
                      'exclude-newer = "2026-11-02T00:00:00Z"'),
}


@pytest.mark.req("R-B-96")
@pytest.mark.parametrize("change", sorted(SPEC_CHANGES))
def test_changing_any_single_manifest_input_gives_a_new_spec_id(repo, change):
    rel, old, new = SPEC_CHANGES[change]
    before = o.spec_id(repo, NUM)
    edit(repo / rel, old, new)
    assert o.spec_id(repo, NUM) != before, change


LEAN_CHANGES = {
    "Challenge.lean": ("problems/selftest-lean/Challenge.lean", None, "\n-- changed\n"),
    "theorem": ("problems/selftest-lean/problem.yaml", "theorem: OpenPhysicsProblems.Warmup.hoLengthSq",
                "theorem: OpenPhysicsProblems.Warmup.other"),
    "time limit": ("problems/selftest-lean/problem.yaml", "time_limit_s: 600", "time_limit_s: 601"),
    "size limit": ("problems/selftest-lean/problem.yaml", "max_solution_bytes: 50000", "max_solution_bytes: 50001"),
    "axioms": ("problems/selftest-lean/problem.yaml", "[Classical.choice, Quot.sound, propext]", "[Quot.sound, propext]"),
}


@pytest.mark.req("R-B-96")
@pytest.mark.parametrize("change", sorted(LEAN_CHANGES))
def test_changing_a_formal_manifest_input_gives_a_new_spec_id(repo, change):
    rel, old, new = LEAN_CHANGES[change]
    before = o.spec_id(repo, LEAN)
    if old is None:
        (repo / rel).write_text((repo / rel).read_text(encoding="utf-8") + new, encoding="utf-8")
    else:
        edit(repo / rel, old, new)
    assert o.spec_id(repo, LEAN) != before, change


METADATA = {
    "title": ("title: \"Pipeline self-test (Thomson verifier on N = 2, 3, 4, 6)\"", "title: \"Another title\""),
    "state": ("state: draft", ("state: published\npublished_by:\n  login: hculap\n  decision: D-040\n"
                               "  read_by_person: false\n  agent_check: docs/build/evidence/content-check/selftest.yaml")),
    "known_gaps": ("difficulty: 1", "difficulty: 1\nknown_gaps:\n  - \"The source states no error bound.\""),
    "reviewers": ("reviewers: []", "reviewers: [someone]"),
    "difficulty": ("difficulty: 1", "difficulty: 4"),
    "references": ("references:\n", "references:\n  - \"An added citation.\"\n"),
}


@pytest.mark.req("R-B-97")
@pytest.mark.parametrize("change", sorted(METADATA))
def test_non_spec_metadata_leaves_spec_id_unchanged(repo, change):
    old, new = METADATA[change]
    before = o.spec_id(repo, NUM), o.policy_id(repo, NUM)
    edit(repo / "problems/selftest/problem.yaml", old, new)
    o.load_problem(repo, "selftest")                     # still a valid problem.yaml
    assert (o.spec_id(repo, NUM), o.policy_id(repo, NUM)) == before, change
    edit(repo / "problems/selftest/statement.md", "#", "# changed\n#")
    assert o.spec_id(repo, NUM) == before[0]


@pytest.mark.req("R-B-114")
def test_the_stored_manifest_lists_every_hashed_input_with_its_hash():
    stored = o.stored_manifest(REPO, NUM, "0" * 40)
    assert o.validate(stored, "manifest") == [], o.validate(stored, "manifest")
    v = o.load_problem(REPO, "selftest")["verifier"]["entry"]
    assert stored["inputs"] == {p: o.file_sha256_id(REPO / p) for p in
                                ("problems/selftest/schema.json", f"problems/selftest/{v}")}
    assert o.validate(dict(stored, inputs={"problems/selftest/verifier.py": "deadbeef"}), "manifest")
    lean = o.stored_manifest(REPO, LEAN, "0" * 40)
    assert o.validate(lean, "manifest") == [] and set(lean["inputs"]) == {"problems/selftest-lean/Challenge.lean"}


@pytest.mark.req("R-B-115")
def test_the_main_commit_is_a_pointer_outside_the_spec_id():
    a = o.stored_manifest(REPO, NUM, "1" * 40)
    b = o.stored_manifest(REPO, NUM, "2" * 40)
    assert a["main_sha"] != b["main_sha"] and a["spec_id"] == b["spec_id"] == o.spec_id(REPO, NUM)
    assert o.manifest_spec_id(a) == o.manifest_spec_id(b) == a["spec_id"]
    hashed, _ = o.spec_manifest(REPO, NUM)
    assert "main_sha" not in hashed and "spec_id" not in hashed


# ---------------------------------------------------------------------------
# env_id (RULES 2.2)
# ---------------------------------------------------------------------------

@pytest.mark.req("R-D-140", "R-E-186")
@pytest.mark.parametrize("rel", o.FORMAL_ENV_FILES)
def test_the_formal_env_id_is_a_hash_over_the_environment_files(repo, rel):
    env = o.formal_env(repo)
    assert set(env["inputs"]) == set(o.FORMAL_ENV_FILES)
    assert {"formal/lean-toolchain", "formal/lake-manifest.json", "formal/lakefile.toml"} <= set(env["inputs"])
    assert env["inputs"][rel] == o.file_sha256_id(repo / rel)
    before_env, before_spec = o.env_id(env), o.spec_id(repo, LEAN)
    (repo / rel).write_bytes((repo / rel).read_bytes() + b"\n")
    assert o.env_id(o.formal_env(repo)) != before_env
    assert o.spec_id(repo, LEAN) != before_spec
    (repo / rel).unlink()
    with pytest.raises(o.ContractError, match="formal environment file missing"):
        o.formal_env(repo)


# Frozen fixtures: hand-built preimages and the values they hash to. A change to canonical JSON, to the
# preimage fields or to the hash breaks these tests on purpose (RULES 2; a contract change needs a DECISIONS
# entry and a re-run of every slice).
NUMERIC_VERIFIER = ('# /// script\n# requires-python = ">=3.12"\n# dependencies = ["mpmath==1.3.0", "python-flint==0.7.1"]\n'
                    '# [tool.uv]\n# exclude-newer = "2026-11-01T00:00:00Z"\n# ///\nprint("fixture")\n')
NUMERIC_ENV = {"contract": "opp-env/1", "track": "numeric", "python": "3.12.15",
               "dependencies": ["mpmath==1.3.0", "python-flint==0.7.1"], "exclude_newer": "2026-11-01T00:00:00Z"}
FORMAL_FILES = {"formal/lean-toolchain": b"leanprover/lean4:v4.35.0\n", "formal/lake-manifest.json": b"{}\n",
                "formal/lakefile.toml": b"name = \"fixture\"\n", "formal/comparator.json": b"{}\n"}
GOLDEN_NUMERIC_ENV = "sha256:5f81b87af267905f08ff7a5f941d594a33d4af9c56f25ba2aa79f2764ea16f5e"
GOLDEN_FORMAL_ENV = "sha256:35938aafe29fc22bb72036c4269f5c408ea6adabf93e0688ed87dc5909b0e740"


@pytest.mark.req("R-E-11")
def test_env_id_is_frozen_with_one_fixture_per_track(tmp_path):
    fam = tmp_path / "problems" / "fixture"
    fam.mkdir(parents=True)
    (fam / "verifier.py").write_text(NUMERIC_VERIFIER, encoding="utf-8")
    prob = {"verifier": {"entry": "verifier.py", "python": "3.12.15"}}
    assert o.numeric_env(tmp_path, "fixture", prob) == NUMERIC_ENV
    assert o.env_id(NUMERIC_ENV) == "sha256:" + hashlib.sha256(
        b'{"contract":"opp-env/1","dependencies":["mpmath==1.3.0","python-flint==0.7.1"],'
        b'"exclude_newer":"2026-11-01T00:00:00Z","python":"3.12.15","track":"numeric"}').hexdigest()
    assert o.env_id(NUMERIC_ENV) == GOLDEN_NUMERIC_ENV
    for rel, data in FORMAL_FILES.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_bytes(data)
    formal = o.formal_env(tmp_path)
    assert formal == {"contract": "opp-env/1", "track": "formal",
                      "inputs": {rel: "sha256:" + hashlib.sha256(d).hexdigest() for rel, d in FORMAL_FILES.items()}}
    assert o.env_id(formal) == GOLDEN_FORMAL_ENV
    # an unpinned dependency or a missing exclude-newer is a validation error, not a different env_id
    (fam / "verifier.py").write_text(NUMERIC_VERIFIER.replace("mpmath==1.3.0", "mpmath>=1.3"), encoding="utf-8")
    with pytest.raises(o.ContractError, match="not pinned"):
        o.numeric_env(tmp_path, "fixture", prob)


# ---------------------------------------------------------------------------
# policy_id (RULES 2.4)
# ---------------------------------------------------------------------------

POLICY_CHANGES = {
    # id: (row, file, old, new)
    "objective": ("R-B-99", "problems/selftest/problem.yaml", "objective: minimize", "objective: maximize"),
    "min_improvement": ("R-B-100", "problems/selftest/problem.yaml", 'min_improvement: "1e-9"', 'min_improvement: "1e-8"'),
    "instance override": ("R-B-100", "problems/selftest/problem.yaml", "    baseline: baselines/n-0002.yaml\n",
                          "    baseline: baselines/n-0002.yaml\n    min_improvement: \"1e-3\"\n"),
    "baseline file": ("R-B-101", "problems/selftest/baselines/n-0002.yaml", "version: 1", "version: 2"),
}


@pytest.mark.parametrize("change", [
    pytest.param("baseline file", marks=pytest.mark.req("R-B-101", "R-B-105")),
    pytest.param("instance override", marks=pytest.mark.req("R-B-100", "R-B-105")),
    pytest.param("min_improvement", marks=pytest.mark.req("R-B-100", "R-B-105")),
    pytest.param("objective", marks=pytest.mark.req("R-B-99", "R-B-105")),
])
def test_each_policy_input_changes_policy_id_and_no_spec_id(repo, change):
    _, rel, old, new = POLICY_CHANGES[change]
    spec, policy, env = ids(repo)
    pre = o.policy_preimage(repo, NUM)
    edit(repo / rel, old, new)
    spec2, policy2, env2 = ids(repo)
    assert policy2 != policy and (spec2, env2) == (spec, env), change
    after = o.policy_preimage(repo, NUM)
    assert {k for k in pre if pre[k] != after[k]} == {"objective": {"objective"}, "min_improvement": {"min_improvement"},
                                                      "instance override": {"min_improvement"},
                                                      "baseline file": {"baseline"}}[change]


def test_every_policy_change_case_is_parametrized():
    marked = test_each_policy_input_changes_policy_id_and_no_spec_id.pytestmark
    [param] = [m for m in marked if m.name == "parametrize"]
    cases = {p.values[0]: {a for mk in p.marks for a in mk.args} for p in param.args[1]}
    assert set(cases) == set(POLICY_CHANGES)
    assert all(POLICY_CHANGES[c][0] in rows for c, rows in cases.items())


@pytest.mark.req("R-B-101", "R-B-102", "R-B-100")
def test_the_policy_preimage_names_its_inputs():
    pre = o.policy_preimage(REPO, NUM)
    assert pre == {"contract": "opp-policy/1", "objective": "minimize", "min_improvement": "1e-9",
                   "baseline": o.file_sha256_id(REPO / "problems/selftest/baselines/n-0002.yaml"),
                   "priority_rule": "opp-priority/1"}
    assert o.policy_id(REPO, NUM) == o.sha256_id(o.canonical_json(pre))


@pytest.mark.req("R-B-102", "R-B-105")
def test_the_priority_rule_version_changes_policy_id_and_no_spec_id(repo, monkeypatch):
    spec, policy, _ = ids(repo)
    monkeypatch.setattr(o, "PRIORITY_RULE", "opp-priority/2")
    assert o.policy_preimage(repo, NUM)["priority_rule"] == "opp-priority/2"
    assert o.policy_id(repo, NUM) != policy and o.spec_id(repo, NUM) == spec


@pytest.mark.req("R-D-260")
def test_a_baseline_correction_changes_policy_id(repo):
    _, policy, _ = ids(repo)
    edit(repo / "problems/selftest/baselines/n-0002.yaml", 'value: "0.500000000"', 'value: "0.500000001"')
    o.load_baseline(repo, NUM)
    assert o.policy_id(repo, NUM) != policy


GOLDEN_POLICY_F0 = "sha256:47d2a3ccdb9f4774fa58bd922afecc027e210507db4d777a59baaaf52c9883aa"


@pytest.mark.req("R-E-10")
def test_policy_id_is_frozen_with_a_fixture_computed_from_its_inputs():
    main = FIX / "main"
    pre = {"contract": "opp-policy/1", "objective": "minimize",
           "min_improvement": o.load_problem(main, "selftest")["comparison"]["min_improvement"],
           "baseline": "sha256:" + hashlib.sha256((main / "problems/selftest/baselines/n-0002.yaml").read_bytes()).hexdigest(),
           "priority_rule": "opp-priority/1"}
    assert o.policy_preimage(main, NUM) == pre
    assert o.policy_id(main, NUM) == "sha256:" + hashlib.sha256(o.canonical_json(pre)).hexdigest()
    assert o.policy_id(main, NUM) == GOLDEN_POLICY_F0


# ---------------------------------------------------------------------------
# Submission hash (RULES 2.1)
# ---------------------------------------------------------------------------

ADA = FIX / "main" / "problems" / "selftest" / "solutions" / "n-0002" / "ada" / "2026-11-01-1455a21.json"
ADA_SHA = "sha256:1455a2197e434742a43b00776f0780c920ae967416b64880138c2073c62b7e12"


@pytest.mark.req("R-B-110")
def test_a_submission_is_the_sha256_of_its_exact_bytes(tmp_path):
    lf = ADA.read_bytes()
    variants = [lf, lf.replace(b"\n", b"\r\n"), lf + b"\n", lf.replace(b": ", b":"), b"\xef\xbb\xbf" + lf]
    hashes = [o.sha256_id(v) for v in variants]
    assert len(set(hashes)) == len(variants), "no normalisation: every byte counts"
    assert hashes[0] == "sha256:" + hashlib.sha256(lf).hexdigest() == ADA_SHA
    import judge_numeric as jn

    crlf = tmp_path / "crlf.json"
    crlf.write_bytes(variants[1])
    out = jn.run_numeric(REPO, NUM, crlf, "pr-check", head_sha="0" * 40)
    assert out["submission_sha256"] == hashes[1] != ADA_SHA


@pytest.mark.req("R-E-08")
def test_the_fixture_file_hashes_to_its_value_in_every_component(tmp_path):
    """oppcore (gate and record), the numeric judge, the record file the Step 0 fixture stores, its
    record path, and the index built from those commits all name the same hash for ADA."""
    assert o.file_sha256_id(ADA) == o.sha256_id(ADA.read_bytes()) == ADA_SHA
    assert o.solution_name_ok("ada/2026-11-01-1455a21.json", ADA.read_bytes())
    import judge_numeric as jn

    assert jn.run_numeric(REPO, NUM, ADA, "pr-check", head_sha="0" * 40)["submission_sha256"] == ADA_SHA
    recs = sorted((FIX / "records" / "records" / "selftest" / "n-0002" / o.bare_hex(ADA_SHA)).glob("*.json"))
    assert recs and all(json.loads(r.read_text())["submission"]["sha256"] == ADA_SHA for r in recs)
    sys.path.insert(0, str(FIX))
    import build_index
    import repos

    main_dir, records_dir, _, _ = repos.make_repos(tmp_path)
    lb = json.loads(build_index.build(main_dir, records_dir, pending=(FIX / "pending.json").read_bytes(),
                                      include_selftest=True)["leaderboard.json"])
    inst = next(i for i in lb["instances"] if i["id"] == NUM)
    paths = {r["path"]: r["submission_sha256"] for r in inst["results"]}
    assert paths["problems/selftest/solutions/n-0002/ada/2026-11-01-1455a21.json"] == ADA_SHA


# ---------------------------------------------------------------------------
# The invalidation matrix (RULES 2.3, 2.4, 4; fixture F7)
# ---------------------------------------------------------------------------

def _record(spec: str) -> dict:
    return {"contract": "opp-record/1", "problem": NUM, "reference": None,
            "submission": {"sha256": ADA_SHA, "path": "problems/selftest/solutions/n-0002/ada/2026-11-01-1455a21.json",
                           "author": "ada", "pr": 1, "head_sha": "1" * 40, "first_seen": "2026-11-01T00:00:00Z",
                           "first_seen_basis": "check-run", "meta": None},
            "spec": {"spec_id": spec, "env_id": "sha256:" + "e" * 64, "main_sha": "2" * 40},
            "run": {"run_id": "gh-1-1", "kind": "record", "url": "https://github.com/o/r/actions/runs/1", "seconds": 1},
            "result": {"outcome": "accepted", "code": None, "reason": None, "score": {"lo": "0.5", "hi": "0.5"},
                       "summary": None},
            "review": None}


MATRIX = {
    # change: (file, old, new, spec changes, policy changes, env changes)
    "specification": ("problems/selftest/verifier.py", "PRECISION_BITS = (128, 192, 256)", "PRECISION_BITS = (128, 256)",
                      True, False, False),
    "policy": ("problems/selftest/baselines/n-0002.yaml", "version: 1", "version: 2", False, True, False),
    "environment": ("problems/selftest/verifier.py", "python-flint==0.7.1", "python-flint==0.7.0", True, False, True),
    "site-only": ("site/index.html", None, "<p>site-only change</p>\n", False, False, False),
}


@pytest.mark.req("R-E-13")
@pytest.mark.parametrize("change", sorted(MATRIX))
def test_the_invalidation_matrix(repo, change):
    rel, old, new, spec_moves, policy_moves, env_moves = MATRIX[change]
    spec, policy, env = ids(repo)
    rec = _record(spec)
    assert o.validate(rec, "record") == []
    if old is None:
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(new, encoding="utf-8")
    else:
        edit(repo / rel, old, new)
    spec2, policy2, env2 = ids(repo)
    assert (spec2 != spec, policy2 != policy, env2 != env) == (spec_moves, policy_moves, env_moves), change
    # evidence: an evaluation stays in effect only under its spec_id; a policy change re-derives claims
    # from the stored score and needs no judge run (RULES 2.4, 4)
    state = o.reconcile([rec], spec2)["state"]
    assert state == ("none" if spec_moves else "in-effect"), (change, state)
