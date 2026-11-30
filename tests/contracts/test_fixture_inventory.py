"""R-E-31: each Step 0 fixture F1-F10 is an executable test in the acceptance inventory.

Each fixture test in tests/contracts/test_step0_fixtures.py carries the marker of an acceptance
check, and that check's local part runs it: the check calls `pytest_marker` with that marker, over
paths that include the fixture file, and its required list names the fixture test, so the check
FAILs when the fixture is not collected. The table of local parts is read from the check modules
themselves (tools/dev/checks/__init__.py and e2e_checks.py), not restated here.
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "dev"))
sys.path.insert(0, str(REPO / "tools"))
import accept  # noqa: E402
import checks  # noqa: E402
from checks import e2e_checks as ec  # noqa: E402

FIXTURE_FILE = "tests/contracts/test_step0_fixtures.py"
FIXTURE_TEST = re.compile(r"test_f(\d+)b?_")
CHECK_IDS = {c.id for c in accept.CHECKS}


def fixture_tests() -> dict[str, set[str]]:
    """test name -> the acceptance-check markers it carries."""
    tree = ast.parse((REPO / FIXTURE_FILE).read_text(encoding="utf-8"))
    out: dict[str, set[str]] = {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and FIXTURE_TEST.match(node.name):
            marks = set()
            for d in node.decorator_list:
                target = d.func if isinstance(d, ast.Call) else d
                if (isinstance(target, ast.Attribute) and isinstance(target.value, ast.Attribute)
                        and target.value.attr == "mark" and target.attr in CHECK_IDS):
                    marks.add(target.attr)
            out[node.name] = marks
    return out


def local_parts() -> dict[str, list[tuple[list[str], list[str]]]]:
    """check id -> (required, paths) of every pytest_marker / _marker call in the check modules."""
    parts: dict[str, list[tuple[list[str], list[str]]]] = {}
    for mod in (checks, ec):
        tree = ast.parse(Path(mod.__file__).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                    and node.func.id in ("pytest_marker", "_marker") and len(node.args) >= 4):
                continue
            marker = node.args[1]
            if not isinstance(marker, ast.Constant):
                continue                                   # the _numeric closure, read below
            required, paths = (eval(compile(ast.Expression(a), mod.__file__, "eval"), vars(mod))  # noqa: S307
                               for a in node.args[2:4])
            parts.setdefault(marker.value, []).append((list(required), list(paths)))
    for cid, required in checks.NUMERIC_REQUIRED.items():  # _numeric(cid): NUMERIC_REQUIRED[cid] over NUMERIC_PATHS
        parts.setdefault(cid, []).append((list(required), list(checks.NUMERIC_PATHS)))
    return parts


def runs(part: tuple[list[str], list[str]], name: str) -> bool:
    required, paths = part
    covered = any(FIXTURE_FILE == p or FIXTURE_FILE.startswith(p.rstrip("/") + "/") for p in paths)
    return covered and any(r.split("[", 1)[0] == name for r in required)


def test_every_step0_fixture_has_a_test():
    numbers = {int(FIXTURE_TEST.match(n).group(1)) for n in fixture_tests()}
    assert numbers == set(range(1, 11)), sorted(numbers)


@pytest.mark.req("R-E-31")
def test_every_step0_fixture_is_run_by_a_local_acceptance_check():
    parts = local_parts()
    impls = set(checks.IMPLEMENTATIONS) | set(ec.IMPLEMENTATIONS)
    problems = []
    for name, marks in sorted(fixture_tests().items()):
        if not marks:
            problems.append(f"{name}: carries no acceptance-check marker")
            continue
        if not any(m in impls and any(runs(p, name) for p in parts.get(m, [])) for m in marks):
            problems.append(f"{name}: marked {sorted(marks)}, but no local part of those checks runs it "
                            "(its paths must include the fixture file and its required list must name the test)")
    assert not problems, "\n".join(problems)


def test_the_inventory_check_reads_the_real_local_parts():
    """Not vacuous: the fixtures already wired (F4 I3, F5 and F6 W8, F8 I2, F10 I1) are found."""
    parts = local_parts()
    for name, cid in (("test_f4_two_spec_versions_both_kept", "I3"), ("test_f5_audit_error_keeps_acceptance", "W8"),
                      ("test_f6_audit_inconclusive_keeps_acceptance", "W8"),
                      ("test_f8_review_order_does_not_change_credit", "I2"),
                      ("test_f10_index_names_commits_and_is_reproducible", "I1")):
        assert cid in fixture_tests()[name], name
        assert any(runs(p, name) for p in parts[cid]), (name, cid)
    assert not any(runs(p, "test_f4_two_spec_versions_both_kept") for p in parts["N1"])
