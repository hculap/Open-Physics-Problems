"""tools/dev/catalog_check.py on synthetic catalogs: the schema rows (R-B-178..190, R-A-190,
R-D-224/226, R-E-169/170), the folder layout and ids (R-B-75), source URLs, hostile files, the
online check through an injected `status` function, and the command line in a subprocess.
test_live_* in test_catalog_entries.py requests the real sources."""
from __future__ import annotations

import datetime as _dt
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from catalog_helpers import CATALOG, TODAY, cc, entry, o, run_check, run_cli, write  # noqa: E402

REQUIRED = ["id", "title", "kind", "fields", "state", "status", "summary", "sources", "verifiable_slice",
            "status_checked", "added_by"]


def one_error(rep, needle: str) -> str:
    hits = [e for e in rep.errors if needle in e]
    assert hits, f"no error containing {needle!r} in {rep.errors}"
    return hits[0]


# ---------------------------------------------------------------------------
# Schema rows
# ---------------------------------------------------------------------------

@pytest.mark.req("R-B-178", "R-B-179", "R-B-180", "R-B-181", "R-B-182", "R-B-184", "R-B-185", "R-B-186",
                 "R-B-188", "R-B-189", "R-B-190")
def test_valid_entry_passes(tmp_path):
    write(tmp_path, "example-entry.yaml", entry())
    rep = run_check(tmp_path)
    assert rep.errors == []
    assert list(rep.entries) == ["example-entry.yaml"]
    assert rep.oks == ["catalog/example-entry.yaml: valid (draft, open, 1 sources)"]


@pytest.mark.req("R-A-190", "R-D-224", "R-D-226", "R-E-169")
@pytest.mark.parametrize("field", REQUIRED)
def test_every_required_field_is_required(tmp_path, field):
    write(tmp_path, "example-entry.yaml", entry(**{field: None}))
    rep = run_check(tmp_path)
    assert rep.entries == {}
    one_error(rep, f"schema: <root>: '{field}' is a required property")


@pytest.mark.req("R-D-224")
def test_a_draft_needs_a_source(tmp_path):
    write(tmp_path, "example-entry.yaml", entry(sources=[]))
    one_error(run_check(tmp_path), "schema: sources: [] should be non-empty")


@pytest.mark.req("R-B-178")
@pytest.mark.parametrize("bad", ["Example", "example_entry", "-example", "example entry", "a" * 82, ""])
def test_id_must_be_a_slug(tmp_path, bad):
    write(tmp_path, "example-entry.yaml", entry(id=bad))
    one_error(run_check(tmp_path), "schema: id:")


@pytest.mark.req("R-B-178", "R-B-75")
def test_id_must_equal_the_file_name(tmp_path):
    write(tmp_path, "example-entry.yaml", entry(cid="other-entry"))
    rep = run_check(tmp_path)
    assert one_error(rep, "does not match the file name") == \
        "catalog/example-entry.yaml: id 'other-entry' does not match the file name"
    assert rep.entries == {}


@pytest.mark.req("R-B-179")
@pytest.mark.parametrize("bad", ["", "ab", 7])
def test_title_must_be_a_non_empty_string(tmp_path, bad):
    write(tmp_path, "example-entry.yaml", entry(title=bad))
    one_error(run_check(tmp_path), "schema: title:")


@pytest.mark.req("R-B-180")
@pytest.mark.parametrize("bad", ["record", "Unverifiable", "open"])
def test_kind_is_always_unverifiable(tmp_path, bad):
    write(tmp_path, "example-entry.yaml", entry(kind=bad))
    one_error(run_check(tmp_path), "schema: kind: 'unverifiable' was expected")


@pytest.mark.req("R-B-181")
@pytest.mark.parametrize("bad,where", [([], "schema: fields: [] should be non-empty"),
                                       (["astrology"], "schema: fields/0:"),
                                       (["cosmology", "cosmology"], "schema: fields: ['cosmology', 'cosmology'] has non-unique"),
                                       ("cosmology", "schema: fields: 'cosmology' is not of type 'array'")])
