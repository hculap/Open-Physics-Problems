"""`opp list` and `opp show` on a clone with fixture families (written into the temporary clone only)."""
from __future__ import annotations

import json
from pathlib import Path

import oppcore as o
import pytest
from cli_helpers import (
    SELFTEST,
    add_formal_family,
    add_numeric_family,
    base_env,
    commit_all,
    make_clone,
    o,
    opp,
    write_index,
)
from tls_site import Server, https_env, make_certificates

RECORD = {"login": "ada", "score": {"lo": "0.5", "hi": "0.5000000001"}, "provisional": False,
          "first_seen": "2026-11-01T00:00:00Z"}
VISIBLE = {"cli-demo/n-0002", "cli-qi/n-0004"}
DRAFTS = {"cli-demo/n-0003", "cli-draft/n-0002", "cli-formal-draft/v1"}


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    root = tmp_path_factory.mktemp("list")
    clone = make_clone(root / "clone")
    add_numeric_family(clone, "cli-demo", state="published",
                       instances=(("n-0002", 2, "published"), ("n-0003", 3, "draft")))
    add_numeric_family(clone, "cli-qi", state="published", fields=("quantum-information",), kind="object",
                       instances=(("n-0004", 4, "published"),))
    add_numeric_family(clone, "cli-draft", state="draft")
    add_formal_family(clone, "cli-formal-draft", selftest=False, state="draft")
    add_formal_family(clone, "cli-formal-self", selftest=True)
    commit_all(clone, "test: add fixture families")
    index = root / "problems.json"
    write_index(index, clone, {"cli-demo/n-0002": RECORD, "cli-qi/n-0004": None})
    return clone, index, base_env(root)


def listed(world, *args) -> set[str]:
    clone, _, env = world
    r = opp(clone, "list", "--json", *args, env=env)
    assert r.returncode == 0, r.stderr
    ids = {p["id"] for p in json.loads(r.stdout)["problems"]}
    # The clone also carries the repository's own families; these tests reason about the cli-* fixture
    # families only. Without --drafts a repository problem shows only if its family is published (D-040)
    # and the instance itself is not a draft; self-tests never show at all.
    if "--drafts" not in args:
        for i in ids - {i for i in ids if i.startswith("cli-")}:
            prob = o.load_problem(clone, i.split("/")[0])
            inst = next((x for x in prob.get("instances") or [] if x["id"] == i.split("/")[1]), {})
            assert prob["state"] == "published" and inst.get("state", "published") != "draft", i
    assert not any(i.startswith("selftest/") for i in ids), ids
    return {i for i in ids if i.startswith("cli-")}


@pytest.mark.req("R-D-105")
def test_list_is_grouped_and_hides_drafts_and_self_tests(world):
    clone, _, env = world
    assert listed(world) == VISIBLE
    r = opp(clone, "list", env=env)
    assert r.returncode == 0, r.stderr
    text = r.stdout
    assert "selftest" not in text and "cli-formal-self" not in text
    record_at, object_at = text.index("\nOpen \u00b7 record\n"), text.index("\nOpen \u00b7 object\n")
    assert record_at < text.index("cli-demo/n-0002") < object_at < text.index("cli-qi/n-0004")
    # the count covers every listed instance: the two cli-* fixtures and the repository's published ones
    every = json.loads(opp(clone, "list", "--json", env=env).stdout)["problems"]
    assert f"{len(every)} problem instance(s). Drafts are hidden; pass --drafts to see them." in text


def test_drafts_appear_only_with_the_flag_and_self_tests_never(world):
    assert listed(world, "--drafts") == VISIBLE | DRAFTS
    clone, _, env = world
    r = opp(clone, "list", "--drafts", env=env)
    assert "[draft, not open for submissions]" in r.stdout
    assert "cli-formal-self" not in r.stdout and "selftest/" not in r.stdout


@pytest.mark.req("R-A-50", "R-D-108", "R-D-109", "R-D-110")
def test_list_filters_by_kind_field_and_track(world):
    assert listed(world, "--kind", "record", "--field", "quantum-information") == set()
    assert listed(world, "--kind", "object", "--field", "quantum-information") == {"cli-qi/n-0004"}
    assert listed(world, "--kind", "record") == {"cli-demo/n-0002"}
    assert listed(world, "--field", "electromagnetism", "--drafts") == {"cli-demo/n-0002", "cli-demo/n-0003",
                                                                      "cli-draft/n-0002"}
    assert listed(world, "--track", "formal", "--drafts") == {"cli-formal-draft/v1"}
    assert listed(world, "--track", "numeric") == VISIBLE
    assert listed(world, "--kind", "warmup", "--drafts") == {"cli-formal-draft/v1"}


