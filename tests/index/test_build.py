"""build() as a whole: reproducibility (brief check I1), the output schemas, the CLI, refusals on bad
inputs, hostile paths and the rule that the index never reads its own output (RULES 7; PLAN 2.4)."""
from __future__ import annotations

import json
import os
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

import build_index
import oppcore as o
from scenario import REPO, git

PID = "fam/n-0001"


def _populate(sc) -> bytes:
    """A small but complete situation: a reference, a record, a valid non-record result, a revoked one,
    a decision, a catalog entry and an open PR."""
    sc.family("fam", min_improvement="1", proposer="pia", verifier_author="vic")
    sc.baseline(PID, published="100.000", recomputed=("99.9999", "100.0001"))
    a, b, c = (sc.solution(PID, x, x) for x in ("ann", "ben", "cat"))
    sc.record(a, ("90", "90"), run="gh-10-1", first_seen="2026-11-01T00:00:00Z", pr=1)
    sc.record(b, ("89.5", "89.5"), run="gh-11-1", first_seen="2026-11-02T00:00:00Z", pr=2)
    sc.record(c, ("50", "50"), run="gh-12-1", first_seen="2026-11-03T00:00:00Z", pr=3)
    sc.record(a, run="gh-20-1", kind="audit", outcome="inconclusive")
    sc.decision(PID, c.sha, "revocation", reason="Bad <b>object</b> & more (index test).")
    sc.catalog("open-question", added_by="carol")
    return sc.pending(sc.open_pr(9, "dot", "problems/fam/solutions/n-0001/dot/2026-11-01-abcdef1.json",
                                 "sha256:" + "d" * 64, PID, "2026-10-31T00:00:00Z"))


def _clone(src: Path, dst: Path) -> Path:
    git(src.parent, "clone", "-q", "--no-hardlinks", str(src), str(dst))
    return dst


@pytest.mark.I1
@pytest.mark.req("R-E-47", "R-E-48")
def test_rebuilds_from_the_same_commits_are_byte_identical_and_name_both_commits(sc, tmp_path, monkeypatch):
    pending = _populate(sc)
    sc.commit()
    first = build_index.build(sc.main, sc.records, pending)
    again = build_index.build(sc.main, sc.records, pending)
    clone = build_index.build(_clone(sc.main, tmp_path / "c" / "main"), _clone(sc.records, tmp_path / "c" / "records"),
                              pending)
    # a caller whose git variables, time zone and locale differ
    for k, v in {"GIT_DIR": str(tmp_path / "nowhere"), "GIT_WORK_TREE": str(tmp_path), "TZ": "Asia/Tokyo",
                 "LC_ALL": "de_DE.UTF-8", "GIT_COMMITTER_DATE": "1000000000 +0000"}.items():
        monkeypatch.setenv(k, v)
    hostile = build_index.build(sc.main, sc.records, pending)
    monkeypatch.undo()
    for name in ("problems.json", "leaderboard.json", "feed.xml"):
        assert first[name] == again[name] == clone[name] == hostile[name], name
    main_sha, records_sha = sc.head(sc.main), sc.head(sc.records)
    lb, problems = json.loads(first["leaderboard.json"]), json.loads(first["problems.json"])
    assert (lb["main_sha"], lb["records_sha"]) == (problems["main_sha"], problems["records_sha"]) == \
        (main_sha, records_sha)
    epoch = git(sc.records, "show", "-s", "--format=%ct", "HEAD")
    assert lb["generated"] == problems["generated"] == build_index._utc(epoch)
    assert lb["pending_snapshot"] == o.sha256_id(pending)
    feed = first["feed.xml"].decode()
    assert main_sha in feed and records_sha in feed
    assert first["leaderboard.json"] == o.canonical_json(lb)


@pytest.mark.I1
def test_without_records_the_index_names_main_and_its_commit_time(sc):
    sc.family("fam")
    sc.solution(PID, "ann", "a")
    sc.commit()
    out = build_index.build(sc.main, None)
    lb = json.loads(out["leaderboard.json"])
    assert lb["records_sha"] is None and lb["pending_snapshot"] is None
    assert lb["generated"] == build_index._utc(git(sc.main, "show", "-s", "--format=%ct", "HEAD"))


