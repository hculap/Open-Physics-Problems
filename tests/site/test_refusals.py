"""The builder refuses, with one specific message, whenever it cannot render what the index
and main state without saying more than the evidence (fail closed). Every case starts from
the valid fixture and changes one thing.
"""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import build_index
import build_site
import fixture_data as fd
import oppcore as o
import pytest

BuildError = build_site.BuildError


@pytest.fixture()
def plain(rich, tmp_path):
    """A plain copy of the fixture main (no .git, so no HEAD check) and of the index."""
    main = fd.plain_copy(rich[0], tmp_path / "main")
    index = Path(shutil.copytree(fd.DATA, tmp_path / "index"))
    return main, index, tmp_path / "out"


def _edit_json(path: Path, fn) -> None:
    doc = json.loads(path.read_bytes())
    fn(doc)
    path.write_bytes(json.dumps(doc, indent=2, sort_keys=True).encode() + b"\n")


def _refuses(main, index, out, match: str):
    with pytest.raises(BuildError, match=match):
        build_site.build(main, index, out)
    assert not out.exists() or not any(out.iterdir()), "a refused build writes nothing"


def test_the_valid_fixture_builds(plain):
    main, index, out = plain
    files = build_site.build(main, index, out)
    assert "index.html" in files


def test_refuses_without_agents_md(plain):
    main, index, out = plain
    (main / "AGENTS.md").unlink()
    _refuses(main, index, out, r"AGENTS\.md is missing on main: /join\.txt must be byte-identical to it")


def test_refuses_an_index_that_fails_its_schema(plain):
    main, index, out = plain
    _edit_json(index / "leaderboard.json", lambda d: d["instances"][0].pop("results"))
    _refuses(main, index, out, r"index leaderboard\.json does not validate against leaderboard\.schema\.json")


def test_refuses_index_json_that_is_not_json(plain):
    main, index, out = plain
    (index / "problems.json").write_bytes(b'{"contract": "opp-problems/1", "contract": 2}')
    _refuses(main, index, out, r"index problems\.json: ")


def test_refuses_a_pending_snapshot_that_is_not_the_one_the_index_used(plain):
    main, index, out = plain
    doc = json.loads((index / "pending.json").read_bytes())
    doc["fetched_at"] = "2026-11-20T12:31:00Z"
    (index / "pending.json").write_bytes(o.canonical_json(doc))
    _refuses(main, index, out, r"pending\.json is not the snapshot leaderboard\.json was built with")


def test_refuses_a_missing_pending_snapshot_the_index_names(plain):
    main, index, out = plain
    (index / "pending.json").unlink()
    _refuses(main, index, out, r"leaderboard\.json names a pending snapshot, but the index has no pending\.json")


def test_refuses_index_files_from_different_builds(plain):
    main, index, out = plain
    _edit_json(index / "leaderboard.json", lambda d: d.update(records_sha="f" * 40))
    _refuses(main, index, out, r"problems\.json and leaderboard\.json name different records_sha")


def test_refuses_an_index_built_from_another_specification(plain):
    main, index, out = plain
    v = main / "problems/fixture-alpha/verifier.py"
    v.write_bytes(v.read_bytes() + b"# changed after the index was built\n")
    _refuses(main, index, out, r"fixture-alpha/a-0001: the index spec_id sha256:[0-9a-f]{64} is not the spec_id of main")


def test_refuses_an_index_built_from_another_main_commit(rich, tmp_path):
    main, index = rich[0], Path(shutil.copytree(fd.DATA, tmp_path / "index"))
    for name in ("problems.json", "leaderboard.json"):
        _edit_json(index / name, lambda d: d.update(main_sha="e" * 40))
    _refuses(main, index, tmp_path / "out", rf"the index was built from main {'e' * 40}, but --main is at {rich[2]}")


def test_refuses_a_git_checkout_whose_head_cannot_be_read(plain):
    main, index, out = plain
    (main / ".git").mkdir()
    _refuses(main, index, out, r"is a git checkout, but its HEAD cannot be read")


