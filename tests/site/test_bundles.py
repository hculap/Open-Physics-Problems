"""Bundles (PRD "Downloads"): one deterministic zip per family at /bundles/<family>.zip."""
from __future__ import annotations

import json
import zipfile
from io import BytesIO
from pathlib import Path

import build_site
import fixture_data as fd
import lean_project
import pytest

REPO = Path(__file__).resolve().parents[2]
PROJECT = ("lakefile.toml", "lake-manifest.json", "lean-toolchain", "comparator.json", "Challenge.lean")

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
        assert f"{fam}/schema.json" in names and not [n for n in names if n.endswith(PROJECT[:4])], fam
    z = _zip(built, "fixture-beta")                                   # formal
    names = set(z.namelist())
    assert "fixture-beta/schema.json" not in names and "fixture-beta/verifier.py" not in names
    # D-039(f): the pinned lakefile, manifest and toolchain sit at the bundle root next to Challenge.lean,
    # byte for byte as on main, and no formal/ folder carries the shared comparator template
    for name in lean_project.ENV_FILES:
        assert z.read(f"fixture-beta/{name}") == (rich[0] / "formal" / name).read_bytes(), name
    assert not [n for n in names if "/formal/" in n], sorted(names)
    config = json.loads(z.read("fixture-beta/comparator.json"))
    assert config["theorem_names"] == ["SiteFixture.beta"]
    assert config["permitted_axioms"] == ["Classical.choice", "Quot.sound", "propext"]


@pytest.mark.req("R-D-94")
def test_an_unpacked_formal_bundle_is_the_judges_project_layout(built, rich):
    """The bundle root holds the five project files the judge stages, exactly as
    tools/lean_project.py gives them for that family, so `lake build` works where it is unpacked."""
    z = _zip(built, "fixture-beta")
    root = {n.split("/", 1)[1]: z.read(n) for n in z.namelist() if n.count("/") == 1 and not n.endswith("/")}
    assert set(PROJECT) <= set(root)
    assert {n: root[n] for n in PROJECT} == lean_project.project_files(rich[0], "fixture-beta")
    assert "fixture-beta/starter/Solution.lean" in z.namelist()


def test_a_comparator_template_with_a_definition_hole_is_a_build_error(rich, tmp_path):
    """The bundle's comparator.json comes from the judge's own function, which refuses a template that
    is not theorem holes only; the site never publishes a configuration the judge would refuse."""
    main = fd.plain_copy(rich[0], tmp_path / "main")
    tmpl = json.loads((main / "formal" / "comparator.json").read_text())
    (main / "formal" / "comparator.json").write_text(json.dumps(tmpl | {"definition_names": ["X.f"]}))
    with pytest.raises(build_site.BuildError, match="fixture-beta: .*no definition holes"):
        build_site.formal_project_files(main, "fixture-beta")


def test_a_formal_bundle_without_the_pinned_environment_is_a_build_error(rich, tmp_path):
    main = fd.plain_copy(rich[0], tmp_path / "main")
    (main / "formal" / "lake-manifest.json").unlink()
    with pytest.raises(build_site.BuildError, match="formal/lake-manifest.json"):
        build_site.build(main, fd.DATA, tmp_path / "out")


def _formal_families() -> list[str]:
    fams = [f for f in build_site.o.list_families(REPO) if build_site.o.load_problem(REPO, f)["track"] == "formal"]
    assert len(fams) >= 5, fams       # selftest-lean and the four launch formal families
    return fams


@pytest.mark.req("R-D-94")
@pytest.mark.parametrize("family", _formal_families())
def test_every_real_formal_family_bundles_the_judges_project_with_its_own_theorem(family, tmp_path):
    """D-039(f), for each formal family on this checkout: the bundle's project files are the files
    judge_lean.stage_project writes into its work directory for that family, compared file by file, and
    its comparator.json names that family's theorem, never the warm-up's from formal/comparator.json."""
    import judge_lean as jl     # the test may import the judge; the site build never does (S1)
    bundle = dict(build_site.formal_project_files(REPO, family))
    (tmp_path / "packages").mkdir()
    proj = jl.stage_project(REPO, family, tmp_path / "packages", tmp_path, None)
    staged = {p.name: p.read_bytes() for p in proj.iterdir() if p.is_file()}
    assert sorted(bundle) == sorted(staged) == sorted(PROJECT)
    for name in PROJECT:
        assert bundle[name] == staged[name], name
    theorem = build_site.o.load_problem(REPO, family)["formal"]["theorem"]
    config = json.loads(bundle["comparator.json"])
    assert config["theorem_names"] == [theorem]
    assert config["challenge_module"] == "Challenge" and config["solution_module"] == "Solution"
    assert bundle["Challenge.lean"] == (REPO / "problems" / family / "Challenge.lean").read_bytes()
    for name in lean_project.ENV_FILES:
        assert bundle[name] == (REPO / "formal" / name).read_bytes(), name
    if family != "selftest-lean":
        assert bundle["comparator.json"] != (REPO / "formal" / "comparator.json").read_bytes()
