"""tools/ci.py hand-offs and the non-PR plans: targets artifacts, the reference chain (RULES 3.2),
the audit partitions (RULES 4), and the build-deploy helpers (pins, pending.json, staging)."""
from __future__ import annotations

import base64
import json
import shutil
from pathlib import Path

import pytest
import yaml
from ci_helpers import (MAINTAINER, FakeGitHub, Repo, Resp, check_run, ci, git, o, outputs, pr_env, pr_obj,
                        runs_payload, solution_doc, solution_path, summary_text)

POLICY = o.load_path_policy()


# ---------------------------------------------------------------------------
# The targets artifact (PLAN 2.7)
# ---------------------------------------------------------------------------

def target(data: bytes, login="alice", **kw):
    t = {"problem_id": "selftest/n-0002", "path": solution_path(data, login), "sha256": o.sha256_id(data),
         "track": "numeric"}
    t.update(kw)
    return t


@pytest.mark.parametrize("doc, why", [
    ({"head_sha": None, "kind": "record", "targets": [], "extra": 1}, "exactly head_sha, kind and targets"),
    ({"head_sha": None, "kind": "pr-check", "targets": []}, "pr-check targets need head_sha"),
    ({"head_sha": "x", "kind": "record", "targets": []}, "targets head_sha"),
    ({"head_sha": None, "kind": "submit", "targets": []}, "not a judge kind"),
    ({"head_sha": None, "kind": "record", "targets": [dict(target(b"1"), sha256="sha256:XYZ")]}, "not a sha256 id"),
    ({"head_sha": None, "kind": "record", "targets": [dict(target(b"1"), track="lean")]}, "numeric or formal"),
    ({"head_sha": None, "kind": "record", "targets": [dict(target(b"1"), path="tools/ci.py")]}, "not a solution path"),
    ({"head_sha": None, "kind": "record", "targets": [dict(target(b"1"), path="problems/../x.json")]},
     POLICY["messages"]["path-hygiene"]),
    ({"head_sha": None, "kind": "record", "targets": [dict(target(b"1"), problem_id="selftest/n-0003")]},
     "not a solution path of its problem"),
    ({"head_sha": None, "kind": "record", "targets": [target(b"1"), target(b"1")]}, "appears twice"),
    ({"head_sha": None, "kind": "audit", "targets": [dict(target(b"1"), kind="record")]}, "per-target kind"),
    ({"head_sha": None, "kind": "record", "targets": [dict(target(b"1"), kind="audit")]}, "per-target kind"),
    ({"head_sha": None, "kind": "reference", "targets": [dict(target(b"1"))]}, "reference/<family>/<instance>.json"),
])
def test_targets_json_is_validated(doc, why):
    with pytest.raises(ci.CIError) as exc:
        ci.validate_targets(doc, POLICY)
    assert why in str(exc.value), str(exc.value)


def test_a_judge_checks_every_file_hash(tmp_path):
    data = solution_doc()
    t = target(data)
    tdir = tmp_path / "targets"
    ci.write_targets(tdir, None, "record", [t], {t["path"]: data}, POLICY)
    assert ci.load_targets(tdir, POLICY)["targets"] == [t]
    (tdir / "files" / t["path"]).write_bytes(data + b" ")
    with pytest.raises(ci.CIError, match="hash does not match"):
        ci.load_targets(tdir, POLICY)
    (tdir / "files" / t["path"]).unlink()
    with pytest.raises(ci.CIError, match="missing from the targets artifact"):
        ci.load_targets(tdir, POLICY)
    (tdir / "files" / t["path"]).symlink_to("/etc/hostname")
    with pytest.raises(ci.CIError, match="missing from the targets artifact"):
        ci.load_targets(tdir, POLICY)


