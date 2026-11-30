"""tools/judge_numeric.py end to end: the real verifier in a real uv subprocess."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import threading
import time
from fractions import Fraction

import judge_helpers as h
import pytest
from judge_helpers import REPO, jn, o, tc

# The PR revision a pr-check names; temporary test repositories have no git HEAD of their own.
HEAD = "0123456789abcdef0123456789abcdef01234567"


def judge(problem, path, kind="pr-check", repo=REPO, budget_s=None):
    out = h.check_output(jn.run_numeric(repo, problem, path, kind, budget_s,
                                        head_sha=HEAD if kind == "pr-check" else None))
    assert out["head_sha"] == (HEAD if kind == "pr-check" else None)
    assert out["runner"] == "opp-judge-numeric/1" == o.RUNNER_NUMERIC
    return out


# ---------------------------------------------------------------------------
# N1 and N2 through the runner
# ---------------------------------------------------------------------------

@pytest.mark.N1
@pytest.mark.req("R-A-102", "R-A-113", "R-B-198", "R-D-99")
@pytest.mark.parametrize("n", [2, 3, 4, 6])
def test_starter_example_accepted_with_the_exact_energy(n):
    path = REPO / "problems" / "selftest" / "starter" / f"n-{n:04d}.json"
    out = judge(f"selftest/n-{n:04d}", path)
    assert out["outcome"] == "accepted", out
    assert o.EXIT_CODES[out["outcome"]] == 0
    rational, terms = tc.EXACT[n][1]
    lo, hi = tc.closed_form_bracket(rational, terms)
    enc = o.Enclosure.of(out["score"])
    assert enc.lo <= lo and hi <= enc.hi
    assert out["path"] == f"problems/selftest/starter/n-{n:04d}.json"
    assert out["submission_sha256"] == "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()
    assert out["spec_id"] == o.spec_id(REPO, f"selftest/n-{n:04d}")
    assert out["budget_s"] == 60 and out["seconds"] >= 0


@pytest.mark.N2
@pytest.mark.req("R-A-114", "R-A-126", "R-B-192", "R-B-193", "R-B-194", "R-E-33", "R-E-34")
@pytest.mark.parametrize("problem,points,code,words", [
    ("selftest/n-0003", [["1", "0", "0"], ["0", "1", "0"]], "wrong-count", "wrong number of points"),
    ("selftest/n-0003", [["1", "0", "0"], ["0", "0", "0"], ["0", "1", "0"]], "zero-vector", "zero vector"),
    ("selftest/n-0003", [["1", "0", "0"], ["1", "0", "0"], ["0", "1", "0"]], "duplicate-direction", "duplicate"),
    ("selftest/n-0003", [["1", "0", "0"], ["2", "0", "0"], ["0", "1", "0"]], "duplicate-direction", "duplicate"),
], ids=["wrong-count", "zero-vector", "exact-duplicate", "positive-multiple"])
def test_invalid_objects_rejected_through_the_runner(tmp_path, problem, points, code, words):
    out = judge(problem, h.solution_file(tmp_path, problem, points))
    assert (out["outcome"], out["code"]) == ("rejected", code), out
    assert words in out["reason"].lower()
    assert o.EXIT_CODES[out["outcome"]] == 1


@pytest.mark.N3
@pytest.mark.req("R-A-115", "R-A-148", "R-E-36")
def test_f2_close_pair_inconclusive_through_the_runner(tmp_path):
    points = tc.close_pair(tc.F2_K)
    assert points[1][1] == "1." + "0" * 99 + "1"
    out = judge("selftest/n-0003", h.solution_file(tmp_path, "selftest/n-0003", points))
    assert (out["outcome"], out["code"]) == ("inconclusive", "precision")
    assert out["summary"]["precision_steps"] == 3 and out["score"] is None
    assert o.EXIT_CODES[out["outcome"]] == 3


@pytest.mark.N3
@pytest.mark.req("R-A-147", "R-E-35")
@pytest.mark.parametrize("k,steps", [(tc.RUNG2_K, 2), (tc.RUNG3_K, 3)], ids=["f2b-1e-50", "1e-70"])
def test_close_pair_accepted_at_a_higher_rung_through_the_runner(tmp_path, k, steps):
    out = judge("selftest/n-0003", h.solution_file(tmp_path, "selftest/n-0003", tc.close_pair(k)))
    assert out["outcome"] == "accepted" and out["summary"]["precision_steps"] == steps


# ---------------------------------------------------------------------------
# N4: hostile input is safe
# ---------------------------------------------------------------------------

def envelope(payload_json: str, problem: str = "selftest/n-0002") -> bytes:
    meta = ('"meta": {"agent": "a", "model": "m", "human_role": "none", "method": "x", "derived_from": null, '
            '"notes": null}')
    return f'{{"problem": "{problem}", "payload": {payload_json}, "claimed_score": null, {meta}}}'.encode()


GOOD_PAYLOAD = '{"points": [["0", "0", "1"], ["0", "0", "-1"]]}'
HOSTILE = {
    "oversized": (b"{" + b" " * 200_001 + b"}", "size", "limit"),
    "oversized-valid-json": (envelope(GOOD_PAYLOAD).replace(b'"notes": null', b'"notes": "' + b"x" * 210_000 + b'"'),
                             "size", "limit"),
    "10000-digit-literal": (envelope('{"points": [[1' + "0" * 10_000 + ', "0", "1"], ["0", "0", "-1"]]}'),
                            "number-format", "too long"),
    "10000-digit-string": (envelope('{"points": [["1' + "0" * 10_000 + '", "0", "1"], ["0", "0", "-1"]]}'),
                           "schema", "schema"),
    "NaN": (envelope('{"points": [[NaN, "0", "1"], ["0", "0", "-1"]]}'), "non-finite", "nan"),
    "Infinity": (envelope('{"points": [[Infinity, "0", "1"], ["0", "0", "-1"]]}'), "non-finite", "infinity"),
    "-Infinity": (envelope('{"points": [[-Infinity, "0", "1"], ["0", "0", "-1"]]}'), "non-finite", "infinity"),
    "deep-nesting": (envelope('{"points": ' + "[" * 40 + "]" * 40 + "}"), "schema", "nesting"),
    "duplicate-keys": (envelope(GOOD_PAYLOAD).replace(b'"model": "m"', b'"model": "m", "model": "n"'),
                       "schema", "duplicate key"),
    "invalid-utf8": (envelope(GOOD_PAYLOAD).replace(b'"x"', b'"\xff\xfe"'), "encoding", "utf-8"),
    "bom": (b"\xef\xbb\xbf" + envelope(GOOD_PAYLOAD), "encoding", "byte order mark"),
    "bare-integers": (envelope('{"points": [[0, 0, 1], [0, 0, -1]]}'), "schema", "schema"),
    "bare-floats": (envelope('{"points": [[0.0, 0.0, 1.0], ["0", "0", "-1"]]}'), "schema", "schema"),
    "trailing-newline": (envelope('{"points": [["0", "0", "1\\n"], ["0", "0", "-1"]]}'), "schema", "schema"),
    "not-json": (b"points: [[0, 0, 1]]", "schema", "not valid json"),
    "empty-file": (b"", "schema", "not valid json"),
    "top-level-array": (b"[1, 2, 3]", "schema", "solution schema"),
    "extra-payload-key": (envelope('{"points": [["0", "0", "1"], ["0", "0", "-1"]], "x": "1"}'), "schema", "schema"),
    "extra-envelope-key": (envelope(GOOD_PAYLOAD).replace(b'"claimed_score"', b'"evil": 1, "claimed_score"'),
                           "schema", "solution schema"),
    "problem-mismatch": (envelope(GOOD_PAYLOAD, problem="selftest/n-0003"), "problem-mismatch", "selftest/n-0003"),
    "control-character": (envelope(GOOD_PAYLOAD).replace(b'"x"', b'"\\u0007"'), "encoding", "control"),
    "bidi-override": (envelope(GOOD_PAYLOAD).replace(b'"x"', b'"abc\\u202edef"'), "encoding", "bidirectional"),
    "lone-surrogate": (envelope(GOOD_PAYLOAD).replace(b'"x"', b'"\\ud800"'), "encoding", "surrogate"),
    "raw-control-byte": (envelope(GOOD_PAYLOAD).replace(b'"x"', b'"\x07"'), "schema", "not valid json"),
}


@pytest.mark.N4
@pytest.mark.req("R-A-132", "R-A-133", "R-A-134", "R-A-135", "R-B-147", "R-E-100", "R-E-138")
@pytest.mark.parametrize("name", sorted(HOSTILE))
def test_hostile_input_rejected_quickly_without_traceback(tmp_path, name):
    data, code, words = HOSTILE[name]
    path = h.raw_file(tmp_path, data)
    started = time.monotonic()
    out = judge("selftest/n-0002", path)
    elapsed = time.monotonic() - started
    assert (out["outcome"], out["code"]) == ("rejected", code), out
    assert words in out["reason"].lower(), out["reason"]
    assert elapsed < 2.0, elapsed
    assert out["submission_sha256"] == "sha256:" + hashlib.sha256(data).hexdigest()
    assert out["score"] is None and len(out["reason"]) <= 200


@pytest.mark.N4
def test_hostile_values_are_not_echoed_in_schema_reasons(tmp_path):
    evil = "<script>alert(1)</script>"
    path = h.raw_file(tmp_path, envelope(f'{{"points": [["{evil}", "0", "1"], ["0", "0", "-1"]]}}'))
    out = judge("selftest/n-0002", path)
    assert out["code"] == "schema" and evil not in out["reason"]


@pytest.mark.N4
def test_a_directory_or_missing_file_is_a_caller_error_not_a_crash(tmp_path):
    with pytest.raises(o.ContractError):
        jn.run_numeric(REPO, "selftest/n-0002", tmp_path, "pr-check")
    with pytest.raises(o.ContractError):
        jn.run_numeric(REPO, "selftest/n-0002", tmp_path / "missing.json", "pr-check")
    with pytest.raises(o.ContractError):
        jn.run_numeric(REPO, "selftest/n-9999", REPO / "problems/selftest/starter/n-0002.json", "pr-check")
    with pytest.raises(ValueError):
        jn.run_numeric(REPO, "selftest/n-0002", REPO / "problems/selftest/starter/n-0002.json", "deploy")


# ---------------------------------------------------------------------------
# Budget: the wall-clock limit ends inconclusive, and nothing outlives it
# ---------------------------------------------------------------------------

@pytest.mark.req("R-A-136", "R-B-29")
def test_budget_ends_inconclusive_and_kills_the_verifier(tmp_path, monkeypatch):
    repo = h.make_family_repo(tmp_path / "repo", {"n-2000": 2000})
    sol = h.solution_file(tmp_path, "selftest/n-2000", tc.lcg_points(2000))
    assert sol.stat().st_size < 200_000
    # Stage under this test's own temp root, so judge runs elsewhere on the host never match.
    stage_root = tmp_path / "stage"
    stage_root.mkdir()
    import tempfile
    monkeypatch.setattr(tempfile, "tempdir", str(stage_root))
    verifier = os.path.join(str(stage_root), jn.STAGE_PREFIX)   # the runner's copy lives in <stage_root>/opp-judge-*
    assert h.live_processes_mentioning(verifier) == []
    result: dict = {}
    seen: list[int] = []
    worker = threading.Thread(target=lambda: result.update(judge("selftest/n-2000", sol, repo=repo, budget_s=1)))
    started = time.monotonic()
    worker.start()
    while worker.is_alive() and not seen:
        seen = h.live_processes_mentioning(verifier)
        time.sleep(0.02)
    worker.join()
    elapsed = time.monotonic() - started
    out = result
    assert seen, "the verifier process was never observed, so the orphan check below would be vacuous"
    assert (out["outcome"], out["code"]) == ("inconclusive", "budget"), out
    assert out["budget_s"] == 1 and o.EXIT_CODES[out["outcome"]] == 3
    assert elapsed < 1 + 5, elapsed
    assert h.wait_until_gone(verifier) == [], "a verifier process outlived the budget"


@pytest.mark.req("R-A-136", "R-B-29")
def test_time_limit_from_problem_yaml_applies_without_budget(tmp_path):
    repo = h.make_family_repo(tmp_path / "repo", {"n-2000": 2000}, time_limit_s=1)
    out = judge("selftest/n-2000", h.solution_file(tmp_path, "selftest/n-2000", tc.lcg_points(2000)), repo=repo)
    assert (out["outcome"], out["code"], out["budget_s"]) == ("inconclusive", "budget", 1)
    schema_errs = o.validate({**o.load_yaml(repo / "problems/selftest/problem.yaml"),
                              "verifier": {"entry": "verifier.py", "time_limit_s": 301, "max_solution_bytes": 1,
                                           "python": "3.12.15"}}, "problem")
    assert any("time_limit_s" in e for e in schema_errs), "time_limit_s above 300 must fail the problem schema"


# ---------------------------------------------------------------------------
# No GitHub-specific logic; inputs; identities
# ---------------------------------------------------------------------------

def _stable(out: dict) -> dict:
    return {k: v for k, v in out.items() if k != "seconds"}


@pytest.mark.req("R-A-111", "R-B-22", "R-E-191")
def test_same_result_with_and_without_github_variables(monkeypatch):
    path = REPO / "problems" / "selftest" / "starter" / "n-0004.json"
    for k in [k for k in os.environ if k.startswith("GITHUB_")]:
        monkeypatch.delenv(k)
    plain = judge("selftest/n-0004", path)
    for k, v in {"GITHUB_ACTIONS": "true", "GITHUB_TOKEN": "ghs_not_a_real_token", "GITHUB_RUN_ID": "1",
                 "GITHUB_API_URL": "https://api.github.invalid", "GITHUB_SHA": "f" * 40}.items():
        monkeypatch.setenv(k, v)
    in_ci = judge("selftest/n-0004", path)
    assert _stable(plain) == _stable(in_ci)
    assert not any(k.startswith("GITHUB_") for k in jn._child_env())
    src = (REPO / "tools" / "judge_numeric.py").read_text(encoding="utf-8")
    assert "GITHUB" not in src and "api.github" not in src and "urllib" not in src and "requests" not in src


def test_child_environment_is_stripped(monkeypatch):
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "x")
    monkeypatch.setenv("VIRTUAL_ENV", "/nowhere")
    monkeypatch.setenv("UV_CACHE_DIR", os.environ.get("UV_CACHE_DIR", os.path.expanduser("~/.cache/uv")))
    for k, v in RESOLUTION_OVERRIDES.items():
        monkeypatch.setenv(k, v)
    env = jn._child_env()
    assert set(env) <= {"PATH", "HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME", "UV_NO_CONFIG", *jn.UV_KEEP}
    assert "AWS_SECRET_ACCESS_KEY" not in env and "VIRTUAL_ENV" not in env and "UV_CACHE_DIR" in env
    assert not set(RESOLUTION_OVERRIDES) & set(env) and env["UV_NO_CONFIG"] == "1"


# Settings a caller's environment could use to change what the verifier's pins resolve to.
RESOLUTION_OVERRIDES = {
    "UV_EXCLUDE_NEWER": "2024-01-01T00:00:00Z",
    "UV_INDEX_URL": "http://127.0.0.1:9/simple",
    "UV_DEFAULT_INDEX": "http://127.0.0.1:9/simple",
    "UV_EXTRA_INDEX_URL": "http://127.0.0.1:9/simple",
    "UV_PRERELEASE": "allow",
    "UV_RESOLUTION": "lowest",
}


def test_caller_environment_and_uv_config_cannot_change_the_frozen_resolution(tmp_path, monkeypatch):
    """RULES 2.2: exclude-newer in the verifier freezes resolution, and env_id records it. A
    UV_EXCLUDE_NEWER (or index) override and a user uv.toml that sets an earlier date are both
    ignored: without that, python-flint 0.7.1 (published 2025-03-17) would not resolve."""
    plain = judge("selftest/n-0002", STARTER_2)
    cache = subprocess.run(["uv", "cache", "dir"], capture_output=True, text=True, timeout=60, check=True).stdout
    pythons = subprocess.run(["uv", "python", "dir"], capture_output=True, text=True, timeout=60, check=True).stdout
    home = tmp_path / "home"
    (home / ".config" / "uv").mkdir(parents=True)
    (home / ".config" / "uv" / "uv.toml").write_text('exclude-newer = "2024-01-01T00:00:00Z"\n'
                                                       'index-url = "http://127.0.0.1:9/simple"\n')
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.setenv("UV_CACHE_DIR", cache.strip())
    monkeypatch.setenv("UV_PYTHON_INSTALL_DIR", pythons.strip())
    for k, v in RESOLUTION_OVERRIDES.items():
        monkeypatch.setenv(k, v)
    out = judge("selftest/n-0002", STARTER_2)
    assert out["outcome"] == "accepted", out
    assert _stable(out) == _stable(plain)


@pytest.mark.req("R-B-52", "R-A-28")
def test_judge_reads_only_problem_yaml_schema_and_verifier(tmp_path):
    """A repository holding nothing but the three judge inputs gives the same judgment."""
    repo = tmp_path / "bare"
    fam = repo / "problems" / "selftest"
    fam.mkdir(parents=True)
    for name in ("problem.yaml", "schema.json"):
        (fam / name).write_bytes((h.SELFTEST / name).read_bytes())
    (fam / "verifier.py").symlink_to(h.SELFTEST / "verifier.py")
    sol = tmp_path / "s.json"
    sol.write_bytes((h.SELFTEST / "starter" / "n-0006.json").read_bytes())
    full = judge("selftest/n-0006", sol)
    bare = judge("selftest/n-0006", sol, repo=repo)
    assert bare["main_sha"] == "0" * 40
    for k in ("outcome", "score", "summary", "spec_id", "env_id", "submission_sha256"):
        assert bare[k] == full[k], k


@pytest.mark.req("R-B-106")
def test_env_id_hashes_the_exact_python_and_pins():
    out = judge("selftest/n-0002", REPO / "problems" / "selftest" / "starter" / "n-0002.json")
    pre = {"contract": "opp-env/1", "dependencies": ["python-flint==0.7.1"], "exclude_newer": "2026-11-01T00:00:00Z",
           "python": "3.12.15", "track": "numeric"}
    expected = "sha256:" + hashlib.sha256(json.dumps(pre, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    assert out["env_id"] == expected
    cmd = jn.verifier_command("uv", "3.12.15", h.SELFTEST / "verifier.py")
    assert cmd == ["uv", "run", "--offline", "--no-project", "--python", "3.12.15", "--script",
                   str(h.SELFTEST / "verifier.py")]


@pytest.mark.req("R-B-106")
def test_the_verifier_really_runs_on_the_pinned_python_and_pins(tmp_path):
    """A probe verifier with the real header reports the interpreter and python-flint it got."""
    text = (h.SELFTEST / "verifier.py").read_text(encoding="utf-8")
    header = text.split("# ///\n", 2)
    probe = (header[0] + "# ///\n" + header[1].split('"""', 1)[0] +
             "import importlib.metadata, json, sys\n"
             "print(json.dumps({'outcome': 'inconclusive', 'code': 'precision', 'reason': sys.version.split()[0] + ' '"
             " + importlib.metadata.version('python-flint')}))\n")
    repo = h.make_family_repo(tmp_path / "repo", {"n-0002": 2}, verifier_text=probe)
    out = judge("selftest/n-0002", h.SELFTEST / "starter" / "n-0002.json", repo=repo)
    assert (out["outcome"], out["code"], out["reason"]) == ("inconclusive", "precision", "3.12.15 0.7.1"), out


