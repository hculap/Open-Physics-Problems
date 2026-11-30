"""docs/build/handover-publish.md: the files it tells the maintainer and a person to write are valid
(RULES 1.3, 3.3, D-040)."""
from __future__ import annotations

import re
import sys
import textwrap
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))
import oppcore as o  # noqa: E402

DOC = REPO / "docs" / "build" / "handover-publish.md"


def blocks() -> list[dict]:
    text = DOC.read_text(encoding="utf-8")
    found = re.findall(r"```yaml\n(.*?)```", text, re.DOTALL)
    out = [o.load_yaml_text(textwrap.dedent(b).replace("<github login>", "a-reviewer"), "handover-publish.md")
           for b in found]
    return [d for d in out if isinstance(d, dict)]


def test_every_decision_example_in_the_handover_validates():
    found = [d for d in blocks() if "entries" in d]
    assert {d["problem"] for d in found} == {"thomson", "catalog/dark-matter"}, "a family and a catalog example"
    for d in found:
        assert o.validate(d, "decision") == [], (d["problem"], o.validate(d, "decision"))
    kinds = {e["kind"] for d in found for e in d["entries"]}
    assert kinds == {"reviewed", "statement-reviewed", "resolved"}, "every person-only kind has an example"


def test_the_published_by_example_is_valid_on_a_family_and_on_a_catalog_entry():
    [flip] = [d for d in blocks() if "published_by" in d]
    assert flip["state"] == "published" and flip["published_by"]["decision"] == "D-040"
    assert flip["published_by"]["read_by_person"] is False
    for name, doc in (("problem", o.load_yaml(REPO / "problems" / "thomson" / "problem.yaml")),
                      ("catalog", o.load_yaml(REPO / "catalog" / "dark-matter.yaml"))):
        assert o.validate(dict(doc, **flip), name) == [], (name, o.validate(dict(doc, **flip), name))


def test_the_roster_lines_the_handover_asks_for_match_the_schema_roles():
    [lines] = [d for d in blocks() if "reviewed" in d and "entries" not in d]
    item = o.schema("decision")["properties"]["entries"]["items"]
    fixed = {}
    for c in item["allOf"]:
        kind = c["if"].get("properties", {}).get("kind", {}).get("const")
        role = c["then"].get("properties", {}).get("role", {})
        if kind and "const" in role:
            fixed[kind] = role["const"]
    assert lines == fixed == {"reviewed": "scientific", "statement-reviewed": "lean"}
