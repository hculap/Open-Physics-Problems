"""`opp list` and `opp show` on a clone with fixture families (written into the temporary clone only)."""
from __future__ import annotations

import json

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
    # The clone also carries the repository's own families (for example the draft Thomson family);
    # these tests reason about the cli-* fixture families only. Drafts of the repository never
    # show without --drafts, and self-tests never show at all.
    if "--drafts" not in args:
        assert {i for i in ids if not i.startswith("cli-")} == set(), ids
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
    assert "2 problem instance(s). Drafts are hidden; pass --drafts to see them." in text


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