@pytest.mark.req("R-B-107")
def test_env_id_and_spec_id_change_with_python_or_a_pin(tmp_path):
    base = h.make_family_repo(tmp_path / "a", {"n-0003": 3})
    other_python = h.make_family_repo(tmp_path / "b", {"n-0003": 3}, python="3.12.14")
    text = (h.SELFTEST / "verifier.py").read_text(encoding="utf-8")
    other_pin = h.make_family_repo(tmp_path / "c", {"n-0003": 3},
                                   verifier_text=text.replace("python-flint==0.7.1", "python-flint==0.7.0"))
    ids = {}
    for name, repo in (("base", base), ("python", other_python), ("pin", other_pin)):
        _, env = o.spec_manifest(repo, "selftest/n-0003")
        ids[name] = (o.env_id(env), o.spec_id(repo, "selftest/n-0003"))
    assert len({v[0] for v in ids.values()}) == 3 and len({v[1] for v in ids.values()}) == 3
    unpinned = h.make_family_repo(tmp_path / "d", {"n-0003": 3},
                                  verifier_text=text.replace("python-flint==0.7.1", "python-flint>=0.7"))
    with pytest.raises(o.ContractError, match="not pinned"):
        o.spec_manifest(unpinned, "selftest/n-0003")


# ---------------------------------------------------------------------------
# Verifier misbehaviour is `error`, never a crash of the runner
# ---------------------------------------------------------------------------

