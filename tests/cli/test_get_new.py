"""`opp get` and `opp new`."""
from __future__ import annotations

import datetime as dt
import hashlib
import json

import pytest
from cli_helpers import (
    SELFTEST,
    add_formal_family,
    base_env,
    commit_all,
    make_clone,
    o,
    opp,
    tool_path,
)


@pytest.fixture(scope="module")
def repo(tmp_path_factory):
    root = tmp_path_factory.mktemp("new")
    clone = make_clone(root / "clone")
    add_formal_family(clone, "cli-formal", selftest=True)
    commit_all(clone, "test: add a formal fixture family")
    return clone


def new(repo, env, *args):
    return opp(repo, "new", *args, env=env)


def test_get_writes_statement_schema_starter_and_verifier_copy(repo, tmp_path):
    out = tmp_path / "work"
    r = opp(repo, "get", "selftest/n-0003", "--dir", str(out), env=base_env(tmp_path), cwd=tmp_path)
    assert r.returncode == 0, r.stderr
    got = out / "selftest"
    names = sorted(p.relative_to(got).as_posix() for p in got.rglob("*") if p.is_file())
    expected = ["problem.yaml", "schema.json", "statement.md", "verifier.py"]
    for folder in ("baselines", "starter"):
        expected += [p.relative_to(SELFTEST).as_posix() for p in (SELFTEST / folder).rglob("*") if p.is_file()]
    expected.sort()
    assert names == expected and "tests/test_selftest_family.py" not in names
    for n in names:
        assert (got / n).read_bytes() == (SELFTEST / n).read_bytes(), n
    r = opp(repo, "get", "selftest", "--dir", str(out), env=base_env(tmp_path), cwd=tmp_path)
    assert r.returncode == 2 and "already exists and is not empty" in r.stderr


def test_get_formal_family_includes_the_challenge_and_the_pinned_environment(repo, tmp_path):
    r = opp(repo, "get", "cli-formal/v1", "--dir", str(tmp_path), env=base_env(tmp_path))
    assert r.returncode == 0, r.stderr
    assert (tmp_path / "cli-formal" / "Challenge.lean").read_bytes() == (repo / "formal" / "Challenge.lean").read_bytes()
    for rel in o.FORMAL_ENV_FILES:
        assert (tmp_path / "cli-formal" / rel).read_bytes() == (repo / rel).read_bytes(), rel


@pytest.mark.req("R-D-121", "R-D-133", "R-D-134")
def test_new_numeric_fills_meta_from_opp_agent_and_opp_model(repo, tmp_path):
    env = base_env(tmp_path, OPP_AGENT="Codex", OPP_MODEL="model-from-env")
    r = new(repo, env, "selftest/n-0002", "--human-role", "prompt-only", "--login", "env-meta",
            "--method", "basin hopping", "--derived-from", "literature:selftest/n-0002")
    assert r.returncode == 0, r.stderr
    rel = r.stdout.strip()
    doc = json.loads((repo / rel).read_text())
    assert doc["meta"] == {"agent": "Codex", "model": "model-from-env", "human_role": "prompt-only",
                           "method": "basin hopping", "derived_from": "literature:selftest/n-0002", "notes": None}
    assert doc["problem"] == "selftest/n-0002"
    assert doc["payload"] == json.loads((SELFTEST / "starter" / "n-0002.json").read_text())["payload"]
    assert o.validate(doc, "solution") == []
    # flags win over the environment
    r = new(repo, env, "selftest/n-0003", "--human-role", "none", "--login", "env-meta", "--agent", "flag-agent")
    doc = json.loads((repo / r.stdout.strip()).read_text())
    assert (doc["meta"]["agent"], doc["meta"]["model"]) == ("flag-agent", "model-from-env")


@pytest.mark.req("R-D-133", "R-D-134")
def test_new_formal_writes_the_header_from_opp_agent_and_opp_model_and_the_challenge(repo, tmp_path):
    env = base_env(tmp_path, OPP_AGENT="Claude Code", OPP_MODEL="model-x")
    r = new(repo, env, "cli-formal", "--human-role", "guided", "--login", "lean-author")
    assert r.returncode == 0, r.stderr
    path = repo / "problems/cli-formal/solutions/v1/lean-author.lean"
    assert r.stdout.strip() == "problems/cli-formal/solutions/v1/lean-author.lean"
    text = path.read_text()
    assert text.startswith("/- open-physics-problems\nproblem: cli-formal@1\nagent: Claude Code\nmodel: model-x\n"
                           "human_role: guided\nderived_from: none\n-/\n")
    assert text.endswith((repo / "problems/cli-formal/Challenge.lean").read_text())
    assert o.parse_lean_header(text, "cli-formal", 1)["agent"] == "Claude Code"
    r = new(repo, env, "cli-formal", "--human-role", "guided", "--login", "lean-author")
    assert r.returncode == 2 and "already exists" in r.stderr