@pytest.mark.I1
def test_generated_is_the_later_of_the_main_and_records_commit_times(sc):
    """CONF2-09: an index of a main that moved on after the last record names main's time, not the
    older records time, in problems.json, leaderboard.json and the feed's <updated>."""
    sc.family("fam")
    sc.record(sc.solution(PID, "ann", "a"), run="gh-10-1")
    sc.commit()                                  # main, then records one hour later

    def when(repo) -> str:
        return build_index._utc(git(repo, "show", "-s", "--format=%ct", "HEAD"))

    def generated(out: dict[str, bytes]) -> set[str]:
        root = ET.fromstring(out["feed.xml"])
        updated = root.find("{http://www.w3.org/2005/Atom}updated").text
        return {json.loads(out["leaderboard.json"])["generated"], json.loads(out["problems.json"])["generated"],
                updated}

    assert when(sc.records) > when(sc.main)
    assert generated(build_index.build(sc.main, sc.records)) == {when(sc.records)}
    sc._commit(sc.main, "test: main moves on after the last record", allow_empty=True)
    assert when(sc.main) > when(sc.records)
    first = build_index.build(sc.main, sc.records)
    assert generated(first) == {when(sc.main)}
    assert build_index.build(sc.main, sc.records) == first          # still one value per pair of commits (I1)
    assert generated(build_index.build(sc.main, None)) == {when(sc.main)}


def test_the_outputs_validate_and_the_feed_is_well_formed(sc):
    pending = _populate(sc)
    out = sc.build(pending=pending)
    assert o.validate(out.lb, "leaderboard") == []
    assert o.validate(out.problems, "problems-index") == []
    root = ET.fromstring(out.raw["feed.xml"])
    ns = {"a": "http://www.w3.org/2005/Atom"}
    assert root.tag == "{http://www.w3.org/2005/Atom}feed"
    summaries = [e.find("a:summary", ns).text for e in root.iterfind("a:entry", ns)]
    assert "Bad <b>object</b> & more (index test)." in summaries      # escaped in the XML, intact once parsed


@pytest.mark.req("R-C-159")
def test_the_index_never_reads_its_own_output(sc):
    pending = _populate(sc)
    before = sc.build(pending=pending)
    bogus = {"contract": "opp-index/1", "people": [{"login": "mallory", "records_held": 99}],
             "instances": [{"id": PID, "record": {"login": "mallory"}}]}
    for repo in (sc.main, sc.records):
        for rel in ("leaderboard.json", "problems.json", "feed.xml", "site/data/leaderboard.json",
                    "records/leaderboard.json"):
            sc.write(repo, rel, json.dumps(bogus))
    after = sc.build(pending=pending)
    strip = ("main_sha", "records_sha", "generated")
    for doc_b, doc_a in ((before.lb, after.lb), (before.problems, after.problems)):
        assert {k: v for k, v in doc_b.items() if k not in strip} == {k: v for k, v in doc_a.items() if k not in strip}
    assert "mallory" not in after.raw["leaderboard.json"].decode()


def test_the_cli_writes_the_three_files(sc, tmp_path):
    pending = _populate(sc)
    sc.commit()
    snap = tmp_path / "pending.json"
    snap.write_bytes(pending)
    out_dir = tmp_path / "out"
    p = subprocess.run(["uv", "run", "--quiet", str(REPO / "tools" / "build_index.py"), "--main", str(sc.main),
                        "--records", str(sc.records), "--out", str(out_dir), "--pending", str(snap)],
                       capture_output=True, text=True, check=False, timeout=600)
    assert p.returncode == 0, p.stderr
    expected = build_index.build(sc.main, sc.records, pending)
    assert sorted(x.name for x in out_dir.iterdir()) == ["feed.xml", "leaderboard.json", "problems.json"]
    for name, data in expected.items():
        assert (out_dir / name).read_bytes() == data, name
    bad = subprocess.run(["uv", "run", "--quiet", str(REPO / "tools" / "build_index.py"), "--main", str(tmp_path),
                          "--out", str(tmp_path / "x")], capture_output=True, text=True, check=False, timeout=600)
    assert bad.returncode == 1 and "build_index:" in bad.stderr and "Traceback" not in bad.stderr


