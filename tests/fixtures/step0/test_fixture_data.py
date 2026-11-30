"""Checks on the frozen Step 0 fixture data (review P2-12; README.md in this folder).

These run before the index builder exists. They show that the data is what the
contracts say it must be: every hash is real and recomputed with tools/oppcore.py,
every commit id names a real commit of the repositories repos.py replays, and the
data encodes the F4, F5, F6 and F8 situations under the reference implementation.
"""
from __future__ import annotations

import dataclasses
import datetime as dt
import io
import json
import re
import subprocess
import sys
import tarfile
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
for _p in (REPO / "tools", HERE):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import oppcore as o  # noqa: E402
import repos as R  # noqa: E402

MAIN, MAIN_V2, OPEN_PR, RECORDS, PENDING = (HERE / n for n in ("main", "main-v2", "open-pr", "records",
                                                               "pending.json"))
TREES = {"v1": MAIN, "v2": MAIN_V2}
FAM = f"problems/{R.FAMILY}"
N2, N4 = f"{R.FAMILY}/n-0002", f"{R.FAMILY}/n-0004"
SHA40 = re.compile(r"(?<![0-9a-f])[0-9a-f]{40}(?![0-9a-f])")
RUN = {r.run_id: r for r in R.RUNS}


@lru_cache(maxsize=None)
def _docs(prefix: str) -> dict[str, dict]:
    return {p: json.loads(b) for p, b in R.tree_files(RECORDS).items() if p.startswith(prefix)}


def _records(sub: str | None = None) -> list[dict]:
    recs = [r for r in _docs("records/").values() if sub is None or r["submission"]["sha256"] == sub]
    return sorted(recs, key=lambda r: o.run_order(r["run"]["run_id"]))


def _spec(version: str, pid: str) -> str:
    return o.spec_id(TREES[version], pid)


def _reconcile(sub: str, spec: str) -> dict:
    """oppcore.reconcile over one result's record files (one path per submission here)."""
    recs = _records(sub)
    assert len({r["submission"]["path"] for r in recs}) == 1
    return o.reconcile(recs, spec)


def _reference(pid: str, spec: str) -> tuple:
    """reference_state with the instance's `reference` records (records/<f>/<i>/reference/)."""
    refs = [r for p, r in _docs("records/").items() if p.startswith(f"records/{pid}/reference/")]
    return o.reference_state(o.load_baseline(MAIN, pid), spec, refs)


def _in_effect(pid: str, spec: str) -> list[o.Result]:
    """In-effect results of an instance under `spec`, as the index would hand them to replay."""
    out = []
    for sub in sorted({r["submission"]["sha256"] for r in _records() if r["problem"] == pid}):
        recs = _records(sub)
        rc = _reconcile(sub, spec)
        if rc["state"] == "in-effect":
            first = recs[0]["submission"]     # first_seen of the earliest record file (RULES 5.6)
            out.append(o.Result(first["author"], sub, first["first_seen"], first["pr"],
                                o.Enclosure.of(rc["deciding"]["result"]["score"]), path=first["path"]))
    return out


def _delta(pid: str) -> Fraction:
    return o.dec(o.policy_preimage(MAIN, pid)["min_improvement"])


def _run_of(role: str, kind: str) -> str:
    return next(r["run"]["run_id"] for r in _records(R.submission_sha256(role)) if r["run"]["kind"] == kind)


# ---------------------------------------------------------------------------
# The trees
# ---------------------------------------------------------------------------