def test_the_judge_places_bytes_without_following_links(tmp_path):
    repo = tmp_path / "repo"
    (repo / "problems").mkdir(parents=True)
    (repo / "problems" / "selftest").symlink_to(tmp_path)
    with pytest.raises(ci.CIError, match="symbolic link"):
        ci._place(repo, "problems/selftest/solutions/x.json", b"1")
    repo2 = tmp_path / "repo2"
    (repo2 / "a").mkdir(parents=True)
    (repo2 / "a" / "b.json").write_bytes(b"other")
    with pytest.raises(ci.CIError, match="different bytes"):
        ci._place(repo2, "a/b.json", b"mine")
    assert ci._place(repo2, "a/b.json", b"other") == repo2 / "a" / "b.json"


def test_the_numeric_entry_point_does_not_judge_the_formal_track(tmp_path):
    tdir = tmp_path / "t"
    ci.write_targets(tdir, None, "record", [], {}, POLICY)
    env = pr_env(tmp_path, None, event="push", action=None, head_sha="1" * 40)
    rc = ci.main(["judge", "--targets", str(tdir), "--out", str(tmp_path / "o"), "--track", "formal"], env=env)
    assert rc == 1 and "formal track uses lean-judge.yml" in summary_text(env)


# ---------------------------------------------------------------------------
# Audit partitions (R-B-32, R-C-37)
# ---------------------------------------------------------------------------

@pytest.mark.W8
@pytest.mark.req("R-B-32", "R-C-37")
def test_partitions_cover_every_in_effect_result_exactly_once(tmp_path):
    main = Repo(tmp_path / "main")
    datas = [solution_doc(note=str(i)) for i in range(7)]
    paths = [solution_path(d, f"user{i}") for i, d in enumerate(datas)]
    for p, d in zip(paths, datas):
        main.write(p, d)
    main.commit("add")
    spec = o.spec_id(main.root, "selftest/n-0002")
    recs = [(f"r/{i}", {"problem": "selftest/n-0002", "run": {"kind": "record", "run_id": f"gh-{i}-1"},
                        "submission": {"sha256": o.sha256_id(d), "path": p}, "spec": {"spec_id": spec},
                        "result": {"outcome": "accepted" if i != 6 else "rejected", "score": None}})
            for i, (p, d) in enumerate(zip(paths, datas))]
    targets = ci.audit_target_set(main.root, recs, POLICY)
    assert sorted(t["path"] for t in targets) == sorted(paths[:6])       # the rejected one is not in effect
    for n in range(1, 8):
        parts = [[t["path"] for t in targets if ci.partition_of(t["path"], n) == p] for p in range(n)]
        flat = [x for part in parts for x in part]
        assert sorted(flat) == sorted(paths[:6]) and len(flat) == len(set(flat))


@pytest.mark.req("R-C-37")
def test_the_audit_plan_bounds_its_partitions(tmp_path):
    main = Repo(tmp_path / "main")
    remote = tmp_path / "r.git"
    git(tmp_path, "init", "-q", "--bare", str(remote))
    for n, ok in ((0, False), (21, False), (3, True)):
        env = pr_env(tmp_path, None, event="schedule", action=None, head_sha=main.head(), run_id=100 + n,
                     extra={"OPP_RECORDS_REMOTE": str(remote)})
        rc = ci.main(["audit-plan", "--main", str(main.root), "--out", str(tmp_path / f"a{n}"), "--partitions",
                      str(n)], env=env)
        assert (rc == 0) is ok
        if ok:
            out = outputs(env)
            assert json.loads(out["partitions"]) == [0, 1, 2] and out["partition_count"] == "3"
            assert out["count"] == "0" and out["numeric"] == "false"


# ---------------------------------------------------------------------------
# The reference chain (RULES 3.2, D-022)
# ---------------------------------------------------------------------------

CONFIG = b"2\n0 0 1\n0 0 -1\n"
SOURCE = "https://example.org/configs/n2.txt"


def with_reference(origin: Repo, sha: str | None = None) -> None:
    p = origin.root / "problems" / "selftest" / "baselines" / "n-0002.yaml"
    doc = yaml.safe_load(p.read_text())
    doc["reference_config"] = {"source": SOURCE, "sha256": sha or o.sha256_id(CONFIG), "format": "xyz-lines",
                               "redistributed": False, "path": None}
    p.write_text(yaml.safe_dump(doc, sort_keys=False))


