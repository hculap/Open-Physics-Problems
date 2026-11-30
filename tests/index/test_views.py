"""The leaderboard views and the problem list through build(): curation counts, agents, Recent results
and the feed, warm-ups, the self-test switch, drafts, groups, activity and the pending snapshot
(PRD Leaderboard and "How the list is organized"; RULES 5.4.6-7, 7, 9)."""
from __future__ import annotations

import xml.etree.ElementTree as ET

import pytest

import build_index
import oppcore as o

PID = "fam/n-0001"
PEOPLE_KEYS = {"login", "records_held", "records_set", "formalized", "open_resolved", "problems", "verifiers",
               "statements", "bugs", "catalog", "originals", "improvements"}


def _held(sc, pid, login, tag, run, score=("50", "50"), first_seen="2026-11-01T00:00:00Z", **kw):
    sol = sc.solution(pid, login, tag, **kw)
    sc.record(sol, score, run=run, first_seen=first_seen)
    return sol


@pytest.mark.req("R-C-135", "R-A-46", "R-D-257", "R-E-141")
def test_curation_counts_come_from_merged_files_and_drafts_count_for_nothing(sc):
    sc.family("num", proposer="pia", verifier_author="vic")
    sc.family("lean", track="formal", kind="formalize", objective="satisfy", proposer="sol")
    sc.family("draftfam", state="draft", proposer="dan", verifier_author="dan")
    sc.family("selftest", selftest=True, state="draft", proposer="sam", verifier_author="sam")
    sc.catalog("cat-published", added_by="carol")
    sc.catalog("cat-reviewed", state="reviewed", added_by="carol")
    sc.catalog("cat-draft", state="draft", added_by="dora")
    sc.decision("num/n-0001", None, "bug-credit", reason="Reported a verifier bug (index test).", login="bug-hunter")
    sc.decision("draftfam/n-0001", None, "bug-credit", reason="Draft family bug (index test).", login="dan")
    out = sc.build()
    rows = {p["login"]: p for p in out.lb["people"]}
    assert set(rows) == {"pia", "vic", "sol", "carol", "bug-hunter"}
    assert (rows["pia"]["problems"], rows["pia"]["verifiers"], rows["pia"]["statements"]) == (1, 0, 0)
    assert (rows["vic"]["problems"], rows["vic"]["verifiers"]) == (0, 1)
    assert (rows["sol"]["problems"], rows["sol"]["statements"], rows["sol"]["verifiers"]) == (1, 1, 0)
    assert rows["carol"]["catalog"] == 2 and rows["bug-hunter"]["bugs"] == 1
    assert out.problems["counts"]["catalog_published"] == 2


def test_the_reserved_agent_marker_is_never_credited_as_a_login(sc):
    """D-030: `added_by: agent` marks an agent-written draft; a maintainer who publishes it sets a login."""
    sc.catalog("cat-agent", added_by="agent")
    sc.catalog("cat-carol", added_by="carol")
    out = sc.build()
    rows = {p["login"]: p for p in out.lb["people"]}
    assert "agent" not in rows and rows["carol"]["catalog"] == 1
    assert out.problems["counts"]["catalog_published"] == 2


@pytest.mark.req("R-C-136")
def test_agents_view_counts_per_agent_and_model_and_is_self_reported(sc):
    sc.family("fam", min_improvement="1", instances=("n-0001", "n-0002"))
    for iid in ("n-0001", "n-0002"):
        sc.baseline(f"fam/{iid}", recomputed=("100", "100"))
    _held(sc, "fam/n-0001", "ann", "a", "gh-10-1", agent="Agent A", model="model-1")
    _held(sc, "fam/n-0002", "ben", "b", "gh-11-1", agent="Agent A", model="model-2")
    _held(sc, "fam/n-0002", "cat", "c", "gh-12-1", score=("10", "10"), first_seen="2026-11-02T00:00:00Z",
          agent="Agent B", model="model-1")
    out = sc.build()
    assert out.lb["agents"] == [
        {"agent": "Agent A", "model": "model-1", "records_held": 1, "records_set": 1, "formalized": 0,
         "self_reported": True},
        {"agent": "Agent A", "model": "model-2", "records_held": 0, "records_set": 1, "formalized": 0,
         "self_reported": True},
        {"agent": "Agent B", "model": "model-1", "records_held": 1, "records_set": 1, "formalized": 0,
         "self_reported": True}]