def test_fields_are_known_field_slugs(tmp_path, bad, where):
    write(tmp_path, "example-entry.yaml", entry(fields=bad))
    one_error(run_check(tmp_path), where)


@pytest.mark.req("R-B-181")
def test_every_field_slug_of_the_contract_is_accepted(tmp_path):
    slugs = o.schema("problem")["$defs"]["field"]["enum"]
    write(tmp_path, "example-entry.yaml", entry(fields=slugs))
    assert run_check(tmp_path).errors == []


@pytest.mark.req("R-B-182", "R-E-169")
@pytest.mark.parametrize("state", ["draft", "published", "reviewed"])
def test_publication_states_accepted(tmp_path, state):
    # publication state is a reviewer's call, never the check's (RULES 6, catalog route)
    # a published entry carries the record of who published it (RULES 1.3, D-040 b)
    published_by = {"login": "opp-maintainer", "decision": "D-040", "read_by_person": False,
                    "agent_check": "docs/build/evidence/content-check/fixture.yaml"}
    write(tmp_path, "example-entry.yaml", entry(state=state, **({"published_by": published_by}
                                                                if state == "published" else {})))
    assert run_check(tmp_path).errors == []


@pytest.mark.req("R-B-182", "R-E-169")
@pytest.mark.parametrize("bad", ["final", "Draft", "", 3])
def test_publication_state_enum(tmp_path, bad):
    write(tmp_path, "example-entry.yaml", entry(state=bad))
    one_error(run_check(tmp_path), "schema: state:")


@pytest.mark.req("R-B-184", "R-E-170")
@pytest.mark.parametrize("status", ["open", "claimed-resolution", "resolved", "needs-refresh"])
def test_scientific_statuses_accepted(tmp_path, status):
    write(tmp_path, "example-entry.yaml", entry(status=status, status_note="Why the status is what it is."))
    assert run_check(tmp_path).errors == []


@pytest.mark.req("R-B-184", "R-E-170")
@pytest.mark.parametrize("bad", ["solved", "claimed resolution", "Open"])
def test_scientific_status_enum(tmp_path, bad):
    write(tmp_path, "example-entry.yaml", entry(status=bad))
    one_error(run_check(tmp_path), "schema: status:")


@pytest.mark.req("R-E-170")
@pytest.mark.parametrize("status", ["claimed-resolution", "resolved", "needs-refresh"])
def test_a_non_open_status_needs_a_note(tmp_path, status):
    write(tmp_path, "example-entry.yaml", entry(status=status, status_note="   "))
    assert one_error(run_check(tmp_path), "status_note") == \
        f"catalog/example-entry.yaml: status {status} needs a status_note that says why"


@pytest.mark.req("R-B-185")
def test_status_note_is_a_string_or_null(tmp_path):
    write(tmp_path, "a-entry.yaml", entry(cid="a-entry", status_note="A note."))
    write(tmp_path, "b-entry.yaml", entry(cid="b-entry"))
    write(tmp_path, "c-entry.yaml", entry(cid="c-entry", status_note=12))
    rep = run_check(tmp_path)
    assert sorted(rep.entries) == ["a-entry.yaml", "b-entry.yaml"]
    one_error(rep, "catalog/c-entry.yaml: schema: status_note: 12 is not of type 'string', 'null'")


@pytest.mark.req("R-B-186")
@pytest.mark.parametrize("bad", ["", "too short", ["a list"]])
def test_summary_must_be_a_non_empty_string(tmp_path, bad):
    write(tmp_path, "example-entry.yaml", entry(summary=bad))
    one_error(run_check(tmp_path), "schema: summary:")


@pytest.mark.req("R-B-188")
@pytest.mark.parametrize("bad", ["", "none", 3])
def test_verifiable_slice_is_a_description(tmp_path, bad):
    write(tmp_path, "example-entry.yaml", entry(verifiable_slice=bad))
    one_error(run_check(tmp_path), "schema: verifiable_slice:")