def fake_fetch(url: str, limit: int) -> bytes:
    assert url == SOURCE
    return CONFIG


def fake_convert(family: str, fmt: str, data: bytes) -> dict:
    assert (family, fmt) == ("selftest", "xyz-lines")
    pts = [line.split() for line in data.decode().splitlines()[1:]]
    return {"problem": "selftest/n-0002", "payload": {"points": pts}, "claimed_score": None,
            "meta": {"agent": "reference", "model": "none", "human_role": "none", "method": "reference configuration",
                     "derived_from": None, "notes": None}}


@pytest.mark.parametrize("ref", ["", "selftest", "selftest/n-0002/x", "Selftest/n-0002", "selftest/n-0002\n",
                                 "../selftest", "selftest/n 0002", "-x/n-0002", "a" * 64 + "/n-0002"])
def test_the_reference_input_must_be_a_problem_id(tmp_path, ref):
    main = Repo(tmp_path / "main")
    with pytest.raises(ci.CIError, match="must be <family>/<instance>"):
        ci.plan_reference(main.root, ref, tmp_path / "o", fetch=fake_fetch, convert=fake_convert)


@pytest.mark.parametrize("ref, prepare, why", [
    ("selftest/n-0099", None, "is not an instance on main"),
    ("nosuch/n-0002", None, "is not an instance on main"),
    ("selftest/n-0002", None, "has no reference_config"),
    ("selftest/n-0002", lambda r: with_reference(r, "sha256:" + "0" * 64), "does not match reference_config.sha256"),
])
def test_reference_plan_refusals(tmp_path, ref, prepare, why):
    main = Repo(tmp_path / "main")
    if prepare:
        prepare(main)
        main.commit("ref")
    with pytest.raises(ci.CIError, match=why.replace(".", r"\.")):
        ci.plan_reference(main.root, ref, tmp_path / "o", fetch=fake_fetch, convert=fake_convert)


def test_without_the_converter_on_main_the_reference_chain_fails_closed(tmp_path):
    main = Repo(tmp_path / "main")
    with_reference(main)
    main.commit("ref")
    with pytest.raises(ci.CIError, match="tools/reference_convert.py is not on main yet"):
        ci.plan_reference(main.root, "selftest/n-0002", tmp_path / "o", fetch=fake_fetch)


@pytest.mark.parametrize("convert, why", [
    (lambda f, fmt, d: {"problem": "selftest/n-0003", "payload": {}}, "did not return a solution document"),
    (lambda f, fmt, d: ["not", "a", "dict"], "did not return a solution document"),
    (lambda f, fmt, d: 1 / 0, "converter refused the configuration (ZeroDivisionError)"),
])
def test_a_bad_conversion_stops_the_chain(tmp_path, convert, why):
    main = Repo(tmp_path / "main")
    with_reference(main)
    main.commit("ref")
    with pytest.raises(ci.CIError, match=why.replace("(", r"\(").replace(")", r"\)")):
        ci.plan_reference(main.root, "selftest/n-0002", tmp_path / "o", fetch=fake_fetch, convert=convert)


def test_the_converter_is_loaded_from_the_trusted_checkout(tmp_path):
    main = Repo(tmp_path / "main")
    main.write("tools/reference_convert.py", "def convert(family, fmt, data):\n    return {'loaded': family}\n")
    assert ci.load_converter(main.root)("selftest", "x", b"") == {"loaded": "selftest"}
    main.write("tools/reference_convert.py", "x = 1\n")
    with pytest.raises(ci.CIError, match="has no convert"):
        ci.load_converter(main.root)


