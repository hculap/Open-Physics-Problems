# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Concatenate docs/build/requirements/R-*.md into docs/build/REQUIREMENTS.md."""
import re
from pathlib import Path

root = Path(__file__).resolve().parents[2] / "docs" / "build"
parts = sorted((root / "requirements").glob("R-*.md"))
rows = 0
out = ["# Requirements", "",
       "One row per testable requirement, merged from six parallel analysts (Phase 1). Each slice file keeps its table "
       "and its list of untested assumptions; this file concatenates them (regenerate with "
       "`uv run tools/dev/merge_requirements.py`). Columns: id, PRD section, requirement, kind, acceptance check (a brief "
       "check id N1–S5, `unit:<test>` for a unit-level test bound by `@pytest.mark.req`, or `HUMAN-<gate>` for the closed "
       "list), owning slice, needs a person.", "",
       "Slices: " + ", ".join(f"[{p.stem}](requirements/{p.name})" for p in parts), "",
       "Ambiguities found here are settled in DECISIONS (D-007 onward) and contracts/RULES.md. Phase 1 exit: coverage "
       "confirmed by a fresh-context analyst; its six mapping findings are fixed per DECISIONS D-013.", ""]
for p in parts:
    text = p.read_text(encoding="utf-8")
    rows += len(re.findall(r"^\| R-[A-F]-\d+", text, re.M))
    body = "#" + text.replace("\n## ", "\n### ") if text.startswith("# ") else text
    out += [f"<!-- begin {p.name} -->", body.rstrip(), f"<!-- end {p.name} -->", ""]
out.insert(2, f"Total requirement rows: {rows}.\n")
(root / "REQUIREMENTS.md").write_text("\n".join(out), encoding="utf-8")
print(rows)