def test_refuses_a_literature_claim_without_its_decision(plain):
    main, index, out = plain
    alice = o.bare_hex(fd.sub("alice", "fixture-alpha/a-0001"))
    (main / f"decisions/fixture-alpha/a-0001/{alice}.yaml").unlink()
    _refuses(main, index, out, r"fixture-alpha/a-0001: the index says literature confirmed for sha256:[0-9a-f]{64}")


def test_refuses_a_literature_decision_scoped_to_another_path(plain):
    main, index, out = plain
    alice = o.bare_hex(fd.sub("alice", "fixture-alpha/a-0001"))
    p = main / f"decisions/fixture-alpha/a-0001/{alice}.yaml"
    doc = o.load_yaml(p)
    doc["entries"][0]["path"] = "problems/fixture-alpha/solutions/a-0001/zed/2026-11-12-26ee5b0.json"
    p.write_text(json.dumps(doc))
    _refuses(main, index, out, r"fixture-alpha/a-0001: the index says literature confirmed for")


def test_refuses_a_resolved_claim_without_its_decision(plain):
    main, index, out = plain
    (main / "decisions/fixture-delta/d-0001/instance.yaml").unlink()
    _refuses(main, index, out, r"fixture-delta/d-0001: the index says resolved, but main has no resolved decision")


def test_refuses_a_decision_file_bound_to_another_submission(plain):
    main, index, out = plain
    alice = o.bare_hex(fd.sub("alice", "fixture-alpha/a-0001"))
    p = main / f"decisions/fixture-alpha/a-0001/{alice}.yaml"
    doc = o.load_yaml(p)
    doc["submission_sha256"] = "sha256:" + "a" * 64
    p.write_text(json.dumps(doc))
    _refuses(main, index, out, r"its problem or submission does not match its path \(RULES 3\.3\)")


def test_refuses_a_published_entry_without_a_source_link(plain):
    main, index, out = plain
    p = main / "problems/fixture-delta/problem.yaml"
    text = p.read_text()
    text = text.replace(f"Synthetic site test source, not a scientific reference: {fd.SOURCE}fixture-delta (fixture).",
                        "Synthetic site test source with no link.")
    p.write_text(text)
    lb = json.loads((index / "leaderboard.json").read_bytes())
    listed = next(i["spec_id"] for i in lb["instances"] if i["id"] == "fixture-delta/d-0001")
    assert o.spec_id(main, "fixture-delta/d-0001") == listed, "references are not hashed: only gate 7 can refuse"
    _refuses(main, index, out, r"problems/fixture-delta: a published entry needs a source link \(launch gate 7\)")


def test_refuses_a_listed_problem_that_is_a_draft_on_main(plain):
    main, index, out = plain
    p = main / "problems/fixture-delta/problem.yaml"
    p.write_text(fd.as_draft(p.read_text()))
    _refuses(main, index, out, r"problems\.json lists fixture-delta/d-0001, which is a draft or self-test on main")


def test_refuses_a_bound_value_that_is_markup_not_decimal_text(plain):
    """RULES 1.6: a bound's value is exact decimal text, so marked-up text never reaches a page."""
    main, index, out = plain
    p = main / "problems/fixture-alpha/problem.yaml"
    text = p.read_text()
    assert "\nbound:" not in text and "\nproposer:" in text
    p.write_text(text.replace("\nproposer:", '\nbound:\n  kind: lower\n  value: "<b>1.5</b>"\n'
                              '  source: "https://example.invalid/site-fixture/bound"\nproposer:', 1))
    _refuses(main, index, out, r"problems/fixture-alpha/problem\.yaml: bound: ")


def test_refuses_a_listed_problem_missing_on_main(plain):
    main, index, out = plain
    shutil.rmtree(main / "problems/fixture-delta")
    _refuses(main, index, out, r"problems\.json lists fixture-delta/d-0001, which is not on main")


def test_refuses_a_selftest_flag_main_does_not_carry(plain):
    main, index, out = plain

    def flag(d):
        next(i for i in d["instances"] if i["id"] == "fixture-alpha/a-0002")["selftest"] = True
    _edit_json(index / "leaderboard.json", flag)
    _refuses(main, index, out, r"leaderboard\.json marks fixture-alpha/a-0002 as a self-test; main does not")