def test_only_a_maintainer_may_dispatch_a_reference_run(tmp_path):
    main = Repo(tmp_path / "main")
    assert ci.maintainer_dispatch_ok(main.root, {"GITHUB_ACTOR": MAINTAINER, "GITHUB_TRIGGERING_ACTOR": MAINTAINER})
    assert not ci.maintainer_dispatch_ok(main.root, {"GITHUB_ACTOR": MAINTAINER, "GITHUB_TRIGGERING_ACTOR": "mallory"})
    assert not ci.maintainer_dispatch_ok(main.root, {"GITHUB_ACTOR": "mallory"})
    assert not ci.maintainer_dispatch_ok(main.root, {})
    env = pr_env(tmp_path, None, event="workflow_dispatch", action=None, head_sha=main.head(), actor="mallory",
                 extra={"OPP_REFERENCE": "selftest/n-0002"})
    rc = ci.main(["plan-reference", "--main", str(main.root), "--out", str(tmp_path / "o")], env=env)
    assert rc == 1 and "only a maintainer" in summary_text(env)


def test_the_reference_chain_writes_a_reference_record_and_never_edits_a_baseline(tmp_path):
    main = Repo(tmp_path / "main")
    with_reference(main)
    main.commit("ref")
    baseline_before = (main.root / "problems/selftest/baselines/n-0002.yaml").read_bytes()
    out = tmp_path / "plan-out"
    doc = ci.plan_reference(main.root, "selftest/n-0002", out / "targets", fetch=fake_fetch, convert=fake_convert)
    ci.write_json(out / "plan" / "targets.json", doc)
    (t,) = doc["targets"]
    payload = (out / "targets" / "files" / "reference" / "selftest" / "n-0002.json").read_bytes()
    assert t["path"] == "reference/selftest/n-0002.json" and t["sha256"] == o.sha256_id(payload)
    remote = tmp_path / "r.git"
    git(tmp_path, "init", "-q", "--bare", str(remote))
    env = pr_env(tmp_path, None, event="workflow_dispatch", action=None, head_sha=main.head(), run_id=8000,
                 actor=MAINTAINER, extra={"GITHUB_REF": "refs/heads/main", "OPP_RECORDS_REMOTE": str(remote),
                                          "OPP_MAIN_SHA": main.head()})
    rdir = tmp_path / "reports"
    assert ci.main(["judge", "--repo", str(main.root), "--targets", str(out / "targets"), "--out",
                    str(rdir / "numeric-reports" / "reports")], env=env) == 0, summary_text(env)
    rep = json.loads((rdir / "numeric-reports" / "reports" / "0.json").read_text())
    assert rep["kind"] == "reference" and rep["path"] == SOURCE and rep["head_sha"] is None
    assert rep["submission_sha256"] == t["sha256"] and rep["outcome"] == "accepted"
    api = FakeGitHub().on("GET", "/actions/runs/8000", {"created_at": "2026-11-26T00:00:00Z"})
    rc = ci.main(["write-records", "--main", str(main.root), "--plan", str(out / "plan"), "--reports", str(rdir),
                  "--work", str(tmp_path / "w")], api=api, env=env)
    assert rc == 0, summary_text(env)
    spec = o.spec_id(main.root, "selftest/n-0002")
    rpath = o.reference_record_path("selftest/n-0002", spec, "gh-8000-1")
    rec = json.loads(git(remote, "show", f"records:{rpath}"))
    assert o.validate(rec, "record") == [] and rec["submission"] is None and rec["run"]["kind"] == "reference"
    assert rec["reference"] == {"config_sha256": o.sha256_id(CONFIG), "config_source": SOURCE,
                                "payload_sha256": t["sha256"]}
    assert (main.root / "problems/selftest/baselines/n-0002.yaml").read_bytes() == baseline_before
    assert git(main.root, "diff", "--name-only", "HEAD") == ""       # no tracked file was touched


def test_the_https_fetch_refuses_plain_http():
    with pytest.raises(ci.CIError, match="must be https"):
        ci._https_fetch("http://example.org/x", 10)


# ---------------------------------------------------------------------------
# build-deploy helpers (R-C-29)
# ---------------------------------------------------------------------------