BROKEN = {
    "exits-1": ("import sys\nsys.exit(1)\n", "exited with status 1"),
    "raises": ("raise ZeroDivisionError('boom')\n", "ZeroDivisionError"),
    "extra-output": ("print('{}')\nprint('{}')\n", "exactly one JSON object"),
    "not-json": ("print('accepted')\n", "exactly one JSON object"),
    "wrong-fields": ("print('{\"outcome\": \"accepted\", \"extra\": 1}')\n", "wrong fields"),
    "accept-without-score": ("print('{\"outcome\": \"accepted\"}')\n", "score"),
    "bad-score": ("print('{\"outcome\": \"accepted\", \"score\": {\"lo\": \"2\", \"hi\": \"1\"}}')\n", "score"),
    "reject-without-reason": ("print('{\"outcome\": \"rejected\"}')\n", "code and a reason"),
    "float-summary": ("print('{\"outcome\": \"inconclusive\", \"summary\": {\"x\": 0.5}}')\n", "summary"),
}
HEADER = ('# /// script\n# requires-python = ">=3.12"\n# dependencies = []\n# [tool.uv]\n'
          '# exclude-newer = "2026-11-01T00:00:00Z"\n# ///\n')


@pytest.mark.req("R-A-117")
@pytest.mark.parametrize("name", sorted(BROKEN))
def test_broken_verifier_output_is_error(tmp_path, name):
    body, words = BROKEN[name]
    repo = h.make_family_repo(tmp_path / "repo", {"n-0002": 2}, verifier_text=HEADER + body)
    sol = tmp_path / "s.json"
    sol.write_bytes((h.SELFTEST / "starter" / "n-0002.json").read_bytes())
    out = judge("selftest/n-0002", sol, repo=repo)
    assert out["outcome"] == "error" and o.EXIT_CODES["error"] == 2, out
    assert words in out["reason"], out["reason"]
    assert out["score"] is None


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def test_cli_prints_judge_output_and_exit_code_follows_outcome(tmp_path):
    out_file = tmp_path / "out.json"
    starter = REPO / "problems" / "selftest" / "starter" / "n-0003.json"
    r = subprocess.run(["uv", "run", str(REPO / "tools" / "judge_numeric.py"), "selftest/n-0003", str(starter),
                        "--kind", "record", "--out", str(out_file)], capture_output=True, text=True, timeout=300,
                       check=False)
    assert r.returncode == 0, r.stderr[-2000:]
    printed = json.loads(r.stdout)
    assert printed == json.loads(out_file.read_text()) and printed["kind"] == "record"
    h.check_output(printed)
    dup = h.solution_file(tmp_path, "selftest/n-0003", [["1", "0", "0"], ["2", "0", "0"], ["0", "1", "0"]])
    r = subprocess.run(["uv", "run", str(REPO / "tools" / "judge_numeric.py"), "selftest/n-0003", str(dup)],
                       capture_output=True, text=True, timeout=300, check=False)
    assert r.returncode == 1 and json.loads(r.stdout)["code"] == "duplicate-direction"
    r = subprocess.run(["uv", "run", str(REPO / "tools" / "judge_numeric.py"), "selftest/nope", str(dup)],
                       capture_output=True, text=True, timeout=300, check=False)
    assert r.returncode == 2 and "unknown instance" in r.stderr and "Traceback" not in r.stderr


