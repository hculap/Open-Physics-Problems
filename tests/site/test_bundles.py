"""Bundles (PRD "Downloads"): one deterministic zip per family at /bundles/<family>.zip."""
from __future__ import annotations

import json
import zipfile
from io import BytesIO

import build_site
import fixture_data as fd
import pytest

LB = json.loads((fd.DATA / "leaderboard.json").read_bytes())


def _zip(site, fam: str) -> zipfile.ZipFile:
    return zipfile.ZipFile(BytesIO(site.files[f"bundles/{fam}.zip"]))


@pytest.mark.req("R-D-89")
def test_one_bundle_per_published_family_at_its_route(built):
    bundles = sorted(p for p in built.files if p.startswith("bundles/"))
    assert bundles == ["bundles/fixture-alpha.zip", "bundles/fixture-beta.zip", "bundles/fixture-delta.zip",
                       "bundles/selftest.zip"]
    assert "bundles/fixture-gamma.zip" not in built.files, "a draft family has no bundle"


@pytest.mark.req("R-D-91", "R-D-92", "R-D-93", "R-D-95", "R-D-98")
def test_numeric_bundle_contents(built, rich):
    z = _zip(built, "fixture-alpha")
    names = z.namelist()
    assert names == sorted(names)
    assert set(names) == {f"fixture-alpha/{n}" for n in (
        "statement.md", "problem.yaml", "verifier.py", "schema.json", "records.json",
        "baselines/a-0001.yaml", "baselines/a-0002.yaml", "baselines/a-0004.yaml", "baselines/a-0006.yaml",
        "baselines/a-0001-config.txt", "starter/draw.py", "starter/example.json")}
    for n in ("statement.md", "problem.yaml", "verifier.py", "baselines/a-0001.yaml", "starter/draw.py"):
        assert z.read(f"fixture-alpha/{n}") == (rich[0] / "problems/fixture-alpha" / n).read_bytes(), n


@pytest.mark.req("R-D-93", "R-D-98")
def test_formal_bundle_has_the_challenge_and_an_empty_starter_folder_where_there_is_none(built):
    beta = _zip(built, "fixture-beta").namelist()
    assert "fixture-beta/Challenge.lean" in beta and "fixture-beta/verifier.py" not in beta
    assert "fixture-beta/starter/Solution.lean" in beta
    delta = _zip(built, "fixture-delta")
    assert "fixture-delta/starter/" in delta.namelist()
    assert delta.getinfo("fixture-delta/starter/").is_dir()


@pytest.mark.req("R-D-96")
def test_no_configuration_whose_baseline_says_redistributed_false(built, rich):
    names = _zip(built, "fixture-alpha").namelist()
    assert "fixture-alpha/starter/a-0004-reference.txt" not in names
    assert (rich[0] / "problems/fixture-alpha/starter/a-0004-reference.txt").is_file(), "the file is on main"
    base = build_site.o.load_baseline(rich[0], "fixture-alpha/a-0004")
    assert base["reference_config"]["redistributed"] is False
    for n in names:
        assert build_site.o.sha256_id(_zip(built, "fixture-alpha").read(n)) != base["reference_config"]["sha256"], n
    assert "fixture-alpha/starter/.hidden" not in names


@pytest.mark.req("R-D-97")
def test_bundle_records_match_the_index_of_the_same_build(built):
    recs = json.loads(_zip(built, "fixture-alpha").read("fixture-alpha/records.json"))
    lb = {i["id"]: i for i in LB["instances"]}
    assert [i["id"] for i in recs["instances"]] == ["fixture-alpha/a-0001", "fixture-alpha/a-0002",
                                                    "fixture-alpha/a-0003", "fixture-alpha/a-0004",
                                                    "fixture-alpha/a-0006"]
    for i in recs["instances"]:
        assert i["record"] == lb[i["id"]]["record"] and i["spec_id"] == lb[i["id"]]["spec_id"]
    assert (recs["main_sha"], recs["records_sha"]) == (LB["main_sha"], LB["records_sha"])


def test_bundles_are_byte_identical_across_builds(built, rich, tmp_path):
    again = build_site.build(rich[0], fd.DATA, tmp_path / "again", base_url="https://other.invalid/")
    for rel, data in built.files.items():
        if rel.startswith("bundles/"):
            assert again[rel] == data, rel
            for info in zipfile.ZipFile(BytesIO(data)).infolist():
                assert info.date_time == (1980, 1, 1, 0, 0, 0), (rel, info.filename)


@pytest.mark.req("R-D-94")
def test_a_numeric_bundle_has_the_schema_and_a_formal_one_the_pinned_environment_instead(built, rich):
    for fam in ("fixture-alpha", "fixture-delta"):                 # numeric
        names = set(_zip(built, fam).namelist())
        assert f"{fam}/schema.json" in names and not [n for n in names if "/formal/" in n], fam
    z = _zip(built, "fixture-beta")                                   # formal
    names = set(z.namelist())
    assert "fixture-beta/schema.json" not in names and "fixture-beta/verifier.py" not in names
    for rel in build_site.o.FORMAL_ENV_FILES:
        assert z.read(f"fixture-beta/{rel}") == (rich[0] / rel).read_bytes(), rel


def test_a_formal_bundle_without_the_pinned_environment_is_a_build_error(rich, tmp_path):
    main = fd.plain_copy(rich[0], tmp_path / "main")
    (main / "formal" / "lake-manifest.json").unlink()
    with pytest.raises(build_site.BuildError, match="formal/lake-manifest.json"):
        build_site.build(main, fd.DATA, tmp_path / "out")