@pytest.mark.req("R-C-29")
def test_a_called_run_builds_the_commits_it_was_given(tmp_path):
    env = pr_env(tmp_path, None, event="workflow_call", action=None, head_sha="1" * 40,
                 extra={"OPP_MAIN_SHA": "a" * 40, "OPP_RECORDS_SHA": "b" * 40})
    assert ci.main(["resolve-pins"], api=FakeGitHub(), env=env) == 0
    assert outputs(env) == {"main_sha": "a" * 40, "records_sha": "b" * 40}


@pytest.mark.req("R-C-29")
@pytest.mark.parametrize("records", [True, False])
def test_a_scheduled_run_pins_the_current_heads_first(tmp_path, records):
    api = FakeGitHub().on("GET", "/git/ref/heads/main", {"object": {"sha": "c" * 40}})
    api.on("GET", "/git/ref/heads/records", {"object": {"sha": "d" * 40}} if records else Resp(404, {}))
    env = pr_env(tmp_path, None, event="schedule", action=None, head_sha="1" * 40)
    assert ci.main(["resolve-pins"], api=api, env=env) == 0
    assert outputs(env) == {"main_sha": "c" * 40, "records_sha": "d" * 40 if records else ""}


def test_a_malformed_pin_input_fails(tmp_path):
    env = pr_env(tmp_path, None, event="workflow_call", action=None, head_sha="1" * 40,
                 extra={"OPP_MAIN_SHA": "main; rm -rf /"})
    assert ci.main(["resolve-pins"], api=FakeGitHub(), env=env) == 1


def test_the_pending_snapshot_lists_open_solution_prs_and_validates(tmp_path):
    data = solution_doc(note="pending")
    path = solution_path(data, "alice")
    blob = ci.git_blob_sha(data)
    head = "a" * 40
    api = FakeGitHub()
    api.on("GET", "/pulls", [pr_obj(3, "alice", head), pr_obj(4, "bob", "b" * 40)])
    api.on("GET", "/pulls/3/files", [{"filename": path, "status": "added", "sha": blob}])
    api.on("GET", "/pulls/4/files", [{"filename": "README.md", "status": "modified", "sha": "0" * 40}])
    api.on("GET", f"/git/blobs/{blob}", {"content": base64.b64encode(data).decode(), "size": len(data)})
    api.on("GET", "/pulls/3/commits", [{"sha": head}])
    api.on("GET", f"/contents/{path}", {"type": "file", "sha": blob})
    api.on("GET", "/actions/runs", lambda p, b: runs_payload([check_run(1, head, "2026-11-20T00:00:00Z")]
                                                               if p.get("head_sha") == head else []))
    doc = ci.pending_snapshot(api, "acme/opp", POLICY, "2026-11-26T00:00:00Z")
    assert o.validate(doc, "pending") == []
    assert [p["number"] for p in doc["prs"]] == [3]
    (f,) = doc["prs"][0]["files"]
    assert f == {"path": path, "status": "A", "sha256": o.sha256_id(data), "problem": "selftest/n-0002",
                 "earliest_run": "2026-11-20T00:00:00Z"}


def test_stage_site_publishes_pending_json_next_to_the_data_files(tmp_path):
    pending = tmp_path / "pending.json"
    pending.write_bytes(b'{"contract": "opp-pending/1"}\n')
    site = tmp_path / "site"
    (site / "data").mkdir(parents=True)
    (site / "data" / "leaderboard.json").write_text(json.dumps({"pending_snapshot": o.sha256_id(pending.read_bytes())}))
    assert ci.stage_site(site, pending) == ["data"]
    assert (site / "data" / "pending.json").read_bytes() == pending.read_bytes()
    (site / "data" / "leaderboard.json").write_text(json.dumps({"pending_snapshot": "sha256:" + "0" * 64}))
    with pytest.raises(ci.CIError, match="does not name the pending.json snapshot"):
        ci.stage_site(site, pending)
    shutil.rmtree(site / "data")
    with pytest.raises(ci.CIError, match="no leaderboard.json"):
        ci.stage_site(site, pending)
