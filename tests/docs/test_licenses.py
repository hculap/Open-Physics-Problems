"""The licence files are the texts fetched from their publishers, unchanged, and README.md maps every
artifact to its licence as the PRD's "Licenses and prizes" table does."""
from __future__ import annotations

import hashlib
import re

import pytest

from docs_helpers import REPO, read, sections

# Recorded at fetch time (HTTP 200 for both), 2026-11-30T01:06:18Z, with `curl -sS -L --fail`.
FETCHED = {
    "LICENSE": {
        "url": "https://www.apache.org/licenses/LICENSE-2.0.txt",
        "retrieved": "2026-11-30",
        "bytes": 11358,
        "sha256": "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30",
        "first_line": "Apache License",
    },
    "LICENSE-CC-BY-4.0": {
        "url": "https://creativecommons.org/licenses/by/4.0/legalcode.txt",
        "retrieved": "2026-11-30",
        "bytes": 18657,
        "sha256": "9ba9550ad48438d0836ddab3da480b3b69ffa0aac7b7878b5a0039e7ab429411",
        "first_line": "Attribution 4.0 International",
    },
}


@pytest.mark.parametrize("name", sorted(FETCHED))
def test_licence_file_is_the_fetched_text(name):
    path = REPO / name
    assert path.is_file(), f"{name} is missing"
    data = path.read_bytes()
    want = FETCHED[name]
    assert len(data) == want["bytes"], f"{name}: {len(data)} bytes, fetched {want['bytes']} from {want['url']}"
    assert hashlib.sha256(data).hexdigest() == want["sha256"], \
        f"{name} differs from the text fetched from {want['url']} on {want['retrieved']}"
    assert data.decode("utf-8").lstrip().startswith(want["first_line"])


def licence_rows() -> dict[str, str]:
    lic = next(s for s in sections(read("README.md")) if s.title == "Licenses")
    rows = {}
    for line in lic.lines:
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 2 and not set(cells[0]) <= {"-", " "} and cells[0] != "Artifact":
            rows[cells[0]] = cells[1]
    return rows


@pytest.mark.req("R-D-275")
def test_tools_verifiers_workflows_are_apache():
    row = licence_rows()["Tools, verifiers, workflows"]
    assert row.startswith("Apache-2.0") and "[LICENSE](LICENSE)" in row


@pytest.mark.req("R-D-276")
def test_lean_challenges_and_solutions_are_apache():
    row = licence_rows()["Lean challenges and Lean solutions"]
    assert row.startswith("Apache-2.0") and "[LICENSE](LICENSE)" in row and "Physlib" in row


@pytest.mark.req("R-D-277")
def test_statements_catalog_and_numeric_solutions_are_cc_by():
    row = licence_rows()["Problem statements, catalog entries, numeric solution files"]
    assert row.startswith("CC BY 4.0") and "[LICENSE-CC-BY-4.0](LICENSE-CC-BY-4.0)" in row


def test_external_data_is_cited_not_redistributed():
    row = licence_rows()["Data from external tables"]
    assert "cited with their source" in row and "not redistributed without" in row
    assert re.search(r"not affiliated with the sources of its problems", read("README.md"))