# ---------------------------------------------------------------------------
# Refusals: each names its reason
# ---------------------------------------------------------------------------

def test_pending_must_be_bytes_and_a_valid_snapshot(sc):
    sc.family("fam")
    sc.commit()
    good = sc.pending()
    with pytest.raises(TypeError, match="exact bytes"):
        build_index.build(sc.main, sc.records, json.loads(good))
    with pytest.raises(o.ContractError, match="not valid JSON"):
        build_index.build(sc.main, sc.records, b'{"contract": ')
    with pytest.raises(o.ContractError, match="duplicate key"):
        build_index.build(sc.main, sc.records, b'{"prs": [], "prs": []}')
    with pytest.raises(o.ContractError, match="^pending.json: "):
        build_index.build(sc.main, sc.records, o.canonical_json({"contract": "opp-pending/1", "prs": []}))


def test_a_checkout_that_differs_from_its_commit_is_refused(sc):
    sc.family("fam")
    sc.commit()
    (sc.main / "problems/fam/verifier.py").write_text("# edited after the commit\n")
    with pytest.raises(o.ContractError, match="differ from HEAD"):
        build_index.build(sc.main, sc.records)


def test_a_directory_inside_another_repository_is_refused(sc):
    sc.family("fam")
    sc.commit()
    with pytest.raises(o.ContractError, match="not the top of its own git repository"):
        build_index.build(sc.main / "problems", sc.records)
    (sc.records / "nested").mkdir()
    with pytest.raises(o.ContractError, match="not the top of its own git repository"):
        build_index.build(sc.main, sc.records / "nested")


def test_a_shallow_main_is_refused(sc, tmp_path):
    sc.family("fam")
    sc.commit()
    sc.set_family("fam", difficulty=2)
    sc.commit()
    shallow = tmp_path / "shallow"
    git(tmp_path, "clone", "-q", "--depth", "1", "file://" + str(sc.main), str(shallow))
    with pytest.raises(o.ContractError, match="shallow"):
        build_index.build(shallow, sc.records)


def test_a_decision_whose_path_and_content_disagree_fails_the_build(sc):
    sc.family("fam")
    a = sc.solution(PID, "ann", "a")
    rel = sc.decision(PID, a.sha, "revocation", reason="index test")
    doc = (sc.main / rel).read_text().replace(o.bare_hex(a.sha), "e" * 64)
    (sc.main / rel).write_text(doc)
    sc.commit()
    with pytest.raises(o.ContractError, match=r"decisions/fam/n-0001/.*submission_sha256 does not match"):
        build_index.build(sc.main, sc.records)


# ---------------------------------------------------------------------------
# Hostile paths
# ---------------------------------------------------------------------------

def test_symlinks_badly_named_and_untracked_files_under_solutions_never_count(sc):
    sc.family("fam")
    a = sc.solution(PID, "ann", "a")
    sc.record(a, ("10", "10.1"), run="gh-10-1")
    folder = sc.main / "problems/fam/solutions/n-0001"
    (folder / "eve").mkdir()
    target = (sc.main / a.path).resolve()
    link = folder / "eve" / f"2026-11-01-{o.sha256_hex(target.read_bytes())[:7]}.json"
    os.symlink(target, link)                                  # committed as git mode 120000
    sc.write(sc.main, "problems/fam/solutions/n-0001/bad name.json", "{}")
    sc.write(sc.main, "problems/fam/solutions/n-9999/eve/2026-11-01-0000000.json", "{}")   # no such instance
    sc.write(sc.main, "problems/fam/solutions/n-0001/.hidden/2026-11-01-0000000.json", "{}")
    sc.commit()
    untracked = sc.solution(PID, "uma", "u")                  # on disk, never committed
    out = build_index.build(sc.main, sc.records)
    lb = json.loads(out["leaderboard.json"])
    (inst,) = lb["instances"]
    assert [r["login"] for r in inst["results"]] == ["ann"]
    assert untracked.path not in out["leaderboard.json"].decode()