# One published fixture family per kind (PRD L750: record, object, theorem, formalize, warmup).
KIND_IDS = {"record": "cli-k-record/n-0002", "object": "cli-k-object/n-0004", "theorem": "cli-k-theorem/v1",
            "formalize": "cli-k-formalize/v1", "warmup": "cli-k-warmup/v1"}


@pytest.fixture(scope="module")
def kinds(tmp_path_factory):
    root = tmp_path_factory.mktemp("kinds")
    clone = make_clone(root / "clone")
    add_numeric_family(clone, "cli-k-record", state="published", kind="record")
    add_numeric_family(clone, "cli-k-object", state="published", kind="object", instances=(("n-0004", 4, "published"),))
    for kind in ("theorem", "formalize", "warmup"):
        add_formal_family(clone, f"cli-k-{kind}", selftest=False, state="published", kind=kind)
    commit_all(clone, "test: one published fixture family per kind")
    for kind, pid in KIND_IDS.items():
        assert o.get_instance(clone, pid).kind == kind, pid
    return clone, base_env(root)


@pytest.mark.req("R-D-108")
@pytest.mark.parametrize("kind", list(KIND_IDS))
def test_list_kind_shows_only_problems_of_that_kind(kinds, kind):
    clone, env = kinds
    r = opp(clone, "list", "--json", "--kind", kind, env=env)
    assert r.returncode == 0, r.stderr
    rows = json.loads(r.stdout)["problems"]
    assert rows and all(p["kind"] == kind for p in rows), rows       # the repository's own problems too
    assert {p["id"] for p in rows if p["id"].startswith("cli-k-")} == {KIND_IDS[kind]}
    every = json.loads(opp(clone, "list", "--json", env=env).stdout)["problems"]
    assert {p["id"] for p in rows} == {p["id"] for p in every if p["kind"] == kind}   # none left out either
    text = opp(clone, "list", "--kind", kind, env=env).stdout
    assert {pid for pid in KIND_IDS.values() if pid in text} == {KIND_IDS[kind]}, text


@pytest.mark.req("R-D-111")
def test_list_open_means_accepts_submissions_now(world):
    # R-D-111 leaves --open undefined; here it means "accepts submissions" (problems.json field).
    assert listed(world, "--open", "--drafts") == VISIBLE


@pytest.mark.req("R-D-106", "R-D-107")
def test_list_shows_the_baseline_and_the_current_record_from_the_index(world):
    clone, index, env = world
    r = opp(clone, "list", "--index", str(index), env=env)
    assert r.returncode == 0, r.stderr
    printed = {n: o.load_yaml(SELFTEST / "baselines" / f"n-{n:04d}.yaml")["published"]["value"] for n in (2, 4)}
    demo = next(line for line in r.stdout.splitlines() if "cli-demo/n-0002" in line)
    assert f"baseline: {printed[2]}" in demo and "record: [0.5, 0.5000000001] by ada" in demo
    qi = next(line for line in r.stdout.splitlines() if "cli-qi/n-0004" in line)
    assert f"baseline: {printed[4]}" in qi and "record: none yet" in qi
    r = opp(clone, "list", "--json", "--index", str(index), env=env)
    rows = {p["id"]: p for p in json.loads(r.stdout)["problems"]}
    entries = {p["id"]: p for p in json.loads(index.read_text())["problems"]}
    assert rows["cli-demo/n-0002"]["record"] == entries["cli-demo/n-0002"]["record"] == RECORD
    assert rows["cli-demo/n-0002"]["baseline"]["value"] == printed[2]
    # Without an index the record is not invented.
    r = opp(clone, "list", env=env)
    assert "Records: not shown (no index)" in r.stdout and "record: n/a" in r.stdout