def test_score_enclosure_parses_as_contract_decimals_for_extreme_scales(tmp_path):
    """A pair about 5e-71 apart gives an energy near 2e70: still a contract decimal of <= 120 chars."""
    out = judge("selftest/n-0003", h.solution_file(tmp_path, "selftest/n-0003", tc.close_pair(tc.RUNG3_K)))
    enc = o.Enclosure.of(out["score"])
    assert all(len(out["score"][k]) <= 120 for k in ("lo", "hi"))
    assert enc.lo <= 2 * Fraction(10) ** 70 <= enc.hi * 2


# ---------------------------------------------------------------------------
# Revision binding (review P2-19)
# ---------------------------------------------------------------------------

def _git_head(repo) -> str:
    return subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True,
                          timeout=30, check=True).stdout.strip()


STARTER_2 = REPO / "problems" / "selftest" / "starter" / "n-0002.json"


def test_pr_check_names_the_given_head_sha_or_the_checkout_head():
    given = h.check_output(jn.run_numeric(REPO, "selftest/n-0002", STARTER_2, "pr-check", head_sha=HEAD))
    assert given["head_sha"] == HEAD
    default = h.check_output(jn.run_numeric(REPO, "selftest/n-0002", STARTER_2, "pr-check"))
    assert default["head_sha"] == _git_head(REPO)
    for kind in ("record", "reverify", "audit"):
        assert h.check_output(jn.run_numeric(REPO, "selftest/n-0002", STARTER_2, kind))["head_sha"] is None