def test_problem_trees_load_and_the_bump_changes_every_spec_id():
    allowed = {"problem.yaml", "statement.md", "verifier.py", "schema.json", "README.md",
               "baselines", "tests", "starter", "solutions"}
    for tree in (MAIN, MAIN_V2):
        prob = o.load_problem(tree, R.FAMILY)
        assert prob["selftest"] is True and prob["state"] == "draft"
        assert prob["track"] == "numeric" and prob["objective"] == "minimize"
        assert [i.id for i in o.instances(tree, R.FAMILY)] == ["n-0002", "n-0004"]
        assert {p.name for p in (tree / FAM).iterdir()} <= allowed
        o.numeric_env(tree, R.FAMILY)                      # == pins and [tool.uv] exclude-newer (RULES 2.2)
        for pid in (N2, N4):
            b = o.load_baseline(tree, pid)
            assert b["recomputed"] is None and b["published"] is None and b["reference_config"] is None
            assert o.reference_state(b, o.spec_id(tree, pid), []) == (None, "none")
    v1, v2 = o.load_problem(MAIN, R.FAMILY), o.load_problem(MAIN_V2, R.FAMILY)
    assert v2["version"] > v1["version"]
    assert (MAIN / FAM / "verifier.py").read_bytes() != (MAIN_V2 / FAM / "verifier.py").read_bytes()
    changed = {p for p, b in R.tree_files(MAIN).items() if R.tree_files(MAIN_V2).get(p) != b}
    assert changed == {f"{FAM}/problem.yaml", f"{FAM}/verifier.py"}
    for pid in (N2, N4):
        assert _spec("v1", pid) != _spec("v2", pid)


def test_solution_files_are_real_well_formed_and_distinct():
    policy = o.load_path_policy()
    family_schema = json.loads((MAIN / FAM / "schema.json").read_text(encoding="utf-8"))
    max_bytes = o.load_problem(MAIN, R.FAMILY)["verifier"]["max_solution_bytes"]
    merged = {p for p in R.tree_files(MAIN) if "/solutions/" in p}
    assert merged == {R.solution_path(s.role) for s in R.SUBMISSIONS if s.merged_at}
    assert set(R.tree_files(OPEN_PR)) == {R.solution_path("OPEN")}
    for s in R.SUBMISSIONS:
        path, data = R.solution(s.role)
        parsed = o.parse_solution_path(path, policy)
        assert parsed and parsed["login"] == s.login and parsed["instance"] == s.instance
        assert o.classify([o.Change("A", path)], policy).route == "solution-numeric"
        assert o.solution_name_ok(path, data)              # <h7> is the real file hash
        doc = o.load_untrusted_json(data, max_bytes)
        assert o.validate(doc, "solution") == [] and doc["problem"] == s.problem
        assert o.validate_with(doc["payload"], family_schema) == []
        # file date: a valid date no later than the PR's first check run plus one day (RULES 3.1)
        assert parsed["date"] == s.file_date and s.file_date <= s.first_seen[:10]
        assert s.opened < s.first_seen and s.pushed < s.first_seen
        assert s.merged_at is None or s.first_seen < s.merged_at
        others = [R.solution(t.role)[1] for t in R.SUBMISSIONS if t.instance == s.instance and t is not s]
        assert data not in others                          # RULES 2.1: no two files share bytes
    opened = [s.opened for s in sorted(R.SUBMISSIONS, key=lambda s: s.pr)]
    assert opened == sorted(opened)                        # PR numbers grow with creation time


# ---------------------------------------------------------------------------
# Records, manifests, pending
# ---------------------------------------------------------------------------

def test_records_validate_and_sit_at_their_contract_paths():
    main_files = R.tree_files(MAIN)
    manifests = _docs("specs/")
    recs = _docs("records/")
    R.run_files()                                    # every file belongs to exactly one run's write job
    first_seen: dict[str, set] = {}
    for rel, rec in recs.items():
        assert o.validate(rec, "record") == [], rel
        sub, spec, run_id = rec["submission"]["sha256"], rec["spec"]["spec_id"], rec["run"]["run_id"]
        assert rec["reference"] is None                               # a submission record, not a reference one
        assert rel == o.record_path(rec["problem"], sub, spec, run_id, rec["submission"]["path"])
        run = RUN[run_id]
        assert rec["run"]["kind"] == run.kind
        assert spec == _spec(run.version, rec["problem"])             # computed from the main tree
        path = rec["submission"]["path"]
        assert o.sha256_id(main_files[path]) == sub                   # RULES 4: on main with that hash
        role = next(s for s in R.SUBMISSIONS if s.login == rec["submission"]["author"])
        assert (role.problem, role.pr, role.first_seen) == (rec["problem"], rec["submission"]["pr"],
                                                            rec["submission"]["first_seen"])
        manifest = manifests[o.manifest_path(spec)]
        assert manifest["problem"] == rec["problem"] and manifest["env_id"] == rec["spec"]["env_id"]
        score = rec["result"]["score"]
        assert (score is not None) == (rec["result"]["outcome"] == "accepted")
        if score:
            o.Enclosure.of(score)                                     # parses as the write job requires
        first_seen.setdefault(sub, set()).add(rec["submission"]["first_seen"])
    assert all(len(v) == 1 for v in first_seen.values())


