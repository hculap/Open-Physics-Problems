"""The PLAN 2.7 judge hand-off (`judge_lean.py targets`): fail closed on any malformed artifact.
The judged files here stop at the gate, so no comparator runs; the hosted W7 test runs one through
the comparator."""
from __future__ import annotations

import json
import os
import subprocess
import sys

import lean_helpers as h
import pytest
from lean_helpers import PROBLEM, REPO, jl, o

SOL = "problems/selftest-lean/solutions/v1/opp-test.lean"
HEAD = "2" * 40


def make_targets(root, files: dict[str, bytes], targets: list[dict] | None = None, **doc):
    (root / "files").mkdir(parents=True)
    for path, data in files.items():
        p = root / "files" / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    if targets is None:
        targets = [{"problem_id": PROBLEM, "path": p, "sha256": o.sha256_id(d), "track": "formal"}
                   for p, d in files.items()]
    body = {"head_sha": HEAD, "kind": "pr-check", "targets": targets} | doc
    (root / "targets.json").write_text(json.dumps(body))
    return root


def test_formal_targets_are_judged_and_reported(tmp_path):
    data = h.fixture_bytes("incomplete-proof")
    t = make_targets(tmp_path / "t", {SOL: data})
    assert jl.judge_targets(REPO, t, "pr-check", tmp_path / "out") == 0
    [report] = sorted((tmp_path / "out" / "reports").iterdir())
    assert report.name == "0.json"
    out = json.loads(report.read_text())
    assert o.validate(out, "judge-output") == []
    assert (out["outcome"], out["code"], out["path"], out["head_sha"], out["kind"]) == \
        ("rejected", "gate", SOL, HEAD, "pr-check")
    assert out["submission_sha256"] == o.sha256_id(data) and out["runner"] == "opp-judge-lean/1"


def test_numeric_targets_are_left_to_the_numeric_judge(tmp_path):
    numeric = {"problem_id": "selftest/n-0002", "path": "problems/selftest/solutions/n-0002/x.json",
               "sha256": "sha256:" + "0" * 64, "track": "numeric"}
    data = h.fixture_bytes("hostile")
    formal = {"problem_id": PROBLEM, "path": SOL, "sha256": o.sha256_id(data), "track": "formal"}
    t = make_targets(tmp_path / "t", {SOL: data}, [numeric, formal])
    assert jl.judge_targets(REPO, t, "pr-check", tmp_path / "out") == 0
    assert sorted(p.name for p in (tmp_path / "out" / "reports").iterdir()) == ["1.json"]


@pytest.mark.parametrize("case,message", [
    ("bad-sha", "target 0: the staged file does not match its sha256"),
    ("bad-path", "target 0: not a formal solution path"),
    ("traversal", "target 0: not a formal solution path"),
    ("problem-mismatch", "target 0: problem_id does not match the path"),
    ("extra-key", "target 0 needs exactly"),
    ("wrong-kind", "targets.json is for kind 'record', this job judges 'pr-check'"),
    ("bad-head", "head_sha must be null or 40 hex"),
    ("missing-file", "No such file or directory"),
    ("symlink", "target 0: the staged file is not a regular file in the artifact"),
])
def test_a_malformed_artifact_fails_closed_with_no_report(tmp_path, capsys, case, message):
    data = h.fixture_bytes("valid")
    good = {"problem_id": PROBLEM, "path": SOL, "sha256": o.sha256_id(data), "track": "formal"}
    files, targets, doc = {SOL: data}, [dict(good)], {}
    if case == "bad-sha":
        targets[0]["sha256"] = o.sha256_id(b"other")
    elif case == "bad-path":
        targets[0]["path"] = "problems/selftest-lean/solutions/v1/opp-test.txt"
    elif case == "traversal":
        targets[0]["path"] = "problems/selftest-lean/solutions/v1/../../../../etc/passwd.lean"
    elif case == "problem-mismatch":
        targets[0]["problem_id"] = "selftest-lean/v2"
    elif case == "extra-key":
        targets[0]["run"] = "rm -rf /"
    elif case == "wrong-kind":
        doc = {"kind": "record"}
    elif case == "bad-head":
        doc = {"head_sha": "main; curl evil"}
    elif case == "missing-file":
        files = {}
    t = make_targets(tmp_path / "t", files, targets, **doc)
    if case == "symlink":
        (t / "files" / SOL).unlink()
        (t / "files" / SOL).symlink_to(REPO / "tests" / "lean" / "valid" / "Solution.lean")
    assert jl.judge_targets(REPO, t, "pr-check", tmp_path / "out") == 2
    assert message in capsys.readouterr().err
    assert not (tmp_path / "out" / "reports").exists()


def test_the_cli_exits_2_on_a_bad_artifact_and_prints_the_reason(tmp_path):
    t = tmp_path / "t"
    t.mkdir()
    (t / "targets.json").write_text("{\"head_sha\": null, \"kind\": \"pr-check\", \"targets\": [], \"targets\": []}")
    r = subprocess.run([sys.executable, str(REPO / "tools" / "judge_lean.py"), "targets", "--dir", str(t),
                        "--kind", "pr-check", "--out", str(tmp_path / "out")], capture_output=True, text=True,
                       env={"PATH": os.environ["PATH"]}, check=False)
    assert r.returncode == 2 and "judge_lean targets:" in r.stderr and "duplicate" in r.stderr.lower()