@pytest.mark.req("R-B-189")
@pytest.mark.parametrize("bad", ["30/11/2026", "2026-02-30", "2026-11-30T10:00:00", "yesterday"])
def test_status_checked_is_an_iso_date(tmp_path, bad):
    write(tmp_path, "example-entry.yaml", entry(status_checked=bad))
    one_error(run_check(tmp_path), "schema: status_checked:")


@pytest.mark.req("R-B-189")
def test_status_checked_from_an_unquoted_yaml_date(tmp_path):
    text = write(tmp_path, "example-entry.yaml", entry()).read_text(encoding="utf-8")
    text = text.replace("status_checked: '2026-11-30'", "status_checked: 2026-11-30")
    assert "status_checked: 2026-11-30\n" in text
    write(tmp_path, "example-entry.yaml", text)
    assert run_check(tmp_path).errors == []


@pytest.mark.req("R-B-189")
def test_status_checked_may_not_be_in_the_future(tmp_path):
    write(tmp_path, "a-entry.yaml", entry(cid="a-entry", status_checked="2026-12-01"))   # tomorrow: time zones
    write(tmp_path, "b-entry.yaml", entry(cid="b-entry", status_checked="2026-12-02"))
    rep = run_check(tmp_path, today=TODAY)
    assert list(rep.entries) == ["a-entry.yaml"]
    assert rep.errors == ["catalog/b-entry.yaml: status_checked 2026-12-02 is in the future"]


@pytest.mark.req("R-B-190")
@pytest.mark.parametrize("login", ["agent", "octocat", "a-b-c", "A1"])
def test_added_by_accepts_github_logins(tmp_path, login):
    write(tmp_path, "example-entry.yaml", entry(added_by=login))
    assert run_check(tmp_path).errors == []


@pytest.mark.req("R-B-190")
@pytest.mark.parametrize("bad", ["-agent", "agent-", "a--b", "two words", "x" * 40, "", "<login>"])
def test_added_by_must_be_a_github_login(tmp_path, bad):
    write(tmp_path, "example-entry.yaml", entry(added_by=bad))
    assert run_check(tmp_path).errors == ["catalog/example-entry.yaml: added_by must be a GitHub login"]


@pytest.mark.req("R-A-190")
def test_unknown_fields_are_rejected(tmp_path):
    write(tmp_path, "example-entry.yaml", entry(scientific_status="open"))
    one_error(run_check(tmp_path), "Additional properties are not allowed ('scientific_status' was unexpected)")


# ---------------------------------------------------------------------------
# Ids and layout (R-B-75)
# ---------------------------------------------------------------------------

@pytest.mark.req("R-B-75", "R-B-178")
def test_ids_are_unique(tmp_path):
    write(tmp_path, "first.yaml", entry(cid="first"))
    write(tmp_path, "second.yaml", entry(cid="first"))
    rep = run_check(tmp_path)
    assert "id 'first' is used by 2 entries: catalog/first.yaml, catalog/second.yaml" in rep.errors
    assert "catalog/second.yaml: id 'first' does not match the file name" in rep.errors


@pytest.mark.req("R-B-75")
def test_readme_is_the_only_other_file(tmp_path):
    write(tmp_path, "example-entry.yaml", entry())
    write(tmp_path, "README.md", "# notes\n")
    write(tmp_path, "notes.txt", "x")
    write(tmp_path, "Upper.yaml", entry(cid="upper"))
    write(tmp_path, "other.yml", entry(cid="other"))
    write(tmp_path, ".hidden.yaml", entry(cid="hidden"))
    (tmp_path / "sub").mkdir()
    rep = run_check(tmp_path)
    assert list(rep.entries) == ["example-entry.yaml"]
    msg = "a catalog file must be catalog/<id>.yaml with a lowercase slug id"
    assert sorted(rep.errors) == sorted([
        f"catalog/.hidden.yaml: {msg}", f"catalog/Upper.yaml: {msg}", f"catalog/notes.txt: {msg}",
        f"catalog/other.yml: {msg}", "catalog/sub: folders are not allowed in catalog/"])


