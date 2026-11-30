"""The formal environment: its files, env_id and spec_id sensitivity, the single Lean version, the
comparator configuration and the challenge lint."""
from __future__ import annotations

import subprocess

import json
import re
import shutil

import lean_helpers as h
import pytest
from lean_helpers import PROBLEM, REPO, THEOREM, jl, o

ENV_FILES = ("formal/lean-toolchain", "formal/lake-manifest.json", "formal/lakefile.toml", "formal/comparator.json")
WORKFLOW = REPO / ".github" / "workflows" / "lean-judge.yml"


@pytest.mark.req("R-B-76", "R-D-137", "R-D-138", "R-D-139")
def test_formal_holds_the_toolchain_the_manifest_and_the_comparator_configuration():
    assert o.FORMAL_ENV_FILES == ENV_FILES
    for rel in ENV_FILES:
        assert (REPO / rel).is_file(), rel
    assert jl.TOOLCHAIN_RE.fullmatch((REPO / "formal/lean-toolchain").read_text())
    pkgs = jl._manifest_packages(REPO)
    assert {p["name"] for p in pkgs} >= {"Physlib", "mathlib"} and all(len(p["rev"]) == 40 for p in pkgs)
    physlib = next(p for p in pkgs if p["name"] == "Physlib")
    assert physlib["rev"] == "7d983883c51c3b2519026b9fff4a1d9d6bc44ad2"
    assert 'rev = "7d983883c51c3b2519026b9fff4a1d9d6bc44ad2"' in (REPO / "formal/lakefile.toml").read_text()


@pytest.mark.req("R-A-167", "R-B-108")
def test_the_formal_env_id_hashes_exactly_the_four_files():
    env = o.formal_env(REPO)
    assert env == {"contract": "opp-env/1", "track": "formal",
                   "inputs": {rel: o.file_sha256_id(REPO / rel) for rel in ENV_FILES}}
    manifest, pre = o.spec_manifest(REPO, PROBLEM)
    assert pre == env and manifest["env_id"] == o.env_id(env)
    out = jl.run_lean(REPO, PROBLEM, h.FIXTURES / "hostile" / "Solution.lean", "record")
    assert out["env_id"] == o.env_id(env) and out["spec_id"] == o.spec_id(REPO, PROBLEM)


@pytest.mark.req("R-B-109", "R-A-186")
@pytest.mark.parametrize("rel", [*ENV_FILES, "problems/selftest-lean/Challenge.lean"])
def test_changing_an_environment_file_or_the_statement_changes_env_id_and_spec_id(tmp_path, rel):
    repo = h.make_formal_repo(tmp_path / "repo")
    before_env, before_spec = o.spec_manifest(repo, PROBLEM)[0]["env_id"], o.spec_id(repo, PROBLEM)
    with open(repo / rel, "a", encoding="utf-8") as fh:
        fh.write("\n")
    after_env, after_spec = o.spec_manifest(repo, PROBLEM)[0]["env_id"], o.spec_id(repo, PROBLEM)
    assert after_spec != before_spec
    assert (after_env != before_env) == (rel in ENV_FILES)


@pytest.mark.req("R-A-184", "R-E-185")
def test_exactly_one_lean_environment_is_in_the_repository():
    # tracked files only: agent worktrees under .claude/ and build output are not the repository
    tracked = subprocess.run(["git", "-C", str(REPO), "ls-files", "-z"], capture_output=True, check=True).stdout
    found = sorted(f for f in tracked.decode().split("\0") if f.rsplit("/", 1)[-1] == "lean-toolchain")
    assert found == ["formal/lean-toolchain"]
    for fam in jl.formal_families(REPO):
        assert o.spec_manifest(REPO, f"{fam}/v{o.load_problem(REPO, fam)['statement']['version']}")[1] == \
            o.formal_env(REPO)