@pytest.mark.req("R-C-128", "R-C-129")
def test_views_are_counts_only_with_no_ranking_across_them(sc):
    sc.family("fam", min_improvement="1", instances=("n-0001", "n-0002"), proposer="zed")
    for iid in ("n-0001", "n-0002"):
        sc.baseline(f"fam/{iid}", recomputed=("100", "100"))
    _held(sc, "fam/n-0001", "Zoe", "z1", "gh-10-1")
    _held(sc, "fam/n-0002", "Zoe", "z2", "gh-11-1")
    _held(sc, "fam/n-0001", "amy", "a", "gh-12-1", score=("10", "10"), first_seen="2026-11-02T00:00:00Z")
    out = sc.build()
    people = out.lb["people"]
    assert [p["login"] for p in people] == ["amy", "zed", "Zoe"]       # by login, not by any count
    for p in people:
        assert set(p) == PEOPLE_KEYS
        assert all(isinstance(v, int) and not isinstance(v, bool) for k, v in p.items() if k != "login")
    assert not {"rank", "score", "points", "total", "weight"} & set(out.lb)


@pytest.mark.req("R-C-130")
def test_records_per_family_and_per_instance_derive_from_instances(sc):
    sc.family("fam", min_improvement="1", instances=("n-0001", "n-0002"))
    sc.family("other", min_improvement="1", instances=("n-0001",))
    for pid in ("fam/n-0001", "fam/n-0002", "other/n-0001"):
        sc.baseline(pid, recomputed=("100", "100"))
        _held(sc, pid, "ann", pid.replace("/", "-"), f"gh-{10 + len(pid)}-{pid[-1]}")
    out = sc.build()
    per_instance = {i["id"]: i["record"]["login"] for i in out.lb["instances"] if i["record"]}
    per_family: dict[str, set] = {}
    for i in out.lb["instances"]:
        if i["record"] and i["record"]["login"] == "ann":
            per_family.setdefault(i["family"], set()).add(i["id"])
    assert per_instance == {"fam/n-0001": "ann", "fam/n-0002": "ann", "other/n-0001": "ann"}
    assert {f: len(v) for f, v in per_family.items()} == {"fam": 2, "other": 1}
    assert out.person("ann")["records_held"] == 3


@pytest.mark.req("R-C-131")
def test_a_numerical_records_row_requires_an_accepting_record(sc):
    sc.family("fam", min_improvement="1")
    sc.baseline(PID, recomputed=("100", "100"))
    rej, fail, wait = (sc.solution(PID, x, x) for x in ("rej", "fail", "wait"))
    sc.record(rej, run="gh-10-1", outcome="rejected")
    sc.record(fail, run="gh-11-1", outcome="error")
    out = sc.build()
    assert out.lb["people"] == [] and out.lb["agents"] == [] and out.inst(PID)["record"] is None
    assert {r["login"]: r["status"] for r in out.inst(PID)["results"]} == \
        {"rej": "rejected", "fail": "record-failed", "wait": "awaiting-record"}


@pytest.mark.req("R-C-138")
def test_recent_results_and_the_feed(sc):
    sc.family("fam", min_improvement="1", proposer="pia")
    sc.baseline(PID, recomputed=("100", "100"))
    sc.family("lean", track="formal", kind="formalize", objective="satisfy", review="reviewed")
    a = _held(sc, PID, "ann", "a", "gh-10-1", score=("90", "90"))
    b = _held(sc, PID, "ben", "b", "gh-11-1", score=("80", "80"), first_seen="2026-11-02T00:00:00Z")
    proof = sc.solution("lean/v1", "leo", "l")
    sc.record(proof, None, run="gh-12-1", first_seen="2026-11-03T00:00:00Z")
    sc.decision(PID, b.sha, "revocation", reason="Invalid object (index test).", date="2026-11-21")
    sc.decision("lean/v1", proof.sha, "resolved", reason="Settles the claim (index test).", date="2026-11-22")
    out = sc.build()
    types = {e["type"] for e in out.lb["events"]}
    assert {"record", "formalized", "resolved", "new-problem", "revoked"} <= types
    assert [e["login"] for e in out.events("revoked")] == ["ben"]
    assert sorted(e["id"] for e in out.events("new-problem")) == ["fam", "lean"]
    assert [e["login"] for e in out.events("record")] == ["ann"]
    dates = [e["date"] for e in out.lb["events"]]
    assert dates == sorted(dates, reverse=True)
    root = ET.fromstring(out.raw["feed.xml"])
    ns = {"a": "http://www.w3.org/2005/Atom", "opp": build_index.FEED_NS}
    assert root.find("opp:main_sha", ns).text == out.lb["main_sha"]
    assert root.find("opp:records_sha", ns).text == out.lb["records_sha"]
    assert root.find("a:updated", ns).text == out.lb["generated"]
    terms = [c.get("term") for c in root.iterfind("a:entry/a:category", ns)]
    assert set(terms) == {"record", "formalized", "resolved", "new-problem", "revoked"}
    hrefs = {e.find("a:link", ns).get("href") for e in root.iterfind("a:entry", ns)}
    assert hrefs == {"p/fam/n-0001/", "p/lean/v1/", "p/fam/", "p/lean/"}       # build_site's page paths
    record_ids = [e.find("a:id", ns).text for e in root.iterfind("a:entry", ns)
                  if e.find("a:category", ns).get("term") == "record"]
    (record,) = out.events("record")
    assert record["login"] == "ann" and o.bare_hex(a.sha) in record["id"]
    assert record_ids == ["tag:hculap.github.io,2026-11-30:open-physics-problems:recent-results:record:" + record["id"]]