@pytest.mark.req("R-B-75")
def test_symbolic_links_are_refused(tmp_path):
    outside = write(tmp_path / "elsewhere", "target.yaml", entry(cid="linked"))
    cat = tmp_path / "catalog"
    cat.mkdir()
    (cat / "linked.yaml").symlink_to(outside)
    (cat / "README.md").symlink_to(outside)
    rep = run_check(cat)
    assert rep.entries == {}
    assert sorted(rep.errors) == ["catalog/README.md: symbolic links are not allowed in catalog/",
                                  "catalog/linked.yaml: symbolic links are not allowed in catalog/"]


def test_a_fifo_is_refused_without_blocking(tmp_path):
    os.mkfifo(tmp_path / "pipe-entry.yaml")
    rep = run_check(tmp_path)
    assert rep.errors == ["catalog/pipe-entry.yaml: not a regular file"]


def test_a_missing_or_linked_catalog_folder_is_an_error(tmp_path):
    rep = run_check(tmp_path / "absent")
    assert rep.errors == [f"{tmp_path / 'absent'}: cannot read the catalog folder (No such file or directory)"]
    (tmp_path / "real").mkdir()
    (tmp_path / "link").symlink_to(tmp_path / "real")
    rep = run_check(tmp_path / "link")
    assert rep.errors == [f"{tmp_path / 'link'}: the catalog must be a folder, not a link or a file"]


# ---------------------------------------------------------------------------
# Sources
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("url", [
    "https://arxiv.org/abs/2002.03233v2",
    "https://google-deepmind.github.io/formal-conjectures/src/FormalConjectures/OpenQuantumProblems/%C2%AB13%C2%BB/",
    "https://www.codetables.de/QECC.php?q=4&n=20&k=2",
    "https://github.com/o/r/blob/main/F.lean#L36",
    "https://example.org:8443/x",
])
def test_well_formed_https_sources(url):
    assert cc.url_problem(url) is None


@pytest.mark.parametrize("url,why", [
    ("http://example.org/x", "a source must use https"),
    ("javascript:alert(1)", "a source must use https"),
    ("ftp://example.org/x", "a source must use https"),
    ("https://localhost/x", "a source must name a dotted host name"),
    ("https://a..b/x", "a source must name a dotted host name"),
    ("https://.example.org/x", "a source must name a dotted host name"),
    ("https:///x", "a source must name a dotted host name"),
    ("https://exa_mple.org/x", "a source must name a dotted host name"),
    ("https://user:pw@example.org/x", "a source must not carry user information"),
    ("https://example.org@evil.org/x", "a source must not carry user information"),
    ("https://example.org:99999/x", "a source is not a parseable URL"),
    ("https://example.org:0/x", "a source names port 0"),
    ("https://exämple.org/x", "a source must be ASCII (percent-encode other characters)"),
    ("https://example.org/a b", "a source contains whitespace or a control character"),
    ("https://example.org/\x7f", "a source contains whitespace or a control character"),
    ("https://example.org/" + "a" * 2000, "a source is longer than 2000 characters"),
    (7, "a source must be a string"),
])
def test_malformed_sources(url, why):
    assert cc.url_problem(url) == why


@pytest.mark.req("R-D-224")
def test_entry_sources_are_checked_and_not_repeated(tmp_path):
    write(tmp_path, "a-entry.yaml", entry(cid="a-entry", sources=["https://example.org/x", "https://localhost/y"]))
    write(tmp_path, "b-entry.yaml", entry(cid="b-entry", sources=["https://example.org/x", "https://example.org/x"]))
    write(tmp_path, "c-entry.yaml", entry(cid="c-entry", sources=["https://user@example.org/x"]))
    rep = run_check(tmp_path)
    assert rep.entries == {}
    assert sorted(rep.errors) == [
        "catalog/a-entry.yaml: a source must name a dotted host name: 'https://localhost/y'",
        "catalog/b-entry.yaml: the source 'https://example.org/x' is listed twice",
        "catalog/c-entry.yaml: a source must not carry user information: 'https://user@example.org/x'",
    ]