def test_manifests_validate_and_rehash_from_the_main_trees():
    manifests = _docs("specs/")
    assert set(manifests) == {o.manifest_path(_spec(v, pid)) for v, pid in (("v1", N2), ("v1", N4), ("v2", N2))}
    for rel, stored in manifests.items():
        assert o.validate(stored, "manifest") == [], rel
        assert o.manifest_spec_id(stored) == stored["spec_id"]
        assert rel == o.manifest_path(stored["spec_id"])
        version = next(v for v in TREES if _spec(v, stored["problem"]) == stored["spec_id"])
        assert stored == o.stored_manifest(TREES[version], stored["problem"], stored["main_sha"])


def test_pending_snapshot_is_valid_and_canonical():
    raw = PENDING.read_bytes()
    doc = json.loads(raw)
    assert o.validate(doc, "pending") == []
    assert raw == o.canonical_json(doc)
    (pr,) = doc["prs"]
    (f,) = pr["files"]
    s = R.ROLES["OPEN"]
    assert (pr["number"], pr["author"], pr["created_at"]) == (s.pr, s.login, s.opened)
    assert (f["path"], f["sha256"], f["problem"], f["status"]) == (R.solution_path("OPEN"), R.SUB_OPEN, N4, "A")
    assert f["path"] not in R.tree_files(MAIN)
    assert f["earliest_run"] < R.ROLES["F6"].first_seen     # earlier than the n-0004 holder (RULES 5.4.7)


# ---------------------------------------------------------------------------
# Reproducibility and the repositories
# ---------------------------------------------------------------------------

@pytest.mark.I1
def test_rerunning_the_generator_reproduces_every_byte(tmp_path):
    p = subprocess.run([sys.executable, str(HERE / "generate.py"), "--out", str(tmp_path)],
                       capture_output=True, text=True, check=False)
    assert p.returncode == 0, p.stderr
    for name in ("main", "main-v2", "open-pr", "records"):
        assert R.tree_files(tmp_path / name) == R.tree_files(HERE / name), name
    assert (tmp_path / "pending.json").read_bytes() == PENDING.read_bytes()


@pytest.mark.I1
def test_commit_ids_are_reproducible_and_isolated_from_the_caller(tmp_path, monkeypatch):
    clean = R.make_repos(tmp_path / "clean", "v2")
    # A hostile caller: git variables, a global config, ignore and attributes files that would
    # each change or break the commits if they leaked into the replay.
    home, xdg = tmp_path / "home", tmp_path / "xdg"
    (xdg / "git").mkdir(parents=True)
    home.mkdir()
    (home / ".gitconfig").write_text("[user]\n\tname = Leaked\n[commit]\n\tgpgSign = true\n")
    (xdg / "git" / "config").write_text("[user]\n\temail = leaked@example.invalid\n")
    (xdg / "git" / "ignore").write_text("*.json\n")
    (xdg / "git" / "attributes").write_text("* text eol=crlf\n")
    for k, v in {"HOME": str(home), "XDG_CONFIG_HOME": str(xdg), "GIT_DIR": str(tmp_path / "no-such-git-dir"),
                 "GIT_WORK_TREE": str(tmp_path), "GIT_INDEX_FILE": str(tmp_path / "no-such-index"),
                 "GIT_AUTHOR_NAME": "Leaked", "GIT_COMMITTER_DATE": "1000000000 +0000",
                 "GIT_CONFIG_PARAMETERS": "'user.name'='Leaked'"}.items():
        monkeypatch.setenv(k, v)
    hostile = R.make_repos(tmp_path / "hostile", "v2")
    assert clean[2:] == hostile[2:]
    v1 = R.make_repos(tmp_path / "v1", "v1")
    assert v1[2] == R.git(clean[0], "rev-parse", "HEAD~1").decode().strip()   # v2 = v1 + the bump
    assert v1[2] == _records(R.SUB_F8_EARLY)[0]["spec"]["main_sha"]