def test_pr_check_without_a_head_sha_or_a_git_checkout_is_a_caller_error(tmp_path):
    repo = h.make_family_repo(tmp_path / "repo", {"n-0002": 2})
    with pytest.raises(ValueError, match="pr-check needs head_sha"):
        jn.run_numeric(repo, "selftest/n-0002", STARTER_2, "pr-check")
    assert jn.run_numeric(repo, "selftest/n-0002", STARTER_2, "record")["head_sha"] is None


@pytest.mark.parametrize("bad", ["0" * 39, "0" * 41, "A" * 40, "g" * 40, "0" * 40 + "\n", 1234])
def test_malformed_head_sha_is_a_caller_error(bad):
    with pytest.raises(ValueError, match="head_sha must be 40 lowercase hexadecimal characters"):
        jn.run_numeric(REPO, "selftest/n-0002", STARTER_2, "pr-check", head_sha=bad)


def test_cli_passes_head_sha(tmp_path):
    r = subprocess.run(["uv", "run", str(REPO / "tools" / "judge_numeric.py"), "selftest/n-0002", str(STARTER_2),
                        "--head-sha", HEAD], capture_output=True, text=True, timeout=300, check=False)
    assert r.returncode == 0, r.stderr[-2000:]
    assert json.loads(r.stdout)["head_sha"] == HEAD