@pytest.mark.parametrize("name,where,message", [
    ("problems.json", "problems", r"problems\.json: bad problem id 'fixture-alpha/\.\./\.\./etc'"),
    ("leaderboard.json", "instances", r"leaderboard\.json: bad instance id 'fixture-alpha/\.\./\.\./etc'"),
])
def test_refuses_a_hostile_id_before_it_becomes_a_path(plain, name, where, message):
    main, index, out = plain

    def hostile(d):
        d[where][0]["id"] = "fixture-alpha/../../etc"
    _edit_json(index / name, hostile)
    _refuses(main, index, out, message)


def test_refuses_a_symlinked_statement(plain):
    main, index, out = plain
    st = main / "problems/fixture-delta/statement.md"
    st.unlink()
    os.symlink("/etc/hostname", st)
    _refuses(main, index, out, r"problems/fixture-delta/statement\.md: symbolic links are not read")


def test_refuses_a_feed_with_entity_declarations(plain):
    main, index, out = plain
    (index / "feed.xml").write_bytes(b'<?xml version="1.0"?><!DOCTYPE feed [<!ENTITY x "y">]>'
                                     b'<feed xmlns="http://www.w3.org/2005/Atom"><id>tag:e.invalid,2026:x</id>'
                                     b"<title>&x;</title><updated>2026-11-20T00:00:00Z</updated>"
                                     b"<author><name>a</name></author></feed>")
    _refuses(main, index, out, r"feed\.xml: DOCTYPE and entity declarations are not allowed")


@pytest.mark.S4
@pytest.mark.req("R-F-98")
def test_refuses_a_feed_that_links_a_selftest_page(plain):
    """The fixture events written by build_index's own Atom writer, self-test record included."""
    main, index, out = plain
    lb = json.loads((index / "leaderboard.json").read_bytes())
    assert any(e["id"].startswith("selftest/") for e in lb["events"])
    (index / "feed.xml").write_bytes(build_index._feed(lb["generated"], lb["main_sha"], lb["records_sha"],
                                                       lb["events"]))
    _refuses(main, index, out, r"feed\.xml names the self-test family selftest: a self-test page is never linked")


RSS_2 = (b'<?xml version="1.0" encoding="utf-8"?>\n<rss version="2.0"><channel><title>t</title>'
         b"<link>https://example.invalid/opp-site/</link><description>d</description>"
         b"<item><title>x</title></item></channel></rss>\n")


@pytest.mark.req("R-D-23")
@pytest.mark.parametrize("data", [b"<html><body>not a feed</body></html>", RSS_2,
                                  b'<feed xmlns="http://www.w3.org/2005/Atom/"><id>x</id></feed>'],
                         ids=["html", "rss-2.0", "wrong-namespace"])
def test_refuses_a_feed_that_is_not_atom(plain, data):
    """CONF-12: Atom 1.0, as build_index writes it, is the one frozen format; RSS 2.0 is refused."""
    main, index, out = plain
    (index / "feed.xml").write_bytes(data)
    _refuses(main, index, out, r"feed\.xml is not an Atom 1\.0 feed \(the index writes Atom only\)")


def _atom(entry: bytes, author: bool = True, link: bytes = b"") -> bytes:
    return (b'<feed xmlns="http://www.w3.org/2005/Atom"><id>tag:e.invalid,2026:x</id><title>t</title>'
            b"<updated>2026-11-20T00:00:00Z</updated>" + (b"<author><name>a</name></author>" if author else b"")
            + link + entry + b"</feed>")


@pytest.mark.parametrize("data,match", [
    (_atom(b"<entry><title>x</title><updated>2026-11-20T00:00:00Z</updated></entry>"),
     r"Atom <entry> lacks <id>"),
    (_atom(b"<entry><id>tag:e.invalid,2026:y</id><title>x</title><updated>2026-11-20T00:00:00Z</updated></entry>",
           author=False), r"Atom needs an <author> on the feed or on every entry"),
    (_atom(b"", link=b'<link rel="alternate"/>'), r"an Atom <link> lacks href"),
])
def test_refuses_an_incomplete_atom_feed(plain, data, match):
    main, index, out = plain
    (index / "feed.xml").write_bytes(data)
    _refuses(main, index, out, r"feed\.xml: " + match)