@pytest.mark.req("R-A-66", "R-C-149")
def test_warmups_are_replayed_for_their_page_and_counted_in_no_ranking(sc):
    sc.family("fam", min_improvement="1", instances=("n-0001", "n-0002"))
    sc.set_instance("fam/n-0002", kind="warmup")
    sc.baseline("fam/n-0002", recomputed=("100", "100"))
    w = _held(sc, "fam/n-0002", "wes", "w", "gh-10-1")
    out = sc.build()
    inst = out.inst("fam/n-0002")
    assert inst["kind"] == "warmup" and inst["record"]["login"] == "wes" and out.result(w)["holds_record"]
    assert out.lb["people"] == [] and out.lb["agents"] == []
    assert [e["login"] for e in out.events("record")] == ["wes"]           # shown in Recent results
    group = next(p["group"] for p in out.problems["problems"] if p["id"] == "fam/n-0002")
    assert group == "warmup"


@pytest.mark.req("R-F-100", "R-F-102")
def test_the_selftest_switch_is_off_by_default_and_includes_the_family_when_on(sc):
    sc.family("selftest", selftest=True, state="draft", min_improvement="1")
    sc.baseline("selftest/n-0001", recomputed=("100", "100"))
    s = _held(sc, "selftest/n-0001", "tess", "t", "gh-10-1")
    off, on = sc.build(), sc.build(include_selftest=True)
    for out in (off, on):        # the page is built either way, flagged, and never listed in problems.json
        inst = out.inst("selftest/n-0001")
        assert inst["selftest"] is True and inst["record"]["login"] == "tess" and out.result(s)["holds_record"]
        assert out.problems["problems"] == [] and out.problems["counts"]["families"] == 0
    assert off.lb["people"] == [] and off.lb["agents"] == [] and off.lb["events"] == []
    assert on.person("tess")["records_held"] == 1 and [e["login"] for e in on.events("record")] == ["tess"]


@pytest.mark.req("R-E-133", "R-D-186")
def test_drafts_stay_out_of_every_list_and_counter(sc):
    sc.family("pub", instances=("n-0001", "n-0002"))
    sc.set_instance("pub/n-0002", state="draft")
    sc.family("unread", state="draft")
    sc.catalog("cat-draft", state="draft")
    for pid in ("pub/n-0002", "unread/n-0001"):
        sc.baseline(pid, recomputed=("100", "100"))
        _held(sc, pid, "dee", pid.replace("/", "-"), f"gh-1{len(pid)}-1")
    out = sc.build(include_selftest=True)
    assert [i["id"] for i in out.lb["instances"]] == ["pub/n-0001"]
    assert [p["id"] for p in out.problems["problems"]] == ["pub/n-0001"]
    assert out.problems["counts"] == {"families": 1, "instances": 1, "catalog_published": 0, "drafts": 3}
    assert out.problems["catalog"] == [] and out.lb["people"] == [] and out.events("new-problem")[0]["id"] == "pub"