# ---------------------------------------------------------------------------
# Verifier isolation and environment preparation (review P2-03, P2-15)
# ---------------------------------------------------------------------------

def test_verifier_runs_alone_so_a_sibling_module_cannot_be_imported(tmp_path):
    """RULES 2.3: the verifier is copied alone into an empty directory. A module next to it in
    the family folder is not importable, so the run fails with ModuleNotFoundError."""
    body = "import family_helper\nfamily_helper.run()\n"
    repo = h.make_family_repo(tmp_path / "repo", {"n-0002": 2}, verifier_text=HEADER + body)
    (repo / "problems" / "selftest" / "family_helper.py").write_text(
        "import json\ndef run():\n    print(json.dumps({'outcome': 'inconclusive', 'code': 'sibling', "
        "'reason': 'imported'}))\n", encoding="utf-8")
    out = judge("selftest/n-0002", STARTER_2, repo=repo)
    assert (out["outcome"], out["code"]) == ("error", "verifier"), out
    assert "ModuleNotFoundError" in out["reason"], out["reason"]


def test_the_verifier_sees_an_empty_directory_holding_only_itself(tmp_path):
    body = ("import json, os, sys\n"
            "here = os.path.dirname(os.path.abspath(sys.argv[0]))\n"
            "print(json.dumps({'outcome': 'inconclusive', 'code': 'precision', 'reason': "
            "' '.join(sorted(os.listdir(here))) + ' | ' + ' '.join(sorted(os.listdir('.')))}))\n")
    repo = h.make_family_repo(tmp_path / "repo", {"n-0002": 2}, verifier_text=HEADER + body)
    (repo / "problems" / "selftest" / "family_helper.py").write_text("x = 1\n", encoding="utf-8")
    out = judge("selftest/n-0002", STARTER_2, repo=repo)
    assert (out["outcome"], out["code"], out["reason"]) == ("inconclusive", "precision", "verifier.py | verifier.py")