def test_every_commit_id_in_the_fixture_resolves(tmp_path):
    main = tmp_path / "main"
    commits = R.make_main(main, "v2")
    texts = [b.decode() for b in R.tree_files(RECORDS).values()] + [PENDING.read_text(encoding="utf-8")]
    ids = {m for t in texts for m in SHA40.findall(t)}
    assert ids and ids <= set(commits.values())
    for sha in ids:
        assert R.git(main, "cat-file", "-t", sha).decode().strip() == "commit"

    def blob_sha(commit: str, path: str) -> str:
        return o.sha256_id(R.git(main, "show", f"{commit}:{path}"))

    for rec in _records():
        sub = rec["submission"]
        assert R.git(main, "rev-parse", f"refs/pull/{sub['pr']}/head").decode().strip() == sub["head_sha"]
        assert blob_sha(sub["head_sha"], sub["path"]) == sub["sha256"]          # RULES 5.6 tree condition
        assert blob_sha(rec["spec"]["main_sha"], sub["path"]) == sub["sha256"]  # the judged main commit has it
        assert rec["spec"]["main_sha"] == commits[RUN[rec["run"]["run_id"]].ran_from]
    (pr,) = json.loads(PENDING.read_bytes())["prs"]
    assert R.git(main, "rev-parse", f"refs/pull/{pr['number']}/head").decode().strip() == pr["head_sha"]
    assert blob_sha(pr["head_sha"], pr["files"][0]["path"]) == pr["files"][0]["sha256"]


@pytest.mark.I3
def test_each_manifest_rebuilds_from_its_main_commit(tmp_path):
    main = tmp_path / "main"
    R.make_main(main, "v2")
    for stored in _docs("specs/").values():
        tree = tmp_path / "at" / stored["main_sha"]
        with tarfile.open(fileobj=io.BytesIO(R.git(main, "archive", "--format=tar", stored["main_sha"]))) as tar:
            tar.extractall(tree, filter="data")
        assert o.stored_manifest(tree, stored["problem"], stored["main_sha"]) == stored


@pytest.mark.I4
def test_records_history_only_adds_files(tmp_path):
    v1 = R.make_records(tmp_path / "v1", "v1")
    rec = tmp_path / "v2"
    v2 = R.make_records(rec, "v2")
    bad = R.git(rec, "log", "--no-renames", "--diff-filter=MDTUXB", "--name-status", "--format=commit %H",
                "HEAD", "--", "records", "specs")
    assert bad.decode().strip() == ""
    R.git(rec, "merge-base", "--is-ancestor", v1, v2)       # raises unless v1's head is in v2's history
    log = R.git(rec, "log", "--reverse", "--format=%ct").decode().split()
    assert [int(t) for t in log] == [int(dt.datetime.fromisoformat(r.written).timestamp()) for r in R.RUNS]
    assert R.tree_files(rec) == R.tree_files(RECORDS)


# ---------------------------------------------------------------------------
# The Step 0 situations, under the reference implementation
# ---------------------------------------------------------------------------