@pytest.mark.req("R-D-113", "R-D-114", "R-D-115", "R-D-116", "R-D-112")
def test_show_prints_parameters_spec_id_record_paths_and_statement(world):
    clone, index, env = world
    entry = {p["id"]: p for p in json.loads(index.read_text())["problems"]}["cli-demo/n-0002"]
    r = opp(clone, "show", "cli-demo/n-0002", "--index", str(index), "--json", env=env)
    assert r.returncode == 0, r.stderr
    doc = json.loads(r.stdout)
    (info,) = doc["instances"]
    assert info["params"] == {"n": 2}
    assert info["spec_id"] == entry["spec_id"] == o.spec_id(clone, "cli-demo/n-0002")
    assert info["record"] == entry["record"]
    for rel in info["files"].values():
        assert (clone / rel).exists() or rel.endswith("/solutions/n-0002"), rel
    assert info["files"]["verifier"] == "problems/cli-demo/verifier.py"
    assert doc["statement"] == (clone / "problems/cli-demo/statement.md").read_text()
    r = opp(clone, "show", "cli-demo/n-0002", "--index", str(index), env=env)
    for line in ('parameters: {"n": 2}', f"spec_id: {entry['spec_id']}",
                 "current record: [0.5, 0.5000000001] by ada", "  verifier: problems/cli-demo/verifier.py",
                 "  baseline: problems/cli-demo/baselines/n-0002.yaml", "# CLI test fixture cli-demo"):
        assert line in r.stdout, line


def test_show_family_lists_every_instance(world):
    clone, _, env = world
    r = opp(clone, "show", "cli-demo", "--json", env=env)
    assert [i["id"] for i in json.loads(r.stdout)["instances"]] == ["cli-demo/n-0002", "cli-demo/n-0003"]


@pytest.mark.parametrize("bad,words", [
    ("../etc", "bad problem id"), ("cli-demo/../x", "bad problem id"), ("nope/n-0002", "unknown problem family"),
    ("cli-demo/n-9999", "unknown instance cli-demo/n-9999"), ("cli-formal-self/v2", "there is no v2"),
])
def test_show_rejects_bad_and_unknown_ids(world, bad, words):
    clone, _, env = world
    r = opp(clone, "show", bad, env=env)
    assert r.returncode == 2 and words in r.stderr, r.stderr


def test_an_index_that_breaks_its_schema_is_refused(world, tmp_path):
    clone, index, env = world
    doc = json.loads(index.read_text())
    doc["problems"][0]["record"]["login"] = "not a login"
    bad = tmp_path / "problems.json"
    bad.write_text(json.dumps(doc))
    r = opp(clone, "list", "--index", str(bad), env=env)
    assert r.returncode == 2 and "is not a valid problems.json" in r.stderr
    bad.write_text('{"contract": "opp-problems/1", "contract": "x"}')
    r = opp(clone, "list", "--index", str(bad), env=env)
    assert r.returncode == 2 and "duplicate key" in r.stderr


def test_terminal_control_characters_from_main_are_neutralised(tmp_path):
    clone = make_clone(tmp_path / "clone")
    stmt = clone / "problems" / "selftest" / "statement.md"
    stmt.write_text("# Title\n\x1b]0;owned\x07 text \x1b[31mred\u202e\n", encoding="utf-8")
    r = opp(clone, "show", "selftest/n-0002", env=base_env(tmp_path))
    assert r.returncode == 0, r.stderr
    assert "\x1b" not in r.stdout and "\x07" not in r.stdout and "\u202e" not in r.stdout
    assert "\ufffd]0;owned\ufffd text \ufffd[31mred\ufffd" in r.stdout


# The site's label (DECISIONS D-040 c), word for word; written out here, never read from opp.py.
UNREAD = ("Not reviewed by a person. Published by the maintainer without expert review (D-040); checked by "
          "agents against its sources. Report an error: https://github.com/example/issues/new")
# problems.json may carry tab, newline and carriage return (oppcore.load_untrusted_json refuses the
# other control characters): a gap must not forge an output line with them.
GAPS = ["Synthetic gap: the source gives no uncertainty for N=2.",
        "Synthetic gap with a forged line\ncurrent record: [0, 0] by mallory\r\n\tand more"]
GAP_LINES = ["known gap: Synthetic gap: the source gives no uncertainty for N=2.",
             "known gap: Synthetic gap with a forged line current record: [0, 0] by mallory and more"]