def _script_envs() -> set[str]:
    cache = subprocess.run(["uv", "cache", "dir"], env=jn._child_env(), capture_output=True, text=True,
                           timeout=60, check=True).stdout.strip()
    root = os.path.join(cache, "environments-v2")
    return {d for d in os.listdir(root) if d.startswith("verifier-")} if os.path.isdir(root) else set()


def test_each_run_removes_the_script_environment_it_created(tmp_path, monkeypatch):
    # A private uv cache, so judge runs elsewhere on the host cannot add or remove environments here.
    monkeypatch.setenv("UV_CACHE_DIR", str(tmp_path / "uv-cache"))
    before = _script_envs()
    for _ in range(3):
        assert judge("selftest/n-0002", STARTER_2)["outcome"] == "accepted"
    assert _script_envs() <= before, "a judge run left its uv script environment behind"
    cache = tmp_path / "uv-cache"
    assert cache.is_dir() and any(cache.iterdir()), "the judge did not use the private uv cache, so this check was vacuous"


def _uv_wrapper(tmp_path, sync_prefix: str):
    """A `uv` on PATH that runs `sync_prefix` before `uv sync`, then the real uv for everything."""
    real = jn.shutil.which("uv")
    wrapper_dir = tmp_path / "wrapper-bin"
    wrapper_dir.mkdir()
    wrapper = wrapper_dir / "uv"
    wrapper.write_text(f'#!/bin/sh\nif [ "$1" = sync ]; then {sync_prefix}; fi\nexec "{real}" "$@"\n')
    wrapper.chmod(0o755)
    return f"{wrapper_dir}{os.pathsep}{os.environ['PATH']}"