@pytest.mark.parametrize("url", ["https://example.org/x y", "http://example.org/x", "HTTPS://example.org/x"])
def test_schema_rejects_non_https_and_whitespace(tmp_path, url):
    write(tmp_path, "example-entry.yaml", entry(sources=[url]))
    one_error(run_check(tmp_path), "schema: sources/0:")


# ---------------------------------------------------------------------------
# Hostile files: one line each, never an exception
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("data,needle", [
    (b"id: a\nid: b\n", "duplicate YAML key 'id'"),
    (b"id: &x a\ntitle: *x\n", "YAML anchors are not allowed"),
    (b"id: a\nscore: 1.5\n", "YAML floats are not allowed"),
    (b"\xff\xfe\x00id", "not valid UTF-8"),
    (b"\xef\xbb\xbfid: a\n", "byte order mark not allowed"),
    (b"id: \"a\\u202eb\"\n", "control, bidirectional-override or surrogate character"),
    (b"id: [unclosed\n", "not valid YAML"),
    (b"!!python/object/apply:os.system ['true']\n", "not valid YAML"),
    (b"[" * 100_000 + b"]" * 100_000, "YAML nested too deeply"),
    (b"- just\n- a list\n", "schema: <root>:"),
    (b"", "schema: <root>: None is not of type 'object'"),
])
def test_hostile_entry_files(tmp_path, data, needle):
    write(tmp_path, "hostile.yaml", data)
    rep = run_check(tmp_path)
    assert rep.entries == {}
    assert len(rep.errors) >= 1
    assert all(e.startswith("catalog/hostile.yaml: ") and "\n" not in e for e in rep.errors)
    one_error(rep, needle)


def test_oversized_entry_is_refused_before_parsing(tmp_path):
    write(tmp_path, "big-entry.yaml", b"summary: '" + b"x" * (cc.MAX_ENTRY_BYTES + 10) + b"'\n")
    rep = run_check(tmp_path)
    assert rep.errors == [f"catalog/big-entry.yaml: file is {cc.MAX_ENTRY_BYTES + 22} bytes; "
                          f"the limit is {cc.MAX_ENTRY_BYTES}"]


def test_hostile_file_names_are_shown_escaped(tmp_path):
    write(tmp_path, "bad\x1b[31mname.yaml", entry())
    rep = run_check(tmp_path)
    assert rep.errors == ["catalog/bad\\x1b[31mname.yaml: a catalog file must be catalog/<id>.yaml "
                          "with a lowercase slug id"]


# ---------------------------------------------------------------------------
# --online through an injected status function
# ---------------------------------------------------------------------------

def answers(table: dict):
    calls: list[str] = []

    def status(url: str):
        calls.append(url)
        out = table[url]
        if isinstance(out, list):
            out = out.pop(0)
        if isinstance(out, Exception):
            raise out
        return out
    return status, calls


@pytest.mark.req("R-B-187")
def test_online_two_and_three_hundreds_resolve():
    entries = {"a.yaml": entry(sources=["https://e.org/ok", "https://e.org/moved"]),
               "b.yaml": entry(sources=["https://e.org/ok", "https://e.org/gone", "https://e.org/down"])}
    status, calls = answers({"https://e.org/ok": (200, None),
                             "https://e.org/moved": (301, "https://e.org/new"),
                             "https://e.org/gone": (404, None),
                             "https://e.org/down": cc.FetchError("could not request https://e.org/down: timed out")})
    probes = cc.check_online(entries, status, sleep=lambda s: None)
    assert [(p.url, p.status, p.ok) for p in probes] == [
        ("https://e.org/down", None, False), ("https://e.org/gone", 404, False),
        ("https://e.org/moved", 301, True), ("https://e.org/ok", 200, True)]
    assert sorted(calls) == sorted(set(calls)), "each distinct source is requested once"
    assert probes[2].line() == "ok    301 https://e.org/moved (Location: https://e.org/new)"
    assert probes[0].line() == "FAIL  --- https://e.org/down (could not request https://e.org/down: timed out)"