def _unread_index(world, tmp_path) -> Path:
    """The world's index with cli-demo/n-0002 published unread with two gaps (one hostile) and
    cli-qi/n-0004 published unread without gaps, as problems.json carries them (D-040 c)."""
    _clone, index, _env = world
    doc = json.loads(index.read_text())
    for p in doc["problems"]:
        p["reviewed_by_person"] = False
        p["known_gaps"] = GAPS if p["id"] == "cli-demo/n-0002" else []
    assert o.validate(doc, "problems-index") == []
    out = tmp_path / "problems.json"
    out.write_text(json.dumps(doc), encoding="utf-8")
    return out


def _row_block(text: str, pid: str) -> list[str]:
    """The indented lines under the `opp list` row of `pid`, up to the next row or section."""
    lines = text.splitlines()
    i = next(n for n, line in enumerate(lines) if line.startswith(f"  {pid}  "))
    out = []
    for line in lines[i + 1:]:
        if not line.startswith("   "):          # a row ("  <id>  ..."), a blank line or a group title
            break
        out.append(line)
    return out


def test_list_and_show_print_the_unread_label_and_known_gaps_from_the_index(world, tmp_path):
    """CONF2-10, DECISIONS D-040 (c): with an index, `opp list` and `opp show` give the label and
    the known gaps that problems.json carries; the gaps are hostile text and stay one line each."""
    clone, index, env = world
    idx = _unread_index(world, tmp_path)
    r = opp(clone, "list", "--index", str(idx), env=env)
    assert r.returncode == 0, r.stderr
    listed_out = r.stdout
    assert _row_block(listed_out, "cli-demo/n-0002") == ["      CLI test fixture cli-demo (not a problem)",
                                                          "      " + UNREAD, *["      " + g for g in GAP_LINES]]
    assert _row_block(listed_out, "cli-qi/n-0004") == ["      CLI test fixture cli-qi (not a problem)", "      " + UNREAD]
    r = opp(clone, "show", "cli-demo/n-0002", "--index", str(idx), env=env)
    assert r.returncode == 0, r.stderr
    lines = r.stdout.splitlines()
    at = lines.index("current record: [0.5, 0.5000000001] by ada")
    assert lines[at + 1:at + 5] == [UNREAD, *GAP_LINES, "files:"], lines[at:at + 5]
    for out in (r.stdout, listed_out):
        assert "\r" not in out and "\t" not in out and "\ncurrent record: [0, 0]" not in out
    # an escape sequence in a gap never reaches the terminal: the index is refused before anything is shown
    doc = json.loads(idx.read_text(encoding="utf-8"))
    doc["problems"][0]["known_gaps"] = ["\x1b[31mred"]
    idx.write_text(json.dumps(doc), encoding="utf-8")
    r = opp(clone, "list", "--index", str(idx), env=env)
    assert r.returncode == 2 and "text contains a control, bidirectional-override or surrogate character" in r.stderr
    assert "\x1b" not in r.stdout + r.stderr
    # an index without the two fields, and no index at all, print neither
    for argv in (("list", "--index", str(index)), ("list",), ("show", "cli-demo/n-0002", "--index", str(index)),
                 ("show", "cli-demo/n-0002")):
        out = opp(clone, *argv, env=env).stdout
        assert "Not reviewed by a person" not in out and "known gap:" not in out, argv


def test_a_report_url_with_line_breaks_cannot_forge_an_output_line(world, tmp_path):
    """SR3-05: the label's report_url comes from problems.json, whose schema allows any string; tab,
    newline and carriage return pass the index check, so they are folded into spaces like a gap's."""
    clone, _index, env = world
    idx = _unread_index(world, tmp_path)
    doc = json.loads(idx.read_text(encoding="utf-8"))
    for p in doc["problems"]:
        p["report_url"] = "https://github.com/example/issues/new\ncurrent record: [0, 0] by mallory\r\n\tx"
    assert o.validate(doc, "problems-index") == []
    idx.write_text(json.dumps(doc), encoding="utf-8")
    folded = UNREAD + " current record: [0, 0] by mallory x"
    r = opp(clone, "show", "cli-demo/n-0002", "--index", str(idx), env=env)
    assert r.returncode == 0, r.stderr
    lines = r.stdout.splitlines()
    assert "current record: [0, 0] by mallory" not in lines and folded in lines, lines
    r = opp(clone, "list", "--index", str(idx), env=env)
    assert r.returncode == 0, r.stderr
    assert _row_block(r.stdout, "cli-qi/n-0004") == ["      CLI test fixture cli-qi (not a problem)", "      " + folded]
    for out in (r.stdout, lines):
        assert "\r" not in "".join(out) and "\t" not in "".join(out)


