"""docs/build/handover-publish.md: the decision files it tells a person to write are valid (RULES 3.3)."""
from __future__ import annotations

import re
import sys
import textwrap
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))
import oppcore as o  # noqa: E402

DOC = REPO / "docs" / "build" / "handover-publish.md"


def examples() -> list[dict]:
    text = DOC.read_text(encoding="utf-8")
    blocks = re.findall(r"```yaml\n(.*?)```", text, re.S)
    docs = [o.load_yaml_text(b.replace("<github login>", "a-maintainer"), "handover-publish.md") for b in blocks]
    return [d for d in docs if isinstance(d, dict) and "entries" in d]


def test_every_decision_example_in_the_handover_validates():
    found = examples()
    assert {d["problem"] for d in found} == {"thomson", "catalog/dark-matter"}, "a family and a catalog example"
    for d in found:
        assert o.validate(d, "decision") == [], (d["problem"], o.validate(d, "decision"))
    kinds = {e["kind"] for d in found for e in d["entries"]}
    assert kinds == {"published", "reviewed", "statement-reviewed", "resolved"}, "every kind has an example"


def test_the_roster_lines_the_handover_asks_for_match_the_schema_roles():
    text = DOC.read_text(encoding="utf-8")
    block = re.search(r"```yaml\n([ ]*published: .*?)```", text, re.S)
    assert block, "the decision_roles lines are given"
    lines = o.load_yaml_text(textwrap.dedent(block.group(1)), "handover-publish.md")
    item = o.schema("decision")["properties"]["entries"]["items"]
    fixed = {}
    for c in item["allOf"]:
        kind = c["if"].get("properties", {}).get("kind", {}).get("const")
        role = c["then"].get("properties", {}).get("role", {})
        if kind and "const" in role:
            fixed[kind] = role["const"]
    assert lines == fixed == {"published": "maintainer", "reviewed": "scientific", "statement-reviewed": "lean"}