@pytest.mark.req("R-A-169", "R-E-82")
def test_one_source_of_truth_for_the_lean_version():
    version = jl.toolchain_version(REPO)
    assert tuple(int(x) for x in version.split(".")) >= (4, 35, 0), "lake comparator needs Lean 4.35 or later"
    pins = jl.LEAN_TARBALLS[version]
    assert set(pins) == {"x86_64", "aarch64"}
    for machine, (name, sha) in pins.items():
        assert re.fullmatch(r"[0-9a-f]{64}", sha)
        assert name == f"lean-{version}-linux{'_aarch64' if machine == 'aarch64' else ''}.tar.zst"
    t = jl.tarball(REPO, "x86_64")
    assert t == {"LEAN_VERSION": version, "LEAN_TARBALL": f"lean-{version}-linux.tar.zst",
                 "LEAN_SHA256": "2b7ab1ed8b92d2e6abfaf41344823b510064dbc9c0260cac73eb496ab2dea6eb",
                 "LEAN_URL": f"https://github.com/leanprover/lean4/releases/download/v{version}/lean-{version}-linux.tar.zst",
                 "LEAN_DIRNAME": f"lean-{version}-linux"}
    # The spike pinned the same x86_64 digest (docs/build/evidence/spike-lean/spike-lean.yml.txt).
    spike = (REPO / "docs/build/evidence/spike-lean/spike-lean.yml.txt").read_text()
    assert f"LEAN_SHA256: {t['LEAN_SHA256']}" in spike and f'LEAN_VERSION: "{version}"' in spike
    # The workflow takes the version and digest from the judge and names no Lean version itself.
    wf = WORKFLOW.read_text()
    assert "uv run tools/judge_lean.py toolchain" in wf and 'sha256sum --check' in wf
    assert not re.search(r"lean4?[-:v ]*\d+\.\d+\.\d+|LEAN_VERSION:", wf), "a Lean version is pinned in the workflow"
    with pytest.raises(o.ContractError, match="no pinned Lean 4.36.0 tarball for riscv64"):
        jl.tarball(REPO, "riscv64")


def test_a_toolchain_file_in_another_shape_is_refused(tmp_path):
    repo = h.make_formal_repo(tmp_path / "repo")
    (repo / "formal/lean-toolchain").write_text("leanprover/lean4:nightly\n")
    with pytest.raises(o.ContractError, match="is not `leanprover/lean4:vX.Y.Z`"):
        jl.toolchain_version(repo)


@pytest.mark.req("R-A-183", "R-E-159")
def test_the_comparator_configuration_permits_theorem_holes_only(tmp_path):
    base = json.loads((REPO / "formal/comparator.json").read_text())
    assert "definition_names" not in base and base["theorem_names"] == [THEOREM]
    prob = o.load_problem(REPO, "selftest-lean")
    cfg = jl.comparator_config(REPO, prob)
    assert cfg == {"challenge_module": "Challenge", "solution_module": "Solution", "theorem_names": [THEOREM],
                   "permitted_axioms": ["Classical.choice", "Quot.sound", "propext"]}
    for extra in ({"definition_names": ["X.f"]}, {"enable_nanoda": False}, {"external_kernels": []}):
        repo = h.make_formal_repo(tmp_path / f"repo-{next(iter(extra))}")
        (repo / "formal/comparator.json").write_text(json.dumps(base | extra))
        with pytest.raises(jl._Finished) as exc:
            jl.comparator_config(repo, prob)
        assert exc.value.code == "environment" and "no definition holes" in exc.value.reason


@pytest.mark.req("R-A-166", "R-A-183", "R-E-159", "R-D-219", "R-B-73")
def test_the_challenge_lint_accepts_the_warm_up_and_refuses_holes_and_changes():
    text = (REPO / "formal/Challenge.lean").read_text(encoding="utf-8")
    assert jl.challenge_problems(text, THEOREM) == []
    bad = {
        "definition hole": text.replace("open Constants", "open Constants\n\nnoncomputable def f : ℝ := sorry"),
        "second theorem": text.replace("end OpenPhysicsProblems", "theorem t2 : True := sorry\n\nend OpenPhysicsProblems"),
        "proved": text.replace("by\n  sorry", "Q.ξ_sq"),
        "axiom": text.replace("open Constants", "open Constants\n\naxiom a : False"),
        "instance": text.replace("open Constants", "open Constants\n\ninstance : Inhabited ℝ := ⟨0⟩"),
        "option": text.replace("open Constants", "open Constants\n\nset_option maxHeartbeats 0"),
        "open in": text.replace("open Constants", "open Constants in"),
        "wrong name": text.replace("hoLengthSq", "hoLength"),
        "unclosed": text.replace("end OpenPhysicsProblems.Warmup", ""),
    }
    for what, t in bad.items():
        assert jl.challenge_problems(t, THEOREM), what
    # Comments do not count: a doc comment that mentions `def` or `# heading` is fine.
    assert jl.challenge_problems(text.replace("/-!", "/-! def x := 1\n#eval 1\n"), THEOREM) == []


