"""The launch shape: nothing published yet, only the self-test (thomson and selftest are both
`state: draft` on main at first). Built from the Step 0 main plus AGENTS.md and a path policy
only, with an index that lists no problem, no catalog entry and one of the two self-test
instances (n-0002), so n-0004 is on main with no leaderboard entry. Every empty-state branch of the templates renders, and the self-test pages exist
but nothing links them.
"""
from __future__ import annotations

import json
from pathlib import Path

import build_site
import fixture_data as fd
import oppcore as o
import pytest
import repos
from sitecheck import Site, local_refs, target


def _launch_main(tmp: Path) -> tuple[Path, str, str]:
    main, _records, _sha, records_sha = repos.make_repos(tmp, "v1")
    (main / "AGENTS.md").write_bytes(fd.AGENTS_MD.encode("utf-8"))
    (main / "contracts").mkdir(exist_ok=True)
    (main / "contracts/path-policy.yaml").write_text(fd.PATH_POLICY)
    repos.git(main, "add", "-A")
    repos.git(main, "commit", "-q", "--no-verify", "-m", "test: launch-shape overlay", when=fd.OVERLAY_COMMITTED)
    return main, repos.git(main, "rev-parse", "HEAD").decode().strip(), records_sha


def _launch_index(main: Path, main_sha: str, records_sha: str, pending: bool) -> dict[str, bytes]:
    selftest = [i for i in fd._selftest(main) if i["id"] == "selftest/n-0002"]
    groups = [{"id": gid, "title": title, "families": 0, "instances": 0,
               "accepts_submissions": gid != "open-unverifiable"} for gid, title in o.GROUPS.items()]
    problems = {"contract": "opp-problems/1", "generated": repos.records_time("v1"), "main_sha": main_sha,
                "records_sha": records_sha,
                "counts": {"families": 0, "instances": 0, "catalog_published": 0, "drafts": 0},
                "groups": groups, "problems": [], "catalog": []}
    snapshot = (fd.STEP0 / "pending.json").read_bytes() if pending else None
    lb = {"contract": "opp-index/1", "generated": repos.records_time("v1"), "main_sha": main_sha,
          "records_sha": records_sha, "pending_snapshot": o.sha256_id(snapshot) if snapshot else None,
          "people": [], "agents": [], "instances": selftest, "events": []}
    feed = fd.FEED.split("<item>")[0] + "</channel>\n</rss>\n"   # the fixture feed with no item
    files = {"problems.json": fd._dump(problems), "leaderboard.json": fd._dump(lb), "feed.xml": feed.encode()}
    if snapshot:
        files["pending.json"] = snapshot
    for name, schema in (("problems.json", "problems-index"), ("leaderboard.json", "leaderboard")):
        assert o.validate(json.loads(files[name]), schema) == [], name
    return files


@pytest.fixture(scope="module")
def launch(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("launch")
    main, main_sha, records_sha = _launch_main(tmp / "repos")
    index = fd.write_index(_launch_index(main, main_sha, records_sha, pending=True), tmp / "index")
    out = tmp / "out"
    return main, index, Site(out, build_site.build(main, index, out, base_url="https://example.invalid/launch/"))


@pytest.mark.S4
def test_launch_shape_builds_and_links_resolve(launch):
    _main, _index, site = launch
    for page, ref in local_refs(site):
        rel, _frag = target(page, ref)
        assert rel in site.files, (page, ref)
    assert site.files["join.txt"] == fd.AGENTS_MD.encode("utf-8")


@pytest.mark.S4
def test_launch_shape_shows_empty_states_and_zero_counts(launch):
    _main, _index, site = launch
    problems = site.doc("problems/index.html")
    assert 'data-count="families">0<' in problems.raw and 'data-count="instances">0<' in problems.raw
    assert problems.raw.count("No published entries in this group yet.") == 6
    assert "No results yet." in site.doc("leaderboard/index.html").text
    assert "No open solution pull requests." in site.doc("pending/index.html").text
    assert not [p for p in site.files if p.startswith("p/") and not p.startswith("p/selftest/")]
    assert [p for p in site.files if p.startswith("bundles/")] == ["bundles/selftest.zip"]


@pytest.mark.S4
@pytest.mark.req("R-F-97", "R-F-98")
def test_launch_shape_builds_every_selftest_page_and_links_none(launch):
    main, _index, site = launch
    for inst in o.instances(main, "selftest"):
        rel = f"p/selftest/{inst.id}/index.html"
        assert rel in site.files, rel
        assert 'name="robots" content="noindex"' in site.text(rel)
    assert [i.id for i in o.instances(main, "selftest")] == ["n-0002", "n-0004"]
    # n-0004 is on main without a leaderboard entry: its page says so plainly.
    n4 = site.doc("p/selftest/n-0004/index.html")
    assert "No results yet." in n4.text and "No record set on the platform yet." in n4.text
    assert "[98.995, 98.996] by early" in site.doc("p/selftest/n-0002/index.html").text
    for page, ref in local_refs(site):
        if not page.startswith("p/selftest/"):
            assert not target(page, ref)[0].startswith("p/selftest/"), (page, ref)


def test_launch_shape_without_pending_snapshot_needs_the_repository_name(launch, tmp_path):
    """With nothing published and no pending.json the index names no repository: the build
    refuses rather than guess where issue and file links point (reported to the lead)."""
    main, _index, _site = launch
    main_sha = repos.git(main, "rev-parse", "HEAD").decode().strip()
    lb = json.loads((_index / "leaderboard.json").read_bytes())
    index = fd.write_index(_launch_index(main, main_sha, lb["records_sha"], pending=False), tmp_path / "index")
    with pytest.raises(build_site.BuildError, match=r"cannot tell the GitHub repository: the index has no "
                                                    r"pending\.json and no GitHub report_url"):
        build_site.build(main, index, tmp_path / "out")