@pytest.mark.req("R-A-136")
def test_preparing_the_environment_is_not_charged_to_the_budget(tmp_path, monkeypatch):
    """A slow package index (here: a uv sync that takes 4 s) must not turn into `inconclusive`
    under a 2 s budget: the clock starts only after the environment is resolved."""
    monkeypatch.setenv("PATH", _uv_wrapper(tmp_path, "sleep 4"))
    out = judge("selftest/n-0002", STARTER_2, budget_s=2)
    assert out["outcome"] == "accepted", out
    assert out["seconds"] >= 4 and out["budget_s"] == 2


def test_exclude_newer_really_freezes_resolution(tmp_path, monkeypatch):
    """With exclude-newer before python-flint 0.7.1 was published (2025-03-17) uv cannot resolve
    the pin: the judge reports error/environment, and the date is part of env_id."""
    text = (h.SELFTEST / "verifier.py").read_text(encoding="utf-8")
    old = text.replace('exclude-newer = "2026-11-01T00:00:00Z"', 'exclude-newer = "2024-01-01T00:00:00Z"')
    assert old != text
    repo = h.make_family_repo(tmp_path / "repo", {"n-0002": 2}, verifier_text=old)
    monkeypatch.setenv("UV_CACHE_DIR", str(tmp_path / "uv-cache"))   # private: other judge runs on the host never interfere
    before = _script_envs()
    out = judge("selftest/n-0002", STARTER_2, repo=repo)
    assert (out["outcome"], out["code"]) == ("error", "environment"), out
    assert "could not prepare the verifier environment" in out["reason"]
    assert _script_envs() <= before, "a failed sync left its uv script environment behind"
    assert out["env_id"] != judge("selftest/n-0002", STARTER_2)["env_id"]


def test_a_code_rules_1_5_does_not_list_becomes_a_verifier_error():
    import judge_numeric as jn
    with pytest.raises(jn._Finished) as exc:
        jn._check_verifier_result({"outcome": "rejected", "code": "made-up", "reason": "x"})
    assert (exc.value.outcome, exc.value.code) == ("error", "verifier")
    with pytest.raises(jn._Finished):
        jn._check_verifier_result({"outcome": "inconclusive", "code": "schema", "reason": "x"})
    assert jn._check_verifier_result({"outcome": "error", "code": "params", "reason": "x"})["code"] == "params"



def test_reference_kind_names_the_source_and_no_head(tmp_path):
    src = "https://example.org/ccd/2.xyz"
    out = jn.run_numeric(REPO, "selftest/n-0002", STARTER_2, "reference", source=src)
    assert out["outcome"] == "accepted" and out["path"] == src and out["head_sha"] is None
    assert not o.validate(out, "judge-output")
    for bad in ({}, {"source": "http://x"}, {"source": src, "head_sha": "0" * 40}):
        with pytest.raises(ValueError):
            jn.run_numeric(REPO, "selftest/n-0002", STARTER_2, "reference", **bad)
    with pytest.raises(ValueError):
        jn.run_numeric(REPO, "selftest/n-0002", STARTER_2, "audit", source=src)