@pytest.mark.req("R-E-38")
def test_f4_data_one_submission_two_specs_both_kept_and_retrievable():
    sub, v1, v2 = R.SUB_F4, _spec("v1", N2), _spec("v2", N2)
    kept = {(r["spec"]["spec_id"], r["run"]["run_id"]) for r in _records(sub)}
    assert kept == {(v1, _run_of("F4", "record")), (v2, _run_of("F4", "reverify"))}
    path = R.solution_path("F4")
    for spec, run_id in kept:                                # retrievable by (submission, spec_id, run_id)
        assert (RECORDS / o.record_path(N2, sub, spec, run_id, path)).is_file()
    assert _reconcile(sub, v1)["deciding"]["run"]["kind"] == "record"
    assert _reconcile(sub, v2)["deciding"]["run"]["kind"] == "reverify"
    for role in ("F8_EARLY", "F8_LATE", "F5", "F6"):         # under v2 the others are pending re-verification
        rc = _reconcile(R.submission_sha256(role), _spec("v2", R.ROLES[role].problem))
        assert (rc["state"], rc["deciding"]) == ("none", None)


def test_f5_f6_data_audits_flag_and_keep_the_acceptance():
    spec = _spec("v1", N4)
    for role, outcome, flag in (("F5", "error", "audit-error"), ("F6", "inconclusive", "audit-inconclusive")):
        sub = R.submission_sha256(role)
        kinds = [(r["run"]["kind"], r["result"]["outcome"]) for r in _records(sub)]
        assert kinds == [("record", "accepted"), ("audit", outcome)]  # the audit comes later by run order
        rc = _reconcile(sub, spec)
        assert rc["state"] == "in-effect"
        assert (rc["deciding"]["run"]["kind"], rc["deciding"]["result"]["outcome"]) == ("record", "accepted")
        assert rc["audit_flag"] == flag


def test_n0004_data_f6_holds_and_the_open_pr_makes_it_provisional():
    spec = _spec("v1", N4)
    ref, state = _reference(N4, spec)
    assert (ref, state) == (None, "none")
    steps, holder = o.replay("minimize", _in_effect(N4, spec), ref, _delta(N4), reference_state=state)
    assert [(s.result.login, s.sets_record) for s in steps] == [("eve", False), ("sam", True)]  # D-015 seed
    assert holder.submission_sha256 == R.SUB_F6
    earliest = [f["earliest_run"] for pr in json.loads(PENDING.read_bytes())["prs"] for f in pr["files"]
                if f["problem"] == N4]
    assert any(e < holder.first_seen for e in earliest)      # RULES 5.4.7: provisional


def test_f8_data_priority_and_review_order_disagree():
    early, late = R.ROLES["F8_EARLY"], R.ROLES["F8_LATE"]
    assert early.first_seen < late.first_seen and early.pr > late.pr and early.merged_at > late.merged_at
    assert o.run_order(_run_of("F8_EARLY", "record")) > o.run_order(_run_of("F8_LATE", "record"))
    spec = _spec("v1", N2)
    results = _in_effect(N2, spec)
    ref, state = _reference(N2, spec)
    assert (ref, state) == (None, "none")
    for order in (results, results[::-1]):
        steps, holder = o.replay("minimize", order, ref, _delta(N2), reference_state=state)
        assert holder.submission_sha256 == R.SUB_F8_EARLY
        assert [(s.result.login, s.sets_record) for s in steps] == [("ada", False), ("early", True), ("late", False)]
    # RULES 5.4's own reading of F8: with ada's enclosure as the reference, the replay is
    # literature, early (sets), late (does not), whatever the input order.
    ada = next(r for r in results if r.login == "ada")
    pair = [r for r in results if r is not ada]
    for order in (pair, pair[::-1]):
        steps, holder = o.replay("minimize", order, ada.score, _delta(N2), reference_state="current")
        assert holder.submission_sha256 == R.SUB_F8_EARLY
        assert [(s.result.login if s.result else "literature", s.sets_record) for s in steps] == \
            [("literature", False), ("early", True), ("late", False)]
    # Ordered by review (merge time) instead of first_seen, late would hold: the data tells the rules apart.
    merged = {s.login: s.merged_at for s in R.SUBMISSIONS}
    by_review = [dataclasses.replace(r, first_seen=merged[r.login]) for r in results]
    assert o.replay("minimize", by_review, ref, _delta(N2), reference_state=state)[1].submission_sha256 == \
        R.SUB_F8_LATE