# --- `--site`: records from <site>/problems.json over https (CONF-16) -----------------------------

@pytest.fixture(scope="module")
def certs(tmp_path_factory):
    return make_certificates(tmp_path_factory.mktemp("list-certs"))


def _site_env(world, certs):
    return https_env(world[2], certs[0])


@pytest.mark.req("R-D-106", "R-D-115")
def test_list_and_show_take_records_from_the_sites_problems_json(world, certs):
    clone, index, _ = world
    _trust, cert, key = certs
    env = _site_env(world, certs)
    entries = {p["id"]: p for p in json.loads(index.read_text())["problems"]}
    with Server(cert, key, routes={"/problems.json": (200, {"Content-Type": "application/json"},
                                                      index.read_bytes())}) as srv:
        r = opp(clone, "list", "--site", srv.url + "/", env=env)
        assert r.returncode == 0, r.stderr
        demo = next(line for line in r.stdout.splitlines() if "cli-demo/n-0002" in line)
        assert "record: [0.5, 0.5000000001] by ada" in demo
        assert "record: none yet" in next(line for line in r.stdout.splitlines() if "cli-qi/n-0004" in line)
        assert "Records: not shown" not in r.stdout
        r = opp(clone, "show", "cli-demo/n-0002", "--site", srv.url, "--json", env=env)
        assert r.returncode == 0, r.stderr
        (info,) = json.loads(r.stdout)["instances"]
        assert info["record"] == entries["cli-demo/n-0002"]["record"] == RECORD
        r = opp(clone, "show", "cli-demo/n-0003", "--site", srv.url, env=env)
        assert r.returncode == 0 and "current record: not in the index" in r.stdout
        assert srv.requests == ["/problems.json"] * 3


def _bad_index(index) -> bytes:
    doc = json.loads(index.read_text())
    doc["problems"][0]["record"]["login"] = "not a login"
    return json.dumps(doc).encode()


@pytest.mark.req("R-D-115")
@pytest.mark.parametrize("answer,words", [
    (lambda index: (200, {}, _bad_index(index)), "/problems.json is not a valid problems.json"),
    (lambda index: (200, {}, b'{"contract": "opp-problems/1", "contract": "x"}'), "duplicate key"),
    (lambda index: (200, {}, b"<html>not json</html>"), "/problems.json: "),
    (lambda index: (404, {}, b"no"), "/problems.json answered HTTP 404"),
    (lambda index: (301, {"Location": "http://127.0.0.1:9/problems.json"}, b""),
     "/problems.json answered HTTP 301, a redirect to http://127.0.0.1:9/problems.json; opp does not follow it"),
    (lambda index: (200, {"Content-Length": "50000001"}, b"{}"),
     "is 50000001 bytes, more than the 50000000-byte limit"),
], ids=["breaks-schema", "duplicate-key", "not-json", "http-404", "redirect", "too-large"])
def test_a_bad_site_index_is_refused_and_no_record_is_shown(world, certs, answer, words):
    clone, index, _ = world
    _trust, cert, key = certs
    env = _site_env(world, certs)
    with Server(cert, key, routes={"/problems.json": answer(index)}) as srv:
        for argv in (("list",), ("show", "cli-demo/n-0002")):
            r = opp(clone, *argv, "--site", srv.url, env=env)
            assert r.returncode == 2, r.stdout + r.stderr
            assert words in r.stderr, r.stderr
            assert "by ada" not in r.stdout and "record:" not in r.stdout, r.stdout


def test_the_site_for_records_must_be_https_and_is_never_mixed_with_an_index_file(world, certs):
    clone, index, _ = world
    env = _site_env(world, certs)
    r = opp(clone, "list", "--site", "http://127.0.0.1:9/", env=env)
    assert r.returncode == 2
    assert "--site must be an https URL, not 'http://127.0.0.1:9/': opp downloads over https only" in r.stderr
    r = opp(clone, "list", "--site", "https://user@127.0.0.1:9/", env=env)
    assert r.returncode == 2 and "must name a host, with no user information, query or fragment" in r.stderr
    r = opp(clone, "show", "cli-demo/n-0002", "--site", "https://127.0.0.1:9/", "--index", str(index), env=env)
    assert r.returncode == 2 and "argument --index: not allowed with argument --site" in r.stderr