def test_online_retries_rate_limits_and_server_errors():
    slept: list[float] = []
    status, calls = answers({"https://e.org/a": [(503, None), (200, None)],
                             "https://e.org/b": [(429, None), (429, None), (429, None)],
                             "https://e.org/c": [(404, None)]})
    entries = {"x.yaml": entry(sources=["https://e.org/a", "https://e.org/b", "https://e.org/c"])}
    probes = cc.check_online(entries, status, sleep=slept.append)
    assert [(p.url, p.status, p.ok) for p in probes] == [
        ("https://e.org/a", 200, True), ("https://e.org/b", 429, False), ("https://e.org/c", 404, False)]
    assert calls == ["https://e.org/a"] * 2 + ["https://e.org/b"] * 3 + ["https://e.org/c"]
    assert slept == [5.0, 5.0, 20.0]


def test_http_status_refuses_without_requesting():
    with pytest.raises(cc.FetchError, match="^a source must use https$"):
        cc.http_status("http://example.org/")
    for host in ("10.0.0.1", "127.0.0.1", "169.254.169.254", "192.168.1.1"):
        with pytest.raises(cc.FetchError, match=f"^refusing {host}: it resolves to a non-public address$"):
            cc.http_status(f"https://{host}/latest/meta-data/")


def test_markdown_table():
    probes = [cc.Probe("https://e.org/a", 200, "", True), cc.Probe("https://e.org/b", None, "x", False)]
    assert cc.markdown_table(probes, _dt.date(2026, 11, 30)).splitlines() == [
        "Requested on 2026-11-30 (UTC) by `uv run tools/dev/catalog_check.py --online --markdown`.", "",
        "| HTTP status | URL |", "| --- | --- |", "| 200 | https://e.org/a |", "| error | https://e.org/b |"]


# ---------------------------------------------------------------------------
# Command line (subprocess, minimal environment)
# ---------------------------------------------------------------------------

@pytest.mark.req("R-B-75", "R-A-86")
def test_cli_passes_on_the_committed_catalog():
    r = run_cli()
    assert r.returncode == 0, r.stdout + r.stderr
    n = len([p for p in CATALOG.glob("*.yaml")])
    assert r.stderr.strip().splitlines()[-1] == f"CATALOG: {n} entries valid, 0 errors"
    assert all(line.startswith("ok    catalog/") for line in r.stdout.splitlines())


def test_cli_fails_on_a_bad_catalog_with_one_line_per_error(tmp_path):
    write(tmp_path, "good-entry.yaml", entry(cid="good-entry"))
    write(tmp_path, "bad-entry.yaml", entry(cid="bad-entry", sources=["https://user@example.org/x"]))
    write(tmp_path, "nested.yaml", b"[" * 100_000)
    r = run_cli("--catalog", str(tmp_path))
    assert r.returncode == 1
    assert "Traceback" not in r.stdout + r.stderr
    errors = [line for line in r.stdout.splitlines() if line.startswith("ERROR ")]
    assert errors == ["ERROR catalog/bad-entry.yaml: a source must not carry user information: "
                      "'https://user@example.org/x'",
                      "ERROR catalog/nested.yaml: YAML nested too deeply"]
    assert "ok    catalog/good-entry.yaml: valid (draft, open, 1 sources)" in r.stdout
    assert r.stderr.strip().splitlines()[-1] == "CATALOG: 1 entries valid, 2 errors"


def test_cli_usage_errors():
    r = run_cli("--markdown")
    assert r.returncode == 2
    assert "--markdown needs --online" in r.stderr