@pytest.mark.req("R-A-59", "R-A-62", "R-A-60")
def test_groups_follow_the_kind_and_a_catalog_entry_leaves_the_unverifiable_group_once_live(sc):
    sc.family("obj", kind="object", objective="satisfy")
    sc.family("rec")
    sc.catalog("promo")
    out = sc.build()
    groups = {g["id"]: g for g in out.problems["groups"]}
    assert [g["id"] for g in out.problems["groups"]] == list(o.GROUPS)
    assert (groups["open-object"]["instances"], groups["open-object"]["accepts_submissions"]) == (1, True)
    assert groups["open-unverifiable"]["families"] == 1 and groups["open-unverifiable"]["accepts_submissions"] is False
    obj = next(p for p in out.problems["problems"] if p["family"] == "obj")
    assert (obj["group"], obj["track"], obj["accepts_submissions"]) == ("open-object", "numeric", True)
    sc.family("promo")                                   # a verifier for the catalog entry, published
    out = sc.build()
    groups = {g["id"]: g for g in out.problems["groups"]}
    assert groups["open-unverifiable"]["families"] == 0 and groups["open-record"]["families"] == 2
    assert next(p for p in out.problems["problems"] if p["family"] == "promo")["group"] == "open-record"


@pytest.mark.req("R-A-74")
def test_activity_is_derived_from_results_and_the_recorded_snapshot(sc):
    sc.family("fam", instances=("n-0001", "n-0002", "n-0003", "n-0004"))
    _held(sc, "fam/n-0001", "ann", "a", "gh-10-1")
    rej = sc.solution("fam/n-0002", "ben", "b")
    sc.record(rej, run="gh-11-1", outcome="rejected")
    snapshot = sc.pending(sc.open_pr(9, "cat", "problems/fam/solutions/n-0003/cat/2026-11-05-abcdef0.json",
                                     None, "fam/n-0003", "2026-11-05T00:00:00Z"))
    out = sc.build(pending=snapshot)
    activity = {p["id"]: p["activity"] for p in out.problems["problems"]}
    assert activity == {"fam/n-0001": "has-results", "fam/n-0002": "attempted", "fam/n-0003": "pending-review",
                        "fam/n-0004": "untouched"}
    assert out.lb["pending_snapshot"] == o.sha256_id(snapshot)


@pytest.mark.req("R-C-115", "R-C-31")
def test_a_held_record_is_provisional_while_an_earlier_open_pr_exists(sc):
    sc.family("fam", min_improvement="1", instances=("n-0001", "n-0002"))
    for pid in ("fam/n-0001", "fam/n-0002"):
        sc.baseline(pid, recomputed=("100", "100"))
        _held(sc, pid, "ann", pid[-1], f"gh-1{pid[-1]}-1", first_seen="2026-11-05T00:00:00Z")
    earlier = sc.open_pr(11, "bob", "problems/fam/solutions/n-0001/bob/2026-11-04-1234567.json",
                         "sha256:" + "1" * 64, "fam/n-0001", "2026-11-04T00:00:00Z")
    later = sc.open_pr(12, "cy", "problems/fam/solutions/n-0002/cy/2026-11-06-7654321.json",
                       "sha256:" + "2" * 64, "fam/n-0002", "2026-11-06T00:00:00Z")
    stray = sc.open_pr(13, "dot", "problems/fam/solutions/n-0001/dot/2026-11-01-abcdef1.json",
                       "sha256:" + "3" * 64, "fam/n-0002", "2026-11-01T00:00:00Z")     # problem and path disagree
    snapshot = sc.pending(earlier, later, stray)
    out = sc.build(pending=snapshot)
    one, two = out.inst("fam/n-0001"), out.inst("fam/n-0002")
    assert one["record"]["provisional"] is True and two["record"]["provisional"] is False
    assert one["pending"] == [{"pr": 11, "login": "bob", "earliest_run": "2026-11-04T00:00:00Z",
                               "path": "problems/fam/solutions/n-0001/bob/2026-11-04-1234567.json"}]
    assert [p["pr"] for p in two["pending"]] == [12]
    assert sorted(e["login"] for e in out.events("pending-review")) == ["bob", "cy"]
    assert out.lb["pending_snapshot"] == o.sha256_id(snapshot)
    plain = sc.build()
    assert plain.lb["pending_snapshot"] is None and plain.inst("fam/n-0001")["pending"] == []
    assert plain.inst("fam/n-0001")["record"]["provisional"] is False
