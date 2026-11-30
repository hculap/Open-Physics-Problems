"""The site test inputs: the committed index under tests/site/data/ is schema-valid and fresh.

The index is hand-built test input (tests/site/fixture_data.py), never build_index.py output.
Regenerate it with `uv run tests/site/fixture_data.py` after a fixture or contract change.
"""
from __future__ import annotations

import json

import fixture_data as fd
import oppcore as o
import pytest

SCHEMAS = {"problems.json": "problems-index", "leaderboard.json": "leaderboard", "pending.json": "pending"}


@pytest.mark.parametrize("name,schema", sorted(SCHEMAS.items()))
def test_committed_index_validates_against_its_contract_schema(name, schema):
    doc = o.load_untrusted_json((fd.DATA / name).read_bytes(), 64 * 1024 * 1024)
    assert o.validate(doc, schema) == []


def test_committed_index_is_fresh(rich):
    main, _records, main_sha, records_sha = rich
    fresh = fd.make_index(main, main_sha, records_sha)
    assert sorted(fresh) == sorted(p.name for p in fd.DATA.iterdir())
    for name, data in fresh.items():
        assert (fd.DATA / name).read_bytes() == data, f"{name} is stale: run uv run tests/site/fixture_data.py"


def test_fixture_index_names_the_fixture_commits(rich):
    _main, _records, main_sha, records_sha = rich
    for name in ("problems.json", "leaderboard.json"):
        doc = json.loads((fd.DATA / name).read_bytes())
        assert (doc["main_sha"], doc["records_sha"]) == (main_sha, records_sha)
    lb = json.loads((fd.DATA / "leaderboard.json").read_bytes())
    assert lb["pending_snapshot"] == o.sha256_id((fd.DATA / "pending.json").read_bytes())


def test_fixture_spec_ids_are_those_of_the_fixture_main(rich):
    main = rich[0]
    lb = json.loads((fd.DATA / "leaderboard.json").read_bytes())
    for inst in lb["instances"]:
        assert inst["spec_id"] == o.spec_id(main, inst["id"]), inst["id"]


def test_fixture_overlay_validates_on_main(rich):
    """Every overlay file the contracts cover validates: problems, baselines, catalog, decisions."""
    main = rich[0]
    for fid in fd.FAMILIES:
        o.load_problem(main, fid)
        for inst in o.instances(main, fid):
            o.load_baseline(main, inst.problem_id)
    for p in sorted((main / "catalog").glob("fixture-*.yaml")):
        assert o.validate(o.load_yaml(p), "catalog") == [], p.name
    for p in sorted((main / "decisions").rglob("*.yaml")):
        assert o.validate(o.load_yaml(p), "decision") == [], p
