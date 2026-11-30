"""feed.xml is Atom 1.0 (CONF-12; D-029 as corrected), with tag: ids that need no registered domain and
links that are absolute under the deployed address when one is given (CONF-22, D-032)."""
from __future__ import annotations

import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import build_index
import pytest

PID = "fam/n-0001"
ATOM = "{http://www.w3.org/2005/Atom}"
NS = {"a": "http://www.w3.org/2005/Atom"}
BASE = "https://opp-site.example.invalid/sub/"
REPO = Path(__file__).resolve().parents[2]
TAG = re.compile(r"tag:[a-z0-9.-]+\.[a-z]+,\d{4}(?:-\d{2}(?:-\d{2})?)?:\S+")   # RFC 4151 shape


def _populated(sc) -> None:
    sc.family("fam", min_improvement="1", proposer="pia")
    sc.baseline(PID, recomputed=("100", "100"))
    a = sc.solution(PID, "ann", "a")
    sc.record(a, ("90", "90"), run="gh-10-1")
    b = sc.solution(PID, "ben", "b")
    sc.record(b, ("80", "80"), run="gh-11-1", first_seen="2026-11-02T00:00:00Z", pr=2)
    sc.decision(PID, b.sha, "revocation", reason="Invalid <object> & more (index test).", date="2026-11-21")
    sc.commit()


def _links(root) -> list[str]:
    return [link.get("href") for link in root.iter(f"{ATOM}link")]


@pytest.mark.req("R-C-138")
def test_the_feed_is_atom_with_tag_ids_on_no_unregistered_domain(sc):
    _populated(sc)
    raw = build_index.build(sc.main, sc.records)["feed.xml"]
    assert b"<!DOCTYPE" not in raw and b"<!ENTITY" not in raw
    root = ET.fromstring(raw)
    assert root.tag == f"{ATOM}feed"
    for req in ("id", "title", "updated", "author"):
        assert root.find(f"a:{req}", NS) is not None, req
    entries = root.findall("a:entry", NS)
    assert {e.find("a:category", NS).get("term") for e in entries} == {"record", "revoked", "new-problem"}
    ids = [root.find("a:id", NS).text] + [e.find("a:id", NS).text for e in entries]
    assert all(TAG.fullmatch(i) for i in ids), ids
    assert len(set(ids)) == len(ids)
    for e in entries:
        for req in ("id", "title", "updated", "link", "summary"):
            assert e.find(f"a:{req}", NS) is not None, req
    namespaces = set(re.findall(rb'xmlns(?::\w+)?="([^"]+)"', raw))
    assert namespaces == {b"http://www.w3.org/2005/Atom", build_index.FEED_NS.encode()}
    assert TAG.fullmatch(build_index.FEED_NS)
    text = raw.decode()
    assert "openphysicsproblems.com" not in text and "https://" not in text   # no base given: no absolute URL
    src = (REPO / "tools" / "build_index.py").read_text(encoding="utf-8")
    assert "openphysicsproblems.com" not in src


def test_without_a_base_url_links_are_site_relative_pages(sc):
    _populated(sc)
    root = ET.fromstring(build_index.build(sc.main, sc.records)["feed.xml"])
    links = _links(root)
    assert links[:2] == ["./", "feed.xml"]          # the site root and the feed itself, from /feed.xml
    entry_links = {e.find("a:link", NS).get("href") for e in root.findall("a:entry", NS)}
    assert entry_links == {"p/fam/n-0001/", "p/fam/"}
    assert not [h for h in links if h.startswith("/")], "a root-absolute link breaks under a base path"


@pytest.mark.req("R-C-138")
def test_a_base_url_makes_every_link_absolute_and_changes_nothing_else(sc):
    _populated(sc)
    plain = build_index.build(sc.main, sc.records)
    based = build_index.build(sc.main, sc.records, base_url=BASE.rstrip("/"))   # the final slash is added
    for name in ("problems.json", "leaderboard.json"):
        assert plain[name] == based[name], name
    root, root_plain = ET.fromstring(based["feed.xml"]), ET.fromstring(plain["feed.xml"])
    links = _links(root)
    assert links[:2] == [BASE, BASE + "feed.xml"]
    assert all(h.startswith(BASE) for h in links), links
    assert {h[len(BASE):] for h in links[2:]} == {e for e in _links(root_plain)[2:]}
    ids = [i.text for i in root.iter(f"{ATOM}id")]
    assert ids == [i.text for i in root_plain.iter(f"{ATOM}id")], "ids never depend on the address"
    assert based == build_index.build(sc.main, sc.records, base_url=BASE)           # byte-identical rebuild


@pytest.mark.parametrize("bad", ["", "http://opp.example.invalid/", "https://opp.example.invalid:8443/",
                                 "https://user@opp.example.invalid/", "https://opp.example.invalid/?q=1",
                                 "https://opp.example.invalid/#x", "https://OPP.example.invalid/",
                                 "https://localhost/", "https://opp.example.invalid/a b/",
                                 "https://opp.example.invalid/../x/", "https://opp.example.invalid//x/",
                                 "javascript:alert(1)", "https://opp.example.invalid/\n", "https://-x.invalid/"])
def test_a_bad_base_url_is_refused(sc, bad):
    _populated(sc)
    with pytest.raises(build_index.IndexError_, match=r"--base-url must be https://host\[/path\]/"):
        build_index.build(sc.main, sc.records, base_url=bad)


def test_the_cli_passes_the_base_url_to_the_feed(sc, tmp_path):
    _populated(sc)
    env = {"PATH": "/usr/local/bin:/usr/bin:/bin:" + str(Path.home() / ".local/bin"), "HOME": str(Path.home()),
           "LANG": "C.UTF-8"}
    out = tmp_path / "out"
    p = subprocess.run(["uv", "run", "--quiet", str(REPO / "tools" / "build_index.py"), "--main", str(sc.main),
                        "--records", str(sc.records), "--out", str(out), "--base-url", BASE],
                       capture_output=True, text=True, check=False, timeout=600, env=env)
    assert p.returncode == 0, p.stderr
    assert (out / "feed.xml").read_bytes() == build_index.build(sc.main, sc.records, base_url=BASE)["feed.xml"]
    bad = subprocess.run(["uv", "run", "--quiet", str(REPO / "tools" / "build_index.py"), "--main", str(sc.main),
                          "--records", str(sc.records), "--out", str(tmp_path / "x"), "--base-url",
                          "http://opp.example.invalid/"], capture_output=True, text=True, check=False,
                         timeout=600, env=env)
    assert bad.returncode == 1 and "--base-url must be https://host[/path]/" in bad.stderr
    assert not (tmp_path / "x").exists()
