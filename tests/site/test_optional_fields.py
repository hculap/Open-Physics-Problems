"""A published catalog entry that leaves out its optional fields still builds (the D-040 publish
flip). The catalog schema makes `source_kind`, `status_note` and `prize` optional, and every
`status: open` entry has no `status_note`; the templates run under StrictUndefined, so a page that
reads a missing key directly fails the whole build. The fixture adds one such entry to a fresh copy
of the site fixture main and rebuilds through the real index builder. Synthetic test data only."""
from __future__ import annotations

import fixture_data as fd
import oppcore as o
import pytest
import repos
import yaml
from chainbuild import chain
from sitecheck import Doc

CID = "fixture-cat-plain"
ENTRY = (f"# Site test fixture catalog entry: synthetic, with no optional field.\nid: {CID}\n"
         "title: \"Site fixture catalog entry (open, no optional fields)\"\nkind: unverifiable\n"
         "fields: [quantum-mechanics]\nstate: published\nstatus: open\n"
         "summary: \"Synthetic catalog summary for the site tests.\"\n"
         f"sources: [\"{fd.SOURCE}{CID}\"]\nverifiable_slice: \"Synthetic verifiable slice: check a finite case.\"\n"
         "status_checked: \"2026-11-20\"\nadded_by: fixture-curator\n" + "\n".join(fd.PUBLISHED_BY_LINES) + "\n")


@pytest.fixture(scope="module")
def plain(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("optional")
    main, records, _m, _r = fd.make_repos(tmp / "repos")
    doc = yaml.safe_load(ENTRY)
    assert not {"source_kind", "status_note", "prize"} & set(doc) and doc["status"] == "open"
    assert o.validate(doc, "catalog") == []
    (main / "catalog" / f"{CID}.yaml").write_text(ENTRY, encoding="utf-8")
    repos.git(main, "add", "-A")
    repos.git(main, "commit", "-q", "--no-verify", "-m", "test: an open entry with no optional field",
              when="2026-11-21T12:00:00Z")
    return chain(main, records, tmp / "build")


def test_a_published_open_entry_without_status_note_or_source_kind_builds(plain):
    _index, site = plain
    page = f"catalog/{CID}/index.html"
    assert page in site.pages()
    raw = site.text(page)
    assert '<p class="note">' not in raw                # no status note to show
    assert "<li>Source:" not in raw                     # no source kind to show
    assert "Scientific status: open (checked 2026-11-20)" in Doc(raw).text
    assert f'href="../catalog/{CID}/"' in site.text("catalog/index.html")     # its list row


def test_an_entry_with_a_status_note_and_source_kind_still_shows_both(plain):
    _index, site = plain
    raw = site.text("catalog/fixture-cat-open/index.html")
    assert '<p class="note">Synthetic status note.</p>' in raw
    assert "<li>Source: " in raw