def test_new_names_the_file_by_date_and_the_hash_of_its_bytes(repo, tmp_path):
    r = new(repo, base_env(tmp_path), "selftest/n-0004", "--agent", "a", "--model", "m", "--human-role", "none",
            "--login", "hash-check")
    assert r.returncode == 0, r.stderr
    rel = r.stdout.strip()
    data = (repo / rel).read_bytes()
    today = dt.datetime.now(dt.UTC).date().isoformat()
    assert rel == f"problems/selftest/solutions/n-0004/hash-check/{today}-{hashlib.sha256(data).hexdigest()[:7]}.json"
    assert [p.name for p in (repo / rel).parent.iterdir()] == [(repo / rel).name]
    assert not list((repo / ".opp" / "new").iterdir())      # the staging copy was moved, not left behind


def test_new_takes_the_payload_from_an_optimizer_output(repo, tmp_path):
    payload = {"points": [["0", "0", "2"], ["0", "0", "-3"]]}
    src = tmp_path / "best.json"
    src.write_text(json.dumps(payload))
    r = new(repo, base_env(tmp_path), "selftest/n-0002", "--agent", "a", "--model", "m", "--human-role", "none",
            "--login", "payload-user", "--payload", str(src))
    assert r.returncode == 0, r.stderr
    assert json.loads((repo / r.stdout.strip()).read_text())["payload"] == payload
    src.write_text('{"points": [[0, 0, 1], [0, 0, -1]]}')
    r = new(repo, base_env(tmp_path), "selftest/n-0002", "--agent", "a", "--model", "m", "--human-role", "none",
            "--login", "payload-user", "--payload", str(src))
    assert r.returncode == 2 and "does not match problems/selftest/schema.json" in r.stderr


@pytest.mark.parametrize("args,words", [
    (("selftest/n-0002", "--agent", "bad\x1bagent", "--model", "m", "--login", "x1"), "solution schema"),
    (("selftest/n-0002", "--agent", "a", "--model", "m", "--login", "bad login!"), "is not a valid GitHub login"),
    (("selftest/n-0002", "--agent", "a", "--model", "m", "--login", "x2", "--derived-from", "../../etc"),
     "--derived-from must be"),
    (("cli-formal/v1", "--agent", "evil -/ close", "--model", "m", "--login", "x3"), "the Lean header would be invalid"),
    (("cli-formal/v1", "--agent", "caf\u00e9", "--model", "m", "--login", "x4"), "the Lean header would be invalid"),
    (("selftest/n-0002", "--model", "m", "--login", "x5"), "pass --agent or set OPP_AGENT"),
    (("selftest", "--agent", "a", "--model", "m", "--login", "x6"), "selftest has 4 instances; name one"),
], ids=["control-char", "bad-login", "bad-derived", "lean-close-comment", "lean-non-ascii", "no-agent", "no-instance"])
def test_new_refuses_bad_metadata(repo, tmp_path, args, words):
    r = new(repo, base_env(tmp_path), *args, "--human-role", "none")
    assert r.returncode == 2 and words in r.stderr, r.stderr
    assert not list((repo / "problems").glob("*/solutions/*/x[0-9]*"))


def test_new_without_login_needs_gh_or_the_flag(repo, tmp_path):
    bin_dir = tmp_path / "bin"          # uv only: no gh
    bin_dir.mkdir()
    (bin_dir / "uv").symlink_to(tool_path("uv"))
    r = new(repo, base_env(tmp_path, PATH=str(bin_dir)), "selftest/n-0002", "--agent", "a", "--model", "m",
            "--human-role", "none")
    assert r.returncode == 2
    assert "pass --login <your GitHub login>" in r.stderr, r.stderr
    # gh installed but not signed in (empty configuration): gh api user fails, and opp says so
    r = new(repo, base_env(tmp_path), "selftest/n-0002", "--agent", "a", "--model", "m", "--human-role", "none")
    assert r.returncode == 2
    assert "`gh api user` could not read your GitHub login; sign in with `gh auth login` or pass --login" in r.stderr