def test_strip_comments_keeps_strings_and_lines():
    assert jl.strip_comments('a -- c\nb /- x /- y -/ z -/ "-- s" d') == 'a \nb            "-- s" d'


@pytest.mark.req("R-D-141", "R-D-142", "R-B-73")
def test_every_formal_family_has_its_files_and_a_solution_template():
    fams = jl.formal_families(REPO)
    assert "selftest-lean" in fams
    for fam in fams:
        d = o.problem_dir(REPO, fam)
        prob = o.load_problem(REPO, fam)
        for name in ("problem.yaml", "statement.md", "Challenge.lean", "starter/template.lean"):
            assert (d / name).is_file(), f"{fam}: {name}"
        assert not (d / "verifier.py").exists() and not (d / "schema.json").exists()
        assert jl.challenge_problems((d / "Challenge.lean").read_text(encoding="utf-8"), prob["formal"]["theorem"]) == []
        template = (d / "starter/template.lean").read_text(encoding="utf-8")
        assert template == jl.solution_template(REPO, fam)
        assert o.parse_lean_header(template, fam, str(prob["statement"]["version"]))["agent"] == "your-agent-name"


@pytest.mark.req("R-E-156")
def test_every_formal_statement_is_provisional():
    for fam in jl.formal_families(REPO):
        assert o.load_problem(REPO, fam)["statement"]["review"] == "provisional", fam


@pytest.mark.req("R-B-160", "R-B-162")
@pytest.mark.parametrize("edit,error", [
    (lambda t: t + "verifier:\n  entry: verifier.py\n  time_limit_s: 60\n  max_solution_bytes: 1\n  python: \"3.12.15\"\n",
     "problem.yaml"),
    (lambda t: t + "instances: []\n", "problem.yaml"),
    (lambda t: t.replace("statement:\n  version: 1\n  review: provisional", "statement:\n  version: 1"), "problem.yaml"),
    (lambda t: t.replace("version: 1                # equals", "version: 2                # equals"),
     "version must equal statement.version"),
])
def test_formal_problem_yaml_shape_is_enforced(tmp_path, edit, error):
    repo = h.make_formal_repo(tmp_path / "repo")
    y = repo / "problems/selftest-lean/problem.yaml"
    y.write_text(edit(y.read_text()))
    with pytest.raises(o.ContractError, match=error):
        o.load_problem(repo, "selftest-lean")


def test_prefetch_refuses_an_unclean_or_solution_holding_project(tmp_path, monkeypatch, capsys):
    repo = h.make_formal_repo(tmp_path / "repo")
    monkeypatch.delenv("OPP_LEAN_PACKAGES", raising=False)
    (repo / "formal/Solution.lean").write_text("x")
    assert jl.prefetch(repo) == 2
    assert "the trusted project must never hold a solution" in capsys.readouterr().err
    (repo / "formal/Solution.lean").unlink()
    (repo / "formal/.lake").mkdir()
    assert jl.prefetch(repo, require_clean=True) == 2
    assert "an authoritative run starts from a clean checkout" in capsys.readouterr().err
    shutil.rmtree(repo / "formal/.lake")
    monkeypatch.setenv("OPP_LEAN_PACKAGES", str(tmp_path / "elsewhere"))
    assert jl.prefetch(repo) == 2
    assert "unset OPP_LEAN_PACKAGES" in capsys.readouterr().err
