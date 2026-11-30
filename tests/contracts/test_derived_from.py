"""R-B-239 and R-C-117: `meta.derived_from` names the result a solution builds on. The work is split
three ways:
- the solution schema fixes the format;
- the gate checks only that format;
- the index resolves the value on `main` at index time (RULES 8, D-031).

The index's resolution is tested in tests/index/test_origins.py. This file pins the split and checks
that the format check alone decides validity."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))
import oppcore as o  # noqa: E402

STARTER = json.loads((REPO / "problems" / "selftest" / "starter" / "n-0002.json").read_text(encoding="utf-8"))


def with_derived_from(value) -> dict:
    doc = copy.deepcopy(STARTER)
    doc["meta"]["derived_from"] = value
    return doc


@pytest.mark.req("R-B-239", "R-C-117")
def test_rules_give_the_format_to_the_gate_and_the_resolution_to_the_index():
    rules = (REPO / "contracts" / "RULES.md").read_text(encoding="utf-8")
    lean = rules.split("\n## 8. Lean metadata header\n", 1)[1].split("\n## 9.", 1)[0]
    assert "The gate checks only the format of `derived_from`" in lean
    assert "The index resolves it, on `main` at index time (D-031)" in lean
    assert "never fails the gate or the index" in lean
    index_tests = (REPO / "tests" / "index" / "test_origins.py").read_text(encoding="utf-8")
    assert "derived_from" in index_tests, "the index's resolution is tested where the index is"


@pytest.mark.req("R-B-239", "R-C-117")
@pytest.mark.parametrize("value", [
    None,
    "selftest/n-0002/" + "0" * 64,         # well formed, and no solution on main has this hash
    "thomson/n-0100/" + "ab" * 32,
    "literature:thomson/n-0100",
])
def test_a_well_formed_value_validates_whether_or_not_it_resolves(value):
    assert o.validate(with_derived_from(value), "solution") == []


@pytest.mark.req("R-B-239", "R-C-117")
@pytest.mark.parametrize("bad", [
    "sha256:" + "a" * 64, "selftest/n-0002", "selftest/n-0002/" + "A" * 64, "selftest/n-0002/" + "0" * 63,
    "../x/n-0002/" + "0" * 64, "selftest/n-0002/" + "0" * 64 + "\n", "literature:thomson",
    "literature:Thomson/n-0100", "https://example.org/a-result", "", 3, ["selftest/n-0002/" + "0" * 64],
])
def test_a_malformed_value_is_refused_by_the_schema(bad):
    assert o.validate(with_derived_from(bad), "solution"), bad
