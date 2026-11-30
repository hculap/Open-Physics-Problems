"""`opp verify` on numeric files: the receipt, the pinned environment, and the missing-judge case."""
from __future__ import annotations

import json

import pytest
from cli_helpers import (
    SELFTEST,
    base_env,
    commit_all,
    git,
    make_clone,
    o,
    opp,
    receipt_of,
    tc,
)


@pytest.fixture(scope="module")
def repo(tmp_path_factory):
    return make_clone(tmp_path_factory.mktemp("verify") / "clone")


@pytest.mark.req("R-A-53", "R-B-207", "R-D-124")
def test_receipt_validates_says_diagnostic_and_is_written_where_it_says(repo, tmp_path):
    starter = SELFTEST / "starter" / "n-0004.json"
    r = opp(repo, "verify", "selftest/n-0004", str(starter), env=base_env(tmp_path))
    assert r.returncode == 0, r.stderr
    receipt = receipt_of(r)
    assert receipt["diagnostic"] is True and receipt["sandbox"] == "not-applicable"
    assert "not the authoritative result" in receipt["notice"] and "Only the record run in CI counts" in receipt["notice"]
    assert "diagnostic receipt written to .opp/receipts/selftest-n-0004-" in r.stderr
    assert "(not the authoritative result)" in r.stderr
    written = repo / ".opp" / "receipts" / f"selftest-n-0004-{receipt['host']['run_id']}.json"
    assert json.loads(written.read_text()) == receipt
    assert receipt["submission_sha256"] == o.file_sha256_id(starter)
    assert receipt["host"]["kind"] == "pr-check" and receipt["host"]["runner"] == "opp-judge-numeric/1"
    assert receipt["host"]["head_sha"] == git(repo, "rev-parse", "HEAD").strip()
    # a receipt is never committed with a solution: .opp/ is ignored
    assert git(repo, "status", "--porcelain", "--untracked-files=all") == ""


@pytest.mark.req("R-A-106")
def test_local_verify_runs_the_pinned_environment(repo, tmp_path):
    r = opp(repo, "verify", str(SELFTEST / "starter" / "n-0002.json"), env=base_env(tmp_path))
    receipt = receipt_of(r)
    manifest, env = o.spec_manifest(repo, "selftest/n-0002")
    assert receipt["env_id"] == o.env_id(o.numeric_env(repo, "selftest")) == manifest["env_id"]
    assert receipt["spec_id"] == o.spec_id(repo, "selftest/n-0002")
    assert env["python"] == receipt["host"]["verifier_python"] == "3.12.15"
    assert receipt["host"]["environment"] == "pinned"


def test_receipt_option_and_problem_inferred_from_the_file(repo, tmp_path):
    sol = tc.write_solution(tmp_path / "anywhere.json", "selftest/n-0003", tc.close_pair(tc.RUNG2_K))
    target = tmp_path / "receipt.json"
    r = opp(repo, "verify", str(sol), "--receipt", str(target), env=base_env(tmp_path))
    assert r.returncode == 0, r.stderr
    receipt = receipt_of(r)
    assert receipt["problem"] == "selftest/n-0003" and json.loads(target.read_text()) == receipt


def test_an_explicit_id_is_checked_against_the_file(repo, tmp_path):
    sol = tmp_path / "s.json"
    sol.write_bytes((SELFTEST / "starter" / "n-0002.json").read_bytes())
    r = opp(repo, "verify", "selftest/n-0003", str(sol), env=base_env(tmp_path))
    assert r.returncode == 1
    assert (receipt_of(r)["outcome"], receipt_of(r)["code"]) == ("rejected", "problem-mismatch")


@pytest.mark.parametrize("data,code", [
    (b"\xef\xbb\xbf{}", "encoding"),
    (b'{"problem": "selftest/n-0002", "problem": "selftest/n-0002"}', "schema"),
    (b'{"problem": "selftest/n-0002", "payload": {"points": [[NaN, 0, 1]]}}', "non-finite"),
    (b"[" * 5000, "schema"),
], ids=["bom", "duplicate-key", "nan", "deep-nesting"])
def test_hostile_files_are_judged_rejected_without_a_traceback(repo, tmp_path, data, code):
    sol = tmp_path / "hostile.json"
    sol.write_bytes(data)
    r = opp(repo, "verify", "selftest/n-0002", str(sol), env=base_env(tmp_path))
    assert r.returncode == 1, r.stderr
    receipt = receipt_of(r)
    assert (receipt["outcome"], receipt["code"]) == ("rejected", code)
    assert "Traceback" not in r.stderr + r.stdout


def test_an_oversized_file_is_rejected_by_size(repo, tmp_path):
    sol = tmp_path / "big.json"
    sol.write_bytes(b" " * 200_001)
    r = opp(repo, "verify", "selftest/n-0002", str(sol), env=base_env(tmp_path))
    assert r.returncode == 1 and receipt_of(r)["code"] == "size"


@pytest.mark.parametrize("args,words", [
    (("verify", "/nonexistent/x.json"), "no such file"),
    (("verify", "selftest/n-0002", "a.lean"), "no such file"),
], ids=["missing", "missing-with-id"])
def test_caller_errors_exit_2_without_a_receipt(repo, tmp_path, args, words):
    r = opp(repo, *args, env=base_env(tmp_path))
    assert r.returncode == 2 and words in r.stderr and r.stdout == ""


def test_a_file_whose_problem_cannot_be_told_needs_the_id(repo, tmp_path):
    sol = tmp_path / "s.json"
    sol.write_text("{}")
    r = opp(repo, "verify", str(sol), env=base_env(tmp_path))
    assert r.returncode == 2 and "pass the id: opp verify <family>/<instance> <file>" in r.stderr
    r = opp(repo, "verify", "selftest/n-0002", str(tmp_path / "x.lean"), env=base_env(tmp_path))
    assert r.returncode == 2


def test_wrong_track_extension_is_a_caller_error(repo, tmp_path):
    sol = tmp_path / "s.lean"
    sol.write_text("theorem x : True := trivial\n")
    r = opp(repo, "verify", "selftest/n-0002", str(sol), env=base_env(tmp_path))
    assert r.returncode == 2 and "its solutions are .json files" in r.stderr


def test_missing_numeric_judge_exits_2_and_fakes_nothing(tmp_path):
    clone = make_clone(tmp_path / "clone")
    (clone / "tools" / "judge_numeric.py").unlink()
    commit_all(clone, "test: remove the numeric judge")
    r = opp(clone, "verify", "problems/selftest/starter/n-0002.json", own=True, env=base_env(tmp_path))
    assert r.returncode == 2
    assert "opp verify: this judge is not installed yet: tools/judge_numeric.py (the numeric judge) is missing" \
        in r.stderr
    assert r.stdout == "" and not (clone / ".opp" / "receipts").exists()
