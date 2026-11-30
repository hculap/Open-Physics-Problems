"""RT-01 (goals 2 and 3): a later exact copy on main blocks the original's PR for good.

RULES 2.1: two files with the same bytes are two results, "the later one by priority is a copy", and
"a later copy never blocks the original". PRD Priority and attribution: content from someone else's
open PR is off limits until it is merged, and "the priority rule settles disputes".

The gate's base-commit clause rejects any new file whose bytes equal a file already under the
instance on main, whatever that file's priority. Sequence on GitHub:
  1. alice opens PR A with her file; check-pr runs at T1 (first_seen T1). She closes it to fix
     something, or a maintainer closes it.
  2. bob copies the bytes to his own path and opens PR B. The open-PR clause only reads open PRs, so
     his gate passes; B merges with first_seen T2 > T1, and bob holds the record for alice's bytes.
  3. alice reopens A (or opens a new PR on the same commit). Her gate fails with `duplicate-content`
     although her first_seen T1 is earlier, so replay never sees her result and the priority rule
     never runs. The fixture below is step 3.

The records branch holds bob's record (first_seen T2) so a fix can read the base copy's priority
from it; a fix that reads it from the API instead declares those routes here.
"""
from __future__ import annotations

import json

import pytest
from ci_helpers import Repo, check_run, ci, gate_api, make_pr, o, pr_env, serve_records, solution_doc, solution_path

PID = "selftest/n-0002"
ALICE_RUN = "2026-11-19T09:00:00Z"        # T1: alice's earliest check-pr run on a commit with her file
BOB_FIRST_SEEN = "2026-11-22T10:00:00Z"   # T2: bob's merged copy


def _bob_record(tmp_path, bob_path: str, data: bytes) -> tuple[str, bytes]:
    probe = Repo(tmp_path / "probe")      # seeded like make_pr's origin, so the spec is the same
    spec = o.spec_id(probe.root, PID)
    env = o.spec_manifest(probe.root, PID)[0]["env_id"]
    run = "gh-6100-1"
    doc = {"contract": "opp-record/1", "problem": PID,
           "submission": {"sha256": o.sha256_id(data), "path": bob_path, "author": "bob", "pr": 3,
                          "head_sha": "b" * 40, "first_seen": BOB_FIRST_SEEN, "first_seen_basis": "check-run",
                          "meta": None},
           "spec": {"spec_id": spec, "env_id": env, "main_sha": "0" * 40},
           "run": {"run_id": run, "kind": "record", "url": "https://github.com/acme/opp/actions/runs/6100/attempts/1",
                   "seconds": 1, "budget_s": None},
           "result": {"outcome": "accepted", "code": None, "reason": None, "summary": None,
                      "score": {"lo": "0.5", "hi": "0.5"}},
           "review": None, "reference": None}
    assert o.validate(doc, "record") == [], o.validate(doc, "record")
    return o.record_path(PID, o.sha256_id(data), spec, run, bob_path), json.dumps(doc, indent=2).encode()


def _alice_gate(tmp_path, with_bob_copy: bool):
    data = solution_doc(note="alice-original")
    alice_path = solution_path(data, "alice", date="2026-11-19")
    bob_path = solution_path(data, "bob", date="2026-11-22")
    rec_path, rec_bytes = _bob_record(tmp_path, bob_path, data)

    def prepare(origin):
        if with_bob_copy:
            origin.write(bob_path, data)          # bob's copy, merged first
        else:
            origin.write("README.md", "control\n")
    pr = make_pr(tmp_path, {alice_path: data}, prepare=prepare,
                 records={rec_path: rec_bytes} if with_bob_copy else {"README.md": b"control\n"})
    runs = {pr.head_sha: [check_run(4100, pr.head_sha, ALICE_RUN)]}
    blob = ci.git_blob_sha(data)
    api = gate_api(pr, author="alice", runs=runs, contents={(pr.head_sha, alice_path): blob},
                   files={pr.number: []}, blobs={blob: data})
    # the gate reads the base copy's priority from the records branch through the API (RULES 2.1)
    serve_records(api, {rec_path: rec_bytes} if with_bob_copy else {})
    res, _ = ci.run_gate(pr.base, pr.head, ci.load_event(pr_env(tmp_path, pr)), api)
    return res


def test_control_the_fixture_passes_the_gate_without_the_copy(tmp_path):
    res = _alice_gate(tmp_path, with_bob_copy=False)
    assert res.ok, res.message


def test_a_later_copy_on_main_never_blocks_the_original(tmp_path):
    res = _alice_gate(tmp_path, with_bob_copy=True)
    # alice was first (T1 < T2): her file is the original and must reach the judge and replay
    assert res.ok, res.message