@pytest.mark.S4
@pytest.mark.parametrize("base,href,match", [
    (None, "https://example.invalid/opp-site/p/fixture-alpha/", r"which is not relative \(no --base-url was given\)"),
    ("https://second.invalid/", "https://example.invalid/opp-site/p/fixture-alpha/",
     r"which is not under --base-url https://second\.invalid/"),
    (None, "/p/fixture-alpha/", r"which is not relative"),
])
def test_refuses_a_feed_built_for_another_address(plain, base, href, match):
    """CONF-22: the index and the site are built with the same --base-url; a feed whose links point
    elsewhere is refused instead of being published."""
    main, index, out = plain
    (index / "feed.xml").write_bytes(_atom(b"", link=f'<link rel="alternate" href="{href}"/>'.encode()))
    with pytest.raises(BuildError, match=r"feed\.xml links .*" + match):
        build_site.build(main, index, out, base_url=base)


@pytest.mark.S4
def test_refuses_a_feed_link_to_a_page_that_is_not_built(plain):
    main, index, out = plain
    entry = (b"<entry><id>tag:e.invalid,2026:y</id><title>x</title><updated>2026-11-20T00:00:00Z</updated>"
             b'<link rel="alternate" href="p/fixture-alpha/a-9999/"/></entry>')
    (index / "feed.xml").write_bytes(_atom(entry))
    _refuses(main, index, out, r"feed\.xml: link 'p/fixture-alpha/a-9999/' does not resolve")


def test_refuses_a_non_empty_output_directory(plain):
    main, index, out = plain
    out.mkdir()
    (out / "keep.txt").write_text("not ours")
    with pytest.raises(BuildError, match=r"must be absent or an empty directory"):
        build_site.build(main, index, out)
    assert (out / "keep.txt").read_text() == "not ours"


BAD_BASE_URLS = ["javascript:alert(1)", "https://example.invalid/?q=1", "ftp://example.invalid/",
                 "https://user@example.invalid/", "http://example.invalid/", "", "https://example.invalid:8443/",
                 "https://example.invalid/#x", "https://Example.invalid/", "https://localhost/",
                 "https://example.invalid/a b/", "https://example.invalid/../x/", "https://example.invalid//x/",
                 "https://example.invalid/\n", "//example.invalid/", "https://-x.invalid/",
                 # D-039 (e): IP-address hosts (every spelling a browser reads as one), userinfo,
                 # query and fragment
                 "https://192.168.1.1/", "https://127.1/", "https://10.0.0.1/sub/", "https://1.2.3.0x4/",
                 "https://[::1]/", "https://0x7f000001/", "https://user:secret@example.invalid/",
                 "https://example.invalid@evil.example/", "https://example.invalid?q", "https://example.invalid#x"]


@pytest.mark.req("R-D-05")
@pytest.mark.parametrize("url", BAD_BASE_URLS)
def test_refuses_a_bad_base_url(plain, url):
    """D-032: the deployed address is https://host[/path]/ and nothing else."""
    main, index, out = plain
    with pytest.raises(BuildError, match=r"--base-url must be https://host\[/path\]/"):
        build_site.build(main, index, out, base_url=url)
    assert not out.exists()


@pytest.mark.parametrize("url", BAD_BASE_URLS + ["https://example.invalid/opp-site", "https://a.b.example/x/y/",
                                                 "https://opp-x.netlify.app", "https://123.example.invalid/"])
def test_the_site_and_the_index_accept_the_same_base_urls(url):
    """build_site and build_index validate --base-url by one rule (each carries a copy)."""
    def run(fn, err):
        try:
            return fn(url)
        except err:
            return "refused"
    assert run(build_site.normalize_base_url, BuildError) == run(build_index.normalize_base_url, build_index.IndexError_)
    if url.startswith("https://") and "refused" != run(build_site.normalize_base_url, BuildError):
        assert build_site.normalize_base_url(url).endswith("/")


def test_cli_reports_one_message_and_exit_1(plain, capsys):
    main, index, out = plain
    (main / "AGENTS.md").unlink()
    code = build_site.main(["--main", str(main), "--index", str(index), "--out", str(out)])
    assert code == 1
    err = capsys.readouterr().err
    assert err.startswith("build_site: AGENTS.md is missing on main")
    assert not out.exists()
