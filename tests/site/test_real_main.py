"""The site built, through the real index builder, from real repository files (realmain.py): the
submission guide from the real AGENTS.md, and the bundle of the real formal self-test family with
its solution template and the pinned formal/ environment."""
from __future__ import annotations

import json
import zipfile
from io import BytesIO

import build_index
import build_site
import judge_lean as jl
import oppcore as o
import pytest
from chainbuild import chain
from realmain import FAMILY, REPO, make_real_main
from sitecheck import Doc, local_refs, target


@pytest.fixture(scope="module")
def real(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("realmain")
    main = make_real_main(tmp)
    # an empty pending snapshot names the repository: self-test families give the index no report link
    pending = {"contract": "opp-pending/1", "repo": build_index.REPOSITORY, "fetched_at": "2026-11-25T12:00:00Z",
               "prs": []}
    assert o.validate(pending, "pending") == []
    index, site = chain(main, None, tmp / "build", pending=o.canonical_json(pending))
    return main, index, site


@pytest.mark.req("R-D-199")
def test_the_submission_guide_is_a_linked_page_with_the_agent_protocol_sections(real):
    main, _index, site = real
    raw = site.text("submit/index.html")
    doc = Doc(raw)
    assert "data-guide-missing" not in raw and "data-guide" in raw
    # every section of the guide, word for word from AGENTS.md: its headings and its bullet items
    agents = (REPO / "AGENTS.md").read_text(encoding="utf-8")
    section = build_site.guide_sections(agents.encode())
    assert section and all(f"## " in section and name in section for name in build_site.GUIDE_SECTIONS)
    for name in build_site.GUIDE_SECTIONS:
        assert name in doc.text, name
    for line in section.splitlines():
        if line.startswith("- ") and "`" not in line and "<" not in line and "*" not in line:
            assert " ".join(line[2:].split()) in " ".join(doc.text.split()), line
    assert "One file per PR" in doc.text and "A maintainer reviews every solution PR by hand" in doc.text
    # linked from every page (the footer), and it links the full protocol
    linking = {page for page, ref in local_refs(site) if target(page, ref)[0] == "submit/index.html"}
    assert linking == {p for p in site.files if p.endswith(".html")}
    assert 'href="../join.txt"' in raw


def test_the_guide_needs_each_section_once_and_otherwise_points_to_join_txt(built):
    one = b"# P\n\n## 7. File format and PR rules\n\nA.\n\n## 8. What happens after the PR\n\nB.\n\n## 9. Next\n\nC.\n"
    assert build_site.guide_sections(one) == "## 7. File format and PR rules\n\nA.\n\n## 8. What happens after the PR\n\nB.\n\n"
    assert build_site.guide_sections(one.replace(b"\n", b"\r\n")) is not None
    assert build_site.guide_sections(b"## File format and PR rules\n\nA.\n") is None
    assert build_site.guide_sections(one + b"## 10. File format and PR rules\n\nagain\n") is None
    # the fixture's stand-in AGENTS.md has no such sections: the page says so and links join.txt
    raw = built.text("submit/index.html")
    assert "data-guide-missing" in raw and 'href="../join.txt"' in raw


@pytest.mark.req("R-D-94", "R-D-101")
def test_the_formal_bundle_holds_the_template_and_the_pinned_environment_and_no_schema(real):
    main, _index, site = real
    z = zipfile.ZipFile(BytesIO(site.files[f"bundles/{FAMILY}.zip"]))
    names = set(z.namelist())
    for rel in ("problem.yaml", "statement.md", "Challenge.lean", "records.json"):
        assert f"{FAMILY}/{rel}" in names, rel
    assert f"{FAMILY}/schema.json" not in names and f"{FAMILY}/verifier.py" not in names
    # starter/ holds the solution template: the RULES 8 header and the challenge, not a solution
    template = z.read(f"{FAMILY}/starter/template.lean").decode("utf-8")
    assert template == jl.solution_template(main, FAMILY)
    assert template.endswith((main / "problems" / FAMILY / "Challenge.lean").read_text(encoding="utf-8"))
    assert "sorry" in template
    # the judge's project for this family at the bundle root (D-039(f)), so `opp get --site` gives a solver
    # what the judge builds with: the pinned lakefile, manifest and toolchain byte for byte next to
    # Challenge.lean, and the family's own comparator.json; no formal/ folder with the shared template
    for name in ("lakefile.toml", "lake-manifest.json", "lean-toolchain"):
        assert z.read(f"{FAMILY}/{name}") == (REPO / "formal" / name).read_bytes(), name
    config = json.loads(z.read(f"{FAMILY}/comparator.json"))
    assert config["theorem_names"] == [o.load_problem(REPO, FAMILY)["formal"]["theorem"]]
    assert not {n for n in names if "/formal/" in n}


@pytest.mark.req("R-F-93")
def test_the_real_selftest_families_say_so_in_their_metadata_and_on_their_pages(real):
    _main, index, site = real
    for fam in ("selftest", FAMILY):
        prob = o.load_problem(REPO, fam)
        assert prob["selftest"] is True and prob["state"] == "draft", fam
        assert prob["title"].startswith("Pipeline self-test"), fam
        assert any("Pipeline self-test" in ref for ref in prob["references"]), fam
    for page in [p for p in site.files if p.startswith(f"p/{FAMILY}/") and p.endswith(".html")]:
        assert "Pipeline self-test: not a scientific problem." in Doc(site.text(page)).text, page
